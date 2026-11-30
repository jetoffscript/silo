import io
import json
import unittest

from bunker.simulation.game import Game


class ThreadedReplyTests(unittest.TestCase):
    def test_reply_follows_focused_letter_and_its_reply_is_actionable(self):
        answers = iter(["行动：回信\n看重：要及时确认。", "收到你的问题。", "回信", "明白。"])
        game = Game(lambda _: next(answers), io.StringIO(), free_contact=True)
        mailbox = game.contact
        mailbox.deliver(game, "唐梅", "林禾", "请确认。", "主动联系")
        mailbox.deliver(game, "陈冬", "林禾", "另一件事。", "主动联系")
        game.minutes = 1
        mailbox.offer(game, "林禾", "唐梅来信：请确认。", mailbox.letters[0])
        reply = mailbox.letters[-1]
        self.assertEqual((reply["sender"], reply["recipient"], reply["reply_to"]), ("林禾", "唐梅", 1))
        self.assertFalse(reply["handled"])
        game.minutes = 2
        mailbox.offer(game, "唐梅", "林禾来信：收到你的问题。", reply)
        answer = mailbox.letters[-1]
        self.assertEqual((answer["sender"], answer["recipient"], answer["reply_to"]), ("唐梅", "林禾", reply["id"]))
        decision = next(e for e in map(json.loads, game.log.getvalue().splitlines()) if e["event"] == "resident_decision")
        self.assertEqual((decision["priority"], decision["fallback"]), ("要及时确认。", False))

    def test_do_not_guess_from_history_or_ambiguous_action(self):
        for raw, focused in (("回信", False), ("回信给其他人", True), ("回信还是不寄信", True), ("不寄信", True)):
            game = Game(lambda _: raw, io.StringIO(), free_contact=True)
            game.contact.deliver(game, "唐梅", "林禾", "原信", "主动联系")
            game.minutes = 1
            game.contact.offer(game, "林禾", "有事需要联系吗？", game.contact.letters[0] if focused else None)
            self.assertEqual(len(game.contact.letters), 1)

    def test_received_reply_survives_save_and_waits_for_a_later_tick(self):
        from bunker.simulation.checkpoint import restore_data, snapshot

        def model(messages):
            if "已经选择单独写信" in messages[0]["content"]:
                return "收到。"
            if "决定要不要回信" in messages[0]["content"]:
                return "回信"
            return "不寄信"

        game = Game(model, io.StringIO(), free_contact=True)
        game.contact.deliver(game, "陈冬", "季师傅", "请确认。", "主动联系")
        game.minutes = 1
        game.contact.step(game)
        self.assertEqual([m["reply_to"] for m in game.contact.letters], [0, 1])
        resumed = Game(model, io.StringIO())
        restore_data(resumed, snapshot(game))
        resumed.contact.step(resumed)
        self.assertEqual(len(resumed.contact.letters), 2)
        resumed.minutes += 1
        resumed.contact.step(resumed)
        self.assertEqual([m["reply_to"] for m in resumed.contact.letters], [0, 1, 2])
        reply = resumed.contact.letters[-1]
        self.assertEqual((reply["sender"], reply["recipient"]), ("陈冬", "季师傅"))
