"""Check one delayed reveal against explicit annotations, in integer milliseconds."""

_CHANNELS = {
    "picture": "画面",
    "dialogue": "对白",
    "subtitle": "字幕",
    "voiceover": "旁白",
    "sound": "声音",
}
_STATES = ("prior", "new", "unknown")
_ROLES = ("reveal", "hint", "unknown")
_SCENE = (
    "duration_ms",
    "reveal_after_ms",
    "before_ms",
    "planned_reveal_ms",
    "state",
    "dialogue",
    "cues",
)
_DIALOGUE = ("start_ms", "end_ms")
_CUE = ("at_ms", "channel", "role", "state", "detail")


def _finding(rule, where, actual, expected, repair):
    return {"rule": rule, "where": where, "actual": actual, "expected": expected, "repair": repair}


def _invalid(where, actual, expected):
    return _finding("input.invalid", where, actual, expected, "请按原始资料核对并补正标注。")


def _record(item, fields, path):
    """Check shape before any comparisons or lookups on user-supplied values."""
    if type(item) is not dict:
        return _invalid(path, type(item).__name__, "对象")
    for key in item:
        if type(key) is not str or key not in fields:
            return _invalid(path, "存在未定义字段", "仅含 " + ", ".join(fields))
    for key in fields:
        where = f"{path}.{key}"
        if key not in item:
            return _invalid(where, "缺少字段", "必填")
        value = item[key]
        if key.endswith("_ms"):
            if type(value) is not int or value < 0:
                return _invalid(
                    where, "负数" if type(value) is int else type(value).__name__, "非负整数毫秒"
                )
            # An int supplied directly by a caller may exceed Python's JSON digit limit.
            try:
                str(value)
            except ValueError:
                return _invalid(where, "数值过大", "可写入 JSON 的整数毫秒")
        elif key in ("dialogue", "cues"):
            if type(value) is not list:
                return _invalid(where, type(value).__name__, "数组")
        elif type(value) is not str or not value.strip():
            return _invalid(where, "空白或非文本", "非空字符串")
        elif any(0xD800 <= ord(c) <= 0xDFFF for c in value):
            return _invalid(where, "无效字符", "有效的 Unicode 文本")
        elif key == "state" and value not in _STATES:
            return _invalid(where, value, " / ".join(_STATES))
        elif key == "role" and value not in _ROLES:
            return _invalid(where, value, " / ".join(_ROLES))
        elif key == "channel" and value not in _CHANNELS:
            return _invalid(where, value, " / ".join(_CHANNELS))


def _validate(data):
    if problem := _record(data, _SCENE, "$"):
        return problem
    after = data["reveal_after_ms"]
    plan = data["planned_reveal_ms"]
    before = data["before_ms"]
    duration = data["duration_ms"]
    if duration == 0:
        return _invalid("$.duration_ms", "0 ms", "片长大于 0 ms")
    if not after < before <= duration:
        return _invalid("$.before_ms", f"{before} ms", f"晚于 {after} ms 且不超过 {duration} ms")
    if not after < plan < before:
        return _invalid("$.planned_reveal_ms", f"{plan} ms", f"晚于 {after} ms 且早于 {before} ms")
    for i, span in enumerate(data["dialogue"]):
        path = f"$.dialogue[{i}]"
        if problem := _record(span, _DIALOGUE, path):
            return problem
        if not span["start_ms"] < span["end_ms"] <= duration:
            return _invalid(
                path, f"{span['start_ms']}–{span['end_ms']} ms", "start_ms < end_ms <= duration_ms"
            )
    if not data["cues"]:
        return _invalid("$.cues", "空数组", "至少一条有依据的线索")
    for i, cue in enumerate(data["cues"]):
        if problem := _record(cue, _CUE, f"$.cues[{i}]"):
            return problem


def _seconds(ms):
    whole, fraction = divmod(ms, 1000)
    return f"{whole}.{fraction:03d}".rstrip("0").rstrip(".") + " 秒"


def check(data: object) -> dict:
    """Return a fresh result. Invalid annotations need input before timing is assessed."""
    if problem := _validate(data):
        return {"status": "needs_input", "first_reveal_ms": None, "findings": [problem]}

    after = data["reveal_after_ms"]
    before = data["before_ms"]
    plan = data["planned_reveal_ms"]
    first = min((c["at_ms"] for c in data["cues"] if c["role"] == "reveal"), default=None)
    conflicts, pending = [], []
    if data["state"] == "unknown":
        pending.append(
            _finding(
                "cue.state",
                "$.state",
                "unknown",
                "已确认的知情状态",
                "先确认人物是早已知情，还是当场得知。",
            )
        )

    for i, cue in enumerate(data["cues"]):
        path = f"$.cues[{i}]"
        at, channel, role = cue["at_ms"], cue["channel"], cue["role"]
        actual = f"第 {_seconds(at)}，{_CHANNELS[channel]}「{cue['detail']}」"
        if at >= data["duration_ms"]:
            conflicts.append(
                _finding(
                    "cue.outside",
                    path,
                    actual,
                    f"早于片尾第 {_seconds(data['duration_ms'])}",
                    "核对场景零点、片长和线索所在位置。",
                )
            )
        if channel == "dialogue" and not any(
            line["start_ms"] <= at < line["end_ms"] for line in data["dialogue"]
        ):
            conflicts.append(
                _finding(
                    "cue.dialogue",
                    path,
                    actual,
                    "在对白区间内，含起点、不含终点",
                    "按原声核对对白起止时间与线索通道。",
                )
            )
        if cue["state"] == "unknown":
            pending.append(
                _finding(
                    "cue.state",
                    path,
                    actual + "，知情状态待定",
                    "已确认的知情状态",
                    "核对这条线索指向哪种知情状态。",
                )
            )
        if role != "reveal":
            label = "暗示" if role == "hint" else "性质待定"
            pending.append(
                _finding(
                    f"cue.{role}",
                    path,
                    f"{actual}，{label}",
                    "人工复核",
                    "确认这条线索是否已经明示，再按实际含义标注。",
                )
            )
            continue

        if "unknown" not in (cue["state"], data["state"]) and cue["state"] != data["state"]:
            conflicts.append(
                _finding(
                    "cue.state",
                    path,
                    f"{actual}，{cue['state']}",
                    data["state"],
                    "核对人物知情依据和这条揭示的含义。",
                )
            )

        # All channels tied for first matter. Later repetitions do not move the first reveal.
        if at != first:
            continue
        if at <= after:
            gap = "恰在下界" if at == after else f"比下界早 {_seconds(after - at)}"
            conflicts.append(
                _finding(
                    "cue.early",
                    path,
                    f"{actual}，{gap}",
                    f"严格晚于第 {_seconds(after)}",
                    "先移除或推迟这处明确揭示，再按修改后的实际时点复核。",
                )
            )
        if at >= before:
            conflicts.append(
                _finding(
                    "cue.late",
                    path,
                    actual,
                    f"严格早于第 {_seconds(before)}",
                    "核对首次明确揭示能否放在上界之前。",
                )
            )
        if at != plan:
            direction = "早" if at < plan else "晚"
            conflicts.append(
                _finding(
                    "cue.mismatch",
                    path,
                    f"{actual}，比计划{direction} {_seconds(abs(plan - at))}",
                    f"首次明确揭示在第 {_seconds(plan)}",
                    "核对首条明确线索与原计划，保留原计划作对照。",
                )
            )
    if first is None:
        pending.append(
            _finding(
                "cue.missing",
                "$.cues",
                "没有明确揭示",
                "至少一条 reveal",
                "请确认首条明确揭示的实际位置，不用计划时间代填。",
            )
        )
    status = "conflict" if conflicts else "needs_input" if pending else "candidate"
    return {"status": status, "first_reveal_ms": first, "findings": conflicts + pending}
