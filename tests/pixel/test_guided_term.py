import unittest
from bunker.pixel.campaign import Campaign

class GuidedTerm(unittest.TestCase):
    def test_skip_protects_intro_and_stops_at_visible_incident(self):
        for mode, safe in [('tutorial', 2), ('formal', 1)]:
            game = Campaign(5, opening=mode, profiles='varied', map_version=3)
            game.act({'type':'advance','target':'incident'})
            self.assertGreater(game.day, safe)
            self.assertTrue(game.data['outcome'] or game.data['damage'] or game.data['petition'] or game.data['water'] <= 2)
