import io
import json
import unittest

from bunker.cli import Game


class MemoryTests(unittest.TestCase):
    def test_long_history_retrieves_the_residents_old_evidence_within_budget(self):
        log = io.StringIO()
        game = Game(lambda _: "收到。", log)
        sh = game.world.people["雪莉"]
        sh.observations.append("晚班领班来信：那份抄件随蓝钥匙送来。")
        for n in range(150):
            sh.observations.append(f"我记录了今日蒸汽巡检第{n}项。" * 3)
        game.world.people["农场值班员"].observations.append("没有寄出的机密。")
        game.turn("给雪莉：蓝钥匙是跟什么一起送来的？")
        events = list(map(json.loads, log.getvalue().splitlines()))
        prompt = str(next(e["messages"] for e in events if e["event"] == "model_input"))
        self.assertIn("那份抄件随蓝钥匙送来", prompt)
        self.assertIn("第149项", prompt)
        self.assertNotIn("没有寄出的机密", prompt)
        self.assertLess(len(prompt), 3000)
        self.assertEqual(len(sh.observations), 151)

    def test_large_letters_are_preserved_in_mail_and_bounded_for_inference(self):
        log = io.StringIO()
        game = Game(lambda _: "收到。", log)
        raw = "第一行" + "雨" * 18000 + "最后一行"
        game.turn("给雪莉：" + raw)
        events = list(map(json.loads, log.getvalue().splitlines()))
        prompt = str(next(e["messages"] for e in events if e["event"] == "model_input"))
        self.assertLess(len(prompt), 7000)
        self.assertIn("第一行", prompt)
        self.assertIn("最后一行", prompt)
        self.assertTrue(any(m["text"] == raw for m in game.mayor_mail))
