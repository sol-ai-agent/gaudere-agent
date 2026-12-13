#!/usr/bin/env python3
"""Offline contract check for proposed M4 CI toolchain source.

Source coverage only. Never builds/pulls images or authorizes Forgejo Actions.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

BASE = ("registry.fedoraproject.org/fedora@sha256:"
        "ca742fa57dc370e20ea71d18b362d94fef383e25defe303612d5ce40ecb58160")
SHA = re.compile(r"[a-z0-9][a-z0-9.+_-]*\Z")


class ContractError(ValueError):
    pass


def packages_from_recipe(source: str) -> set[str]:
    if len(source) > 16000 or "\r" in source or "\t" in source:
        raise ContractError("unreviewed or oversized recipe")
    lines = [line for line in source.splitlines()
             if line.strip() and not line.lstrip().startswith("#")]
    body = "\n".join(lines)
    if body.count("RUN ") != 1 or len(re.findall(r"(?m)^FROM ", body)) != 1:
        raise ContractError("unexpected image stages or executable steps")
    if ("FROM " + BASE not in lines or
            any(line.startswith("ARG ") for line in lines)):
        raise ContractError("unreviewed, overridden or unpinned Fedora base")
    for line in lines:
        if re.match(r"^(?:COPY|ADD|USER|VOLUME|EXPOSE|ENTRYPOINT|ONBUILD|HEALTHCHECK)\b", line):
            raise ContractError("unexpected container instruction")
        if re.search(r"(?i)(?:\.ssh|/run/secrets|/etc/shadow|--mount=|\bsudo\b|\bcurl\b|\bwget\b)", line):
            raise ContractError("unreviewed sensitive or remote command")
    if "WORKDIR /workspace" not in lines or 'CMD ["/bin/bash"]' not in lines:
        raise ContractError("reviewed workspace contract changed")
    m = re.search(r"(?s)^RUN dnf -y install (?P<names>.*?)\s+&& dnf clean all\s*$",
                  body, re.MULTILINE)
    if not m:
        raise ContractError("expected single DNF build step")
    tokens = m.group("names").replace("\\", " ").split()
    if not tokens or any(not SHA.fullmatch(x) for x in tokens):
        raise ContractError("unexpected package specification")
    if len(tokens) != len(set(tokens)):
        raise ContractError("duplicate package")
    return set(tokens)


def packages_from_workflow(source: str) -> set[str]:
    lines = re.findall(r"(?m)^\s+dnf -y install ([A-Za-z0-9.+_ -]+?)\s*$", source)
    if len(lines) != 1:
        raise ContractError("workflow package installation not recognized")
    packages = lines[0].split()
    if not packages or len(packages) != len(set(packages)):
        raise ContractError("workflow package list invalid")
    return set(packages)


def review(recipe: str, core: str, agent: str) -> dict:
    offered = packages_from_recipe(recipe)
    core_needs = packages_from_workflow(core)
    agent_needs = packages_from_workflow(agent)
    missing = (core_needs | agent_needs) - offered
    if missing:
        raise ContractError("candidate recipe lacks workflow dependencies")
    if "nodejs" not in offered:
        raise ContractError("checkout runtime prerequisite absent")
    return {
        "schema": "gaudere.m4-ci-toolchain-source-contract.v1",
        "status": "SOURCE_PACKAGE_COVERAGE_PASS_IMAGE_NOT_BUILT",
        "fedora_base_manifest": BASE,
        "package_count_declared": len(offered),
        "core_workflow_package_count": len(core_needs),
        "agent_workflow_package_count": len(agent_needs),
        "all_declared_package_requirements_covered": True,
        "nodejs_explicitly_declared": True,
        "image_build_performed": False,
        "rpm_repository_snapshotted": False,
        "complete_rpm_inventory_verified": False,
        "ci_job_uses_candidate": False,
        "job_runtime_dnf_eliminated": False,
        "runner_image_available_verified": False,
        "operator_ci_go": False,
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--recipe", type=Path, required=True)
    p.add_argument("--core", type=Path, required=True)
    p.add_argument("--agent", type=Path, required=True)
    args = p.parse_args()
    try:
        paths = (args.recipe, args.core, args.agent)
        if any(path.is_symlink() or not path.is_file() or path.stat().st_size > 60000 for path in paths):
            raise ContractError("missing, oversized or symlinked input")
        data = review(*(path.read_text(encoding="utf-8") for path in paths))
        print(json.dumps(data, sort_keys=True, indent=2))
    except (OSError, UnicodeError, ContractError):
        print("M4 TOOLCHAIN SOURCE CONTRACT: REJECTED", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
