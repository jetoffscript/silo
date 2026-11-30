import unittest

from bunker.pixel.campaign import Campaign
from tests.pixel.test_pixel_campaign import advance, order, until


class WaterWorkTests(unittest.TestCase):
    def test_two_workers_spend_real_energy_at_site_and_order_forecasts_the_job(self):
        game = Campaign(18)
        until(game, 1, 12)
        preview = next(o for o in game.snapshot()['orders'] if o['id'] == 'water')
        self.assertIn('精力', preview['label'])
        self.assertIn('3格', preview['label'])
        people = ('苏牧', '许澄')
        before = {n: game.people[n]['energy'] for n in people}
        order(game, 'water')
        self.assertEqual({n: game.people[n]['energy'] for n in people}, before)
        advance(game)
        proof = next(e for e in game.data['log'] if e.get('socialAction') == 'formal_water')
        self.assertEqual((proof['added'], tuple(proof['crew'])), (3, people))
        for n in people:
            self.assertLess(game.people[n]['energy'], before[n])
            event = next(e for e in game.data['log'] if e['id'] == proof['work'][n])
            self.assertEqual((event['from'], event['place'], event['time']), (n, '中层水渠', '14:00'))
            self.assertTrue(
                any(m['source'] == event['id'] and m['basis'] == '亲历' for m in game.people[n]['memory'])
            )
            order_record = next(e for e in game.data['log'] if e['id'] == event['because'])
            self.assertEqual(order_record.get('supportOrder'), 'water')
            self.assertIn('精力', order_record['text'])
        self.assertEqual(game.dump(), Campaign.restore(game.dump()).dump())

    def test_tired_or_busy_resident_cannot_be_counted_for_bypass_and_replays_once(self):
        source = Campaign(18)
        until(source, 1, 16)
        for able, added in ((1, 1), (0, 0)):
            with self.subTest(able=able):
                game = Campaign.restore(source.dump())
                game.people['苏牧']['energy'] = 30
                if not able:
                    game.people['许澄']['shift'] = '复测'
                before = game.people['苏牧']['energy']
                stock = game.data['water']
                offered = next(o for o in game.snapshot()['orders'] if o['id'] == 'water')
                self.assertIn(str(added) + '格', offered['label'])
                order(game, 'water')
                saved = game.dump()
                for b in (game, Campaign.restore(saved)):
                    advance(b, 'shift')
                    (proof,) = [e for e in b.data['log'] if e.get('socialAction') == 'formal_water']
                    self.assertEqual(len(proof['crew']), able)
                    self.assertEqual(proof['added'], added)
                    self.assertEqual(b.data['water'], min(6, stock + added))
                    self.assertEqual(b.people['苏牧']['energy'], before)
                    if able:
                        self.assertEqual(b.people['许澄']['shift'], '清渠')
                    else:
                        self.assertEqual(b.people['许澄']['shift'], '复测')

    def test_emergency_opening_still_has_a_full_first_shift(self):
        g = Campaign(23)
        order(g, 'water')
        until(g, 1, 14)
        self.assertFalse(g.data['damage']['active'])
        full = next(e for e in g.data['log'] if e.get('socialAction') == 'formal_water')
        self.assertEqual(full['added'], 3)
        self.assertEqual(len(full['crew']), 2)

    def test_skipping_one_full_tank_day_keeps_two_workers_ready_for_the_next_shift(self):
        g = Campaign(18)
        for day in (1, 2, 3):
            order(g, 'one')
            order(g, 'water')
            advance(g, 'day')
        self.assertEqual((g.day, g.hour, g.data['water']), (4, 8, 6))
        before = g.dump()
        for dispatch, expected in ((True, 1), (False, 3)):
            branch = Campaign.restore(before)
            order(branch, 'one')
            if dispatch:
                order(branch, 'water')
            advance(branch, 'day')
            shown = next(o['label'] for o in branch._orders() if o['id'] == 'water')
            self.assertIn(str(expected) + '格', shown)
            order(branch, 'one')
            order(branch, 'water')
            until(branch, 5, 14)
            actual = next(
                e for e in branch.data['log'] if e['day'] == 5 and e.get('socialAction') == 'formal_water'
            )
            self.assertEqual(actual['added'], expected)
            self.assertGreater(branch.data['water'], 0)

    def test_an_empty_formal_roster_cannot_cancel_a_real_short_shift(self):
        g = Campaign(18)
        until(g, 6, 14)
        p = next(r for r in g.snapshot()['proposals'] if r.get('kind') == 'filter')
        order(g, next(c['id'] for c in p['choices'] if c['decision'] == 'approved'))
        g.people['苏牧']['energy'] = g.people['许澄']['energy'] = 30
        saved = g.dump()
        for issuing_hour in (16, 17):
            branch = Campaign.restore(saved)
            until(branch, 6, issuing_hour)
            stock = branch.data['water']
            order(branch, 'water')
            advance(branch, 'shift')
            short = next(r for r in branch.data['relief'] if r.get('kind') == 'filter' and r['due'] == 6)
            self.assertEqual(short['status'], 'done')
            formal = next(e for e in branch.data['log'] if e.get('socialAction') == 'formal_water')
            self.assertEqual((formal['crew'], formal['added']), ([], 0))
            self.assertEqual(branch.data['water'], stock + 1)

    def test_daytime_empty_dispatch_leaves_the_inlet_open_for_a_local_offer(self):
        g = Campaign(18)
        until(g, 6, 8)
        for name in ('苏牧', '许澄'):
            g.people[name]['energy'] = 30
        order(g, 'water')
        until(g, 6, 14)
        self.assertTrue(any(p.get('kind') == 'filter' and p['day'] == 6 for p in g.snapshot()['proposals']))

    def test_daytime_work_can_exhaust_a_worker_before_their_existing_evening_date(self):
        g = Campaign(0)
        for day in (1, 2):
            order(g, 'one')
            order(g, 'water')
            advance(g, 'day')
        order(g, 'one')
        until(g, 3, 12)
        self.assertEqual(g.people['苏牧']['plan']['other'], '唐梅')
        saved = g.dump()
        for water in (True, False):
            branch = Campaign.restore(saved)
            if water:
                order(branch, 'water')
            until(branch, 3, 20)
            own = [m for m in branch.people['苏牧']['memory'] if m['day'] == 3]
            self.assertEqual(any(m['tag'] == 'arrived' and '唐梅' in m['text'] for m in own), not water)
            self.assertEqual(any(m['tag'] == 'sent:missed' and '走不动' in m['text'] for m in own), water)


if __name__ == '__main__':
    unittest.main()
