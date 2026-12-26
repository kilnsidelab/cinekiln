import unittest

from cinekiln.direct import direct
from cinekiln.report import render

BASE = "目标：让观众看出她决定离开\n动作：她把布包拎走\n台词：无\n依据：她把自己挂在墙上的名牌摘走\n排练：离开\n"


class Acceptance(unittest.TestCase):
    def test_fallback_no_false_positive(self):
        for field in ["知情：姐姐知道", "排练：走路", "揭示：第十秒"]:
            d = direct(BASE + field)
            self.assertEqual(d["status"], "needs_input")
            self.assertFalse(d["options"])

    def test_no_contradiction(self):
        d = direct(BASE + "限制：一镜到底，禁止运镜")
        self.assertNotIn("可以连续移动", render(d))
        d = direct(BASE + "限制：必须切向听者")
        self.assertEqual(d["status"], "conflict")

    def test_silent_alternative(self):
        d = direct(BASE)
        self.assertEqual(len(d["options"]), 2)
        self.assertNotIn("听者", d["options"][1]["name"])
        self.assertNotIn("切向听者", d["options"][1]["action"])
        self.assertEqual(len(direct(BASE, one_take=True)["options"]), 1)

    def test_avoid(self):
        d = direct(BASE, avoid=["reframe"])
        self.assertNotIn("reframe", d["selected"])
        self.assertFalse(any("reframe" in o["methods"] for o in d["options"]))
