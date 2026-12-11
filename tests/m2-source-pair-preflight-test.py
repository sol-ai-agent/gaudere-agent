#!/usr/bin/env python3
"""Synthetic, offline regression tests for M2 source-pair preflight."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/m2-source-pair-preflight.py"


def run(*args, cwd=None):
    return subprocess.run(
        list(map(str, args)), cwd=cwd,
        capture_output=True, text=True, check=False,
    )


class SourcePairPreflightTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.core = base / "core"
        self.agent = base / "agent"
        self.init_repo(self.core)
        (self.core / "README.md").write_text("Core fixture")
        self.core_sha = self.commit(self.core)
        self.init_repo(self.agent)
        (self.agent / "gaudere.ref").write_text(self.core_sha + "\n")
        self.agent_sha = self.commit(self.agent)

    @staticmethod
    def init_repo(p):
        p.mkdir()
        result = run("git", "-C", p, "init", "-q")
        assert result.returncode == 0, result.stderr

    @staticmethod
    def commit(p):
        for command in [
            ("git", "-C", p, "add", "-A"),
            ("git", "-C", p, "-c", "user.name=Sol Fixture",
             "-c", "user.email=fixture@example.invalid",
             "commit", "-qm", "Synthetic source fixture"),
        ]:
            result = run(*command)
            assert result.returncode == 0, result.stderr
        result = run("git", "-C", p, "rev-parse", "HEAD")
        assert result.returncode == 0, result.stderr
        return result.stdout.strip()

    def check(self, core=None, agent=None, core_sha=None, agent_sha=None):
        return run(
            sys.executable, SCRIPT, "--core", core or self.core,
            "--agent", agent or self.agent,
            "--core-sha", core_sha or self.core_sha,
            "--agent-sha", agent_sha or self.agent_sha,
        )

    def test_accepts_exact_clean_pinned_pair(self):
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stderr)
        d = json.loads(result.stdout)
        self.assertEqual(d["status"], "SOURCE_PAIR_MATCHES")
        self.assertEqual(d["agent_pinned_core_sha"], self.core_sha)
        self.assertFalse(d["forgejo_remote_verified"])
        self.assertFalse(d["runtime_tested"])
        self.assertFalse(d["deployment_authorized"])
        self.assertNotIn(str(self.core), result.stdout)

    def test_rejects_mismatched_pin(self):
        (self.agent / "gaudere.ref").write_text("b" * 40 + "\n")
        self.agent_sha = self.commit(self.agent)
        r = self.check()
        self.assertEqual(r.returncode, 2)
        self.assertIn("differs from", r.stderr)
        self.assertFalse(r.stdout)

    def test_rejects_dirty_core(self):
        (self.core / "untracked").write_text("change")
        self.assertEqual(self.check().returncode, 2)

    def test_rejects_dirty_agent(self):
        (self.agent / "gaudere.ref").write_text("a" * 40)
        self.assertEqual(self.check().returncode, 2)

    def test_rejects_unexpected_core_sha(self):
        self.assertEqual(self.check(core_sha="a" * 40).returncode, 2)

    def test_rejects_unexpected_agent_sha(self):
        self.assertEqual(self.check(agent_sha="a" * 40).returncode, 2)

    def test_rejects_malformed_sha(self):
        self.assertNotEqual(self.check(core_sha="HEAD").returncode, 0)

    def test_rejects_non_repo_root(self):
        (self.core / "sub").mkdir()
        self.assertEqual(self.check(core=self.core / "sub").returncode, 2)

    def test_rejects_symlink_source(self):
        link = self.core.parent / "core-link"
        link.symlink_to(self.core)
        self.assertEqual(self.check(core=link).returncode, 2)

    def test_is_deterministic(self):
        a, b = self.check(), self.check()
        self.assertEqual(a.returncode, 0)
        self.assertEqual(b.returncode, 0)
        self.assertEqual(a.stdout, b.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
