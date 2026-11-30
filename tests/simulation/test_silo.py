import io
import json
import unittest

from bunker.cli import Game

COMMAND = "我分别回复两个人。告诉雪莉，是我亲耳听到的；告诉农场值班员，可以贴，把三个问题和我的原话一起贴出来。"


class PrivateMailTests(unittest.TestCase):
    def setUp(self):
        self.log = io.StringIO()
        self.calls = []
        self.game = Game(self.record_call, self.log)

    def record_call(self, messages):
        self.calls.append(messages)
        return "测试回执" + str(len(self.calls))

    def events(self):
        return [json.loads(line) for line in self.log.getvalue().splitlines()]

    def test_two_deliveries_before_independent_responses(self):
        self.game.turn(COMMAND)
        events = self.events()
        deliveries = [e for e in events if e["event"] == "delivered"]
        self.assertEqual([(e["recipient"], e["text"]) for e in deliveries], [
            ("雪莉", "是我亲耳听到的"), ("农场值班员", "可以贴，把三个问题和我的原话一起贴出来。")])
        self.assertLess(deliveries[-1]["seq"], next(e["seq"] for e in events if e["event"] == "model_input"))
        recorded = [e["messages"] for e in events if e["event"] == "model_input"]
        self.assertEqual(self.calls, recorded)
        self.assertEqual(len(self.calls), 2)
        for messages, own, hidden in zip(self.calls, ["是我亲耳听到的", "可以贴，把三个问题"], ["可以贴，把三个问题", "是我亲耳听到的"]):
            view = json.dumps(messages, ensure_ascii=False)
            self.assertIn(own, view)
            self.assertNotIn(hidden, view)
        self.assertEqual([e["text"] for e in events if e["event"] == "reply"], ["测试回执1", "测试回执2"])

    def test_only_own_history_survives_second_turn(self):
        self.game.turn("给农场值班员：紫色纸鹤；给雪莉：蓝色风铃")
        self.game.turn("回复雪莉：还记得吗？")
        self.assertEqual(len(self.calls), 3)
        view = json.dumps(self.calls[-1], ensure_ascii=False)
        self.assertIn("蓝色风铃", view)
        self.assertIn("测试回执2", view)
        self.assertNotIn("紫色纸鹤", view)
        self.assertNotIn("测试回执1", view)

    def test_invalid_second_recipient_cannot_partially_deliver(self):
        for command in ("给雪莉：早上好；给陌生人：你好", "给雪莉：早上好；没有收件人", "给雪莉：",
                        "告诉雪莉，蓝色纸条也顺便告诉农场值班员，绿色纸条"):
            with self.assertRaises(ValueError):
                self.game.turn(command)
        self.assertFalse(self.calls)
        self.assertFalse(any(e["event"] == "delivered" for e in self.events()))

    def test_natural_join_does_not_forward_second_clause_to_first_recipient(self):
        self.game.turn("告诉雪莉，蓝色纸条，然后告诉农场值班员，绿色纸条")
        self.assertEqual([call[-1]["content"] for call in self.calls], ["蓝色纸条", "绿色纸条"])

    def test_one_generation_failure_preserves_both_deliveries(self):
        def sometimes_fails(messages):
            if "雪莉" in messages[0]["content"]:
                raise RuntimeError("模拟推理中断")
            return "已收到"

        self.game.respond = sometimes_fails
        result = self.game.turn(COMMAND)
        self.assertIsNone(result["雪莉"])
        self.assertEqual(result["农场值班员"], "已收到")
        self.assertEqual(len([e for e in self.events() if e["event"] == "delivered"]), 2)
        self.assertTrue(any(e["event"] == "model_error" and e["resident"] == "雪莉" for e in self.events()))

    def test_same_recipient_gets_one_response_to_both_letters(self):
        self.game.turn("给雪莉：先等一下；给雪莉：请明天来")
        self.assertEqual(len(self.calls), 1)
        contents = [m["content"] for m in self.calls[0]]
        self.assertIn("先等一下", contents)
        self.assertIn("请明天来", contents)


if __name__ == "__main__":
    unittest.main()
