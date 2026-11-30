import unittest
from bunker.pixel.campaign import Campaign


def until(g, day, hour):
    while (g.day,g.hour)<(day,hour) and not g.data['outcome']:
        g.act(dict(type='advance'))


class ShiftRegister(unittest.TestCase):
    def test_overnight_work_keeps_its_name_and_original_signature(self):
        g=Campaign(18,opening='routine',map_version=3)
        until(g,1,18)
        old=g.data['repairQueue'][0].copy()
        self.assertEqual(old['job'],'进水口漏油的垫圈')
        until(g,2,9)
        report=next(e for e in g.snapshot()['inbox'] if e['day']==2 and e['time']=='09:00' and e['from']=='检修台')
        piece=report['repairs'][0]
        self.assertEqual((piece['job'],piece['source']),(old['job'],old['source']))
        self.assertIn('第1天',report['text'])
        self.assertEqual(g.data['backlog'],sum(lot['count'] for lot in g.data['repairQueue']))

    def test_unlabelled_old_evidence_is_not_guessed_from_todays_calendar(self):
        g=Campaign(18,opening='rupture',map_version=3)
        until(g,1,12)
        saved=g.dump()
        saved.pop('repairQueue',None)
        resumed=Campaign.restore(saved)
        queue=resumed.data['repairQueue']
        self.assertEqual(sum(lot['count'] for lot in queue),saved['backlog'])
        self.assertTrue(all(lot['job'] is None and lot['source'] is None for lot in queue))
        self.assertEqual(Campaign.restore(resumed.dump()).dump(),resumed.dump())
