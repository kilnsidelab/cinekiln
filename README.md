![CineKiln 铸镜](docs/assets/banner.png)

[English](README.en.md)　 `v0.1.0`　 `Python 3.11+`　 [Apache 2.0](LICENSE)

**给 AI 助手的单场导演工具。** 用一场中文双人戏比较拍法、排练动作、连续改稿，再核对交给剧组的分镜。

[读导演稿](examples/laundry/Director.md) · [下载与安装](#安装-skill) · [离线试跑](#离线演示) · [演示 MP4](docs/media/demo-16x9.mp4)

## 弟弟还没说完，要切到姐姐吗？

弟弟说“那封信，我没见过。”姐姐知道他在撒谎。你想让观众等他说完才看出来。

![左侧是姐弟同框，右侧是姐姐折衣服的近景。](docs/assets/laundry.webp)

*洗衣店，15 秒。左为双人同框，右为姐姐近景。AI 示意图，工具输出为文字。*

**先试同框。** 第 7 秒切近景，观众会提前盯住姐姐。让她继续抹平衬衫。弟弟的尾音落下，手再走一点，第 12 秒停在折痕上。

**改成一镜到底。** 撤回切听者的备选。若看不清手，先移开遮挡。若看清了却以为她刚听说，回查前文有什么证据说明她早就知道。

[原剧本](examples/laundry/source.txt) / [场景单](examples/laundry/rehearsal.txt) / [导演工作稿](examples/laundry/Director.md) / [终稿回执](examples/laundry/Receipt.txt)

## 安装 Skill

**第一次使用，下载[完整项目 ZIP](https://github.com/kilnsidelab/cinekiln/releases/download/v0.1.0/CineKiln-0.1.0.zip)。** 解压后打开 `cinekiln`，确认能看到 `install.py` 和 `INSTALL.md`。如果从 **Code → Download ZIP** 下载 main 分支，请打开 `cinekiln-main`。需要 Python 3.11+，无需 pip 或指定模型。

- **只试一场**　直接[离线演示](#离线演示)，或用 Codex 打开含隐藏目录 `.agents` 的项目根。
- **只要技能**　下载[独立 Skill ZIP](https://github.com/kilnsidelab/cinekiln/releases/download/v0.1.0/cinekiln-skill.zip)。解压后进入内层 `cinekiln`，保留隐藏清单，按下方命令安装。[两种下载方式与校验](INSTALL.md)
- **看 50 秒演示**　[横屏](docs/media/demo-16x9.mp4) · [竖屏](docs/media/demo-9x16.mp4)。演示按实跑结果剪排。在 GitHub 文件页点 **Download raw file** 下载 MP4，或打开完整包里的 `docs/media`。

把下面这句话发给能执行本地命令的助手。将 Codex 换成你使用的宿主即可。

> 请先确认当前文件夹里有 install.py，有 INSTALL.md 则先阅读。用 install.py 只为 Codex 安装 CineKiln。先预览路径，同名冲突就停。安装后检查版本，告诉我如何在另一个项目使用。不要打开我的剧本。

也可直接在解压目录运行对应的一行。每个宿主各有一份，移走下载目录仍可用。

| 宿主 | 安装命令 | 在新会话中调用 |
| --- | --- | --- |
| Codex | `python3 install.py install --host codex` | `$cinekiln` |
| Claude Code | `python3 install.py install --host claude` | `/cinekiln` |
| DeepSeek Harness | `python3 install.py install --host dsh` | `/cinekiln` |
| WorkBuddy | `python3 install.py install --host workbuddy` | 技能 → 已安装，查找 `cinekiln` |

安装后运行 `python3 install.py check --host codex`（替换末尾宿主名）。在自己的作品目录重开会话。程序可运行与宿主能发现技能要分别验证。[多端安装、更新与卸载](INSTALL.md)

## 换成自己的戏

先发“用 CineKiln，只检查安装并告诉我程序版本”。再贴下面的请求和一段有权处理的剧本。宿主负责自然语言读本，可能联网或计费。离线程序只处理场景单和标注。

```text
用 CineKiln 帮我选一个拍法，写明另一种拍法会丢掉什么。
给演员和摄影各一条能试的指令，说明怎样判断没拍对。
把原稿、场景单、导演稿和终稿回执分开存到产品仓库外的作品目录。
附上复跑命令，告诉我下一次该从哪个文件接着改。
```

下一轮可以说“这一版必须一镜到底，沿用上一版场景单，保留原词，列出撤回的建议”。再下一轮说“机位也固定，其他条件不变。核对我要交付的文件”。**持续要求写进场景单**，命令行选项只管本次。

## 离线演示

macOS 可以运行 [体验铸镜.command](体验铸镜.command)。菜单 5 可另存场景单。也可在项目根目录用 macOS 或 Linux 终端按顺序运行下面这个示例，保持同一终端。演示会在上一级目录新建独立文件夹，请确保该位置可写、私密且不在其他仓库中。

```sh
python3 -B -m cinekiln --version
work=$(mktemp -d "../CineKiln.XXXXXX") || exit 1
echo "$work"
cp examples/laundry/source.txt "$work/source.txt"
cp examples/laundry/rehearsal.txt "$work/v1.txt"
python3 -B -m cinekiln direct "$work/v1.txt" --source "$work/source.txt" > "$work/v1.md"
python3 -B -m cinekiln direct "$work/v1.txt" --source "$work/source.txt" --previous "$work/v1.txt" --one-take --save-scene "$work/v2.txt" > "$work/v2.md"
sed 's/^限制：/限制：固定机位。/' "$work/v2.txt" > "$work/v3.txt"
python3 -B -m cinekiln direct "$work/v3.txt" --source "$work/source.txt" --previous "$work/v2.txt" > "$work/v3.md"
python3 -B -m cinekiln direct "$work/v3.txt" --source "$work/source.txt" --previous "$work/v2.txt" --final "$work/v3.md" > "$work/receipt.txt"
cat "$work/receipt.txt"
```

| 版本 | 你应该看到什么 |
| --- | --- |
| v1 | 同框和切听者两种选择。 |
| v2 | 一镜到底，撤回近景。打开 v2.txt 能看到新增限制。 |
| v3 | 固定机位和一镜到底同时保留。回执显示“已核字段一致”。 |

把第二次的场景单保存下来，换终端后可将 `work` 重新设为实际作品路径。另存自己的戏可在上面创建的新目录里运行 `python3 -B -m cinekiln ask --save-scene "$work/my.txt" > "$work/my.md"`。只预览时运行 `python3 -B -m cinekiln ask`。看[场景单示例](examples/laundry/rehearsal.txt)和[字段说明](skills/cinekiln/SKILL.md)。

## 接续与交付

- 保存原稿和每版命令。下一轮复制上版 **.txt 场景单**，保留原词、人物与原有限制，另加新条件。`--previous` 接上版场景单，不接报告或回执。保留「动作」栏原文。只改演法时，把细节写进「起势」「转折」「落点」或「现场指令」。要更换剧情前提请另开基线。
- `--save-scene` 将本次生效的禁切、必切与方法选项写入新场景单，只在可试时保存，已有场景单不覆盖。外部原稿、前版与时间标注还需保留。终端的 `>` 会覆盖文件，另起版本请使用新文件名。
- 固定机位限制运镜，一镜到底限制剪切。两者可以并用。要求一镜到底又强制切镜才冲突。无对白可用 `--require-cut` 试切反应近景。
- `--final` 检查实际交付文件，沿用有效场景单及相同的原稿、前版和标注。试着只把 v3.md 的落点时间改错，再核对一份副本。程序会指出差异。采纳新指令时先回填场景单，再出新稿。
- 回执只说明可识别字段与模板的关系。有限规则会漏掉代词、改写、区间或隐含矛盾。角色动机、动作能否拍出、观众是否读懂都需人复看。它不看回片，也不验证整集。

## 遇到问题

| 现象 | 恢复办法 |
| --- | --- |
| 找不到 Skill 或 `No module named cinekiln` | 仅复制源码内的技能目录会缺少程序。请从完整项目安装，或进入 check 报告的工具目录运行 `python3 -B -m cinekiln --version`。裸终端先检查 `python3 --version`。 |
| 自己的剧本直接运行返回 2 | 让宿主按 [Skill](skills/cinekiln/SKILL.md) 整理，或用 ask。最少填目标、动作、台词，没有对白填“无”。 |
| 报告和旧稿对不上 | 检查是否传了旧版 .txt 和相同选项。无法核实的改写回填后重跑。没有保存的临时参数要重新提供。 |

退出码 0 表示候选可试或已核字段一致，2 需确认，3 冲突，4 读写失败。命令支持 `--json`。有可信标注时可以单独检查揭示时机，下一行演示**预期冲突**，返回 3。第二行撤掉泄底字幕后复核，预期返回 0。

```sh
python3 -B -m cinekiln check examples/laundry/leak.json
python3 -B -m cinekiln direct examples/laundry/scene.txt --source examples/laundry/source.txt --timing examples/laundry/leak.json --after examples/laundry/fixed.json
```

在 macOS 上检查过四个宿主的技能入口与本地程序。客户端发现技能后，仍需确认当前会话能执行命令。[验证范围](INSTALL.md)

## 反馈与联系

- 试完一场戏，欢迎在[首试反馈](https://github.com/kilnsidelab/cinekiln/issues/1)里说说你改了哪个镜头，或卡在哪一步。
- 安装或使用遇到问题？先查 [GitHub Issues](https://github.com/kilnsidelab/cinekiln/issues)。不方便公开时，请将[脱敏后的问题描述](SUPPORT.md)发到 [support@cinekiln.com](mailto:support@cinekiln.com)。请勿发送真实剧本或密钥。
- 品牌与合作请联系 [hello@cinekiln.com](mailto:hello@cinekiln.com)。

由 [Kilnside Lab](https://github.com/kilnsidelab) 维护 · [cinekiln.com](https://cinekiln.com)（当前跳转到本仓库） · [X @CineKiln](https://x.com/CineKiln)

## 许可与商用

可以接商业项目，也可以修改、集成和销售工具。仅因使用铸镜，无需分成、购买指定服务或在成片中署名。分发工具或沿用受许可保护的模板原文时，请查看[使用与分发](LICENSING.md)。

[Apache 2.0](LICENSE) · [来源声明](NOTICE) · [品牌使用](BRAND.md) · [参与贡献](CONTRIBUTING.md) · [隐私与反馈](SUPPORT.md) · [安全报告](SECURITY.md) · [版本记录](CHANGELOG.md)
