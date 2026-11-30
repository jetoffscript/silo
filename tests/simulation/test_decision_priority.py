import io
import json
import unittest

from bunker.tools.audit import verify
from bunker.simulation.game import Game


class DecisionPriorityTests(unittest.TestCase):
    def run_choice(self, raw):
        calls = []
        def respond(messages):
            calls.append(messages)
            return raw
        stream = io.StringIO()
        game = Game(respond, stream)
        game.civic_decision("林禾", "巡检", "选择去留", ["出发", "留台"], "留台")
        self.assertEqual(len(calls), 1)
        return [json.loads(line) for line in stream.getvalue().splitlines()]

    def test_action_and_priority_come_from_one_call(self):
        rows = self.run_choice("行动：出发\n看重：我想亲眼看一下。")
        event = rows[-1]
        self.assertEqual((event["action"], event["priority"], event["fallback"]), ("出发", "我想亲眼看一下。", False))
        self.assertFalse(verify(rows).errors)
        event["priority"] = "希望按时签字。"
        self.assertTrue(verify(rows).errors)

    def test_missing_priority_and_invalid_action(self):
        for raw, action, fallback in (("出发", "出发", False), ("行动：出发", "出发", False),
                                      ("行动：先做别的\n看重：出发", "留台", True)):
            event = self.run_choice(raw)[-1]
            self.assertEqual((event["action"], event["priority"], event["fallback"]), (action, None, fallback))

    def test_explicit_action_survives_extra_prose_but_not_a_second_action(self):
        raw = "行动：出发\n看重：按时交班。\n\n这件事值得认真对待。"
        event = self.run_choice(raw)[-1]
        self.assertEqual((event["action"], event["priority"], event["raw"]), ("出发", "按时交班。", raw))
        event = self.run_choice(raw + "\n行动：留台")[-1]
        self.assertTrue(event["fallback"])
        self.assertIsNone(event["priority"])

    def test_priority_visible_only_on_own_replay(self):
        from bunker.tools.replay import timeline
        words = "我想亲眼看一下。"
        rows = self.run_choice("行动：出发\n看重：" + words)
        self.assertIn(words, "\n".join(timeline(rows, "林禾")))
        for observer in ("市长", "陈冬"):
            self.assertNotIn(words, "\n".join(timeline(rows, observer)))
