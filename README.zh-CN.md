# codex-ssh-audit

面向运维及 AI 辅助工程的本地 SSH 审计包装器。

[English](README.md)

## 功能

- 使用 OpenSSH 与 tmux，记录目标、操作目的、命令、输出、退出码及 stdin 文件摘要与有限长度文本。
- 非交互会话启动（含复用）和 `--wait` 必须显式声明 `--read-only` 或 `--mutating`、`--purpose-zh`、`--purpose-en`。
- 有合适图形终端时，一次性调用默认显示实时审计窗口；交互式 tmux 在顶部状态栏显示当前声明 `[RO|只读]` / `[RW|变更]`、目标和简短中文目的；复用时刷新状态栏并追加新意图。状态栏不进入 pane 抓屏。无声明显示未知，显式豁免显示 `[AUTO|推断]`；标签只是审计声明，不是权限。两种互斥意图参数同时传入或非交互意图值非法，会在 SSH 前拒绝。窗口结束时显示适量日志并等待人工关闭，完整日志保存在磁盘。
- 默认全局日志及项目内硬链接，目录和文件使用私有权限；无桌面也可审计，`--no-terminal` 仅关闭弹窗，不取消日志。
- `--stdin-file` 投递本地脚本，`--send-file` 给已存在的交互会话发送多行命令；`--target` 配合本地配置走跳板机。

## 安全边界

这不是权限隔离或安全沙箱。不强制只读：标签是声明与启发式判断，不能阻止服务器被修改。已打开交互会话及 `--send-file` 不对每条命令强制意图，也无法阻止调用原生 SSH 绕过包装器。兼容旧任务的显式开关 `CODEX_SSH_ALLOW_AUTO_PURPOSE=1` 会跳过元数据要求，并在 stderr 和日志记录 bypass；不要全局启用。

日志可能包含真实命令、输出、路径、脚本与秘密；敏感字段仅尽力匹配脱敏，原始终端输出不会自动脱敏。不要把秘密放入参数或目的描述，演示使用合成数据，限定日志读取和留存周期。不要提交任何实际日志、凭据、跳板配置。日志可由本地所有者修改，不是防篡改合规审计仓库；滚动历史快照可能重复。

跳板二次连接使用 agent forwarding，只对可信授权主机使用，仍须核对主机指纹和最小权限。默认二跳账号是 root，应按实际需求配置最小权限账号。

## 安装（仅验证 Linux）

Python 3.8+、OpenSSH、tmux、Bash、GNU/Linux 常用工具（`ps`、`tail`、`setsid`、`wc`、`head`）。图形终端可选。安装：

```sh
git clone https://github.com/layneyu/codex-ssh-audit.git
cd codex-ssh-audit
mkdir -p "$HOME/bin"
install -m 700 codex-ssh tmux-attach-terminal "$HOME/bin/"
```

请确保 `$HOME/bin` 已加入 PATH。下列是保留的示例域名，实际执行需修改为已授权主机：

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

示例 `relay.example.json` 可复制到 `~/.config/codex-ssh/relay.json` 后在本地调整，禁止提交真实配置。全局日志和工作区硬链接需同一文件系统；可用 `CODEX_SSH_AUDIT_DIR`、`CODEX_SSH_WORKSPACE_AUDIT_DIR` 修改路径。详细环境变量见英文文档。图形终端启动器返回成功并不保证操作者实际看见窗口，故障时仍可查看文件日志。

## 验证

```sh
python3 -m unittest discover -s tests -v
RUN_TMUX_INTEGRATION=1 python3 -m unittest discover -s tests -v
```

测试在隔离临时 HOME、虚构 SSH 程序和专用 tmux socket 进行，不连接真实服务器、不打开实际桌面。已验证意图缺失拒绝、显式 bypass 标记、无图形告警/弹窗抑制、权限、硬链接、合成 token 脱敏、交互 pane 目的显示和复用校验及备注。未做真实远端主机或所有图形终端兼容组合验证。

## macOS 移植（尚未实机验证）

Python `fcntl.flock`、SSH、tmux 有对应实现，但 `setsid`、GNU `tail --pid`、`ps -o tpgid=` 参数及进程组行为、图形终端启动方式需要适配。Terminal/iTerm2 不能直接套用 Linux 图形启动代码。待实机验证 Homebrew 路径、Bash 版本、钥匙串/SSH_ASKPASS、前台进程识别、会话复用、退出码及中断清理、APFS 跨卷硬链接、窗口保留。首版不宣称 macOS 已支持。

MIT 许可证，详见 [LICENSE](LICENSE)。
