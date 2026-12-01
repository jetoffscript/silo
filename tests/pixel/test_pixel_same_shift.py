import unittest

from bunker.pixel.campaign import Campaign
from bunker.pixel.society import dealing


def rotate_to(g, day, hour):
    while (g.day,g.hour)<(day,hour) and not g.data['outcome']:
        if g.hour==8:
            g._order('extend' if g.day in (1,4,7) else 'rest' if g.day in (3,6,9) else 'one')
        g._step()


class SameShift(unittest.TestCase):
    def test_one_signed_handover_fulfills_the_matching_private_and_municipal_shift(self):
        g=Campaign(18,map_version=3)
        rotate_to(g,3,16)
        payer=g.people['季师傅']
        debt=payer['debt']
        trust=payer['trust'].get('苏牧',50)
        request=next(r for r in g.data['relief'] if r.get('requester')=='季师傅' and r.get('helper')=='苏牧' and r['due']==3)
        self.assertEqual(request['status'],'signed')
        g._step()
        self.assertEqual(request['status'],'done')
        self.assertEqual(payer['debt'],debt-1)
        self.assertEqual(payer['trust']['苏牧'],trust+6)
        proof=g.data['log'][int(request['proof'][1:])-1]
        self.assertEqual(proof['from'],'苏牧')
        self.assertEqual(proof['because'],request['reply'])
        municipal=next(e for e in g.data['log'] if e['day']==3 and e.get('socialAction')=='municipal_relief')
        self.assertTrue(any(a['source']==proof['id'] for a in municipal['assignments']))
        self.assertIn('市政派出的替班员未接',municipal['text'])
        self.assertEqual(sum(e.get('because')==request['reply'] for e in g.data['log']),1)
        remembered=dealing(payer,'苏牧')
        self.assertEqual(remembered[:2],('kept','替班'))
        self.assertEqual(remembered[2]['place'],proof['place'])
        paid=g.data['log'][int(remembered[2]['source'][1:])-1]
        self.assertEqual(paid['because'],proof['id'])
        self.assertEqual(payer['place'],'下层休息室')

    def test_municipal_cover_by_another_person_cannot_fulfill_the_signed_promise(self):
        g=Campaign(0,map_version=3)
        rotate_to(g,3,18)
        request=next(r for r in g.data['relief'] if r.get('requester')=='顾言' and r.get('helper')=='孟兰' and r['due']==3)
        self.assertEqual(request['status'],'failed')
        self.assertNotIn('proof',request)
        self.assertEqual(dealing(g.people['顾言'],'许澄')[:2],('kept','替班'))
        self.assertEqual(dealing(g.people['顾言'],'孟兰')[:2],('blocked','替班'))

    def test_receipt_changes_who_is_chosen_on_the_next_job_even_with_identical_trust_scores(self):
        g=Campaign(18,map_version=3)
        rotate_to(g,5,14)
        saved=g.dump()
        person=saved['people']['季师傅']
        note=next(m for m in person['memory'] if m['tag']=='paid' and '苏牧实际替岗' in m['text'])
        references=[]
        for knows in (True,False):
            fork=Campaign.restore(saved)
            broker=fork.people['季师傅']
            if not knows:
                broker['memory']=[m for m in broker['memory'] if m['source']!=note['source']]
            self.assertLess(broker['trust']['苏牧'],broker['trust']['雪莉'])
            rotate_to(fork,5,16)
            request=next(r for r in fork.data['relief'] if r.get('broker')=='季师傅' and r['requester']=='阿岚' and r['due']==5)
            relay=next(e for e in fork.data['log'] if e.get('because')==request['ask'])
            references.append((relay['to'],relay.get('selectionSource')))
        self.assertEqual(references,[('苏牧',note['source']),('雪莉',None)])

    def test_forecast_for_two_named_colleagues_uses_the_same_evidence_as_actual_selection(self):
        g=Campaign(18,map_version=3)
        rotate_to(g,4,8)
        g.act({'type':'letter','to':'季师傅','text':'下次再托人替班，苏牧和雪莉，你会先问谁？为什么？'})
        g._step()
        letter=next(e for e in reversed(g.snapshot()['inbox']) if e.get('replyTo'))
        self.assertIn('先问苏牧',letter['text'])
        self.assertIn('雪莉',letter['text'])
        remembered=dealing(g.people['季师傅'],'苏牧')[-1]
        self.assertEqual(letter['because'],remembered['source'])
        self.assertFalse(any(r.get('ask')==letter['id'] for r in g.data['relief']))

    def test_two_unknown_colleagues_do_not_acquire_a_fictional_work_record_in_a_comparison(self):
        g=Campaign(18,map_version=3)
        g.act({'type':'letter','to':'季师傅','text':'下次要找替班，农场值班员和档案值班员，你会先问谁？'})
        g._step()
        answer=next(e for e in reversed(g.snapshot()['inbox']) if e.get('replyTo'))
        self.assertIn('说不准',answer['text'])
        self.assertFalse(answer.get('because'))
