import io
import unittest

from bunker.simulation.game import Game
from bunker.simulation.checkpoint import snapshot, restore_data
from bunker.simulation.petition import INQUIRY


class Contacts(unittest.TestCase):
    def test_unknown_recipient_or_silence_never_sends(self):
        for answer in ("不寄信", "市长", "林禾和唐梅", "我去核实"):
            game = Game(lambda _: answer, io.StringIO(), free_contact=True)
            game.contact.offer(game, "唐梅", "待核对")
            self.assertEqual(game.contact.letters, [])

    def test_private_quote_cannot_create_official_petition(self):
        answers = iter(["农场值班员", INQUIRY])
        game = Game(lambda _: next(answers), io.StringIO(), free_contact=True)
        game.world.people["雪莉"].trust["农场值班员"] = 55
        game.contact.offer(game, "雪莉", "联系同事")
        other = Game(lambda _: "不寄信", io.StringIO())
        restore_data(other, snapshot(game))
        self.assertFalse(other.petition.asked)
        self.assertEqual(other.contact.letters[0]["text"], INQUIRY)

    def test_private_delivery_and_busy_recipient(self):
        answers = iter(["林禾", "我去核对水量读数。"])
        game = Game(lambda _: next(answers), io.StringIO(), free_contact=True)
        game.contact.offer(game, "唐梅", "水量读数待核对")
        self.assertEqual(len(game.contact.letters), 1)
        for name in game.world.people:
            self.assertEqual(bool(game.contact.local(name)), name in ("林禾", "唐梅"))
        game.minutes += 1
        game.pump.travel["林禾"] = game.minutes + 1
        game.contact.step(game)
        self.assertFalse(game.contact.letters[0]["handled"])
        game.pump.travel.clear()
        answers = iter(["唐梅", "我会去。"])
        game.respond = lambda _: next(answers)
        game.contact.step(game)
        self.assertEqual(len(game.contact.letters), 2)
        self.assertTrue(game.contact.letters[0]["handled"])
        self.assertEqual(game.contact.letters[1]["reply_to"], 1)
        self.assertFalse(game.pump.done)
        other = Game(lambda _: "沉默", io.StringIO())
        restore_data(other, snapshot(game))
        self.assertEqual(other.contact.letters, game.contact.letters)

    def test_every_resident_gets_an_opportunity_without_a_scripted_job(self):
        import json

        buf = io.StringIO()
        game = Game(lambda _: "不寄信", buf, free_contact=True)
        for minute in range(1, 121):
            game.minutes = minute
            game.contact.step(game)
        actors = [r["resident"] for r in map(json.loads, buf.getvalue().splitlines())
                  if r["event"] == "resident_decision" and r["occasion"] == "主动联系同事"]
        self.assertCountEqual(actors, game.world.people.keys())

    def test_farm_events_display_the_recorded_location(self):
        from bunker.tools.replay import timeline

        rows = [dict(event="pump_depart", resident="林禾", time="20:03", origin="交接台", site="中层苗圃"),
                dict(event="pump_start", resident="林禾", time="20:06", point="水量读数", location="中层苗圃")]
        self.assertTrue(all("中层苗圃" in line for line in timeline(rows, "林禾")))

    def test_reload_with_farm_worker_busy_and_reply_pending(self):
        from bunker.paths import ROOT
        from bunker.tools.replay import open_log, read_events
        from bunker.tools.reenact import RecordedModel, reenact

        path = ROOT / "examples/自主通信/2011-农场-开.jsonl.gz"
        with open_log(path) as f:
            rows = list(read_events(f))
        cut, _ = reenact(rows, until_minute=1859)
        self.assertEqual(cut.clock()[-5:], "20:04")
        self.assertTrue(any(not m["handled"] and m["recipient"] == "农场值班员" for m in cut.contact.letters))
        tape = RecordedModel([r for r in rows if r["time"] > cut.clock()])
        resumed = Game(tape, io.StringIO(), work_accounts=cut.work_accounts, decision_priorities=cut.decision_priorities,
                       threaded_replies=cut.threaded_replies)
        restore_data(resumed, snapshot(cut))
        for _ in range(8):
            resumed.wait()
        full, _ = reenact(rows)
        self.assertFalse(tape.calls)
        self.assertEqual(snapshot(resumed), snapshot(full))

    def test_controlled_thread_does_not_shift_unrelated_reply_seeds(self):
        game = Game(lambda _: "", io.StringIO(), free_contact=True)
        contact = game.contact
        contact.deliver(game, "陈冬", "季师傅", "请留台", "对照试验来信", controlled=True)
        contact.deliver(game, "顾言", "档案值班员", "请核实", "主动联系")
        contact.deliver(game, "季师傅", "陈冬", "收到", "自主回信", parent=1)
        contact.deliver(game, "林禾", "农场值班员", "值班安排？", "主动联系")
        self.assertEqual([contact.reply_seed_key(i) for i in range(5)], [0, "trial-1", 1, "trial-2", 2])
