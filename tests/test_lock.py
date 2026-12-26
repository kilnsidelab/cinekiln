import unittest
from pathlib import Path

from cinekiln.direct import direct
from cinekiln.report import render

SCENE = (Path(__file__).resolve().parents[1] / "examples/laundry/scene.txt").read_text(encoding="utf-8")


class LockedRevision(unittest.TestCase):
    def test_restrict(self):
        d = direct(SCENE + "限制：一镜到底", previous=SCENE)
        self.assertEqual(d["status"], "candidate")
        self.assertIn("切向听者", str(d["delta"]["removed"]))
        self.assertIn("双人同框", str(d["delta"]["kept"]))
        self.assertIn("撤回", render(d))

    def test_cant_bypass_earlier_ban(self):
        d = direct(SCENE, previous=SCENE + "限制：一镜到底")
        self.assertEqual(d["status"], "conflict")
        self.assertFalse(d["options"])
        for old, new in [("没见过", "见过"), ("早知", "初闻"), ("12 秒", "11 秒"), ("不抬头", "抬头")]:
            d = direct(SCENE.replace(old, new), previous=SCENE)
            self.assertEqual(d["status"], "conflict")
            self.assertFalse(d["options"])

    def test_block_if_not_supported(self):
        d = direct(SCENE + "限制：全程同框\n转折：硬切到姐姐近景")
        self.assertNotEqual(d["status"], "candidate")
        self.assertFalse(d["options"])
        d = direct(SCENE.replace("姐姐低头", "摄影机推近，姐姐低头") + "限制：固定机位")
        self.assertEqual(d["status"], "conflict")

    def test_unsafe_markup(self):
        d = render(direct(SCENE.replace("白衬衫", "![说明](https://example.org/img)")))
        self.assertNotIn("![说明]", d)

    def test_no_promote_unknown(self):
        d = direct(SCENE + "限制：随意\n限制：必须硬切")
        self.assertEqual(d["status"], "needs_input")
        self.assertFalse(d["options"])
