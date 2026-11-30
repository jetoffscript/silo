import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from bunker.simulation.checkpoint import restore, save
from bunker.simulation.game import Game
from bunker.simulation.world import ARCHIVIST, SHIRLEY, WORKER
from bunker.simulation.dispatch import END


class CouncilTests(unittest.TestCase):
    def setup_desk(self, votes):
        tape = io.StringIO()
        self.views = {}

        def model(messages):
            who = next(n for n in votes if n in messages[0]["content"])
            self.views[who] = json.loads(messages[-1]["content"])
            return votes[who]

        game = Game(model, tape)
        game.minutes = END
        game.dispatch.opened = game.dispatch.closed = True
        game.dispatch.assigned = game.dispatch.attended = [WORKER, ARCHIVIST]
        game.report_to_mayor(ARCHIVIST, "08:10 结单。已核对 2/3 项。", source="三层检修签收簿")
        game.world.private_message(SHIRLEY, WORKER, "仅他们两人知道的灰手套", "个人私信")
        self.tape = tape
        return game

    def test_signed_agreement_requires_every_individual_and_no_private_vote_leaks(self):
        game = self.setup_desk({SHIRLEY: "同意联班", WORKER: "同意联班", ARCHIVIST: "同意联班"})
        command = "议事：附检修结单"
        game.preview(command)
        self.assertFalse(self.views)
        game.turn(command)
        self.assertEqual(len(self.views), 3)
        for name, view in self.views.items():
            self.assertIn("已核对 2/3 项", str(view))
            self.assertNotIn("投票回执", str(view))
        self.assertNotIn("灰手套", str(self.views[ARCHIVIST]))
        self.assertIn("三层同意联班", game.mayor_mail[-1]["text"])
        minute = game.minutes
        with self.assertRaises(ValueError):
            game.turn(command)
        self.assertEqual(game.minutes, minute)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "save.json"
            save(game, path)
            restored = Game(None, io.StringIO())
            restore(restored, path)
        self.assertEqual(restored.council, game.council)

    def test_hearing_request_reaches_mayor_without_disclosing_private_conversations(self):
        game = self.setup_desk({SHIRLEY: "要求协调", WORKER: "同意联班", ARCHIVIST: "维持分班"})
        game.turn("议事：仅发邀请")
        self.assertNotIn("已核对 2/3 项", str(self.views[SHIRLEY]))
        self.assertIn("机械部要求协调", game.mayor_mail[-1]["text"])
        self.assertNotIn("灰手套", game.mayor_mail[-1]["text"])
        self.assertEqual(game.council.votes[ARCHIVIST], "维持分班")
        self.assertTrue(all("机械部要求协调" in game.world.people[n].observations[-1] for n in self.views))

    def test_early_invitation_and_invalid_ballot_cannot_commit_other_departments(self):
        game = self.setup_desk({SHIRLEY: "大家全票通过", WORKER: "同意联班", ARCHIVIST: "同意联班"})
        game.dispatch.closed = False
        with self.assertRaises(ValueError):
            game.turn("议事：仅发邀请")
        self.assertFalse(self.views)
        game.dispatch.closed = True
        game.turn("议事：仅发邀请")
        self.assertEqual(game.council.votes[SHIRLEY], "维持分班")
        self.assertIn("维持分班", game.mayor_mail[-1]["text"])

    def test_petitioner_may_propose_a_trial_and_peers_must_sign_it_independently(self):
        game = self.setup_desk({SHIRLEY: "要求协调", WORKER: "同意联班", ARCHIVIST: "维持分班"})
        game.turn("议事：仅发邀请")
        self.assertEqual(game.council.orders(game.dispatch), ["协调：机械部"])
        with self.assertRaises(ValueError):
            game.turn("协调：农场")
        choices = iter(["提出一班试行", "同意试行", "维持分班"])
        game.respond = lambda _: next(choices)
        game.turn("协调：机械部")
        self.assertEqual(game.council.pilot_signers, [SHIRLEY])
        self.assertIn("试行一班", game.mayor_mail[-1]["text"])
        records = list(map(json.loads, self.tape.getvalue().splitlines()))
        offers = [e for e in records if e.get("source") == "联班修订案" and e["event"] == "resident_message"]
        self.assertEqual(
            {(e["sender"], e["recipient"]) for e in offers}, {(SHIRLEY, WORKER), (SHIRLEY, ARCHIVIST)}
        )
        with TemporaryDirectory() as folder:
            path = Path(folder) / "待签.json"
            save(game, path)
            branch = Game(game.respond, io.StringIO())
            restore(branch, path)
        branch.wait()
        self.assertEqual(branch.council.pilot_signers, [SHIRLEY, WORKER])
        self.assertIn("机械部、农场试行一班", branch.mayor_mail[-1]["text"])
        self.assertIn("IT部维持分班", branch.mayor_mail[-1]["text"])
        self.assertEqual(branch.council.votes[ARCHIVIST], "维持分班")
        self.assertFalse(branch.council.orders(branch.dispatch))
        with self.assertRaises(ValueError):
            branch.turn("协调：机械部")

    def test_receiving_a_hearing_does_not_force_a_proposal(self):
        game = self.setup_desk({SHIRLEY: "要求协调", WORKER: "要求协调", ARCHIVIST: "同意联班"})
        game.turn("议事：附检修结单")
        game.respond = lambda _: "维持原意见"
        game.turn("协调：农场")
        game.wait()
        self.assertEqual(game.council.pilot_signers, [])
        self.assertFalse(game.council.orders(game.dispatch))
        self.assertIn("维持原意见", game.mayor_mail[-1]["text"])

    def test_each_closed_ballot_links_to_the_shared_public_minutes(self):
        from bunker.tools.replay import decision_trace
        game = self.setup_desk({SHIRLEY:"要求协调", WORKER:"同意联班", ARCHIVIST:"维持分班"})
        game.turn("议事：仅发邀请")
        rows = list(map(json.loads, self.tape.getvalue().splitlines()))
        decision = next(r for r in rows if r.get("occasion")=="三层议事" and r["resident"]==WORKER)
        ledger = next(r for r in rows if r.get("source")=="具名议事纪要")
        self.assertIn(decision["seq"],ledger["decision_seqs"])
        self.assertIn("具名",str(ledger["source"]))
        self.assertIn("档案值班员 → 市长","\n".join(decision_trace(rows,decision["seq"])))
