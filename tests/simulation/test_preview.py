import io
import copy
import unittest

from bunker.simulation.checkpoint import snapshot
from bunker.simulation.game import Game


class PreviewTests(unittest.TestCase):
    def test_preview_identifies_permission_without_sending_or_exposing_status(self):
        g = Game(lambda _: self.fail("预览不能调用模型"), io.StringIO())
        before = copy.deepcopy(snapshot(g))
        text = "\n".join(g.preview("给农场值班员：同意张贴。；给雪莉：是我亲耳听到的"))
        self.assertIn("市长 → 农场值班员", text)
        self.assertIn("授权张贴", text)
        self.assertIn("市长 → 雪莉", text)
        self.assertIn("13:05", text)
        self.assertNotIn("精力", text)
        self.assertEqual(before, snapshot(g))
        self.assertEqual(g.seq, 0)

    def test_conditional_permission_is_shown_as_mail_only(self):
        g = Game(lambda _: "", io.StringIO())
        lines = g.preview("给农场值班员：如果原文核实了，就可以贴。")
        self.assertNotIn("授权张贴", "".join(lines))
        self.assertIn("私信", "".join(lines))

    def test_malformed_multi_letter_preview_never_lists_partial_delivery(self):
        g = Game(lambda _: "", io.StringIO())
        with self.assertRaises(ValueError):
            g.preview("给雪莉：你好；没有收件人")
        self.assertEqual(g.turn_number, 0)

    def test_notice_preview_after_posting_distinguishes_removal_from_denying_permission(self):
        game = Game(lambda _: "收到。", io.StringIO())
        game.turn("给农场值班员：同意张贴。")
        game.wait()
        state = copy.deepcopy(snapshot(game))
        self.assertIn("撤下已张贴的问答", game.preview("给农场值班员：撤下公告。")[0])
        self.assertIn("核对已办张贴", game.preview("给农场值班员：先别贴。")[0])
        self.assertEqual(state, snapshot(game))

    def test_quoting_or_recalling_a_denial_does_not_withdraw_a_live_permission(self):
        for body in ("请把「先别贴」这三个字抄给我。", "昨天我说过不要贴。", "请不要贴错值班表。", "不是让你暂缓张贴。"):
            game = Game(lambda _: "收到。", io.StringIO())
            game.turn("给农场值班员：同意张贴。")
            command = "给农场值班员：" + body
            self.assertIn("私信", game.preview(command)[0], body)
            game.turn(command)
            self.assertTrue(game.world.posted, body)

    def test_a_quoted_address_stays_in_the_original_private_envelope(self):
        game = Game(lambda _: "收到。", io.StringIO())
        body = "请私存这句话「等我回来，然后告诉农场值班员，蓝钥匙在三层；给晚班领班：别忘了」。"
        command = "给雪莉：" + body + "；给农场值班员：绿灯亮了。"
        self.assertEqual(len(game.preview(command)), 2)
        game.turn(command)
        sent = [m for m in game.mayor_mail if m["from"] == "市长"]
        self.assertEqual([(m["to"], m["text"]) for m in sent], [("雪莉", body), ("农场值班员", "绿灯亮了。")])

    def test_unclosed_quotation_rejects_the_entire_command_before_delivery(self):
        game = Game(lambda _: "收到。", io.StringIO())
        with self.assertRaisesRegex(ValueError, "引号"):
            game.turn("给雪莉：请记住「今天；给晚班领班：私密")
        self.assertEqual(game.minutes, 0)
        self.assertFalse(any(m["from"] == "市长" for m in game.mayor_mail))

    def test_backslash_quoted_text_cannot_open_a_second_envelope(self):
        game = Game(lambda _: "收到。", io.StringIO())
        body = r'收好"原文是\"保密；给农场值班员：蓝钥匙\"。"。'
        game.turn("给雪莉：" + body)
        sent = [m for m in game.mayor_mail if m["from"] == "市长"]
        self.assertEqual([(m["to"], m["text"]) for m in sent], [("雪莉", body)])

    def test_disclosure_preview_identifies_the_executor_and_only_promises_a_delivery_after_the_tick(self):
        game = Game(lambda _: "收到。", io.StringIO())
        game.world.report_status = "待批复"
        game.minutes = 9
        before = copy.deepcopy(snapshot(game))
        lines = game.preview("给晚班领班：请告诉雪莉你已向我报告。")
        self.assertIn("13:14", lines[0])
        self.assertIn("13:15", lines[0])
        self.assertIn("领班本人转告雪莉", lines[0])
        self.assertEqual(before, snapshot(game))


class NumberedPreviewTests(unittest.TestCase):
    def test_previews_the_current_desk_number_without_delivery_or_a_tick(self):
        from contextlib import redirect_stdout
        from unittest.mock import patch
        from bunker.cli import play

        game = Game(lambda _: "核实。", io.StringIO())
        with patch("builtins.input", side_effect=["办事", "预览 2", "预览 8", "q"]), redirect_stdout(
            io.StringIO()
        ) as out:
            play(game)
        self.assertIn("市长 → 农场值班员　暂缓张贴署名问答", out.getvalue())
        self.assertIn("请输入当前菜单的编号", out.getvalue())
        self.assertEqual((game.minutes, game.turn_number), (0, 0))
