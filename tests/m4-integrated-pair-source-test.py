#!/usr/bin/env python3
"""Offline synthetic M4 main+archive CI source bridge; never launches a job."""
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "m4pairbridge", ROOT / "scripts/m4-integrated-pair-source.py")
BRIDGE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BRIDGE)


def git(repo: Path, *args: str) -> str:
    out = subprocess.run(["git", "-C", str(repo), *args],
                         capture_output=True, text=True, timeout=15, check=True)
    return out.stdout.strip()


def make_repo(path: Path, core_pin: str | None = None) -> str:
    path.mkdir(mode=0o700)
    subprocess.run(["git", "init", "-q", "-b", "main", str(path)],
                   capture_output=True, check=True, timeout=10)
    (path / "README.md").write_text("Synthetic Core/Agent fixture\n")
    if core_pin is not None:
        (path / "gaudere.ref").write_text(core_pin + "\n")
    git(path, "add", ".")
    git(path, "-c", "user.name=Tester", "-c",
        "user.email=ci-test@example.invalid", "commit", "-q", "-m", "fixture")
    return git(path, "rev-parse", "HEAD")


class IntegratedPairBridgeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.core = self.root / "core"
        self.agent = self.root / "agent"
        self.core_sha = make_repo(self.core)
        self.agent_sha = make_repo(self.agent, self.core_sha)
        self.snapshot = self.root / "snapshots"
        self.snapshot.mkdir(mode=0o700)

    def verify(self, use_snapshots=False, **kwargs):
        return BRIDGE.review(kwargs.get("core", self.core),
                             kwargs.get("agent", self.agent),
                             kwargs.get("csha", self.core_sha),
                             kwargs.get("asha", self.agent_sha),
                             kwargs.get("snap", self.snapshot) if use_snapshots
                             else None)

    def export(self):
        command = [sys.executable, str(ROOT / "scripts/m2-source-snapshot.py"),
                   "--core", str(self.core), "--agent", str(self.agent),
                   "--core-sha", self.core_sha, "--agent-sha", self.agent_sha,
                   "--output-dir", str(self.snapshot)]
        result = subprocess.run(command, capture_output=True,
                                text=True, timeout=30)
        self.assertEqual(result.returncode, 0,
                         "M2 synthetic export unexpectedly failed")

    def test_exact_main_pair_passes_but_no_snapshot_and_no_ci(self):
        r = self.verify()
        self.assertEqual(r["status"], "MAIN_PAIR_MATCHES_SNAPSHOT_REQUIRED_CI_BLOCKED")
        self.assertFalse(r["source_archives_match_local_git"])
        self.assertFalse(r["runtime_build_executed"])
        self.assertFalse(r["ci_activation_approved"])
        self.assertFalse(r["forgejo_remote_verified"])

    def test_real_git_archives_match(self):
        self.export()
        r = self.verify(use_snapshots=True)
        self.assertEqual(r["status"], "MAIN_PAIR_ARCHIVES_MATCH_LOCAL_GIT_CI_BLOCKED")
        self.assertTrue(r["source_archives_match_local_git"])
        self.assertTrue(r["source_snapshot_schema_verified"])
        self.assertFalse(r["ci_go_authoritative"])

    def test_forged_snapshot_bytes_with_updated_manifest_rejected(self):
        self.export()
        tar = self.snapshot / "core-src.tar"
        original = tarfile.open(tar, "r")
        members = original.getmembers()
        self.assertTrue(members)
        with tarfile.open(self.snapshot / "altered.tar", "w") as archive:
            for entry in members:
                if entry.isfile():
                    old = original.extractfile(entry).read()
                    value = b"tampered but self-consistent" if entry.name == "README.md" else old
                    entry.size = len(value)
                    archive.addfile(entry, io.BytesIO(value))
                elif entry.isdir():
                    archive.addfile(entry)
        original.close()
        (self.snapshot / "altered.tar").replace(tar)
        manifest_file = self.snapshot / "source-snapshot.json"
        m = json.loads(manifest_file.read_text())
        m["sources"]["core"]["archive_sha256"] = hashlib.sha256(tar.read_bytes()).hexdigest()
        m["sources"]["core"]["archive_bytes"] = tar.stat().st_size
        manifest_file.write_text(json.dumps(m))
        with self.assertRaisesRegex(BRIDGE.BridgeError, "exact main Git archive"):
            self.verify(use_snapshots=True)

    def test_forged_manifest_tree_rejected(self):
        self.export()
        path = self.snapshot / "source-snapshot.json"
        m = json.loads(path.read_text())
        m["sources"]["core"]["tree"] = "0" * 40
        path.write_text(json.dumps(m))
        with self.assertRaisesRegex(BRIDGE.BridgeError, "tree disagrees"):
            self.verify(use_snapshots=True)

    def test_archive_sha_mismatch_rejected(self):
        self.export()
        with (self.snapshot / "core-src.tar").open("ab") as f:
            f.write(b"altered")
        with self.assertRaises(BRIDGE.BridgeError):
            self.verify(use_snapshots=True)

    def test_modified_snapshot_commit_rejected(self):
        self.export()
        path = self.snapshot / "source-snapshot.json"
        m = json.loads(path.read_text())
        m["sources"]["core"]["commit"] = "0" * 40
        path.write_text(json.dumps(m))
        with self.assertRaises(BRIDGE.BridgeError):
            self.verify(use_snapshots=True)

    def test_bad_core_commit(self):
        with self.assertRaises(BRIDGE.BridgeError):
            self.verify(csha="0" * 40)

    def test_bad_agent_commit(self):
        with self.assertRaises(BRIDGE.BridgeError):
            self.verify(asha="0" * 40)

    def test_malformed_sha(self):
        with self.assertRaises(BRIDGE.BridgeError):
            self.verify(csha="HEAD")

    def test_dirty_main_rejected(self):
        (self.agent / "README.md").write_text("dirty\n")
        with self.assertRaises(BRIDGE.BridgeError):
            self.verify()

    def test_feature_branch_rejected(self):
        git(self.agent, "checkout", "-q", "-b", "work")
        with self.assertRaises(BRIDGE.BridgeError):
            self.verify()

    def test_detached_head_rejected(self):
        git(self.agent, "checkout", "-q", "--detach")
        with self.assertRaises(BRIDGE.BridgeError):
            self.verify()

    def test_missing_source_repo(self):
        with self.assertRaises(BRIDGE.BridgeError):
            self.verify(core=self.root / "absent")

    def test_same_repository_rejected(self):
        with self.assertRaises(BRIDGE.BridgeError):
            self.verify(agent=self.core)

    def test_snapshot_mode_not_private(self):
        self.export()
        self.snapshot.chmod(0o755)
        with self.assertRaises(BRIDGE.BridgeError):
            self.verify(use_snapshots=True)

    def test_snapshot_symlink_rejected(self):
        self.export()
        alias = self.root / "alias"
        alias.symlink_to(self.snapshot, target_is_directory=True)
        with self.assertRaises(BRIDGE.BridgeError):
            self.verify(use_snapshots=True, snap=alias)

    def test_empty_snapshot_rejected(self):
        with self.assertRaises(BRIDGE.BridgeError):
            self.verify(use_snapshots=True)

    def test_different_agent_pin_rejected(self):
        (self.agent / "gaudere.ref").write_text("0" * 40 + "\n")
        git(self.agent, "add", "gaudere.ref")
        git(self.agent, "-c", "user.name=Tester", "-c",
            "user.email=ci-test@example.invalid", "commit", "-q", "-m", "wrong pin")
        with self.assertRaises(BRIDGE.BridgeError):
            self.verify(asha=git(self.agent, "rev-parse", "HEAD"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
