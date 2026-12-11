#!/usr/bin/env python3
"""Read-only ELF dependency evidence for the Fedora build-to-runtime boundary.

This tool does not execute, link, install, or deploy the inspected binaries.
It does not claim that a Fedora target actually satisfies their requirements.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

_SHA = re.compile(r"[0-9a-f]{40}\Z")
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_FEDORA = re.compile(r"[0-9]{2,3}\Z")
_NEEDED = re.compile(r"\(NEEDED\)\s+Shared library:\s+\[([^\]]+)\]")
_RPATH = re.compile(r"\((?:RPATH|RUNPATH)\)\s+Library (?:rpath|runpath):\s+\[([^\]]+)\]")
_INTERPRETER = re.compile(r"Requesting program interpreter:\s*([^\]]+)\]")
_REQUIRED_SYMBOL = re.compile(r"\bName:\s+([A-Za-z][A-Za-z0-9_.-]*)")


def _readelf(*arguments: str) -> str:
    result = subprocess.run(
        ["readelf", "--wide", *arguments],
        check=False,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        timeout=30,
    )
    if result.returncode:
        raise ValueError(f"readelf inspection failed: {result.stderr.strip()[:240]}")
    return result.stdout


def _header_value(header: str, name: str) -> str:
    match = re.search(r"^\s*" + re.escape(name) + r":\s*(.+)$", header, re.M)
    if not match:
        raise ValueError(f"missing ELF header field {name}")
    return match.group(1).strip()


def _inspect(path: Path) -> dict:
    if path.is_symlink():
        raise ValueError("symlink artifacts are not accepted")
    entry = path.stat()
    if not stat.S_ISREG(entry.st_mode):
        raise ValueError("artifact must be a regular file")
    if entry.st_size == 0:
        raise ValueError("artifact is empty")

    header = _readelf("-h", str(path))
    dynamic = _readelf("-d", str(path))
    program = _readelf("-l", str(path))
    versions = _readelf("--version-info", str(path))

    # Version definitions are *provided* symbols; only GNU version needs
    # describe what this ELF expects from external libraries.
    needs_section = versions.partition("Version needs section")[2]
    needs = sorted(set(_REQUIRED_SYMBOL.findall(needs_section)))
    interpreter_match = _INTERPRETER.search(program)
    digest = hashlib.sha256()
    with path.open("rb") as artifact:
        for chunk in iter(lambda: artifact.read(1024 * 1024), b""):
            digest.update(chunk)
    return {
        "filename": path.name,  # Never publish private filesystem paths.
        "sha256": digest.hexdigest(),
        "bytes": entry.st_size,
        "class": _header_value(header, "Class"),
        "machine": _header_value(header, "Machine"),
        "type": _header_value(header, "Type"),
        "interpreter": interpreter_match.group(1) if interpreter_match else None,
        "needed": sorted(set(_NEEDED.findall(dynamic))),
        "runtime_search_paths": sorted(set(_RPATH.findall(dynamic))),
        "required_symbol_versions": needs,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-fedora", required=True, help="Fedora release declared for the target; not auto-detected")
    parser.add_argument("--core-sha", required=True, help="40-character Git commit SHA")
    parser.add_argument("--agent-sha", required=True, help="40-character Git commit SHA")
    parser.add_argument("--image-digest", required=True, help="OCI image digest, collected independently")
    parser.add_argument("artifacts", nargs="+", type=Path, help="ELF binaries to inspect without executing")
    args = parser.parse_args()
    if not _FEDORA.fullmatch(args.target_fedora):
        parser.error("--target-fedora must be a numeric Fedora release (2–3 digits)")
    if not _SHA.fullmatch(args.core_sha) or not _SHA.fullmatch(args.agent_sha):
        parser.error("core and agent revisions must be 40 lowercase hex digits")
    if not _DIGEST.fullmatch(args.image_digest):
        parser.error("--image-digest must be sha256: followed by 64 lowercase hex digits")
    if not shutil.which("readelf"):
        parser.error("readelf is required (binutils)")

    names: set[str] = set()
    artifacts = []
    try:
        for path in args.artifacts:
            if path.name in names:
                raise ValueError("duplicate artifact filename; each manifest entry needs a unique name")
            names.add(path.name)
            artifacts.append(_inspect(path))
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"inspection failed: {exc}", file=sys.stderr)
        return 2

    payload = {
        "schema": "gaudere.fedora-build-abi.v1",
        "status": "inspection-only",
        "target": {"distribution": "fedora", "release": args.target_fedora, "runtime_verified": False},
        "sources": {"core_sha": args.core_sha, "agent_sha": args.agent_sha},
        "build_image": {"digest": args.image_digest, "digest_verified_by_this_tool": False},
        "artifacts": sorted(artifacts, key=lambda a: a["filename"]),
        "remaining_gates": [
            "verify Fedora release and matching build-image digest",
            "compare ELF needed libraries and symbol versions against target runtime",
            "run isolated tests on the target distribution without production state",
            "obtain separate operator approval before any deployment",
        ],
    }
    print(json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
