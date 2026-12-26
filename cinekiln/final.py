"""Audit the submitted Markdown itself against a fresh plan, without rewriting it."""

from collections import Counter
from hashlib import sha256
from html import unescape
import re

from .continuity import STAGES, actions, compare, TIME
from .report import LABELS, render
from .source import order_conflicts, positive_orders

FIELD = re.compile(r"^\*\*(人物|目标|限制|原词|动作|声音|取舍理由|现场指令|试排办法|复看判据|主案 · [^*]+)\*\*\s*(.*)$")
CUT_ORDER = re.compile(r"硬切|切到|切向|切入|切脸|切镜|切反应|插入反打|改用反打|切回")


def extract(lines):
    """Keep repeated labels. Never silently accept a second table or a second value."""
    cells = {}
    for line in lines:
        field = FIELD.fullmatch(line)
        if field:
            label, value = field.groups()
            if label.startswith("主案 · "):
                label, value = "主案", label.removeprefix("主案 · ") + " " + value
        elif line.startswith("CineKiln") and "/" in line:
            label, value = "画幅与状态", line
        elif line.startswith("|"):
            parts = [p.strip() for p in line.strip("|").split("|")]
            if parts[0] not in STAGES:
                continue
            label, value = parts[0], " | ".join(parts[1:])
        else:
            continue
        cells.setdefault(label, []).append(unescape(value))
    return cells


def difference(before, after):
    """Show the first changed stretch. JSON retains full submitted lines."""
    i = next((i for i, (a, b) in enumerate(zip(before, after)) if a != b),
             min(len(before), len(after)))

    def context(value):
        left = max(0, i - 12)
        right = min(len(value), i + 21)
        return ("…" if left else "") + value[left:right] + ("…" if right < len(value) else "")

    return f"原定「{context(before)}」，收到「{context(after)}」。"


def presentation(line):
    # Only ignore typographic changes in known section labels and cell padding.
    heading = re.fullmatch(
        r"#{1,6}\s+(0[1-4])\s*(场景判断|拍法与代价|执行分镜|复核与改稿)(?:（定稿）)?", line
    )
    if heading:
        return "## " + heading[1] + " " + heading[2]
    if line.startswith("|") and line.endswith("|"):
        return "|".join(c.strip() for c in line.split("|"))
    return line


def hard_edit(key, before, after):
    if key in {"画幅与状态", "人物", "目标", "限制", "原词", "动作", "声音", "主案", *STAGES}:
        return True
    if key == "现场指令":
        cues = r"\d+(?:\.\d+)?\s*秒|机位|跟拍|推近|平移|摇镜|镜头|切到|切向|硬切|反打|近景|同框|配乐|对白|对视|左手|右手"
        return re.findall(cues, before) != re.findall(cues, after)
    return False


def check_final(plan, text):
    """Only a submitted final can receive a receipt. The original status is a floor."""
    expected = [s.strip() for s in render(plan).splitlines() if s.strip()]
    submitted = [s.strip() for s in text.splitlines() if s.strip()]
    exact = expected == submitted
    expected = [presentation(line) for line in expected]
    submitted = [presentation(line) for line in submitted]
    formatted = not exact and expected == submitted
    old, new = extract(expected), extract(submitted)
    conflicts = list(plan["conflicts"])
    questions = list(plan["questions"])
    checked = []
    f = plan["facts"]
    limits = f.get("限制", "") + " " + f.get("原文", "")
    if plan["status"] != "candidate":
        questions.append("先解决原方案的冲突或待确认项。")
    if plan["timing"]:
        conflicts.extend(x["actual"] for x in plan["timing"]["findings"]
                         if plan["timing"]["status"] == "conflict")
    if not submitted or not all(k in new for k in STAGES):
        questions.append("请保留导演工作稿中的三行执行分镜。散文稿无法逐项核对。")
    missing = []
    for key, values in old.items():
        got = new.get(key, [])
        if not got:
            missing.append(key)
        elif len(got) != 1:
            questions.append(f"终稿「{key}」出现 {len(got)} 次，需保留一份。")
        elif got != values:
            issues = compare(actions(values[0]), got[0], "场景单", "终稿「" + key + "」")
            if key == "现场指令":
                orders = positive_orders(got[0])
                issues.extend(order_conflicts(limits, orders, "终稿现场指令"))
                if plan["one_take"] and CUT_ORDER.search(orders):
                    issues.append("终稿现场指令要求切镜，与一镜到底冲突。")
            if issues or hard_edit(key, values[0], got[0]):
                conflicts.extend(issues or [f"终稿「{key}」与当前方案不符。" + difference(values[0], got[0])])
            else:
                questions.append(f"「{key}」措辞改变，需人工确认含义，采纳后回填场景单。" + difference(values[0], got[0]))
        else:
            checked.append(key)
    if missing:
        questions.append("终稿缺少" + "、".join(missing) + "。")
    for key in sorted(new.keys() - old.keys()):
        questions.append(f"终稿新增「{key}」，请先更新场景单。")
    order = [line.split("|")[1].strip() for line in submitted if line.startswith("|")
             and line.split("|")[1].strip() in STAGES]
    if len(order) == 3 and tuple(order) != STAGES:
        conflicts.append("终稿节拍顺序与起势、转折、落点不一致。")

    # Use a multiset so an extra copy of a pre-existing instruction is still examined.
    extra = list((Counter(submitted) - Counter(expected)).elements())
    no_cut = plan["one_take"] or any(k in limits for k in ("全程同框", "只许同框", "无剪点"))
    reference = actions("\n".join(f.get(k, "") for k in ("动作", "声音", "台词", *STAGES)))
    for line in extra:
        if line in expected or extract([line]):
            continue
        plain = unescape(line)
        conflicts.extend(compare(reference, plain, "场景单", "终稿新增文字"))
        orders = positive_orders(plain)
        conflicts.extend(order_conflicts(limits, orders, "终稿新增文字"))
        if no_cut and CUT_ORDER.search(orders):
            conflicts.append("终稿新增切镜字样，与连续拍摄限制需对读。「" + plain + "」")
        if plain.startswith("|") and not extract([line]):
            questions.append("终稿存在未识别的表格行，请确认是否新增镜头。")
        if TIME.search(plain) or re.search(r"[“「]|\d+[:：]\d+", plain):
            questions.append("新增文字含时点、比例或引文，请回填场景单再核对。「" + plain + "」")
    if extra and not conflicts and not questions:
        questions.append("终稿有额外或改写的文字。请对读新增说明，执行改动须先回填对应节拍。")
    if not (conflicts or questions) and expected != submitted:
        questions.append("段落顺序或内容改变，请核实实际交付文本。")
    status = ("conflict" if conflicts or plan["status"] == "conflict" else
              "needs_input" if questions else "candidate")
    return {
        "status": status,
        "plan_status": plan["status"],
        "final": {"sha256": sha256(text.encode("utf-8")).hexdigest(), "checked": checked,
                  "added_lines": extra, "format_only": formatted},
        "conflicts": list(dict.fromkeys(conflicts)),
        "questions": list(dict.fromkeys(questions)),
        "delta": plan["delta"],
    }


def receipt(review):
    final = review["final"]
    return "\n".join([
        "终稿复核 · " + ("已核字段一致" if review["status"] == "candidate" else LABELS[review["status"]]),
        *(["仅检测到标题样式或表格间距变化。"] if final["format_only"] else []),
        "核对文本 SHA-256　" + final["sha256"],
        "一致字段　" + ("、".join(final["checked"]) or "无"),
        *("冲突　" + s for s in review["conflicts"]),
        *("待确认　" + s for s in review["questions"]),
        "仅核对明示文本、节拍与拍法。场景单本身可能有误，改写、人物因果和首看效果仍需人复看。",
    ])
