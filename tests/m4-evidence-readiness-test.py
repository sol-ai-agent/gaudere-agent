#!/usr/bin/env python3
"""Synthetic M4 evidence-readiness tests: no network or CI."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

PROGRAM = Path(__file__).resolve().parents[1] / "scripts/m4-evidence-readiness.py"
SPEC = importlib.util.spec_from_file_location("m4evidence", PROGRAM)
m4 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(m4)


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.payload = {
            "schema": m4.SCHEMA, "as_of_date": "2026-12-13",
            "checks": {key: {"owner": owner, "state": "unknown"}
                       for key, owner in m4.REQUIRED.items()}
        }

    def check_fails(self, data, pattern):
        with self.assertRaisesRegex(m4.EvidenceError, pattern):
            m4.assess(data)

    def test_all_unknown_never_approved(self):
        result = m4.assess(self.payload)
        self.assertEqual(len(result["remaining_or_blocked"]), 12)
        self.assertFalse(result["ci_activation_approved"])
        self.assertEqual(result["status"], "M4_NOT_AUTHORIZED_FOR_CI_ACTIVATION")

    def test_three_proven_records_still_not_ci_go(self):
        for key in ("m2_source_candidate", "m3_offline_core_agent_tests",
                    "runner_process_nonroot"):
            self.payload["checks"][key]["state"] = "reported_pass"
            self.payload["checks"][key]["evidence_ref"] = "EVIDENCE-123"
        result = m4.assess(self.payload)
        self.assertEqual(len(result["reported_completed"]), 3)
        self.assertEqual(len(result["remaining_or_blocked"]), 9)
        self.assertFalse(result["ci_activation_approved"])

    def test_even_all_reported_pass_never_autogrants_ci(self):
        for key in m4.REQUIRED:
            self.payload["checks"][key]["state"] = "reported_pass"
            self.payload["checks"][key]["evidence_ref"] = "SYNTHETIC-EVIDENCE"
        result = m4.assess(self.payload)
        self.assertEqual(result["readiness_checks_reported_complete"], 12)
        self.assertFalse(result["ci_go_authoritative"])
        self.assertFalse(result["ci_activation_approved"])

    def test_success_without_evidence_fails(self):
        self.payload["checks"]["runner_job_isolation"]["state"] = "reported_pass"
        self.check_fails(self.payload, "traceable evidence ID")

    def test_wrong_owner_fails(self):
        self.payload["checks"]["runner_job_isolation"]["owner"] = "Sol"
        self.check_fails(self.payload, "unexpected owner")

    def test_invalid_key_fails(self):
        self.payload["checks"]["unknown_key"] = {"owner": "Sol", "state": "unknown"}
        self.check_fails(self.payload, "missing or unexpected")

    def test_missing_check_fails(self):
        del self.payload["checks"]["runner_registration_and_labels"]
        self.check_fails(self.payload, "missing or unexpected")

    def test_invalid_status_fails(self):
        self.payload["checks"]["main_core_agent_pair"]["state"] = "approved"
        self.check_fails(self.payload, "unexpected owner or evidence status")

    def test_go_not_authorized_cannot_approve(self):
        self.payload["checks"]["ci_operator_authorization"]["state"] = "not_authorized"
        result = m4.assess(self.payload)
        self.assertFalse(result["ci_activation_approved"])

    def test_secret_path_not_allowed(self):
        self.payload["checks"]["runner_process_nonroot"]["evidence_ref"] = "/etc/runner/secret"
        self.check_fails(self.payload, "non-secret")

    def test_bad_date(self):
        self.payload["as_of_date"] = "2026-13-40"
        self.check_fails(self.payload, "calendar")

    def test_invalid_envelope(self):
        self.payload["password"] = "fake"
        self.check_fails(self.payload, "envelope")

    def test_tampered_owner_claim(self):
        self.payload["checks"]["m2_source_candidate"]["owner"] = "Max"
        self.check_fails(self.payload, "unexpected owner")

    def test_extra_status_data_rejected(self):
        self.payload["checks"]["runner_process_nonroot"]["is_admin"] = True
        self.check_fails(self.payload, "invalid M4 check fields")

    def test_no_input_mutation(self):
        before = copy.deepcopy(self.payload)
        m4.assess(self.payload)
        self.assertEqual(before, self.payload)

    def test_actual_evidence_fixture_never_approves(self):
        file = Path(__file__).resolve().parents[1] / "docs/m4-evidence-summary-20261213.json"
        report = m4.assess(json.loads(file.read_text()))
        self.assertEqual(report["readiness_checks_reported_complete"], 3)
        self.assertFalse(report["ci_activation_approved"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
