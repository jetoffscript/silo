import io
import json
import unittest

from bunker.simulation.game import Game
from bunker.simulation.kit_desk import KitSlip
from bunker.simulation.night import DESK
from bunker.simulation.work_timing import estimate


class ReplyTimingTests(unittest.TestCase):
    def game(self, dept="机械部"):
        game = Game(None, io.StringIO(), duty_site=dept)
        game.minutes = 1861  # 20:06
        game.pump.opened = 1856
        game.pump.kit = KitSlip(1858, material=game.pump.spec.material)
        self.who = "季师傅" if dept == "机械部" else "林禾"
        game.pump.ready[self.who] = 1858
        return game

    def test_return_and_sign_late_in_both_departments(self):
        for dept in ("机械部", "农场"):
            game = self.game(dept)
            game.world.people[self.who].location = DESK
            game.minutes -= 3
            game.pump.kit.observe(game, self.who)
            game.minutes += 3
            game.world.people[self.who].location = game.pump.spec.site
            v = estimate(game, self.who, game.pump.spec.material + "交接单")
            self.assertEqual((v["路程分钟"], v["连续工时"], v["理论最早签完"][-5:], v["截止"][-5:], v["判断"]),
                             (3, 3, "20:12", "20:08", "来不及"))

    def test_on_time_at_deadline_and_private_deadline(self):
        game = self.game()
        game.minutes -= 1
        game.world.people[self.who].location = DESK
        self.assertEqual(estimate(game, self.who, "器材交接单")["判断"], "可按时")
        game.world.people[self.who].location = game.pump.spec.site
        self.assertIsNone(estimate(game, self.who, "器材交接单")["截止"])

    def test_finish_current_work_before_travel(self):
        game = self.game()
        game.world.people[self.who].location = game.pump.spec.site
        game.pump.active["仪表读数"] = [self.who, game.minutes - 1]
        v = estimate(game, self.who, "器材交接单")
        self.assertEqual((v["最早脱身"][-5:], v["理论最早签完"][-5:]), ("20:07", "20:13"))
        v = estimate(game, self.who, "仪表读数")
        self.assertEqual(v["最早签完"][-5:], "20:07")

    def reply(self, game, stance):
        answers = iter(["陈冬", stance])
        game.respond = lambda _: next(answers)
        game.contact.enabled = True
        game.contact.deliver(game, "陈冬", self.who, "你能核对器材交接单吗？", "主动联系")
        game.contact.offer(game, self.who, "处理来信", game.contact.letters[0])
        return [json.loads(s) for s in game.log.getvalue().splitlines()]

    def test_feasible_request_can_be_accepted_or_declined_at_same_time(self):
        for stance in ("愿意承办", "婉拒承办"):
            game = self.game()
            game.minutes -= 1
            game.world.people[self.who].location = DESK
            self.reply(game, stance)
            letter = game.contact.letters[-1]
            self.assertEqual(letter["reply_to"], 1)
            self.assertIn("最早20:08签完", letter["text"])
            self.assertIn("我愿意承办" if stance == "愿意承办" else "这项我不能接", letter["text"])
            self.assertFalse(game.pump.kit.worker)

    def test_late_can_offer_conditional_help_but_cannot_send_unqualified_promise(self):
        for stance in ("有条件愿意帮忙", "愿意承办"):
            game = self.game()
            game.world.people[self.who].location = DESK
            game.pump.kit.remember_due(game, self.who)
            game.world.people[self.who].location = game.pump.spec.site
            rows = self.reply(game, stance)
            for kind in ("action_input", "social_input"):
                view = json.loads(next(e for e in rows if e["event"] == kind)["messages"][-1]["content"])
                request = view["我的分工记录"]["收到的分工请求"][0]
                self.assertEqual(request["履约测算"]["判断"], "来不及")
            if stance == "有条件愿意帮忙":
                self.assertIn("如果能改期", game.contact.letters[-1]["text"])
            else:
                self.assertEqual(len(game.contact.letters), 1)
                self.assertEqual(rows[-1]["status"], "正文无效")

    def test_remembering_due_does_not_reveal_remote_signer(self):
        game = self.game()
        game.world.people[self.who].location = DESK
        game.pump.kit.remember_due(game, self.who)
        game.world.people[self.who].location = game.pump.spec.site
        before = estimate(game, self.who, "器材交接单")
        game.pump.kit.worker = "陈冬"
        game.pump.kit.signed = True
        self.assertEqual(estimate(game, self.who, "器材交接单"), before)

    def test_transit_finishes_before_return_trip(self):
        game = self.game()
        game.world.people[self.who].location = game.pump.spec.transit
        game.pump.travel[self.who] = game.minutes + 1
        v = estimate(game, self.who, "器材交接单")
        self.assertEqual((v["最早脱身"][-5:], v["路程分钟"], v["理论最早签完"][-5:]), ("20:07", 3, "20:13"))

    def test_mayor_receives_conditional_reply_on_real_mail_path(self):
        game = self.game()
        game.world.people[self.who].location = DESK
        game.pump.kit.remember_due(game, self.who)
        game.world.people[self.who].location = game.pump.spec.site
        game.respond = lambda _: "有条件愿意帮忙"
        reply = game.turn("给季师傅：你能核对器材交接单吗？")[self.who]
        self.assertIn("赶不上原期限", reply)
        self.assertIn("如果能改期", reply)
        self.assertEqual(game.mayor_mail[-1]["text"], reply)

    def test_only_a_shown_due_time_is_remembered(self):
        game = self.game()
        kit = game.pump.kit
        game.world.people[self.who].location = DESK
        self.assertNotIn("20:08", kit.observe(game, self.who))
        self.assertNotIn(self.who, kit.readers)
        self.reply(game, "婉拒承办")
        self.assertIn(self.who, kit.readers)
        game.world.people[self.who].location = game.pump.spec.site
        self.assertEqual(estimate(game, self.who, "器材交接单")["截止"][-5:], "20:08")

    def test_unopened_job_has_no_achievable_signing_time(self):
        game = Game(None, io.StringIO())
        v = estimate(game, "阿岚", "仪表读数")
        self.assertIsNone(v["最早签完"])
        self.assertNotIn("理论最早签完", v)
        self.assertEqual(v["判断"], "待核实")

    def test_finished_ticket_known_even_after_departure(self):
        game = self.game()
        game.ticket_watch.finished["雪莉"] = self.who
        game.world.people[self.who].location = game.pump.spec.site
        v = estimate(game, self.who, "雪莉的联班单")
        self.assertEqual(v["判断"], "已签或已由他人承办")
        self.assertIsNone(v["最早签完"])

    def test_in_transit_knows_future_leg_only(self):
        from bunker.simulation.work_account import timing_summary
        game = self.game()
        game.world.people[self.who].location = game.pump.spec.transit
        game.pump.travel[self.who] = game.minutes + 1
        v = estimate(game, self.who, "仪表读数")
        self.assertEqual(v["本人位置"], "去下层泵房途中")
        self.assertNotIn("我已在办理地点", timing_summary(v))
