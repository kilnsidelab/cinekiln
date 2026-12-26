"""Check literal time conflicts and flag possible rewrites for human review."""

import re
from collections import defaultdict
from decimal import Decimal

TIME = re.compile(
    r"(?<![0-9.:])(\d+(?:\.\d+)?)\s*(?:秒?\s*[-–—~至到]\s*(\d+(?:\.\d+)?)\s*)?秒"
)
DURATION = re.compile(
    r"(?:总时长|时长|片长|全片|全长|总长|总计|共计|全程|共)\s*[为约共:：]?\s*$"
)
STAGES = ("起势", "转折", "落点")
EXECUTION = (*STAGES, "现场指令")
FACTS = ("动作", "台词", "声音")


def duration(text, m, metadata=False):
    """Recognize explicit runtime and isolated metadata like 《片名》 18秒，16:9."""
    if m[2]:
        return False
    prefix = text[:m.start()].rstrip()
    if DURATION.search(prefix):
        return True
    return metadata and (not prefix or prefix[-1] in "》，,。；;：:") and (
        not text[m.end():].strip() or text[m.end():].lstrip()[0] in "，,。；;、"
    ) and not re.search(r"第\s*$", prefix)


def clocks(text, metadata=False):
    lengths, points = set(), set()
    for m in TIME.finditer(text):
        if duration(text, m, metadata):
            lengths.add(Decimal(m[1]))
        else:
            points.update(Decimal(t) for t in m.groups() if t)
    return lengths, points


def actions(text, metadata=False):
    """Map exact short clauses to all their permitted timestamps, including repeats."""
    result = defaultdict(set)
    matches = list(TIME.finditer(text))
    for i, m in enumerate(matches):
        if duration(text, m, metadata) or m[2]:
            continue
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        suffix = text[m.end():end].lstrip(" ，,、\t：:")
        clause = re.split(r"[，,。！？；;\n|]", suffix, maxsplit=1)[0].rstrip("第 ")
        clause = re.sub(r"\s+", "", clause)
        if len(clause) >= 3 and not clause.startswith(("前", "后", "内", "开始前", "左右")):
            result[clause].add(Decimal(m[1]))
    return result


TRANSFER = re.compile(
    r"(?:把|将)(?P<object>\w{1,12}?)(?:轻轻|慢慢|缓缓)?"
    r"(?:[往向朝]\w{1,8}?)?(?:轻轻|慢慢|缓缓)?(?P<verb>[推递搬挪移端放拉送交抬拿摆提])"
)


def _transfer(event):
    """A concrete object and matching action justify a question, never a hard failure."""
    if re.search(r"不|没|禁|别|避免|取消|撤回|无需|勿", event):
        return None
    match = TRANSFER.search(event)
    if match:
        return match["verb"], match["object"]


def _possible_retimes(reference, found, origin, where):
    hints = []
    for changed, times in found.items():
        if changed in reference:
            continue  # exact matches, including repeated actions, are handled separately
        new = _transfer(changed)
        if not new:
            continue
        matches = {}
        for event, allowed in reference.items():
            old = _transfer(event)
            # A shorter noun may omit modifiers. A shared final character alone
            # (for example 椅子 and 箱子) does not establish a shared object.
            if old and old[0] == new[0] and (old[1].endswith(new[1]) or new[1].endswith(old[1])):
                matches[event] = allowed
        if not matches:
            continue
        for actual in sorted(times - set().union(*matches.values())):
            examples = "、".join(
                f"第{t}秒「{event}」" for event, allowed in matches.items() for t in sorted(allowed)
            )
            hints.append(
                f"{where}第{actual}秒「{changed}」与{origin}{examples}可能是同一动作，请确认时点。"
            )
    return hints


def compare(reference, value, origin, where):
    found = actions(value)
    issues = []
    for event, times in reference.items():
        for actual in sorted(found.get(event, set()) - times):
            target = "、".join(map(str, sorted(times)))
            issues.append(f"「{event}」在{origin}为第{target}秒，{where}却写第{actual}秒。")
    return issues


def check_scene(f, source=None, *, questions=None):
    # Never let a second occurrence in a beat mask a contradiction with locked facts.
    body = "\n".join(f.get(k, "") for k in FACTS)
    locked = actions(body)
    lengths = set()
    issues = []
    for key in (*FACTS, "限制", *EXECUTION):
        lengths.update(clocks(f.get(key, ""), metadata=key == "限制")[0])
    if len(lengths) > 1:
        issues.append("场景单的总时长不一致：" + "、".join(map(str, sorted(lengths))) + " 秒。")
    for key in EXECUTION:
        issues.extend(compare(locked, f.get(key, ""), "动作、台词或声音栏", key))
    # Explicit runtime bounds also apply to additional staging suggestions.
    if len(lengths) == 1:
        limit = next(iter(lengths))
        for key in (*FACTS, *EXECUTION):
            _, points_in_field = clocks(f.get(key, ""))
            for t in sorted(points_in_field):
                if t > limit:
                    issues.append(f"{key}第{t}秒超出总时长{limit}秒。")
    if source:
        original, points = clocks(source, metadata=True)
        # Only runtime can be satisfied by 限制. A separate event at the same second
        # still requires a point in the script body.
        all_text = body + "\n" + "\n".join(f.get(k, "") for k in STAGES)
        _, supplied = clocks(all_text)
        # Earlier sheets often expressed runtime as the end of the last hold.
        # Only accept a terminal hold / interval end, never a random point.
        if not lengths and supplied:
            for m in TIME.finditer(all_text):
                endpoint = Decimal(m[2] or m[1])
                if endpoint == max(supplied) and (
                    m[2] or re.search(r"(?:直到|留到|保持到|拍到|持续到|保留到)\s*第?\s*$",
                                      all_text[:m.start()])
                ):
                    lengths.add(endpoint)
        for t in sorted(original - lengths):
            issues.append(f"场景单未保留原稿总时长 {t} 秒。")
        for t in sorted(points - supplied):
            issues.append(f"动作或台词未保留原稿中的 {t} 秒标记。")
        raw = actions(source, metadata=True)
        for key in (*FACTS, *EXECUTION):
            issues.extend(compare(raw, f.get(key, ""), "原稿", key))
        if questions is not None:
            for key in FACTS:
                questions.extend(_possible_retimes(raw, actions(f.get(key, "")), "原稿", key))
            # The same event often appears verbatim in both the source and the sheet.
            # Ask once about a rewritten order, while keeping hard checks independent.
            for event, times in raw.items():
                locked[event].update(times)
    if questions is not None:
        origin = "原稿或场景单" if source else "场景单"
        for key in EXECUTION:
            questions.extend(_possible_retimes(locked, actions(f.get(key, "")), origin, key))
    return list(dict.fromkeys(issues))
