#!/usr/bin/env python3
"""Offline M4 evidence matrix: descriptive only, NEVER a CI authorization.

The input is a manually reviewed, non-sensitive worker evidence summary.
It cannot attest a remote runner, identity, authorization, or production.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

SCHEMA = "gaudere.m4-evidence-summary.v1"
STATES = frozenset({"reported_pass", "reported_fail", "unknown", "not_authorized"})
EVIDENCE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{2,119}\Z")
REQUIRED = {
    "m2_source_candidate": "Sol",
    "m3_offline_core_agent_tests": "Max",
    "main_core_agent_pair": "Sol",
    "runner_process_nonroot": "Max",
    "runner_registration_and_labels": "Max",
    "runner_job_isolation": "Max",
    "job_podman_socket_inaccessible": "Max",
    "runner_token_and_secret_scope": "Max",
    "runner_image_immutable_and_available": "Max",
    "checkout_action_commit_pinned": "Sol",
    "job_dependency_provenance": "Sol",
    "ci_operator_authorization": "Operator",
}


class EvidenceError(ValueError):
    pass


def assess(summary: dict) -> dict:
    if not isinstance(summary, dict) or set(summary) != {"schema", "as_of_date", "checks"}:
        raise EvidenceError("invalid M4 evidence summary envelope")
    if summary["schema"] != SCHEMA:
        raise EvidenceError("unknown M4 evidence schema")
    day = summary["as_of_date"]
    if not isinstance(day, str) or not re.fullmatch(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}", day):
        raise EvidenceError("invalid evidence date")
    from datetime import date
    try:
        date.fromisoformat(day)
    except ValueError as exc:
        raise EvidenceError("invalid calendar date") from exc
    checks = summary["checks"]
    if not isinstance(checks, dict) or set(checks) != set(REQUIRED):
        raise EvidenceError("missing or unexpected M4 evidence check")
    complete = []
    remaining = []
    for key, owner in REQUIRED.items():
        check = checks[key]
        if not isinstance(check, dict) or set(check) not in (
                {"state", "owner"}, {"state", "owner", "evidence_ref"}):
            raise EvidenceError("invalid M4 check fields")
        if check["owner"] != owner or check["state"] not in STATES:
            raise EvidenceError("unexpected owner or evidence status")
        ref = check.get("evidence_ref")
        if ref is not None and (not isinstance(ref, str) or not EVIDENCE_ID.fullmatch(ref)):
            raise EvidenceError("evidence must be a non-secret identifier")
        if check["state"] == "reported_pass" and ref is None:
            raise EvidenceError("reported success requires traceable evidence ID")
        report = {"check": key, "owner": owner, "state": check["state"]}
        if ref:
            report["evidence_ref"] = ref
        (complete if check["state"] == "reported_pass" else remaining).append(report)
    return {
        "schema": "gaudere.m4-evidence-readiness.v1",
        "as_of_date": day,
        "scope": "UNTRUSTED_SOURCE_ONLY_SUMMARY",
        "status": "M4_NOT_AUTHORIZED_FOR_CI_ACTIVATION",
        "reported_completed": complete,
        "remaining_or_blocked": remaining,
        "readiness_checks_reported_complete": len(complete),
        "readiness_checks_total": len(REQUIRED),
        "ci_go_authoritative": False,
        "runner_isolation_independently_verified": False,
        "ci_activation_approved": False,
        "note": "The input is not a trusted attestation. Runner evidence and operator GO must be independently verified.",
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence", type=Path, required=True)
    args = p.parse_args()
    try:
        if args.evidence.is_symlink() or not args.evidence.is_file():
            raise EvidenceError("evidence must be an ordinary local file")
        if args.evidence.stat().st_size > 64_000:
            raise EvidenceError("evidence is too large")
        data = json.loads(args.evidence.read_text(encoding="utf-8"))
        print(json.dumps(assess(data), indent=2, sort_keys=True))
    except (OSError, UnicodeError, json.JSONDecodeError, EvidenceError):
        print("M4 EVIDENCE REVIEW: REJECTED", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
