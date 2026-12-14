#!/usr/bin/env python3
"""Offline, read-only M4 release candidate quarantine gate.

Verify a single candidate commit based on Agent main reproduces exactly the
tested M3 source tree EXCEPT for a removed active Forgejo workflow. Neither
this check nor the historical M3 tests approve pushing main or enabling CI.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

SHA40 = re.compile(r"[0-9a-f]{40}\Z")
WORKFLOW = ".forgejo/workflows/main-ci.yml"


class QuarantineError(ValueError):
    pass


def git(repo: Path, *args: str) -> str:
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), *args], check=False, capture_output=True,
            text=True, timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise QuarantineError("Git inspection unavailable") from exc
    if proc.returncode:
        raise QuarantineError("Git source inspection failed")
    return proc.stdout.strip()


def root(repo: Path) -> None:
    if repo.is_symlink() or not repo.is_dir():
        raise QuarantineError("source must be an ordinary directory")
    if git(repo, "rev-parse", "--show-toplevel") != str(repo.resolve(strict=True)):
        raise QuarantineError("source must be a Git worktree root")
    if git(repo, "status", "--porcelain=v1", "--untracked-files=normal"):
        raise QuarantineError("source worktree must be clean")


def check(core: Path, candidate: Path, core_sha: str, main_sha: str,
          tested_sha: str, candidate_sha: str) -> dict:
    if any(not SHA40.fullmatch(s) for s in
           (core_sha, main_sha, tested_sha, candidate_sha)):
        raise QuarantineError("SHA inputs must be exact lowercase 40-hex IDs")
    if core.resolve() == candidate.resolve():
        raise QuarantineError("Core and Agent must be independent worktrees")
    root(core)
    root(candidate)
    if git(core, "symbolic-ref", "--short", "HEAD") != "main":
        raise QuarantineError("Core source is not on main")
    if git(core, "rev-parse", "HEAD") != core_sha:
        raise QuarantineError("Core main SHA differs")
    if git(candidate, "rev-parse", "HEAD") != candidate_sha:
        raise QuarantineError("candidate SHA differs")
    if git(candidate, "symbolic-ref", "--short", "HEAD") == "main":
        raise QuarantineError("candidate must not be a local main branch")
    parents = git(candidate, "rev-list", "--parents", "-n", "1", "HEAD").split()
    if parents != [candidate_sha, main_sha]:
        raise QuarantineError("candidate must be one commit directly on Agent main")
    git(candidate, "merge-base", "--is-ancestor", main_sha, tested_sha)
    if git(candidate, "show", f"HEAD:gaudere.ref") != core_sha:
        raise QuarantineError("candidate pin differs from Core main")
    if git(candidate, "show", f"{tested_sha}:gaudere.ref") != core_sha:
        raise QuarantineError("tested Agent pin differs from Core main")
    if git(candidate, "ls-files", "--", ".forgejo/workflows"):
        raise QuarantineError("active Forgejo workflow is tracked in candidate")
    # Tested commit must contain the workflow that was deliberately omitted.
    if not git(candidate, "show", f"{tested_sha}:{WORKFLOW}"):
        raise QuarantineError("tested active workflow not found")
    changed = git(candidate, "diff", "--name-status", tested_sha, candidate_sha,
                  "--", ".").splitlines()
    if changed != ["D\t" + WORKFLOW]:
        raise QuarantineError("candidate differs from tested tree beyond workflow removal")
    # Recheck heads and worktree after inspection.
    if git(candidate, "rev-parse", "HEAD") != candidate_sha:
        raise QuarantineError("candidate HEAD changed during review")
    if git(core, "rev-parse", "HEAD") != core_sha:
        raise QuarantineError("Core HEAD changed during review")
    root(core)
    root(candidate)
    return {
        "schema": "gaudere.m4-agent-no-ci-promotion-review.v1",
        "status": "CANDIDATE_QUARANTINED_SOURCE_ONLY_NOT_PROMOTED",
        "core_main_sha": core_sha,
        "baseline_agent_main_sha": main_sha,
        "historically_tested_agent_sha": tested_sha,
        "new_agent_candidate_sha": candidate_sha,
        "new_agent_pins_core_sha": True,
        "candidate_equals_tested_except_removed_workflow": True,
        "candidate_has_active_forgejo_workflow": False,
        "forgejo_remote_heads_verified_by_this_tool": False,
        "historical_m3_tests_transferable_to_new_commit": False,
        "new_candidate_build_tested": False,
        "source_main_promoted": False,
        "ci_approved": False,
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--core", type=Path, required=True)
    p.add_argument("--agent", type=Path, required=True)
    p.add_argument("--core-sha", required=True)
    p.add_argument("--baseline-agent-sha", required=True)
    p.add_argument("--tested-agent-sha", required=True)
    p.add_argument("--candidate-agent-sha", required=True)
    args = p.parse_args()
    try:
        print(json.dumps(check(args.core, args.agent,
                               args.core_sha, args.baseline_agent_sha,
                               args.tested_agent_sha, args.candidate_agent_sha),
                         indent=2, sort_keys=True))
    except (QuarantineError, OSError):
        print("M4 NO-CI CANDIDATE: NOGO (source provenance)", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
