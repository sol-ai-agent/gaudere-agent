#!/usr/bin/env python3
"""Synthetic M4 static workflow policy checks, without network or runner."""
import importlib.util
import hashlib
from pathlib import Path
import tempfile
import unittest

PROGRAM = Path(__file__).resolve().parents[1] / "scripts/m4-forgejo-static-policy.py"
SPEC = importlib.util.spec_from_file_location("m4policy", PROGRAM)
policy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(policy)

# Synthetic Core fixture is built from the committed Agent grammar so the
# test never requires cross-repository checkout, access or credentials.
AGENT = Path(__file__).resolve().parents[1] / ".forgejo/workflows/main-ci.yml"
CORE_FIXTURE = (AGENT.read_text()
                .replace("name: Gaudere Agent", "name: Gaudere Core")
                .replace("  source-preflight:", "  core-check:")
                .replace("python3 tests/m2-source-pair-preflight-test.py",
                         "make --jobs=2 check"))


class StaticPolicyTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)
        self.core = CORE_FIXTURE
        self.agent = AGENT.read_text()
        original = policy.REVIEWED_WORKFLOW_SHA256["core"]
        self.addCleanup(lambda: policy.REVIEWED_WORKFLOW_SHA256.__setitem__("core", original))
        policy.REVIEWED_WORKFLOW_SHA256["core"] = hashlib.sha256(
            self.core.encode("utf-8")).hexdigest()

    def changed(self, base, old, new, who):
        self.assertIn(old, base)
        f = self.work / "main-ci.yml"
        f.write_text(base.replace(old, new))
        with self.assertRaises(policy.PolicyError):
            policy.check(who, f)

    def test_core_workflow_passes_static_only(self):
        source = self.work / "core-draft.yml"
        source.write_text(self.core)
        result = policy.check("core", source)
        self.assertEqual(result["main_only_policy"], "PASS_STATIC_GRAMMAR_AND_EXACT_DIGEST_ONLY")
        self.assertFalse(result["runner_label_verified"])
        self.assertTrue(result["checkout_action_commit_pinned"])
        self.assertTrue(result["container_digest_pinned"])

    def test_agent_workflow_passes_static_only(self):
        result = policy.check("agent", AGENT)
        self.assertEqual(result["main_only_policy"], "PASS_STATIC_GRAMMAR_AND_EXACT_DIGEST_ONLY")
        self.assertTrue(result["container_digest_pinned"])
        self.assertFalse(result["job_deps_frozen"])
        self.assertFalse(result["image_available_to_runner_verified"])
        self.assertTrue(result["checkout_action_commit_pinned"])
        self.assertTrue(result["checkout_action"].endswith(
            "@d23441a48e516b6c34aea4fa41551a30e30af803"))

    def test_rejects_all_push_branches(self):
        self.changed(self.agent, "      - main", "      - '*'", "agent")

    def test_rejects_pr_or_manual_trigger(self):
        self.changed(self.agent, "  push:", "  pull_request:\n  push:", "agent")

    def test_rejects_tags_trigger(self):
        self.changed(self.agent, "    branches:", "    tags:\n      - v*\n    branches:", "agent")

    def test_rejects_scheduled_trigger(self):
        self.changed(self.core, "  push:", "  schedule:\n    - cron: '0 0 * * *'\n  push:", "core")

    def test_rejects_unknown_runner_label(self):
        self.changed(self.agent, "runs-on: gaudere-ci",
                     "runs-on: ubuntu-latest", "agent")

    def test_rejects_old_runner_label(self):
        self.changed(self.agent, "runs-on: gaudere-ci",
                     "runs-on: gaudere-fedora45", "agent")

    def test_rejects_deleted_ref_guard(self):
        self.changed(self.core, "if: forgejo.ref == 'refs/heads/main'",
                     "if: true", "core")

    def test_rejects_extra_unreviewed_job(self):
        self.changed(self.core, "jobs:\n", "jobs:\n  privileged-extra:\n", "core")

    def test_rejects_changed_checkout(self):
        self.changed(self.agent, "actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803",
                     "actions/checkout@main", "agent")

    def test_rejects_checkout_tag_reintroduced(self):
        self.changed(self.agent, "actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803",
                     "actions/checkout@v6", "agent")

    def test_rejects_tampered_checkout_sha(self):
        self.changed(self.agent, "actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803",
                     "actions/checkout@023441a48e516b6c34aea4fa41551a30e30af803", "agent")

    def test_rejects_core_checkout_tag_reintroduced(self):
        self.changed(self.core, "actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803",
                     "actions/checkout@v6", "core")

    def test_rejects_core_mutated_checkout_commit(self):
        self.changed(self.core, "actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803",
                     "actions/checkout@023441a48e516b6c34aea4fa41551a30e30af803", "core")

    def test_rejects_base_image_tag_in_agent(self):
        self.changed(self.agent,
                     "image: registry.fedoraproject.org/fedora@sha256:ca742fa57dc370e20ea71d18b362d94fef383e25defe303612d5ce40ecb58160",
                     "image: registry.fedoraproject.org/fedora:45", "agent")

    def test_rejects_base_image_tag_in_core(self):
        self.changed(self.core,
                     "image: registry.fedoraproject.org/fedora@sha256:ca742fa57dc370e20ea71d18b362d94fef383e25defe303612d5ce40ecb58160",
                     "image: registry.fedoraproject.org/fedora:45", "core")

    def test_rejects_wrong_image_digest_in_agent(self):
        self.changed(self.agent,
                     "fedora@sha256:ca742fa57dc370e20ea71d18b362d94fef383e25defe303612d5ce40ecb58160",
                     "fedora@sha256:0a742fa57dc370e20ea71d18b362d94fef383e25defe303612d5ce40ecb58160", "agent")

    def test_rejects_wrong_image_digest_in_core(self):
        self.changed(self.core,
                     "fedora@sha256:ca742fa57dc370e20ea71d18b362d94fef383e25defe303612d5ce40ecb58160",
                     "fedora@sha256:0a742fa57dc370e20ea71d18b362d94fef383e25defe303612d5ce40ecb58160", "core")

    def test_rejects_persistent_credentials(self):
        self.changed(self.agent, "persist-credentials: false",
                     "persist-credentials: true", "agent")

    def test_rejects_shell_ref_guard_removed(self):
        self.changed(self.agent, 'test "$FORGEJO_REF" = refs/heads/main',
                     "echo ref unchecked", "agent")

    def test_rejects_deploy_command(self):
        self.changed(self.core, "make --jobs=2 check",
                     "make --jobs=2 check\n          rsync -r artifacts prod:", "core")

    def test_rejects_yaml_aliases(self):
        self.changed(self.agent, "on:", "on: &alias", "agent")

    def test_rejects_core_compile_removed(self):
        self.changed(self.core, "make --jobs=2 check",
                     "echo no build", "core")

    def test_rejects_agent_source_test_removed(self):
        self.changed(self.agent, "python3 tests/m2-source-pair-preflight-test.py",
                     "echo source test skipped", "agent")

    def test_rejects_hidden_extra_shell_command(self):
        self.changed(self.agent, "          set -eu", "          set -eu\n          env", "agent")

    def test_rejects_added_pr_comment_and_noop_yaml(self):
        self.changed(self.agent, "  push:", "  push: # new semantics?", "agent")

    def test_rejects_hidden_extra_checkout_job(self):
        self.changed(self.agent, "jobs:",
                     "jobs:\n  malicious-job:\n    runs-on: ubuntu-latest", "agent")

    def test_rejects_symlinked_file(self):
        source = self.work / "actual.yml"
        source.write_text(self.agent)
        alias = self.work / "link.yml"
        alias.symlink_to(source)
        with self.assertRaises(policy.PolicyError):
            policy.check("agent", alias)


if __name__ == "__main__":
    unittest.main(verbosity=2)
