import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from bunker.cli import Game, play
from bunker.simulation.world import NOTICE, READER, SHIRLEY


class ShiftTests(unittest.TestCase):
    def start_game(self, order, decisions):
        self.log = io.StringIO()
        choices = iter(decisions)

        def respond(messages):
            if "可选行动" in messages[-1]["content"]:
                return next(choices)
            return "我收到了。"

        self.game = Game(respond, self.log)
        self.game.turn("给雪莉：是我亲耳听到的；给农场值班员：" + order)

    def advance(self, minute):
        while self.game.minutes < minute:
            self.game.wait()

    def events(self, kind):
        return [e for e in map(json.loads, self.log.getvalue().splitlines()) if e["event"] == kind]

    def test_request_and_delivery_of_the_copy_are_private_and_separate(self):
        self.start_game("同意张贴。", ["向领班索取抄件", "追问市长"])
        self.advance(5)
        request = self.events("resident_message")[-1]
        self.assertEqual((request["sender"], request["recipient"]), (SHIRLEY, READER))
        view = str(self.events("action_input")[0]["messages"])
        self.assertIn("是我亲耳听到的", view)
        self.assertIn("三组问答", view)
        self.assertNotIn("她亲自说的", view)
        self.assertNotIn("同意张贴。", view)
        self.assertFalse(any(NOTICE in item for item in self.game.world.people[SHIRLEY].observations))
        self.assertEqual([r["sender"] for r in self.events("world_report")], ["农场值班员"])
        self.advance(9)
        delivery = self.events("resident_message")[-1]
        self.assertEqual((delivery["sender"], delivery["recipient"], delivery["text"]), (READER, SHIRLEY, NOTICE))
        report, = [r for r in self.events("world_report") if r["sender"] == SHIRLEY]
        self.assertIn("她亲自说的。", report["text"])
        self.assertEqual(self.game.mayor_mail[-1]["text"], report["text"])
        self.assertEqual(len(self.events("action_input")), 2)
        answer = self.game.turn("给雪莉：你亲眼看到农场门口的公告了吗？")[SHIRLEY]
        self.assertIn("抄件", answer)

    def test_deferred_posting_only_allows_a_private_source_for_followup(self):
        self.start_game("暂缓张贴。", ["追问市长"])
        self.advance(8)
        view = str(self.events("action_input")[0]["messages"])
        self.assertNotRegex(view, "农场|抄件|张贴")
        report, = self.events("world_report")
        self.assertEqual(report["sender"], SHIRLEY)
        self.assertIn("是我亲耳听到的", report["text"])
        self.assertFalse(self.events("resident_message"))
        self.assertEqual(self.game.history[SHIRLEY][-1]["content"], report["text"])

    def test_unknown_choice_does_not_send_or_invent_a_copy(self):
        self.start_game("暂缓张贴。", ["向领班索取抄件"])
        self.advance(8)
        self.assertEqual(len(self.events("action_input")), 1)
        self.assertFalse(self.events("world_report"))
        self.assertFalse(self.events("resident_message"))
        self.assertEqual(self.events("resident_decision")[-1]["action"], "继续值班")

    def test_answering_pending_question_changes_trust_only_once(self):
        self.start_game("同意张贴。", ["向领班索取抄件", "追问市长"])
        self.advance(7)
        person = self.game.world.people[SHIRLEY]
        self.game.turn("给雪莉：我亲耳听见她说想出去，但记不清逐字原话。")
        self.assertEqual((person.trust["市长"], person.concern), (56, 46))
        self.game.turn("给雪莉：你先回去值班。")
        self.advance(14)
        self.assertEqual(person.trust["市长"], 56)
        self.assertEqual(self.events("resident_decision")[-1]["action"], "继续值班")
        self.assertEqual(len(self.events("resident_message")), 3)

    def test_dismissal_can_lead_to_private_contact_after_copy(self):
        self.start_game("同意张贴。", ["向领班索取抄件", "追问市长", "私下回信"])
        self.advance(7)
        self.game.turn("给雪莉：你先回去值班。")
        self.advance(11)
        person = self.game.world.people[SHIRLEY]
        self.assertEqual((person.trust["市长"], person.concern), (44, 54))
        new = self.events("resident_message")[3:]
        self.assertEqual([(e["sender"], e["recipient"]) for e in new], [(SHIRLEY, READER), (READER, SHIRLEY)])
        self.assertNotIn("回去值班", str(new))
        self.assertNotIn(new[0]["text"], str(self.game.mayor_mail))
        self.assertEqual(self.events("resident_decision")[-1]["action"], "私下回信")

    def test_honestly_not_remembering_is_an_answer_to_a_pending_question(self):
        self.start_game("暂缓张贴。", ["追问市长"])
        self.advance(7)
        self.game.turn("给雪莉：我记不清了。")
        self.assertEqual(self.game.world.people[SHIRLEY].trust["市长"], 56)

    def test_unrelated_or_hypothetical_mail_keeps_question_open_and_trust_matters(self):
        self.start_game("暂缓张贴。", ["追问市长"])
        self.advance(7)
        person = self.game.world.people[SHIRLEY]
        person.trust["市长"] = 90
        self.game.turn("给农场值班员：先回去值班。")
        self.game.turn("给雪莉：如果让你先回去值班，你愿意吗？")
        self.assertEqual(person.trust["市长"], 90)
        self.game.turn("给雪莉：先回去值班。")
        self.assertEqual(person.trust["市长"], 84)
        self.assertFalse(self.events("resident_message"))
        self.assertEqual(self.events("resident_decision")[-1]["action"], "继续值班")

    def test_reader_can_delay_and_then_report_only_the_incoming_question(self):
        self.start_game("同意张贴。", ["追问市长", "先不回", "告诉市长"])
        self.advance(7)
        self.game.turn("给雪莉：先回去值班。")
        self.game.wait()
        self.assertEqual(self.events("resident_decision")[-1]["action"], "先不回")
        incoming = self.events("resident_message")[-1]["text"]
        view = self.events("action_input")[-1]
        self.assertEqual(view["resident"], READER)
        self.assertIn(incoming, str(view["messages"]))
        self.assertNotIn("先回去值班", str(view["messages"]))
        self.assertFalse(any(m["from"] == READER for m in self.game.mayor_mail))
        self.advance(11)
        self.assertEqual(self.events("resident_decision")[-1]["action"], "先不回")
        self.advance(17)
        mail, = [m for m in self.game.mayor_mail if m["from"] == READER]
        self.assertIn(incoming, mail["text"])
        self.assertNotIn("回去值班", mail["text"])
        self.assertEqual(self.game.history[READER][-1]["content"], mail["text"])
        self.assertEqual(self.events("resident_message")[-1]["recipient"], READER)

    def test_reader_only_discloses_report_after_order_is_delivered_to_him(self):
        self.start_game("同意张贴。", ["追问市长", "告诉市长"])
        self.advance(7)
        self.game.turn("给雪莉：先回去值班。")
        prior = list(self.game.world.people[SHIRLEY].observations)
        self.game.wait()
        self.assertEqual(self.game.world.people[SHIRLEY].observations, prior)
        self.assertEqual(self.game.mayor_mail[-1]["from"], READER)
        self.assertIn("给晚班领班：请告诉雪莉你已向我报告。", self.game.suggest_options())
        self.game.turn("给晚班领班：请告诉雪莉你已向我报告。")
        self.advance(14)
        disclosure = self.events("resident_message")[-1]
        self.assertEqual((disclosure["sender"], disclosure["recipient"]), (READER, SHIRLEY))
        self.assertIn("报告", disclosure["text"])
        self.assertIn(disclosure["text"], self.game.world.people[SHIRLEY].observations[-1])
        self.assertEqual(len(self.game.world.people[SHIRLEY].observations),len(prior)+1)
        self.assertEqual(self.game.world.people[SHIRLEY].trust[READER],59)
        changes=[e for e in self.events("attributes_changed") if e["reason"]=="收到本人转告，得知自己的私信被转交"]
        self.assertEqual(len(changes),1)

    def test_acknowledging_confidential_report_emits_no_letter_to_shirley(self):
        self.start_game("同意张贴。", ["追问市长", "告诉市长"])
        self.advance(7)
        self.game.turn("给雪莉：先回去值班。")
        self.game.wait()
        before = list(self.game.world.people[SHIRLEY].observations)
        self.game.turn("给晚班领班：收到，这封信先留在我们之间。")
        self.advance(15)
        self.assertEqual(before, self.game.world.people[SHIRLEY].observations)
        self.assertNotIn("给晚班领班：请告诉雪莉你已向我报告。", self.game.suggest_options())

    def test_shirleys_testimony_tracks_actual_disclosure(self):
        self.start_game("同意张贴。", ["追问市长", "告诉市长"])
        self.advance(7)
        self.game.turn("给雪莉：先回去值班。")
        self.game.wait()
        question = "给雪莉：领班告诉过你他上报了吗？"
        self.assertIn("没收到", self.game.turn(question)[SHIRLEY])
        self.game.turn("给晚班领班：请告诉雪莉你已向我报告。")
        self.assertIn("亲自来信", self.game.turn(question)[SHIRLEY])

    def test_invalid_reader_choice_defers_without_disclosing_mail(self):
        self.start_game("暂缓张贴。", ["追问市长", "广播"])
        self.advance(7)
        self.game.turn("给雪莉：先回去值班。")
        self.game.wait()
        decision = self.events("resident_decision")[-1]
        self.assertEqual(decision["action"], "先不回")
        self.assertTrue(decision["fallback"])
        self.assertEqual(self.events("resident_message")[-1]["recipient"], READER)
        self.assertFalse(any(m["from"] == READER for m in self.game.mayor_mail))

    def test_greedy_deferral_reopens_when_reader_gets_new_information(self):
        self.start_game("暂缓张贴。", ["追问市长","先不回","先不回","告诉市长"])
        self.advance(7)
        self.game.turn("给雪莉：先回去值班。")
        self.advance(17)
        decisions=[e for e in self.events("resident_decision") if e.get("occasion")=="处理雪莉的核实来信"]
        self.assertEqual([e["action"] for e in decisions],["先不回","先不回"])
        self.game.turn("给晚班领班：接下来轮到我整理资料。")
        self.advance(20)
        self.assertEqual(self.game.mayor_mail[-1]["from"],READER)
        self.assertIn("逐字记录",self.game.mayor_mail[-1]["text"])

    def test_player_sees_arriving_mail_and_can_answer_at_the_prompt(self):
        self.start_game("暂缓张贴。", ["追问市长"])
        console = io.StringIO()
        with patch("builtins.input", side_effect=["等到交班结束", "给雪莉：明早来办公室。", "q"]), redirect_stdout(console):
            play(self.game)
        self.assertIn("雪莉 → 市长", console.getvalue())
        self.assertEqual(self.events("delivered")[-1]["text"], "明早来办公室。")
        self.assertIn("追问", str(self.events("resident_decision")))
        self.assertLess(self.events("world_report")[-1]["seq"], self.events("command")[-1]["seq"])
