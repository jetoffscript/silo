import unittest

from bunker.pixel.campaign import Campaign


def campaign_at(seed, day, hour=18):
    game = Campaign(seed, map_version=3)
    while (game.day, game.hour) != (day, hour):
        game._step()
    return game


class MissedWalkCheck(unittest.TestCase):
    def test_urgent_reading_survives_one_busy_evening_and_is_rechecked(self):
        game = campaign_at(0, 7)
        while game.hour != 20:
            game._step()
        person = game.people['周梨']
        pending = person['walkNews'].get('pending')
        self.assertIsNotNone(pending)
        self.assertEqual(pending['due'], 8)
        missed = game.data['log'][int(pending['deferred'][1:])-1]
        self.assertEqual(missed['walkAction'], 'deferred_check')
        restored = Campaign.restore(game.dump())
        for g in (game, restored):
            while (g.day, g.hour) != (8, 20):
                g._step()
            receipt = next(e for e in g.data['log'] if e.get('walkAction') == 'checked' and e.get('because') == missed['id'])
            self.assertEqual(receipt['from'], '周梨')
            self.assertEqual(receipt['place'], '中层水渠')
            self.assertEqual(receipt['observed'], g.data['water'])
        self.assertEqual(restored.dump(), game.dump())

    def test_routine_reading_does_not_displace_another_evening(self):
        game = campaign_at(1, 5)
        game._step()
        self.assertNotIn('pending', game.people['周梨']['walkNews'])
        close = next(e for e in reversed(game.data['log']) if e.get('walkAction')=='did_not_check')
        self.assertIn('红线', close['text'])

    def test_fresh_firsthand_reading_settles_plan_without_spare_trip(self):
        # This route produces a fresh witnessed meter reading after the original hearsay.
        game = campaign_at(12, 9)
        while game.hour != 20:
            game._step()
        resolution = next(e for e in game.data['log'] if e.get('walkAction') == 'already_checked')
        witness = resolution['from']
        seen = game.data['log'][int(resolution['evidence'][1:])-1]
        self.assertEqual(seen['place'], '中层水渠')
        self.assertIn(witness, (seen['from'], seen['to']))
        self.assertIn(seen['kind'], ('action', 'talk'))
        self.assertFalse(any(e.get('walkAction') == 'checked' and e.get('because') == resolution['because']
                             for e in game.data['log']))
        audience = {n for n,p in game.people.items() if any(m['source']==resolution['id'] for m in p['memory'])}
        self.assertEqual(audience, {witness})

    def test_a_resident_still_on_shift_next_evening_closes_without_fabricating_a_visit(self):
        game = campaign_at(13, 3)
        while game.hour != 20:
            game._step()
        decision = next(e for e in game.data['log'] if e.get('walkAction')=='did_not_check' and '改过一晚' in e['text'])
        original_deferral = game.data['log'][int(decision['because'][1:])-1]
        self.assertEqual(original_deferral['walkAction'], 'deferred_check')
        self.assertNotIn('pending', game.people[decision['from']]['walkNews'])
        self.assertEqual(decision['place'], '下层泵房')
