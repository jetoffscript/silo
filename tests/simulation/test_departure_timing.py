import io
import json
import unittest

from bunker.simulation.game import Game
from bunker.simulation.kit_desk import KitSlip
from bunker.simulation.night import DESK


class DepartureTimingTests(unittest.TestCase):
    def decide(self, dept="机械部", *, go=True, informed=True, hidden_done=False):
        stream = io.StringIO()
        game = Game(None, stream, duty_site=dept)
        pump = game.pump
        spec = pump.spec
        person, peer = ("季师傅", "陈冬") if dept == "机械部" else ("林禾", "唐梅")
        now = game.minutes = 1858
        first, last = spec.points
        game.world.people[person].location = DESK
        pump.opened = now - 2
        pump.ready[person] = now
        pump.kit = KitSlip(now, material=spec.material)
        if hidden_done:
            pump.done[last] = [peer, now]
        if informed:
            pump.notices[person] = {"from": peer, "text": "进度通报", "done": [first],
                                    "assignment": {"point": last, "worker": peer, "start": now}}
        game.respond = lambda _: f"前往{spec.short}" if go else spec.check
        pump.act(game, person, [])
        rows = [json.loads(line) for line in stream.getvalue().splitlines()]
        decision = next(r for r in rows if r["event"] == "resident_decision")
        view = json.loads(rows[decision["input_seq"] - 1]["messages"][-1]["content"])
        return game, person, decision, view["出发前工时"]

    def test_both_departments_keep_both_real_actions(self):
        for dept in ("机械部", "农场"):
            for go in (True, False):
                game, person, decision, view = self.decide(dept, go=go)
                self.assertEqual(view["留台"]["最早签完"][-5:], "20:06")
                self.assertEqual(view["去巡检"]["抵达"][-5:], "20:06")
                self.assertEqual(view["即到即返"]["最早回台"][-5:], "20:09")
                self.assertEqual(view["即到即返"]["理论最早签完"][-5:], "20:12")
                self.assertEqual(view["即到即返"]["超过收单分钟"], 4)
                self.assertFalse(decision["fallback"])
                self.assertEqual(person in game.pump.travel, go)
                self.assertEqual(game.pump.kit.worker == person, not go)

    def test_remote_actions_follow_only_delivered_progress(self):
        _, _, _, before = self.decide()
        _, _, _, after = self.decide(hidden_done=True)
        self.assertEqual(before, after)
        points = before["去巡检"]["各项"]
        self.assertIn("通报已签", points["运行记录"])
        self.assertIn("20:05", points["仪表读数"])
        self.assertIn("陈冬", points["仪表读数"])
        _, _, _, uninformed = self.decide(informed=False, hidden_done=True)
        self.assertNotIn("陈冬", str(uninformed))
        self.assertIn("20:08", uninformed["去巡检"]["各项"]["仪表读数"])
