"""CineKiln command-line entry point. No network or model dependency."""

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .direct import direct
from .final import check_final, receipt
from .handoff import effective_sheet, save_new
from .methods import catalog
from .report import render, timing_text
from .timing import check

EXIT = {"candidate": 0, "needs_input": 2, "conflict": 3, "error": 4}


def read(path):
    if path == "-":
        return sys.stdin.buffer.read().decode("utf-8-sig")
    return Path(path).read_text(encoding="utf-8-sig")


def unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("重复字段 " + key)
        obj[key] = value
    return obj


def bad_number(value):
    raise ValueError("时点必须为整数毫秒，不能使用 " + value)


def load(path):
    value = json.loads(
        read(path), object_pairs_hook=unique, parse_constant=bad_number, parse_float=bad_number
    )
    if value is None:
        raise ValueError("时间标注不能为 null。")
    return value


def ask():
    print("铸镜 · 双人单场。请逐行回答，不确定可留空。", file=sys.stderr)
    fields = ["标题", "人物", "目标", "动作", "台词", "声音", "知情", "画幅", "限制", "排练", "依据"]
    hints = {
        "台词": "原句，无对白填无",
        "限制": "如一镜到底",
        "知情": "早知 / 初闻 / 未知",
        "排练": "隐瞒 / 主动权 / 离开 / 误读",
        "依据": "角色凭什么知道",
    }
    answers = []
    for field in fields:
        print(
            field + ("（" + hints[field] + "）" if field in hints else "") + " > ",
            end="",
            file=sys.stderr,
            flush=True,
        )
        val = sys.stdin.readline()
        if not val:
            break
        if val.strip():
            answers.append(field + "：" + val.strip())
    return "\n".join(answers)


def main():
    parser = argparse.ArgumentParser(prog="cinekiln", description="铸镜 · 单场戏导演助手")
    parser.add_argument("--version", action="version", version="CineKiln " + __version__)
    sub = parser.add_subparsers(dest="command", required=True)
    d = sub.add_parser("direct", help="拍法、排练、改稿复核，输出 Markdown")
    d.add_argument("scene", help="场景文本路径，- 表示标准输入")
    d.add_argument("--one-take", action="store_true", help="本案禁止切镜")
    d.add_argument("--require-cut", action="store_true", help="有对白切向听者，无对白试切反应近景")
    d.add_argument("--use", action="append", default=[], metavar="ID")
    d.add_argument("--avoid", action="append", default=[], metavar="ID")
    d.add_argument("--timing", metavar="ORIGINAL")
    d.add_argument("--source", metavar="TEXT", help="核对引文、秒数、画幅与明确限制")
    d.add_argument("--previous", metavar="SCENE", help="锁定原稿事实并给出拍法差异")
    d.add_argument("--after", metavar="REVISION")
    d.add_argument("--final", metavar="MARKDOWN", help="核对实际交付的 Markdown 终稿并出具回执")
    c = sub.add_parser("check", help="独立检查延后揭示标注")
    c.add_argument("file", help="JSON 路径，- 表示标准输入")
    a = sub.add_parser("ask", help="逐行填写一场戏")
    b = sub.add_parser("methods", help="可用方法与排练")
    for p in (a, d):
        p.add_argument("--save-scene", metavar="NEW.txt", help="另存可接续场景单，已有文件不覆盖")
    for p in (a, b, c, d):
        p.add_argument("--json", action="store_true", help="输出结构化数据")
    args = parser.parse_args()
    try:
        if args.command == "methods":
            obj = catalog()
            text = "\n".join(
                k + " · " + v["title"] + "　" + v.get("when", "")
                for group in obj.values()
                for k, v in group.items()
            )
        elif args.command == "check":
            obj = check(load(args.file))
            text = timing_text(obj)
        else:
            if args.command == "ask":
                sheet = ask()
                obj = direct(sheet)
                if not args.save_scene:
                    print("本次只输出导演稿。继续改稿请用 ask --save-scene 新场景单.txt，旧稿参数需要场景单。", file=sys.stderr)
            else:
                if [args.scene, args.timing, args.after, args.previous, args.source, args.final].count("-") > 1:
                    raise ValueError("标准输入只能使用一次。")
                if args.final and args.save_scene:
                    raise ValueError("请先保存可接续的场景单，再单独核对终稿。")
                sheet = read(args.scene)
                temporary = args.one_take or args.require_cut or args.use or args.avoid
                if args.save_scene and temporary:
                    sheet = effective_sheet(sheet, args)
                    args.use, args.avoid = [], []
                    args.one_take = args.require_cut = False
                elif temporary:
                    print("这些命令行限制只对本次有效，--previous 不会记住它们。持续使用请写入限制栏或用 --save-scene 新场景单.txt。", file=sys.stderr)
                obj = direct(
                    sheet,
                    one_take=args.one_take,
                    require_cut=args.require_cut,
                    source=read(args.source) if args.source else None,
                    use=args.use,
                    avoid=args.avoid,
                    previous=read(args.previous) if args.previous else None,
                    timing=load(args.timing) if args.timing else None,
                    after=load(args.after) if args.after else None,
                )
            if args.save_scene:
                if obj["status"] == "candidate":
                    save_new(args.save_scene, sheet)
                    print("已另存场景单。下一轮传给 --previous 的是该文本，不能用导演报告代替。原稿和时机标注文件需另行保留。", file=sys.stderr)
                else:
                    print("场景尚未通过检查，未保存为下一版基线。", file=sys.stderr)
            if args.command == "direct" and args.final is not None:
                obj = check_final(obj, read(args.final))
                text = receipt(obj)
            else:
                text = render(obj)
    except (OSError, ValueError, RecursionError) as e:
        obj = {"status": "error" if isinstance(e, OSError) else "needs_input", "message": str(e)}
        text = "无法读取或解析输入。" + str(e)
    if args.json:
        text = json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)
    print(text.rstrip().encode("utf-8", "backslashreplace").decode("utf-8"))
    return EXIT.get(obj.get("status"), 0)


if __name__ == "__main__":
    sys.exit(main())
