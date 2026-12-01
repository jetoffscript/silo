from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bunker.pixel.campaign import Campaign
from bunker.pixel.server import Session


class ResidentProfiles(unittest.TestCase):
    def test_seeded_profiles_are_bounded_and_replayable(self):
        def cast(seed):
            return Campaign(seed, opening="photo", profiles="varied")
        a, b = cast(21), cast(22)
        self.assertEqual(a.dump(), cast(21).dump())
        self.assertEqual(a.dump(), Campaign.restore(a.dump()).dump())
        base = Campaign(21, opening="photo")
        for name, person in a.people.items():
            self.assertEqual(person["priority"], base.people[name]["priority"])
            for field in ("energy", "concern"):
                self.assertLessEqual(abs(person[field] - base.people[name][field]), 8)
        self.assertGreater(sum(p["concern"] != b.people[n]["concern"] for n,p in a.people.items()), 12)

    def test_some_neighbors_know_a_new_peer_and_can_name_them(self):
        game = Campaign(21, opening="routine", profiles="varied")
        classic = Campaign(21, opening="routine")
        connections = [(name, peer) for name, p in game.people.items()
                       for peer in p["trust"] if peer not in classic.people[name]["trust"]]
        self.assertTrue(connections)
        self.assertLessEqual(len(connections), len(game.people))
        for name, peer in connections:
            self.assertIn(name, game.people[peer]["trust"])
        sender = connections[0][0]
        reply = game.act(dict(type="letter", to=sender, text="你平常跟哪些居民比较熟？"))
        reply = game.act(dict(type="advance", target="step"))
        self.assertIn(connections[0][1], reply["inbox"][-1]["text"])

    def test_random_ten_day_entry_starts_in_the_mayors_chair(self):
        with TemporaryDirectory() as folder:
            session = Session(Path(folder) / "seat.json", offline=True)
            view = session.action(dict(type="new", mode="campaign", seed=31, profiles="varied"))
            self.assertEqual(view["perspective"], "mayor")
            with self.assertRaises(PermissionError):
                session.notebook("雪莉", session.rev)

    def test_new_retry_and_old_save(self):
        with TemporaryDirectory() as folder:
            s = Session(Path(folder) / "slot.json", offline=True)
            state = s.action(dict(type="new",mode="campaign",opening="photo",seed=44,profiles="varied"))
            self.assertEqual(state["profiles"], "varied")
            first = s.world.dump()
            s.action(dict(type="retry"))
            self.assertEqual(s.world.dump(), first)
            classic = Campaign(44,opening="photo").dump()
            classic.pop("profiles", None)
            self.assertEqual(Campaign.restore(classic).snapshot()["profiles"], "classic")
