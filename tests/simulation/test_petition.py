import io
import json
import unittest
from pathlib import Path
from bunker.paths import ROOT
from tempfile import TemporaryDirectory

from bunker.simulation.checkpoint import restore, save
from bunker.simulation.game import Game
from bunker.simulation.dispatch import END
from bunker.simulation.world import ARCHIVIST, SHIRLEY, WORKER

WINDOW = "议事：留两分钟收联名意见"


class PetitionTests(unittest.TestCase):
    def office(self, choices):
        self.log=io.StringIO()
        outputs=iter(choices)
        game=Game(lambda messages:next(outputs), self.log)
        game.minutes=END+1
        game.dispatch.opened=game.dispatch.closed=True
        game.council.order="议事：仅发邀请"
        game.council.votes={SHIRLEY:"要求协调",WORKER:"维持分班",ARCHIVIST:"同意联班"}
        game.record_start("规则验收","固定",resumed_from="议事结束")
        return game

    def test_petition_needs_two_actual_signers_and_survives_an_overnight_save(self):
        game=self.office(["私下征询农场","签署联名意见"])
        game.turn(WINDOW)
        self.assertTrue(game.petition.asked)
        self.assertFalse(any(m["to"]=="市长" and "联名意见书" in m["text"] for m in game.mayor_mail))
        with TemporaryDirectory() as folder:
            path=Path(folder)/"正在等回信.json"
            save(game,path)
            restored=Game(game.respond,io.StringIO())
            restore(restored,path)
        restored.wait()
        self.assertTrue(restored.petition.filed)
        self.assertIn("机械部雪莉、农场值班员",restored.mayor_mail[-1]["text"])
        self.assertTrue(any("已署名递交" in n for n in restored.world.people[SHIRLEY].observations))
        self.assertNotIn(WINDOW,restored.pending_orders())
        self.assertIn("协调：机械部",restored.pending_orders())

    def test_declining_and_not_asking_are_identical_to_the_mayor_before_and_after_deadline(self):
        snapshots=[]
        for path in (["继续值班"],["私下征询农场","婉拒联名"]):
            game=self.office(path)
            game.turn(WINDOW)
            before=(game.mayor_mail.copy(),game.pending_orders())
            with self.assertRaises(ValueError):
                game.turn("协调：机械部")
            game.wait()
            snapshots.append((before,game.mayor_mail.copy()))
            self.assertIn("未收到具名意见书",game.mayor_mail[-1]["text"])
        self.assertEqual(*snapshots)

    def test_window_requires_a_public_petition_and_the_mayor_cannot_sign_for_the_farm(self):
        game=self.office(["私下征询农场","两个人都签了"])
        game.council.votes[SHIRLEY]="维持分班"
        with self.assertRaises(ValueError):
            game.turn(WINDOW)
        game.council.votes[SHIRLEY]="要求协调"
        game.turn(WINDOW)
        game.wait()
        self.assertFalse(game.petition.filed)
        self.assertIn("未收到具名意见书",game.mayor_mail[-1]["text"])

    def test_audit_catches_a_filed_form_when_the_original_inquiry_was_misdirected(self):
        from bunker.tools.audit import verify
        game=self.office(["私下征询农场","签署联名意见"])
        game.turn(WINDOW)
        game.wait()
        rows=list(map(json.loads,self.log.getvalue().splitlines()))
        self.assertFalse(verify(rows).errors)
        request=next(r for r in rows if r.get("source")=="联名征询")
        request["recipient"]=ARCHIVIST
        self.assertTrue(verify(rows).errors)

    def test_restore_cannot_create_a_missing_invitation_or_sign_for_shirley(self):
        from bunker.simulation.checkpoint import restore_data,snapshot
        game=self.office(["继续值班"])
        game.turn(WINDOW)
        data=snapshot(game)
        data["petition"]["asked"]=True
        with self.assertRaises(ValueError):
            restore_data(Game(lambda _: "签署联名意见",io.StringIO()),data)

    def test_wrong_private_recipient_false_deadline_and_fabricated_empty_receipt_fail_audit(self):
        from bunker.tools.audit import verify
        from bunker.tools.replay import read_events
        from copy import deepcopy
        p=ROOT/"examples"/"两日交班"/"联名婉拒只回雪莉.jsonl"
        with p.open() as source:
            tape=list(read_events(source))
        self.assertFalse(verify(tape).errors)
        for kind,source,key,value in (("resident_message","联名回执","recipient","市长"),
                                      ("world_report","联名窗口登记簿","text","农场婉拒了雪莉。"),
                                      ("petition_opened",None,"deadline","第 2 天 22:22")):
            rows=deepcopy(tape)
            target=next(r for r in rows if r["event"]==kind and (source is None or r.get("source")==source))
            target[key]=value
            self.assertTrue(verify(rows).errors,key)
