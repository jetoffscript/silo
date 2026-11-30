import io
import json
import unittest

from bunker.simulation.checkpoint import restore, restore_data, snapshot
from bunker.simulation.game import Game
from bunker.simulation.revision import AMEND
from tests.simulation.test_revision import ARCHIVE


def before_handover(choose):
    def respond(messages):
        view = json.loads(messages[-1]["content"])
        name = messages[0]["content"].split("，")[0][2:]
        options = view["可选行动"]
        if "到联班岗位" in options:
            return "返回原岗" if name == "顾言" else "到联班岗位"
        return choose(name, options)

    game = Game(respond, io.StringIO())
    restore(game, ARCHIVE)
    game.decision_seed = None
    game.turn(AMEND)
    while not game.revision.attendance:
        game.wait()
    return game


class DeskShiftTests(unittest.TestCase):
    def test_two_sides_one_ticket_and_work_is_separate_from_receiving(self):
        def choose(name, options):
            if "交单后回原岗" in options:
                return "交单后回原岗" if name == "雪莉" else "交单后留下接班"
            if "接雪莉的班" in options:
                return "接雪莉的班"
            if "续办自己的班" in options:
                return "续办自己的班"
            if "登记首笔工作" in options:
                return "暂缓开工" if name == "农场值班员" else "登记首笔工作"
            return options[-1]

        game = before_handover(choose)
        for _ in range(3):
            resumed = Game(game.respond, io.StringIO())
            restore_data(resumed, snapshot(game))
            game.wait()
            resumed.wait()
            self.assertEqual(snapshot(game), snapshot(resumed))

        desk = game.desk_shift
        self.assertEqual(desk.claims["雪莉"], "季师傅")
        self.assertEqual(len(set(desk.claims.values())), len(desk.claims))
        self.assertEqual(desk.working["季师傅"], "雪莉")
        self.assertEqual(desk.working["雪莉"], "原岗")
        self.assertEqual(desk.working["顾言"], "原岗")
        self.assertNotIn("农场值班员", desk.working)
        self.assertEqual(game.world.people["雪莉"].location, "机械部")
        self.assertIn("首笔工作", game.mayor_mail[-1]["text"])

    def test_everyone_can_leave_slips_unclaimed_and_delay_work(self):
        def choose(name, options):
            if "交单后回原岗" in options:
                return "暂缓交单" if name == "阿岚" else "交单后回原岗"
            return options[-1]

        game = before_handover(choose)
        for _ in range(3):
            game.wait()
        desk = game.desk_shift
        self.assertFalse(desk.claims)
        self.assertFalse(desk.working)
        self.assertEqual(game.world.people["阿岚"].location, "中层联班交接台")
        self.assertNotIn("阿岚", desk.routes)
        self.assertIn("上一班未交单：阿岚。", game.mayor_mail[-2]["text"])
        before = list(game.mayor_mail)
        game.wait()
        self.assertEqual(game.mayor_mail, before)

    def test_job_requires_physical_presence_and_an_unambiguous_choice(self):
        def choose(name, options):
            if "交单后回原岗" in options:
                return "交单后留接班" if name == "农场值班员" else "没想好"
            if "续办自己的班" in options:
                return "续办自己的班"
            return options[0] if "登记首笔工作" in options else options[-1]

        game = before_handover(choose)
        game.wait()
        resumed = Game(game.respond, io.StringIO())
        restore_data(resumed, snapshot(game))
        self.assertEqual(resumed.desk_shift.intents["雪莉"], "暂缓交单")
        self.assertEqual(resumed.desk_shift.intents["农场值班员"], "交单后留下接班")
        resumed.wait()
        self.assertEqual(resumed.desk_shift.claims["农场值班员"], "农场值班员")
        resumed.world.people["农场值班员"].location = "农场门口"
        resumed.wait()
        self.assertNotIn("农场值班员", resumed.desk_shift.working)
