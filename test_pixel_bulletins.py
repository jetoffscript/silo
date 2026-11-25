import unittest
from pixel_campaign import Campaign


class Bulletins(unittest.TestCase):
    def test_board_selection_limits_firsthand_readers_by_actual_position(self):
        game = Campaign(18)
        game.act({'type':'notice','postedAt':'下层换班板','text':'机械部请核对今天的还休。'})
        post = game.data['log'][-1]['id']
        for _ in range(4):
            before = len(game.data['log'])
            game.act({'type':'advance','target':'step'})
            read = [e for e in game.data['log'][before:] if '读到市长署名' in e['text']]
            for e in read:
                self.assertEqual(e['place'],'下层换班板')
        self.assertTrue(any(post in p['heard'] for p in game.people.values()))
        self.assertFalse(all(post in p['heard'] for p in game.people.values()))

    def test_invalid_board_does_not_post(self):
        g = Campaign(18)
        before=g.dump()
        with self.assertRaises(ValueError):
            g.act({'type':'notice','postedAt':'任意地点','text':'核实'})
        self.assertEqual(before,g.dump())
