# CineKiln 多宿主安装与卸载

[English instructions](#english)　[返回案例](README.md)

**只装到你选的助手。** 安装器把 Skill、命令行程序、模板、示例和许可一起复制到用户技能目录。安装好以后可以移走下载目录。不会下载依赖、连接模型、读取剧本或修改 PATH。用你信任的完整包，在能看到 `install.py` 的目录运行。以下示例在 macOS 实测，Python 3.11+，其他系统未实测。

## 给助手的安装步骤

先确认要安装的宿主。用户只要查看或试用时，不写用户目录。需要安装时，把下面三条命令中的 `codex` 全部换成目标宿主名。先运行第一条查看路径，遇到已有冲突或与用户指定范围不符就停止。不要改全局配置或切换账号。

```sh
python3 install.py install --host codex --dry-run
python3 install.py install --host codex
python3 install.py check --host codex
```

输出包含安装目录与 `CineKiln 0.1.0`。再用作品目录新开对话，选择技能，发送“只检查 CineKiln 版本，告诉我程序目录，不读剧本”。从用户自己的项目找到已安装副本才算验证了跨项目使用。

| 参数 | 默认位置 | 验证范围 |
| --- | --- | --- |
| `codex` | `~/.agents/skills/cinekiln` | Codex 技能列表已发现，输入 `$cinekiln` |
| `claude` | `~/.claude/skills/cinekiln` | Claude Code 命令列表已发现，输入 `/cinekiln` |
| `dsh` | `~/.dsh/skills/cinekiln` | DeepSeek Harness Web 的 `/cinekiln` 菜单已发现 |
| `workbuddy` | `~/.workbuddy/skills/cinekiln` | 已验证安装和本地程序。客户端识别待验证 |

上述检查未调用付费模型，不能保证自动选中技能。有 `CLAUDE_CONFIG_DIR` 或 `DSH_HOME` 时使用对应目录下的 skills。自定义安装用 `--skills-dir "/实际路径/skills"`，只配一个宿主，后续检查、更新、卸载重复传同一路径。这个参数不会替宿主注册新搜索路径。

## 一次装多个宿主

只在需要时重复指定。若发生中途错误，请按宿主分别检查。各副本独立维护。

```sh
python3 install.py install --host codex --host claude --host dsh --host workbuddy
python3 install.py check --host codex --host claude --host dsh --host workbuddy
```

## 看不见技能时

- **先试用。** Codex 打开完整源码目录时可用项目级入口。若已安装又打开了源码根，可能同时出现项目与用户入口。请改用独立作品目录。不要只复制源码里的 skills/cinekiln。
- **检查实际路径。** 在新会话让助手读取上方 check 返回目录中的 SKILL.md，进入该目录运行 `python3 -B -m cinekiln --version`。运行时保留 -B，避免在安装目录生成缓存。没有命令执行能力的宿主只能提供文本建议。
- **WorkBuddy。** 可改用技能页的「添加技能 → 上传技能」，选择独立的 cinekiln 技能 ZIP，勿传完整源码压缩包。按客户端方式管理导入副本，避免同时用两种方式安装。客户端导入、脚本执行及刷新行为需在你的版本上验证。
- **保护作品。** 将剧本、报告和复跑记录放在独立作品目录。安装器遇到同名外部目录、额外文件、改过的副本或链接路径会停止。若出现缓存、访达元数据或笔记，先检查、移出并备份。不要强制删除目录或修改清单来绕过保护。

## 更新和卸载

取得新版完整目录，在新版根执行。更新按本地包内容替换，不联网查版本，务必先核对来源。用原安装方式指定宿主和自定义路径。

```sh
python3 install.py update --host codex --dry-run
python3 install.py update --host codex
python3 install.py check --host codex
```

仅在需要移除时执行下面两行。卸载只处理该宿主的已管理副本，保留作品目录和其他宿主。完成后重开对话。下载目录已移走时，可用 check 返回目录里的 install.py 绝对路径代替命令中的 install.py。

```sh
python3 install.py uninstall --host codex --dry-run
python3 install.py uninstall --host codex
```

## English

Use a trusted full extraction with Python 3.11+. Run the first three commands above from the folder containing install.py. Replace codex with claude, dsh or workbuddy. Inspect the preview, install, then check for the path and version. Repeat --host to select multiple hosts. Each receives its own offline copy. No package manager or model credentials are needed.

Reopen your own project outside the checkout. Choose the Skill and ask only for its version. The Codex skill list, Claude Code command list and DSH Web menu were verified on macOS. For WorkBuddy, only file installation and local execution were tested. If available, use its Skills upload dialog with the separate skill ZIP instead of the installer. Manage imports in the client. No automatic routing, live inference or other operating system is assumed.

If discovery fails, ask the assistant to read SKILL.md in the reported directory and run `python3 -B -m cinekiln --version` there. Keep scripts and reports outside it. A custom --skills-dir selects one existing discovery root for one host. Supply it consistently for each action. Run update from a fresh full package, or uninstall only when removing a managed copy. Preview with --dry-run. Back up local edits and move extra files out before retrying. Symlinks and unmanaged copies are protected. Multiple hosts are processed separately.

[Codex](https://developers.openai.com/codex/skills/) / [Claude Code](https://code.claude.com/docs/en/skills) / [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/subsystems/skills.md) / [WorkBuddy](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/FAQ)
