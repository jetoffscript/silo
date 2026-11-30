import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bunker.pixel.campaign import Campaign
from bunker.pixel.facilities import facility_records
from bunker.pixel.server import Session


class FieldReceipts(unittest.TestCase):
    def test_same_checkpoint_shows_counted_changes_and_originals(self):
        before = Campaign(18, opening='rupture', map_version=3).dump()
        for help_now in (False, True):
            game = Campaign.restore(before)
            while (game.day, game.hour) != (2, 18):
                if help_now and game.hour == 8:
                    for order in ('one', 'water'):
                        game.act(dict(type='order', id=order))
                game.act(dict(type='advance', target='step'))
            refs = facility_records(game.data)
            self.assertEqual((len(refs['harvest']), refs['bench'][-1]['count']),
                             (game.data['wilted'], game.data['backlog']))
            self.assertEqual(tuple((r['day'], r['count']) for r in refs['harvest']),
                             () if help_now else ((1, 1), (2, 2)))
            by_id = {e['id']: e for e in game.data['log']}
            for ref in refs['bench'] + refs['harvest']:
                original = by_id[ref['source']]
                self.assertTrue(original['to'] == '市长' or original.get('trainingAction') == 'verified')
            self.assertEqual(facility_records(Campaign.restore(game.dump()).data), refs)

    def test_legacy_sources_exclude_quoted_or_unrelated_correspondence(self):
        game = Campaign(18, opening='rupture', map_version=3)
        game.act(dict(type='advance', target='shift'))
        genuine = facility_records(game.data)
        harvest = genuine['harvest'][0]['source']
        old = game.dump()
        for event in old['log']:
            event.pop('facilityRecord', None)
        game = Campaign.restore(old)
        exact = next(e['text'] for e in game.data['log'] if e['id'] == harvest)
        # Quoting the exact old field letter, even to the same recipient from
        # the same resident, cannot confer the structured sent:harvest source.
        fakes = [
            game._letter('周梨', '市长', exact),
            game._letter('周梨', '陈冬', exact, 'harvest'),
            game._letter('市长', '周梨', '私下暗号：水表还剩0格。'),
        ]
        refs = facility_records(game.data)
        self.assertEqual([r['source'] for r in refs['harvest']], [harvest])
        self.assertEqual([r['kind'] for r in refs['bench']], ['roll'])
        self.assertTrue(set(r['source'] for rows in refs.values() for r in rows).isdisjoint(e['id'] for e in fakes))
        for p in game.people.values():
            p['memory'] = [m for m in p['memory'] if m['source'] != harvest]
        self.assertEqual(facility_records(game.data)['harvest'], [])
        self.assertEqual(game.data['wilted'], 1)

    def test_repair_lots_in_both_views_link_to_their_actual_partial_signoffs(self):
        with TemporaryDirectory() as folder:
            session = Session(Path(folder) / 'field.json', offline=True)
            session.action(dict(type='new', mode='campaign', opening='rupture', seed=18))
            while (session.world.day, session.world.hour) != (2, 18):
                session.world.act(dict(type='advance', target='step'))
            for perspective in ('mayor', 'observer'):
                state = session.action(dict(type='perspective', value=perspective))
                env = state['environment']
                lots = env['repairQueue']
                self.assertEqual(sum(lot['count'] for lot in lots), env['backlog'])
                events = {e['id']: e for e in state['events']}
                named = next(lot for lot in lots if lot['day'] == 1)
                self.assertEqual(events[named['source']]['facilityRecord']['kind'], 'opening')
                signed = [r for r in env['records']['bench']
                          if any(batch['source'] == named['source']
                                 for batch in events[r['source']].get('repairs', []))]
                self.assertEqual(len(signed), 1)
                self.assertEqual(events[signed[0]['source']]['trainingAction'], 'verified')
                self.assertEqual(named['count'], 1)
                self.assertIsNone(next(lot for lot in lots if lot['job'] is None)['source'])

    def test_private_letters_do_not_turn_into_map_or_desk_evidence_in_either_view(self):
        with TemporaryDirectory() as folder:
            s = Session(Path(folder) / 's.json', offline=True)
            s.action(dict(type='new', mode='campaign', seed=18, opening='routine'))
            s.world.act(dict(type='letter', to='林禾', text='我答应你明天补休。'))
            pledge_id = s.world.data['log'][-1]['id']
            s.world.act(dict(type='advance', target='day'))
            day = s.world.day
            private = s.world._letter('晚班领班', '陈冬', '私下暗号：昨夜工具拿去别处，水表还剩0格。')
            self.assertNotEqual(private['to'], '市长')
            for view in ('mayor', 'observer'):
                state = s.action(dict(type='perspective', value=view))
                env = state['environment']
                self.assertFalse(env['harvestedLossToday'])
                self.assertTrue(all(r['day'] < day for r in env['records']['harvest']))
                visible = {e['id'] for e in state['events']}
                self.assertTrue(all(r['source'] in visible for refs in env['records'].values() for r in refs))
                self.assertNotIn(private['id'], [r['source'] for refs in env['records'].values() for r in refs])
                self.assertNotIn('私下暗号', json.dumps([env, state['deskLead']], ensure_ascii=False))
                self.assertEqual(state['deskLead']['source'], pledge_id)
                self.assertIn(pledge_id, visible)
                if view == 'mayor':
                    self.assertNotIn(private['id'], visible)
