#!/usr/bin/env python3
"""Static policy tests for the proposed Fedora toolchain Containerfile.

No image is built or pulled. These checks are deliberately narrower than
a container security audit.
"""

import re
import unittest
from pathlib import Path

CONTAINERFILE = (
    Path(__file__).resolve().parents[1] / "Containerfile.fedora-target-build"
)


class FedoraTargetBuilderContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lines = CONTAINERFILE.read_text().splitlines()
        cls.active = [
            line.strip()
            for line in cls.lines
            if line.strip() and not line.lstrip().startswith("#")
        ]

    def test_explicit_base_image_parameter(self):
        self.assertIn(
            "ARG FEDORA_BASE_IMAGE=registry.fedoraproject.org/fedora:45",
            self.active,
        )
        self.assertEqual(self.active.count("FROM ${FEDORA_BASE_IMAGE}"), 1)
        self.assertEqual(sum(x.startswith("FROM ") for x in self.active), 1)

    def test_no_application_sources_or_secrets_embedded(self):
        active = "\n".join(self.active).lower()
        for forbidden in (
            "copy ", "add ", "git clone", "curl ", "wget ", ".ssh",
            "secret", "entrypoint ", "privileged", "/var/lib/gaudere",
            "podman ", "docker ", "systemctl ",
        ):
            self.assertNotIn(forbidden, active)

    def test_installs_minimal_required_build_dependencies(self):
        active = "\n".join(self.active)
        self.assertEqual(active.count("dnf -y install"), 1)
        required = (
            "autoconf", "automake", "binutils", "gcc-c++", "git", "json-devel",
            "libcurl-devel", "libtool", "make", "pkgconf-pkg-config", "python3",
            "sqlite-devel", "tar", "util-linux",
        )
        self.assertTrue(all(re.search(r"(?m)^" + re.escape(x) + r"\s*\\?\s*$", active)
                            for x in required))
        self.assertIn("dnf clean all", active)

    def test_no_source_fetch_or_build_at_image_creation(self):
        active = "\n".join(self.active)
        self.assertEqual(sum(x.startswith("RUN ") for x in self.active), 1)
        self.assertTrue(active.endswith('CMD ["/bin/bash"]'))
        self.assertIn("WORKDIR /workspace", self.active)

    def test_no_direct_push_or_production_install(self):
        active = "\n".join(self.active)
        for forbidden in ("git push", "make install", "podman pull",
                          "runtime.sock", "host.containers.internal"):
            self.assertNotIn(forbidden, active)


if __name__ == "__main__":
    unittest.main(verbosity=2)
