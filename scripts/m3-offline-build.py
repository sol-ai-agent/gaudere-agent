#!/usr/bin/env python3
"""Build a verified Core/Agent snapshot *inside an already isolated* Fedora OCI.

Default is READ-ONLY preflight; --run explicitly opts into compiling. Podman
network=none, rootless UID, SELinux, image digest and mounted paths are the
caller's responsibility, not claims made by this source-only program.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tarfile

HEX40 = re.compile(r"[0-9a-f]{40}\Z")
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
MAX_FILES = 100_000
MAX_BYTES = 2 * 1024**3


class Rejected(Exception):
    pass


def fail(reason: str) -> None:
    raise Rejected(reason)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def guarded_dir(path: Path, label: str) -> Path:
    if path.is_symlink() or not path.is_dir():
        fail(f"{label} must be an existing directory, not a symlink")
    resolved = path.resolve(strict=True)
    metadata = resolved.stat()
    if metadata.st_uid != os.geteuid() or stat.S_IMODE(metadata.st_mode) != 0o700:
        fail(f"{label} must belong to the unprivileged user with mode 0700")
    return resolved


def inspect_tar(path: Path, expected_count: int) -> list[tarfile.TarInfo]:
    entries: list[tarfile.TarInfo] = []
    seen: set[str] = set()
    total = 0
    files = 0
    with tarfile.open(path, "r:") as archive:
        for member in archive:
            posix = PurePosixPath(member.name)
            if (not member.name or posix.is_absolute()
                    or ".." in posix.parts or "\\" in member.name
                    or ".git" in posix.parts or member.name in seen):
                fail("archive contains an unsafe or duplicate member")
            if not (member.isfile() or member.isdir()):
                fail("archive contains non-regular entries")
            seen.add(member.name)
            if member.isfile():
                if member.size < 0:
                    fail("archive contains a negative file size")
                files += 1
                total += member.size
                if total > MAX_BYTES or files > MAX_FILES:
                    fail("archive content exceeds the declared safety ceiling")
            entries.append(member)
    if files != expected_count or not files:
        fail("archive file count disagrees with provenance manifest")
    return entries


def verify_snapshot(folder: Path) -> dict:
    try:
        manifest = json.loads((folder / "source-snapshot.json").read_text())
    except (OSError, ValueError) as exc:
        fail("invalid or missing snapshot manifest")
    if not isinstance(manifest, dict):
        fail("snapshot manifest must be a JSON object")
    if manifest.get("schema") != "gaudere.source-snapshot.v1":
        fail("unsupported source snapshot schema")
    if manifest.get("status") != "OFFLINE_SOURCE_EXPORT_ONLY":
        fail("source export status must remain offline-only")
    for marker in ("forgejo_remote_verified", "fedora_build_passed",
                   "runtime_abi_verified", "production_approved"):
        if manifest.get(marker) is not False:
            fail("snapshot asserts an unsupported approval or verification")
    sources = manifest.get("sources")
    if not isinstance(sources, dict) or set(sources) != {"core", "agent"}:
        fail("snapshot must contain exactly Core and Agent")
    pin = manifest.get("agent_pinned_core_sha")
    if not isinstance(pin, str) or not HEX40.fullmatch(pin):
        fail("invalid pinned Core revision")

    for label in ("core", "agent"):
        entry = sources[label]
        if not isinstance(entry, dict):
            fail("invalid source entry")
        for field in ("commit", "tree"):
            value = entry.get(field)
            if not isinstance(value, str) or not HEX40.fullmatch(value):
                fail("invalid Git identifier in manifest")
        archive_digest = entry.get("archive_sha256")
        if not isinstance(archive_digest, str) or not HEX64.fullmatch(archive_digest):
            fail("invalid archive digest")
        filename = f"{label}-src.tar"
        if entry.get("archive") != filename:
            fail("unexpected archive filename")
        archive = folder / filename
        if archive.is_symlink() or not archive.is_file():
            fail("source archive missing or symlinked")
        archive_bytes = entry.get("archive_bytes")
        if not isinstance(archive_bytes, int) or archive_bytes < 1:
            fail("invalid archive size")
        if archive.stat().st_size != archive_bytes:
            fail("archive byte count changed")
        if sha256(archive) != entry["archive_sha256"]:
            fail("source archive digest mismatch")
        if not isinstance(entry.get("indexed_files"), int) or entry["indexed_files"] < 1:
            fail("invalid tracked source file count")
        inspect_tar(archive, entry["indexed_files"])
    if manifest["agent_pinned_core_sha"] != sources["core"]["commit"]:
        fail("Agent pin differs from Core source commit")
    with tarfile.open(folder / "agent-src.tar", "r:") as archive:
        try:
            member = archive.getmember("gaudere.ref")
        except KeyError:
            fail("Agent source is missing its pinned Core reference")
        if not member.isfile() or member.size > 128:
            fail("Agent pin entry is invalid")
        stream = archive.extractfile(member)
        if stream is None:
            fail("Agent pin entry cannot be read")
        observed = stream.read()
        core_sha = sources["core"]["commit"].encode("ascii")
        if observed not in (core_sha, core_sha + b"\n", core_sha + b"\r\n"):
            fail("Agent source pin differs from Core commit")
    return manifest


def unpack_verified(archive: Path, destination: Path) -> None:
    destination.mkdir(mode=0o700)
    # Never extract using root or tarfile.extractall. All objects are regular.
    with tarfile.open(archive, "r:") as stream:
        for entry in stream:
            rel = PurePosixPath(entry.name)
            target = destination.joinpath(*rel.parts)
            if entry.isdir():
                target.mkdir(parents=True, exist_ok=True, mode=0o700)
                continue
            target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            source = stream.extractfile(entry)
            if source is None:
                fail("cannot open source member")
            with target.open("xb") as out:
                shutil.copyfileobj(source, out)
            os.chmod(target, 0o700 if entry.mode & 0o111 else 0o600)


def call(command: list[str], cwd: Path, env: dict[str, str], logfile: Path) -> None:
    with logfile.open("ab") as log:
        log.write(("CMD=" + command[0] + "\n").encode())
        log.flush()
        result = subprocess.run(command, cwd=cwd, env=env, stdout=log,
                                stderr=subprocess.STDOUT, check=False)
    if result.returncode:
        fail(f"offline build stage {command[0]} failed; inspect private build log")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot-dir", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--expected-core-sha", required=True)
    parser.add_argument("--expected-agent-sha", required=True)
    parser.add_argument("--run", action="store_true",
                        help="actually compile in the prepared isolated container")
    parser.add_argument("--image-digest", default="",
                        help="OCI image digest, independently supplied by Max")
    args = parser.parse_args()
    if os.geteuid() == 0:
        print("M3 NOGO: root execution forbidden", file=sys.stderr)
        return 2
    try:
        snapshots = guarded_dir(args.snapshot_dir, "snapshot directory")
        work = guarded_dir(args.work_dir, "build directory")
        if snapshots == work or work.is_relative_to(snapshots) or snapshots.is_relative_to(work):
            fail("source snapshots and build output cannot overlap")
        manifest = verify_snapshot(snapshots)
        for label, expected in (("core", args.expected_core_sha),
                                ("agent", args.expected_agent_sha)):
            if not HEX40.fullmatch(expected):
                fail("expected Git revision must be full lowercase SHA1")
            if manifest["sources"][label]["commit"] != expected:
                fail("source snapshot revision differs from approved build pair")
        if any(work.iterdir()):
            fail("build directory must be empty")
        if not args.run:
            print(json.dumps({
                "status": "M3_SOURCE_PREFLIGHT_PASS_NO_BUILD",
                "core_sha": manifest["sources"]["core"]["commit"],
                "agent_sha": manifest["sources"]["agent"]["commit"],
                "build_performed": False,
                "image_digest_verified": False
            }, sort_keys=True))
            return 0
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", args.image_digest):
            fail("--run requires an independently supplied complete OCI image digest")
        tools = ("autoreconf", "make", "pkg-config", "g++")
        if any(shutil.which(x) is None for x in tools):
            fail("missing C++/Autotools dependencies inside OCI builder")

        # Minimal environment: do not inherit credentials, proxy, container socket,
        # Git configuration or ephemeral provider tokens from the launcher.
        for label in ("core", "agent"):
            unpack_verified(snapshots / f"{label}-src.tar", work / f"{label}-src")
        prefix = work / "prefix"
        prefix.mkdir(mode=0o700)
        (work / "home").mkdir(mode=0o700)
        env = {
            "PATH": "/usr/bin:/bin",
            "HOME": str(work / "home"),
            "LANG": "C",
            "LC_ALL": "C",
            "PKG_CONFIG_PATH": f"{prefix}/lib/pkgconfig:{prefix}/lib64/pkgconfig",
            "LD_LIBRARY_PATH": f"{prefix}/lib:{prefix}/lib64",
        }
        log = work / "m3-build-private.log"
        for label in ("core", "agent"):
            source = work / f"{label}-src"
            build = work / f"{label}-build"
            build.mkdir(mode=0o700)
            call(["autoreconf", "--install", "--force"], source, env, log)
            call([str(source / "configure"), f"--prefix={prefix}",
                  "CXXFLAGS=-O2 -Wall -Wextra -Wpedantic -Werror"],
                 build, env, log)
            call(["make", "--jobs=2", "check"], build, env, log)
            call(["make", "--jobs=2", "install"], build, env, log)

        result = {
            "schema": "gaudere.m3-offline-build.v1",
            "status": "CORE_AGENT_BUILD_AND_TEST_PASS_OFFLINE",
            "core_sha": manifest["sources"]["core"]["commit"],
            "agent_sha": manifest["sources"]["agent"]["commit"],
            "image_digest_supplied": args.image_digest,
            "image_digest_verified": False,
            "runtime_abi_verified": False,
            "production_approved": False,
        }
        (work / "m3-build-result.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
        print(json.dumps(result, sort_keys=True))
    except (Rejected, OSError, tarfile.TarError, subprocess.SubprocessError) as exc:
        # Never put source lines, private paths or provider credentials in errors.
        print(f"M3 NOGO: {str(exc)[:130]}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
