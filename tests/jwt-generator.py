#!/usr/bin/env python3
"""Exercise the Compose generator with synthetic output; no clients are started."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class JwtGeneratorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo = Path(__file__).resolve().parents[1]
        config = json.loads(subprocess.check_output(
            ["docker", "compose", "config", "--format", "json"], cwd=cls.repo,
            env={**os.environ, "jwt_secret": "must-not-be-interpolated"},
        ))
        entrypoint = config["services"]["jwt-generator"]["entrypoint"]
        assert entrypoint[:2] == ["/bin/sh", "-c"]
        assert "must-not-be-interpolated" not in entrypoint[2]
        # `config` escapes literal dollars so its output can be loaded as a
        # Compose file again. Undo that serialization for direct shell execution.
        cls.script = entrypoint[2].replace("$$", "$")

    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory(prefix="giwa-jwt-test-")
        self.addCleanup(self.scratch.cleanup)
        self.root = Path(self.scratch.name)
        self.shared = self.root / "shared"
        self.shared.mkdir()
        self.key = self.shared / "jwtsecret.key"
        self.bin = self.root / "bin"
        self.bin.mkdir()
        openssl = self.bin / "openssl"
        openssl.write_text("""#!/bin/sh
printf called > "$GIWA_TEST_CALLED"
case "$GIWA_TEST_MODE" in
  success) printf '%s\\n' aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa ;;
  empty-failure) exit 1 ;;
  partial-failure) printf truncated-output; exit 1 ;;
esac
""")
        openssl.chmod(0o700)

    def run_generator(self, mode="success"):
        env = {
            "PATH": str(self.bin) + os.pathsep + os.defpath,
            "GIWA_TEST_MODE": mode,
            "GIWA_TEST_CALLED": str(self.root / "called"),
        }
        # Only redirect the fixed shared-volume path to this test's filesystem.
        script = self.script.replace("/shared/", str(self.shared) + "/")
        return subprocess.run(["/bin/sh", "-c", script], env=env, capture_output=True, timeout=5)

    def assert_key_generated(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.key.read_bytes(), b"a" * 64)
        self.assertEqual(result.stdout, b"")
        self.assertFalse((self.shared / "jwtsecret.key.tmp").exists())

    def test_missing_key_is_generated_without_a_trailing_newline(self):
        self.assert_key_generated(self.run_generator())

    def test_empty_key_is_regenerated(self):
        self.key.touch()
        self.assert_key_generated(self.run_generator())

    def test_existing_key_is_preserved_without_running_openssl(self):
        self.key.write_bytes(b"b" * 64)
        self.assertEqual(self.run_generator("empty-failure").returncode, 0)
        self.assertEqual(self.key.read_bytes(), b"b" * 64)
        self.assertFalse((self.root / "called").exists())

    def test_openssl_failure_with_no_output_is_not_success(self):
        self.assertNotEqual(self.run_generator("empty-failure").returncode, 0)
        self.assertFalse(self.key.exists())

    def test_openssl_failure_with_partial_output_is_not_success(self):
        self.assertNotEqual(self.run_generator("partial-failure").returncode, 0)
        self.assertFalse(self.key.exists())

    def test_temporary_file_write_failure_is_not_success(self):
        (self.shared / "jwtsecret.key.tmp").mkdir()
        self.assertNotEqual(self.run_generator().returncode, 0)
        self.assertFalse(self.key.exists())


if __name__ == "__main__":
    unittest.main()
