import unittest
from bunker.pixel.campaign import Campaign
from bunker.pixel.perspective import mayor_view


class PhotoReceipt(unittest.TestCase):
    def evening(self, seed=2):
        g = Campaign(seed, opening="photo", map_version=3)
        g.act(dict(type="order", id="photo/archive"))
        g.act(dict(type="advance", target="shift"))
        return g.dump()

    def play(self, saved, choice, target="shift"):
        g = Campaign.restore(saved)
        g.act(dict(type="order", id="photo/" + choice))
        while not g.data["outcome"]:
            g.act(dict(type="advance", target=target))
        return g

    def test_scope_and_firsthand_sources(self):
        saved = self.evening()
        for choice in ("post", "file"):
            g = self.play(saved, choice)
            self.assertEqual((g.day, g.hour), (2, 18))
            events = g.data["log"]
            by_id = {e["id"]: e for e in events}
            reads = [e for e in events if e.get("photo") == "receipt_read"]
            self.assertEqual(bool(reads), choice == "post")
            for read in reads:
                self.assertTrue(read["place"].endswith("换班板"))
                self.assertEqual(by_id[read["because"]]["photo"], "published")
            for e in events:
                if e.get("photo") == "receipt_relay":
                    source = by_id[e["because"]]
                    self.assertIn(e["from"], (source["from"], source["to"]))
                if e["day"] == 2:
                    self.assertNotEqual(e.get("photo"), "seen")
            visible = mayor_view(g.snapshot())["events"]
            self.assertFalse(
                any(
                    e.get("photo") in ("receipt_read", "receipt_relay", "assessment")
                    for e in visible
                )
            )
            self.assertEqual(g.dump(), self.play(saved, choice, "step").dump())

    def test_step_stops_on_new_visible_events_and_keeps_quarter_hour_history(self):
        saved = self.evening()
        game = Campaign.restore(saved)
        game.act(dict(type="order", id="photo/post"))
        arrivals = []
        while not game.data["outcome"]:
            offset = len(game.data["log"])
            state = game.act(dict(type="advance", target="step"))
            new = game.data["log"][offset:]
            visible = mayor_view(dict(events=new))["events"]
            stops = {(e["day"], e["time"]) for e in visible}
            self.assertEqual(stops, {(state["day"], state["time"])} if visible else set())
            self.assertTrue(visible or state["outcome"])
            if not state["outcome"]:
                arrivals.append((state["time"], len([e for e in game.data["log"] if e.get("photo")=="receipt_read"])))
                resumed = Campaign.restore(game.dump())
                self.assertEqual(resumed.snapshot()["time"], state["time"])
                resumed.act(dict(type="advance", target="shift"))
                self.assertEqual(resumed.dump(), self.play(saved, "post").dump())
        reads = [e for e in game.data["log"] if e.get("photo")=="receipt_read"]
        self.assertGreater(len({e["time"] for e in reads}), 1)
        self.assertTrue(any(0 < count < len(reads) for _, count in arrivals))
        self.assertTrue(any(time[-2:] != "00" for time, _ in arrivals))
        for e in game.data["log"]:
            self.assertIn(e["time"][-2:], ("00", "15", "30", "45"))
        for person in game.people.values():
            minutes = [row["hour"] * 60 + row.get("minute", 0) for row in person["whereabouts"] if row["day"] == 2]
            self.assertEqual(minutes, list(range(8 * 60, 18 * 60 + 1, 15)))
        self.assertEqual(game.dump(), self.play(saved, "post").dump())

    def test_notice_during_first_mail_reaches_only_later_board_visitors(self):
        g = Campaign.restore(self.evening())
        g.act(dict(type="order", id="photo/post"))
        state = g.act(dict(type="advance", target="step"))
        self.assertEqual(state["inbox"][-1].get("photo"), "enquiry")
        earlier = {e["from"] for e in g.data["log"] if e.get("photo") == "receipt_read"}
        board = "下层换班板"
        notice = g.act(dict(type="notice", text="请留意回执缺了拍摄年月。", postedAt=board))["board"][-1]
        g.act(dict(type="advance", target="shift"))
        later = {e["from"] for e in g.data["log"] if e.get("photo") == "receipt_read"
                 and e["time"] > state["time"] and e["place"] == board}
        readers = {n for n, p in g.people.items() if notice["id"] in p["heard"]}
        self.assertTrue(later)
        self.assertEqual(readers, later)
        self.assertFalse(readers & earlier)

    def test_resuming_after_read_neither_repeats_nor_forgets_it(self):
        saved = self.evening()
        g = Campaign.restore(saved)
        g.act(dict(type="order", id="photo/post"))
        morning = g.act(dict(type="advance", target="day"))
        self.assertEqual((morning["day"], morning["time"]), (2, "08:00"))
        again = Campaign.restore(g.dump())
        again.act(dict(type="advance", target="shift"))
        self.assertEqual(again.dump(), self.play(saved, "post").dump())

    def test_old_completed_slot_keeps_its_filing_choice(self):
        for choice in ("post", "file"):
            g = Campaign.restore(self.evening())
            g.act(dict(type="order", id="photo/" + choice))
            old = g.dump()
            del old["photo"]["filing"]
            old["outcome"] = dict(
                title="旧照片已归档", won=True, text=old["photo"]["receipt"]
            )
            resumed = Campaign.restore(old)
            self.assertEqual(resumed.data["photo"]["filing"], choice)
            self.assertEqual(
                resumed.act(dict(type="advance", target="shift"))["day"], 2
            )
