#!/usr/bin/env python3
"""Synthetic M3 offline snapshot contract tests: no Podman, build or network."""
from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/m3-offline-build.py"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class BuildFromSnapshotTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.snapshot = root / "snapshot"
        self.work = root / "work"
        self.snapshot.mkdir(mode=0o700)
        self.work.mkdir(mode=0o700)
        self.core_sha = "a" * 40
        self.agent_sha = "b" * 40
        self.manifest = {
            "schema": "gaudere.source-snapshot.v1",
            "status": "OFFLINE_SOURCE_EXPORT_ONLY",
            "agent_pinned_core_sha": self.core_sha,
            "forgejo_remote_verified": False,
            "fedora_build_passed": False,
            "runtime_abi_verified": False,
            "production_approved": False,
            "sources": {}
        }
        self.make_tar("core", "src/core.hpp", b"struct A {};", self.core_sha)
        self.make_tar("agent", "src/agent.cpp", b"int x = 1;", self.agent_sha)
        self.make_tar_with_agent_pin()
        self.save_manifest()

    def make_tar(self, label, name, contents, git_sha, kind=tarfile.REGTYPE):
        f = self.snapshot / f"{label}-src.tar"
        with tarfile.open(f, "w:") as t:
            entry = tarfile.TarInfo(name)
            entry.mode = 0o644
            entry.size = len(contents)
            entry.type = kind
            if kind == tarfile.SYMTYPE:
                entry.linkname = "foo"
                entry.size = 0
            t.addfile(entry, io.BytesIO(contents) if kind == tarfile.REGTYPE else None)
        raw = f.read_bytes()
        self.manifest["sources"][label] = {
            "commit": git_sha, "tree": "c" * 40, "archive": f.name,
            "archive_bytes": len(raw), "archive_sha256": digest(raw),
            "indexed_files": 1,
        }

    def make_tar_with_agent_pin(self, pin=None):
        pin = self.core_sha if pin is None else pin
        archive = self.snapshot / "agent-src.tar"
        with tarfile.open(archive, "a:") as t:
            data = (pin + "\n").encode("ascii")
            info = tarfile.TarInfo("gaudere.ref")
            info.size = len(data)
            info.mode = 0o644
            t.addfile(info, io.BytesIO(data))
        raw = archive.read_bytes()
        self.manifest["sources"]["agent"].update({
            "archive_bytes": len(raw),
            "archive_sha256": digest(raw),
            "indexed_files": 2,
        })

    def save_manifest(self):
        (self.snapshot / "source-snapshot.json").write_text(
            json.dumps(self.manifest, sort_keys=True))

    def invoke(self, *additional):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--snapshot-dir", str(self.snapshot),
             "--work-dir", str(self.work),
             "--expected-core-sha", self.core_sha,
             "--expected-agent-sha", self.agent_sha,
             *additional],
            capture_output=True, text=True, timeout=30, check=False)

    def test_preflight_succeeds_and_does_not_write(self):
        before = {p.name: p.read_bytes() for p in self.snapshot.iterdir()}
        r = self.invoke()
        self.assertEqual(r.returncode, 0, r.stderr)
        parsed = json.loads(r.stdout)
        self.assertEqual(parsed["status"], "M3_SOURCE_PREFLIGHT_PASS_NO_BUILD")
        self.assertEqual(parsed["core_sha"], self.core_sha)
        self.assertEqual(parsed["agent_sha"], self.agent_sha)
        self.assertFalse(parsed["build_performed"])
        self.assertFalse(list(self.work.iterdir()))
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.snapshot.iterdir()})

    def test_does_not_run_without_image_digest(self):
        r = self.invoke("--run")
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(list(self.work.iterdir()))

    def test_rejects_modified_tar(self):
        with (self.snapshot / "core-src.tar").open("ab") as f:
            f.write(b"changed")
        self.assertNotEqual(self.invoke().returncode, 0)

    def test_rejects_agent_pin_mismatch_inside_archive(self):
        self.make_tar("agent", "src/agent.cpp", b"int x = 1;", self.agent_sha)
        self.make_tar_with_agent_pin("d" * 40)
        self.save_manifest()
        self.assertNotEqual(self.invoke().returncode, 0)

    def test_rejects_other_agent_revision_even_with_valid_archives(self):
        self.agent_sha = "d" * 40  # caller expects a different Forgejo commit
        self.assertNotEqual(self.invoke().returncode, 0)

    def test_rejects_mismatched_pin(self):
        self.manifest["agent_pinned_core_sha"] = "d" * 40
        self.save_manifest()
        self.assertNotEqual(self.invoke().returncode, 0)

    def test_rejects_false_approval(self):
        self.manifest["production_approved"] = True
        self.save_manifest()
        self.assertNotEqual(self.invoke().returncode, 0)

    def test_rejects_symlink_member(self):
        self.make_tar("agent", "src/symlink", b"", self.agent_sha, tarfile.SYMTYPE)
        self.save_manifest()
        self.assertNotEqual(self.invoke().returncode, 0)

    def test_rejects_traversal_member(self):
        self.make_tar("core", "../outside", b"evil", self.core_sha)
        self.save_manifest()
        self.assertNotEqual(self.invoke().returncode, 0)

    def test_rejects_duplicate_filename_with_manifest_file_count(self):
        f = self.snapshot / "core-src.tar"
        with tarfile.open(f, "w:") as t:
            for _ in range(2):
                info = tarfile.TarInfo("x.txt")
                info.size = 1
                t.addfile(info, io.BytesIO(b"x"))
        raw = f.read_bytes()
        self.manifest["sources"]["core"]["archive_bytes"] = len(raw)
        self.manifest["sources"]["core"]["archive_sha256"] = digest(raw)
        self.manifest["sources"]["core"]["indexed_files"] = 2
        self.save_manifest()
        self.assertNotEqual(self.invoke().returncode, 0)

    def test_rejects_nonempty_output_without_removing_it(self):
        marker = self.work / "marker"
        marker.write_text("KEEP")
        self.assertNotEqual(self.invoke().returncode, 0)
        self.assertEqual(marker.read_text(), "KEEP")

    def test_rejects_symlink_work_dir(self):
        symlink = self.work.parent / "symlink-work"
        symlink.symlink_to(self.work)
        self.work = symlink
        self.assertNotEqual(self.invoke().returncode, 0)

    def test_rejects_overlapping_paths(self):
        self.work = self.snapshot
        self.assertNotEqual(self.invoke().returncode, 0)

    def test_rejects_bad_permissions(self):
        self.work.chmod(0o755)
        self.assertNotEqual(self.invoke().returncode, 0)

    def test_does_not_expose_host_paths_in_preflight_output(self):
        r = self.invoke()
        self.assertEqual(r.returncode, 0)
        self.assertNotIn(str(self.snapshot), r.stdout)
        self.assertNotIn(str(self.work), r.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
