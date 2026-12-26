import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from cinekiln.direct import direct
from cinekiln.report import render

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "15秒，16:9，无对白。第3秒，他推开木窗。第10秒，她放下杯子。"
SHEET = """目标：看清先后
画幅：16:9
动作：第3秒，他推开木窗。第10秒，她放下杯子。
台词：无
声音：风声
限制：固定机位一镜到底。15秒，室内。
起势：第3秒，他推开木窗。
转折：第10秒，她放下杯子。
落点：她走开。
"""


class ScriptChecks(unittest.TestCase):
    def test_duration_location(self):
        for label in ("15秒，室内", "总长15.0秒", "时长 15 秒"):
            with self.subTest(label=label):
                self.assertEqual(direct(SHEET.replace("15秒，室内", label), source=SOURCE)["status"], "candidate")
        self.assertEqual(direct(SHEET.replace("15秒", "16秒"), source=SOURCE)["status"], "conflict")

    def test_not_a_duration(self):
        s = SHEET.replace("第10秒，", "").replace("15秒", "15秒，禁止第10秒切镜")
        self.assertEqual(direct(s, source=SOURCE)["status"], "conflict")
        self.assertEqual(direct(SHEET.replace("15秒", "第15秒不准切"), source=SOURCE)["status"], "conflict")

    def test_swapped_source_events(self):
        new = SHEET.replace("第3秒", "第5秒").replace("第10秒", "第3秒").replace("第5秒", "第10秒")
        self.assertEqual(direct(new, source=SOURCE)["status"], "conflict")

    def test_bad_beat_even_without_source(self):
        for new in ("第7秒", "第3秒", "第7.5秒"):
            d = direct(SHEET.replace("转折：第10秒", "转折："+new))
            self.assertEqual(d["status"], "conflict")
            self.assertFalse(d["options"])
            self.assertIn("转折", str(d["conflicts"]))
            self.assertIn("10", str(d["conflicts"]))

    def test_distinct_actions_and_repeats(self):
        a = "目标：看见变化\n台词：无\n动作：第2秒他敲门。第6秒他敲门。\n"
        self.assertEqual(direct(a+"转折：第6秒他敲门。")["status"], "candidate")
        self.assertEqual(direct(a+"转折：第4秒他靠近门。")["status"], "candidate")

    def test_duration_cannot_replace_an_event(self):
        src = "15秒，第15秒，她关门。"
        bad = "动作：她关门。\n限制：时长15秒。\n台词：无\n目标：留住她"
        self.assertEqual(direct(bad, source=src)["status"], "conflict")

    def test_same_number_in_other_clause(self):
        src = "15秒，第7秒他抬手。第10秒他放手。"
        bad = "动作：第7秒他抬手。第10秒他放手。\n限制：15秒\n台词：无\n目标：离别\n转折：第7秒他放手。"
        self.assertEqual(direct(bad,source=src)["status"],"conflict")


class FinalChecks(unittest.TestCase):
    def invoke(self, final, code, sheet=SHEET):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t)/"稿件.md"
            f.write_text(final,encoding="utf-8")
            p = subprocess.run([sys.executable,"-B","-m","cinekiln","direct","-","--final",str(f),"--json"],
                               cwd=ROOT,input=sheet,text=True,capture_output=True)
            self.assertEqual(p.returncode,code,p.stderr or p.stdout)
            r=json.loads(p.stdout)
            self.assertEqual(r["status"],{0:"candidate",2:"needs_input",3:"conflict"}[code])
            return r

    def test_actual_document(self):
        draft=render(direct(SHEET))
        self.assertIn("sha256", self.invoke(draft,0)["final"])
        self.invoke(draft.replace("第10秒","第7秒"),3)
        self.invoke(draft.replace("风声","静音"),3)
        self.invoke(draft.replace("固定机位","跟拍"),3)
        self.invoke(draft.replace("16:9","9:16"),3)
        self.invoke(draft.replace("| 转折 | 双人中景","| 转折 | 反打近景"),3)
        self.invoke(draft.replace("她走开。","她走开，硬切到走廊。"),3)
        self.invoke(draft.replace("她走开。","摄影机推近。"),3)

    def test_unstructured_or_missing(self):
        draft=render(direct(SHEET))
        for s in ("","一切照旧。",draft.split("| 转折")[0], draft+"\n"+draft):
            self.invoke(s,2)

    def test_extra_direction(self):
        draft=render(direct(SHEET))
        self.invoke(draft+"\n摄影机推近，切到她的手。",3)
        self.invoke(draft+"\n第7秒，她放下杯子。",3)

    def test_protect_words_and_recheck_invalid_baseline(self):
        scene=(ROOT/"examples/laundry/scene.txt").read_text(encoding="utf-8")
        draft=render(direct(scene))
        self.invoke(draft,0,scene)
        self.invoke(draft.replace("没见过","见过"),3,scene)
        self.invoke(draft,3,scene+"限制：必须硬切，一镜到底")


class CrewHandoff(unittest.TestCase):
    def test_notes_are_part_of_the_plan(self):
        from cinekiln.final import check_final
        d = direct(SHEET + "现场指令：保持两手都在画内。\n试排办法：先走一遍。\n复看判据：首看能说出谁先动。")
        final = render(d)
        self.assertIn("保持两手都在画内", final)
        self.assertEqual(check_final(d, final)["status"], "candidate")
        self.assertEqual(check_final(d, final.replace("保持两手都在画内", "移开机位"))["status"], "conflict")
        self.assertEqual(direct(SHEET+"现场指令：切到另一机位。")["status"], "conflict")
        self.assertEqual(direct(SHEET+"现场指令：第7秒，她放下杯子。")["status"], "conflict")

    def test_repeated_and_unprefixed_times(self):
        bad = SHEET.replace("第10秒", "10秒").replace("转折：10秒", "转折：3秒")
        self.assertEqual(direct(bad)["status"],"conflict")
        self.assertEqual(direct(SHEET+"\n现场指令：第21秒，他回来。")["status"],"conflict")

    def test_holds_and_ranges(self):
        scene=(ROOT/"examples/laundry/scene.txt").read_text(encoding="utf-8")
        source=(ROOT/"examples/laundry/source.txt").read_text(encoding="utf-8")
        self.assertEqual(direct(scene,source=source)["status"],"candidate")
        self.assertEqual(direct(SHEET.replace("15秒","20秒"),source=SOURCE)["status"],"conflict")

    def test_changed_shot_assignment(self):
        self.assertEqual(direct(SHEET.replace("她走开。", "她走开。转为反打近景。"))["status"],"conflict")
        self.assertEqual(direct(SHEET.replace("固定机位一镜到底。","").replace("她走开。", "两人保持同框。"),
                                require_cut=True)["status"],"candidate")

    def test_rejected_shot_is_not_an_order(self):
        s = SHEET + "取舍理由：切脸能见神色，却会漏掉对方的动作。撤回第7秒切到近景的提议。"
        self.assertEqual(direct(s)["status"], "candidate")
        self.assertIn("撤回第7秒", render(direct(s)))
        self.assertEqual(direct(s+"\n现场指令：切脸。")["status"],"conflict")

    def test_overlap_is_not_sequential(self):
        s = render(direct(SHEET + "排练：主动权"))
        self.assertIn("动作要有重叠", s)
        self.assertNotIn("动作自然收尾", s)
        self.assertNotIn("上一动作自然结束", s)

    def test_changed_wording_never_self_certifies(self):
        from cinekiln.final import check_final
        plan = direct(SHEET)
        d = render(plan)
        self.assertEqual(check_final(plan,d+"\n另试一版。")["status"],"needs_input")
        self.assertEqual(check_final(plan,d.replace("转折 | 双人中景 | 第10秒","转折 | 双人中景 | 第7秒"))["status"],"conflict")
        self.assertEqual(check_final(plan,d.replace("她走开。","她离开房间。"))["status"],"conflict")
