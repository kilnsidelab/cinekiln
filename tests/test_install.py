"""Use disposable homes even if real host configuration variables are present."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import install


ROOT = Path(__file__).resolve().parents[1]
HOSTS = {"codex": ".agents", "claude": ".claude", "dsh": ".dsh", "workbuddy": ".workbuddy"}
CODEX = ("--host", "codex")


class Installer(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve() / "隔离 HOME"
        self.home.mkdir()
        self.env = os.environ.copy()
        self.env.update(HOME=str(self.home), USERPROFILE=str(self.home), PYTHONDONTWRITEBYTECODE="1")
        for key in ("DSH_HOME", "CLAUDE_CONFIG_DIR", "PYTHONPATH", "PYTHONHOME"):
            self.env.pop(key, None)
        self.target = self.home / ".agents/skills/cinekiln"

    def invoke(self, *args, script=ROOT / "install.py", ok=True):
        run = subprocess.run(
            [sys.executable, "-B", str(script), *map(str, args)],
            cwd=self.home, env=self.env, capture_output=True, text=True, check=False,
        )
        self.assertEqual(run.returncode == 0, ok, run.stdout + run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        return run.stdout if ok else run.stderr

    def checkout(self):
        folder = self.home / "发布源"
        for name in install.FILES:
            rel = "skills/cinekiln/SKILL.md" if name == "SKILL.md" else name
            (folder / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, folder / rel)
        return folder

    def test_explicit_hosts_and_custom_root(self):
        self.invoke("install", ok=False)
        self.invoke("install", "--host", "unknown", ok=False)
        custom = self.home / "我的 skills"
        self.invoke("install", *CODEX, "--host", "claude", "--skills-dir", custom, ok=False)
        self.invoke("install", *CODEX, "--skills-dir", custom, "--skills-dir", custom, ok=False)
        self.assertFalse(list(self.home.iterdir()))
        args = (*CODEX, "--skills-dir", custom)
        self.invoke("install", *args)
        self.invoke("install", *CODEX, "--skills-dir", custom / "cinekiln/examples", ok=False)
        self.assertIn(str(custom / "cinekiln"), self.invoke("check", *args))
        self.assertFalse(self.target.exists())
        self.invoke("uninstall", *args)
        self.assertFalse((custom / "cinekiln").exists())

    def test_four_hosts_and_installed_copy(self):
        args = [item for host in HOSTS for item in ("--host", host)]
        self.invoke("install", *args, *CODEX)
        result = self.invoke("check", *args, script=self.target / "install.py")
        self.assertEqual(result.count("CineKiln "), 4)
        for base in HOSTS.values():
            path = self.home / base / "skills/cinekiln"
            self.assertIn(str(path), result)
            self.assertEqual((path / "SKILL.md").read_bytes(),
                             (ROOT / "skills/cinekiln/SKILL.md").read_bytes())
            self.assertFalse(any(p.is_symlink() or p.name == "__pycache__" for p in path.rglob("*")))
            for name in ("LICENSE", "NOTICE", "LICENSING.md", "BRAND.md", "install.py",
                         "templates/scene.schema.json", "examples/laundry/scene.txt"):
                self.assertEqual((path / name).read_bytes(), (ROOT / name).read_bytes())
        run = subprocess.run(
            [sys.executable, "-B", "-m", "cinekiln", "direct", "examples/laundry/scene.txt"],
            cwd=self.target, env=self.env, capture_output=True, text=True, check=False,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("导演工作稿", run.stdout)
        self.invoke("uninstall", *args)
        self.invoke("uninstall", *args)
        for base in HOSTS.values():
            self.assertFalse((self.home / base / "skills/cinekiln").exists())

    def test_environment(self):
        self.env.update(DSH_HOME=str(self.home / "dsh config"), CLAUDE_CONFIG_DIR="~/claude config")
        self.invoke("install", "--host", "claude", "--host", "dsh")
        for name in ("claude", "dsh"):
            self.assertTrue((self.home / f"{name} config/skills/cinekiln/SKILL.md").is_file())
            self.assertFalse((self.home / HOSTS[name]).exists())

    def test_idempotence_and_preview(self):
        self.invoke("check", *CODEX, ok=False)
        self.invoke("update", *CODEX, ok=False)
        self.invoke("install", *CODEX, "--dry-run")
        self.assertFalse(list(self.home.iterdir()))
        self.invoke("install", *CODEX)
        stamp = (self.target / install.MARKER).stat()
        for action in ("install", "update", "uninstall", "check"):
            self.invoke(action, *CODEX, "--dry-run")
        self.invoke("install", *CODEX)
        self.invoke("update", *CODEX)
        self.assertEqual(stamp, (self.target / install.MARKER).stat())

    def test_allowlist_and_real_update(self):
        source = self.checkout()
        script = source / "install.py"
        for name in ("cinekiln/local.py", "templates/secret.md", "examples/laundry/private.txt",
                     "cinekiln/__pycache__/cache.pyc", "skills/cinekiln/draft.txt", ".env"):
            (source / name).parent.mkdir(parents=True, exist_ok=True)
            (source / name).write_text("private", encoding="utf-8")
        self.invoke("install", *CODEX, script=script)
        files = {p.relative_to(self.target).as_posix() for p in self.target.rglob("*") if p.is_file()}
        self.assertEqual(files, {*install.FILES, install.MARKER})
        (source / "cinekiln/__init__.py").write_text('__version__ = "9.8.7"\n', encoding="utf-8")
        self.invoke("install", *CODEX, script=script, ok=False)
        self.invoke("update", *CODEX, "--dry-run", script=script)
        self.assertNotIn("9.8.7", self.invoke("check", *CODEX, script=script))
        self.invoke("update", *CODEX, script=script)
        self.env["PYTHONPATH"] = str(ROOT)
        self.assertIn("CineKiln 9.8.7", self.invoke("check", *CODEX))
        self.invoke("install", "--host", "claude", script=self.target / "install.py")
        self.assertIn("CineKiln 9.8.7", self.invoke("check", "--host", "claude"))

    def test_unknown_target_aborts_preflight(self):
        self.target.mkdir(parents=True)
        outside = self.target / "SKILL.md"
        outside.write_text("unmanaged", encoding="utf-8")
        for action in ("install", "check", "update", "uninstall"):
            self.invoke(action, *CODEX, ok=False)
        self.invoke("install", "--host", "claude", *CODEX, ok=False)
        self.assertFalse((self.home / ".claude").exists())
        self.assertEqual(outside.read_text(encoding="utf-8"), "unmanaged")

    def test_local_changes_protected(self):
        self.invoke("install", *CODEX)
        for name in ("SKILL.md", "cinekiln/direct.py", install.MARKER, "examples/draft.txt"):
            with self.subTest(name=name):
                entry = self.target / name
                original = entry.read_bytes() if entry.exists() else None
                entry.write_bytes(b"local edits")
                for action in ("install", "check", "update", "uninstall"):
                    self.invoke(action, *CODEX, ok=False)
                    self.assertEqual(entry.read_bytes(), b"local edits")
                if original is None:
                    entry.unlink()
                else:
                    entry.write_bytes(original)
        extra = self.target / "empty"
        extra.mkdir()
        self.invoke("uninstall", *CODEX, ok=False)
        self.assertTrue(extra.exists())
        extra.rmdir()
        (self.target / "NOTICE").unlink()
        self.invoke("update", *CODEX, ok=False)
        self.invoke("uninstall", *CODEX, ok=False)

    def test_refuse_links(self):
        real = self.home / "unrelated"
        real.mkdir()
        self.target.parent.mkdir(parents=True)
        for destination in (real, self.home / "dangling"):
            self.target.symlink_to(destination, target_is_directory=True)
            self.invoke("install", *CODEX, ok=False)
            self.invoke("uninstall", *CODEX, ok=False)
            self.assertTrue(self.target.is_symlink())
            self.target.unlink()
        linked = self.home / "linked"
        linked.symlink_to(real, target_is_directory=True)
        self.invoke("install", *CODEX, "--skills-dir", linked, ok=False)
        self.assertFalse(list(real.iterdir()))
        self.invoke("install", *CODEX)
        original = self.target / "NOTICE"
        original.rename(real / "NOTICE")
        original.symlink_to(real / "NOTICE")
        for action in ("check", "update", "uninstall"):
            self.invoke(action, *CODEX, ok=False)
        self.assertTrue((real / "NOTICE").is_file())

    def test_broken_source_leaves_previous_installation(self):
        self.invoke("install", *CODEX)
        source = self.checkout()
        (source / "examples").rename(self.home / "other examples")
        (source / "examples").symlink_to(self.home / "other examples", target_is_directory=True)
        self.invoke("update", *CODEX, script=source / "install.py", ok=False)
        self.invoke("check", *CODEX)
        (source / "examples").unlink()
        self.invoke("update", *CODEX, script=source / "install.py", ok=False)
        self.invoke("check", *CODEX)

    def test_interrupted_swap_restores_original(self):
        self.invoke("install", *CODEX)
        before = install.installed(self.target)
        files = install.payload()
        files["SKILL.md"] += b"\n# Test revision\n"
        rename = Path.rename

        def interrupted(path, dest):
            if path.name == "new" and dest == self.target:
                raise OSError("simulated interruption")
            return rename(path, dest)

        with patch.object(Path, "rename", interrupted):
            with self.assertRaisesRegex(OSError, "simulated interruption"):
                install.change(self.target, before, files)
        self.assertEqual(install.installed(self.target), before)
        self.assertEqual(list(self.target.parent.iterdir()), [self.target])
        self.invoke("check", *CODEX)

    def test_unrunnable_upgrade_keeps_working_copy(self):
        self.invoke("install", *CODEX)
        old = install.installed(self.target)
        source = self.checkout()
        (source / "cinekiln/__main__.py").write_text("raise SystemExit(2)", encoding="utf-8")
        self.invoke("update", *CODEX, script=source / "install.py", ok=False)
        self.assertEqual(install.installed(self.target), old)
        self.assertIn("CineKiln ", self.invoke("check", *CODEX))
