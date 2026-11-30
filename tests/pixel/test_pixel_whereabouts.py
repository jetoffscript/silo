import unittest

from bunker.pixel.campaign import Campaign


class PersonalLocations(unittest.TestCase):
    def test_answer_the_morning_question_from_the_persons_own_stops(self):
        for order, expected in [(False,'中层水渠'),(True,'下层检修台')]:
            g = Campaign(404,opening='routine',map_version=3)
            if order:
                g.act(dict(type='order',id='one'))
            g.act(dict(type='advance'))
            g.responder = lambda *_: '我今天上午在泵房值班。'
            g.act(dict(type='letter',to='林禾',text='那你发给我的水渠请求，这事后来怎样？今天上午你在哪儿值班？'))
            g.act(dict(type='advance'))
            answer = g.snapshot()['inbox'][-1]
            self.assertIn('09:00',answer['text'])
            self.assertIn(expected,answer['text'].split('09:00')[-1])
            self.assertNotIn('在泵房值班',answer['text'])
            self.assertNotIn('12:00',answer['text'])
            self.assertEqual(answer['backend'],'本人记录')

    def test_restoring_a_legacy_world_cannot_invent_an_earlier_shift(self):
        g = Campaign(404)
        g.act(dict(type='advance',target='day'))
        old = g.dump()
        for p in old['people'].values():
            p.pop('whereabouts',None)
        g = Campaign.restore(old)
        g.act(dict(type='letter',to='林禾',text='你昨天上午在哪儿值班？'))
        g.act(dict(type='advance'))
        self.assertIn('没有',g.snapshot()['inbox'][-1]['text'])
        self.assertNotIn('昨天上午一直在',g.snapshot()['inbox'][-1]['text'])
