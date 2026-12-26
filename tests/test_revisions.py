import json
import unittest
from pathlib import Path

from cinekiln.direct import direct
from cinekiln.report import render

ROOT = Path(__file__).resolve().parents[1] / "examples"


def read(path):
    return (ROOT / path).read_text(encoding="utf8")


def sample(name):
    return read(name + "/scene.txt")


class Revisions(unittest.TestCase):
    def test_changes(self):
        initial = json.loads(read("laundry/leak.json"))
        fixed = json.loads(read("laundry/fixed.json"))
        d = direct(sample("laundry"), timing=initial, after=fixed)
        self.assertIn("撤掉", d["changes"][0])
        self.assertIn("字幕", d["changes"][0])
        d = direct(sample("laundry"), timing=initial, after={})
        self.assertNotEqual(d["status"], "candidate")
        d = direct(sample("laundry"), timing={}, after=fixed)
        self.assertNotEqual(d["status"], "candidate")

    def test_negative_conditions(self):
        for restriction in [
            "禁止剪切",
            "不允许剪切",
            "禁止切镜",
            "不得切镜",
            "不能剪切",
            "一镜到底",
            "不能切镜",
            "不切镜",
        ]:
            d = direct(sample("laundry") + "限制：" + restriction)
            self.assertEqual(len(d["options"]), 1, restriction)
        d = direct(sample("laundry") + "限制：固定机位")
        self.assertEqual(len(d["options"]), 2)
        self.assertFalse(d["one_take"])
        self.assertEqual(
            direct(sample("laundry") + "限制：必须硬切", one_take=True)["status"], "conflict"
        )

    def test_changed_intention(self):
        s = sample("laundry").replace("揭示：延后", "揭示：提前")
        d = direct(s)
        self.assertNotIn("withholding", d["selected"])
        self.assertIn("先给观众", render(d))
        d = direct(sample("laundry") + "观察：看见停手，却以为她刚知道。")
        self.assertEqual(d["topic"], "误读")
        self.assertIn("回查前情", render(d))
        d = direct(sample("argument") + "观察：学徒先停，店主才让路。")
        self.assertTrue(d["withdrawn"])
        self.assertNotIn("interaction", d["selected"])
        d = direct(sample("farewell").replace("依据：两人等船时一直坐在各自的凳子上。", ""))
        self.assertIn("收尾", str(d["questions"]))
        self.assertEqual(d["status"], "needs_input")

    def test_untrusted_inputs(self):
        d = direct("目标：观众看到他道歉\n动作：小王推门\n台词：无\n起势：硬切近景\n限制：一镜到底")
        self.assertFalse(d["options"])
        self.assertEqual(d["status"], "conflict")
        self.assertEqual(
            direct(sample("laundry") + "禁用：reframe\n必用：reframe")["status"], "conflict"
        )

    def test_method_gate(self):
        d = direct(sample("laundry"), use=["belief-map", "leakage", "gaze", "axis"])
        self.assertEqual(d["status"], "needs_input")
        self.assertFalse(d["options"])
        self.assertEqual(direct(sample("laundry"), use=["imaginary"])["options"], [])
        d = direct(sample("laundry"), avoid=["speaker"])
        self.assertEqual(len(d["options"]), 1)


if __name__ == "__main__":
    unittest.main()
