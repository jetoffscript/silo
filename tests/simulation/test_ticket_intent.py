import io
import json
import unittest

from bunker.simulation.game import Game
from bunker.simulation.night import DESK
from bunker.simulation.ticket_watch import BEGIN, CLOSE, WAIT


class TicketIntentTests(unittest.TestCase):
    def decide(self, raw, options, active=None, version=None):
        kwargs = {} if version is None else {"action_format": version}
        game = Game(lambda _: raw, io.StringIO(), **kwargs)
        if active is not None:
            game.desk_shift.claims[active] = "季师傅"
        choice, valid, _ = game.decide("季师傅", "交接单跟进", [], options + [WAIT], WAIT)
        return choice, valid

    def test_single_task_and_explicit_claim(self):
        for raw in ("手动核对交接单", "手动核对", "我来核对阿岚的交接单。"):
            with self.subTest(raw=raw):
                self.assertEqual(self.decide(raw, [BEGIN], "阿岚"), (BEGIN, True))
        self.assertEqual(self.decide("签领阿岚的交接单", ["接林禾的单", "接阿岚的单"]), ("接阿岚的单", True))
        self.assertEqual(self.decide("签字办结阿岚的单", [CLOSE], "阿岚"), (CLOSE, True))

    def test_never_choose_a_target_or_stage_from_an_incomplete_instruction(self):
        for raw, options in (("签领排班单", ["接阿岚的单"]), ("签领排班单", ["接阿岚的单","接林禾的单"]),
                             ("签字核对", [BEGIN]), ("动勇了核对", [BEGIN]), ("手动核对交接单", [CLOSE]),
                             ("签领后本人要先核对，再签字结单。", [BEGIN]), ("暂不核对", [BEGIN]),
                             ("手动核对雪莉的交接单", [BEGIN]), ("要核对交接单吗？", [BEGIN]),
                             ("催雪莉办单", ["接雪莉的单"])):
            with self.subTest(raw=raw, options=options):
                self.assertEqual(self.decide(raw, options, "阿岚"), (WAIT, False))
        self.assertEqual(self.decide("手动核对交接单", [BEGIN], "阿岚", version=2), (WAIT, False))

    def test_execution_writes_a_work_record_against_the_claimed_ticket(self):
        game = Game(lambda _: "手动核对交接单", io.StringIO())
        game.world.people["季师傅"].location = DESK
        game.desk_shift.intents["阿岚"] = "交单后回原岗"
        game.desk_shift.claims["阿岚"] = "季师傅"
        game.ticket_watch.act(game, "季师傅", [])
        rows = list(map(json.loads, game.log.getvalue().splitlines()))
        self.assertEqual(game.ticket_watch.started, {"阿岚":"季师傅"})
        effect, = [r for r in rows if r["event"] == "ticket_action"]
        self.assertEqual(effect["owner"], "阿岚")
        self.assertFalse(game.ticket_watch.finished)

    def test_audit_compares_work_object_with_signed_ticket(self):
        from bunker.tools.audit import verify
        tape = io.StringIO()
        game = Game(lambda _: "手动核对交接单", tape)
        game.emit("desk_claim", resident="季师傅", owner="阿岚", action="接阿岚的班")
        game.desk_shift.claims["阿岚"] = "季师傅"
        view = {"可选行动": [BEGIN, WAIT]}
        game.decide("季师傅", "交接单跟进", [{"role":"user","content": json.dumps(view)}], view["可选行动"], WAIT)
        rows = list(map(json.loads, tape.getvalue().splitlines()))
        self.assertFalse(verify(rows).errors)
        rows[-1].update(raw="手动核对雪莉的交接单", active_ticket="雪莉")
        self.assertTrue(verify(rows).errors)
