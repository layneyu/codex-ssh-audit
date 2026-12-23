"""Run inside a separate tmux socket using a local fake ssh executable."""
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

@unittest.skipUnless(shutil.which("tmux") and os.environ.get("RUN_TMUX_INTEGRATION") == "1", "opt-in local isolated tmux integration")
class TestTmux(unittest.TestCase):
    def test_banner_and_session_reuse(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            (p/"home").mkdir(); (p/"tmux").mkdir()
            ssh = p/"ssh"
            ssh.write_text('#!/bin/bash\nprintf "SYNTHETIC REMOTE READY\\n"\nwhile IFS= read -r line; do printf "DEMO: %s\\n" "$line"; done\n')
            ssh.chmod(0o700)
            env = dict(PATH=os.environ["PATH"], HOME=str(p/"home"),
                       CODEX_SSH_REAL_BIN=str(ssh), CODEX_SSH_AUDIT_DIR=str(p/"audit"),
                       CODEX_SSH_WORKSPACE_AUDIT_DIR=str(p/"workspace"),
                       XDG_CONFIG_HOME=str(p/"config"), TERM="xterm", TMUX_TMPDIR=str(p/"tmux"))
            def run(*args):
                return subprocess.run([str(ROOT/"codex-ssh"),*args], cwd=p, env=env,
                                      capture_output=True,text=True,timeout=8)
            try:
                a=run("--no-terminal","--read-only","--purpose-zh","演示","--purpose-en","Synthetic first","operator@example.com")
                self.assertEqual(a.returncode,0,a.stderr)
                sid=subprocess.check_output(["tmux","list-sessions","-F","#{session_name}"],env=env,text=True).strip()
                time.sleep(.2)
                pane=subprocess.check_output(["tmux","capture-pane","-pt",sid,"-S","-"],env=env,text=True)
                self.assertIn("SSH AUDIT INFO",pane)
                self.assertIn("Synthetic first",pane)
                self.assertIn("SYNTHETIC REMOTE READY",pane)
                b=run("--no-terminal","operator@example.com")
                self.assertNotEqual(b.returncode,0)
                self.assertIn("--purpose-zh",b.stderr)
                c=run("--no-terminal","--read-only","--purpose-zh","复用演示","--purpose-en","Synthetic reuse","operator@example.com")
                self.assertEqual(c.returncode,0,c.stderr)
                self.assertIn("复用tmux会话",c.stdout)
                log=next((p/"audit").glob("*.log")); l=log.read_text()
                self.assertIn("SESSION REUSED",l)
                self.assertIn("Synthetic reuse",l)
            finally:
                subprocess.run(["tmux","kill-server"],env=env,capture_output=True,check=False)
