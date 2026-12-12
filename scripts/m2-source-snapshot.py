#!/usr/bin/env python3
"""Create deterministic, offline Core/Agent source archives from clean Git trees.

Private local build evidence only. Does not clone/fetch, run builds or access
any containers. The output folder must already exist and be EMPTY.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

SHA = re.compile(r"[0-9a-f]{40}\Z")
PREFLIGHT = Path(__file__).with_name("m2-source-pair-preflight.py")


def _git(repo: Path, *args: str) -> str:
    r = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=30, check=False,
    )
    if r.returncode:
        raise ValueError(f"Git inspection failed for {repo.name} ({args[0]})")
    return r.stdout.strip()


def _inspect_tracked_entries(repo: Path) -> int:
    result = subprocess.run(
        ["git", "-C", str(repo), "ls-files", "-s", "-z"], capture_output=True,
        timeout=30, check=False,
    )
    if result.returncode:
        raise ValueError(f"cannot list indexed files in {repo.name}")
    count = 0
    for entry in result.stdout.split(b"\0"):
        if not entry:
            continue
        header, sep, path = entry.partition(b"\t")
        if not sep or not path:
            raise ValueError("unexpected Git index entry")
        mode = header.split(b" ", 1)[0]
        if mode not in (b"100644", b"100755"):
            raise ValueError("symlinks, submodules and special Git entries are not exportable")
        count += 1
    if not count:
        raise ValueError("source repository contains no indexed files")
    return count


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for buf in iter(lambda: f.read(1024 * 1024), b""):
            h.update(buf)
    return h.hexdigest()


def _export(repo: Path, archive: Path, revision: str) -> dict:
    file_count = _inspect_tracked_entries(repo)
    result = subprocess.run(
        ["git", "-C", str(repo), "archive", "--format=tar",
         f"--output={archive}", revision],
        capture_output=True, timeout=90, check=False,
    )
    if result.returncode:
        raise ValueError(f"Git archive failed for {repo.name}")
    members_count = 0
    with tarfile.open(archive, "r:") as tar:
        for m in tar:
            p = PurePosixPath(m.name)
            if p.is_absolute() or ".." in p.parts:
                raise ValueError("archive contains an unsafe path")
            if not (m.isfile() or m.isdir()):
                raise ValueError("archive contains a link or unsupported entry")
            members_count += int(m.isfile())
    if not members_count:
        raise ValueError("empty source archive")
    return {
        "commit": _git(repo, "rev-parse", f"{revision}^{{commit}}"),
        "tree": _git(repo, "rev-parse", f"{revision}^{{tree}}"),
        "indexed_files": file_count,
        "archive": archive.name,
        "archive_bytes": archive.stat().st_size,
        "archive_sha256": _sha256_file(archive),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", type=Path, required=True)
    parser.add_argument("--agent", type=Path, required=True)
    parser.add_argument("--core-sha", required=True)
    parser.add_argument("--agent-sha", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if not SHA.fullmatch(args.core_sha) or not SHA.fullmatch(args.agent_sha):
        parser.error("two full, lowercase Git SHA1 commit IDs are required")

    if os.geteuid() == 0:
        print("M2 SNAPSHOT: NOGO (refuse privileged execution)", file=sys.stderr)
        return 2

    try:
        # The validated preflight is the sole source-pair/pin policy.
        result = subprocess.run(
            [sys.executable, str(PREFLIGHT), "--core", str(args.core),
             "--agent", str(args.agent), "--core-sha", args.core_sha,
             "--agent-sha", args.agent_sha],
            capture_output=True, timeout=60, check=False,
        )
        if result.returncode:
            raise ValueError("source pair failed the M2 revision/pin/clean-tree gate")
        out = args.output_dir
        if out.is_symlink() or not out.is_dir():
            raise ValueError("output must be an existing non-symlink directory")
        out = out.resolve(strict=True)
        core = args.core.resolve(strict=True)
        agent = args.agent.resolve(strict=True)
        if out == core or out == agent or out.is_relative_to(core) or out.is_relative_to(agent):
            raise ValueError("output cannot be inside either source repository")
        if core.is_relative_to(out) or agent.is_relative_to(out):
            raise ValueError("output cannot contain the sources")
        if any(out.iterdir()):
            raise ValueError("output must be empty")
        _inspect_tracked_entries(core)
        _inspect_tracked_entries(agent)

        # Stage privately. The manifest is installed LAST: it is the
        # completion marker, not a declaration of successful CI/build.
        with tempfile.TemporaryDirectory(prefix=".m2-export-", dir=out) as stage_name:
            stage = Path(stage_name)
            os.chmod(stage, 0o700)
            source = {
                "core": _export(core, stage / "core-src.tar", args.core_sha),
                "agent": _export(agent, stage / "agent-src.tar", args.agent_sha),
            }
            if (source["core"]["commit"] != args.core_sha
                or source["agent"]["commit"] != args.agent_sha
                or _git(core, "rev-parse", "HEAD") != args.core_sha
                or _git(agent, "rev-parse", "HEAD") != args.agent_sha):
                raise ValueError("source commit changed during export")
            payload = {
                "schema": "gaudere.source-snapshot.v1",
                "status": "OFFLINE_SOURCE_EXPORT_ONLY",
                "sources": source,
                "agent_pinned_core_sha": args.core_sha,
                "forgejo_remote_verified": False,
                "fedora_build_passed": False,
                "runtime_abi_verified": False,
                "production_approved": False,
            }
            manifest = stage / "source-snapshot.json"
            manifest.write_text(json.dumps(payload, sort_keys=True, indent=2) + "\n")
            os.chmod(manifest, 0o600)
            for name in ("core-src.tar", "agent-src.tar"):
                target = out / name
                (stage / name).rename(target)
                os.chmod(target, 0o600)
            manifest.rename(out / manifest.name)
        print(json.dumps(payload, sort_keys=True, indent=2))
    except (OSError, ValueError, subprocess.TimeoutExpired, tarfile.TarError) as exc:
        # Do not log paths, code, Git remote URLs, or other sensitive material.
        print(f"M2 SNAPSHOT: NOGO ({str(exc)[:180]})", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
