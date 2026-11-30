import io
import json
import unittest

from bunker.cli import Game
from bunker.simulation.world import SHIRLEY, WORKER

WITH_COPY = "联合交班：附上署名问答"
WITHOUT_COPY = "联合交班：先征求签字"


class HandoverTests(unittest.TestCase):
    def run_to(self, game, minutes):
        while game.minutes < minutes:
            game.wait()

    def setup_game(self, picks):
        self.log = io.StringIO()
        choices = iter(picks)

        def respond(messages):
            if "联合交班" in messages[0]["content"] and "可选行动" in messages[-1]["content"]:
                return next(choices)
            return "继续值班"

        game = Game(respond, self.log)
        game.turn("给雪莉：蓝钥匙；给农场值班员：暂缓张贴。")
        self.run_to(game, 15)
        return game

    def events(self, kind):
        return [r for r in map(json.loads, self.log.getvalue().splitlines()) if r["event"] == kind]

    def test_two_signatures_and_actual_arrival_are_required(self):
        game = self.setup_game(["签字", "签字", "赴约", "留岗"])
        self.assertIn(WITH_COPY, game.suggest_options())
        game.turn(WITH_COPY)
        self.run_to(game, 18)
        self.assertEqual(game.handover.signed, [WORKER, SHIRLEY])
        self.assertFalse(game.handover.arrived)
        view = [e for e in self.events("action_input") if e["resident"] == WORKER][-1]
        self.assertNotIn("蓝钥匙", str(view["messages"]))
        self.run_to(game, 25)
        self.assertEqual(game.handover.arrived, [WORKER])
        self.assertIn("分别交班", game.mayor_mail[-1]["text"])
        self.assertIn("机械部留岗", game.mayor_mail[-1]["text"])
        self.assertEqual(len(self.events("handover_closed")), 1)
        self.assertEqual(game.world.people[WORKER].trust[SHIRLEY], 45)
        self.assertNotIn(WORKER, game.world.people[SHIRLEY].trust)
        self.run_to(game, 28)
        self.assertEqual(len(self.events("handover_closed")), 1)

    def test_receiving_copy_unlocks_signature_without_reasking_signed_people(self):
        game = self.setup_game(["要求补件", "要求补件", "签字", "签字", "赴约", "赴约"])
        game.turn(WITHOUT_COPY)
        self.run_to(game, 18)
        self.assertEqual(game.handover.signed, [])
        for e in self.events("action_input")[-2:]:
            view = json.loads(e["messages"][-1]["content"])
            self.assertNotIn("签字", view["可选行动"])
        game.turn(WITH_COPY)
        self.run_to(game, 25)
        self.assertEqual(game.handover.arrived, [WORKER, SHIRLEY])
        self.assertIn("联合交班完成", game.mayor_mail[-1]["text"])
        self.assertEqual(game.world.people[SHIRLEY].trust[WORKER], 58)
        before = game.world.people[SHIRLEY].energy
        game.turn("下一天")
        self.assertEqual(game.world.people[SHIRLEY].energy, min(100, before + 12))
        self.assertEqual(game.world.people[SHIRLEY].trust[WORKER], 58)
        self.assertIn("农场值班员", str(self.events("action_input")[-1]["messages"]))

    def test_city_attachment_is_a_separate_source_from_gate_witnesses(self):
        game = self.setup_game(["签字", "签字"])
        game.turn(WITH_COPY)
        replies = game.turn("给雪莉：你亲眼看到农场门口的公告了吗？")
        self.assertIn("交班单", replies[SHIRLEY])
        self.assertNotIn(SHIRLEY, game.world.seen)

    def test_timeout_closes_an_unanswered_invitation(self):
        game = self.setup_game([])
        self.run_to(game, 26)
        self.assertFalse(game.handover.signed)
        self.assertIn("分别交班", game.mayor_mail[-1]["text"])
        with self.assertRaises(ValueError):
            game.turn(WITH_COPY)

    def test_one_relief_slot_allows_a_new_decision_without_forcing_a_signature(self):
        game = self.setup_game(["暂缓签字","暂缓签字","签字","赴约"])
        game.turn(WITH_COPY)
        self.run_to(game,18)
        self.assertIn("安排替岗：雪莉",game.handover.orders())
        self.assertIn("安排替岗：农场值班员",game.handover.orders())
        before = game.world.people[SHIRLEY].energy
        game.turn("安排替岗：雪莉")
        with self.assertRaises(ValueError):
            game.turn("安排替岗：农场值班员")
        self.assertEqual(game.handover.signed,[SHIRLEY])
        self.run_to(game,25)
        self.assertEqual(game.handover.arrived,[SHIRLEY])
        self.assertEqual(game.world.people[SHIRLEY].energy,before-1)
        self.assertEqual(len(self.events("relief_assigned")),1)

    def test_relief_does_not_grant_access_to_an_unread_document(self):
        game = self.setup_game(["暂缓签字","要求补件","签字"])
        game.turn(WITHOUT_COPY)
        self.run_to(game,18)
        game.turn("安排替岗：农场值班员")
        self.assertFalse(game.handover.signed)
        self.assertIn(WITH_COPY,game.handover.orders())
