import json
import unittest
from unittest.mock import patch

from pixel_campaign import Campaign, encounters
from world import ROSTER
from test_pixel_campaign import advance, order, until


class SocietyTests(unittest.TestCase):
    def test_actual_walks_make_meetings_and_evidence(self):
        game = Campaign(18)
        until(game, 1, 16)
        self.assertTrue(game.snapshot()['map']['floors'])
        talks = [e for e in game.snapshot()['events'] if e.get('duringWalk')]
        self.assertTrue(talks)
        self.assertLessEqual(len(talks), 20)
        for p in game.snapshot()['people']:
            self.assertEqual(p['position'], p['route'][-1])
        for e in talks:
            a, b = e['positions']
            self.assertEqual(a['floor'], b['floor'])
            self.assertLessEqual(abs(a['x'] - b['x']) + abs(a['y'] - b['y']), 1)
            self.assertTrue(e['place'])

    def test_only_encounters_change_an_actual_future_action(self):
        meeting = Campaign(18)
        order(meeting, 'one')
        before = meeting.dump()
        apart = Campaign.restore(before)
        with patch('pixel_campaign.encounters', return_value=()):
            until(apart, 1, 20)
        until(meeting, 1, 20)
        visits = [e for e in meeting.snapshot()['events'] if e.get('socialAction') == 'arrived']
        self.assertTrue(visits)
        self.assertFalse(any(e.get('socialAction') == 'arrived' for e in apart.snapshot()['events']))
        for visit in visits:
            matching = [e for e in meeting.snapshot()['events'] if e['id'] == visit['because']]
            self.assertTrue(matching and matching[0]['duringWalk'])
            actor = next(p for p in meeting.snapshot()['people'] if p['name'] == visit['from'])
            self.assertEqual(actor['place'], visit['place'])

    def test_one_missed_crossing_changes_a_later_destination(self):
        at_lunch = Campaign(18)
        order(at_lunch, 'one')
        until(at_lunch, 1, 14)
        met, missed = (Campaign.restore(at_lunch.dump()) for _ in range(2))
        people = {'雪莉', '苏牧'}

        def without_one_crossing(paths):
            return [item for item in encounters(paths) if set(item[:2]) != people]

        with patch('pixel_campaign.encounters', side_effect=without_one_crossing):
            until(missed, 1, 16)
        until(met, 1, 16)
        for g in (met, missed):
            until(g, 1, 20)
        for n in people:
            self.assertEqual(met.people[n]['place'], '上层资料室')
        self.assertNotEqual(missed.people['雪莉']['place'], '上层资料室')
        self.assertTrue(any(m['tag'] == 'waited' for m in missed.people['苏牧']['memory']))
        self.assertTrue(
            any(
                '一人留一本' in e['text']
                and e['from'] in people
                and any(n in e['text'] for n in people - {e['from']})
                for e in met.snapshot()['events']
            )
        )
        self.assertFalse(
            any(
                '一人留一本' in e['text']
                and e['from'] in people
                and any(n in e['text'] for n in people - {e['from']})
                for e in missed.snapshot()['events']
            )
        )

    def test_food_companions_keep_their_tiles_until_they_walk_again(self):
        game = Campaign(18)
        until(game, 1, 20)
        a, b = (game.people[n]['route'][-1] for n in ('周梨', '阿岚'))
        self.assertNotEqual(a, b)
        saved = Campaign.restore(game.dump())
        advance(saved)
        self.assertEqual(saved.people['周梨']['route'][0], a)
        self.assertEqual(saved.people['阿岚']['route'][0], b)

    def test_same_save_preserves_promises_and_social_consequences(self):
        g = Campaign(18)
        order(g, 'one')
        until(g, 1, 16)
        saved = json.loads(json.dumps(g.dump()))
        g2 = Campaign.restore(saved)
        self.assertTrue(any(p['plan'] for p in g.people.values()))
        for _ in range(5):
            advance(g)
            advance(g2)
        self.assertEqual(g.dump(), g2.dump())
        self.assertTrue(any(p['wish_progress'] for p in g.people.values()))

    def test_a_relayed_request_can_change_a_real_work_shift(self):
        cases = []
        for seed in range(6):
            g = Campaign(seed)
            order(g, 'extend')
            advance(g, 'day')
            order(g, 'one')
            for _ in range(5):
                if g.snapshot()['outcome']:
                    break
                advance(g, 'day')
            done = [e for e in g.data['log'] if e.get('socialAction') == 'covered']
            if done:
                cases.append((g, done[0]))
        self.assertTrue(cases)
        g, action = cases[0]
        by_id = {e['id']: e for e in g.data['log']}
        reply = by_id[action['because']]
        relay = by_id[reply['because']]
        ask = by_id[relay['because']]
        self.assertEqual(ask['from'], action['forResident'])
        self.assertTrue(ask['duringWalk'])
        self.assertEqual(relay['from'], ask['to'])
        self.assertEqual(relay['to'], reply['from'])
        self.assertEqual(action['from'], reply['from'])
        self.assertEqual(len({ask['from'], ask['to'], relay['to']}), 3)
        self.assertEqual(action['place'], ROSTER[ask['from']]['地点'])

    def test_volunteer_can_preserve_a_key_after_actual_confirmation(self):
        game = Campaign(18)
        for day in range(1, 11):
            order(game, 'water' if day < 7 else 'extend')
            advance(game, 'day')
        self.assertTrue(game.data['outcome']['won'])
        res = game.data['resolution']
        self.assertEqual(res['roster']['中层水渠'], '林禾')
        pumps, canal = game.data['handovers'][-2:]
        self.assertEqual((pumps['owner'], canal['owner'], canal['who']), ('联席班', '市政', '罗川'))
        letters = [
            (e['from'], e['to'], e['text'])
            for e in game.data['log']
            if e['day'] == 10 and e['kind'] == 'letter'
        ]
        self.assertTrue(any(a == '农场值班员' and b == '罗川' and '没抄日期' in t for a, b, t in letters))
        self.assertTrue(any(a == '罗川' and b == '林禾' and '先请你确认' in t for a, b, t in letters))
        self.assertTrue(any(a == '林禾' and b == '罗川' and '第10天18时' in t for a, b, t in letters))
        self.assertEqual(game.people['林禾']['place'], '下层休息室')
        self.assertTrue(any(r['status'] == 'unclear' and r['due'] == 10 for r in game.data['relief']))

    def test_signed_volunteer_checks_conflicts_without_duplicate_posts(self):
        game = Campaign(18)
        for _ in range(2):
            order(game, 'extend')
            advance(game, 'day')
        self.assertTrue(any(r['status'] == 'failed' for r in game.data['relief']))
        self.assertTrue(any('借调台仍扣着你的原班' in e['text'] for e in game.data['log']))
        for day in (1, 2):
            helpers = [
                e['from'] for e in game.data['log'] if e['day'] == day and e.get('socialAction') == 'covered'
            ]
            self.assertEqual(len(helpers), len(set(helpers)))

    def test_quiet_lunches_skip_repeated_status_chatter(self):
        g = Campaign(18)
        while not g.data['outcome']:
            advance(g, 'day')
        spoken = [e['text'] for e in g.data['log'] if e['kind'] == 'talk']
        self.assertFalse(any('我午饭前在' in x for x in spoken))
        self.assertLessEqual(sum('赶上了。给你留的' in x for x in spoken), 2)

    def test_previous_save_migrates_without_replaying_dialogue(self):
        g = Campaign(18)
        until(g, 1, 12)
        state = g.dump()
        count = len(state['log'])
        state['version'] = 1
        for p in state['people'].values():
            for key in ('plan', 'wish', 'wish_progress', 'grievance', 'contacts', 'route'):
                p.pop(key, None)
        loaded = Campaign.restore(state)
        self.assertEqual(len(loaded.snapshot()['events']), count)
        for p in loaded.snapshot()['people']:
            self.assertEqual(p['route'][-1], p['position'])
        advance(loaded)
