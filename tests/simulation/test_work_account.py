import io
import json
import unittest

from bunker.simulation.game import Game
from bunker.simulation.night import DESK
from bunker.simulation.work_account import work_account, direct_request


class WorkAccountTests(unittest.TestCase):
    def test_request_is_addressed_to_recipient_and_cannot_sign_a_task(self):
        game = Game(None, io.StringIO(), duty_site="农场", free_contact=True)
        game.pump.opened = 1
        game.minutes = 3
        game.pump.active["水量读数"] = ["唐梅", 2]
        game.world.people["林禾"].location = DESK
        game.contact.deliver(game, "唐梅", "林禾", "水量读数我接了。你能留台核对苗盘交接单吗？", "主动联系")
        view = work_account(game, "林禾")
        request = view["收到的分工请求"][0]
        self.assertEqual((request["发件人"], request["被请求人"], request["事项"]), ("唐梅","林禾","苗盘交接单"))
        self.assertEqual(view["本人已签"], [])
        self.assertNotIn("正在核对", str(view["可见的工作记录"]))
        self.assertNotIn("苗盘交接单", str(work_account(game, "顾言")))
        self.assertIsNone(direct_request("听说他请你核对苗盘交接单。", ("苗盘交接单",)))
        self.assertIsNone(direct_request("你能帮忙吗？", ("苗盘交接单",)))

    def test_completed_work_stays_with_its_signer(self):
        game = Game(None, io.StringIO())
        game.pump.opened = 1
        game.minutes = 9
        game.pump.done["仪表读数"] = ["陈冬", 8]
        game.world.people["阿岚"].location = game.pump.spec.site
        view = work_account(game, "阿岚")
        self.assertEqual(view["本人已签"], [])
        self.assertIn("陈冬", str(view["可见的工作记录"]))
        self.assertEqual(work_account(game, "陈冬")["本人已签"], ["仪表读数"])

    def test_request_reply_uses_signatures_but_never_assigns_the_job(self):
        from bunker.simulation.work_timing import CONDITIONAL
        for stance in (CONDITIONAL, "婉拒承办", "暂不承诺"):
            answers = iter(["唐梅", stance])
            stream = io.StringIO()
            game = Game(lambda _: next(answers), stream, duty_site="农场", free_contact=True, work_accounts=True)
            game.world.people["林禾"].location = game.pump.spec.site
            game.pump.done["水量读数"] = ["唐梅", 1]
            game.contact.deliver(game, "唐梅", "林禾", "水量读数我接了。你能帮我核对苗盘交接单吗？", "主动联系")
            game.minutes = 2
            game.contact.offer(game, "林禾", "查看来信", game.contact.letters[0])
            reply = game.contact.letters[-1]
            self.assertEqual((reply["sender"], reply["recipient"], reply["reply_to"]), ("林禾","唐梅",1))
            self.assertIn("「水量读数」由唐梅签字", reply["text"])
            self.assertIn("我还没签字", reply["text"])
            self.assertIsNone(game.pump.kit)
            self.assertEqual(game.pump.done, {"水量读数": ["唐梅", 1]})

    def test_do_not_turn_a_question_or_two_tasks_into_one_assignment(self):
        tasks = ("仪表读数", "器材交接单")
        for text in ("你能查查谁签了器材交接单吗？", "请不要签器材交接单。", "请雪莉签器材交接单。",
                     "你能核对仪表读数吗？你能在器材交接单上签字吗？"):
            self.assertIsNone(direct_request(text, tasks))

    def test_private_report_is_not_another_workers_signature(self):
        game = Game(None, io.StringIO())
        game.contact.deliver(game, "陈冬", "阿岚", "我已完成仪表读数。", "主动联系")
        view = work_account(game, "阿岚")
        self.assertEqual(view["来信中的自述"], [{"发件人":"陈冬", "原话":"我已完成仪表读数"}])
        self.assertEqual(view["可见的工作记录"], [])
        self.assertFalse(work_account(game, "顾言"))

    def test_personal_third_shift_claim_and_actual_work_remain_distinct(self):
        game = Game(None, io.StringIO())
        game.contact.deliver(game, "雪莉", "季师傅", "请核对雪莉的联班单。", "主动联系")
        self.assertEqual(work_account(game, "季师傅")["收到的分工请求"][0]["事项"], "雪莉的联班单")
        game.desk_shift.claims["雪莉"] = "季师傅"
        game.ticket_watch.started["雪莉"] = "季师傅"
        self.assertEqual(work_account(game, "季师傅")["可见的工作记录"][0]["状态"], "已开工")
        self.assertEqual(work_account(game, "季师傅")["本人已签"], [])
