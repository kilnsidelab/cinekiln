import unittest

from cinekiln.direct import direct


class SourceCheck(unittest.TestCase):
    def test_lost_facts(self):
        src = "画幅 9:16。一镜到底，第 2–6 秒小乔说“回去吧。”第 8 秒林才转身。"
        f = "目标：等他说完\n动作：林转身\n台词：他说明天\n画幅：16:9"
        d = direct(f, source=src)
        self.assertEqual(d["status"], "conflict")
        self.assertFalse(d["options"])
        for detail in ["9:16", "回去吧。", "8", "2", "6", "一镜到底"]:
            self.assertIn(detail, str(d["conflicts"]))
        ok = (
            "目标：等他说完\n动作：第8秒林转身\n台词：2-6 秒小乔说“回去吧。”\n画幅：9:16\n限制：一镜到底"
        )
        self.assertEqual(direct(ok, source=src)["status"], "candidate")

    def test_unsupported_inference(self):
        src = "车站里，两个陌生人在等车。"
        f = "目标：让观众知道他要离开\n动作：他走了\n知情：早知\n排练：隐瞒\n台词：无"
        d = direct(f, source=src)
        self.assertEqual(d["status"], "needs_input")
        self.assertFalse(d["options"])

    def test_nothing_to_match(self):
        self.assertEqual(
            direct("目标：见面\n动作：握手\n台词：无", source="  ")["status"], "needs_input"
        )

    def test_must_cut(self):
        self.assertEqual(
            direct("目标：看到回应\n台词：好\n动作：握手", source="必须切到听者")["status"], "conflict"
        )
