![CineKiln](docs/assets/banner.png)

[中文](README.md)　 `0.1.0 candidate`　 `Python 3.11+`　 [Apache 2.0](LICENSE)

**Rehearse a scene with your AI assistant.** Compare two shots, change one action and check the Markdown you actually hand to the crew. Scene sheets and reports are in Chinese.

[Install the Skill](#install-the-skill) / [Read a report](examples/laundry/Director.md) / [Try the offline demo](#offline-demo)

## Do you cut before he finishes the lie?

“I haven’t seen that letter.” His sister knows he’s lying. The audience should only pick up on it after his last word.

![Two siblings in a shared frame on the left. A closer shot of the sister folding a shirt on the right.](docs/assets/laundry.webp)

*Laundry, 15 seconds. AI illustrations for comparison. The tool produces text.*

**Stay with both siblings.** A cut at second 7 draws attention to her too early. Let her smooth the shirt past his last word. Her hand stops at the crease at second 12.

**Try a continuous take.** Withdraw the cut. If the hand is hard to see, clear the obstruction. If viewers see it but think she just found out, look for earlier evidence of what she knew.

[Source](examples/laundry/source.txt) / [Scene sheet](examples/laundry/rehearsal.txt) / [Report](examples/laundry/Director.md) / [Receipt](examples/laundry/Receipt.txt)

## Install the Skill

Open the full extracted folder containing `install.py`. Python 3.11+ is enough. To try it without installing, open the complete project including `.agents` in Codex or use the offline demo.

Ask a terminal-capable assistant to do this, substituting your host for Codex.

> Read INSTALL.md here and use install.py to install CineKiln for Codex only. Preview the path first. Stop on conflicts. Check the version and explain how to use it in another project. Do not open my scripts.

Or run one command from this folder.

| Host | Install | In a new session |
| --- | --- | --- |
| Codex | `python3 install.py install --host codex` | `$cinekiln` |
| Claude Code | `python3 install.py install --host claude` | `/cinekiln` |
| DeepSeek Harness | `python3 install.py install --host dsh` | `/cinekiln` |
| WorkBuddy | `python3 install.py install --host workbuddy` | Select in Skills and verify in the client |

Run `python3 install.py check --host codex` with your host name. Look for the path and `CineKiln 0.1.0`. Reopen your own project and check that your host can find the Skill. [Multi-host setup, update and removal](INSTALL.md)

## Try your own scene

Ask the host to check CineKiln’s version only. Then send the request below with a scene you may share. The host interprets natural language and may use paid or online services. The offline tool needs a scene sheet.

```text
Use CineKiln to recommend one way to shoot this scene. Tell me what the alternative loses.
Give the actors and camera crew one playable instruction each and a way to test it.
Keep the source, scene sheet, Markdown report and receipt in a private project folder
outside this checkout. Save the commands and identify the file to resume from.
```

Then ask for an unbroken take without changing any dialogue. On the next revision, lock the camera as well and check the actual deliverable. Long-lived constraints belong in the sheet. CLI flags alone last one run.

## Offline demo

On macOS, [the launcher](体验铸镜.command) has an interactive option 5 that can save a sheet. Alternatively, run the following commands from the project root in one macOS or Linux terminal. The demo creates a fresh sibling directory. Make sure the parent is writable, private and outside other repositories.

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

| File | What to look for |
| --- | --- |
| v1.md | A shared frame and an alternative cut to the listener. |
| v2.md | The cut is withdrawn. The one-take instruction is saved in v2.txt. |
| v3.md | Both the locked camera and the continuous take survive. The receipt says “已核字段一致” when the checked fields match. |

Keep the folder path to restore `work` in a later shell. For your own scene, run `python3 -B -m cinekiln ask --save-scene "$work/my.txt" > "$work/my.md"` using fresh filenames. For a preview, use `python3 -B -m cinekiln ask`. See the [sample sheet](examples/laundry/rehearsal.txt) and [field guide](skills/cinekiln/SKILL.md).

## Resume and check

- Keep the source and commands. Copy the latest **.txt scene sheet**, append new constraints and pass the old sheet to --previous. A report or receipt is not a baseline. Keep 动作 verbatim. Put performance changes in 起势, 转折, 落点 or 现场指令. Start a separate baseline to change the premise.
- --save-scene records the active cut, no-cut and method choices in a new sheet for a valid candidate. Existing sheets are protected. Shell redirection with `>` can overwrite reports, so choose new filenames. Retain external sources and timing files.
- A locked camera can shoot a continuous take. A required cut conflicts with a continuous take. In a silent scene, --require-cut tries a reaction close-up.
- Use --final with the effective sheet and the same source, previous sheet and timing inputs. Change a timestamp only in a copy of the report to see a mismatch. For an intentional change, revise the sheet and generate another report.
- A receipt compares recognized fields. Paraphrases, pronouns, intervals and implicit contradictions can be missed. Review motivation, feasibility and audience interpretation yourself. The tool does not inspect footage or review entire episodes.

## Troubleshooting

| Symptom | Recovery |
| --- | --- |
| No skill or `No module named cinekiln` | Copying only skills/cinekiln omits the program. Install from the full package or enter the reported Skill folder and check `python3 --version` and `python3 -B -m cinekiln --version`. |
| Raw script returns 2 | Ask the host to extract the sheet or use ask. Include 目标 (goal), 动作 (action) and 台词 (dialogue, 无 for none). |
| Unexpected comparison | Restore the previous .txt and the original flags. Reconcile edits with the sheet before rechecking. |

Exit codes are 0 for a candidate or matching fields, 2 for review, 3 for conflict and 4 for a file error. Use --json for structured output. In this separate timing demo the first command deliberately returns **3**. The second removes a revealing subtitle and returns **0**.

```sh
python3 -B -m cinekiln check examples/laundry/leak.json
python3 -B -m cinekiln direct examples/laundry/scene.txt --source examples/laundry/source.txt --timing examples/laundry/leak.json --after examples/laundry/fixed.json
```

## License and commercial use

Commercial productions, modifications, proprietary integrations and resale are welcome. Using the tool alone requires no revenue share, specific service or screen credit. See [use and redistribution](LICENSING.md) when distributing the tool or reproducing covered template content.

[Apache 2.0](LICENSE) · [Attribution](NOTICE) · [Brand](BRAND.md) · [Contributing](CONTRIBUTING.md) · [Privacy and feedback](SUPPORT.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md)
