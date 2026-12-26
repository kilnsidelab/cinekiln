# 参与 CineKiln / Contributing

第一次贡献可以从一个能复现的误判开始。请先看[隐私与反馈](SUPPORT.md)。安全问题走[私下报告渠道](SECURITY.md)。

1. 用自己编写的虚构片段说明原条件、改了什么、期望和实际结果。附一个应该通过的对照。请勿提交客户剧本、真实回执、个人路径或密钥。
2. 一次只改一个问题。修改规则时添加回归测试，修改操作步骤时同步检查中英文首页。用 Python 3.11 或更高版本在项目根运行以下命令。
3. 说明改动来源、测试结果与尚未验证的部分。若含外部材料，列出作者、出处、许可和适用声明。没有分发权的材料请勿提交。

```sh
python3 -B -m unittest discover -s tests
```

请确认有权提交，包括必要的雇主或委托方授权。按 [Apache 2.0 第 5 条](LICENSE)，除非明确另有说明或适用单独协议，有意向本项目提交以纳入作品的贡献按 Apache 2.0 提供。提交不要求转让版权。其他条款需在合并前单独处理。

## English

Start with a minimal fictional scene, one failure and one passing control. Follow [privacy guidance](SUPPORT.md) and report security issues [privately](SECURITY.md). Keep patches focused, add a regression test for behavior changes and check both READMEs for workflow changes. Run the command above from the project root on Python 3.11+. Include results, limitations, provenance and any relevant third-party notices.

Submit only material you are authorized to contribute, including any required employer or client approval. Under [section 5](LICENSE), intentional submissions for inclusion are under Apache 2.0 unless explicitly stated otherwise or covered by a separate agreement. No copyright assignment is requested. Other terms need review before merging.

## 独立包 / Standalone Skill

改动安装内容后，在仓库根运行 `python3 -B tools/package_skill.py`，再运行 `python3 -B tools/package_skill.py --check`。提交前核对 ZIP 和摘要。打包只取安装器列出的文件。

After changing installed files, rebuild with `python3 -B tools/package_skill.py`. Run `python3 -B tools/package_skill.py --check` to verify the checksum, file list and every entry against the installer.
