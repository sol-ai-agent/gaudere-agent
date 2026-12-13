#!/usr/bin/env python3
"""Check an exact, clean Core+Agent pair on *local main branches* for M4.

Read-only, offline, no authentication, no cloning, no CI execution. A successful
source gate never authorizes or enables CI. It does NOT validate Forgejo remote
heads, container image, runner, ABI or operator approval.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

SHA = re.compile(r"[0-9a-f]{40}\Z")


class GateError(ValueError):
    pass


def git(repo: Path, *args: str) -> str:
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), *args],
            text=True,
            capture_output=True,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise GateError("Git inspection failed") from exc
    if proc.returncode != 0:
        # Never echo Git stderr, which can include unrelated private paths.
        raise GateError("Git inspection failed")
    return proc.stdout.strip()


def inspect_main(path: Path, expected_sha: str) -> dict:
    if path.is_symlink() or not path.is_dir():
        raise GateError("repository must be a real directory")
    if git(path, "rev-parse", "--show-toplevel") != str(path.resolve()):
        raise GateError("repository must be the worktree root")
    if git(path, "symbolic-ref", "--quiet", "--short", "HEAD") != "main":
        raise GateError("repository is not on main")
    if git(path, "rev-parse", "--verify", "HEAD^{commit}") != expected_sha:
        raise GateError("main HEAD differs from expected exact SHA")
    if git(path, "status", "--porcelain=v1", "--untracked-files=normal"):
        raise GateError("repository has uncommitted changes")
    return {"main_sha": expected_sha, "clean": True}


def check(core: Path, agent: Path, core_sha: str, agent_sha: str) -> dict:
    if not SHA.fullmatch(core_sha) or not SHA.fullmatch(agent_sha):
        raise GateError("expected SHAs must be exact 40-character lowercase Git hashes")
    if core.resolve() == agent.resolve():
        raise GateError("Core and Agent must be independent worktrees")
    core_result = inspect_main(core, core_sha)
    agent_result = inspect_main(agent, agent_sha)
    pin = git(agent, "show", "HEAD:gaudere.ref")
    if not SHA.fullmatch(pin):
        raise GateError("Agent main has no valid tracked gaudere.ref")
    if pin != core_sha:
        raise GateError("Agent main does not pin selected Core main SHA")
    return {
        "schema": "gaudere.m4-main-source-gate.v1",
        "status": "MAIN_SOURCE_PAIR_MATCHES_CI_ACTIVATION_BLOCKED",
        "core": core_result,
        "agent": agent_result,
        "agent_pinned_core_sha": pin,
        "forgejo_remote_verified": False,
        "runner_qualified": False,
        "ci_go_recorded": False,
        "ci_activation_approved": False,
        "runtime_ci_executed": False,
        "next_gates": [
            "verify canonical Forgejo main SHAs separately via authenticated trusted SSH",
            "attest runner label, scope, isolation and token permissions",
            "pin job image and checkout action by verified immutable references",
            "review full Core Agent build source provenance and target runtime ABI",
            "obtain independent operator M4 CI authorization",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", type=Path, required=True)
    parser.add_argument("--agent", type=Path, required=True)
    parser.add_argument("--core-sha", required=True)
    parser.add_argument("--agent-sha", required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(check(args.core, args.agent,
                               args.core_sha, args.agent_sha),
                         indent=2, sort_keys=True))
    except GateError as exc:
        # Only deliberately constructed diagnostic strings are allowed here.
        print("M4 MAIN SOURCE GATE: NOGO (" + str(exc) + ")", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
