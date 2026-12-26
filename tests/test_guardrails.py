import unittest

from cinekiln.direct import direct
from cinekiln.report import render


LIMITS = "一镜到底。固定机位。两个人都不看对方。无配乐。"
BASE = """目标：看清递东西的先后。
人物：母亲和女儿
台词：无
动作：第10秒，母亲把面碗推到桌子中间。
声音：筷子磕到桌面。
限制：""" + LIMITS + "\n"


class Guardrails(unittest.TestCase):
    def test_forbidden_orders_stop_the_plan(self):
        for order, reason in [
            ("母亲抬眼看女儿，女儿回望母亲。", "对方"),
            ("甲看向乙，乙看向甲。", "对方"),
            ("甲先看乙，乙再望向甲。", "对方"),
            ("两人目光相接。", "对方"),
            ("两人短暂对视。", "对方"),
            ("两个人互望。", "对方"),
            ("加配乐。", "配乐"),
            ("加一段钢琴配乐。", "配乐"),
            ("背景音乐渐入。", "配乐"),
            ("配乐响起后两人不动。", "配乐"),
            ("镜头向右缓慢平移。", "固定机位"),
            ("镜头缓缓向左平移。", "固定机位"),
            ("摄影机慢慢向左横移。", "固定机位"),
            ("不加配乐，随后加配乐。", "配乐"),
        ]:
            with self.subTest(order=order):
                d = direct(BASE + "现场指令：" + order)
                self.assertEqual(d["status"], "conflict", d["questions"])
                self.assertIn("现场指令", str(d["conflicts"]))
                self.assertIn(reason, str(d["conflicts"]))
                self.assertFalse(d["options"])

    def test_orders_in_other_execution_fields(self):
        for field in ("起势", "转折", "落点"):
            with self.subTest(field=field):
                self.assertEqual(direct(BASE + field + "：两人对视。")["status"], "conflict")
        self.assertEqual(direct(BASE.replace("筷子磕到桌面", "配乐响起"))["status"], "conflict")
        free = BASE.replace(LIMITS, "无配乐") + "转折：两人对视。"
        self.assertEqual(direct(free)["status"], "candidate")
        self.assertEqual(direct(BASE + "现场指令：切到她不动的手。")["status"], "conflict")

    def test_negatives_and_unrelated_motion(self):
        for order in (
            "两个人不要对视，母亲不抬眼看女儿，女儿也不回望母亲。",
            "禁止加配乐。不要让背景音乐响起。只留筷子声。",
            "不加配乐，不要切入近景，镜头不要向右缓慢平移。",
            "取消配乐。避免镜头向左横移。不要推近。",
            "不要改为切脸。不要推近、摇镜或跟拍。无需加配乐。",
            "母亲抬眼看钟，女儿回望门口。椅子向右平移。",
            "看向对方的手，两人不对视。",
            "女儿把茶杯推近，母亲看向茶杯。",
            "两人不看对方。不要相互对视。无配乐。",
        ):
            with self.subTest(order=order):
                d = direct(BASE + "现场指令：" + order)
                self.assertEqual(d["status"], "candidate", d["conflicts"])
        reason = BASE + "取舍理由：撤回加配乐、镜头平移和对视。"
        self.assertEqual(direct(reason)["status"], "candidate")

    def test_retimed_paraphrase_is_a_question(self):
        for original, changed in (
            ("母亲把面碗推到桌子中间", "妈妈把碗往桌心推"),
            ("小林把红伞递给阿乔", "他将伞递给对方"),
            ("甲把箱子搬到门外", "她把箱子往门外搬"),
            ("他把皮箱推到一边", "他把皮箱慢慢往旁边推"),
        ):
            with self.subTest(original=original):
                scene = BASE.replace("母亲把面碗推到桌子中间", original)
                note = "现场指令：第11秒，" + changed + "。"
                d = direct(scene + note)
                self.assertEqual(d["status"], "needs_input")
                self.assertFalse(d["conflicts"])
                self.assertFalse(d["options"])
                for word in ("10", "11", "现场指令", original, changed):
                    self.assertIn(word, str(d["questions"]))
                self.assertEqual(direct(scene + note.replace("11", "10"))["status"], "candidate")

    def test_source_only_and_exact_retime(self):
        s = BASE.replace("母亲把面碗推到桌子中间", "她伸手")
        note = "现场指令：第11秒，妈妈把碗往桌心推。"
        d = direct(s + note, source="第10秒，母亲把面碗推到桌子中间。")
        self.assertEqual(d["status"], "needs_input")
        self.assertIn("原稿", str(d["questions"]))
        repeated = direct(BASE + note, source="第10秒，母亲把面碗推到桌子中间。")
        self.assertEqual(len(repeated["questions"]), 1)
        d = direct(BASE + "现场指令：第11秒，母亲把面碗推到桌子中间。")
        self.assertEqual(d["status"], "conflict")

    def test_unrelated_timed_actions(self):
        for action in ("她把椅子往桌心推", "她把碗端起来", "妈妈不再把碗往桌心推", "她转头"):
            with self.subTest(action=action):
                d = direct(BASE + "现场指令：第11秒，" + action + "。")
                self.assertEqual(d["status"], "candidate", d["questions"])

    def test_clause_separators_and_additions(self):
        for sep in ("，", "；", "; ", ", ", "、", ". "):
            with self.subTest(sep=sep):
                updated = BASE.replace(LIMITS, LIMITS.rstrip("。").replace("。", sep))
                d = direct(updated, previous=BASE)
                self.assertEqual(d["status"], "candidate", d["conflicts"])
                self.assertNotIn("限制", d["delta"]["fields"])
                d = direct(updated.rstrip() + "；无字幕。", previous=BASE)
                self.assertEqual(d["status"], "candidate")
                self.assertIn("限制", d["delta"]["fields"])

    def test_removal_or_reversal_is_not_punctuation(self):
        for updated in ("", "取消无配乐。", "无配乐要求取消。"):
            with self.subTest(updated=updated):
                d = direct(BASE.replace("无配乐。", updated), previous=BASE)
                self.assertEqual(d["status"], "conflict")
                self.assertIn("无配乐", str(d["conflicts"]))
        old = BASE.replace(LIMITS, "一镜到底。时长12.5秒。")
        self.assertEqual(direct(old.replace("12.5", "125"), previous=old)["status"], "conflict")

    def test_wrong_previous_document(self):
        for previous in (render(direct(BASE)), "# 导演稿\n\n**目标**　看清先后。"):
            with self.subTest(previous=previous[:20]):
                d = direct(BASE, previous=previous)
                self.assertEqual(d["status"], "needs_input")
                self.assertFalse(d["options"])
                self.assertFalse(d["conflicts"])
                self.assertIsNone(d["delta"])
                self.assertEqual(len(d["questions"]), 1)
                for hint in ("--previous", "场景单", "Markdown"):
                    self.assertIn(hint, d["questions"][0])

    def test_source_guardrails_survive_the_sheet(self):
        for restriction in ("无配乐", "两个人都不看对方"):
            with self.subTest(restriction=restriction):
                self.assertEqual(direct(BASE, source=restriction)["status"], "candidate")
                omitted = BASE.replace(restriction, "")
                self.assertEqual(direct(omitted, source=restriction)["status"], "conflict")
