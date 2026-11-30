import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from bunker import cli as silo


class MenuTests(unittest.TestCase):
    def game(self, responder):
        self.log = io.StringIO()
        return silo.Game(responder, self.log)

    def events(self, kind):
        return [e for e in map(json.loads, self.log.getvalue().splitlines()) if e["event"] == kind]

    def test_menu_inputs_only_contain_the_mayors_correspondence(self):
        game = self.game(lambda messages: "新的收成已登记。")
        game.history["雪莉"].append({"role": "system", "content": "私人日记：银色楼梯"})
        game.turn("给农场值班员：请回报今日收成。")
        old_deliveries = self.events("delivered")
        options = game.suggest_options()
        views = self.events("menu_input")
        self.assertGreaterEqual(len(options), 2)
        for view in views:
            contents = str(view["messages"])
            self.assertNotIn("银色楼梯", contents)
            self.assertNotIn("你在 18 号地堡的机械部工作", contents)
            if view["recipient"] == "农场值班员":
                self.assertIn("新的收成已登记", contents)
                self.assertIn("请回报今日收成", contents)
            else:
                self.assertIn("市长，我想确认", contents)
                self.assertNotIn("收成", contents)
        self.assertEqual(old_deliveries, self.events("delivered"))
        self.assertEqual(game.turn_number, 1)

    def test_draft_cannot_smuggle_in_another_delivery(self):
        drafts = iter(["去核实。；给农场值班员：另一份命令", "可以，明早贴。", "可以，明早贴。"])
        game = self.game(lambda _: next(drafts))
        self.assertEqual(game.suggest_options(), ["给农场值班员：可以，明早贴。"])

    def test_drafted_quotes_need_an_exact_source_in_that_correspondence(self):
        game = self.game(lambda _: "收到。")
        game.turn("给雪莉：是我亲耳听到的")
        drafts = iter(["我会核对。", "我当时写的是「是我亲耳听到的」。", "朱丽叶说：“我想出去走走。”"])
        game.respond = lambda _: next(drafts)
        self.assertEqual(game.suggest_options(), ["给农场值班员：我会核对。", "给雪莉：我当时写的是「是我亲耳听到的」。"])

    def test_cli_keeps_choices_until_delivery_and_accepts_typed_mail(self):
        def generate(messages):
            if messages[-1]["role"] == "assistant":
                return messages[-1]["content"] + "午间回信。"
            return "已收信。"

        game = self.game(generate)
        with patch("builtins.input", side_effect=["9", "2", "给雪莉：我收到你的信了。", "q"]), redirect_stdout(io.StringIO()):
            silo.play(game)
        menu = self.events("menu")
        self.assertEqual(len(menu), 3)
        self.assertEqual(self.events("command")[0]["command"], menu[0]["options"][1])
        self.assertEqual([e["text"] for e in self.events("delivered")], ["可以，午间回信。", "我收到你的信了。"])
        self.assertEqual(self.events("menu_selected")[0]["number"], 2)

    def test_unconfirmed_completions_are_never_offered_as_mayor_statements(self):
        drafts=iter(["我会先核实。","可以，农场和机械部的交班单已签字，交接完成。","先别急，可以告诉我目前谁签了字吗？"])
        game=self.game(lambda _:next(drafts))
        options=game.suggest_options()
        self.assertNotIn("给农场值班员：可以，农场和机械部的交班单已签字，交接完成。", options)
        self.assertIn("给农场值班员：先别急，可以告诉我目前谁签了字吗？",options)

    def test_broken_menu_does_not_block_manual_mail(self):
        def generate(messages):
            if messages[-1]["role"] == "assistant":
                raise RuntimeError("模型中断")
            return "收到。"

        game = self.game(generate)
        with patch("builtins.input", side_effect=["给雪莉：你好。", "q"]), redirect_stdout(io.StringIO()):
            silo.play(game)
        self.assertEqual(self.events("reply")[0]["text"], "收到。")

    def test_menu_rejects_unverified_custody_claims_and_addressing_the_wrong_person(self):
        game=self.game(lambda _: "收到。")
        game.turn("给雪莉：谢谢你的问题。")
        drafts=iter(["我会先核实。","可以，朱丽叶的记录已经妥善保存。","先别急，领班，你把记录给我。"])
        game.respond=lambda _: next(drafts)
        options=game.suggest_options()
        self.assertEqual(options,["给农场值班员：我会先核实。"])

    def test_no_usable_draft_still_offers_executable_orders_from_the_mayors_desk(self):
        game=self.game(lambda _: "朱丽叶的记录还在我的办公室。")
        result=game.suggest_options()
        self.assertIn("给农场值班员：同意张贴。",result)
        self.assertFalse(any("办公室" in opt for opt in result))
        self.assertTrue(self.events("menu_fallback"))

    def test_waiting_without_new_visible_news_reuses_drafts_but_delivery_invalidates_them(self):
        calls=[]
        def model(messages):
            calls.append(messages)
            return "收到，我会核实。"
        game=self.game(model)
        original=game.suggest_options()
        count=len(calls)
        game.wait()
        self.assertEqual(game.suggest_options(),original)
        self.assertEqual(len(calls),count)
        game.report_to_mayor("雪莉","请给我看您当时的记录。")
        game.suggest_options()
        self.assertGreater(len(calls),count)
