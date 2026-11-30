import io
import json
import unittest

from bunker.simulation.checkpoint import restore_data, snapshot
from bunker.simulation.game import Game
from tests.simulation.test_desk_shift import before_handover


class TicketWatchTests(unittest.TestCase):
    def test_local_request_return_claim_start_finish_survives_resume(self):
        def choose(name, options):
            wanted = {
                "雪莉": ["交单后留下接班", "续办自己的班", "请阿岚补位", "动手核对", "签字结单"],
                "阿岚": ["交单后回原岗", "回台补位", "接阿岚的单", "动手核对", "签字结单"],
            }
            return next((a for a in wanted.get(name, []) if a in options), options[-1])

        game = before_handover(choose)
        for _ in range(3):
            game.wait()
        initial_model = game.respond

        def after_mail(messages):
            view = json.loads(messages[-1]["content"])
            if messages[0]["content"].startswith("你是阿岚，") and "回台补位" in view["可选行动"]:
                return "回台补位" if "雪莉此前来信" in view["工作"] else "稍后再看"
            return initial_model(messages)

        game.respond = after_mail
        for _ in range(12):
            resumed = Game(game.respond, io.StringIO())
            restore_data(resumed, snapshot(game))
            game.wait()
            resumed.wait()
            self.assertEqual(snapshot(game), snapshot(resumed))
        self.assertEqual(game.ticket_watch.finished, {"阿岚":"阿岚", "雪莉":"雪莉"})
        self.assertIn("办结", game.mayor_mail[-1]["text"])

        events = list(map(json.loads, game.log.getvalue().splitlines()))
        reminder, = [r for r in events if r.get("source") == "交接台催办"]
        back, = [r for r in events if r["event"] == "ticket_action" and r["action"] == "回台补位"]
        self.assertLess(reminder["time"], back["time"])
        self.assertEqual(reminder["recipient"], back["resident"])
        self.assertFalse(any(m["text"] == reminder["text"] for m in game.mayor_mail))
        damaged = snapshot(game)
        damaged["ticket_watch"]["reminders"][0]["to"] = "林禾"
        with self.assertRaises(ValueError):
            restore_data(resumed, damaged)
        self.assertEqual(game.ticket_watch.remaining(game), 12)

    def test_unclaimed_slips_remain_live_at_the_next_deadline(self):
        def choose(name, options):
            if "交单后回原岗" in options:
                return "交单后回原岗"
            return options[-1]
        game = before_handover(choose)
        for _ in range(15):
            game.wait()
        self.assertEqual(game.ticket_watch.remaining(game), 12)
        self.assertFalse(game.ticket_watch.finished)
        self.assertFalse(game.ticket_watch.reminders)
        self.assertTrue(all(s == "待领" for s in game.ticket_watch.ledger(game.desk_shift).values()))
        game.wait()
        self.assertEqual(game.ticket_watch.remaining(game), 11)
