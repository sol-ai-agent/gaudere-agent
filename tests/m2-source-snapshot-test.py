#!/usr/bin/env python3
"""Offline synthetic regression suite for deterministic M2 source exports."""

import hashlib
import json
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/m2-source-snapshot.py"


def run(*cmd):
    return subprocess.run(list(map(str, cmd)), capture_output=True, text=True, check=False)


class SourceSnapshotTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.core = root / "core"
        self.agent = root / "agent"
        self.output = root / "out"
        self.output.mkdir()
        self.core_sha = self.init_repo(self.core, {"src/core.hpp": "struct Core {};"})
        self.agent_sha = self.init_repo(
            self.agent,
            {"gaudere.ref": self.core_sha + "\n", "src/agent.cpp": "int agent() { return 1; }"},
        )

    @staticmethod
    def init_repo(path, files):
        path.mkdir()
        r = run("git", "-C", path, "init", "-q")
        assert r.returncode == 0, r.stderr
        for name, value in files.items():
            f = path / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(value)
        for args in (
            ("add", "-A"),
            ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
             "commit", "-qm", "Synthetic source snapshot"),
        ):
            r = run("git", "-C", path, *args)
            assert r.returncode == 0, r.stderr
        r = run("git", "-C", path, "rev-parse", "HEAD")
        assert r.returncode == 0, r.stderr
        return r.stdout.strip()

    def invoke(self, *, out=None, core=None, agent=None, core_sha=None, agent_sha=None):
        return run(
            sys.executable, SCRIPT, "--core", core or self.core,
            "--agent", agent or self.agent,
            "--core-sha", core_sha or self.core_sha,
            "--agent-sha", agent_sha or self.agent_sha,
            "--output-dir", out or self.output,
        )

    def test_exports_pair_with_matching_manifest_and_no_git_directory(self):
        r = self.invoke()
        self.assertEqual(r.returncode, 0, r.stderr)
        payload = json.loads(r.stdout)
        self.assertEqual(payload["schema"], "gaudere.source-snapshot.v1")
        self.assertFalse(payload["forgejo_remote_verified"])
        self.assertFalse(payload["fedora_build_passed"])
        self.assertFalse(payload["runtime_abi_verified"])
        self.assertFalse(payload["production_approved"])
        self.assertEqual(payload["agent_pinned_core_sha"], self.core_sha)
        self.assertEqual({p.name for p in self.output.iterdir()},
                         {"source-snapshot.json", "agent-src.tar", "core-src.tar"})
        self.assertEqual(json.loads((self.output/"source-snapshot.json").read_text()), payload)
        for label in ("core", "agent"):
            meta = payload["sources"][label]
            p = self.output / meta["archive"]
            self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), meta["archive_sha256"])
            self.assertEqual(p.stat().st_size, meta["archive_bytes"])
            with tarfile.open(p) as t:
                members = t.getnames()
            self.assertTrue(members)
            self.assertFalse(any(".git" in m.split("/") for m in members))
        self.assertNotIn(str(self.core), r.stdout)
        self.assertNotIn(str(self.agent), r.stdout)

    def test_snapshot_is_reproducible_in_separate_empty_folders(self):
        out2 = self.output.parent / "out2"
        out2.mkdir()
        first, second = self.invoke(), self.invoke(out=out2)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(first.stdout, second.stdout)
        for name in ("core-src.tar", "agent-src.tar", "source-snapshot.json"):
            self.assertEqual((self.output/name).read_bytes(), (out2/name).read_bytes())

    def test_fails_closed_on_dirty_source(self):
        (self.core/"untracked").write_text("dirty")
        self.assertEqual(self.invoke().returncode, 2)
        self.assertFalse(list(self.output.iterdir()))

    def test_fails_closed_on_mismatched_pin(self):
        (self.agent/"gaudere.ref").write_text("a" * 40 + "\n")
        self.agent_sha = self.init_commit(self.agent)
        self.assertEqual(self.invoke().returncode, 2)
        self.assertFalse(list(self.output.iterdir()))

    @staticmethod
    def init_commit(repo):
        r = run("git", "-C", repo, "add", "-A")
        assert r.returncode == 0
        r = run("git", "-C", repo, "-c", "user.name=Fixture",
                "-c", "user.email=fixture@example.invalid",
                "commit", "-qm", "Change pin")
        assert r.returncode == 0
        r = run("git", "-C", repo, "rev-parse", "HEAD")
        assert r.returncode == 0
        return r.stdout.strip()

    def test_fails_on_incorrect_explicit_sha(self):
        r = self.invoke(agent_sha="a" * 40)
        self.assertEqual(r.returncode, 2)
        self.assertFalse(list(self.output.iterdir()))

    def test_fails_if_output_is_not_empty(self):
        (self.output/"keep").write_text("never delete")
        self.assertEqual(self.invoke().returncode, 2)
        self.assertEqual((self.output/"keep").read_text(), "never delete")

    def test_rejects_output_inside_source(self):
        nested = self.agent/"build-output"
        nested.mkdir()
        r = self.invoke(out=nested)
        self.assertEqual(r.returncode, 2)
        self.assertFalse(list(nested.iterdir()))

    def test_rejects_symlink_output(self):
        link = self.output.parent/"output-link"
        link.symlink_to(self.output)
        self.assertEqual(self.invoke(out=link).returncode, 2)

    def test_rejects_tracked_symlink_in_source(self):
        link = self.core/"external-link"
        link.symlink_to("src/core.hpp")
        self.core_sha = self.init_commit(self.core)
        self.assertEqual(self.invoke().returncode, 2)
        self.assertFalse(list(self.output.iterdir()))

    def test_rejects_missing_output(self):
        other = self.output.parent/"not-created"
        self.assertEqual(self.invoke(out=other).returncode, 2)
        self.assertFalse(other.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
