import io
import json
import unittest

from bunker.cli import Game


class DecodingTests(unittest.TestCase):
    def test_paired_decisions_use_same_draw_per_actor_and_game_time(self):
        class Model:
            def __call__(self, messages):
                return "常规回信。"

            def sample_action(self, messages, seed):
                draws.append(seed)
                return "告诉市长"

        draws = []
        game = Game(Model(), io.StringIO(), decision_seed=18)
        game.reader_action("原文")
        game.world.people["晚班领班"].trust["雪莉"] = 2
        game.reader_action("原文")
        self.assertEqual(draws[0], draws[1])
        game.wait()
        game.reader_action("原文")
        self.assertNotEqual(draws[0], draws[2])
        logged = [json.loads(line) for line in game.log.getvalue().splitlines()]
        self.assertEqual([e["seed"] for e in logged if e["event"] == "resident_decision"], draws)
        self.assertTrue(all(m["from"] == "晚班领班" for m in game.mayor_mail[-3:]))

    def test_presentation_markup_is_removed_without_extracting_a_guess(self):
        outputs = iter(("**分享读数**", "分享读数或者保留读数", "选择：私下回信，然后告诉市长"))
        game = Game(lambda _: next(outputs), io.StringIO())
        messages = [{"role": "user", "content": '{"可选行动":["分享读数","保留读数"]}'}]
        self.assertEqual(game.choose_action("雪莉", "核对", messages, ["分享读数", "保留读数"], "保留读数"), "分享读数")
        self.assertEqual(game.choose_action("雪莉", "核对", messages, ["分享读数", "保留读数"], "保留读数"), "保留读数")
        self.assertEqual(game.choose_action("晚班领班", "来信", messages, ["私下回信", "告诉市长", "先不回"], "先不回"), "先不回")

    def test_invalid_model_text_uses_the_declared_legal_fallback(self):
        import io, json
        from bunker.simulation.game import Game
        from bunker.tools.audit import verify

        game = Game(lambda _: "我替所有人决定", io.StringIO())
        options = ["分享读数", "保留读数"]
        messages = [{"role": "user", "content": json.dumps({"可选行动": options}, ensure_ascii=False)}]
        with self.assertRaises(ValueError):
            game.decide("雪莉", "核对", messages, options, "伪造读数")
        game.decide("雪莉", "核对", messages, options, "保留读数")
        events = list(map(json.loads, game.log.getvalue().splitlines()))
        decision = events[-1]
        self.assertEqual(decision["fallback_action"], "保留读数")
        decision["action"] = "分享读数"
        self.assertTrue(verify(events).errors)

    def test_exact_legal_action_inside_chinese_formatting_can_execute(self):
        from bunker.agents.inference import action_text

        self.assertEqual(action_text(" **【分享读数。】** "), "分享读数")
        for raw in ("【分享读数】或者【保留读数】", "【分享读数】\n改为保留读数", "【共享读数】"):
            self.assertNotIn(action_text(raw), ("分享读数", "保留读数"))

    def test_pre_format_version_log_keeps_its_original_fallback_on_replay(self):
        from bunker.paths import ROOT
        from bunker.simulation.checkpoint import restore_data, snapshot
        from bunker.tools.reenact import reenact
        from bunker.tools.audit import verify

        class Bracketed:
            def __call__(self, _):
                return "【告诉市长】"

            def sample_action(self, messages, seed):
                return self(messages)

        for version, expected, fallback in [(1, "先不回", True), (2, "告诉市长", False)]:
            tape = io.StringIO()
            game = Game(Bracketed(), tape, action_format=version)
            path = ROOT / "examples" / "领班来信" / "上报.jsonl"
            with path.open() as source:
                seed_game, _ = reenact([json.loads(line) for line in source], until_minute=8)
            restore_data(game, snapshot(seed_game))
            game.record_start("固定响应", "固定", resumed_from=path)
            game.wait()
            records = [json.loads(line) for line in tape.getvalue().splitlines()]
            if version == 1:
                records[0].pop("action_format", None)
            decision = next(e for e in records if e["event"] == "resident_decision")
            self.assertEqual((decision["action"], decision["fallback"]), (expected, fallback))
            self.assertFalse(verify(records).errors)
            replayed, _ = reenact(records)
            self.assertEqual(replayed.world.report_status, game.world.report_status)
