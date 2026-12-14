#!/usr/bin/env python3
"""Synthetic offline tests for quarantined Agent promotion without CI."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/m4-agent-no-ci-gate.py"
SPEC = importlib.util.spec_from_file_location("m4_noci", SCRIPT)
GATE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GATE)


def cmd(repo, *args):
    out = subprocess.run(["git", "-C", str(repo), *args],
                         capture_output=True, check=True, text=True, timeout=15)
    return out.stdout.strip()


def commit(repo, reason):
    cmd(repo, "add", ".")
    cmd(repo, "-c", "user.name=Tester", "-c",
        "user.email=test@example.invalid", "commit", "-q", "-m", reason)
    return cmd(repo, "rev-parse", "HEAD")


class NoCiCandidateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home = Path(temp.name)
        self.core = home / "core"
        self.agent = home / "agent"
        for path in (self.core, self.agent):
            path.mkdir()
            cmd(path, "init", "-q", "-b", "main")
        (self.core / "README.md").write_text("Core fixture\n")
        self.csha = commit(self.core, "Core baseline")
        (self.agent / "README.md").write_text("Agent baseline\n")
        (self.agent / "gaudere.ref").write_text(self.csha + "\n")
        self.main = commit(self.agent, "Agent main")
        cmd(self.agent, "switch", "-q", "-c", "m3-tested")
        (self.agent / "src").mkdir()
        (self.agent / "src" / "new.cpp").write_text("int source_value = 1;\n")
        (self.agent / ".forgejo" / "workflows").mkdir(parents=True)
        (self.agent / ".forgejo" / "workflows" / "main-ci.yml").write_text(
            "on:\n  push:\n    branches: [main]\n")
        self.tested = commit(self.agent, "tested M3 source with workflow")
        cmd(self.agent, "switch", "-q", "main")
        cmd(self.agent, "switch", "-q", "-c", "sol/integration-no-ci")
        (self.agent / "src").mkdir()
        (self.agent / "src" / "new.cpp").write_text("int source_value = 1;\n")
        self.candidate = commit(self.agent, "candidate M3 source without workflow")

    def verify(self, **kw):
        return GATE.check(kw.get("core", self.core),
                          kw.get("agent", self.agent),
                          kw.get("csha", self.csha),
                          kw.get("main", self.main),
                          kw.get("tested", self.tested),
                          kw.get("candidate", self.candidate))

    def test_exact_content_candidate_passes_but_never_go(self):
        r = self.verify()
        self.assertEqual(r["status"], "CANDIDATE_QUARANTINED_SOURCE_ONLY_NOT_PROMOTED")
        self.assertTrue(r["candidate_equals_tested_except_removed_workflow"])
        self.assertFalse(r["new_candidate_build_tested"])
        self.assertFalse(r["historical_m3_tests_transferable_to_new_commit"])
        self.assertFalse(r["ci_approved"])
        self.assertFalse(r["forgejo_remote_heads_verified_by_this_tool"])

    def test_refuse_different_main_parent(self):
        with self.assertRaises(GATE.QuarantineError):
            self.verify(main="0" * 40)

    def test_refuse_wrong_candidate_sha(self):
        with self.assertRaises(GATE.QuarantineError):
            self.verify(candidate="a" * 40)

    def test_refuse_unknown_tested_commit(self):
        with self.assertRaises(GATE.QuarantineError):
            self.verify(tested="a" * 40)

    def test_refuse_non_hex_input(self):
        with self.assertRaises(GATE.QuarantineError):
            self.verify(csha="HEAD")

    def test_refuse_wrong_core_sha(self):
        with self.assertRaises(GATE.QuarantineError):
            self.verify(csha="a" * 40)

    def test_refuse_dirty_candidate(self):
        (self.agent / "README.md").write_text("UNCOMMITTED")
        with self.assertRaises(GATE.QuarantineError):
            self.verify()

    def test_refuse_dirty_core(self):
        (self.core / "tmp.txt").write_text("untracked")
        with self.assertRaises(GATE.QuarantineError):
            self.verify()

    def test_refuse_candidate_renamed_to_main(self):
        cmd(self.agent, "branch", "-m", "main", "old-main")
        cmd(self.agent, "branch", "-m", "sol/integration-no-ci", "main")
        with self.assertRaises(GATE.QuarantineError):
            self.verify()

    def test_refuse_wrong_pin(self):
        (self.agent / "gaudere.ref").write_text("0" * 40 + "\n")
        self.candidate = commit(self.agent, "pin modified")
        with self.assertRaises(GATE.QuarantineError):
            self.verify()

    def test_refuse_additional_source_delta(self):
        (self.agent / "src" / "new.cpp").write_text("int source_value = 2;\n")
        self.candidate = commit(self.agent, "unreviewed code")
        with self.assertRaises(GATE.QuarantineError):
            self.verify()

    def test_refuse_reintroduced_active_workflow(self):
        path = self.agent / ".forgejo" / "workflows"
        path.mkdir(parents=True)
        (path / "main-ci.yml").write_text("push main\n")
        self.candidate = commit(self.agent, "workflow readded")
        with self.assertRaises(GATE.QuarantineError):
            self.verify()

    def test_refuse_different_workflow(self):
        path = self.agent / ".forgejo" / "workflows"
        path.mkdir(parents=True)
        (path / "backup.yml").write_text("on: push\n")
        self.candidate = commit(self.agent, "other job")
        with self.assertRaises(GATE.QuarantineError):
            self.verify()

    def test_refuse_second_candidate_commit(self):
        (self.agent / "extra.txt").write_text("extra\n")
        self.candidate = commit(self.agent, "extra commit")
        with self.assertRaises(GATE.QuarantineError):
            self.verify()

    def test_refuse_missing_core(self):
        with self.assertRaises(GATE.QuarantineError):
            self.verify(core=self.core.parent / "missing")

    def test_refuse_core_not_on_main(self):
        cmd(self.core, "switch", "-q", "-c", "feature")
        with self.assertRaises(GATE.QuarantineError):
            self.verify()

    def test_refuse_symlinked_candidate_repo(self):
        symlink = self.agent.parent / "alias"
        symlink.symlink_to(self.agent, target_is_directory=True)
        with self.assertRaises(GATE.QuarantineError):
            self.verify(agent=symlink)


if __name__ == "__main__":
    unittest.main(verbosity=2)
