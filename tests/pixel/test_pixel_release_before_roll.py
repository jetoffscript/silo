import unittest

from bunker.pixel.campaign import Campaign


def arrive(game, day, hour):
    while (game.day,game.hour)<(day,hour):
        game._step()


class EarlyRelease(unittest.TestCase):
    def test_live_three_shift_form_can_be_withdrawn_before_people_make_the_trip(self):
        original = Campaign(18, map_version=3)
        original.act({'type':'order','id':'extend'})
        arrive(original,2,8)
        self.assertIn('第3天',original.snapshot()['briefing'])
        cancel, keep = [Campaign.restore(original.dump()) for _ in range(2)]
        cancel.act({'type':'order','id':'cancel_loan'})
        for g in (cancel,keep):
            arrive(g,2,9)
            with self.assertRaises(ValueError):
                g.act({'type':'order','id':'cancel_loan'})
        self.assertEqual(cancel.data['site_crew'],[])
        self.assertTrue(keep.data['site_crew'])
        for n in keep.data['site_crew']:
            self.assertTrue(any(m['tag']=='recall' and m['day']==2 for m in cancel.people[n]['memory']))
        self.assertFalse(any(p['assignment'] for p in cancel.people.values()))

    def test_empty_bench_still_records_attendance_but_no_claim_of_repair(self):
        g = Campaign(18,map_version=3)
        g.act({'type':'order','id':'extend'})
        arrive(g,1,20)
        g.data['spares'] = 1
        g.data['backlog'] = 0
        g.data['repairQueue'] = []
        arrive(g,2,8)
        opening = next(m for m in g.snapshot()['inbox'] if m['day']==2 and m.get('facilityRecord'))
        self.assertIn('无件待修',opening['text'])
        self.assertNotIn('今天要验收',opening['text'])
        arrive(g,2,9)
        self.assertTrue(g.data['site_crew'])
        for who in g.data['site_crew']:
            attendance=next(e for e in g.data['log'] if e['from']==who and e['day']==2 and '点名到场' in e['text'])
            self.assertNotIn('领工具',attendance['text'])
            self.assertIn('空',attendance['text'])
