from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from bunker.pixel.server import Session


class LocalTimeFork(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'slot.json'
        self.s=Session(self.path,offline=True,campaign_entry=True)

    def test_fast_forward_captures_real_political_deadline_and_offers_no_future_knowledge(self):
        self.s.action(dict(type='new',mode='campaign',seed=18,opening='rupture'))
        self.s.action(dict(type='save'))
        while not self.s.state()['outcome']:
            self.s.action(dict(type='advance',target='day'))
        old=self.s.state()
        self.assertEqual(old['crossroad']['hour'],16)
        self.assertEqual(old['crossroad']['kind'],'resolution')
        reopened=Session(self.path,offline=True,campaign_entry=True)
        new=reopened.action(dict(type='revisit'))
        self.assertEqual((new['day'],new['time']),(old['crossroad']['day'],'16:00'))
        self.assertFalse(new['outcome'])
        self.assertFalse(any(e['day']==new['day'] and e['time']>'16:00' for e in new['events']))
        self.assertTrue(any(o['id']=='water' for o in new['orders']))
        self.assertEqual(reopened.action(dict(type='load'))['day'],1)
        self.assertIsNone(reopened.state()['crossroad'])

    def test_new_world_clears_the_old_seed_branch_and_orders_capture_once(self):
        s=self.s
        s.action(dict(type='order',id='one'))
        self.assertEqual(s.crossroad['day'],1)
        self.assertNotIn('crossroad',s.crossroad['world'])
        with self.assertRaises(ValueError):
            s.action(dict(type='revisit'))
        s.action(dict(type='new',mode='campaign',seed=353,opening='routine'))
        self.assertIsNone(s.crossroad)
        self.assertEqual(s.state()['seed'],353)
