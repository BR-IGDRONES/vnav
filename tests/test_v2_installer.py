"""Installer tests (production P5, OR-01..OR-03). Uses --no-pip for speed; the full venv install is
run separately on the VPS (see deploy/vps/setup.md). Requires bash."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
INSTALL = os.path.join(ROOT, "deploy", "install.sh")

FORBIDDEN = [r"\bapt(-get)?\s+(upgrade|full-upgrade|dist-upgrade)\b", r"\bdo-release-upgrade\b",
             r"\bapt-mark\s+unhold\b", r"\bapt(-get)?\s+install\b.*\bnvidia", r"\bapt(-get)?\s+install\b.*\bcuda",
             r"\bapt(-get)?\s+install\b.*\btensorrt", r"\bapt(-get)?\s+install\b.*\blibnvinfer",
             r"/boot/", r"\bextlinux\b", r"\bjetson-io\b", r"\brm\b.*\s/(boot|usr/src)\b", r"\bdpkg\s+-i\b"]


def run(args, cwd=ROOT):
    return subprocess.run(["bash", INSTALL] + args, cwd=cwd, capture_output=True, text=True)


class TestInstaller(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="vnav-inst-test-")
        self.prefix = os.path.join(self.tmp, "vnav")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_static_no_forbidden_system_changes(self):
        """No executable line of the installer may upgrade apt packages, touch NVIDIA packages, the kernel or /boot."""
        with open(INSTALL, encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                code = line.split("#", 1)[0] if not line.lstrip().startswith("#") else ""
                for pat in FORBIDDEN:
                    self.assertIsNone(re.search(pat, code), f"install.sh:{n} forbidden: {line.strip()}")

    def test_dry_run_changes_nothing(self):
        r = run(["dry-run", "--prefix", self.prefix])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("DRY RUN complete", r.stdout)
        self.assertFalse(os.path.exists(self.prefix))

    def test_install_idempotent_and_current_points_to_release(self):
        r = run(["install", "--prefix", self.prefix, "--no-pip"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.path.islink(os.path.join(self.prefix, "current")))
        r2 = run(["install", "--prefix", self.prefix, "--no-pip"])
        self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
        self.assertIn("already installed", r2.stdout)

    def _copy_repo_with_version(self, version, break_it=False):
        dst = os.path.join(self.tmp, "src-" + version)
        shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns(".git", "__pycache__", "sim/results"))
        init = os.path.join(dst, "libs", "vnav_core", "__init__.py")
        with open(init, encoding="utf-8") as f:
            txt = f.read()
        txt = re.sub(r'__version__ = "[^"]+"', f'__version__ = "{version}"', txt)
        with open(init, "w", encoding="utf-8") as f:
            f.write(txt)
        if break_it:
            os.remove(os.path.join(dst, "libs", "vnav_core", "schemas.py"))
        return dst

    def test_rollback_switches_back(self):
        self.assertEqual(run(["install", "--prefix", self.prefix, "--no-pip"]).returncode, 0)
        new = self._copy_repo_with_version("2.0.1.dev0")
        r = run(["install", "--prefix", self.prefix, "--no-pip", "--src", new])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(os.readlink(os.path.join(self.prefix, "current")), "releases/2.0.1.dev0")
        r = run(["rollback", "--prefix", self.prefix])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(os.readlink(os.path.join(self.prefix, "current")), "releases/2.0.0.dev0")

    def test_failed_self_test_restores_previous_release(self):
        self.assertEqual(run(["install", "--prefix", self.prefix, "--no-pip"]).returncode, 0)
        bad = self._copy_repo_with_version("2.0.2.dev0", break_it=True)
        r = run(["install", "--prefix", self.prefix, "--no-pip", "--src", bad])
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(os.readlink(os.path.join(self.prefix, "current")), "releases/2.0.0.dev0",
                         "a release that fails self-test must not stay current")

    def test_uninstall_requires_yes_and_removes_prefix(self):
        self.assertEqual(run(["install", "--prefix", self.prefix, "--no-pip"]).returncode, 0)
        r = run(["uninstall", "--prefix", self.prefix])
        self.assertNotEqual(r.returncode, 0)
        self.assertTrue(os.path.isdir(self.prefix))
        r = run(["uninstall", "--prefix", self.prefix, "--yes"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(self.prefix))

    def test_uninstall_refuses_unexpected_prefix(self):
        r = run(["uninstall", "--prefix", "/usr", "--yes"])
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
