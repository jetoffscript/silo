import unittest
from tempfile import TemporaryDirectory
from pathlib import Path

from bunker.pixel.campaign import Campaign
from bunker.pixel.server import Session


class SeedWork(unittest.TestCase):
    def test_work_orders_vary_and_restore_without_changing_the_water_draw(self):
        jobs = set()
        for seed in range(5):
            game = Campaign(seed, opening='seed', profiles='varied', map_version=3)
            game.act(dict(type='advance',target='day'))
            receipt = game.data['workIntake'][-1]
            jobs.add(receipt['job'])
            self.assertEqual(game.day, 2)
            self.assertEqual(game.today_work()[3], 2)
            copy = Campaign.restore(game.dump())
            for g in (copy, game):
                g.act(dict(type='advance',target='day'))
            self.assertEqual(copy.dump(), game.dump())
        self.assertGreater(len(jobs), 1)

    def test_seeded_world_can_inherit_all_three_physical_situations(self):
        openings = {Campaign(seed, opening="seed", profiles="varied", map_version=3).snapshot()["opening"]
                    for seed in range(32)}
        self.assertEqual(openings, {"oldworks", "routine", "rupture"})

    def test_profile_toggle_keeps_same_opening_and_job_rules(self):
        for seed in range(8):
            fixed, varied = (Campaign(seed,opening='seed',profiles=p,map_version=3)
                             for p in ('classic','varied'))
            self.assertEqual(fixed.opening, varied.opening)
            self.assertEqual(fixed.data['workIntake'], varied.data['workIntake'])
            self.assertEqual(fixed.starting_opening, varied.starting_opening)

    def test_alternate_world_retries_the_original_scenario(self):
        with TemporaryDirectory() as folder:
            session = Session(Path(folder)/"game.json", offline=True)
            session.action(dict(type='new',mode='campaign',opening='seed',seed=28,profiles='varied'))
            start = session.world.dump()
            self.assertIn('workIntake', start)
            session.action(dict(type='advance',target='day'))
            session.action(dict(type='retry'))
            self.assertEqual(start,session.world.dump())
