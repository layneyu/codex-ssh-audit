# codex-ssh-audit

A local SSH audit wrapper for operators and AI-assisted engineering workflows.

[简体中文](README.zh-CN.md)

## What it does

- Uses OpenSSH and tmux; records declared operation intent, target, command, output, exit status, and (where provided) a digest and bounded text excerpt of stdin.
- Requires explicit `--read-only` or `--mutating`, `--purpose-zh`, and `--purpose-en` for non-interactive session starts (including reuse) and `--wait`.
- Opens an audit terminal for one-shot calls by default when a supported graphical terminal is available; interactive tmux panes show the intent banner. A tmux session has a top status bar with the current declared `[RO|只读]` or `[RW|变更]`, target and short Chinese purpose; reuse refreshes the bar and adds a purpose annotation to its existing local log. The bar is outside the captured pane. Missing interactive declarations are shown as unknown and explicit bypass as `[AUTO|推断]`; these are advisory labels, not permissions. A conflicting pair of intent flags or an invalid non-interactive intent is rejected before SSH. Exiting the audit terminal presents a bounded log view and waits for the operator to close it; the full file remains on disk.
- Maintains a private global log and a project-local hardlink on the same filesystem, with a generated ignore rule. Auditing still works headless; `--no-terminal` suppresses the popup, not the log.
- Supports `--stdin-file` for a local script and `--send-file` for an existing interactive session. `--target` can use an explicitly configured relay.

## Important security boundaries

This is an **operator aid, not a sandbox or access-control system**. Read-only/mutating labels are declarations and heuristics; they do not prevent a command from modifying a server. Existing interactive sessions can run commands without per-command labels. `--send-file` targets an existing session and is not a new session-start policy check. A caller can bypass the wrapper entirely using another SSH client. The explicit opt-out `CODEX_SSH_ALLOW_AUTO_PURPOSE=1` permits legacy session starts and marks the bypass in the log and stderr. Do not enable it globally.

Local logs may contain sensitive command arguments, output, paths, or script content, including credentials printed by remote programs. Limited pattern redaction is best effort only: it cannot detect all secrets, and raw terminal output is deliberately retained. Do not put secrets in command lines or purposes, use synthetic fixtures for demos, restrict log access, and define a local retention policy. Never publish or commit real logs, credentials, or relay configuration. These files are mutable by their owner; this is not tamper-evident, immutable or compliance-certified audit storage. Terminal scrollback snapshots may duplicate previously recorded output.

`--target` uses an SSH second hop and agent forwarding; it is not a replacement for trusted-host, least-privilege or host-key validation policies. Configure relay and hop accounts only for authorized servers; avoid privileged hop accounts unless explicitly required.

## Installation (Linux validated)

Requirements: Python 3.8+, OpenSSH, tmux, Bash, and standard GNU/Linux utilities (`ps`, `tail`, `setsid`, `wc`, `head`). A compatible terminal is optional for headless use. Supported launcher command formats include kitty, GNOME Terminal, Alacritty, xfce4-terminal and xterm; availability and graphical display behavior depend on your environment.

```sh
git clone https://github.com/layneyu/codex-ssh-audit.git
cd codex-ssh-audit
mkdir -p "$HOME/bin"
install -m 700 codex-ssh tmux-attach-terminal "$HOME/bin/"
# Ensure $HOME/bin is on PATH.
```

Examples use reserved example domains, not real targets:

```sh
codex-ssh --wait --read-only \
  --purpose-zh "读取演示主机的磁盘空间" \
  --purpose-en "Inspect disk usage on the demonstration host" \
  operator@example.com 'df -h'

codex-ssh --read-only \
  --purpose-zh "打开审计演示会话" \
  --purpose-en "Open an audited demonstration session" \
  operator@example.com

codex-ssh --send-file ./checks.sh operator@example.com
codex-ssh --list
codex-ssh --kill example.com
```

The first example needs a real, authorized host and appropriate credentials when used outside this example. Session reuse is keyed by workspace, destination, final target and SSH options.

For a relay, copy the fictional `relay.example.json` to `~/.config/codex-ssh/relay.json` and adapt it locally. Environment overrides: `CODEX_SSH_RELAY_HOST`, `CODEX_SSH_RELAY_USER`, `CODEX_SSH_RELAY_PORT`, `CODEX_SSH_RELAY_ALIASES`, `CODEX_SSH_HOP_USER`; `CODEX_SSH_HOP_SUDO=1` is an explicitly privileged optional path. Default second-hop user is root; set a least-privilege account appropriate to your site. The relay file is neither bundled with real settings nor required for direct SSH.

`CODEX_SSH_AUDIT_DIR` and `CODEX_SSH_WORKSPACE_AUDIT_DIR` override log directories; both must be on the same filesystem for hardlinks. `CODEX_TERMINAL` selects a graphical terminal; `CODEX_NO_TERMINAL=1` disables its launch. A platform-specific launcher failure is reported when detectable, but a successfully launched background terminal process is not proof that a human saw the window.

## Verification

```sh
python3 -m unittest discover -s tests -v
RUN_TMUX_INTEGRATION=1 python3 -m unittest discover -s tests -v
```

The tests operate on a temporary HOME, fake SSH executable, local files and optional isolated tmux socket. They never connect to a host or open a real desktop. Initial verification on Linux covers mandatory metadata, explicit bypass marking, headless warning and suppression, log/hardlink protection, redaction of a synthetic token, purpose pane banner, and reuse rejection/annotation. Real graphical terminal combinations and real remote systems are not covered by these synthetic tests.

## macOS portability (not yet validated)

Python's `fcntl.flock`, OpenSSH and tmux have macOS counterparts, but the helper uses GNU/Linux-specific assumptions: `setsid`, GNU `tail --pid` and `ps -o tpgid=` semantics, graphical terminal arguments and process group behavior. macOS Terminal/iTerm2 require a different launcher, and Homebrew paths need explicit verification. Test installation, Python version, SSH/keychain/askpass behavior, tmux foreground detection and reuse, stdin and exit-code capture, link permissions across APFS volumes, interrupt cleanup, GUI launch and post-exit retention on a real Mac. No macOS support claim is made for this initial Linux release.

## License

MIT ([LICENSE](LICENSE)).
