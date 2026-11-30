import unittest
from unittest.mock import patch

from bunker.pixel.campaign import Campaign
from bunker.pixel.notebook import resident_notebook
from tests.pixel.test_pixel_campaign import advance, order, until


class PersonalPursuits(unittest.TestCase):
    def test_all_residents_have_a_distinct_concrete_aim_in_their_real_notebook(self):
        g = Campaign(18)
        summaries = [resident_notebook(g, n)['priority'] for n in g.people]
        self.assertEqual(len(set(summaries)), 24)
        self.assertTrue(all(s.strip() for s in summaries))
        self.assertTrue(all(g.people[n]['priority'].strip() for n in g.people))
        self.assertFalse(any(e.get('socialAction') == 'made_pattern' for e in g.data['log']))
        for n in g.people:
            g.act(dict(type='letter', to=n, text='上班以外，你自己有什么爱好？'))
        advance(g)
        answers = [e for e in g.snapshot()['inbox'] if e.get('backend') == '本人记录']
        self.assertEqual(len({e['text'] for e in answers}), 24)

    def test_normal_loan_order_can_replace_learning_from_a_colleague_with_independent_practice(self):
        g = Campaign(4)
        advance(g, 'day')
        old = g.dump()
        for borrow in (False, True):
            b = Campaign.restore(old)
            if borrow:
                order(b, 'one')
            until(b, 3, 12)
            notes = b.people['顾言']['memory']
            self.assertEqual(any(m['tag'] == 'worked' and m['day'] == 2 for m in notes), borrow)
            self.assertEqual(
                any(m['tag'] == 'pattern_sample' and m['day'] == 2 and '档案值班员' in m['text'] for m in notes),
                not borrow,
            )
            result = next(
                m for m in notes if m['day'] == 3 and m['tag'] in ('pattern_used', 'pattern_checked')
            )
            self.assertEqual(
                (result['time'], result['tag']),
                ('08:00', 'pattern_checked') if borrow else ('12:00', 'pattern_used'),
            )
            reports = [
                m for m in b.people['档案值班员']['memory'] if m['tag'] == 'pattern_feedback' and '顾言' in m['text']
            ]
            self.assertEqual(len(reports), int(not borrow))

    def test_practice_sharing_and_later_use_are_separate_local_events(self):
        g = Campaign(18)
        until(g, 7, 14)
        log = {e['id']: e for e in g.data['log']}
        used = [e for e in log.values() if e.get('socialAction') == 'used_pattern']
        self.assertTrue(used)
        for use in used:
            showing = log[use['because']]
            self.assertEqual(showing['socialAction'], 'showed_pattern')
            maker = log[showing['because']]
            self.assertEqual(maker['socialAction'], 'made_pattern')
            self.assertEqual((maker['from'], showing['to']), (showing['from'], use['from']))
            self.assertLess(showing['day'], use['day'])
            self.assertIn(showing['technique'], use['text'])
            own = log[g.people[use['from']]['pursuit']['made']]
            self.assertNotEqual(own['technique'], showing['technique'])
            self.assertTrue(any(m['source'] == showing['id'] for m in g.people[use['from']]['memory']))
            self.assertEqual(use['place'], g.people[use['from']]['pursuit']['workplace'])
        public = next(iter(used))
        for other in g.people:
            if other not in (public['from'], log[public['because']]['from']):
                self.assertFalse(any(m['source'] == public['because'] for m in g.people[other]['memory']))

    def test_migration_does_not_create_schooling_or_a_sample_history(self):
        live = Campaign(18)
        until(live, 1, 12)
        old = live.dump()
        for person in old['people'].values():
            person.pop('pursuit', None)
        old['people']['雪莉']['priority'] = ''
        before = len(old['log'])
        restored = Campaign.restore(old)
        self.assertEqual(len(restored.data['log']), before)
        self.assertTrue(restored.people['雪莉']['priority'])
        for n, p in restored.people.items():
            made = [m['source'] for m in p['memory'] if m['tag'] == 'pattern_made']
            self.assertEqual(p['pursuit'].get('made'), made[-1] if made else None)
        self.assertEqual(restored.dump(), Campaign.restore(restored.dump()).dump())

    def test_maker_only_learns_from_the_users_reply_and_later_files_it_on_their_own_break(self):
        g = Campaign(18)
        until(g, 8, 14)
        log = {e['id']: e for e in g.data['log']}
        followups = [e for e in log.values() if e.get('socialAction') == 'reviewed_pattern']
        self.assertTrue(followups)
        finish = followups[0]
        feedback = log[finish['because']]
        actual = log[feedback['because']]
        self.assertEqual(feedback['kind'], 'letter')
        self.assertEqual(feedback['from'], actual['from'])
        self.assertEqual(feedback['to'], finish['from'])
        self.assertEqual(actual['socialAction'], 'used_pattern')
        self.assertLess(feedback['day'], finish['day'])
        self.assertIn('回信', finish['text'])
        g.act(dict(type='letter', to=finish['from'], text='你的样卡给谁用过，后来有人回信吗？'))
        advance(g)
        answer = g.snapshot()['inbox'][-1]
        self.assertEqual(answer.get('because'), feedback['id'])
        self.assertIn(feedback['from'], answer['text'])

    def test_a_real_missed_lunch_can_move_practice_before_the_next_shift(self):
        g = Campaign(18)
        until(g, 2, 8)
        before = [
            e
            for e in g.data['log']
            if e.get('socialAction') in ('made_pattern', 'waited_for_pattern')
            and e['day'] == 2
            and e['time'] == '08:00'
        ]
        self.assertTrue(before)
        for e in before:
            proof = next(x for x in g.data['log'] if x['id'] == e['breakSource'])
            self.assertEqual(proof['day'], 1)
            self.assertIn(e['from'], (proof['from'], proof['to']))
        self.assertTrue(any(e['from'] == '季师傅' for e in before))


if __name__ == '__main__':
    unittest.main()
