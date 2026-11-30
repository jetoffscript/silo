import unittest

from bunker.pixel.campaign import Campaign


def rest(g):
    g.act(dict(type='order',id='rest'))
    g.act(dict(type='advance',target='shift'))
    return next(e for e in g.snapshot()['inbox'] if e.get('socialAction') == 'municipal_relief')


class MunicipalRest(unittest.TestCase):
    def test_empty_roster_and_personal_promise_have_distinct_receipts(self):
        start = Campaign(18,opening='routine')
        empty = rest(Campaign.restore(start.dump()))
        self.assertEqual(empty['assignments'],[])
        self.assertIn('无人',empty['text'])
        g = Campaign.restore(start.dump())
        g.act(dict(type='letter',to='林禾',text='林禾今日补休。'))
        label = next(o['label'] for o in g.snapshot()['orders'] if o['id']=='rest')
        for name in ('林禾','许澄'):
            self.assertIn(name,label)
        done = rest(g)
        self.assertEqual([(a['name'],a['helper']) for a in done['assignments']],[('林禾','许澄')])
        proof = g.data['log'][int(done['because'][1:])-1]
        self.assertEqual(proof['from'],'许澄')
        self.assertEqual(g.people['林禾']['shift'],'补休')

    def test_a_relief_worker_can_take_rest_but_cannot_cover_herself(self):
        g = Campaign(18)
        g.act(dict(type='letter',to='许澄',text='我答应你今天补休。'))
        done = rest(g)
        self.assertEqual([(a['name'],a['helper']) for a in done['assignments']],[('许澄','苏牧')])
        self.assertNotEqual(g.people['许澄']['place'],g.people['苏牧']['place'])
        other = Campaign(18)
        other.people['许澄']['energy'] = other.people['苏牧']['energy'] = 12
        other.act(dict(type='letter',to='林禾',text='我答应你今天补休。'))
        result = rest(other)
        self.assertEqual(result['assignments'],[])
        self.assertIn('林禾',result['text'])
