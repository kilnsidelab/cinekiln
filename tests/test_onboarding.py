"""The public CLI needs to survive a second invocation in a new process."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from cinekiln.direct import direct
from cinekiln.final import check_final
from cinekiln.report import render

ROOT = Path(__file__).resolve().parents[1]
BASE = """标题：台阶
人物：哥哥和妹妹
目标：等妹妹迈出第一步
动作：第3秒，妹妹踩上台阶。
台词：哥哥说“走吧。”
限制：固定机位。
现场指令：别急着缩回袖子。
"""


class Handoff(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.file = Path(box.name) / '我的 场景单.txt'

    def call(self, *args, text=BASE):
        return subprocess.run([sys.executable, '-B', '-m', 'cinekiln', *args],
                              input=text, text=True, capture_output=True, cwd=ROOT)

    def test_restart(self):
        r = self.call('direct', '-', '--one-take', '--save-scene', self.file)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('一镜到底', self.file.read_text())
        self.assertEqual(self.call('direct', self.file).stdout, r.stdout)
        d = self.call('direct', self.file, '--previous', self.file, '--json')
        self.assertTrue(json.loads(d.stdout)['one_take'])
        self.assertEqual(self.call('direct', '-', '--previous', self.file).returncode, 3)
        self.assertIn('--save-scene', self.call('direct', '-', '--one-take').stderr)

    def test_keep_mandatory_cut_and_method(self):
        r = self.call('direct','-','--require-cut','--avoid','axis','--save-scene',self.file)
        self.assertEqual(r.returncode, 0, r.stderr)
        again = self.call('direct', self.file, '--json')
        result = json.loads(again.stdout)
        self.assertEqual(result['options'][0]['name'],'切向听者')
        self.assertIn('axis',result['excluded'])
        self.assertEqual(self.call('direct',self.file,'--one-take').returncode,3)

    def test_ask(self):
        answers = '台阶\n哥哥和妹妹\n等妹妹\n她踩上台阶\n无\n风声\n\n16:9\n一镜到底\n\n\n'
        r = self.call('ask','--save-scene',self.file,text=answers)
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertEqual(self.call('direct',self.file).stdout,r.stdout)
        self.assertIn('--save-scene',self.call('ask',text=answers).stderr)

    def test_no_overwrite_or_invalid_baseline(self):
        bad=self.call('direct','-','--one-take','--require-cut','--save-scene',self.file)
        self.assertEqual(bad.returncode,3)
        self.assertFalse(self.file.exists())
        self.file.write_text('不动')
        self.assertEqual(self.call('direct','-','--save-scene',self.file).returncode,4)
        self.assertEqual(self.file.read_text(),'不动')

    def test_receipt_classifies_edits(self):
        plan=direct(BASE)
        draft=render(plan)
        formatted=check_final(plan,draft.replace('## 03　执行分镜','### 03 执行分镜（定稿）'))
        self.assertEqual(formatted['status'],'candidate')
        self.assertTrue(formatted['final']['format_only'])
        self.assertEqual(check_final(plan,draft.replace('别急着','先别'))['status'],'needs_input')
        for a,b in [('走吧','别走'),('第3秒','第2秒'),('别急着缩回袖子','镜头向右缓慢平移')]:
            self.assertEqual(check_final(plan,draft.replace(a,b))['status'],'conflict')
        self.assertNotEqual(check_final(plan,draft.replace('## 03　执行分镜','## 03　改成硬切'))['status'],'candidate')
