#!/bin/sh
set -eu
if [ -n "${srcdir:-}" ]; then dir=$srcdir; else dir=$(CDPATH= cd "$(dirname "$0")" && pwd); fi
exec python3 "$dir/m4-agent-no-ci-gate-test.py"
