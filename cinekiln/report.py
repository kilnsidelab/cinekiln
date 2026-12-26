"""Readable, editable report. Never mark a text suggestion as verified footage."""

from html import escape

from .methods import CARDS, CORE

LABELS = {"conflict": "存在冲突", "needs_input": "待确认", "candidate": "候选可试", "error": "读取失败"}


def clean(x):
    return escape(str(x), quote=False).replace("[", "&#91;").replace("|", "&#124;").replace("\n", " ")


def ms(t):
    if t is None:
        return "未确认"
    i, j = divmod(t, 1000)
    return str(i) + (f".{j:03}".rstrip("0") if j else "") + " 秒"


def finding_text(item):
    return (
        f"{item['rule']} · {item['where']} · {item['actual']}。要求 {item['expected']}。{item['repair']}"
    )


def timing_text(t):
    head = LABELS[t["status"]] + " · 首条明确标注 " + ms(t["first_reveal_ms"])
    return "\n".join([head] + [finding_text(x) for x in t["findings"]])


def render(d):
    f = d["facts"]
    sel = d["selected"]
    now = d["timing"]
    lines = [
        "# " + clean(f.get("标题", "单场戏")) + " · 导演工作稿",
        "",
        "CineKiln　/　" + clean(f.get("画幅", "画幅待定")) + "　/　**" + LABELS[d["status"]] + "**",
        "",
    ]

    def section(title):
        lines.extend(["", "## " + title, ""])

    def line(s):
        lines.extend([s, ""])

    def note(label, s):
        if s:
            line("**" + label + "**　" + clean(s))

    if d["conflicts"]:
        line("> 暂停定案。先解除相互矛盾的要求，不生成不可执行的分镜。")
    elif d["options"]:
        if now and now["status"] == "conflict":
            line("> 时机或计划仍冲突。下方保留原案供修正，不能按已通过交接。")
        if d["one_take"]:
            keep = "原来的动作顺序和声音" if d["silent"] else "动作与原词"
            line(f"**连续拍完。** 保留{keep}，撤掉所有依赖剪点的备选。")
        elif d["options"][0]["shot"] == "反应近景":
            line("**试切反应近景。** 先看动作，再看脸。回放时核对切走的这段是否藏掉了关键动作。")
        elif d["options"][0]["name"] == "切到动作细节":
            line("**按要求切入动作。** 先用中景交代动作归属，再切入细节。")
        elif d["options"][0]["name"] == "切向听者":
            line("**按指定视点切向听者。** 先核实切点前后能否看清同一个动作。")
        elif f.get("揭示") == "提前":
            line("**先给观众依据。** 保留人物后知的时间差，让观众等他发现。")
        elif f.get("揭示") == "延后":
            line("**先留在两人同框。** 提前强调反应会引导观众起疑，但单凭切镜不能认定已经泄底。")
        else:
            line("**先试双人同框。** 让动作起因和对方的回应有机会在同一画面里被看见。")
    if d["delta"]:
        for key, label in [
            ("fields", "改动字段"),
            ("kept", "保留拍法"),
            ("removed", "撤回拍法"),
            ("added", "新增拍法"),
        ]:
            note(label, "、".join(d["delta"][key]))
    for s in d["conflicts"]:
        note("冲突", s)
    for s in d["withdrawn"]:
        note("撤回", s)
    for s in d["questions"]:
        note("待确认", s)
    section("01　场景判断")
    for key in ("人物", "原文", "目标", "限制", "观察", "依据"):
        note(key, f.get(key))
    if f.get("知情") == "早知":
        line("人物早已知道。不要把此刻的动作直接演成第一次得知消息。")
        if not f.get("依据"):
            note(
                "尚无观众依据",
                "先查前情中哪一处能让观众排除“刚刚才知道”。看清动作仍可能误读，暂缓加戏或补拍。",
            )
    elif f.get("知情") == "初闻":
        line("先保住人物第一次收到信号的过程。没有依据，不提前给出识破反应。")
    if d["options"]:
        section("02　拍法与代价")
        note("取舍理由", f.get("取舍理由"))
        for i, o in enumerate(d["options"]):
            note(("备选" if i else "主案") + " · " + o["name"], o["action"] + " 代价是" + o["cost"])
        if d["topic"] == "离开" and d["options"][0]["shot"] == "双人中景":
            line(
                "先让人看清告别动作发生时，人物还在原来的空间里。出口一旦出框，就不能仅靠出画判断已经离开。"
            )
        elif d["topic"] == "主动权" and not d["withdrawn"]:
            line(
                "保住两人动作重叠的片刻。先让人看见谁在行动，再看另一人是否因此改变原来的动作。"
            )
        if d["silent"] and any(o["shot"] == "反应近景" for o in d["options"]):
            line(
                "视点取舍　同框能比较两人的动作先后。若只差看清表情，才试切脸。"
                "若看不清的是手或物件，改看动作细节。若切脸让人误判动作的起因，撤回这条拍法。"
            )
        elif len(d["options"]) == 2:
            line(
                "切换条件　如果同框看不清关键变化，先试调整人物或道具的位置。仍然不清楚，再试同侧近景并保留原声。"
            )
        if d["one_take"]:
            line(
                "机位可以固定，也可以连续移动。若指定固定，靠画内动作重新组织重点。"
                if not any(w in f.get("限制", "") for w in ("固定", "不运镜", "禁止运镜"))
                else "机位固定，用前后层次与人物动作转移注意。"
            )
        section("03　执行分镜")
        note("原词", f.get("台词", "无对白" if d["silent"] else ""))
        note("动作", f.get("动作"))
        note("声音", f.get("声音"))
        note("现场指令", f.get("现场指令"))
        shot = d["options"][0]["shot"]
        lines.extend(["| 节拍 | 主案画面 | 动作与复看 |", "| --- | --- | --- |"])
        for i, (k, default) in enumerate(
            [
                ("起势", "看清动作开始前的位置和关系。"),
                ("转折", f["动作"]),
                ("落点", "留出动作结果，不替观众解释。"),
            ]
        ):
            if d["silent"] and shot != "双人中景":
                view = f"双人中景 → {shot}" if i == 1 else "双人中景"
            else:
                view = "双人中景" if i == 0 else shot
            lines.append(f"| {k} | {view} | {clean(f.get(k, default))} |")
        line("")
        line("表中为动作节拍，同一机位的相邻节拍连续拍摄。未给时码时按动作顺序试排。")
        for k in ("vertical", "sound", "continuity"):
            if k in sel and (k != "continuity" or len(d["options"]) > 1 or shot != "双人中景"):
                note(CARDS[k].title, CARDS[k].action)
        note("试排办法", f.get("试排办法"))
        note("复看判据", f.get("复看判据"))
        if d["rehearsal"] and not f.get("试排办法"):
            e = d["rehearsal"]
            line("### 试排 · " + d["topic"] + "　" + e["title"])
            for label, k in [("演员", "actor"), ("摄影", "camera"), ("何时撤回", "withdraw")]:
                note(label, e[k])
    section("04　复核与改稿")
    if d["source_checked"]:
        line("已比对原文中的显式引文、秒数、画幅与部分拍摄限制。语义、时间归属及人物关系仍需人工核对。")
    if not now:
        line("未做延后揭示标注检查。仅对读明示条件和同文动作时点。")
    else:
        if d["before"]:
            prev = d["before"]
            note("改前", LABELS[prev["status"]] + "，首条明确标注 " + ms(prev["first_reveal_ms"]))
            for x in prev["findings"]:
                note("原问题", str(x["actual"]) + "。原要求为" + str(x["expected"]) + "。")
            for x in d.get("changes", []):
                note("标注变化", x)
        note(
            "改后" if d["before"] else "时机",
            LABELS[now["status"]] + "，首条明确标注 " + ms(now["first_reveal_ms"]),
        )
        for x in now["findings"]:
            note("复核", finding_text(x))
        if any(x["rule"] == "cue.early" and "字幕" in x["actual"] for x in now["findings"]):
            keep = "声音和动作" if d["silent"] else "原对白和动作"
            line(f"**先改字幕。** 对照一版撤掉提前解释的字幕、保留{keep}的剪法，再重新检查。")
    if d["options"] and not f.get("复看判据"):
        line(
            "给第一次观看的人看连续版本，只问“刚才发生了什么？你从哪里看出来的？”先听复述，再决定是否改动。"
        )
    line("仅检查能识别的明示条件。请复看指代、动作可行性与观众理解。没有自动读片。")
    if sel or d["excluded"]:
        section("决策依据")
        for k in sel:
            if k not in CORE:
                if k == "listen-gap" and f.get("知情") != "早知" and f.get("试排办法"):
                    continue
                c = CARDS[k]
                if d["topic"] == "主动权" and k == "reframe":
                    note(c.title, "两人的动作要有重叠。让观众同时看清一方继续、另一方改变的瞬间。")
                elif d["topic"] == "主动权" and k == "rehearsal":
                    note(c.title, "对照双方的视线和动作路线，确认发起和接收都能看清。")
                else:
                    note(c.title, c.action + " " + c.withdraw)
        note("保留", "、".join(CARDS[k].title for k in sel))
        note("排除", "。".join(CARDS[k].title + "（" + why + "）" for k, why in d["excluded"].items()))
    return "\n".join(lines).strip().replace("\n\n\n", "\n\n") + "\n"
