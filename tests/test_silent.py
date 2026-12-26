import json
import subprocess
import sys
import unittest
from pathlib import Path

from cinekiln.direct import direct
from cinekiln.report import render


SCENE = """人物：裁判和选手
目标：让观众分清按停和抬眼的先后。
台词：无
动作：裁判按停秒表，选手抬眼，手还抓着栏杆。
声音：跑道边的脚步声。
起势：两人站在终点线旁。
转折：裁判按停秒表，选手抬眼。
落点：选手松开栏杆。
"""


class SilentCuts(unittest.TestCase):
    def test_compare_viewpoints(self):
        d = direct(SCENE)
        self.assertEqual(d["status"], "candidate")
        self.assertEqual([o["shot"] for o in d["options"]], ["双人中景", "反应近景"])
        self.assertIn("脸", d["options"][1]["action"])
        self.assertIn("动作", d["options"][1]["cost"])
        self.assertIn("动作细节", render(d))
        self.assertNotIn("反应近景", render(d).split("## 03")[1].split("## 04")[0])

    def test_require_reaction(self):
        d = direct(SCENE, require_cut=True, avoid=["speaker"])
        self.assertEqual(d["status"], "candidate")
        self.assertEqual([o["shot"] for o in d["options"]], ["反应近景"])
        forbidden = {"speaker", "listen-gap", "listener", "dialogue", "reframe"}
        self.assertTrue(forbidden.isdisjoint(d["selected"] + d["options"][0]["methods"]))
        report = render(d).split("## 决策依据")[0]
        self.assertNotIn("听者", report)
        self.assertIn("| 转折 | 双人中景 → 反应近景 | 裁判按停秒表，选手抬眼。", report)
        self.assertIn("| 落点 | 双人中景 | 选手松开栏杆。", report)
        self.assertIn("镜头交接", report)
        self.assertIn("跑道边的脚步声", report)

    def test_explicit_cut_target(self):
        for phrase, expected in [
            ("必须切到动作细节", "动作近景"),
            ("必须切入动作细节", "动作近景"),
            ("必须切到她的手", "动作近景"),
            ("必须切到手部特写", "动作近景"),
            ("必须切脸", "反应近景"),
            ("必须切到选手的脸", "反应近景"),
            ("必须切到选手的反应近景", "反应近景"),
        ]:
            with self.subTest(phrase=phrase):
                d = direct(SCENE + "限制：" + phrase)
                self.assertEqual(d["status"], "candidate")
                self.assertEqual([o["shot"] for o in d["options"]], [expected])
                self.assertIn("| 转折 | 双人中景 → " + expected, render(d))
                self.assertNotIn("听者", str(d["options"]))

    def test_revision_removes_both_kinds_of_cuts(self):
        for scene, expected in (
            (SCENE, "反应近景"),
            (SCENE + "限制：可切到动作细节，", "动作近景"),
        ):
            with self.subTest(scene=scene):
                baseline = direct(scene)
                self.assertEqual(baseline["options"][1]["shot"], expected)
                revised = scene + ("" if "限制：" in scene else "限制：") + "固定机位一镜到底"
                d = direct(revised, previous=scene)
                self.assertEqual(d["status"], "candidate")
                self.assertEqual(d["delta"]["kept"], ["双人同框"])
                self.assertEqual(d["delta"]["removed"], [baseline["options"][1]["name"]])
                self.assertEqual([o["shot"] for o in d["options"]], ["双人中景"])
                self.assertTrue({"gaze", "cut-sound", "continuity"} <= d["excluded"].keys())
                active = render(d).split("## 02")[1].split("## 04")[0]
                self.assertNotIn("近景", active)
                self.assertNotIn("连续移动", active)
                self.assertIn("机位固定", active)

    def test_forced_cut_conflicts(self):
        for restriction in ("一镜到底", "禁切", "无剪点", "只许同框", "全程同框"):
            with self.subTest(restriction=restriction):
                d = direct(SCENE + "限制：" + restriction, require_cut=True)
                self.assertEqual(d["status"], "conflict")
                self.assertFalse(d["options"])
                self.assertNotIn("听者", str(d["conflicts"]))
        for extra in (
            "限制：必须切到听者",
            "限制：一镜到底，必须切反应近景",
            "必用：speaker",
        ):
            with self.subTest(extra=extra):
                self.assertEqual(direct(SCENE + extra)["status"], "conflict")
        staged = SCENE.replace("选手抬眼", "切脸，选手抬眼")
        self.assertEqual(direct(staged, one_take=True)["status"], "conflict")
        self.assertEqual(direct(SCENE, require_cut=True, use=["reframe"])["status"], "conflict")
        self.assertEqual(direct(SCENE + "限制：固定机位", require_cut=True)["status"], "candidate")

    def test_spoken_and_unspecified_are_distinct(self):
        spoken = direct(SCENE.replace("台词：无", "台词：停！"), require_cut=True)
        self.assertIn("speaker", spoken["selected"])
        self.assertEqual([o["shot"] for o in spoken["options"]], ["听者近景"])
        self.assertIn("停！", render(spoken))
        missing = direct(SCENE.replace("台词：无", ""), require_cut=True)
        self.assertEqual(missing["status"], "needs_input")
        self.assertFalse(missing["options"])

    def test_cli(self):
        run = subprocess.run(
            [sys.executable, "-B", "-m", "cinekiln", "direct", "-", "--require-cut", "--json"],
            cwd=Path(__file__).resolve().parents[1],
            input=SCENE,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(json.loads(run.stdout)["options"][0]["shot"], "反应近景")
