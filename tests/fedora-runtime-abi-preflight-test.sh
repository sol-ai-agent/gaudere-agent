#!/bin/sh
set -eu
if [ -n "${srcdir:-}" ]; then
    test_dir=$srcdir
else
    test_dir=$(CDPATH= cd "$(dirname "$0")" && pwd)
fi
exec python3 "$test_dir/fedora-runtime-abi-preflight-test.py"
