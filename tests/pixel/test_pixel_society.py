import json
import unittest
from unittest.mock import patch

from bunker.pixel.campaign import Campaign, encounters
from bunker.simulation.world import ROSTER
from bunker.pixel.society import trust_custody
from tests.pixel.test_pixel_campaign import advance, order, until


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
        with patch('bunker.pixel.campaign.encounters', return_value=()):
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

        with patch('bunker.pixel.campaign.encounters', side_effect=without_one_crossing):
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
        # Keep the historical D10 correspondence replay, including the unrelated
        # ambiguous request. An extra walk to a resident table changes who meets.
        game = Campaign(18, resident_tables=False)
        for day in range(1, 11):
            order(game, 'water' if day < 7 else 'extend')
            advance(game, 'day')
        self.assertTrue(game.data['outcome']['won'])
        res = game.data['resolution']
        self.assertEqual(res['roster']['中层水渠'], '林禾')
        pumps, canal = game.data['handovers'][-2:]
        self.assertEqual((pumps['owner'], canal['owner'], canal['who']), ('反叛者', '市政', '晚班领班'))
        letters = [
            (e['from'], e['to'], e['text'])
            for e in game.data['log']
            if e['day'] == 10 and e['kind'] == 'letter'
        ]
        helper = canal['who']
        self.assertTrue(any(a == '农场值班员' and b == helper and '没抄日期' in t for a, b, t in letters))
        self.assertTrue(any(a == helper and b == '林禾' and '先请你确认' in t for a, b, t in letters))
        self.assertTrue(any(a == '林禾' and b == helper and '第10天18时' in t for a, b, t in letters))
        proof = next(e for e in game.data['log'] if e['day']==10 and e.get('socialAction')=='covered' and e['from']==helper)
        self.assertEqual(proof['forResident'],'林禾')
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
        self.assertIn('已到检修台，领了工具', replies['阿岚']['text'])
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

    def test_temporarily_deferred_proposal_reopens_and_expires_without_decision(self):
        g = Campaign(18)
        order(g, 'extend')
        until(g, 2, 12)
        prop = g.snapshot()['proposals'][0]
        c = next(c for c in prop['choices'] if c['decision'] == 'deferred')
        order(g, c['id'])
        saved = Campaign.restore(g.dump())
        self.assertEqual(saved.snapshot()['proposals'], g.snapshot()['proposals'])
        self.assertFalse(saved.snapshot()['proposals'][0]['choices'])
        until(saved, 2, 16)
        row = saved.snapshot()['proposals'][0]
        self.assertEqual({c['decision'] for c in row['choices']}, {'approved', 'declined'})
        until(saved, 2, 18)
        self.assertEqual(saved.snapshot()['proposals'][0]['status'], 'expired')
        self.assertFalse(any(c['id'].startswith('proposal/') for c in saved.snapshot()['orders']))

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

    def test_finished_daytime_drainage_frees_the_volunteer_but_late_drainage_conflicts(self):
        g = Campaign(215)
        order(g, 'extend')
        advance(g, 'day')
        order(g, 'one')
        until(g, 2, 12)
        early, late = (Campaign.restore(g.dump()) for _ in range(2))
        order(early, 'water')
        until(early, 2, 18)
        until(late, 2, 16)
        order(late, 'water')
        advance(late, 'shift')
        for world, status, site in ((early, 'done', '中层水渠'), (late, 'failed', '中层水渠')):
            r = next(r for r in world.data['relief'] if r.get('helper') == '许澄' and r['requester'] == '林禾')
            self.assertEqual(r['status'], status)
            self.assertEqual(world.people['许澄']['place'], site)
        self.assertEqual(early.people['林禾']['shift'], '补休')
        self.assertEqual(late.people['许澄']['shift'], '清渠')

    def test_event_types_match_without_repeating_an_object_name(self):
        g = Campaign(18)
        order(g, 'extend')
        advance(g, 'day')
        for n in ('阿岚', '江柏'):
            g.act({'type': 'letter', 'to': n, 'text': '昨天晚饭，周梨有没有亲手把东西交给你？在哪里，交给你什么？'})
        advance(g)
        replies = {e['from']: e for e in g.data['log'] if e.get('backend') and e['day'] == 2}
        self.assertIn('没赶到', replies['阿岚']['text'])
        self.assertIn('没有亲历记录', replies['江柏']['text'])
        advance(g, 'day')
        for q in ('前天饭后你从周梨手里接了什么？', '昨天吃晚饭时周梨递给你东西了吗？'):
            g.act({'type': 'letter', 'to': '阿岚', 'text': q})
        advance(g)
        replies = [e for e in g.data['log'] if e.get('backend') and e['day'] == 3 and e['from'] == '阿岚']
        self.assertIn('没赶到', replies[0]['text'])
        self.assertNotIn('第1天', replies[1]['text'])
        self.assertNotIn('下层检修台值班，没赶到', replies[1]['text'])

    def test_applicant_can_explain_signed_intent_and_cost_before_handoff(self):
        g = Campaign(18)
        order(g, 'extend')
        until(g, 2, 12)
        p = g.snapshot()['proposals'][0]
        g.responder = lambda *args: '还没核实。'
        q = '如果我今天批准你补休，谁来接你的班？检修台会为此少做什么？'
        for n in ('阿岚', '江柏'):
            g.act({'type': 'letter', 'to': n, 'text': q})
        advance(g)
        replies = {e['from']: e for e in g.data['log'] if e.get('backend') and e['time'] == '14:00'}
        self.assertIn('雪莉', replies['阿岚']['text'])
        self.assertIn('预装备件', replies['阿岚']['text'])
        self.assertIn('回签', replies['阿岚']['text'])
        self.assertIn('18时', replies['阿岚']['text'])
        self.assertEqual(p['source'], replies['阿岚']['because'])
        self.assertNotIn('雪莉', replies['江柏']['text'])
        order(g, next(c['id'] for c in p['choices'] if c['decision'] == 'approved'))
        advance(g, 'shift')
        g.act({'type': 'letter', 'to': '阿岚', 'text': '现在究竟是谁替我问的这班？实际到了没有？'})
        advance(g)
        last = [e for e in g.data['log'] if e.get('backend') and e['from'] == '阿岚'][-1]
        self.assertIn('雪莉', last['text'])
        self.assertIn('实际替岗', last['text'])

    def test_reinvite_follows_a_real_missed_meal_and_checks_new_assignment(self):
        g = Campaign(18)
        order(g, 'extend')
        advance(g, 'day')
        kept = Campaign.restore(g.dump())
        late = Campaign.restore(g.dump())
        order(kept, 'one')
        advance(kept)
        advance(late)
        good = kept.data['dinner']
        self.assertEqual((good['host'], good['guest'], good['state']), ('周梨', '阿岚', 'accepted'))
        self.assertEqual(late.data['dinner']['state'], 'declined')
        self.assertEqual(good['item'], '一把留种的豆荚')
        proof = next(e for e in kept.data['log'] if e['id'] == good['because'])
        self.assertIn('没交出去', proof['text'])
        until(kept, 2, 20)
        until(late, 2, 20)
        self.assertEqual(kept.data['dinner']['state'], 'exchanged')
        self.assertEqual(late.data['dinner']['state'], 'declined')
        self.assertTrue(any(e['day'] == 2 and '接过周梨递来的' in e['text'] for e in kept.data['log']))
        self.assertFalse(any(e['day'] == 2 and '接过周梨递来的' in e['text'] for e in late.data['log']))
        self.assertEqual(kept.dump(), Campaign.restore(kept.dump()).dump())

    def test_directional_judgment_uses_the_senders_own_latest_evidence(self):
        g = Campaign(18)
        order(g, 'extend')
        advance(g, 'day')
        start = g.dump()
        question = '还愿意把留种的豆荚托给阿岚吗？你上一次和他打交道后，为什么这么想？'
        for result, expected in [('kept','亲手'),('warned','提前'),('missed','没见到人')]:
            with self.subTest(result=result):
                branch = Campaign.restore(start)
                if result != 'warned':
                    order(branch, 'one')
                until(branch,2,16)
                if result == 'missed':
                    order(branch,'extend')
                until(branch,2,20)
                before = branch.dump()
                for n in ('周梨','江柏'):
                    branch.act(dict(type='letter',to=n,text=question))
                branch.responder = lambda *_: '社区的粮食安全。'
                advance(branch)
                ours, other = branch.snapshot()['inbox'][-2:]
                self.assertEqual(ours['backend'],'本人记录')
                self.assertIn(expected,ours['text'])
                own_sources = {m['source'] for m in before['people']['周梨']['memory']}
                self.assertIn(ours['because'],own_sources)
                self.assertEqual(ours['because'], next(m['source'] for m in reversed(before['people']['周梨']['memory'])
                    if m['tag']=={'kept':'exchange','warned':'meal_decline','missed':'waited_exchange'}[result]))
                self.assertIn('没有',other['text'])
                self.assertNotIn('豆荚交给',other['text'])
                if result != 'kept':
                    self.assertEqual(branch.people['周梨']['trust'].get('阿岚',48),48)
                if result == 'missed':
                    self.assertNotIn('检修台',ours['text'])

    def test_custody_decision_and_future_tool_question_share_local_sources(self):
        g = Campaign(1)
        advance(g,'day')
        for attended in (True,False):
            branch = Campaign.restore(g.dump())
            if not attended:
                order(branch,'one')
            until(branch,2,16)
            branch.act(dict(type='letter',to='唐梅',text='下次你愿意把校准扳手借给林禾吗？凭什么这么判断？'))
            advance(branch)
            reply=branch.snapshot()['inbox'][-1]
            self.assertEqual(reply['backend'],'本人记录')
            self.assertIn('副本',reply['text'])
            self.assertIn('工具',reply['text'])
            self.assertNotIn('已经借',reply['text'])
            self.assertEqual(branch.data['custody']['status']=='delivered',attended)

    def test_worker_who_saw_a_return_can_choose_that_person_for_a_different_task(self):
        g = Campaign(11)
        for _ in range(2):
            order(g,'extend')
            advance(g,'day')
        order(g,'extend')
        until(g,3,16)
        source=g.data['custody']['proof']
        relay=next(e for e in g.data['log'] if e.get('selectionSource')==source)
        self.assertEqual((relay['from'],relay['to']),('晚班领班','唐梅'))
        self.assertIn('林禾',relay['text'])
        self.assertIn('替一班',relay['text'])
        self.assertTrue(any(m['source']==source for m in g.people[relay['from']]['memory']))

    def test_a_signed_invitation_alone_does_not_establish_a_reliable_handoff(self):
        g=Campaign(18)
        order(g,'extend')
        advance(g,'day')
        order(g,'one')
        advance(g)
        self.assertEqual(g.data['dinner']['state'],'accepted')
        g.act(dict(type='letter',to='周梨',text='现在你愿意把东西托给阿岚吗？他今天已经守约了吗？'))
        advance(g)
        reply=g.snapshot()['inbox'][-1]
        self.assertEqual(reply['because'],g.data['dinner']['reason'])
        self.assertIn('还要等',reply['text'])
        self.assertNotIn('亲手交',reply['text'])

    def test_overnight_handoff_changes_the_actual_referral_even_when_the_old_contact_has_higher_trust(self):
        # Original correspondence replay: this version signed first and checked
        # the competing commitment at handoff. Keep its actual signed receipt.
        g=Campaign(9, negotiated_relief=False)
        order(g,'extend')
        advance(g,'day')
        start=g.dump()
        for water in (False,True):
            with self.subTest(water=water):
                branch=Campaign.restore(start)
                if water:
                    order(branch,'water')
                for day in (3,4,5):
                    advance(branch,'day')
                    order(branch,'extend')
                until(branch,5,14)
                if water:
                    proof=branch.data['custody']['proof']
                    frozen=branch.dump()
                    # Keep the trust numbers, candidates, worker hours and all events.
                    # Hide just the custodian's observation for the causal control.
                    notes=frozen['people']['唐梅']['memory']
                    notes[:]=[m for m in notes if m['source']!=proof]
                    control=Campaign.restore(frozen)
                    advance(control)
                advance(branch)
                def referral(world):
                    return next(e for e in reversed(world.data['log']) if e['from']=='唐梅' and '林禾在路上托我转问' in e['text'])
                if water:
                    self.assertEqual(referral(branch)['selectionSource'],proof)
                    self.assertLess(branch.people['唐梅']['trust']['晚班领班'],branch.people['唐梅']['trust']['农场值班员'])
                    self.assertEqual(referral(control)['to'],'农场值班员')
                self.assertEqual(referral(branch)['to'],'晚班领班' if water else '农场值班员')
                advance(branch)
                request=next(r for r in branch.data['relief'] if r.get('broker')=='唐梅' and r['due']==5 and r['requester']=='林禾')
                self.assertEqual(request['status'],'failed' if water else 'done')

    def test_accepted_dinner_reserves_the_slot_against_a_second_date(self):
        g = Campaign(1)
        until(g, 1, 18)
        dinner = g.data['dinner']
        self.assertEqual(dinner['state'], 'accepted')
        self.assertTrue(all(g.people[n]['plan'] is None for n in (dinner['host'], dinner['guest'])))

    def test_legacy_same_room_two_tables_does_not_claim_someone_was_absent(self):
        g = Campaign(18)
        until(g, 1, 18)
        saved = g.dump()
        # A pre-fix save contained two concurrent appointments. Both guests really enter the hall.
        for n, other in [('阿岚', '顾言'), ('顾言', '阿岚')]:
            saved['people'][n]['plan'] = dict(other=other, purpose='meal', due=1, offer='c4', because='c4')
        past = Campaign.restore(saved)
        advance(past)
        self.assertEqual(past.people['阿岚']['place'], past.people['顾言']['place'])
        self.assertTrue(
            any('没有一起' in e['text'] for e in past.data['log'] if e['day'] == 1 and e['time'] == '20:00')
        )
        self.assertFalse(
            any('阿岚没来' in e['text'] for e in past.data['log'] if e['day'] == 1 and e['time'] == '20:00')
        )

    def test_declined_repeat_can_lead_to_a_new_table_without_regifting(self):
        g = Campaign(2)
        order(g, 'extend')
        advance(g, 'day')
        until(g, 2, 16)
        self.assertEqual(g.data['dinner']['state'], 'declined')
        order(g, 'one')
        advance(g, 'day')
        until(g, 4, 20)
        d = g.data['dinner']
        self.assertEqual(d['state'], 'met')
        self.assertNotEqual(d['guest'], d['original'])
        self.assertTrue(
            any(m['tag'] == 'supper' and '仍替原来的饭伴留着' in m['text'] for m in g.people[d['host']]['memory'])
        )
        self.assertFalse(any(e['day'] == 4 and '亲手接过' in e['text'] for e in g.data['log']))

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
