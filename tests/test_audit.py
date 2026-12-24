"""Synthetic local tests: never connects to a server or opens a desktop."""
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader("codex_ssh", str(ROOT / "codex-ssh"))
module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
loader.exec_module(module)
DEST = {"user": "operator", "host": "example.com", "port": "22"}
META = ["--read-only", "--purpose-zh", "检查演示状态", "--purpose-en", "Verify demo status"]

class TestAudit(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.p = Path(self.t.name)
        (self.p / "home").mkdir()
        self.fake = self.p / "fake-ssh"
        self.fake.write_text("#!/bin/sh\nprintf 'synthetic-output\\n'\nexit 0\n")
        self.fake.chmod(0o700)
        self.env = dict(PATH=os.environ["PATH"], HOME=str(self.p / "home"),
                        CODEX_SSH_REAL_BIN=str(self.fake),
                        CODEX_SSH_AUDIT_DIR=str(self.p / "audit"),
                        CODEX_SSH_WORKSPACE_AUDIT_DIR=str(self.p / "workspace"),
                        XDG_CONFIG_HOME=str(self.p / "config"), TERM="xterm")
    def invoke(self, args, **overrides):
        return subprocess.run([str(ROOT / "codex-ssh"), *args], env={**self.env, **overrides},
                              cwd=self.p, text=True, capture_output=True, timeout=10)
    def test_missing_purpose_refuses_before_ssh(self):
        r = self.invoke(["--wait", "--no-terminal", "operator@example.com", "status"])
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("--purpose-zh", r.stderr)
        self.assertNotIn("synthetic-output", r.stdout)
        self.assertFalse((self.p / "audit").exists())
    def test_invalid_intent_is_rejected_before_ssh(self):
        r = self.invoke(["--wait", "--no-terminal", "--purpose-zh", "演示", "--purpose-en", "Demo", "operator@example.com", "status"], CODEX_SSH_READ_ONLY="invalid")
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("synthetic-output", r.stdout)
        self.assertFalse((self.p / "audit").exists())

    def test_conflicting_cli_intent_is_rejected(self):
        r = self.invoke(["--wait", "--no-terminal", *META, "--mutating", "operator@example.com", "status"])
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("synthetic-output", r.stdout)
        self.assertFalse((self.p / "audit").exists())

    def test_wait_output_and_private_dual_log(self):
        r = self.invoke(["--wait", "--no-terminal", *META, "operator@example.com", "status"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("synthetic-output", r.stdout)
        log = next((self.p / "audit").glob("*.log"))
        other = next((self.p / "workspace").glob("*.log"))
        self.assertEqual(log.stat().st_ino, other.stat().st_ino)
        self.assertEqual(log.stat().st_mode & 0o777, 0o600)
        s = log.read_text()
        self.assertIn("检查演示状态", s); self.assertIn("Verify demo status", s)
        self.assertIn("metadata_policy: default", s)
        self.assertIn("ssh exited: 0", s)
    def test_bypass_is_visible_and_audited(self):
        r = self.invoke(["--wait", "--no-terminal", "operator@example.com", "status"],
                        CODEX_SSH_ALLOW_AUTO_PURPOSE="1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("enforcement bypassed", r.stderr)
        log = next((self.p / "audit").glob("*.log")).read_text()
        self.assertIn("metadata_policy: explicit-bypass", log)
    def test_window_default_and_explicit_suppression(self):
        # Headless real entry point must warn clearly instead of reporting a popup happened.
        r = self.invoke(["--wait", *META, "operator@example.com", "status"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("图形桌面", r.stderr)
        r = self.invoke(["--wait", "--no-terminal", *META, "operator@example.com", "status"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("图形桌面", r.stderr)
    def test_banner_and_reused_metadata(self):
        with patch.dict(os.environ, {"CODEX_SSH_ALLOW_AUTO_PURPOSE": ""}):
            text = module.build_pane_audit_banner(self.p/"log", "demo", DEST,
                                                  "检查", "Verify", "yes")
            self.assertIn("purpose_zh: 检查", text)
            self.assertIn("purpose_en: Verify", text)
            self.assertIn("operator@example.com:22", text)
            banner = module.create_audit_banner_file(text)
            self.addCleanup(banner.unlink)
            self.assertEqual(banner.stat().st_mode & 0o777, 0o600)
            self.assertEqual(banner.read_text(), text)
            log = self.p/"reuse.log"; log.touch()
            module.append_reuse_audit_note({"audit_log":str(log)}, {"read_only":"yes"},
                                           "yes", "二次检查", "Second check")
            self.assertIn("SESSION REUSED", log.read_text())
            self.assertIn("Second check", log.read_text())
    def test_launcher_failure_warning(self):
        with patch.dict(os.environ, {"DISPLAY":":dummy"}), patch.object(module.subprocess, "run") as run:
            run.return_value.returncode=9
            self.assertFalse(module.launch_audit_terminal(["fake-terminal"]))
    def test_redaction_is_best_effort(self):
        log=self.p/"audit.log"
        module.write_header(log, self.p/"workspace.log", "demo", DEST,
                            ["operator@example.com", "status token=SYNTHETICVALUE"], "")
        self.assertNotIn("SYNTHETICVALUE",log.read_text())
    def test_gui_helper_headless(self):
        r=subprocess.run([str(ROOT/"tmux-attach-terminal"),"demo","demo"],
                         env=self.env, capture_output=True, text=True, timeout=5)
        self.assertEqual(r.returncode,0)
        self.assertIn("no DISPLAY",r.stderr)

if __name__ == "__main__":
    unittest.main()
