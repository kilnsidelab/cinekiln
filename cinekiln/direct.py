"""Deterministic selection from a short Chinese brief. No inference of mental states."""

import re
from collections import Counter
from dataclasses import asdict

from .continuity import EXECUTION, check_scene
from .methods import CARDS, CORE, DRILLS
from .source import CUT, ONE, clauses, order_conflicts, positive_orders, verify
from .timing import check

FIELDS = [
    "标题",
    "人物",
    "目标",
    "知情",
    "台词",
    "动作",
    "声音",
    "画幅",
    "限制",
    "排练",
    "观察",
    "依据",
    "起势",
    "转折",
    "落点",
    "取舍理由",
    "现场指令",
    "试排办法",
    "复看判据",
    "原文",
    "必用",
    "禁用",
    "揭示",
]
EMPTY = ("无", "无对白", "无台词", "无声")
STATE = {"早知": "prior", "初闻": "new", "未知": "unknown"}
SHORT_CUT = r"切(?:入|脸|反应近景|动作细节|手部特写)"
INSERT_TARGET = re.compile(
    r"切(?:到|向|入)?[^，。；\n]{0,8}?"
    r"(?:(?P<detail>动作|物件|细节|手部|手指|[的左右]手)|脸|面部|表情|反应)"
)


def _silent_option(detail, methods):
    if detail:
        return {
            "name": "切到动作细节",
            "shot": "动作近景",
            "action": "先交代动作属于谁，再切入手或物件的变化。保留能判断动作结果的参照物。",
            "cost": "局部画面会遮掉脸上的反应，也可能丢掉人物相对位置。",
            "methods": methods,
        }
    return {
        "name": "切到反应近景",
        "shot": "反应近景",
        "action": "先让观众看清动作起点，再切到人物的脸，沿用原有反应，不加表情。接回同框看动作结果。",
        "cost": "切脸会引导观众先读情绪，画外的动作可能让人看错谁先动、谁在回应。",
        "methods": methods,
    }


def parse(text):
    facts, raw, questions = {}, [], []
    for line in text.strip().splitlines():
        match = re.fullmatch(r"([^：:]{1,8})[：:]\s*(.+)", line.strip())
        if match and match[1] in FIELDS:
            label, value = match[1], match[2].strip()
            if label in facts:
                questions.append(f"请合并重复的「{label}」行。")
            facts[label] = value
        elif line.strip():
            raw.append(line.strip())
    if raw:
        facts["原文"] = "\n".join(filter(None, [facts.get("原文"), *raw]))
    return facts, questions


def _ids(values, field):
    return list(dict.fromkeys([*values, *field.replace("，", " ").replace(",", " ").split()]))


def _is_report(text):
    return bool(re.search(
        r"(?m)^(?:#{1,6}\s+.*(?:导演|工作稿|分镜|报告)|\*\*(?:原词|目标|现场指令|主案 · )"
        r"|\|\s*(?:节拍|起势|转折|落点)\s*\|)", text.lstrip("\ufeff \t\n")
    ))


def _review(data, after, state, silent):
    """Judge the revision against the initial brief, never a revised target."""
    before = check(data) if data is not None else None
    current = check(after) if after is not None else before
    if current is None:
        return None, None
    errors = current["findings"]
    if after is not None and (
        not isinstance(data, dict) or any(x["rule"] == "input.invalid" for x in before["findings"])
    ):
        errors.append(
            {
                "rule": "plan.invalid",
                "where": "$",
                "actual": "原标注无效",
                "expected": "有效基线",
                "repair": "先校正原始标注，再提交修改。",
            }
        )
        current["status"] = "needs_input"
    elif after is not None and isinstance(after, dict):
        for key, val in data.items():
            if key != "cues" and val != after.get(key):
                errors.append(
                    {
                        "rule": "plan.changed",
                        "where": key,
                        "actual": "已改变",
                        "expected": "保持原计划",
                        "repair": "复核时只改线索。若创作目标变更，请另起一次分析。",
                    }
                )
                current["status"] = "conflict"
    final = data if after is None else after
    if isinstance(final, dict) and not any(x["rule"] == "input.invalid" for x in errors):
        if state in ("prior", "new") and final["state"] not in (state, "unknown"):
            errors.append(
                {
                    "rule": "plan.state",
                    "where": "state",
                    "actual": final["state"],
                    "expected": state,
                    "repair": "核对剧本知情事实与标注，不得靠改变角色认知通过检查。",
                }
            )
            current["status"] = "conflict"
        if silent and (final["dialogue"] or any(c["channel"] == "dialogue" for c in final["cues"])):
            errors.append(
                {
                    "rule": "plan.silent",
                    "where": "dialogue",
                    "actual": "有对白",
                    "expected": "无对白",
                    "repair": "静默方案不能带有对白区间或对白线索。",
                }
            )
            current["status"] = "conflict"
    return before if after is not None else None, current


def changes(data, after):
    """Compare cue multisets, ignoring row order and preserving ties."""

    def rows(obj):
        return Counter(
            (c["at_ms"], c["channel"], c["detail"], c["role"], c["state"]) for c in obj["cues"]
        )

    names = {
        "picture": "画面",
        "subtitle": "字幕",
        "dialogue": "对白",
        "sound": "声音",
        "voiceover": "旁白",
    }
    if any(
        obj is None or any(x["rule"] == "input.invalid" for x in check(obj)["findings"])
        for obj in (data, after)
    ):
        return []
    a, b = rows(data), rows(after)
    return [
        f"{verb} {at} ms 的{names[ch]}「{detail}」（{role} / {state}）"
        for verb, diff in (("撤掉", a - b), ("新增", b - a))
        for at, ch, detail, role, state in sorted(diff.elements())
    ]


def direct(
    text,
    *,
    one_take=False,
    require_cut=False,
    use=(),
    avoid=(),
    timing=None,
    after=None,
    previous=None,
    source=None,
):
    f, questions = parse(text)
    hard, excluded = check_scene(f, source, questions=questions), {}
    incomplete = bool(questions)
    earlier = None
    if previous is not None and _is_report(previous):
        questions.append("--previous 收到的是 Markdown 报告。请换用上次的逐行场景单，核对报告用 --final。")
        incomplete = True
    elif previous is not None:
        earlier = direct(previous)
        old = earlier["facts"]
        if not earlier["options"]:
            questions.append("旧稿缺少可用基线，请先核对原稿。")
            incomplete = True
        for key in ("原文", "人物", "目标", "动作", "台词", "知情", "声音", "画幅", "揭示"):
            if old.get(key) != f.get(key):
                hard.append(f"锁定的「{key}」已变化。若要改变创作前提，另开一次分析。")
        missing = Counter(clauses(old.get("限制", ""))) - Counter(clauses(f.get("限制", "")))
        if missing:
            hard.append("请保留旧稿限制「" + "；".join(missing) + "」，新限制另行追加。")
        for key in ("必用", "禁用"):
            if set(_ids((), old.get(key, ""))) - set(_ids((), f.get(key, ""))):
                hard.append(f"请保留旧稿的「{key}」方法。")

    if after is not None and timing is None:
        raise ValueError("改稿复核必须同时给原始标注。")
    if not f.get("动作") or not f.get("目标"):
        questions.append("请补充「目标」和「动作」两行。观众应看懂什么，靠哪个可见动作？")
    constraint = f.get("限制", "")
    target = f.get("目标", "")
    raw = f.get("原文", "")
    clues = constraint + " " + raw
    one_take = one_take or bool(ONE.search(clues)) or "禁切" in clues
    shared = "全程同框" in clues or "只许同框" in clues
    require_cut = require_cut or bool(
        CUT.search(clues) or re.search(r"必须[^，。；\n]{0,12}" + SHORT_CUT, clues)
    )
    silent = f.get("台词") in EMPTY or "无对白" in clues or "无台词" in clues
    spoken = bool(f.get("台词")) and f["台词"] not in EMPTY
    if source is not None:
        bad, pending = verify(source, f, one_take, require_cut)
        hard.extend(bad)
        questions.extend(pending)
        incomplete = incomplete or bool(pending)
    if spoken and silent:
        hard.append("原稿有台词，同时要求无对白。先确认是否撤掉原词。")
    if not spoken and not silent:
        questions.append("请给出「台词」原词。没有台词时填“无”。")
        if require_cut:
            incomplete = True
    if one_take and require_cut:
        hard.append("一镜到底与硬切另一机位无法同时成立。保留连续拍摄或允许分切，请选一项。")
    if shared and require_cut:
        hard.append("全程同框与必须切入单人或局部近景互斥，请确认优先项。")
    if require_cut and "无剪点" in clues:
        hard.append("要求切镜却没有可用剪点。")
    if silent and re.search(r"必须[^，。；\n]{0,12}切(?:到|向)?听者", clues):
        hard.append("无对白无法指定切向听者。请确认要拍人物反应还是动作细节。")
    if "禁止运镜" in clues and "必须运镜" in clues:
        hard.append("请解除互斥的运镜要求。")
    orders = {key: positive_orders(f.get(key, "")) for key in (*EXECUTION, "动作", "声音")}
    for key, text in orders.items():
        hard.extend(order_conflicts(clues, text, key))
    staging = "，".join(text for key, text in orders.items() if key != "声音")
    if (one_take or shared or "无剪点" in clues) and re.search(
        "硬切|切到|切向|切回|插入反打|反打近景|改用反打|" + SHORT_CUT, staging
    ):
        hard.append("原动作或分镜中仍有切镜指令。先改成同镜调度再复核。")
    if require_cut and re.search("保持同框|两人同框|全程同框|双人同框", f.get("转折", "")):
        if not re.search("再切|随后切|转为|切到|切入|切向", f["转折"]):
            hard.append("转折指定分切近景，动作却仍要求同框。先写清切点前后的画面。")
    state = STATE.get(f.get("知情", "未知"))
    if state is None:
        questions.append("知情只填早知、初闻或未知。")
    topic = f.get("排练")
    withdrawn = []
    observation = f.get("观察", "")
    if re.search("误读|误会|以为|看不懂|没看懂", observation):
        topic = "误读"
    if topic == "主动权" and re.search(
        "先停|先动|被堵|没收到|没有收到|看不见信号|共同口令", observation
    ):
        withdrawn.append(
            "撤回一方带动对方的推断。先核对信号是否早于回应、接收者能否察觉，以及路是否畅通。"
        )
    if not topic:
        if f.get("观察"):
            topic = "误读"
        elif re.search("告别|离开|离去", target):
            topic = "离开"
        elif re.search("主导|主动权|带动", target):
            topic = "主动权"
        elif re.search("隐瞒|瞒|装作|不让.*知道", target):
            topic = "隐瞒"
    if topic == "离开" and not f.get("依据"):
        questions.append("哪个前情能证明收尾代表决定离开，而非歇脚？")
    if topic and topic not in DRILLS:
        questions.append("排练可填隐瞒、误读、主动权或离开。")
    if topic == "隐瞒" and state == "unknown":
        questions.append("先确认人物是早知还是初闻。")
    if state == "new" and not f.get("依据"):
        questions.append("此刻人物凭什么第一次得知？请在「依据」给出可接收到的线索。")
    if f.get("揭示", "") not in ("", "延后", "提前"):
        questions.append("揭示只填延后或提前，也可省略。")
    before, result = _review(timing, after, state, silent)
    if result and f.get("揭示") == "提前":
        hard.append("提前知情目标不能使用延后揭示检查，请移除延后标注重新分析。")
    delayed = bool(result or f.get("揭示") == "延后")
    use = _ids(use, f.get("必用", ""))
    avoid = _ids(avoid, f.get("禁用", ""))
    silent_cut = silent and require_cut
    if require_cut and spoken and "speaker" not in use:
        use.append("speaker")
    for key in use + avoid:
        if key not in CARDS:
            questions.append("未识别的方法 ID：" + key)
    for key in avoid:
        if key in use:
            hard.append(f"{key} 同时被指定和禁用。")
        if key in CARDS:
            excluded[key] = "明确禁用"
    if {"speaker", "reframe"} <= set(use):
        hard.append("同一方案不能同时指定切向听者与同框内重构。")
    cut = not (one_take or shared or "无剪点" in clues)
    can_listen = spoken and not silent

    def block(keys, reason):
        for key in keys.split():
            excluded.setdefault(key, reason)

    if withdrawn:
        block("interaction", "观察记录不支持直接因果")
    if not cut:
        block("speaker gaze cut-sound continuity", "本案没有可用的机位切换")
    if not can_listen:
        block("listener dialogue speaker listen-gap", "缺少可用对白")
    if "9:16" not in f.get("画幅", "").replace("：", ":") and f.get("画幅") != "竖屏":
        block("vertical", "未指定竖屏")
    if not f.get("声音") or f.get("声音") in EMPTY:
        block("sound", "未给环境声")
    if not f.get("观察") and not result:
        block("repair", "无返修记录")
    if state not in ("prior", "new"):
        block("belief-map", "知情状态未确认")
    if state == "new" or topic != "隐瞒":
        block("leakage", "不套用早知而隐瞒的动作")
    if f.get("揭示") == "提前":
        block("withholding", "本案要求观众提前知道")
    if silent_cut:
        block("reframe", "本案指定分切近景")
    elif "speaker" in use:
        block("reframe", "本案指定切向听者")
    if "reframe" in use:
        block("speaker", "本案指定画内重构")
    for k in use:
        if k in excluded and k not in avoid:
            if k == "belief-map" or (k in ("speaker", "listen-gap") and not spoken and not silent):
                questions.append(f"{k} 缺少事实。{excluded[k]}")
            else:
                hard.append(f"{k} 无法执行。{excluded[k]}")
    selected = [k for k in CARDS if k in CORE and k not in excluded]
    preferred = {
        "主动权": ["interaction", "rehearsal", "pressure"],
        "离开": ["reframe", "axis", "interaction"],
        "隐瞒": ["belief-map", "leakage", "listen-gap"],
        "误读": ["belief-map", "listen-gap", "axis"],
    }.get(topic, ["axis", "listen-gap", "rehearsal"])
    candidates = [k for k in use if k in CARDS and k not in CORE]
    if len(candidates) > 3:
        questions.append("一案最多指定三项场景方法，请缩小范围。")
    if not cut:
        candidates.append("reframe")
    elif silent_cut:
        candidates.append("gaze")
    if delayed:
        candidates.append("withholding")
    for k in dict.fromkeys(candidates + preferred):
        if k not in excluded and len([x for x in selected if x not in CORE]) < 3:
            selected.append(k)
    invalid_choice = (
        state is None or (topic and topic not in DRILLS) or f.get("揭示", "") not in ("", "延后", "提前")
    )
    undecided = (
        invalid_choice
        or incomplete
        or any(k not in CARDS for k in use + avoid)
        or len([k for k in use if k not in CORE]) > 3
    )
    if hard or undecided:
        selected = []
    options = []
    if not hard and not undecided and f.get("动作") and target:
        if "speaker" not in selected and not silent_cut:
            options.append(
                {
                    "name": "双人同框",
                    "shot": "双人中景",
                    "action": "让两个动作的起点和落点同时留在画内，避免一方挡住另一方。"
                    if topic == "主动权"
                    else "保持两人都在画内。先让上一动作自然结束，再把注意交给下一动作。"
                    if "reframe" not in excluded
                    else "让两人的反应同时留在画面里。",
                    "cost": "小画面可能漏掉手和眼睛的变化。",
                    "methods": [x for x in selected if x not in CORE],
                }
            )
        if "speaker" not in excluded:
            alternate = ["speaker"] + [k for k in ("gaze", "cut-sound") if k not in excluded]
            options.append(
                {
                    "name": "切向听者",
                    "shot": "听者近景",
                    "action": CARDS["speaker"].action,
                    "cost": CARDS["speaker"].cost,
                    "methods": alternate if options else [x for x in selected if x not in CORE],
                }
            )
        elif silent and cut and "reframe" not in use:
            # A named insert overrides the generic cut request. Keep the departure
            # exercise on the physical action unless the brief asks for a reaction.
            target_shot = INSERT_TARGET.search(clues)
            detail = (
                bool(target_shot["detail"])
                if target_shot
                else not require_cut and topic == "离开" and "反应近景" not in clues
            )
            methods = (
                [k for k in selected if k not in CORE]
                if silent_cut
                else [k for k in ("gaze", "cut-sound") if k not in excluded]
            )
            options.append(_silent_option(detail, methods))
    if options and options[0]["shot"] == "双人中景" and re.search(
        "切到|切向|切入近景|切脸|插入反打|硬切|反打近景", staging
    ):
        hard.append("主案保留同框，分镜却要求切镜。请指定分切拍法或改写同框动作。")
        options, selected = [], []
    if topic == "隐瞒" and state == "new":
        topic = None
    drill = asdict(DRILLS[topic]) if topic in DRILLS and options else None
    status = (
        "conflict"
        if hard or (result and result["status"] == "conflict")
        else "needs_input"
        if questions or (result and result["status"] != "candidate")
        else "candidate"
    )
    delta = None
    if earlier and not hard and not undecided:
        old_names = [v["name"] for v in earlier["options"]]
        new_names = [v["name"] for v in options]
        delta = {
            "kept": [n for n in old_names if n in new_names],
            "removed": [n for n in old_names if n not in new_names],
            "added": [n for n in new_names if n not in old_names],
            "fields": [
                k for k in FIELDS if earlier["facts"].get(k) != f.get(k)
                and (k != "限制" or clauses(earlier["facts"].get(k, "")) != clauses(f.get(k, "")))
            ],
        }
    return {
        "status": status,
        "source_checked": source is not None,
        "delta": delta,
        "facts": f,
        "selected": selected,
        "excluded": excluded,
        "options": options,
        "one_take": one_take,
        "silent": silent,
        "questions": list(dict.fromkeys(questions)),
        "changes": changes(timing, after),
        "withdrawn": withdrawn,
        "conflicts": hard,
        "topic": topic,
        "rehearsal": drill,
        "before": before,
        "timing": result,
    }
