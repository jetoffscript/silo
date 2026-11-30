import io
import json
import unittest
from bunker.paths import ROOT

from bunker.simulation.checkpoint import restore, restore_data, snapshot
from bunker.simulation.game import Game
from bunker.simulation.term import THREE

ARCHIVE = ROOT / "examples/市长夜班答复/农场首封核实信.save.json"


class NightReplyTests(unittest.TestCase):
    def branch(self, forward, body):
        def choose(messages):
            view = json.loads(messages[-1]["content"])
            options = view["可选行动"]
            if "自己留存" in options:
                if forward and "你是农场值班员，" in messages[0]["content"]:
                    return "转告林禾"
                return "自己留存"
            return options[0]
        g = Game(choose, io.StringIO())
        restore(g, ARCHIVE)
        g.decision_seed = None
        g.turn("给农场值班员：" + body)
        return g

    def test_only_delivered_words_can_enter_someone_elses_roll_call(self):
        for body in ("按原约定只试行一班。","继续联班三班。"):
            for forward in (True, False):
                with self.subTest(body=body,forward=forward):
                    g = self.branch(forward, body)
                    b = Game(g.respond, io.StringIO())
                    restore_data(b,snapshot(g))
                    while not g.night.done:
                        g.wait()
                        b.wait()
                    self.assertEqual(snapshot(g),snapshot(b))
                    self.assertEqual(g.term.command, THREE)
                    rows=list(map(json.loads,g.log.getvalue().splitlines()))
                    sent=[(r["sender"],r["recipient"]) for r in rows if r.get("source")=="市长排班答复转述"]
                    self.assertEqual(sent,[("农场值班员","林禾")] if forward else [])
                    views=[r for r in rows if r['event']=='action_input' and "第二班点名" in r['messages'][0]['content']]
                    holders={r['resident'] for r in views if body in json.loads(r['messages'][-1]['content'])['工作']}
                    self.assertEqual(holders,{"农场值班员","林禾"} if forward else {"农场值班员"})

    def test_inquiry_distinguishes_a_changed_term_from_a_confirmed_order(self):
        changed = self.branch(False,"按原约定只试一班。")
        kept = self.branch(False,"继续三班。")
        self.assertIn("与书面排班单的期限不同",changed.night.attendance_evidence(changed,"农场值班员"))
        self.assertIn("与书面排班单的期限一致",kept.night.attendance_evidence(kept,"农场值班员"))
        self.assertIn("改签",changed.night.letter(changed,"农场值班员",True))
        self.assertNotIn("改签",kept.night.letter(kept,"农场值班员",True))

    def test_conditional_question_does_not_create_a_binding_answer(self):
        g = self.branch(False,"如果继续三班，你愿意吗？")
        self.assertEqual(g.night.answers,{})

    def test_restore_rejects_knowledge_without_delivery(self):
        g = self.branch(False,"继续三班。")
        saved = snapshot(g)
        saved["night"]["answers"]["顾言"] = {**saved["night"]["answers"]["农场值班员"],"via":"雪莉"}
        with self.assertRaises(ValueError):
            restore_data(g,saved)
