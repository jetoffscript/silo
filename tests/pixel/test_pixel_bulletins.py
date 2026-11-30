import unittest
from bunker.pixel.campaign import Campaign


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

    def test_an_inbox_question_cannot_teach_an_uninformed_resident_the_board_contents(self):
        g = Campaign(18, responder=lambda *args: '从社区垃圾分类板读到了。')
        g.act(dict(type='notice', postedAt='下层换班板', text='紫铜铃领用时画星。'))
        while g.hour < 14:
            g.act(dict(type='advance', target='step'))
        for name in ['苏牧','江柏']:
            g.act(dict(type='letter',to=name,text='你知道市长今天张贴的通告说了什么吗？'))
        g.act(dict(type='advance',target='step'))
        last = {e['from']: e for e in g.data['log'] if e.get('backend')=='本人记录'}
        self.assertIn('紫铜铃', last['苏牧']['text'])
        self.assertIn('下层换班板', last['苏牧']['text'])
        self.assertNotIn('紫铜铃', last['江柏']['text'])
        self.assertIn('没',last['江柏']['text'])
