#!/usr/bin/env python3
"""Read-only, fail-closed M4 static preflight for TWO Forgejo main-only drafts.

This is deliberately NOT a YAML parser, runner audit, authorization or CI GO.
Only the narrow expected workflow grammar is accepted, so that a future
change must be reviewed deliberately instead of silently broadening CI.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys


class PolicyError(ValueError):
    pass


# Full byte-for-byte snapshots of BOTH already-reviewed source-only drafts.
# The SHA gate prevents hidden YAML keys/jobs/steps from escaping the narrower
# structural checks. Any change requires an explicit source-review update.
REVIEWED_WORKFLOW_SHA256 = {
    "core": "96976935bda3b19757f7e166a5da0441e0f7708138431eed59eea68770330650",
    "agent": "b79284726250ceb3073304d8d6daa5fba3a179bff035378a1bf2b9659e5f816d",
}


def read(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise PolicyError("workflow missing or symlinked")
    raw = path.read_text(encoding="utf-8")
    if len(raw) > 24_000 or "\t" in raw or "\r" in raw:
        raise PolicyError("workflow too large or contains unsupported whitespace")
    # Reject YAML features our narrowly scoped static parser cannot interpret.
    for lineno, line in enumerate(raw.splitlines(), start=1):
        content = line.split("#", 1)[0].strip()
        if (content.startswith(("!", "&", "*", "<<:"))
                or re.search(r"(?<![A-Za-z0-9])(?:&|\*|<<:)[A-Za-z0-9_-]+", content)
                or re.search(r"(?:\$\{\{|!!|\|\|)", content) and
                not content.startswith("if:")):
            raise PolicyError(f"unreviewed YAML or workflow expression on line {lineno}")
    return raw


def noncomment_lines(raw: str) -> list[str]:
    return [line.rstrip() for line in raw.splitlines()
            if line.strip() and not line.lstrip().startswith("#")]


def section(lines: list[str], start: str, end: str) -> list[str]:
    try:
        begin = lines.index(start)
        finish = lines.index(end, begin + 1)
    except ValueError as exc:
        raise PolicyError("required top-level workflow section missing") from exc
    return lines[begin:finish]


def check(name: str, path: Path) -> dict:
    raw = read(path)
    observed_digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    if observed_digest != REVIEWED_WORKFLOW_SHA256.get(name):
        raise PolicyError("workflow bytes differ from explicitly reviewed snapshot")
    lines = noncomment_lines(raw)
    top_level = [line.split(":", 1)[0] for line in lines
                 if not line.startswith(" ") and ":" in line]
    if top_level != ["name", "on", "jobs"]:
        raise PolicyError(f"{name}: unsupported top-level workflow structure")
    if section(lines, "on:", "jobs:") != [
            "on:", "  push:", "    branches:", "      - main"]:
        raise PolicyError(f"{name}: only push to exactly main is permitted")
    job_ids = [line for line in lines[lines.index("jobs:") + 1:]
               if re.fullmatch(r"  [A-Za-z0-9_-]+:", line)]
    allowed_job = "  core-check:" if name == "core" else "  source-preflight:"
    if job_ids != [allowed_job]:
        raise PolicyError(f"{name}: unexpected or additional job definition")
    if len([line for line in lines if line.lstrip().startswith("runs-on:")]) != 1:
        raise PolicyError(f"{name}: expected exactly one runner label")
    if [line for line in lines if line.lstrip().startswith("if:")] != [
            "    if: forgejo.ref == 'refs/heads/main'"]:
        raise PolicyError(f"{name}: exactly one explicit main branch job guard required")
    if "    runs-on: gaudere-fedora45" not in lines:
        raise PolicyError(f"{name}: unreviewed runner label")
    if "          persist-credentials: false" not in lines:
        raise PolicyError(f"{name}: checkout may persist credentials")
    checkout = [line.strip() for line in lines if line.strip().startswith("uses:")]
    reviewed_checkout = "https://data.forgejo.org/actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803"
    if checkout != ["uses: " + reviewed_checkout]:
        raise PolicyError(f"{name}: checkout action changed without source review")
    reviewed_image = ("registry.fedoraproject.org/fedora@sha256:"
                      "ca742fa57dc370e20ea71d18b362d94fef383e25defe303612d5ce40ecb58160")
    if [line.strip() for line in lines if line.strip().startswith("image:")] != [
            "image: " + reviewed_image]:
        raise PolicyError(f"{name}: unreviewed or mutable container image selection")
    if any(re.search(r"\b(?:sudo|curl|wget|git push|podman|docker|deploy|publish|rsync|scp)\b",
                     line, re.I) for line in lines):
        raise PolicyError(f"{name}: forbidden high-impact workflow command")
    if "          test \"$FORGEJO_REF\" = refs/heads/main" not in lines:
        raise PolicyError(f"{name}: shell main-ref guard missing")
    if not any("dnf -y install " in line for line in lines):
        raise PolicyError(f"{name}: toolchain installation flow changed")
    if not any("python3 tests/m2-source-pair-preflight-test.py" in line for line in lines) and name == "agent":
        raise PolicyError("agent: offline source preflight absent")
    if name == "core" and not any("make --jobs=2 check" in line for line in lines):
        raise PolicyError("core: compilation test absent")

    return {
        "repository": name,
        "workflow": path.name,
        "reviewed_workflow_sha256": observed_digest,
        "main_only_policy": "PASS_STATIC_GRAMMAR_AND_EXACT_DIGEST_ONLY",
        "runner_label_declared": "gaudere-fedora45",
        "runner_label_verified": False,
        "container_image_reference": reviewed_image,
        "container_digest_pinned": True,
        "job_deps_frozen": False,
        "image_available_to_runner_verified": False,
        "checkout_action": reviewed_checkout,
        "checkout_action_commit_pinned": True,
        "dnf_repositories_frozen": False,
        "runtime_ci_executed": False
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--agent", type=Path, required=True)
    p.add_argument("--core", type=Path, required=True)
    args = p.parse_args()
    try:
        results = [check("core", args.core), check("agent", args.agent)]
    except (OSError, UnicodeError, PolicyError) as exc:
        # Never output file contents or untrusted secret-bearing data.
        print("M4 STATIC POLICY: NOGO: " + type(exc).__name__, file=sys.stderr)
        return 2
    report = {
        "schema": "gaudere.m4-static-review.v1",
        "status": "SOURCE_POLICY_PASS_ACTIVATION_BLOCKED",
        "reviewed": results,
        "main_push_eligible_only": True,
        "ci_activation_approved": False,
        "production_authorized": False,
        "runtime_ci_verified": False,
        "external_gates_required": [
            "M4_MAIN_SOURCES_PIN_MATCH_AND_FORGEJO_REMOTE_CHECK",
            "RUNNER_GAUDERE_FEDORA45_LABEL_AND_SCOPE_AUDIT",
            "ROOTLESS_CONTAINER_ISOLATION_AND_TOKEN_SCOPE_AUDIT",
            "IMMUTABLE_TOOLCHAIN_IMAGE_DIGEST_ON_RUNNER",
            "CHECKOUT_ACTION_COMMIT_AND_OFFLINE_DEPENDENCIES_QUALIFIED",
            "SEPARATE_OPERATOR_CI_GO",
        ]
    }
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
