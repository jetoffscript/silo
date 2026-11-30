import io
import json
import unittest

from bunker.simulation.checkpoint import restore_data, snapshot
from bunker.simulation.game import Game
from bunker.simulation.night import DESK
from tests.simulation.test_after_account import at_account
from bunker.simulation.ticket_watch import HOME_START, LEAVE, RETURN, WAIT


class DeskMemoryTests(unittest.TestCase):
    def test_same_minute_new_mail_is_personal_and_consumed_once(self):
        def choose(messages):
            opts = json.loads(messages[-1]["content"])["可选行动"]
            return LEAVE if LEAVE in opts else WAIT
        game = at_account("保留三班", choose)
        game.world.private_message("阿岚", "林禾", "昨天的催办。", "私信")
        game.wait()
        w = game.ticket_watch
        self.assertNotIn(RETURN, w.menu(game,"林禾")[1])
        game.world.private_message("阿岚", "雪莉", "来看看交接台。", "私信")
        self.assertNotIn(RETURN, w.menu(game,"林禾")[1])
        game.world.private_message("阿岚", "林禾", "新到一条消息，请来核实。", "私信")
        other = Game(choose, io.StringIO())
        restore_data(other, snapshot(game))
        task, actions = other.ticket_watch.menu(other, "林禾")
        self.assertIn("新到一条消息",task)
        self.assertIn(RETURN,actions)
        other.ticket_watch.act(other,"林禾",[])
        self.assertNotIn(RETURN,other.ticket_watch.menu(other,"林禾")[1])
        self.assertNotEqual(other.world.people["林禾"].location, DESK)
        other.ticket_watch.home_work["林禾"] = other.minutes
        other.deliver_mayor_letter("林禾","请回来核对。")
        other.respond = lambda _: RETURN
        other.ticket_watch.act(other,"林禾",[])
        self.assertEqual(other.world.people["林禾"].location,DESK)
        self.assertNotIn("林禾",other.ticket_watch.home_work)

    def test_seeing_the_ledger_requires_presence_and_new_arrival_counts(self):
        game = at_account("保留三班", lambda msgs: RETURN if RETURN in json.loads(msgs[-1]["content"])["可选行动"] else WAIT)
        game.wait()
        self.assertEqual(game.world.people["顾言"].location,DESK)
        game.world.people["顾言"].location = "上层登记台"
        self.assertNotIn(RETURN, game.ticket_watch.menu(game,"顾言")[1])
        self.assertIn(HOME_START,game.ticket_watch.menu(game,"顾言")[1])

    def test_restore_rejects_stale_same_minute_and_already_considered_mail(self):
        game = at_account("保留三班", lambda _: WAIT)
        game.wait()
        game.world.private_message("阿岚", "林禾", "转交旧单", "私信")
        game.ticket_watch.observe_desk(game, "林禾")
        game.world.people["林禾"].location = "中层水渠"
        game.deliver_mayor_letter("林禾", "请重新核实。")
        good = snapshot(game)
        altered = snapshot(game)
        mem = altered["ticket_watch"]["clear_memory"]["林禾"]
        mem["pending"].insert(0,{"from":"阿岚","text":"转交旧单","minute":game.minutes})
        with self.assertRaises(ValueError):
            restore_data(Game(None,io.StringIO()), altered)
        game.ticket_watch.act(game,"林禾",[])
        altered = snapshot(game)
        altered["ticket_watch"]["clear_memory"]["林禾"]["pending"] = good["ticket_watch"]["clear_memory"]["林禾"]["pending"]
        with self.assertRaises(ValueError):
            restore_data(Game(None,io.StringIO()), altered)

    def test_clear_return_wording_moves_the_resident(self):
        game = at_account("保留三班", lambda _: "返回原岗值班")
        game.wait()
        self.assertEqual(game.world.people["林禾"].location, "中层水渠")
