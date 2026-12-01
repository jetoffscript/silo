import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from bunker.pixel.campaign import Campaign
from bunker.pixel.server import Session


def step_to(game, day, hour):
    while (game.day, game.hour) < (day, hour) and not game.data['outcome']:
        game._step()


class OldWorks(unittest.TestCase):
    def test_same_opening_changes_actual_water_and_work_without_loan(self):
        original = Campaign(18, opening='oldworks', map_version=3).dump()
        gate, lathe = (original['machineWear'][k]['source'] for k in ('gate', 'lathe'))
        reports = []
        for source in (gate, lathe):
            game = Campaign.restore(original)
            game.act(dict(type='prioritize', source=source))
            step_to(game, 1, 14)
            repair = next(e for e in game.data['log'] if e.get('repairs'))
            reports.append((game.data['water'], repair['repairs'][0]['source'], game.dump()))
        self.assertEqual([s for _,s,_ in reports], [gate, lathe])
        self.assertEqual(reports[0][0], reports[1][0] + 1)
        self.assertEqual(original['machineWear']['gate']['source'], gate)
        self.assertIsNone(reports[0][2]['machineWear']['gate']['source'])
        self.assertEqual(reports[1][2]['machineWear']['gate']['source'], gate)

    def test_borrowing_only_produces_extra_slots_after_lathe_is_working(self):
        original = Campaign(7, opening='oldworks', map_version=3).dump()
        receipts = []
        for machine in ('gate', 'lathe'):
            g = Campaign.restore(original)
            g.act(dict(type='order', id='one'))
            g.act(dict(type='prioritize', source=original['machineWear'][machine]['source']))
            step_to(g, 1, 9)
            receipts.append(next(e for e in g.data['log'] if e.get('repairs')))
        self.assertGreater(sum(p['count'] for p in receipts[1]['repairs']),sum(p['count'] for p in receipts[0]['repairs']))

    def test_late_priority_and_forged_or_private_sources_cannot_move_inventory(self):
        g = Campaign(18, opening='oldworks', map_version=3)
        orig = g.dump()
        with self.assertRaises(ValueError):
            g.act(dict(type='prioritize', source='不存在'))
        self.assertEqual(g.dump(), orig)
        step_to(g,1,9)
        with self.assertRaises(ValueError):
            g.act(dict(type='prioritize', source=orig['machineWear']['lathe']['source']))

    def test_new_problems_need_real_use_and_survive_a_save(self):
        g = Campaign(18, opening='oldworks', map_version=3)
        g.act(dict(type='order',id='one'))
        g.act(dict(type='prioritize', source=g.data['machineWear']['lathe']['source']))
        step_to(g,1,14)
        before = g.dump()
        other = Campaign.restore(before)
        step_to(g,5,14)
        step_to(other,5,14)
        self.assertEqual(g.dump(),other.dump())
        additional = [e for e in g.data['log'] if e.get('wearFault') and e['day'] > 1]
        self.assertTrue(additional)
        early = next(e for e in before['log'] if e.get('wearFault') == 'lathe')
        later = next(e for e in additional if e.get('wearFault') == 'lathe')
        self.assertIn('今早', early['text'])
        self.assertIn('下一班', later['text'])
        self.assertNotIn('今早', later['text'])
        for e in additional:
            self.assertGreaterEqual(e['load'], e['limit'])
            self.assertIn(e['from'],g.people)
            self.assertEqual(e['to'],'市长')

    def test_player_can_sign_then_resume_retry_and_verify_original_at_city_hall(self):
        with TemporaryDirectory() as folder:
            session = Session(Path(folder) / 'slot.json', offline=True)
            session.action(dict(type='new', mode='campaign', opening='oldworks', seed=18))
            view = session.action(dict(type='perspective', value='mayor'))
            ref = view['environment']['workPriority']['eligible'][1]
            signed = session.action(dict(type='prioritize', source=ref))
            self.assertEqual(signed['environment']['workPriority']['chosen'], ref)
            self.assertTrue(any(e.get('workPriority') == ref for e in signed['events']))
            session.action(dict(type='save'))
            session.action(dict(type='advance',target='step'))
            self.assertEqual(session.action(dict(type='load'))['environment']['workPriority']['chosen'],ref)
            again = session.action(dict(type='retry'))
            self.assertEqual(again['opening'], 'oldworks')
            self.assertIsNone(again['environment']['workPriority']['chosen'])
