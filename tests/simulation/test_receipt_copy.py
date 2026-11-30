import unittest
from types import SimpleNamespace
from bunker.simulation.receipt_copy import ReceiptFollowup, READ
from bunker.simulation.night import DESK


class ReceiptTest(unittest.TestCase):
    def test_only_visitor_who_chooses_read_sees_text(self):
        state = ReceiptFollowup(copy=True)
        people = {
            n: SimpleNamespace(location=p, observations=[])
            for n, p in [("甲", DESK), ("乙", "水渠"), ("丙", DESK)]
        }
        game = SimpleNamespace(
            world=SimpleNamespace(people=people),
            minutes=11,
            pump=SimpleNamespace(
                kit=SimpleNamespace(due=10, signed=False, material="器材", receipt=lambda g: "缺签原文"),
                occupied=lambda n: False,
            ),
            emit=lambda *a, **k: None,
            revision=SimpleNamespace(roll_at=lambda g: 730),
            term=SimpleNamespace(crew=[]),
        )
        state.choose = lambda g, n, task, opts: READ if n == "甲" else opts[-1]
        state.step(game)
        self.assertEqual(state.readers, ["甲"])
        self.assertFalse(people["乙"].observations or people["丙"].observations)

    def test_knowing_offsite_worker_can_travel_without_signing_remotely(self):
        import io
        from bunker.simulation.game import Game
        from bunker.simulation.kit_desk import KitSlip
        from bunker.simulation.receipt_copy import RETURN, WORK, PASS

        game = Game(lambda _: PASS, io.StringIO())
        state = game.receipt
        game.pump.kit = KitSlip(0)
        game.minutes = 900
        game.revision.roll_at = lambda g: 800
        state.heard["季师傅"] = "陈冬"
        game.world.people["季师傅"].location = game.pump.spec.site
        state.choose = lambda g, n, t, options: next((a for a in (RETURN, WORK) if a in options), PASS)
        state.step(game)
        self.assertTrue(state.busy("季师傅"))
        self.assertFalse(state.worker)
        for _ in range(6):
            game.minutes += 1
            state.step(game)
        self.assertTrue(state.signed)
        self.assertEqual(state.worker, "季师傅")
