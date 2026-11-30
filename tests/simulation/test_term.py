import io
import json
import unittest

from bunker.simulation.checkpoint import snapshot, restore_data
from bunker.simulation.game import Game
from bunker.simulation.world import SHIRLEY, WORKER, ARCHIVIST


class TermTests(unittest.TestCase):
    def test_twenty_four_independent_mailboxes(self):
        game = Game(lambda _: "收到。", io.StringIO())
        self.assertEqual(len(game.world.people), 24)
        game.turn("给阿岚：只给你的晚班记录。")
        self.assertIn("只给你的晚班记录", str(game.history["阿岚"]))
        self.assertNotIn("只给你的晚班记录", str(game.history[SHIRLEY]))

    def test_signatures_and_attendance_are_independent_and_restore_mid_shift(self):
        from bunker.simulation.term import ONE, THREE

        log = io.StringIO()

        def model(messages):
            view = json.loads(messages[-1]["content"])
            options = view["可选行动"]
            if "到联班岗位" in options:
                return "留在原岗" if "你是雪莉，" in messages[0]["content"] else "到联班岗位"
            return options[0]

        g = Game(model, log)
        with self.assertRaises(ValueError):
            g.turn(THREE)
        g.dispatch.closed = g.dispatch.opened = True
        g.council.order = "议事：附检修结单"
        g.council.votes = {n: "要求协调" for n in (SHIRLEY, WORKER, ARCHIVIST)}
        g.council.petitioner = SHIRLEY
        g.council.proposal = "已结案"
        g.council.pilot_signers = [SHIRLEY, WORKER, ARCHIVIST]
        self.assertIn(ONE, g.suggest_options())
        g.turn(THREE)
        branch = Game(model, io.StringIO())
        restore_data(branch, snapshot(g))
        while not g.term.closed:
            g.wait()
            branch.wait()
        self.assertEqual(snapshot(g), snapshot(branch))
        self.assertIn(SHIRLEY, g.term.signed)
        self.assertNotIn(SHIRLEY, g.term.arrived)
        self.assertEqual(len(g.term.crew), 7)
        records = list(map(json.loads, log.getvalue().splitlines()))
        self.assertTrue(any(r.get("source") == "排班期限转述" for r in records))
        self.assertEqual(g.mayor_mail[-1]["kind"], "world_report")
        with self.assertRaises(ValueError):
            g.turn(ONE)

    def test_an_uninformed_worker_can_ask_and_only_receive_an_answer_if_replied_to(self):
        from bunker.simulation.term import ONE, Term

        def model(messages):
            options = json.loads(messages[-1]["content"])["可选行动"]
            if "暂不传话" in options:
                return "暂不传话"
            if "私下询问雪莉" in options and "你是阿岚，" in messages[0]["content"]:
                return "私下询问雪莉"
            if "答复原约定" in options:
                return "答复原约定"
            return options[-1]

        g = Game(model, io.StringIO())
        g.council.proposal = "已结案"
        g.council.pilot_signers = [SHIRLEY, WORKER]
        g.term.issue(g, ONE)
        g.wait()
        self.assertNotIn("阿岚", g.term.sources)
        self.assertEqual(g.term.requests, {"阿岚": "雪莉"})
        g.wait()
        self.assertEqual(g.term.sources["阿岚"], ["雪莉", "阿岚"])
        self.assertNotIn("季师傅", g.term.sources)
        self.assertFalse(any("阿岚" in m["text"] for m in g.mayor_mail))

    def test_new_resident_does_not_share_mutable_trust_with_another_game(self):
        first = Game(None, io.StringIO())
        second = Game(None, io.StringIO())
        before = second.world.people["阿岚"].trust["雪莉"]
        first.world.change("阿岚", "亲自核实", trust_target="雪莉", trust_delta=-8)
        self.assertEqual(second.world.people["阿岚"].trust["雪莉"], before)

    def test_any_crew_member_can_file_even_on_the_original_term_without_claiming_other_peoples_evidence(self):
        from bunker.simulation.term import ONE, REVIEW
        for volunteer in ("阿岚", WORKER):
            def model(messages):
                choices = json.loads(messages[-1]["content"])["可选行动"]
                if REVIEW in choices and f"你是{volunteer}，" in messages[0]["content"]:
                    return REVIEW
                return choices[-1]
            tape = io.StringIO()
            game = Game(model, tape)
            game.council.proposal = "已结案"
            game.council.pilot_signers = [SHIRLEY, WORKER]
            game.turn(ONE)
            for _ in range(3):
                game.wait()
            events = list(map(json.loads, tape.getvalue().splitlines()))
            objection, = [e for e in events if e.get("source") == "排班期限异议"]
            self.assertEqual((objection["sender"], objection["recipient"]), (volunteer, "市长"))
            if volunteer == "阿岚":
                self.assertNotIn("我参加协调", objection["text"])
                self.assertNotIn("我听", objection["text"])
