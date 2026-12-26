"""Narrow checks on literal evidence. Never infer facts from a model's wording."""

import re

ONE = re.compile(r"一镜到底|禁切|不切镜|(?:禁止|不能|不得|不允许|不可|不准)(?:剪切|切|分切)|无剪切")
CUT = re.compile(r"必须[^，。；\n]{0,12}(?:硬切|切到|切向|切镜|切入|切脸|切反应近景|切动作细节|切手部特写)")
ASPECT = re.compile(r"(?<!\d)(?:9:16|16:9|1:1)(?!\d)")
SEPARATOR = re.compile(r"[，,。；;、！？!?\n]|(?<!\d)\.|\.(?!\d)")
NO_MUSIC = re.compile(
    r"(?:无|禁用|禁止|不允许|不得|不要|不能|不)(?:加|用|使用|加入)?(?:配乐|背景音乐|音乐|BGM)", re.I
)
NO_LOOK = re.compile(
    r"(?:不|禁止|不得|避免|不要|不能|不许)(?:互相|相互|彼此)?"
    r"(?:对视|互望|互看|对望|相视|看向?对方|看彼此|有眼神交流)"
)
FIXED = re.compile(r"固定机位|机位固定|禁止运镜|不运镜")
MUSIC = re.compile(
    r"(?:加|铺|配上|引入|播放|放入|响起|使用|起)[^，。]{0,8}(?:配乐|音乐|BGM)"
    r"|(?:配乐|背景音乐|音乐|BGM)(?:响起|起|渐入|淡入|进入|进来|跟上|开始|加强|持续)", re.I
)
LOOK = re.compile(
    r"对视|对望|互望|互看|相视|四目相对|(?:目光|视线|眼神)(?:相交|交汇|相接)"
    r"|(?:互相|相互|彼此)(?:看|望)|(?:看|望)(?:向|着)?(?:对方|彼此)(?!的?(?:手|脚|鞋|衣|背|身后))"
)
# Match reciprocal sight lines by their endpoints, without naming the cast.
GLANCE = r"(?:先|也|又|再|随即)?(?:抬眼|抬头|回头|转头|回身)?(?:看向|看着|望向|望着|回望|回看|看|望)"
RECIPROCAL = re.compile(
    rf"(?P<a>\w{{1,8}}?){GLANCE}(?P<b>\w{{1,8}})，(?P=b){GLANCE}(?P=a)"
)
MOVE = re.compile(
    r"推轨|横移机位|摄影机移动|移动机位|机位移动|摇镜|跟拍|推镜|拉镜"
    r"|(?:镜头|摄影机|相机|机位|摄像机|^)(?:从[左右前后]|[向往朝][左右前后]侧?|缓慢|缓缓|慢慢|轻轻|稍微|开始|继续)*"
    r"(?:平移|横移|推近|拉远|左移|右移)"
)
ORDER_BREAK = re.compile(
    r"[，,。；;！？!?\n]|但是|但|随后|然后|却|同时|并且|(?<=时)(?=加|切|镜头|摄影机)"
)
NEGATION = re.compile(r"禁止|严禁|避免|取消|撤回|撤掉|去掉|(?<![分告特])别|不|没有|未加|无配乐|无需|勿")


def clauses(text):
    """Compare whole instructions, preserving decimal points and the wording inside each."""
    return [c.strip() for c in SEPARATOR.split(text) if c.strip()]


def positive_orders(text):
    """Scope a negation to one instruction, not the rest of the field."""
    # "切到她不动的手" still orders a cut. "不要推近、摇镜或跟拍" bans the whole list.
    orders = []
    for part in ORDER_BREAK.split(text):
        prefix = NEGATION.split(part, maxsplit=1)[0].strip()
        if prefix:
            orders.append(prefix)
    return "，".join(orders)


def order_conflicts(limits, text, where):
    """Check positive staging instructions only. Reasons and rejected takes are not orders."""
    issues = []
    if FIXED.search(limits) and any(MOVE.search(c) for c in clauses(text)):
        issues.append(f"「{where}」要求运镜，与固定机位冲突。请让机位保持不动。")
    if NO_MUSIC.search(limits) and MUSIC.search(text):
        issues.append(f"{where}要求加入音乐，与无配乐限制冲突。请撤掉配乐指令。")
    if NO_LOOK.search(limits) and (LOOK.search(text) or RECIPROCAL.search(text)):
        issues.append(f"{where}要求看向对方，与视线限制冲突。请核对双方的视线落点。")
    return issues


def verify(source, f, one_take, must_cut):
    conflicts, questions = [], []
    if not source.strip():
        return [], ["请提供非空原稿。"]
    original = source.replace("：", ":")
    ratio = f.get("画幅", "").replace("：", ":")
    for aspect in set(ASPECT.findall(original)):
        if aspect not in ratio:
            conflicts.append("原稿画幅 " + aspect + " 与场景单不一致。")
    if ONE.search(source) and not one_take:
        conflicts.append("场景单遗漏一镜到底限制。")
    if CUT.search(source) and not must_cut:
        conflicts.append("场景单遗漏必须切换机位的要求。")
    if "固定机位" in source and "固定机位" not in f.get("限制", ""):
        conflicts.append("场景单遗漏固定机位限制。")
    for pattern, label in ((NO_MUSIC, "无配乐"), (NO_LOOK, "不看对方")):
        if pattern.search(source) and not pattern.search(f.get("限制", "") + " " + f.get("原文", "")):
            conflicts.append(f"场景单遗漏原稿的「{label}」限制。")
    if "无对白" in source and f.get("台词") not in ("无", "无对白", "无台词"):
        conflicts.append("原稿指定无对白。")
    lines = f.get("台词", "")
    body = " ".join(f.get(k, "") for k in ["台词", "动作", "起势", "转折", "落点", "声音"])
    for line in re.findall(r"[“「]([^”」\n]+)[”」]", source):
        if line not in lines and line not in body:
            conflicts.append("原稿引文未保留，请核对“" + line + "”。")

    if f.get("知情") == "早知" and not re.search("早知|早就知|早已|事先知|已知情|之前就知", source):
        questions.append("原稿未找到明确早知依据，请核对知情字段。")
    if f.get("排练") == "隐瞒" and not re.search("瞒|不知|藏|装作|以为|没发现|隐|骗", source):
        questions.append("请核实是否有人要对另一人隐瞒，再选排练。")
    return conflicts, questions
