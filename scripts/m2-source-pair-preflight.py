#!/usr/bin/env python3
"""Check an explicit Core/Agent source pair before an isolated Fedora build.

Offline only: no networking, no containers, no repository modification.
The preflight is intentionally strict about the Agent's pinned Core revision.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

SHA = re.compile(r"[0-9a-f]{40}\Z")


def git(path: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(path), *args],
        capture_output=True, text=True, timeout=15, check=False,
    )
    if result.returncode:
        # Never print remote URLs or arbitrary command stderr containing tokens.
        raise ValueError(f"Git inspection failed for {path.name} ({args[0]})")
    return result.stdout.strip()


def inspect(path: Path, expected_sha: str, label: str) -> dict:
    if path.is_symlink() or not path.is_dir():
        raise ValueError(f"{label} must be a non-symlink directory")
    if git(path, "rev-parse", "--show-toplevel") != str(path.resolve()):
        raise ValueError(f"{label} must point to a repository root")
    actual_sha = git(path, "rev-parse", "--verify", "HEAD^{commit}")
    if actual_sha != expected_sha:
        raise ValueError(f"{label} expected SHA does not match local HEAD")
    if git(path, "status", "--porcelain=v1", "--untracked-files=normal"):
        raise ValueError(f"{label} repository is not clean")
    return {"commit": actual_sha, "clean": True}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--core", type=Path, required=True)
    p.add_argument("--agent", type=Path, required=True)
    p.add_argument("--core-sha", required=True)
    p.add_argument("--agent-sha", required=True)
    args = p.parse_args()
    if not SHA.fullmatch(args.core_sha) or not SHA.fullmatch(args.agent_sha):
        p.error("both --core-sha and --agent-sha must be exact 40-character lowercase Git SHAs")

    try:
        core = inspect(args.core, args.core_sha, "Core")
        agent = inspect(args.agent, args.agent_sha, "Agent")
        pinned = git(args.agent, "show", "HEAD:gaudere.ref").strip()
        if not SHA.fullmatch(pinned):
            raise ValueError("Agent's tracked gaudere.ref is invalid")
        if pinned != core["commit"]:
            raise ValueError(
                "Agent gaudere.ref differs from the selected Core SHA; "
                "explicit compatibility revision is required"
            )
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        print(f"M2 SOURCE PAIR: NOGO ({exc})", file=sys.stderr)
        return 2

    report = {
        "schema": "gaudere.source-pair-preflight.v1",
        "status": "SOURCE_PAIR_MATCHES",
        "core": core,
        "agent": agent,
        "agent_pinned_core_sha": pinned,
        "forgejo_remote_verified": False,
        "runtime_tested": False,
        "deployment_authorized": False,
        "next_gates": [
            "verify both Git SHAs against Forgejo main over authenticated pinned SSH",
            "build and test the pair inside a release-matched Fedora OCI image",
            "inspect ELF requirements against the target runtime",
            "obtain separate permission before deployment to Fedora",
        ],
    }
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
