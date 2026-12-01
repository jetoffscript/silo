import unittest

from bunker.pixel.campaign import Campaign


def start(seed, policy, when):
    g = Campaign(seed,map_version=3)
    while (g.day,g.hour)<when:
        if g.hour==8 and (policy=='extend' or g.day in (1,5,8)):
            g._order('extend')
        g._step()
    return g


class PeerRelief(unittest.TestCase):
    def test_applicant_can_clarify_to_a_known_helper_and_wait_for_the_reply(self):
        g=start(1,'mixed',(2,20))
        while (g.day,g.hour)<(3,8):
            g._step()
        r=next(r for r in g.data['relief'] if r['requester']=='阿岚' and r['due']==3)
        correction=next(e for e in g.data['log'] if e.get('coverAction')=='peer_date')
        self.assertEqual((correction['from'],correction['to']),('阿岚','雪莉'))
        self.assertNotIn('reply',r)
        self.assertNotIn(correction['id'],[m['source'] for m in g.people['顾言']['memory']])
        self.assertEqual({e['from'] for e in g.snapshot()['inbox'] if e.get('because')==correction['id']},set())
        restored=Campaign.restore(g.dump())
        for game in (g,restored):
            game._step()
            response=next(e for e in game.data['log'] if e.get('because')==correction['id'])
            self.assertEqual((response['from'],response['to']),('雪莉','阿岚'))
            self.assertEqual(response['coverAction'],'agreed')
            self.assertNotIn('covered',[e.get('socialAction') for e in game.data['log'] if e.get('because')==response['id']])
        self.assertEqual(restored.dump(),g.dump())

    def test_volunteer_really_signs_on_site_and_only_then_the_mayor_gets_a_receipt(self):
        g=start(1,'mixed',(2,20))
        while (g.day,g.hour)<(3,16):
            g._step()
        person=g.people['阿岚']
        r=next(r for r in g.data['relief'] if r['requester']=='阿岚' and r['due']==3)
        self.assertEqual(r['status'],'signed')
        owed=person['debt']
        self.assertFalse(any(e.get('tag')=='cover_report' and e.get('because')==r['reply'] for e in g.data['log']))
        g._step()
        self.assertEqual(r['status'],'done')
        proof=next(e for e in g.data['log'] if e.get('socialAction')=='covered' and e.get('because')==r['reply'])
        report=next(e for e in g.data['log'] if e.get('tag')=='cover_report' and e.get('because')==proof['id'])
        self.assertEqual((proof['from'],proof['place'],report['to']),('雪莉','机械部工具间','市长'))
        self.assertEqual(person['debt'],owed-1)

    def test_a_personal_dinner_promise_can_outweigh_a_complete_request(self):
        # The handoff must conflict with an actual dinner, not a different appointment.
        g=start(17,'mixed',(4,9))
        while (g.day,g.hour)<(4,18):
            g._step()
        r=next(r for r in g.data['relief'] if r['requester']=='林禾' and r['due']==4)
        self.assertEqual(r['status'],'declined')
        refusal=next(e for e in g.data['log'] if e.get('because')==r['peerDate'])
        self.assertEqual(refusal['to'],'林禾')
        self.assertIn('周梨',refusal['text'])
        self.assertIn('晚饭',refusal['text'])
        self.assertNotIn('reply',r)

    def test_older_saves_do_not_gain_retroactive_private_letters(self):
        saved=start(1,'mixed',(2,20)).dump()
        saved.pop('peerRelief')
        g=Campaign.restore(saved)
        while (g.day,g.hour)<(3,18):
            g._step()
        r=next(r for r in g.data['relief'] if r['requester']=='阿岚' and r['due']==3)
        self.assertNotIn('peerDate',r)
        self.assertEqual(r['status'],'unclear')

    def test_late_private_note_does_not_book_the_silent_recipient(self):
        g=start(6,'mixed',(2,16))
        r=next(r for r in g.data['relief'] if r['requester']=='林禾' and r['due']==2)
        note=r['peerDate']
        while (g.day,g.hour)<(3,8):
            g._step()
        self.assertEqual(r['peerRead'],'late')
        self.assertNotIn('reply',r)
        self.assertFalse(any(e.get('because')==note for e in g.data['log']))
        self.assertEqual(r['status'],'unclear')
