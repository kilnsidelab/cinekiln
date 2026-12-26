import json
import subprocess
import sys
import unittest
from pathlib import Path

from cinekiln.direct import direct
from cinekiln.methods import CARDS
from cinekiln.report import render

ROOT = Path(__file__).resolve().parents[1]
S = """标题：等车
人物：安和林
目标：让林误以为安没有收到消息
知情：早知
台词：安说“车怎么还没来？”
动作：林掖好车票，安低头扣外套
声音：风声
画幅：9:16
排练：隐瞒
"""


class TestDirect(unittest.TestCase):
    def test_coverage_and_one(self):
        a = direct(S)
        b = direct(S, one_take=True)
        self.assertEqual(len(a["options"]), 2)
        self.assertEqual(len(b["options"]), 1)
        self.assertIn("speaker", b["excluded"])
        self.assertIn("reframe", b["selected"])
        self.assertNotIn("speaker", b["selected"])
        self.assertIn("车怎么还没来", render(b))
        self.assertIn("vertical", b["selected"])
        self.assertNotIn("vertical", direct(S.replace("9:16", "16:9"))["selected"])
        self.assertNotIn("反打", str(b["options"]))
        self.assertEqual(b["status"], "candidate")

    def test_contradictions(self):
        for options in [
            {"one_take": True, "require_cut": True},
            {"use": ["axis"], "avoid": ["axis"]},
            {"use": ["reframe", "speaker"]},
            {"one_take": True, "use": ["gaze"]},
        ]:
            d = direct(S, **options)
            self.assertEqual(d["status"], "conflict")
            self.assertFalse(d["options"])
        self.assertEqual(direct(S, use=["bad"])["status"], "needs_input")
        self.assertIn("speaker", direct(S, require_cut=True)["selected"])
        self.assertEqual(direct(S + "限制：全程同框", require_cut=True)["status"], "conflict")

    def test_evidence(self):
        b = direct(S.replace("早知", "初闻"))
        self.assertEqual(b["status"], "needs_input")
        self.assertNotIn("leakage", b["selected"])
        self.assertEqual(
            direct(S.replace("早知", "初闻") + "依据：看到手里的已读回执")["status"], "candidate"
        )
        for topic in ("隐瞒", "误读", "主动权", "离开"):
            b = direct(S.replace("隐瞒", topic))
            self.assertIn(topic, render(b))
            self.assertTrue(b["rehearsal"]["withdraw"])

    def test_silent(self):
        a = direct(S.replace("安说“车怎么还没来？”", "无").replace("隐瞒", "离开"))
        for k in ("listen-gap", "speaker", "dialogue"):
            self.assertNotIn(k, a["selected"])
        self.assertNotIn("弟弟", render(a))
        self.assertIn("离开", render(a))
        self.assertEqual(direct("旅客在门口等车。")["status"], "needs_input")
        self.assertEqual(direct(S + "限制：无对白")["status"], "conflict")

    def test_cards(self):
        self.assertEqual(len(CARDS), 21)
        for key, card in CARDS.items():
            with self.subTest(key=key):
                self.assertTrue(all([card.when, card.action, card.cost, card.withdraw]))
                r = direct(S + "观察：听者停住了。", use=[key])
                self.assertIn(key, r["selected"])
                self.assertNotIn(key, direct(S, avoid=[key])["selected"])


class TestCLI(unittest.TestCase):
    def invoke(self, code, *args, stdin=""):
        r = subprocess.run(
            [sys.executable, "-B", "-m", "cinekiln", *args, "--json"],
            cwd=ROOT,
            input=stdin,
            capture_output=True,
            check=False,
            text=True,
        )
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return json.loads(r.stdout)

    def test_direct(self):
        for scene in ("laundry", "argument", "farewell"):
            d = self.invoke(0, "direct", f"examples/{scene}/scene.txt")
            self.assertIn("options", d)
        self.invoke(3, "direct", "-", "--one-take", "--require-cut", stdin=S)
        self.invoke(2, "direct", "-", stdin="一段没写全的剧本")
        self.invoke(4, "direct", "does-not-exist")

    def test_change(self):
        leak = "examples/laundry/leak.json"
        fixed = "examples/laundry/fixed.json"
        opts = ("direct", "examples/laundry/scene.txt", "--timing", leak)
        self.invoke(3, *opts)
        changed = self.invoke(0, *opts, "--after", fixed)
        self.assertEqual(changed["before"]["first_reveal_ms"], 3000)
        self.assertEqual(changed["timing"]["first_reveal_ms"], 12000)
        d = json.loads((ROOT / leak).read_text())
        d["cues"][0]["at_ms"] = 11000
        self.invoke(3, *opts, "--after", "-", stdin=json.dumps(d))
        d["planned_reveal_ms"] = 13000
        self.assertIn("plan.changed", str(self.invoke(3, *opts, "--after", "-", stdin=json.dumps(d))))
        self.invoke(2, "check", "-", stdin='{"a":1,"a":2}')
        self.invoke(2, "check", "-", stdin='{"t":NaN}')


if __name__ == "__main__":
    unittest.main()
