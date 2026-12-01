import json
import unittest

from bunker.pixel.campaign import Campaign
from bunker.simulation.world import ROSTER


def advance(game, target='step'):
    return game.act({'type': 'advance', 'target': target})


def order(game, which):
    return game.act({'type': 'order', 'id': which})


def until(game, day, hour):
    for _ in range(80):
        s = game.snapshot()
        if (s['day'], s['minute']) == (day, hour * 60) or s['outcome']:
            return s
        advance(game)
    raise AssertionError('clock did not reach target')


class CampaignTests(unittest.TestCase):
    def test_clock_people_and_nonmutating_view(self):
        game = Campaign(18)
        original = game.dump()
        s = game.snapshot()
        self.assertEqual((s['day'], s['time'], s['mode']), (1, '08:00', 'campaign'))
        self.assertEqual({p['name'] for p in s['people']}, set(ROSTER))
        s['people'][0]['activity'] = 'outside'
        self.assertEqual(game.dump(), original)
        self.assertEqual(advance(game)['time'], '09:00')
        self.assertEqual(advance(game, 'shift')['time'], '18:00')
        self.assertEqual(advance(game, 'day')['time'], '08:00')
        self.assertEqual(game.snapshot()['day'], 2)

    def test_only_recipient_knows_private_words_and_responder_context(self):
        game = Campaign(18)
        seen = []
        game.responder = lambda name, text, context: seen.append((name, text, context)) or '我记下了。'
        for name, text in [('林禾', '琥珀色的针线盒'), ('顾言', '哪一班？')]:
            game.act({'type': 'letter', 'to': name, 'text': text})
        self.assertEqual(game.snapshot()['time'], '08:00')
        advance(game)
        self.assertEqual([r[0] for r in seen], ['林禾', '顾言'])
        self.assertNotIn('琥珀色的针线盒', str(seen[1][2]))
        self.assertTrue(any(e['from'] == '林禾' and e['text'] == '我记下了。' for e in game.snapshot()['inbox']))
        self.assertFalse(any(e['kind'] == 'talk' and '琥珀' in e['text'] for e in game.snapshot()['events']))

    def test_notice_is_read_locally_and_is_separate_from_order(self):
        game = Campaign(18)
        msg = '林禾今日补休。'
        game.act({'type': 'notice', 'text': msg})
        self.assertEqual(game.snapshot()['board'][-1]['text'], msg)
        self.assertFalse(any(msg in str(p['memory']) for p in game.dump()['people'].values()))
        until(game, 1, 12)
        readers = [n for n, p in game.dump()['people'].items() if msg in str(p['memory'])]
        self.assertTrue(0 < len(readers) < len(ROSTER))
        self.assertFalse(any(p['debt'] for p in game.dump()['people'].values()))

    def test_private_signal_and_onsite_talk_are_distinct(self):
        game = Campaign(18)
        for _ in range(8):
            s = advance(game)
            places = {p['name']: p['place'] for p in s['people']}
            for e in s['events']:
                if e['kind'] == 'talk' and e['day'] == s['day'] and e['time'] == s['time']:
                    self.assertEqual(places[e['from']], places[e['to']])
                    self.assertEqual(places[e['from']], e['place'])
        self.assertTrue(any(e['kind'] == 'talk' for e in s['events']))

    def test_same_save_gives_same_future_and_normal_paths_diverge(self):
        good = Campaign(18)
        saved = json.loads(json.dumps(good.dump(), ensure_ascii=False))
        bad = Campaign.restore(saved)
        mirror = Campaign.restore(saved)
        order(good, 'one')
        order(good, 'water')
        order(bad, 'extend')
        order(mirror, 'extend')
        first = advance(bad, 'day')
        advance(mirror, 'day')
        self.assertEqual(bad.dump(), mirror.dump())
        self.assertFalse(first['outcome'])
        for _ in range(10):
            if bad.snapshot()['outcome']:
                break
            order(bad, 'extend')
            s = advance(bad, 'day')
        self.assertEqual(s['outcome']['won'], False)
        records = bad.dump()['handovers']
        taken = {r['station'] for r in records if r['owner'] == '反叛者' and r['day'] == s['day']}
        self.assertEqual(taken, {'下层泵房', '中层水渠'})
        self.assertTrue(any(e['day'] < s['day'] and '联名' in e['text'] for e in s['board']))
        self.assertTrue(any('接管' in e['text'] for e in s['board']))
        while not good.snapshot()['outcome']:
            advance(good, 'day')
            if not good.snapshot()['outcome']:
                order(good, 'one')
                order(good, 'water')
        self.assertEqual(
            (good.snapshot()['day'], good.snapshot()['time'], good.snapshot()['outcome']['won']),
            (10, '18:00', True),
        )
        self.assertGreater(len({r['day'] for r in good.dump()['handovers']}), 9)

    def test_recovery_from_warning_and_life_effects_persist(self):
        game = Campaign(18)
        for _ in range(7):
            order(game, 'extend')
            advance(game, 'day')
            if any('联名' in e['text'] for e in game.snapshot()['board']):
                break
        warning = game.dump()
        self.assertIsNone(game.snapshot()['outcome'])
        self.assertTrue(any(p['debt'] >= 2 for p in warning['people'].values()))
        order(game, 'one')
        order(game, 'rest')
        advance(game, 'day')
        self.assertIsNone(game.snapshot()['outcome'])
        self.assertTrue(any(game.dump()['people'][n]['debt'] < p['debt'] for n, p in warning['people'].items()))
        while not game.snapshot()['outcome']:
            order(game, 'water')
            advance(game, 'day')
        self.assertTrue(game.snapshot()['outcome']['won'])
        self.assertGreater(game.dump()['training'], 0)
        self.assertTrue(any('季师傅' in str(m) for m in game.dump()['people']['阿岚']['memory']))

    def test_last_minute_recall_and_independent_handoffs(self):
        game = Campaign(18)
        for day in (1, 2):
            order(game, 'extend')
            advance(game, 'day')
        order(game, 'extend')
        until(game, 3, 16)
        self.assertTrue(game.dump()['resolution'])
        self.assertIsNone(game.snapshot()['outcome'])
        checkpoint = game.dump()
        order(game, 'one')
        advance(game, 'shift')
        self.assertIsNone(game.snapshot()['outcome'])
        self.assertTrue(all(r['owner'] == '市政' for r in game.dump()['handovers'] if r['day'] == 3))
        other = Campaign.restore(checkpoint)
        advance(other, 'shift')
        self.assertFalse(other.snapshot()['outcome']['won'])
        for r in other.dump()['handovers'][-2:]:
            p = other.dump()['people'][r['who']]
            self.assertEqual(p['place'], r['station'])
            self.assertFalse(any(m['tag'] == 'overtime' and m['day'] == 3 for m in p['memory']))

    def test_late_water_order_spends_one_real_support_shift(self):
        game = Campaign(18)
        until(game, 1, 16)
        self.assertNotIn('teach', [o['id'] for o in game.snapshot()['orders']])
        before = game.dump()['water']
        order(game, 'water')
        advance(game, 'shift')
        self.assertGreater(game.dump()['water'], before)
        other = Campaign(18)
        order(other, 'teach')
        until(other, 1, 12)
        self.assertFalse({'water', 'rest'} & {o['id'] for o in other.snapshot()['orders']})

    def test_closed_roll_call_only_allows_changes_to_existing_loans(self):
        quiet = Campaign(18)
        advance(quiet)
        ids = {o['id'] for o in quiet.snapshot()['orders']}
        self.assertFalse({'one', 'extend'} & ids)
        before = quiet.dump()
        with self.assertRaises(ValueError):
            order(quiet, 'one')
        self.assertEqual(quiet.dump(), before)
        self.assertIn('点名已结束', quiet.snapshot()['briefing'])

        active = Campaign(18)
        order(active, 'extend')
        until(active, 1, 16)
        self.assertEqual(
            next(o['label'] for o in active.snapshot()['orders'] if o['id'] == 'one'), '撤回续借，今晚归还借班人员'
        )
        order(active, 'one')
        self.assertTrue(any('今晚归还' in e['text'] for e in active.snapshot()['board']))
        advance(active, 'shift')
        self.assertTrue(all(not active.people[n]['debt'] for n in active.data['site_crew']))

    def test_private_rest_promise_followed_by_actual_relief_or_missed_shift(self):
        game = Campaign(18)
        game.act({'type': 'letter', 'to': '林禾', 'text': '林禾今日补休。'})
        granted = Campaign.restore(game.dump())
        order(granted, 'rest')
        advance(granted, 'shift')
        advance(game, 'shift')
        self.assertTrue(any('替班人今天到了' in e['text'] for e in granted.snapshot()['inbox']))
        self.assertTrue(any('没人替我' in e['text'] for e in game.snapshot()['inbox']))

    def test_partial_takeover_only_and_cover_worker_keeps_the_key(self):
        game = Campaign(18)
        for _ in range(2):
            order(game, 'extend')
            advance(game, 'day')
        order(game, 'extend')
        until(game, 3, 16)
        game.act({'type': 'letter', 'to': '林禾', 'text': '林禾今日补休。'})
        order(game, 'rest')
        advance(game, 'shift')
        h = game.dump()['handovers'][-2:]
        self.assertEqual([(r['station'], r['owner']) for r in h], [('下层泵房', '反叛者'), ('中层水渠', '市政')])
        self.assertEqual(h[-1]['who'], '许澄')
        self.assertIsNone(game.snapshot()['outcome'])

    def test_final_handoff_can_lose_on_day_ten(self):
        game = Campaign(5)
        for day in range(1, 11):
            order(game, 'water' if day < 7 else 'extend')
            s = advance(game, 'day')
            if day < 10:
                self.assertIsNone(s['outcome'])
        self.assertEqual((s['day'], s['time'], s['outcome']['won']), (10, '18:00', False))
        self.assertEqual({r['owner'] for r in game.dump()['handovers'][-2:]}, {'反叛者'})

    def test_model_failure_does_not_strand_private_mail(self):
        def unavailable(name, text, context):
            raise OSError('unavailable')

        game = Campaign(18, responder=unavailable)
        game.act({'type': 'letter', 'to': '顾言', 'text': '蓝本子收到吗？'})
        s = advance(game)
        self.assertIn('本地规则', s['backend'])
        self.assertIn('蓝本子', next(e['text'] for e in reversed(s['inbox']) if e['from'] == '顾言'))

    def test_overtime_has_a_work_benefit_and_can_break_a_dinner_date(self):
        game = Campaign(18)
        normal = Campaign.restore(game.dump())
        order(game, 'extend')
        until(game, 1, 20)
        until(normal, 1, 20)
        self.assertGreater(game.dump()['spares'], normal.dump()['spares'])
        self.assertTrue(any(e['from'] == '周梨' and '今天桌边留了空位' in e['text'] for e in game.snapshot()['events']))
        self.assertTrue(
            any(
                e['from'] == '周梨' and e['kind'] == 'talk' and '豆荚' in e['text']
                for e in normal.snapshot()['events']
            )
        )
        dry = Campaign(18)
        for _ in range(3):
            order(dry, 'one')
            advance(dry, 'day')
        self.assertGreater(dry.dump()['wilted'], 0)
        self.assertTrue(any('一畦青菜失收' in e['text'] for e in dry.snapshot()['inbox']))

    def test_named_return_promise_requires_real_return(self):
        game = Campaign(18)
        game.act({'type': 'letter', 'to': '林禾', 'text': '林禾今天晚班归原岗。'})
        kept = Campaign.restore(game.dump())
        order(game, 'extend')
        order(kept, 'one')
        for copy, words in ((game, '仍留在借调台'), (kept, '已经回原岗')):
            s = advance(copy, 'shift')
            self.assertTrue(any(e['from'] == '林禾' and words in e['text'] for e in s['inbox']))

    def test_public_emergency_from_opening_save_can_be_prevented(self):
        founding = Campaign(23)
        state = founding.snapshot()
        self.assertIn('爆管', state['briefing'])
        self.assertTrue(any('蓄水' in e['text'] and '欠休' in e['text'] for e in state['board']))
        self.assertGreater(sum(p['debt'] for p in founding.people.values()), 0)
        watch, intervene = (Campaign.restore(founding.dump()) for _ in range(2))
        advance(watch, 'day')
        self.assertTrue(any(e.get('tag') == 'petition' for e in watch.snapshot()['board']))
        self.assertFalse(watch.data['outcome'])
        self.assertIn('第2天14时', watch.snapshot()['briefing'])
        self.assertNotIn('明日', watch.snapshot()['briefing'])
        from_warning = Campaign.restore(watch.dump())
        order(from_warning, 'water')
        advance(from_warning, 'shift')
        self.assertFalse(from_warning.data['outcome'])
        self.assertFalse(from_warning.data['resolution'])
        for game, orders in ((watch, ()), (intervene, ('one', 'water')), (from_warning, ('one', 'water'))):
            while not game.data['outcome']:
                if game.hour == 8:
                    for k in orders:
                        order(game, k)
                advance(game, 'day')
        self.assertFalse(watch.data['outcome']['won'])
        self.assertTrue(intervene.data['outcome']['won'])
        self.assertTrue(from_warning.data['outcome']['won'])
        self.assertTrue(all(h['owner'] == '反叛者' for h in watch.data['handovers'][-2:]))
        self.assertEqual(watch.data['handovers'][-1]['day'], watch.data['day'])
        self.assertTrue(any(e['day'] < watch.day and e.get('tag') == 'petition' for e in watch.data['log']))

    def test_water_crews_can_still_present_new_evidence_after_the_vote(self):
        g = Campaign(23)
        advance(g, 'day')
        until(g, 2, 16)
        self.assertEqual(g.data['resolution']['cause'], 'outage')
        self.assertIsNone(g.data['outcome'])
        order(g, 'water')
        advance(g, 'shift')
        self.assertIsNone(g.data['outcome'])
        self.assertTrue(any(e.get('tag') == 'repair' and e['time'] == '18:00' for e in g.data['log']))
        self.assertEqual({h['owner'] for h in g.data['handovers'][-2:]}, {'市政'})
        self.assertFalse(g.data['damage']['active'])

    def test_opening_conditions_can_be_replayed_independently_of_seed(self):
        for seed in (18, 23, 847):
            calm = Campaign(seed, opening='routine')
            damaged = Campaign(seed, opening='rupture')
            self.assertEqual(calm.snapshot()['opening'], 'routine')
            self.assertEqual(damaged.snapshot()['opening'], 'rupture')
            self.assertIsNone(calm.data['damage'])
            self.assertTrue(damaged.data['damage']['active'])
            self.assertEqual(damaged.snapshot(), Campaign.restore(damaged.dump()).snapshot())
        with self.assertRaises(ValueError):
            Campaign(18, opening='missing')

    def test_quiet_baseline_and_emergency_opportunity_are_public(self):
        calm = Campaign(18)
        tense = Campaign(23)
        self.assertEqual(calm.data['water'], 4)
        self.assertFalse(any(p['debt'] for p in calm.people.values()))
        self.assertLess(tense.data['water'], calm.data['water'])
        self.assertGreater(tense.data['backlog'], calm.data['backlog'])
        for n, p in tense.people.items():
            if p['debt']:
                self.assertTrue(any('欠休' in m['text'] for m in p['memory']))

    def test_local_water_readings_raise_a_limited_counteroffer_and_cost_time(self):
        g = Campaign(18)
        until(g, 6, 14)
        offer = next(p for p in g.snapshot()['proposals'] if p.get('kind') == 'filter' and p['day'] == 6)
        helper = offer['helper']
        self.assertIn('两次', offer['text'])
        self.assertTrue(
            any(m['tag'] == 'filter_witness' and m['day'] == 5 for m in g.people[offer['from']]['memory'])
        )
        wet, quiet, formal = (Campaign.restore(g.dump()) for _ in range(3))
        order(wet, next(c['id'] for c in offer['choices'] if c['decision'] == 'approved'))
        order(formal, 'water')
        self.assertEqual(wet.data['water'], quiet.data['water'])
        for world in (wet, quiet, formal):
            advance(world, 'shift')
        self.assertEqual(wet.data['water'], quiet.data['water'] + 1)
        self.assertGreater(formal.data['water'], wet.data['water'])
        self.assertEqual(wet.people[helper]['place'], '中层水渠')
        self.assertLess(wet.people[helper]['energy'], quiet.people[helper]['energy'])
        self.assertEqual(wet.snapshot()['proposals'][-1]['status'], 'completed')

    def test_routine_persistent_redline_can_be_negotiated_before_new_dispatch(self):
        g = Campaign(8)
        until(g, 8, 16)
        self.assertTrue(any(e.get('tag') == 'petition' and '多日' in e['text'] for e in g.data['log']))
        self.assertIsNone(g.data['outcome'])
        rescue = Campaign.restore(g.dump())
        advance(g, 'day')
        advance(g, 'shift')
        self.assertFalse(g.data['outcome']['won'])
        order(rescue, 'water')
        advance(rescue, 'shift')
        advance(rescue, 'day')
        advance(rescue, 'shift')
        self.assertIsNone(rescue.data['outcome'])
        calm = Campaign(18)
        for _ in range(10):
            order(calm, 'water')
            advance(calm, 'day')
        self.assertFalse(any(p.get('kind') == 'filter' for p in calm.snapshot()['proposals']))

    def test_last_minute_formal_clean_preempts_short_shift_and_preserves_water_math(self):
        g = Campaign(18)
        until(g, 6, 14)
        row = next(p for p in g.snapshot()['proposals'] if p.get('kind') == 'filter')
        order(g, next(c['id'] for c in row['choices'] if c['decision'] == 'approved'))
        until(g, 6, 16)
        before = g.data['water']
        order(g, 'water')
        advance(g, 'shift')
        # Both helpers and the duty on the same filter would otherwise claim the same inlet.
        self.assertEqual(g.data['water'], min(6, before + 3))
        self.assertEqual(g.snapshot()['proposals'][-1]['status'], 'failed')
        self.assertFalse(any(e.get('socialAction') == 'filtered' and e['day'] == 6 for e in g.data['log']))

    def test_claims_without_corroboration_can_end_with_one_layer_still_governing(self):
        g = Campaign(18)
        until(g, 8, 16)
        self.assertTrue(any(e.get('tag') == 'local_petition' for e in g.snapshot()['board']))
        self.assertIsNone(g.data['petition'])
        self.assertTrue(
            any(
                '原单' in e['text']
                for e in g.data['log']
                if e['from'] == '陈冬' and e.get('socialAction') == 'hold_dispatch'
            )
        )
        while not g.data['outcome']:
            advance(g, 'day')
        self.assertTrue(g.data['outcome']['won'])
        self.assertTrue(all(h['owner'] == '市政' for h in g.data['handovers']))

    def test_at_1600_verified_cross_layer_takeover_can_still_be_reversed(self):
        g = Campaign(8)
        until(g, 9, 16)
        self.assertIsNotNone(g.data['resolution'])
        self.assertIsNone(g.data['outcome'])
        saved = g.dump()
        rescued = Campaign.restore(saved)
        order(rescued, 'water')
        advance(rescued, 'shift')
        self.assertIsNone(rescued.data['outcome'])
        self.assertTrue(all(r['owner'] == '市政' for r in rescued.data['handovers'][-2:]))
        advance(g, 'shift')
        self.assertFalse(g.data['outcome']['won'])
        self.assertEqual(len({r['who'] for r in g.data['handovers'][-2:]}), 2)

    def test_endings_reject_changes_and_bad_actions_are_atomic(self):
        game = Campaign(0)
        for action in [
            {'type': 'letter', 'to': '无此人', 'text': '你好'},
            {'type': 'order', 'id': '假指令'},
            {'type': 'advance', 'target': 'year'},
        ]:
            old = game.dump()
            with self.assertRaises(ValueError):
                game.act(action)
            self.assertEqual(old, game.dump())
        while not game.snapshot()['outcome']:
            order(game, 'water')
            advance(game, 'day')
        self.assertTrue(game.snapshot()['outcome']['won'])
        old = game.dump()
        with self.assertRaises(ValueError):
            order(game, 'one')
        self.assertEqual(old, game.dump())


if __name__ == '__main__':
    unittest.main()
