#!/usr/bin/env python3
"""Read-only, offline bridge from clean canonical Core/Agent main to M3 archives.

No Git network access, cloning, archive export, container execution or CI GO.
A valid snapshot is additionally compared BYTE-FOR-BYTE with local Git archive
for the exact selected main commits, not merely with its own JSON claims.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


class BridgeError(ValueError):
    pass


def load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / filename)
    if spec is None or spec.loader is None:
        raise BridgeError("local source gate module unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def git_archive_digest(repo: Path, sha: str) -> str:
    """Hash a local, exact-commit Git archive without writing/exposing sources."""
    try:
        proc = subprocess.Popen(
            ["git", "-C", str(repo), "archive", "--format=tar", sha],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
        digest = hashlib.sha256()
        assert proc.stdout is not None
        with proc.stdout:
            for chunk in iter(lambda: proc.stdout.read(1024 * 1024), b""):
                digest.update(chunk)
        if proc.wait(timeout=45) != 0:
            raise BridgeError("Git archive generation failed")
        return digest.hexdigest()
    except (OSError, subprocess.TimeoutExpired) as exc:
        if "proc" in locals() and proc.poll() is None:
            proc.kill()
            proc.wait()
        raise BridgeError("Git archive inspection failed") from exc


def review(core: Path, agent: Path, core_sha: str, agent_sha: str,
           snapshot_dir: Path | None = None) -> dict:
    gate = load("m4_main_source", "m4-main-source-gate.py")
    m3 = load("m3_archive_verify", "m3-offline-build.py")
    try:
        source = gate.check(core, agent, core_sha, agent_sha)
    except (gate.GateError, OSError) as exc:
        raise BridgeError("main source pair failed exact clean pin gate") from exc

    report = {
        "schema": "gaudere.m4-integrated-pair-source.v1",
        "status": "MAIN_PAIR_MATCHES_SNAPSHOT_REQUIRED_CI_BLOCKED",
        "core_main_sha": core_sha,
        "agent_main_sha": agent_sha,
        "agent_pinned_core_sha": source["agent_pinned_core_sha"],
        "both_main_worktrees_clean": True,
        "source_archives_match_local_git": False,
        "source_snapshot_schema_verified": False,
        "forgejo_remote_verified": False,
        "runtime_build_executed": False,
        "image_available_on_runner_verified": False,
        "job_isolation_verified": False,
        "ci_go_authoritative": False,
        "ci_activation_approved": False,
        "next_stage": "Use m2-source-snapshot.py on these exact clean trees; rerun with --snapshot-dir; build with m3-offline-build.py only in a separately qualified isolated OCI environment.",
    }
    if snapshot_dir is None:
        return report

    try:
        snapshot = m3.guarded_dir(snapshot_dir, "snapshot directory")
        if (snapshot == core.resolve() or snapshot == agent.resolve()
                or snapshot.is_relative_to(core.resolve())
                or snapshot.is_relative_to(agent.resolve())
                or core.resolve().is_relative_to(snapshot)
                or agent.resolve().is_relative_to(snapshot)):
            raise BridgeError("source and archive directory may not overlap")
        manifest = m3.verify_snapshot(snapshot)
    except (m3.Rejected, OSError, ValueError) as exc:
        raise BridgeError("snapshot verification failed") from exc

    for name, repo, commit in (("core", core, core_sha),
                               ("agent", agent, agent_sha)):
        observed = manifest["sources"][name]
        if observed["commit"] != commit:
            raise BridgeError("source snapshot commit does not match main")
        try:
            actual_tree = gate.git(repo, "rev-parse", "HEAD^{tree}")
        except gate.GateError as exc:
            raise BridgeError("source tree cannot be inspected") from exc
        if observed["tree"] != actual_tree:
            raise BridgeError("snapshot Git tree disagrees with main")
        if git_archive_digest(repo, commit) != observed["archive_sha256"]:
            raise BridgeError("snapshot archive does not equal exact main Git archive")

    report["status"] = "MAIN_PAIR_ARCHIVES_MATCH_LOCAL_GIT_CI_BLOCKED"
    report["source_archives_match_local_git"] = True
    report["source_snapshot_schema_verified"] = True
    report["next_stage"] = ("Compile/test verified archives only after OCI runner image, "
                            "job isolation and separate CI GO are qualified.")
    return report


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--core", type=Path, required=True)
    p.add_argument("--agent", type=Path, required=True)
    p.add_argument("--core-sha", required=True)
    p.add_argument("--agent-sha", required=True)
    p.add_argument("--snapshot-dir", type=Path)
    args = p.parse_args()
    try:
        print(json.dumps(review(args.core, args.agent,
                                args.core_sha, args.agent_sha,
                                args.snapshot_dir), indent=2, sort_keys=True))
    except (BridgeError, OSError, ValueError):
        # No private paths, Git remotes, contents, secret-bearing stderr.
        print("M4 INTEGRATED PAIR: NOGO (source/snapshot gate)", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
