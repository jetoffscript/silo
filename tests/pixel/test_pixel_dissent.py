import unittest
from bunker.pixel.campaign import Campaign


def before_vote(seed=18):
    g=Campaign(seed,opening='routine',map_version=3)
    while (g.day,g.hour)!=(3,14):
        if g.hour==8:g.act(dict(type='order',id='extend'))
        g._step()
    return g


class ConditionalSignatures(unittest.TestCase):
    def test_unaddressed_neighbor_has_no_access_to_the_mayors_private_offer(self):
        g=before_vote()
        g.act(dict(type='letter',to='季师傅',text='季师傅，我答应你今天补休。'))
        g._step()
        choices=[e for e in g.data['log'] if e.get('civicChoice')]
        self.assertEqual({e['from'] for e in choices},{'季师傅'})
        for e in choices:
            self.assertLess(int(e['because'][1:]),int(e['id'][1:]))
            self.assertIn(e['because'],[m['source'] for m in g.people['季师傅']['memory']])

    def test_some_residents_wait_but_others_still_sign_the_same_day(self):
        result=set()
        for seed in range(8):
            g=before_vote(seed)
            for n in ('季师傅','阿岚','顾言'):
                g.act(dict(type='letter',to=n,text=f'{n}，我答应你今天补休。'))
            g._step()
            result.update(e['civicChoice'] for e in g.data['log'] if e.get('civicChoice'))
        self.assertEqual(result,{'wait','sign'})

    def test_no_promise_on_receipt_or_letter_about_another_resident(self):
        g=before_vote()
        g.act(dict(type='letter',to='阿岚',text='我答应季师傅今天补休。'))
        g._step()
        self.assertFalse(any(e.get('civicChoice') for e in g.data['log']))

    def test_a_previous_broken_word_needs_a_new_signed_handoff_to_restore_credibility(self):
        g=before_vote()
        name='顾言'
        note = g._letter(name,'市长','我等到交班，替班人没来。','promise_receipt',promiseKept=False)
        g._remember(name,'broken','亲自等到交班，补休落空。',note['id'])
        g.act(dict(type='letter',to=name,text='顾言，你今天补休。'))
        g._step()
        actual=next(e for e in g.data['log'] if e['from']==name and e.get('civicChoice'))
        self.assertEqual(actual['civicChoice'],'sign')
        self.assertEqual(actual.get('prior'),note['id'])
