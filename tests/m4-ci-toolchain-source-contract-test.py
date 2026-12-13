#!/usr/bin/env python3
"""Synthetic review of the proposed M4 CI toolchain source; no Podman/runner."""
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/m4-ci-toolchain-source-contract.py"
SPEC = importlib.util.spec_from_file_location("m4toolchain", SCRIPT)
tool = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tool)

RECIPE = (ROOT / "Containerfile.fedora-m4-ci").read_text()
AGENT = (ROOT / ".forgejo/workflows/main-ci.yml").read_text()
# Core fixture preserves the explicitly reviewed Core DNF package list without
# fetching or embedding the private Core repository in this unit test.
CORE = """name: synthetic Core workflow
jobs:
  test:
    run: |
      dnf -y install autoconf automake gcc-c++ git libtool make pkgconf-pkg-config sqlite-devel nodejs
"""


class ContractTests(unittest.TestCase):
    def rejects(self, recipe=RECIPE, core=CORE, agent=AGENT):
        with self.assertRaises(tool.ContractError):
            tool.review(recipe, core, agent)

    def test_candidate_covers_both_workflow_lists(self):
        result = tool.review(RECIPE, CORE, AGENT)
        self.assertTrue(result["all_declared_package_requirements_covered"])
        self.assertEqual(result["package_count_declared"], 22)

    def test_no_ci_go_or_build_claim(self):
        result = tool.review(RECIPE, CORE, AGENT)
        self.assertFalse(result["operator_ci_go"])
        self.assertFalse(result["image_build_performed"])
        self.assertFalse(result["job_runtime_dnf_eliminated"])
        self.assertFalse(result["runner_image_available_verified"])

    def test_checkout_nodejs_required(self):
        self.rejects(recipe=RECIPE.replace("        nodejs \\", ""))

    def test_unpinned_fedora_tag_rejected(self):
        self.rejects(recipe=RECIPE.replace(tool.BASE, "registry.fedoraproject.org/fedora:45"))

    def test_modified_base_digest_rejected(self):
        self.rejects(recipe=RECIPE.replace("ca742fa57dc370e", "0a742fa57dc370e"))

    def test_no_secret_copy_allowed(self):
        self.rejects(recipe=RECIPE+"\nCOPY secrets /root/.ssh\n")

    def test_no_second_run_command(self):
        self.rejects(recipe=RECIPE+"\nRUN echo unreviewed\n")

    def test_duplicate_package_rejected(self):
        self.rejects(recipe=RECIPE.replace("        nodejs \\", "        nodejs nodejs \\"))

    def test_extra_dependency_in_core_blocks(self):
        self.rejects(core=CORE.replace("sqlite-devel nodejs", "sqlite-devel nodejs rust"))

    def test_extra_dependency_in_agent_blocks(self):
        self.rejects(agent=AGENT.replace("nodejs python3", "nodejs python3 rust"))

    def test_garbage_workflow_fails(self):
        self.rejects(agent="no-build-steps")

    def test_no_generated_image_state(self):
        report = tool.review(RECIPE, CORE, AGENT)
        self.assertFalse(report["complete_rpm_inventory_verified"])
        self.assertFalse(report["rpm_repository_snapshotted"])
        self.assertFalse(report["ci_job_uses_candidate"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
