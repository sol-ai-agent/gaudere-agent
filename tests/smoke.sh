#!/bin/sh
set -eu

temporary_directory=$(mktemp -d)
trap 'rm -rf "$temporary_directory"' EXIT HUP INT TERM

state="$temporary_directory/state.db"
agent="../src/gaudere-agent"
control="../src/gaudere-control"

"$agent" --state "$state" --check
test -f "$state"
test -f "$state.lock"

# WakeIntent remains an explicit undeployed capability gate. The default binary
# path must keep current schema-v3 behavior, while an explicitly enabled disposable
# database advances to v4 without submitting work or calling a provider.
python3 - "$state" <<'PY'
import sqlite3
import sys

with sqlite3.connect(sys.argv[1]) as db:
    assert db.execute("PRAGMA user_version").fetchone()[0] == 3
    assert db.execute(
        "SELECT COUNT(*) FROM sqlite_master "
        "WHERE type='table' AND name='wake_intents'"
    ).fetchone()[0] == 0
PY

wake_state="$temporary_directory/wake-state.db"
"$agent" --state "$wake_state" --check --wake-intents \
  >"$temporary_directory/wake-check" 2>&1
grep -q '^gaudere-agent: explicit wake enabled scope=cognition.reflect.wake.v0 max_total=1 automatic_successor=false$' \
  "$temporary_directory/wake-check"
grep -q '^gaudere-agent: safe$' "$temporary_directory/wake-check"
python3 - "$wake_state" <<'PY'
import sqlite3
import sys

with sqlite3.connect(sys.argv[1]) as db:
    assert db.execute("PRAGMA user_version").fetchone()[0] == 4
    assert db.execute(
        "SELECT COUNT(*) FROM sqlite_master "
        "WHERE type='table' AND name='wake_intents'"
    ).fetchone()[0] == 1
PY

# Provider configuration can be preflighted without sending a network request.
# The secret value stays in a protected synthetic file; only its name is printed.
secret_directory="$temporary_directory/secrets"
mkdir "$secret_directory"
printf '%s' 'synthetic-openai-key' >"$secret_directory/smoke-openai-key"
chmod 0400 "$secret_directory/smoke-openai-key"
"$agent" --state "$state" --check \
  --openai-model gpt-test \
  --openai-secret smoke-openai-key \
  --secret-dir "$secret_directory" \
  >"$temporary_directory/provider-check" 2>&1
grep -q 'gaudere-agent: OpenAI provider enabled model=gpt-test secret=smoke-openai-key' \
  "$temporary_directory/provider-check"
grep -q 'gaudere-agent: bounded reflection enabled kind=cognition.reflect.v1 automatic_scheduling=false' \
  "$temporary_directory/provider-check"
grep -q 'gaudere-agent: safe' "$temporary_directory/provider-check"

# An OpenAI task can be queued offline. Without explicit provider activation the
# normal service does not recognize that kind, so it remains pending and unstarted.
"$agent" --state "$state" --enqueue-openai pending-openai "offline only" \
  >"$temporary_directory/openai-enqueue" 2>&1
grep -q '^status=pending$' "$temporary_directory/openai-enqueue"
grep -q '^attempts=0/2$' "$temporary_directory/openai-enqueue"

"$agent" --state "$state" >"$temporary_directory/openai-disabled-service" 2>&1 &
openai_disabled_pid=$!
sleep 0.3
kill -TERM "$openai_disabled_pid"
wait "$openai_disabled_pid"
grep -q 'gaudere-agent: safe' "$temporary_directory/openai-disabled-service"
"$agent" --state "$state" --task pending-openai \
  >"$temporary_directory/openai-pending-report" 2>&1
grep -q '^status=pending$' "$temporary_directory/openai-pending-report"
grep -q '^attempts=0/2$' "$temporary_directory/openai-pending-report"
"$agent" --state "$state" --cancel pending-openai "provider disabled smoke cleanup" \
  >"$temporary_directory/openai-cancel" 2>&1
grep -q '^status=cancelled$' "$temporary_directory/openai-cancel"

"$agent" --state "$state" --echo smoke-echo "hello gaudere" >"$temporary_directory/echo-output" 2>&1
grep -q "gaudere-agent: echo result: hello gaudere" "$temporary_directory/echo-output"
grep -q "gaudere-agent: safe" "$temporary_directory/echo-output"

# Only an EXACT replay is idempotent. A different definition with the same
# durable id is a conflict, and must never mutate the terminal task/result.
"$agent" --state "$state" --echo smoke-echo "hello gaudere" >"$temporary_directory/echo-repeat" 2>&1
grep -q "gaudere-agent: echo result: hello gaudere" "$temporary_directory/echo-repeat"
grep -q "gaudere-agent: safe" "$temporary_directory/echo-repeat"
if "$agent" --state "$state" --echo smoke-echo "different input" >"$temporary_directory/echo-conflict" 2>&1; then
    echo "conflicting durable echo unexpectedly succeeded" >&2
    exit 1
fi
grep -q 'local.echo submission rejected' "$temporary_directory/echo-conflict"

"$agent" --state "$state" --task smoke-echo >"$temporary_directory/task-report" 2>&1
grep -q '^status=succeeded$' "$temporary_directory/task-report"
grep -q '^attempts=1/1$' "$temporary_directory/task-report"
grep -q '^result_output="hello gaudere"$' "$temporary_directory/task-report"

# Pending work can be cancelled entirely offline before any worker starts it.
"$agent" --state "$state" --enqueue-wait pending-cancel 1000 >"$temporary_directory/pending" 2>&1
grep -q '^status=pending$' "$temporary_directory/pending"
"$agent" --state "$state" --cancel pending-cancel "smoke cancellation" >"$temporary_directory/pending-cancel" 2>&1
grep -q '^status=cancelled$' "$temporary_directory/pending-cancel"
grep -q '^cancel_reason="smoke cancellation"$' "$temporary_directory/pending-cancel"

# A graceful process stop is visible to a cooperative running handler without
# the signal thread mutating SQLite. The worker persists the acknowledged cancel.
"$agent" --state "$state" --enqueue-wait graceful-wait 2000 >"$temporary_directory/graceful-enqueue" 2>&1
"$agent" --state "$state" >"$temporary_directory/graceful-output" 2>&1 &
graceful_pid=$!
sleep 0.5
kill -TERM "$graceful_pid"
wait "$graceful_pid"
grep -q "gaudere-agent: safe" "$temporary_directory/graceful-output"
"$agent" --state "$state" --task graceful-wait >"$temporary_directory/graceful-report" 2>&1
grep -q '^status=cancelled$' "$temporary_directory/graceful-report"
grep -q '^cancel_reason="worker shutdown requested"$' "$temporary_directory/graceful-report"
grep -q '^attempts=1/2$' "$temporary_directory/graceful-report"

# Hard death leaves the durable running lease behind. A replacement process that
# starts before lease expiry must wait for the exact deadline, recover to pending,
# consume the second attempt, and complete without polling.
"$agent" --state "$state" --enqueue-wait crash-wait 500 >"$temporary_directory/crash-enqueue" 2>&1
"$agent" --state "$state" >"$temporary_directory/crash-first-output" 2>&1 &
crash_pid=$!
sleep 0.2
kill -KILL "$crash_pid"
wait "$crash_pid" || true

"$agent" --state "$state" --task crash-wait >"$temporary_directory/crash-running" 2>&1
grep -q '^status=running$' "$temporary_directory/crash-running"
grep -q '^attempts=1/2$' "$temporary_directory/crash-running"

"$agent" --state "$state" >"$temporary_directory/crash-recovery-output" 2>&1 &
recovery_pid=$!
sleep 2
kill -TERM "$recovery_pid"
wait "$recovery_pid"
grep -q "gaudere-agent: safe" "$temporary_directory/crash-recovery-output"

"$agent" --state "$state" --task crash-wait >"$temporary_directory/crash-done" 2>&1
grep -q '^status=succeeded$' "$temporary_directory/crash-done"
grep -q '^attempts=2/2$' "$temporary_directory/crash-done"
grep -q '^result_output="waited 500 ms"$' "$temporary_directory/crash-done"

# A mandatory service resource failure must happen before readiness is announced.
# A regular file at the requested socket path is deliberately non-destructive: the
# listener must refuse it rather than unlinking it.
bad_control_path="$temporary_directory/not-a-socket"
printf '%s\n' 'keep me' >"$bad_control_path"
if "$agent" --state "$state" --control-socket "$bad_control_path" \
    >"$temporary_directory/bad-control-startup" 2>&1; then
    echo "service unexpectedly started with an invalid control socket path" >&2
    exit 1
fi
grep -q 'control socket path exists and is not a socket' \
  "$temporary_directory/bad-control-startup"
if grep -q '^gaudere-agent: running$' "$temporary_directory/bad-control-startup"; then
    echo "service announced running before mandatory control resource was ready" >&2
    exit 1
fi
grep -q '^keep me$' "$bad_control_path"

# A second process can submit, inspect work, and observe the provider budget through
# the owner's local Unix socket without opening SQLite. The service is deliberately
# provider-disabled here.
control_socket="$temporary_directory/control.sock"
"$agent" --state "$state" --control-socket "$control_socket" \
  >"$temporary_directory/live-control-service" 2>&1 &
live_pid=$!
i=0
while [ ! -S "$control_socket" ]; do
    if ! kill -0 "$live_pid" 2>/dev/null; then
        cat "$temporary_directory/live-control-service" >&2
        echo "live control service exited before socket creation" >&2
        exit 1
    fi
    i=$((i + 1))
    if [ "$i" -ge 100 ]; then
        echo "live control socket did not appear" >&2
        exit 1
    fi
    sleep 0.02
done

# Readiness must be observable while the process is still alive. This prevents
# buffered stdout from making journald appear silent until shutdown.
i=0
while ! grep -q '^gaudere-agent: running$' "$temporary_directory/live-control-service"; do
    if ! kill -0 "$live_pid" 2>/dev/null; then
        cat "$temporary_directory/live-control-service" >&2
        echo "live control service exited before readiness became visible" >&2
        exit 1
    fi
    i=$((i + 1))
    if [ "$i" -ge 100 ]; then
        cat "$temporary_directory/live-control-service" >&2
        echo "live control readiness remained buffered" >&2
        exit 1
    fi
    sleep 0.02
done
grep -q "^gaudere-agent: control socket=$control_socket$" \
  "$temporary_directory/live-control-service"

# Budget inspection uses the same owner/worker boundary and is purely observational.
# Provider preflight above did not consume a slot, so this fresh smoke state is empty.
"$control" --socket "$control_socket" budget \
  >"$temporary_directory/live-budget" 2>&1
grep -q '^scope="provider.call:openai.responses"$' "$temporary_directory/live-budget"
grep -q '^provider_enabled=false$' "$temporary_directory/live-budget"
grep -q '^max_total=12$' "$temporary_directory/live-budget"
grep -q '^total_used=0$' "$temporary_directory/live-budget"
grep -q '^remaining_total=12$' "$temporary_directory/live-budget"
grep -q '^max_window=4$' "$temporary_directory/live-budget"
grep -q '^window_seconds=86400$' "$temporary_directory/live-budget"
grep -q '^in_window_used=0$' "$temporary_directory/live-budget"
grep -q '^remaining_window=4$' "$temporary_directory/live-budget"
grep -q '^min_interval_seconds=900$' "$temporary_directory/live-budget"
grep -q '^last_consumed_at_ms=none$' "$temporary_directory/live-budget"
grep -q '^next_new_call=available$' "$temporary_directory/live-budget"

"$control" --socket "$control_socket" echo live-echo "hello live control" \
  >"$temporary_directory/live-submit" 2>&1
grep -q '^status=pending$' "$temporary_directory/live-submit"

if "$control" --socket "$control_socket" openai live-ai "must stay offline" \
    >"$temporary_directory/live-openai" 2>&1; then
    echo "live OpenAI submission unexpectedly succeeded while provider disabled" >&2
    exit 1
fi
grep -q 'OpenAI provider is not enabled' "$temporary_directory/live-openai"

if "$control" --socket "$control_socket" reflect live-reflection \
    "must stay an inert offline reflection" \
    >"$temporary_directory/live-reflection" 2>&1; then
    echo "bounded reflection unexpectedly succeeded while provider disabled" >&2
    exit 1
fi
grep -q 'OpenAI provider is not enabled' "$temporary_directory/live-reflection"
if "$control" --socket "$control_socket" task live-reflection \
    >"$temporary_directory/live-reflection-task" 2>&1; then
    echo "disabled bounded reflection unexpectedly created a durable task" >&2
    exit 1
fi
grep -q 'task not found' "$temporary_directory/live-reflection-task"

if "$control" --socket "$control_socket" accept-wake unavailable-source \
    >"$temporary_directory/live-wake-disabled" 2>&1; then
    echo "explicit wake unexpectedly succeeded without capability activation" >&2
    exit 1
fi
grep -q 'explicit wake capability is not enabled' \
  "$temporary_directory/live-wake-disabled"

live_done=0
i=0
while [ "$i" -lt 100 ]; do
    "$control" --socket "$control_socket" task live-echo \
      >"$temporary_directory/live-report" 2>&1
    if grep -q '^status=succeeded$' "$temporary_directory/live-report"; then
        live_done=1
        break
    fi
    i=$((i + 1))
    sleep 0.02
done
test "$live_done" -eq 1
grep -q '^result_output="hello live control"$' "$temporary_directory/live-report"

# Direct offline DB access is still rejected while the owner service is alive.
if "$agent" --state "$state" --task live-echo \
    >"$temporary_directory/live-direct-inspect" 2>&1; then
    echo "direct inspection unexpectedly bypassed live state ownership" >&2
    exit 1
fi
grep -q 'state database is already owned' "$temporary_directory/live-direct-inspect"

kill -TERM "$live_pid"
wait "$live_pid"
grep -q 'gaudere-agent: control socket=' "$temporary_directory/live-control-service"
grep -q 'gaudere-agent: safe' "$temporary_directory/live-control-service"
test ! -e "$control_socket"

# Offline maintenance commands cannot race the live service for the same DB.
"$agent" --state "$state" >"$temporary_directory/output" 2>&1 &
agent_pid=$!
sleep 0.5
if "$agent" --state "$state" --task smoke-echo >"$temporary_directory/locked-report" 2>&1; then
    echo "offline inspection unexpectedly acquired a live state database" >&2
    exit 1
fi
grep -q "state database is already owned" "$temporary_directory/locked-report"

kill -TERM "$agent_pid"
wait "$agent_pid"
grep -q "gaudere-agent: running" "$temporary_directory/output"
grep -q "gaudere-agent: safe" "$temporary_directory/output"

# The same inspection succeeds once the service releases ownership.
"$agent" --state "$state" --task smoke-echo >"$temporary_directory/final-report" 2>&1
grep -q '^status=succeeded$' "$temporary_directory/final-report"
