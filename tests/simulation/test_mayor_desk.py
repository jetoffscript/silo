import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from bunker.cli import Game, play


class DeskTests(unittest.TestCase):
    def test_opening_inbox_is_readable_again_without_advancing_or_regenerating(self):
        game = Game(lambda _: "确认后回信。", io.StringIO())
        game.world.private_message("雪莉", "晚班领班", "别告诉别人暗号。", "测试")
        out = io.StringIO()
        with patch("builtins.input", side_effect=["收件箱", "时间", "q"]), redirect_stdout(out):
            play(game)
        rendered = out.getvalue()
        self.assertIn("市长，我想确认", rendered)
        self.assertNotIn("别告诉别人暗号", rendered)
        self.assertIn("13:05", rendered)
        self.assertEqual(game.minutes, 0)
        self.assertEqual(game.turn_number, 0)

    def test_inbox_sent_and_review_distinguish_mail_from_execution(self):
        game = Game(lambda _: "我会执行。", io.StringIO())
        game.turn("给农场值班员：同意张贴。")
        game.wait()
        console = io.StringIO()
        with patch("builtins.input", side_effect=["复盘", "q"]), redirect_stdout(console):
            play(game)
        displayed = console.getvalue()
        self.assertIn("三组署名问答已经贴在农场门口了", displayed)
        self.assertNotIn("我会执行。", displayed.split("值班纪要")[-1])
        self.assertEqual(game.mayor_mail[-1]["time"], "第 1 天 13:07")

    def test_after_closing_the_playable_episode_offers_the_ledger_without_inference(self):
        game = Game(lambda _: self.fail("封单后的复盘不应启动推理"), io.StringIO())
        game.handover.closed = True
        game.dispatch.opened = game.dispatch.closed = True
        console = io.StringIO()
        with patch("builtins.input", side_effect=["q"]), redirect_stdout(console):
            play(game)
        self.assertIn("议事：附检修结单", console.getvalue())
        self.assertIn("检修已结单", console.getvalue())
        self.assertNotIn("暂时没有可用的建议", console.getvalue())

    def test_pending_desk_exposes_overlapping_public_decisions_without_moving_clock(self):
        from bunker.simulation.game import Game
        from bunker.simulation.handover import OPEN_MINUTE, WITH_COPY
        from bunker.simulation.world import WORKER

        game = Game(lambda _: "收到。", io.StringIO())
        game.minutes = OPEN_MINUTE
        game.handover.opened = True
        game.report_to_mayor("晚班领班", "雪莉问了我一句。")
        game.world.report_status = "待批复"
        game.world.people[WORKER].observations.append("他自己的银勺")
        before = game.minutes
        with patch("builtins.input", side_effect=["办事", "q"]), redirect_stdout(io.StringIO()) as out:
            play(game)
        self.assertIn(WITH_COPY, out.getvalue())
        self.assertIn("请告诉雪莉", out.getvalue())
        self.assertNotIn("银勺", out.getvalue())
        self.assertEqual(game.minutes, before)

    def test_number_from_explicit_desk_matches_the_order_displayed(self):
        game = Game(lambda _: "收到。", io.StringIO())
        with patch("builtins.input", side_effect=["办事", "1", "q"]), redirect_stdout(io.StringIO()) as out:
            play(game)
        self.assertTrue(game.world.permitted)
        self.assertEqual(game.turn_number, 1)

    def test_an_action_preserves_its_receipt_when_a_courtesy_note_follows(self):
        game = Game(lambda _: "闲谈", io.StringIO())
        game.world.report_status = "待批复"
        replies = game.turn("给晚班领班：请告诉雪莉你已向我报告。；给晚班领班：辛苦了。")
        self.assertIn("亲自告诉", replies["晚班领班"])
        self.assertEqual(game.world.report_status, "已转告")

    def test_a_confidential_order_can_be_reconsidered_before_actual_disclosure(self):
        game = Game(lambda _: "闲谈", io.StringIO())
        game.world.report_status = "待批复"
        game.turn("给晚班领班：请告诉雪莉你已向我报告。；给晚班领班：请保密。")
        self.assertEqual(game.world.report_status, "已保密")
        self.assertFalse(any("我把你问" in note for note in game.world.people["雪莉"].observations))
        self.assertIn("给晚班领班：请告诉雪莉你已向我报告。", game.pending_orders())
        game.turn("给晚班领班：请告诉雪莉你已向我报告。")
        self.assertEqual(game.world.report_status, "已转告")
        answer = game.turn("给晚班领班：请保密。")["晚班领班"]
        self.assertIn("已经收到", answer)
        notes = [n for n in game.world.people["雪莉"].observations if "我把你问" in n]
        self.assertEqual(len(notes), 1)

    def test_next_appointment_stops_at_the_first_announced_shift(self):
        game = Game(lambda _: "继续值班", io.StringIO())
        with patch("builtins.input", side_effect=["日程", "下一项日程", "q"]), redirect_stdout(io.StringIO()):
            play(game)
        self.assertEqual(game.clock(), "第 1 天 13:10")

    def test_desk_lists_all_six_ordered_dispatches_and_three_quick_choices(self):
        from bunker.simulation.dispatch import MORNING, dispatch_targets

        game = Game(lambda _: "确认。", io.StringIO())
        game.minutes = MORNING
        game.dispatch.opened = True
        desk = [x for x in game.pending_orders() if x.startswith("派工：")]
        self.assertEqual(len(set(tuple(dispatch_targets(x)) for x in desk)), 6)
        self.assertEqual(game.suggest_options(), desk[:3])
        index = desk.index("派工：IT部、机械部") + 1
        with patch("builtins.input", side_effect=["办事", str(index), "q"]), redirect_stdout(io.StringIO()):
            play(game)
        self.assertEqual(game.dispatch.assigned, ["档案值班员", "雪莉"])

    def test_schedule_during_petition_lists_the_actual_deadline(self):
        from bunker.simulation.dispatch import END

        game = Game(lambda _: "确认。", io.StringIO())
        game.minutes = END + 2
        game.dispatch.opened = game.dispatch.closed = True
        game.petition.due = game.minutes + 1
        with patch("builtins.input", side_effect=["日程", "q"]), redirect_stdout(io.StringIO()) as out:
            play(game)
        self.assertIn("08:13 联名收件截止", out.getvalue())
        self.assertEqual(game.minutes, END + 2)

    def test_contacts_and_correspondence_are_available_from_the_mayors_own_records(self):
        game = Game(lambda _: "收到。", io.StringIO())
        game.turn("给雪莉：门厅的绿灯亮了。；给农场值班员：农场的钉子收到了。")
        game.world.private_message("晚班领班", "雪莉", "只有两人知道的私信。", "测试")
        minute = game.minutes
        with patch("builtins.input", side_effect=["通讯录", "往来 雪莉", "往来 居民甲", "q"]), redirect_stdout(
            io.StringIO()
        ) as out:
            play(game)
        shown = out.getvalue()
        self.assertIn("上层 IT 部　档案值班员", shown)
        self.assertIn("市长 → 雪莉　门厅的绿灯亮了。", shown)
        self.assertIn("雪莉 → 市长　收到。", shown)
        self.assertIn("通讯录中没有“居民甲”", shown)
        self.assertNotIn("农场的钉子收到了", shown)
        self.assertNotIn("只有两人知道的私信", shown)
        self.assertEqual(game.minutes, minute)

    def test_fast_forward_displays_each_letters_actual_delivery_minute(self):
        from bunker.cli import show_reports
        game = Game(lambda _: "确认。", io.StringIO())
        game.report_to_mayor("雪莉", "两端都已读表。")
        game.wait()
        game.report_to_mayor("雪莉", "两端都已读表。")
        game.wait()
        with redirect_stdout(io.StringIO()) as out:
            show_reports(game)
        self.assertIn("13:05　雪莉 → 市长　两端都已读表。", out.getvalue())
        self.assertIn("13:06　雪莉 → 市长　两端都已读表。", out.getvalue())
        self.assertEqual(game.reports, [])

    def test_plain_language_report_orders_preserve_the_executor_and_recipient(self):
        from bunker.simulation.world import FOREMAN_DISCLOSURE, SHIRLEY
        game = Game(lambda _: "已收信。", io.StringIO())
        game.world.report_status = "待批复"
        for text in ("保密", "先别告诉雪莉", "请不要告诉雪莉"):
            with self.subTest(text=text):
                self.assertIn("留在市长与领班之间", game.preview(f"给晚班领班：{text}。")[0])
        for text in ("如果有人问，就告诉雪莉", "雪莉说「请保密」", "你已经告诉雪莉了吗？"):
            self.assertIsNone(game.world.report_instruction(text))
        game.turn("给晚班领班：保密。")
        self.assertEqual(game.world.report_status, "已保密")
        self.assertNotIn(FOREMAN_DISCLOSURE, str(game.world.people[SHIRLEY].observations))
        game.turn("给晚班领班：请亲自告诉雪莉你已向我上报。")
        self.assertEqual(game.world.report_status, "已转告")
        self.assertIn(FOREMAN_DISCLOSURE, str(game.world.people[SHIRLEY].observations))
