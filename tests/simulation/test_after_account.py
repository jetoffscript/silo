import io
import json
import unittest
from bunker.paths import ROOT

from bunker.simulation.checkpoint import restore_data, snapshot
from bunker.simulation.game import Game
from bunker.simulation.night import DESK
from bunker.tools.reenact import reenact
from bunker.simulation.ticket_watch import CLOSE, LEAVE, WAIT
from bunker.simulation.world import ROSTER


def at_account(label, respond):
    path = ROOT / "examples" / "交接动作识别" / (label + ".jsonl")
    with path.open() as f:
        prior, _ = reenact(list(map(json.loads, f)))
    game = Game(respond, io.StringIO())
    restore_data(game, snapshot(prior))
    game.decision_seed = None
    return game


class AfterAccountTests(unittest.TestCase):
    def test_clear_desk_can_wait_or_leave_then_act_at_home(self):
        def respond(messages):
            view = json.loads(messages[-1]["content"])
            if messages[0]["content"].startswith("你是雪莉，"):
                for label in (LEAVE, "登记本岗工作"):
                    if label in view["可选行动"]:
                        return label
            return WAIT

        game = at_account("保留三班", respond)
        game.wait()
        self.assertEqual(game.world.people["雪莉"].location, ROSTER["雪莉"]["地点"])
        self.assertNotIn("雪莉", game.ticket_watch.home_work)
        self.assertEqual(game.world.people["季师傅"].location, DESK)
        for _ in range(11):
            resumed = Game(respond, io.StringIO())
            restore_data(resumed, snapshot(game))
            game.wait()
            resumed.wait()
            self.assertEqual(snapshot(game), snapshot(resumed))
        self.assertEqual(set(game.ticket_watch.home_work), {"雪莉"})
        self.assertIn("雪莉", game.mayor_mail[-1]["text"])
        self.assertEqual(game.clock(), "第 3 天 08:27")

    def test_closing_last_ticket_does_not_cancel_next_residents_turn(self):
        def respond(messages):
            options = json.loads(messages[-1]["content"])["可选行动"]
            return next((a for a in (CLOSE, LEAVE) if a in options), WAIT)
        game = at_account("更正一班", respond)
        for _ in range(3):
            game.wait()
        self.assertEqual(len(game.ticket_watch.finished), 6)
        self.assertFalse(any(game.world.people[n].location == DESK for n in game.term.crew))

    def test_home_choices_preserve_voluntary_return_and_same_minute_delivery(self):
        game = at_account("更正一班", lambda _: WAIT)
        game.wait()
        w = game.ticket_watch
        w.reminders.clear()
        name = "顾言"
        self.assertIn("回台补位", w.menu(game, name)[1])
        w.home_work[name] = game.minutes
        self.assertIsNone(w.menu(game, name))
        w.reminders.append({"from":"雪莉","to":name,"text":"请来补位。","minute":game.minutes})
        self.assertIn("回台补位", w.menu(game,name)[1])

    def test_next_window_keeps_an_unread_late_reminder(self):
        game = at_account("保留三班", lambda _: WAIT)
        watch = game.ticket_watch
        game.minutes += 12
        watch.elapsed += 12
        for name in game.term.crew:
            game.world.people[name].location = ROSTER[name]["地点"]
            watch.home_work[name] = game.minutes - 2
        message = {"from":"雪莉","to":"阿岚","text":"请核对。","minute":game.minutes - 1}
        watch.reminders.append(message)
        self.assertEqual(watch.remaining(game), 12)
        game.wait()
        game.wait()
        self.assertIsNone(watch.menu(game,"阿岚"))
