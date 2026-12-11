#!/usr/bin/env python3
"""Offline regression tests for Fedora ABI evidence; no Podman/Fedora access."""

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/fedora-runtime-abi-preflight.py"
CORE = "a" * 40
AGENT = "b" * 40
IMAGE = "sha256:" + ("c" * 64)


@unittest.skipUnless(shutil.which("readelf") and shutil.which("gcc"), "requires readelf and gcc")
class FedoraAbiPreflightTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.binary = self.directory / "probe"
        source = self.directory / "probe.c"
        source.write_text("#include <stdio.h>\nint main(void) { puts(\"hello\"); return 0; }\n")
        subprocess.run(["gcc", str(source), "-o", str(self.binary)], check=True)

    def invoke(self, *args, artifacts=None):
        items = [self.binary] if artifacts is None else artifacts
        return subprocess.run(
            [
                sys.executable, str(SCRIPT),
                "--target-fedora", "45",
                "--core-sha", CORE,
                "--agent-sha", AGENT,
                "--image-digest", IMAGE,
                *args, *map(str, items),
            ],
            capture_output=True, text=True, check=False,
        )

    def test_records_elf_dependencies_without_running_it(self):
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["schema"], "gaudere.fedora-build-abi.v1")
        self.assertFalse(report["target"]["runtime_verified"])
        self.assertFalse(report["build_image"]["digest_verified_by_this_tool"])
        artifact, = report["artifacts"]
        self.assertEqual(artifact["filename"], "probe")
        self.assertEqual(artifact["sha256"], hashlib.sha256(self.binary.read_bytes()).hexdigest())
        self.assertEqual(artifact["bytes"], self.binary.stat().st_size)
        self.assertIn("libc.so.6", artifact["needed"])
        self.assertTrue(any(x.startswith("GLIBC_") for x in artifact["required_symbol_versions"]))
        self.assertNotIn(str(self.directory), result.stdout)

    @unittest.skipUnless(shutil.which("g++"), "requires g++")
    def test_reports_cpp_standard_library_requirements(self):
        cpp = self.directory / "sample.cpp"
        cpp.write_text(
            "#include <iostream>\n"
            "#include <string>\n"
            "int main() { std::cout << std::to_string(17); }\n"
        )
        executable = self.directory / "cpp-probe"
        subprocess.run(["g++", str(cpp), "-o", str(executable)], check=True)
        result = self.invoke(artifacts=[executable])
        self.assertEqual(result.returncode, 0, result.stderr)
        artifact, = json.loads(result.stdout)["artifacts"]
        self.assertIn("libstdc++.so.6", artifact["needed"])
        self.assertTrue(
            any(x.startswith("GLIBCXX_") for x in artifact["required_symbol_versions"])
        )

    def test_rejects_non_elf(self):
        bad = self.directory / "text"
        bad.write_text("not an ELF")
        result = self.invoke(artifacts=[bad])
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")

    def test_rejects_symlink(self):
        link = self.directory / "linked"
        link.symlink_to(self.binary)
        self.assertEqual(self.invoke(artifacts=[link]).returncode, 2)

    def test_rejects_directory(self):
        self.assertEqual(self.invoke(artifacts=[self.directory]).returncode, 2)

    def test_rejects_duplicate_filename(self):
        other = self.directory / "child"
        other.mkdir()
        (other / "probe").write_bytes(self.binary.read_bytes())
        self.assertEqual(
            self.invoke(artifacts=[self.binary, other / "probe"]).returncode,
            2,
        )

    def test_rejects_incorrect_git_revision(self):
        result = self.invoke("--core-sha", "not-a-commit")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")

    def test_rejects_incorrect_image_digest(self):
        result = self.invoke("--image-digest", "sha256:unverified")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")

    def test_rejects_invalid_fedora_release(self):
        result = self.invoke("--target-fedora", "rawhide")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")

    def test_report_is_reproducible(self):
        first, second = self.invoke(), self.invoke()
        self.assertEqual(first.returncode, 0)
        self.assertEqual(second.returncode, 0)
        self.assertEqual(first.stdout, second.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
