import io
import json
import unittest

from bunker.simulation.checkpoint import restore, restore_data, snapshot
from bunker.simulation.game import Game
from bunker.simulation.term import THREE
from tests.simulation.test_night import ARCHIVE, model


class PersonalNightTests(unittest.TestCase):
    def test_residents_choose_own_time_and_recipient_and_request_can_be_cancelled(self):
        def choose(messages):
            view = json.loads(messages[-1]["content"])
            opts = view["可选行动"]
            who = messages[0]["content"].split("，")[0][2:]
            if "等交接完再办" in opts:
                return {"阿岚":"就近找空档", "雪莉":"等交接完再办", "顾言":"夜里再核实"}.get(who,"暂不联系")
            if "暂不联系" in opts:
                return {"阿岚":"私询陈冬","雪莉":"写信请市长核实"}.get(who,"暂不联系")
            return model(messages)

        tape = io.StringIO()
        game = Game(choose,tape)
        restore(game, ARCHIVE)
        game.decision_seed = None
        game.turn(THREE)
        while not game.night.done:
            game.wait()
        rows = [json.loads(line) for line in tape.getvalue().splitlines()]
        plans = [r for r in rows if r["event"] == "night_plan"]
        self.assertEqual(len(plans),len(game.term.crew))
        self.assertGreater(len({r["due"] for r in plans if r["due"] is not None}),1)
        asks = [r for r in rows if r.get("source") == "夜班核实"]
        self.assertEqual([(r["sender"],r["recipient"]) for r in asks], [("阿岚","陈冬"),("雪莉","市长")])
        self.assertNotEqual(asks[0]["time"],asks[1]["time"])
        self.assertNotEqual(asks[0]["text"],asks[1]["text"])
        self.assertIn("原约定",asks[1]["text"])
        self.assertNotIn("陈冬",asks[1]["text"])

    def test_hearsay_from_requester_is_not_new_confirmation_and_survives_resume(self):
        def choose(messages):
            opts = json.loads(messages[-1]["content"])["可选行动"]
            if "等交接完再办" in opts:
                return "就近找空档" if "你是雪莉，" in messages[0]["content"] else "暂不联系"
            if "私询晚班领班" in opts:
                return "私询晚班领班"
            if "写信请市长核实" in opts:
                return "写信请市长核实"
            return model(messages)

        g = Game(choose,io.StringIO())
        restore(g,ARCHIVE)
        g.decision_seed = None
        g.turn(THREE)
        while not g.night.waiting:
            self.assertFalse(g.night.done)
            g.wait()
        g.wait()
        b = Game(choose,io.StringIO())
        restore_data(b,snapshot(g))
        while not b.night.done:
            b.wait()
        message, = [r["text"] for r in map(json.loads,b.log.getvalue().splitlines()) if r.get("source") == "夜班核实"]
        self.assertIn("晚班领班",message)
        self.assertIn("没有独立来源",message)

    def test_no_night_appointments_before_planning(self):
        g = Game(model,io.StringIO())
        restore(g,ARCHIVE)
        g.decision_seed = None
        g.turn(THREE)
        while not g.term.closed:
            g.wait()
        saved = snapshot(g)
        saved["night"]["appointments"]["雪莉"] = g.minutes + 1
        with self.assertRaises(ValueError):
            restore_data(g, saved)

    def test_an_old_save_before_evening_adopts_the_new_routine(self):
        from dataclasses import asdict
        from bunker.simulation.night import Night
        from bunker.simulation.personal_night import PersonalNight

        g = Game(model,io.StringIO())
        restore(g,ARCHIVE)
        g.decision_seed = None
        g.turn(THREE)
        while not g.term.closed:
            g.wait()
        saved = snapshot(g)
        saved["night"] = asdict(Night(prepare_at=g.night.prepare_at))
        restore_data(g,saved)
        self.assertIsInstance(g.night, PersonalNight)

    def test_reply_only_identifies_the_source_that_was_disclosed_to_the_resident(self):
        g = Game(model, io.StringIO())
        chain = ["雪莉", "季师傅", "阿岚", "陈冬"]
        text = g.night.reply_text(g, "陈冬", "雪莉", chain)
        self.assertIn("阿岚", text)
        self.assertNotIn("经你转述", text)

    def test_same_agent_can_change_contact_when_only_personal_trust_changes(self):
        def choose(messages):
            opts = json.loads(messages[-1]["content"])["可选行动"]
            return next((s for s in opts if s.startswith("私询")),opts[-1])

        recipients = []
        for prefer in ("雪莉","陈冬"):
            tape = io.StringIO()
            g = Game(choose,tape)
            restore(g,ARCHIVE)
            g.decision_seed = None
            g.turn(THREE)
            while not g.term.closed:
                g.wait()
            g.world.people["阿岚"].trust[prefer] = 95
            g.night.appointments["阿岚"] = g.minutes
            g.night.act(g,["阿岚"])
            delivery = json.loads(tape.getvalue().splitlines()[-1])
            recipients.append(delivery["recipient"])
        self.assertEqual(recipients,["雪莉","陈冬"])
