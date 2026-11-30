import io
import json
import unittest

from bunker.cli import Game


class NoticeTests(unittest.TestCase):
    def setUp(self):
        self.log = io.StringIO()
        self.game = Game(lambda _: "收到了。", self.log)

    def events(self, kind):
        return [e for e in map(json.loads, self.log.getvalue().splitlines()) if e["event"] == kind]

    def test_permission_copy_post_read_and_hearsay_are_separate(self):
        self.game.turn("给雪莉：晚班暗号是蓝贝壳；给农场值班员：可以贴，把三个问题和我的原话一起贴出来。")
        self.assertFalse(self.events("notice_posted"))
        self.game.wait()
        post, = self.events("notice_posted")
        self.assertIn("她亲自说的", post["text"])
        self.assertNotIn("蓝贝壳", post["text"])
        self.game.wait()
        self.assertEqual([e["resident"] for e in self.events("notice_read")], ["晚班领班"])
        self.game.wait()
        relay, = self.events("resident_message")
        self.assertEqual((relay["sender"], relay["recipient"]), ("晚班领班", "雪莉"))
        self.assertNotIn("蓝贝壳", relay["text"])
        self.assertFalse(any("转述" in m["text"] for m in self.game.mayor_mail))
        self.game.turn("给雪莉：刚才有什么消息？")
        view = str(self.events("model_input")[-1]["messages"])
        self.assertIn("转述", view)
        self.assertEqual(len(self.events("notice_posted")), 1)
        self.assertEqual(len(self.events("notice_read")), 1)

    def test_denial_condition_and_question_never_grant(self):
        for text in ["不同意张贴。", "他说可以贴，你觉得呢？", "可以贴吗？", "如果核实了，就可以贴。",
                     "可以，但先别贴。", "可以，明早再贴。", "可以去吃饭。"]:
            self.game.turn("给农场值班员：" + text)
        self.game.wait()
        self.assertFalse(self.events("notice_posted"))
        self.assertFalse(self.events("notice_copy"))

    def test_revoke_before_posting(self):
        self.game.turn("给农场值班员：我同意张贴。")
        self.assertTrue(self.events("notice_copy"))
        self.game.turn("给农场值班员：先别贴。")
        self.game.wait()
        self.assertFalse(self.events("notice_posted"))

    def test_tired_worker_waits_and_recovers(self):
        worker = self.game.world.people["农场值班员"]
        worker.energy = 8
        self.game.turn("给农场值班员：可以贴。")
        self.assertFalse(self.events("notice_copy"))
        self.assertGreater(worker.energy, 8)
        for _ in range(10):
            self.game.wait()
        self.assertEqual(len(self.events("notice_posted")), 1)

    def test_peer_trust_changes_response_to_same_message(self):
        def concern_change(trust):
            game = Game(lambda _: "收到。", io.StringIO())
            shirley = game.world.people["雪莉"]
            shirley.trust["晚班领班"] = trust
            game.turn("给农场值班员：允许张贴。")
            game.wait()
            game.wait()
            before = shirley.concern
            game.wait()
            return shirley.concern - before
        self.assertLess(concern_change(80), 0)
        self.assertGreaterEqual(concern_change(10), 0)

    def test_absent_resident_can_read_on_arrival(self):
        reader = self.game.world.people["晚班领班"]
        reader.location = "食堂"
        self.game.turn("给农场值班员：可以贴。")
        self.game.wait()
        self.game.wait()
        self.assertFalse(self.events("notice_read"))
        reader.location = "农场门口"
        self.game.wait()
        self.assertEqual(len(self.events("notice_read")), 1)

    def test_other_resident_can_read_the_original_after_the_relay(self):
        self.game.turn("给农场值班员：同意张贴。")
        for _ in range(3):
            self.game.wait()
        self.game.world.people["雪莉"].location = "农场门口"
        self.game.wait()
        self.assertEqual([e["resident"] for e in self.events("notice_read")], ["晚班领班", "雪莉"])

    def test_permission_is_limited_to_the_signed_document(self):
        for text in ["可以张贴你的私信。", "请勿张贴。", "我同意张贴吗？"]:
            self.game.turn("给农场值班员：" + text)
        self.assertFalse(self.events("notice_copy"))

    def test_low_concern_reader_does_not_relay(self):
        self.game.world.people["晚班领班"].concern = 5
        self.game.turn("给农场值班员：同意张贴。")
        for _ in range(4):
            self.game.wait()
        self.assertTrue(self.events("notice_read"))
        self.assertFalse(self.events("resident_message"))

    def test_distrust_prompts_a_question_instead_of_automatic_rest(self):
        worker = self.game.world.people["农场值班员"]
        worker.trust["市长"] = 12
        self.game.turn("给农场值班员：同意张贴。")
        self.assertFalse(self.events("notice_copy"))
        self.assertEqual(len(self.events("world_report")), 1)
        self.assertIn("确认", self.events("world_report")[0]["text"])
        self.game.wait()
        self.assertEqual(len(self.events("world_report")), 1)
        self.game.turn("给农场值班员：同意张贴。")
        self.assertTrue(self.events("notice_copy"))

    def test_bare_yes_only_answers_original_posting_request(self):
        self.game.turn("给农场值班员：可以。")
        self.assertTrue(self.events("notice_copy"))
        self.game.turn("给农场值班员：不可以。")
        self.game.wait()
        self.assertFalse(self.events("notice_posted"))

    def test_witness_question_answers_from_each_residents_own_evidence(self):
        self.game.respond = lambda _: "是的，我看见了。"
        self.game.turn("给农场值班员：允许张贴。")
        self.game.wait()
        self.game.wait()
        self.game.wait()
        replies = self.game.turn("给雪莉：你亲眼看见农场张贴了吗？；给晚班领班：你亲眼看见农场公告了吗？")
        self.assertIn("转告", replies["雪莉"])
        self.assertIn("亲眼读到", replies["晚班领班"])
        self.assertEqual(len(self.events("observation_answer")), 2)

    def test_taking_down_before_the_reader_arrives_prevents_new_witnesses(self):
        self.game.turn("给农场值班员：同意张贴。")
        self.game.wait()
        self.game.turn("给农场值班员：请撤下农场门口的公告。")
        self.game.wait()
        self.assertEqual(len(self.events("notice_removed")),1)
        self.assertEqual(self.game.world.seen,{"农场值班员"})
        self.assertFalse(self.events("resident_message"))
        self.assertIn("撤下", self.events("world_report")[-1]["text"])

    def test_removing_the_paper_preserves_existing_witnesses_and_hearsay(self):
        self.game.turn("给农场值班员：同意张贴。")
        self.game.wait()
        self.game.wait()
        self.game.turn("给农场值班员：请撤下农场门口的公告。")
        self.game.world.people["雪莉"].location="农场门口"
        self.game.wait()
        self.assertNotIn("雪莉",self.game.world.seen)
        replies=self.game.turn("给晚班领班：你亲眼看见农场的公告了吗？；给雪莉：你亲眼看见农场的公告了吗？")
        self.assertIn("亲眼读到",replies["晚班领班"])
        self.assertIn("转告",replies["雪莉"])
        self.game.turn("给农场值班员：撤下公告。")
        self.assertEqual(len(self.events("notice_removed")),1)

    def test_a_pause_order_after_posting_does_not_erase_the_post(self):
        self.game.turn("给农场值班员：同意张贴。")
        self.game.wait()
        answer=self.game.turn("给农场值班员：先别贴。")
        self.assertIn("已经贴出",answer["农场值班员"])
        self.assertFalse(self.events("notice_removed"))

class ReportKnowledgeTests(unittest.TestCase):
    def test_only_shirleys_personal_receipt_supports_a_claim_about_the_foreman(self):
        import io
        from bunker.simulation.game import Game
        from bunker.simulation.world import SHIRLEY
        game=Game(lambda _: "收到。",io.StringIO())
        game.world.report_status="已转告"
        self.assertIn("没收到",game.turn("给雪莉：领班告诉过你他上报了吗？")[SHIRLEY])
        game.world.report_status="待转告"
        game.wait()
        game.world.report_status=None
        self.assertIn("亲自来信",game.turn("给雪莉：领班告诉过你他上报了吗？")[SHIRLEY])

    def test_the_mayor_can_identify_as_the_source_of_an_unconfirmed_report(self):
        import io
        from bunker.simulation.game import Game
        from bunker.simulation.world import SHIRLEY
        game=Game(lambda _: "收到。",io.StringIO())
        game.turn("给雪莉：领班把你问逐字记录的事报告给我了。")
        answer=game.turn("给雪莉：你知道领班上报了吗？")[SHIRLEY]
        self.assertIn("您来信",answer)
        self.assertIn("本人",answer)
        self.assertIsNone(game.world.report_status)

    def test_only_a_response_about_juliettes_words_can_resolve_the_pending_question(self):
        import io
        from bunker.simulation.game import Game
        from bunker.simulation.world import SHIRLEY
        game=Game(lambda _:"收到。",io.StringIO())
        game.world.question_pending=True
        trust=game.world.people[SHIRLEY].trust["市长"]
        game.turn("给雪莉：她说食堂门口的标语原话是「保持安静」。")
        self.assertTrue(game.world.question_pending)
        self.assertEqual(game.world.people[SHIRLEY].trust["市长"],trust)
        game.turn("给雪莉：朱丽叶当时的原话是「我想出去」。")
        self.assertFalse(game.world.question_pending)
        self.assertEqual(game.world.people[SHIRLEY].trust["市长"],trust+6)

    def test_asking_for_the_words_and_changing_the_subject_leave_the_question_pending(self):
        import io
        from bunker.simulation.game import Game
        game=Game(lambda _: "收到。",io.StringIO())
        game.world.question_pending=True
        for reply in ("原话是什么，我也要去查。","原话是食堂值班员说的，和朱丽叶无关。"):
            game.turn("给雪莉："+reply)
            self.assertTrue(game.world.question_pending,reply)
        game.turn("给雪莉：我当时听到她说的是她想出去。")
        self.assertFalse(game.world.question_pending)
