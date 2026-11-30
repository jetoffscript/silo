import io
import json
import unittest
from bunker.paths import ROOT

from bunker.simulation.checkpoint import restore, restore_data, snapshot
from bunker.simulation.game import Game
from bunker.simulation.term import ONE, THREE

SAVE = ROOT / "examples/排班期限/排班前.save.json"


def start(order, choose):
    def respond(messages):
        view = json.loads(messages[-1]["content"])
        name = messages[0]["content"].split("，")[0][2:]
        return choose(name, view["可选行动"])
    game = Game(respond, io.StringIO())
    restore(game, SAVE)
    game.decision_seed = None
    game.turn(order)
    while game.clock() != "第 2 天 20:01":
        game.wait()
    return game


class PumpRoundTests(unittest.TestCase):
    def test_two_signed_two_minute_jobs_and_midway_restore(self):
        def choose(name, options):
            for a in ("核对运行记录", "核对仪表读数", "前往泵房", "返回原岗"):
                if a in options:
                    return a
            return options[-1]
        game = start(ONE, choose)
        for _ in range(11):
            other = Game(game.respond, io.StringIO())
            restore_data(other, snapshot(game))
            game.wait()
            other.wait()
            self.assertEqual(snapshot(game), snapshot(other))
        self.assertEqual(len(game.pump.done), 2)
        self.assertTrue(all(end <= game.pump.deadline for _, end in game.pump.done.values()))
        rows = list(map(json.loads,game.log.getvalue().splitlines()))
        for entry in (r for r in rows if r["event"] == "pump_entry"):
            self.assertEqual(entry["minutes_worked"], 2)

    def test_requests_do_not_grant_time_or_perform_work(self):
        def choose(name, options):
            for a in ("请季师傅支援", "向市长申请延期", "留在原岗", "暂候"):
                if a in options:
                    return a
            return options[-1]
        game = start(THREE, choose)
        while game.clock() != "第 2 天 20:12":
            game.wait()
        self.assertTrue(game.pump.requests)
        self.assertFalse(game.pump.done)
        self.assertTrue(game.pump.closed)
        self.assertEqual(game.pump.deadline, game.pump.opened + 7)
        self.assertIn("未完成",game.mayor_mail[-1]["text"])

    def test_travel_and_onsite_work_reserve_the_workers_time(self):
        def choose(name, options):
            for action in ("核对运行记录", "前往泵房", "到联班岗位", "暂候"):
                if action in options:
                    return action
            return options[-1]
        game = start(THREE, choose)
        while game.clock() != "第 2 天 20:03":
            game.wait()
        traveler = next(iter(game.pump.travel))
        game.night.appointments[traveler] = game.minutes + 1
        game.wait()
        self.assertIn(traveler, game.night.appointments)
        game.wait()
        game.wait()
        rows = list(map(json.loads, game.log.getvalue().splitlines()))
        view, = [r for r in rows if r["event"] == "action_input" and r["resident"] == traveler
                 and r["time"] == "第 2 天 20:06" and "核对排班的空档" in r["messages"][-1]["content"]]
        self.assertIn("在下层泵房", view["messages"][-1]["content"])

    def test_mayor_can_approve_and_restore_the_extended_deadline(self):
        def choose(name, options):
            for action in ("向市长申请延期", "暂候", "到联班岗位"):
                if action in options:
                    return action
            return options[-1]
        game = start(THREE, choose)
        while not game.pump.requests and game.minutes < game.pump.deadline:
            game.wait()
        from bunker.simulation.pump_round import EXTEND
        self.assertIn(EXTEND, game.council_orders())
        original = game.pump.deadline
        game.turn(EXTEND)
        other = Game(game.respond, io.StringIO())
        restore_data(other, snapshot(game))
        self.assertEqual(other.pump.deadline, original + 4)
        self.assertEqual(set(other.pump.ready), {m["to"] for m in other.mayor_mail if m["kind"] == "pump_ruling"})

    def test_checkpoint_rejects_signatures_without_onsite_work(self):
        game = start(THREE, lambda name, options: "暂候" if "暂候" in options else options[-1])
        game.wait()
        game.wait()
        bad = snapshot(game)
        bad["pump"]["done"] = {point: ["季师傅", game.minutes] for point in ("运行记录", "仪表读数")}
        bad["pump"]["closed"] = True
        with self.assertRaises(ValueError):
            restore_data(Game(None, io.StringIO()), bad)

    def test_private_call_for_help_reaches_only_the_addressee(self):
        def choose(name, options):
            if name == "季师傅" and "请阿岚支援" in options:
                return "请阿岚支援"
            for action in ("暂候", "到联班岗位"):
                if action in options:
                    return action
            return options[-1]
        game = start(ONE, choose)
        for _ in range(5):
            game.wait()
        message = game.pump.notices["阿岚"]["text"]
        rows = list(map(json.loads, game.log.getvalue().splitlines()))
        from bunker.tools.replay import timeline
        self.assertTrue(any(message in s for s in timeline(rows, "阿岚")))
        self.assertFalse(any(message in s for s in timeline(rows, "陈冬")))
        self.assertFalse(any(message in s for s in timeline(rows, "市长")))
        self.assertEqual(game.pump.helped, {"季师傅": ["阿岚"]})
        self.assertFalse(game.pump.done)
        restored = Game(None, io.StringIO())
        restore_data(restored, snapshot(game))
        self.assertEqual(restored.pump.notices, game.pump.notices)

    def test_late_signature_does_not_erase_the_deadline_receipt(self):
        checks = []
        def choose(name, options):
            if name == "陈冬" and "暂候" in options:
                checks.append(name)
                if len(checks) > 2:
                    for action in ("核对运行记录", "核对仪表读数"):
                        if action in options:
                            return action
            for action in ("暂候", "返回原岗"):
                if action in options:
                    return action
            return options[-1]
        game = start(ONE, choose)
        while game.clock() != "第 2 天 20:12":
            game.wait()
        receipts = [r for r in map(json.loads, game.log.getvalue().splitlines())
                    if r["event"] == "world_report" and r["source"] == "泵房巡检回执"]
        self.assertEqual([r["time"][-5:] for r in receipts], ["20:08", "20:09"])
        self.assertIn("仪表读数：未完成", receipts[0]["text"])
        self.assertIn("逾期补齐", receipts[1]["text"])

    def test_first_signature_can_be_shared_before_departure_or_kept_private(self):
        for choice, expected in (
            ("告诉季师傅", {"季师傅"}), ("告诉阿岚", {"阿岚"}),
            ("告诉其他承办人", {"季师傅","阿岚"}), ("告诉市长", {"市长"}), ("暂不通报", set()),
        ):
            with self.subTest(choice=choice):
                reports = []
                def choose(name, options):
                    if "暂不通报" in options:
                        reports.append(name)
                        return choice
                    for action in ("核对运行记录", "核对仪表读数", "前往泵房", "到联班岗位"):
                        if action in options:
                            return action
                    return options[-1]

                game = start(THREE, choose)
                for _ in range(5):
                    game.wait()
                self.assertEqual(reports, ["陈冬"])
                rows = list(map(json.loads, game.log.getvalue().splitlines()))
                deliveries = [r for r in rows if r.get("source") == "泵房巡检进度"]
                self.assertEqual({r["recipient"] for r in deliveries}, expected)
                self.assertEqual(len(deliveries), len(expected))
                for n in ("季师傅", "阿岚"):
                    view = next(r for r in rows if r["event"] == "pump_view" and r["resident"] == n)
                    self.assertEqual(view["known_done"], ["运行记录"] if n in expected else [])
                    self.assertTrue(all(r["seq"] < view["seq"] for r in deliveries))
                restored = Game(None,io.StringIO())
                restore_data(restored, snapshot(game))
                self.assertEqual(snapshot(restored), snapshot(game))

    def test_substitute_signer_may_report_and_recipient_can_stay(self):
        def choose(name, options):
            if "暂不通报" in options:
                return "告诉阿岚"
            if name == "季师傅":
                for action in ("核对仪表读数", "前往泵房", "返回原岗"):
                    if action in options:
                        return action
            return "暂候" if "暂候" in options else options[-1]
        game = start(ONE, choose)
        while game.clock() != "第 2 天 20:12":
            game.wait()
        rows = list(map(json.loads,game.log.getvalue().splitlines()))
        letters = [r for r in rows if r.get("source") == "泵房巡检进度"]
        self.assertEqual([(r["sender"],r["recipient"]) for r in letters], [("季师傅","阿岚")])
        self.assertFalse(any(r["event"] == "pump_depart" and r["resident"] == "阿岚" for r in rows))

    def test_signer_decides_before_mailing_and_only_addressee_knows_assignment(self):
        for take in (True, False):
            with self.subTest(take=take):
                def choose(name, options):
                    if "暂不通报" in options:
                        return "告诉季师傅"
                    if name == "陈冬" and "核对运行记录" not in options and "核对仪表读数" in options:
                        return "核对仪表读数" if take else "暂候"
                    for action in ("核对运行记录", "到联班岗位", "暂候"):
                        if action in options:
                            return action
                    return options[-1]
                game = start(THREE, choose)
                game.wait()
                game.wait()
                rows = list(map(json.loads, game.log.getvalue().splitlines()))
                signed = next(r for r in rows if r["event"] == "pump_entry")
                decisions = [r for r in rows if r["event"] == "resident_decision"
                             and r["resident"] == "陈冬" and r["seq"] > signed["seq"]]
                self.assertEqual([r["occasion"] for r in decisions], ["泵房限时巡检", "签后通报巡检进度"])
                letter, = [r for r in rows if r.get("source") == "泵房巡检进度"]
                self.assertIn("已经接手仪表读数" if take else "仪表读数目前无人接手", letter["text"])
                for n in ("季师傅", "阿岚"):
                    v = next(r for r in rows if r["event"] == "pump_view" and r["resident"] == n)
                    self.assertLess(letter["seq"], v["seq"])
                    self.assertEqual("仪表读数" not in v["available"], take and n == "季师傅")
                    self.assertEqual(letter["text"] in v["evidence"], n == "季师傅")
                self.assertEqual(game.pump.active.get("仪表读数"), ["陈冬", game.minutes] if take else None)
                clone = Game(game.respond, io.StringIO())
                restore_data(clone, snapshot(game))
                for _ in range(3):
                    game.wait()
                    clone.wait()
                self.assertEqual(snapshot(clone), snapshot(game))

    def test_recipient_does_not_infer_signature_at_reported_finish_time(self):
        def choose(name, options):
            if "暂不通报" in options:
                return "告诉季师傅"
            if name == "陈冬":
                for action in ("核对运行记录", "核对仪表读数"):
                    if action in options:
                        return action
            for action in ("到联班岗位", "暂候"):
                if action in options:
                    return action
            return options[-1]
        game = start(ONE, choose)
        game.wait()
        game.wait()
        self.assertIn("assignment", game.pump.notices["季师傅"])
        game.world.people["陈冬"].location = "中层联班交接台"
        game.wait()
        game.wait()
        rows = list(map(json.loads, game.log.getvalue().splitlines()))
        view, = [r for r in rows if r["event"] == "pump_view" and r["resident"] == "季师傅"
                 and r["time"] == "第 2 天 20:05"]
        self.assertEqual(view["known_done"], ["运行记录"])
        self.assertIn("仪表读数", view["available"])
        self.assertIn("没有收到签字确认", view["evidence"])
        self.assertNotIn("中断", view["evidence"])

    def test_same_desk_slip_can_be_done_by_either_worker_or_go_unsigned(self):
        for volunteer in ("季师傅", "阿岚", None):
            with self.subTest(volunteer=volunteer):
                def choose(name, options):
                    if name == volunteer and "核对器材交接单" in options:
                        return "核对器材交接单"
                    for action in ("核对运行记录", "核对仪表读数", "告诉季师傅", "前往泵房", "到联班岗位"):
                        if action in options:
                            return action
                    return options[-1]

                game = start(ONE, choose)
                while game.clock() != "第 2 天 20:12":
                    other = Game(game.respond, io.StringIO())
                    restore_data(other, snapshot(game))
                    game.wait()
                    other.wait()
                    self.assertEqual(snapshot(other), snapshot(game))
                rows = list(map(json.loads, game.log.getvalue().splitlines()))
                receipts = [r for r in rows if r.get("source") == "器材交接回执" and r["event"] == "world_report"]
                self.assertEqual(len(receipts), 1)
                self.assertTrue(receipts[0]["time"].endswith("20:08"))
                signed = [r for r in rows if r["event"] == "kit_signed"]
                self.assertEqual([r["resident"] for r in signed], [volunteer] if volunteer else [])
                self.assertIn(volunteer or "未签", receipts[0]["text"])
                if volunteer:
                    self.assertTrue(signed[0]["time"].endswith("20:06"))
                    self.assertFalse(any(r["event"] == "pump_depart" and r["resident"] == volunteer for r in rows))

    def test_desk_document_can_still_be_signed_after_pump_closure(self):
        checks = []
        def choose(name, options):
            if name == "季师傅" and "核对器材交接单" in options:
                checks.append(name)
                return "暂候" if len(checks) == 1 else "核对器材交接单"
            for action in ("核对运行记录","核对仪表读数","告诉季师傅","到联班岗位","暂候"):
                if action in options:
                    return action
            return options[-1]
        game = start(ONE, choose)
        while game.clock() != "第 2 天 20:12":
            game.wait()
        rows = list(map(json.loads, game.log.getvalue().splitlines()))
        action, = [r for r in rows if r["event"] == "kit_start"]
        signed, = [r for r in rows if r["event"] == "kit_signed"]
        receipt, = [r for r in rows if r.get("source") == "器材交接回执"]
        pump, = [r for r in rows if r.get("source") == "泵房巡检回执"]
        self.assertLess(pump["seq"], action["seq"])
        self.assertEqual(action["time"][-5:], "20:05")
        self.assertEqual(signed["time"][-5:], "20:08")
        self.assertLess(signed["seq"], receipt["seq"])
        self.assertIn("季师傅", receipt["text"])

    def test_interrupted_kit_check_cannot_earn_a_signature(self):
        def choose(name, options):
            for action in ("核对器材交接单", "到联班岗位", "暂候"):
                if action in options:
                    return action
            return options[-1]
        game = start(THREE, choose)
        while game.clock() != "第 2 天 20:03":
            game.wait()
        first = game.pump.kit.worker
        self.assertTrue(game.pump.occupied(first))
        game.world.people[first].location = "机械部"
        while game.clock() != "第 2 天 20:08":
            game.wait()
        rows = list(map(json.loads, game.log.getvalue().splitlines()))
        signed, = [r for r in rows if r["event"] == "kit_signed"]
        self.assertNotEqual(signed["resident"], first)
        self.assertTrue(any(r["event"] == "kit_interrupted" and r["resident"] == first for r in rows))

    def test_restore_rejects_kit_ledger_that_contradicts_mayors_receipt(self):
        def choose(name, options):
            for action in ("核对器材交接单", "到联班岗位", "暂候"):
                if action in options:
                    return action
            return options[-1]
        game = start(ONE, choose)
        while game.clock() != "第 2 天 20:08":
            game.wait()
        bad = snapshot(game)
        bad["pump"]["kit"].update(worker="", start=-1, signed=False)
        with self.assertRaises(ValueError):
            restore_data(Game(None, io.StringIO()), bad)
