import unittest

from bunker.pixel.campaign import Campaign
from tests.pixel.test_pixel_campaign import advance, order, until


class FilterWorkClock(unittest.TestCase):
    def preparation(self):
        world = Campaign(18)
        until(world, 6, 14)
        proposal = next(row for row in world.snapshot()['proposals'] if row['kind'] == 'filter')
        order(world, next(c['id'] for c in proposal['choices'] if c['decision']=='approved'))
        until(world, 6, 16)
        return world, proposal

    def test_a_real_hour_elapses_between_signing_at_the_canal_and_receiving_water(self):
        world, proposal = self.preparation()
        water = world.data['water']
        mid = advance(world)
        self.assertEqual(mid['time'], '17:00')
        self.assertEqual(world.data['water'],water)
        self.assertEqual(mid['proposals'][-1]['status'], 'working')
        self.assertEqual(world.people[proposal['helper']]['place'],'中层水渠')
        restored = Campaign.restore(world.dump())
        for game in (restored,world):
            advance(game)
            self.assertEqual(game.hour,18)
            self.assertEqual(game.data['water'],water+1)
            test = next(e for e in game.data['log'] if e.get('socialAction')=='filtered')
            hand = next(e for e in game.data['log'] if e['id']==test['because'])
            self.assertEqual((hand['time'],test['time']),('17:00','18:00'))
        self.assertEqual(restored.dump(),world.dump())

    def test_no_accepted_short_shift_does_not_add_a_clock_stop(self):
        world = Campaign(18)
        until(world,6,16)
        self.assertEqual(advance(world)['time'],'18:00')

    def test_an_old_outstanding_letter_keeps_its_promised_start_time(self):
        world, proposal = self.preparation()
        save = world.dump()
        record = next(r for r in save['relief'] if r.get('proposal') == proposal['source'])
        record.pop('startHour')
        world = Campaign.restore(save)
        water = world.data['water']
        self.assertEqual(advance(world)['time'],'18:00')
        self.assertEqual(world.snapshot()['proposals'][-1]['status'], 'working')
        self.assertEqual(world.data['water'],water)
        self.assertEqual(advance(world)['time'],'19:00')
        self.assertEqual(world.data['water'],water+1)
        self.assertEqual(world.snapshot()['proposals'][-1]['status'],'completed')

    def test_reassigning_an_occupied_filter_cannot_credit_two_crews(self):
        world,_ = self.preparation()
        advance(world)
        initial = world.data['water']
        order(world,'water')
        advance(world)
        self.assertEqual(world.data['water'],min(6,initial+3))
        self.assertEqual(world.snapshot()['proposals'][-1]['status'],'failed')
