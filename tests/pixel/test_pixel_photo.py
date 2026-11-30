from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bunker.pixel.campaign import Campaign
from bunker.pixel.server import Session


class Photograph(unittest.TestCase):
    def test_saved_morning_forks_without_crossing_evidence(self):
        with TemporaryDirectory() as folder:
            s = Session(Path(folder) / "slot.json", offline=True)
            act = lambda kind, **fields: s.action(dict(type=kind, **fields))
            act("new", mode="campaign", opening="photo", seed=18)
            act("save")
            for venue in ("archive", "canteen"):
                act("load")
                act("order", id="photo/" + venue)
                state = act("advance", target="day")
                self.assertEqual(state["time"], "18:00")
                self.assertTrue(
                    any(e.get("photo") == "receipt" for e in state["inbox"])
                )
                self.assertFalse(state["outcome"])
                self.assertFalse(act("order", id="photo/file")["outcome"])
                self.assertTrue(act("advance", target="shift")["outcome"])
                self.assertEqual(act("retry")["opening"], "photo")

    def test_carriers_and_evidence_vary(self):
        bearers, outcomes, speakers = set(), set(), set()
        for seed in range(32):
            g = Campaign(seed, opening="photo", map_version=3)
            g.act(dict(type="order", id="photo/archive"))
            s = g.act(dict(type="advance", target="day"))
            photo = g.data["photo"]
            bearers.add(photo["holder"])
            outcomes.add(photo["material"])
            speakers.add(tuple(photo["signed"]))
            seen = [
                e
                for e in s["events"]
                if e.get("photo") == "seen" and e["time"] == "18:00"
            ]
            if photo["material"] != "original":
                self.assertFalse(seen)
            for e in seen:
                self.assertEqual(e["place"], "上层档案室")
        self.assertGreater(len(bearers), 1)
        self.assertEqual(outcomes, {"original", "copy", "absent"})
        self.assertGreater(len(speakers), 1)

    def test_private_question_and_mayor_view_do_not_grant_eyesight(self):
        with TemporaryDirectory() as folder:
            s = Session(Path(folder) / "slot.json", offline=True)
            state = s.action(dict(type="new", mode="campaign", opening="photo", seed=2))
            self.assertFalse(any(e.get("photo") == "seen" for e in state["events"]))
            state = s.action(dict(type="letter", to="档案值班员", text="照片是谁告诉你的？"))
            self.assertIn("季师傅告诉我", state["inbox"][-1]["text"])
            s.action(dict(type="order", id="photo/archive"))
            state = s.action(dict(type="advance", target="shift"))
            self.assertFalse(any(e.get("photo") == "talk" for e in state["events"]))
            proof = s.action(dict(type="letter", to="档案值班员", text="这张照片核过背号吗？"))
            self.assertIn("冲印簿同批", proof["inbox"][-1]["text"])
            self.assertFalse(any(e.get("photo")=="published" for e in proof["board"]))
            closed = s.action(dict(type="order", id="photo/post"))
            self.assertTrue(any(e.get("photo")=="published" for e in closed["board"]))
