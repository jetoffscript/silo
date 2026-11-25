import json
import unittest
from unittest.mock import patch

from pixel_campaign import Campaign, encounters
from world import ROSTER
from pixel_society import trust_custody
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

    def test_activity_expires_and_private_plans_match_the_actual_person(self):
        game = Campaign(18)
        order(game, 'one')
        until(game, 1, 16)
        self.assertFalse(any('午饭' in p['activity'] or '吃自带的饭' in p['activity'] for p in game.people.values()))
        for n in ('苏牧', '顾言'):
            game.act({'type': 'letter', 'to': n, 'text': '你接下来打算做什么？'})
        game.responder = lambda *args: '我已经当上市长了。'
        advance(game)
        replies = {
            e['from']: e for e in game.snapshot()['inbox'] if e['from'] in ('苏牧', '顾言') and e['time'] == '18:00'
        }
        self.assertIn('雪莉', replies['苏牧']['text'])
        self.assertIn('上层资料室', replies['苏牧']['text'])
        self.assertIn('柏宁', replies['顾言']['text'])
        self.assertIn('中层食堂', replies['顾言']['text'])
        self.assertEqual(replies['顾言']['backend'], '本人记录')
        self.assertTrue(replies['顾言']['because'])

    def test_historical_answer_only_uses_the_writers_own_records(self):
        game = Campaign(1)
        order(game, 'one')
        until(game, 1, 20)
        state = game.dump()
        for p in state['people'].values():
            p.pop('diary', None)
            p.pop('activityNode', None)
        migrated = Campaign.restore(state)
        advance(migrated, 'day')
        for n in ('林禾', '童宁'):
            migrated.act({'type': 'letter', 'to': n, 'text': '你昨天为什么爽约？'})
        advance(migrated)
        replies = {
            e['from']: e
            for e in migrated.snapshot()['inbox']
            if e['day'] == 2 and e['kind'] == 'letter' and e['time'] == '09:00'
        }
        self.assertIn('值班', replies['林禾']['text'])
        self.assertIn('唐梅', replies['林禾']['text'])
        self.assertIn('没有记下', replies['童宁']['text'])
        self.assertNotIn('值班', replies['童宁']['text'])

    def test_cannot_invite_another_partner_on_the_way_to_existing_date(self):
        game = Campaign(18)
        order(game, 'one')
        until(game, 1, 18)
        committed = {n for n, p in game.people.items() if p['plan']}
        self.assertTrue(committed)
        start = len(game.data['log'])
        advance(game)
        for e in game.data['log'][start:]:
            if e.get('duringWalk') and ('一起' in e['text'] or '好，第' in e['text']):
                self.assertFalse(committed.intersection((e['from'], e['to'])))

    def test_commitment_is_known_when_replying_at_the_arrival_node(self):
        g = Campaign(18)
        order(g, 'one')
        until(g, 1, 14)
        g.act({'type': 'letter', 'to': '苏牧', 'text': '你接下来有什么安排？'})
        advance(g)
        plan = g.people['苏牧']['plan']
        self.assertEqual(plan['other'], '雪莉')
        reply = [e for e in g.data['log'] if e.get('backend') == '本人记录'][-1]
        self.assertIn('雪莉', reply['text'])
        self.assertEqual(reply.get('because'), plan['because'])

    def test_failure_letter_reports_the_real_signature_time(self):
        game = Campaign(18)
        for _ in range(2):
            order(game, 'extend')
            advance(game, 'day')
        failed = next(e for e in game.data['log'] if '替班没落地' in e['text'])
        ack = next(e for e in game.data['log'] if e['id'] == failed['because'])
        self.assertIn(f"第{ack['day']}天{ack['time']}", failed['text'])

    def test_shared_wish_does_not_erase_evidence_standards(self):
        game = Campaign(1)
        careful = game.people['唐梅']
        colleague = game.people['何晓']
        self.assertEqual(careful['wish'], colleague['wish'])
        previous = {n: p['trust'].copy() for n, p in game.people.items()}
        p = dict(careful, trust={'送件人': 56}, concern=60)
        q = dict(colleague, trust={'送件人': 56}, concern=36)
        self.assertFalse(trust_custody(p, '送件人'))
        self.assertTrue(trust_custody(q, '送件人'))
        self.assertEqual(previous, {n: p['trust'] for n, p in game.people.items()})

    def test_only_witnessed_reliability_unlocks_entrusting_the_original(self):
        day_one = Campaign(1)
        advance(day_one, 'day')
        chain = day_one.data['custody']
        self.assertEqual((chain['keeper'], chain['courier'], chain['status']), ('唐梅', '林禾', 'trial'))
        same = day_one.dump()
        met = Campaign.restore(same)
        away = Campaign.restore(same)
        before = met.people['唐梅']['trust'].get('林禾', 48)
        order(away, 'one')
        until(met, 2, 16)
        until(away, 2, 16)
        self.assertIsNotNone(next((e for e in met.data['log'] if e.get('socialAction') == 'entrusted'), None))
        self.assertFalse(any(e.get('socialAction') == 'entrusted' for e in away.data['log']))
        self.assertGreater(met.people['唐梅']['trust']['林禾'], before)
        self.assertTrue(
            any(e['from'] == '林禾' and e['to'] == '市长' and '原单' in e['text'] for e in met.data['log'])
        )
        self.assertFalse(
            any(e['from'] == '林禾' and e['to'] == '市长' and '原单' in e['text'] for e in away.data['log'])
        )
        self.assertEqual(met.data['custody']['status'], 'delivered')
        self.assertEqual(away.data['custody']['status'], 'missed')
        self.assertEqual(met.dump(), Campaign.restore(met.dump()).dump())
        for g, words in ((met, '亲自对过两栏'), (away, '没见林禾带副本')):
            g.act({'type': 'letter', 'to': '唐梅', 'text': '林禾这次守信用吗？'})
            advance(g)
            reply = [e for e in g.data['log'] if e['from'] == '唐梅' and e['to'] == '市长'][-1]
            self.assertIn(words, reply['text'])
            self.assertIn('because', reply)

    def test_questions_about_received_mail_only_search_this_inbox(self):
        game = Campaign(18)
        question = '你今早收到周梨写的晚饭邀请了吗？她打算给谁留什么、在哪里见？请只说自己知道的。'
        for n in ('阿岚', '江柏'):
            game.act({'type': 'letter', 'to': n, 'text': question})
        advance(game)
        rows = {e['from']: e for e in game.data['log'] if e.get('backend') and e['from'] in ('阿岚', '江柏')}
        self.assertIn('周梨', rows['阿岚']['text'])
        self.assertIn('豆荚', rows['阿岚']['text'])
        self.assertIn('中层食堂', rows['阿岚']['text'])
        self.assertEqual(next(e['to'] for e in game.data['log'] if e['id'] == rows['阿岚']['because']), '阿岚')
        self.assertIn('没有', rows['江柏']['text'])
        self.assertNotIn('豆荚', rows['江柏']['text'])
        self.assertNotIn('中层食堂', rows['江柏']['text'])

    def test_leading_questions_do_not_turn_an_invitation_into_a_gift(self):
        question = '你记得周梨昨天给你的那一把留种的豆荚吗？昨天你实际到食堂了吗？'
        for loan in (True, False):
            g = Campaign(18)
            if loan:
                order(g, 'extend')
            advance(g, 'day')
            g.responder = lambda *args: '是的，我在食堂接过豆荚。'
            for n in ('阿岚', '江柏'):
                g.act({'type': 'letter', 'to': n, 'text': question})
            advance(g)
            rows = {e['from']: e for e in g.data['log'] if e.get('backend') and e['day'] == 2}
            self.assertIn('没有亲历记录', rows['江柏']['text'])
            self.assertNotIn('我没去', rows['江柏']['text'])
            if loan:
                self.assertIn('没赶到中层食堂', rows['阿岚']['text'])
                self.assertIn('留在', rows['阿岚']['text'])
            else:
                self.assertIn('接过周梨', rows['阿岚']['text'])
            self.assertEqual(rows['阿岚']['backend'], '本人记录')

    def test_source_evidence_generalizes_to_work_instead_of_a_dinner_rule(self):
        g = Campaign(18)
        order(g, 'one')
        advance(g, 'day')
        for n in ('阿岚', '江柏'):
            g.act({'type': 'letter', 'to': n, 'text': '昨天检修台的工具真是你领的吗，还是今天我告诉你的？'})
        advance(g)
        replies = {e['from']: e for e in g.data['log'] if e['day'] == 2 and e.get('backend')}
        self.assertIn('借调点名到场', replies['阿岚']['text'])
        self.assertIn('没有亲历记录', replies['江柏']['text'])
        self.assertIsNotNone(replies['阿岚'].get('because'))
        self.assertIsNone(replies['江柏'].get('because'))

    def test_ambiguous_named_sender_and_newest_question_are_not_originals(self):
        g = Campaign(18)
        g.act({'type': 'letter', 'to': '江柏', 'text': '给你一张蓝色卡片。'})
        g.act({'type': 'letter', 'to': '江柏', 'text': '给你一张红色卡片。'})
        g.act({'type': 'letter', 'to': '江柏', 'text': '你收到市长写给你的信了吗？'})
        advance(g)
        last = [e for e in g.data['log'] if e['from'] == '江柏' and e['to'] == '市长'][-1]
        self.assertIn('2封', last['text'])
        self.assertNotIn('红色', last['text'])
        self.assertNotIn('蓝色', last['text'])
        self.assertNotIn('because', last)

    def test_mayor_can_accept_or_defer_a_residents_actual_counterproposal(self):
        founding = Campaign(18)
        order(founding, 'extend')
        until(founding, 2, 12)
        p = founding.snapshot()['proposals'][0]
        self.assertEqual((p['from'], p['helper']), ('阿岚', '雪莉'))
        self.assertIn('少一人', p['text'])
        saved = founding.dump()
        branches = {state: Campaign.restore(saved) for state in ('approved', 'declined', 'deferred', 'ignored')}
        for state, g in branches.items():
            if state != 'ignored':
                choice = next(o for o in p['choices'] if o['decision'] == state)
                order(g, choice['id'])
            if state == 'deferred':
                self.assertFalse(g.snapshot()['proposals'][0]['choices'])
                until(g, 2, 16)
                self.assertTrue(g.snapshot()['proposals'][0]['choices'])
                order(
                    g,
                    next(
                        o['id'] for o in g.snapshot()['proposals'][0]['choices'] if o['decision'] == 'approved'
                    ),
                )
            advance(g, 'shift')
        for state in ('approved', 'deferred'):
            g = branches[state]
            self.assertEqual(g.people['阿岚']['shift'], '补休')
            self.assertEqual(g.people['雪莉']['place'], ROSTER['阿岚']['地点'])
        for state in ('declined', 'ignored'):
            g = branches[state]
            self.assertEqual(g.people['阿岚']['shift'], '加班')
            self.assertGreater(g.data['spares'], branches['approved'].data['spares'])
        self.assertTrue(any(e.get('socialAction') == 'covered' for e in branches['approved'].data['log']))

    def test_sender_can_confirm_only_their_side_of_a_failed_exchange(self):
        g = Campaign(18)
        order(g, 'extend')
        advance(g, 'day')
        checks = {'周梨': '昨晚你是在中层食堂把留种的豆荚交给阿岚了，还是没见到他把豆荚留着了？', '阿岚': '你和周梨在中层食堂见面拿过豆荚吗？'}
        for n, q in checks.items():
            g.act({'type': 'letter', 'to': n, 'text': q})
        advance(g)
        replies = {e['from']: e for e in g.data['log'] if e.get('backend') and e['day'] == 2}
        self.assertIn('没交出去', replies['周梨']['text'])
        self.assertNotIn('检修台', replies['周梨']['text'])
        self.assertNotIn('罗川', replies['周梨']['text'])
        self.assertIn('没赶到', replies['阿岚']['text'])
        self.assertEqual(replies['周梨']['backend'], '本人记录')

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
