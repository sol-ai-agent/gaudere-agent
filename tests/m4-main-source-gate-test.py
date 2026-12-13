#!/usr/bin/env python3
"""M4 source gate synthetic, offline, no network/CI/Forgejo."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

PROGRAM = Path(__file__).resolve().parents[1] / "scripts/m4-main-source-gate.py"
SPEC = importlib.util.spec_from_file_location("m4main", PROGRAM)
GATE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GATE)


def cmd(*args, cwd=None):
    p = subprocess.run(args, cwd=cwd, check=True, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, text=True, timeout=10)
    return p.stdout.strip()


def make_repo(path: Path, pin: str | None = None) -> str:
    path.mkdir()
    cmd("git", "init", "-q", "-b", "main", str(path))
    (path / "README.md").write_text("Synthetic M4 source gate fixture\n")
    if pin is not None:
        (path / "gaudere.ref").write_text(pin + "\n")
    cmd("git", "add", ".", cwd=path)
    cmd("git", "-c", "user.name=Tester",
        "-c", "user.email=test@example.invalid",
        "commit", "-q", "-m", "synthetic main", cwd=path)
    return cmd("git", "rev-parse", "HEAD", cwd=path)


class SourceGateTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.core = self.root / "core"
        self.agent = self.root / "agent"
        self.core_sha = make_repo(self.core)
        self.agent_sha = make_repo(self.agent, self.core_sha)

    def verify(self, core=None, agent=None, csha=None, asha=None):
        return GATE.check(core or self.core, agent or self.agent,
                          csha or self.core_sha, asha or self.agent_sha)

    def test_exact_main_pair_passes_but_ci_always_no_go(self):
        result = self.verify()
        self.assertEqual(result["status"], "MAIN_SOURCE_PAIR_MATCHES_CI_ACTIVATION_BLOCKED")
        self.assertFalse(result["ci_activation_approved"])
        self.assertFalse(result["forgejo_remote_verified"])
        self.assertFalse(result["runner_qualified"])
        self.assertEqual(result["agent_pinned_core_sha"], self.core_sha)

    def test_rejects_old_core_pin(self):
        other = "a" * 40
        self.assertNotEqual(other, self.core_sha)
        (self.agent / "gaudere.ref").write_text(other + "\n")
        cmd("git", "add", ".", cwd=self.agent)
        cmd("git", "-c", "user.name=Tester",
            "-c", "user.email=test@example.invalid",
            "commit", "-q", "-m", "wrong pin", cwd=self.agent)
        head = cmd("git", "rev-parse", "HEAD", cwd=self.agent)
        with self.assertRaisesRegex(GATE.GateError, "does not pin"):
            self.verify(asha=head)

    def test_rejects_wrong_agent_sha(self):
        with self.assertRaisesRegex(GATE.GateError, "differs from expected"):
            self.verify(asha="0" * 40)

    def test_rejects_wrong_core_sha(self):
        with self.assertRaisesRegex(GATE.GateError, "differs from expected"):
            self.verify(csha="0" * 40)

    def test_rejects_agent_not_main(self):
        cmd("git", "checkout", "-q", "-b", "feature", cwd=self.agent)
        with self.assertRaisesRegex(GATE.GateError, "not on main"):
            self.verify()

    def test_rejects_core_not_main(self):
        cmd("git", "checkout", "-q", "-b", "feature", cwd=self.core)
        with self.assertRaisesRegex(GATE.GateError, "not on main"):
            self.verify()

    def test_rejects_detached_head(self):
        cmd("git", "checkout", "-q", "--detach", cwd=self.agent)
        with self.assertRaisesRegex(GATE.GateError, "Git inspection failed"):
            self.verify()

    def test_rejects_dirty_worktree(self):
        (self.agent / "README.md").write_text("Uncommitted\n")
        with self.assertRaisesRegex(GATE.GateError, "uncommitted"):
            self.verify()

    def test_rejects_untracked_file(self):
        (self.agent / "untracked.txt").write_text("not tracked")
        with self.assertRaisesRegex(GATE.GateError, "uncommitted"):
            self.verify()

    def test_rejects_malformed_sha(self):
        with self.assertRaisesRegex(GATE.GateError, "exact 40"):
            self.verify(csha="HEAD")

    def test_rejects_symlinked_repo(self):
        link = self.root / "agent-link"
        link.symlink_to(self.agent, target_is_directory=True)
        with self.assertRaisesRegex(GATE.GateError, "real directory"):
            self.verify(agent=link)

    def test_rejects_non_repo(self):
        directory = self.root / "not-repo"
        directory.mkdir()
        with self.assertRaisesRegex(GATE.GateError, "Git inspection failed"):
            self.verify(agent=directory)

    def test_rejects_same_repo(self):
        with self.assertRaisesRegex(GATE.GateError, "independent"):
            self.verify(agent=self.core)

    def test_rejects_agent_missing_tracked_pin(self):
        cmd("git", "rm", "-q", "gaudere.ref", cwd=self.agent)
        cmd("git", "-c", "user.name=Tester",
            "-c", "user.email=test@example.invalid",
            "commit", "-q", "-m", "delete pin", cwd=self.agent)
        head = cmd("git", "rev-parse", "HEAD", cwd=self.agent)
        with self.assertRaisesRegex(GATE.GateError, "Git inspection failed"):
            self.verify(asha=head)


if __name__ == "__main__":
    unittest.main(verbosity=2)
