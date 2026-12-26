import json
import unittest
from copy import deepcopy
from pathlib import Path

from cinekiln.timing import check

LAUNDRY = Path(__file__).resolve().parents[1] / "examples" / "laundry"


def load(name):
    return json.loads((LAUNDRY / name).read_text(encoding="utf-8"))


def cue(at=12000, channel="picture", role="reveal", state="prior"):
    return {"at_ms": at, "channel": channel, "role": role, "state": state, "detail": "一处标注"}


class TimingTests(unittest.TestCase):
    def setUp(self):
        self.scene = load("fixed.json")

    def verify(self, data, status, first, *rules):
        original = deepcopy(data)
        result = check(data)
        self.assertEqual(original, data)
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        self.assertEqual(result["status"], status, result)
        self.assertEqual(result["first_reveal_ms"], first)
        self.assertCountEqual([f["rule"] for f in result["findings"]], rules)
        for finding in result["findings"]:
            for field in ("rule", "where", "actual", "expected", "repair"):
                self.assertIsInstance(finding[field], str)
                self.assertTrue(finding[field].strip())
        return result["findings"]

    def test_laundry_one_change(self):
        leak = load("leak.json")
        findings = self.verify(leak, "conflict", 3000, "cue.early", "cue.mismatch")
        by_rule = {f["rule"]: f for f in findings}
        self.assertIn("8 秒", by_rule["cue.early"]["actual"])
        self.assertIn("9 秒", by_rule["cue.mismatch"]["actual"])
        self.assertEqual(leak["cues"].pop(0)["channel"], "subtitle")
        self.assertEqual(leak, self.scene)
        self.verify(self.scene, "candidate", 12000)

    def test_strict_lower_boundary(self):
        for time in (0, 10999, 11000):
            with self.subTest(time=time):
                self.verify(
                    dict(self.scene, cues=[cue(time), cue()]),
                    "conflict",
                    time,
                    "cue.early",
                    "cue.mismatch",
                )
        self.verify(dict(self.scene, planned_reveal_ms=11001, cues=[cue(11001)]), "candidate", 11001)

    def test_upper_boundary_and_scene_end(self):
        self.verify(dict(self.scene, cues=[cue(13000)]), "conflict", 13000, "cue.mismatch")
        self.verify(
            dict(self.scene, before_ms=13000, cues=[cue(13000)]),
            "conflict",
            13000,
            "cue.late",
            "cue.mismatch",
        )
        for time in (15000, 15001):
            with self.subTest(time=time):
                self.verify(
                    dict(self.scene, cues=[cue(time)]),
                    "conflict",
                    time,
                    "cue.outside",
                    "cue.late",
                    "cue.mismatch",
                )

    def test_channels(self):
        for channel in ("picture", "subtitle", "dialogue", "voiceover", "sound"):
            with self.subTest(channel=channel):
                extra = ["cue.dialogue"] if channel == "dialogue" else []
                self.verify(
                    dict(self.scene, cues=[cue(), cue(3000, channel)]),
                    "conflict",
                    3000,
                    "cue.early",
                    "cue.mismatch",
                    *extra,
                )

    def test_dialogue_intervals(self):
        self.scene["cues"] = [cue(channel="dialogue")]
        for start, end, inside in [
            (12000, 15000, True),
            (11999, 12001, True),
            (11999, 12000, False),
            (12001, 13000, False),
        ]:
            with self.subTest(start=start, end=end):
                spans = self.scene["dialogue"] + [{"start_ms": start, "end_ms": end}]
                data = dict(self.scene, dialogue=spans)
                if inside:
                    self.verify(data, "candidate", 12000)
                else:
                    self.verify(data, "conflict", 12000, "cue.dialogue")
        self.verify(dict(self.scene, dialogue=[]), "conflict", 12000, "cue.dialogue")
        self.verify(dict(self.scene, dialogue=[], cues=[cue()]), "candidate", 12000)

    def test_manual_review_is_not_a_reveal(self):
        for role in ("hint", "unknown"):
            with self.subTest(role=role):
                note = cue(7000, "subtitle", role)
                self.verify(
                    dict(self.scene, cues=[note]), "needs_input", None, f"cue.{role}", "cue.missing"
                )
                self.verify(dict(self.scene, cues=[note, cue()]), "needs_input", 12000, f"cue.{role}")

    def test_conflict_wins_but_review_survives_repair(self):
        data = load("leak.json")
        data["cues"].insert(0, cue(7000, role="hint"))
        self.verify(data, "conflict", 3000, "cue.early", "cue.mismatch", "cue.hint")
        del data["cues"][1]
        self.verify(data, "needs_input", 12000, "cue.hint")

    def test_ties_and_original_positions(self):
        self.verify(
            dict(self.scene, cues=[cue(14000), cue(), cue(channel="voiceover")]), "candidate", 12000
        )
        rows = [cue(), cue(3000, "sound"), cue(3000, "subtitle")]
        issues = self.verify(
            dict(self.scene, cues=rows),
            "conflict",
            3000,
            "cue.early",
            "cue.early",
            "cue.mismatch",
            "cue.mismatch",
        )
        self.assertEqual({f["where"] for f in issues}, {"$.cues[1]", "$.cues[2]"})
        self.verify(dict(self.scene, cues=[cue(role="hint"), cue()]), "needs_input", 12000, "cue.hint")

    def test_later_repetition_does_not_change_first(self):
        self.verify(dict(self.scene, before_ms=13000, cues=[cue(14000), cue()]), "candidate", 12000)
        self.verify(dict(self.scene, cues=[cue(), cue(15000)]), "conflict", 12000, "cue.outside")

    def test_state(self):
        self.verify(dict(self.scene, state="new", cues=[cue(state="new")]), "candidate", 12000)
        self.verify(dict(self.scene, cues=[cue(state="new")]), "conflict", 12000, "cue.state")
        self.verify(dict(self.scene, state="unknown"), "needs_input", 12000, "cue.state")
        self.verify(dict(self.scene, cues=[cue(state="unknown")]), "needs_input", 12000, "cue.state")

    def test_invalid_roots_lists_and_elements(self):
        for data in (
            None,
            [],
            7,
            "{}",
            {},
            dict(self.scene, cues=[]),
            dict(self.scene, cues=[cue(), None]),
            dict(self.scene, dialogue=[[]]),
            dict(self.scene, order=["first", "second"]),
        ):
            with self.subTest(data=data):
                self.verify(data, "needs_input", None, "input.invalid")

    def test_all_required_fields(self):
        for target in (self.scene, self.scene["cues"][0], self.scene["dialogue"][0]):
            for key in list(target):
                with self.subTest(key=key):
                    original = target.pop(key)
                    self.verify(self.scene, "needs_input", None, "input.invalid")
                    bad = (
                        (None, [], {}, True, 0.0, "0", -1)
                        if key.endswith("_ms")
                        else (None, {}, False, 7, "  ")
                    )
                    for value in bad:
                        target[key] = value
                        self.verify(self.scene, "needs_input", None, "input.invalid")
                    target[key] = original

    def test_bad_enums_and_unexpected_fields(self):
        for key, value in (
            ("channel", "music"),
            ("role", "hinted"),
            ("state", "bogus"),
            ("detail", "\ud800"),
            ("at", 10),
        ):
            with self.subTest(key=key):
                data = dict(self.scene, cues=[dict(cue(), **{key: value})])
                self.verify(data, "needs_input", None, "input.invalid")
        self.verify(dict(self.scene, state="bogus"), "needs_input", None, "input.invalid")

    def test_invalid_plan_and_dialogue(self):
        for key, value in (
            ("duration_ms", 0),
            ("duration_ms", 14999),
            ("before_ms", 15001),
            ("before_ms", 12000),
            ("reveal_after_ms", 13000),
            ("planned_reveal_ms", 11000),
            ("planned_reveal_ms", 15000),
        ):
            with self.subTest(key=key, value=value):
                self.verify(dict(self.scene, **{key: value}), "needs_input", None, "input.invalid")
        for start, end in ((0, 0), (11000, 7000), (0, 15001)):
            with self.subTest(start=start, end=end):
                self.verify(
                    dict(self.scene, dialogue=[{"start_ms": start, "end_ms": end}]),
                    "needs_input",
                    None,
                    "input.invalid",
                )


if __name__ == "__main__":
    unittest.main()
