import io
import json
import unittest

from bunker.cli import Game
from bunker.simulation.world import ARCHIVIST, SHIRLEY, WORKER


class DispatchTests(unittest.TestCase):
    def new_shift(self, picks):
        self.log = io.StringIO()
        picks = iter(picks)

        def model(messages):
            if "次晨检修" in messages[0]["content"]:
                return next(picks)
            return "继续值班"

        g = Game(model, self.log)
        g.turn("给雪莉：私下的蓝钥匙；给农场值班员：暂缓张贴。")
        for _ in range(24):
            g.wait()
        g.turn("下一天")
        return g

    def until_closed(self, game):
        for _ in range(11):
            game.wait()

    def events(self, kind):
        return [e for e in map(json.loads, self.log.getvalue().splitlines()) if e["event"] == kind]

    def test_joint_reading_covers_three_jobs_with_two_actual_slots(self):
        g = self.new_shift(["出勤核对", "出勤核对", "索取读数", "分享读数"])
        self.assertIn("第 2 天 08:00", g.clock())
        g.turn("派工：机械部、IT部")
        self.until_closed(g)
        (result,) = self.events("dispatch_closed")
        self.assertEqual(result["attended"], [SHIRLEY, ARCHIVIST])
        self.assertEqual(set(result["completed"]), {SHIRLEY, ARCHIVIST, WORKER})
        self.assertEqual(result["shared_to"], WORKER)
        inquiry, reading = self.events("resident_message")[-2:]
        self.assertEqual((inquiry["sender"], inquiry["recipient"]), (WORKER, SHIRLEY))
        self.assertEqual((reading["sender"], reading["recipient"]), (SHIRLEY, WORKER))
        self.assertIn("W-07", reading["text"])
        self.assertNotIn("蓝钥匙", str([e for e in self.events("action_input") if e["resident"] != SHIRLEY]))
        self.assertNotIn("蓝钥匙", str(g.mayor_mail[-1]))
        self.assertIn("3/3", g.mayor_mail[-1]["text"])
        registry = g.world.people[ARCHIVIST].observations
        self.assertTrue(any("农场" in note and "留岗核对" in note for note in registry))
        self.assertFalse(any(inquiry["text"] in note for note in registry))

    def test_declining_visit_creates_no_reading_to_share(self):
        g = self.new_shift(["留岗", "出勤核对"])
        g.turn("派工：机械部、IT部")
        self.until_closed(g)
        (result,) = self.events("dispatch_closed")
        self.assertEqual(result["completed"], [ARCHIVIST])
        self.assertIsNone(result["shared_to"])
        self.assertFalse(self.events("resident_message"))

    def test_archives_cannot_use_a_water_reading_and_slots_cannot_be_double_booked(self):
        g = self.new_shift(["出勤核对", "出勤核对"])
        g.turn("派工：机械部、农场")
        with self.assertRaises(ValueError):
            g.turn("派工：机械部、IT部")
        self.until_closed(g)
        (result,) = self.events("dispatch_closed")
        self.assertEqual(result["completed"], [SHIRLEY, WORKER])
        self.assertFalse(self.events("resident_message"))
        self.assertEqual(len(self.events("dispatch_order")), 1)

    def test_refusing_to_share_keeps_the_third_job_open(self):
        g = self.new_shift(["出勤核对", "出勤核对", "索取读数", "保留读数"])
        g.turn("派工：农场、IT部")
        self.until_closed(g)
        (result,) = self.events("dispatch_closed")
        self.assertNotIn(SHIRLEY, result["completed"])
        self.assertIsNone(result["shared_to"])
        self.assertIn("保留", self.events("resident_message")[-1]["text"])

    def test_explicit_order_preserves_first_slot_and_rejects_duplicates_atomically(self):
        g = self.new_shift(["出勤核对", "出勤核对"])
        minute = g.minutes
        with self.assertRaisesRegex(ValueError, "不同"):
            g.turn("派工：农场、农场")
        self.assertFalse(g.dispatch.assigned)
        self.assertEqual(g.minutes, minute)
        g.turn("派工: IT部、农场")
        self.assertEqual(g.dispatch.assigned, [ARCHIVIST, WORKER])
        self.assertIn("08:05 档案值班员", g.mayor_mail[-1]["text"])

    def test_a_shared_reading_points_to_the_holders_decision(self):
        game=self.new_shift(["出勤核对", "出勤核对", "索取读数", "分享读数"])
        game.turn("派工：机械部、IT部")
        self.until_closed(game)
        choice=next(r for r in self.events("resident_decision") if r.get("occasion")=="次晨检修：回复同事")
        receipt=self.events("resident_message")[-1]
        self.assertEqual(receipt["decision_seq"],choice["seq"])
