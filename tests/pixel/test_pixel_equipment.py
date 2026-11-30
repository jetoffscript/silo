import unittest

from bunker.pixel.campaign import Campaign
from tests.pixel.test_pixel_campaign import order, until


class WorkshopTests(unittest.TestCase):
    def test_finished_lamp_can_later_change_a_lighting_inspection(self):
        starting = Campaign(2).dump()
        original, extended = (Campaign.restore(starting) for _ in range(2))
        for game, instruction in ((original, 'one'), (extended, 'extend')):
            order(game, instruction)
            until(game, 3, 20)
        self.assertTrue(original.data['workshop'])
        self.assertFalse(extended.data['workshop'])
        saved = Campaign.restore(original.dump())
        for game in (saved, extended):
            until(game, 4, 9)
        signed = [e for e in saved.snapshot()['inbox'] if e.get('tag') == 'lamp_test']
        self.assertEqual(len(signed), 1)
        self.assertFalse(any(e.get('tag') == 'lamp_test' for e in extended.data['log']))
        by_id = {e['id']: e for e in saved.data['log']}
        tested = by_id[signed[0]['because']]
        pickup = by_id[tested['because']]
        self.assertEqual(pickup['because'], saved.data['workshop'][0]['source'])
        self.assertEqual((pickup['place'], tested['place']), ('下层工具间', '下层检修台'))
        self.assertIn('秦雨和江柏', signed[0]['text'])

    def test_old_world_does_not_invent_finished_equipment(self):
        game = Campaign(18)
        old = game.dump()
        old.pop('workshop', None)
        self.assertEqual(Campaign.restore(old).data['workshop'], [])
