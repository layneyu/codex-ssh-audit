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
            # Without a UTF-8 locale tmux may replace Unicode status text with underscores.
            locales = subprocess.check_output(["locale", "-a"], text=True).splitlines()
            utf8 = next((name for name in locales if name.lower().replace("-", "").endswith(".utf8")), None)
            self.assertIsNotNone(utf8, "a UTF-8 locale is required")
            env = dict(PATH=os.environ["PATH"], HOME=str(p/"home"), LC_ALL=utf8,
                       CODEX_SSH_REAL_BIN=str(ssh), CODEX_SSH_AUDIT_DIR=str(p/"audit"),
                       CODEX_SSH_WORKSPACE_AUDIT_DIR=str(p/"workspace"),
                       XDG_CONFIG_HOME=str(p/"config"), TERM="xterm", TMUX_TMPDIR=str(p/"tmux"),
                       HISTFILE=os.devnull)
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
                def opt(name):
                    return subprocess.check_output(["tmux","show-options","-v","-t",sid,name],env=env,text=True).strip()
                self.assertEqual(opt("status-position"),"top")
                self.assertEqual(opt("status-left"),"[RO|只读] ssh: example.com | 演示")
                b=run("--no-terminal","operator@example.com")
                self.assertNotEqual(b.returncode,0)
                self.assertIn("--purpose-zh",b.stderr)
                c=run("--no-terminal","--mutating","--purpose-zh","复用演示 #(touch marker)","--purpose-en","Synthetic reuse","operator@example.com")
                self.assertEqual(c.returncode,0,c.stderr)
                self.assertIn("复用tmux会话",c.stdout)
                log=next((p/"audit").glob("*.log")); l=log.read_text()
                self.assertIn("SESSION REUSED",l)
                self.assertIn("Synthetic reuse",l)
                self.assertEqual(opt("status-left"),"[RW|变更] ssh: example.com | 复用演示 ##(touch marker)")
                # Force evaluation of the status format: a literal purpose is not a command.
                rendered=subprocess.check_output(["tmux","display-message","-p","-t",sid,"#{E:status-left}"],env=env,text=True)
                self.assertIn("#(touch marker)",rendered)
                time.sleep(.2)
                self.assertFalse((p/"marker").exists())
                pane_after=subprocess.check_output(["tmux","capture-pane","-pt",sid,"-S","-"],env=env,text=True)
                self.assertNotIn("[RW|变更] ssh:",pane_after)
            finally:
                # A tmux command can return before its server and pane finish
                # exiting. Wait for the isolated processes before deleting HOME.
                result = subprocess.run(["tmux","list-panes","-a","-F","#{pid} #{pane_pid}"],
                                        env=env,capture_output=True,text=True,check=False)
                pids = {int(i) for i in result.stdout.split() if i.isdigit()}
                subprocess.run(["tmux","kill-server"],env=env,capture_output=True,check=False)
                end = time.monotonic() + 5
                while pids:
                    for pid in tuple(pids):
                        state = subprocess.run(["ps","-o","stat=","-p",str(pid)],
                                               capture_output=True,text=True,check=False).stdout.strip()
                        if not state or state.startswith("Z"):
                            pids.remove(pid)
                    if pids and time.monotonic() >= end:
                        self.fail(f"isolated tmux teardown did not finish: {sorted(pids)}")
                    if pids:
                        time.sleep(.05)
