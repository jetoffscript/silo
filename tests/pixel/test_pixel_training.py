import unittest

from bunker.pixel.campaign import Campaign


def until(g, day, hour):
    while (g.day, g.hour) < (day, hour):
        g.act(dict(type='advance'))


class WorkshopLessons(unittest.TestCase):
    def test_mentor_hears_about_solo_work_only_when_the_pupil_shows_the_record(self):
        g = Campaign(18, opening='routine')
        until(g, 2, 14)
        receipt = next(e for e in g.data['log'] if e.get('trainingAction') == 'verified')
        self.assertEqual(receipt['from'], '阿岚')
        self.assertFalse(any(m['source'] == receipt['id'] for m in g.people['季师傅']['memory']))
        until(g, 3, 12)
        shown = next(e for e in g.data['log'] if e.get('trainingAction') == 'present')
        self.assertEqual(shown['because'], receipt['id'])
        self.assertEqual((shown['from'], shown['to'], shown['place']), ('阿岚', '季师傅', '下层工具间'))
        feedback = next(e for e in g.data['log'] if e.get('trainingAction') == 'review')
        self.assertEqual(feedback['because'], shown['id'])
        self.assertFalse(any(m['source'] == shown['id'] for m in g.people['顾言']['memory']))
        self.assertIn(receipt['trainingJob'], shown['text'])
        lessons = [
            e['text'] for e in g.data['log'] if e['kind'] == 'talk' and e['from'] == '季师傅' and e['to'] == '阿岚'
        ]
        self.assertEqual(len(lessons), len(set(lessons)))

    def test_direct_questions_can_distinguish_solo_work_from_later_testimony(self):
        g = Campaign(18)
        until(g, 3, 8)
        question = '阿岚昨天独立销了哪张工单？是你亲眼看她完工，还是她拿签单来告诉你的？'
        for n in ('阿岚', '季师傅', '顾言'):
            g.act(dict(type='letter', to=n, text=question))
        g.act(dict(type='advance'))
        answers = {e['from']: e for e in g.snapshot()['inbox'][-3:]}
        self.assertIn('苗床分水阀', answers['阿岚']['text'])
        for n in ('季师傅', '顾言'):
            self.assertNotIn('苗床分水阀', answers[n]['text'])
        until(g, 3, 12)
        g.act(dict(type='letter', to='季师傅', text=question))
        g.act(dict(type='advance'))
        self.assertIn('看到的是签单', g.snapshot()['inbox'][-1]['text'])

    def test_support_only_counts_on_site_and_allows_earlier_solo_work(self):
        g = Campaign(18, map_version=3)
        until(g, 1, 9)
        saved = g.dump()
        until(g, 1, 14)
        self.assertFalse(any(e.get('trainingAction') == 'verified' for e in g.data['log']))
        supported = Campaign.restore(saved)
        before = {n: supported.people[n]['energy'] for n in ('苏牧', '许澄')}
        supported.act({'type': 'order', 'id': 'teach'})
        self.assertFalse(supported.data['support_used'])
        until(supported, 1, 12)
        work = [e for e in supported.data['log'] if e.get('trainingAction') == 'staff']
        self.assertEqual({e['from'] for e in work}, set(before))
        for e in work:
            self.assertEqual(e['place'], '下层工具间')
            self.assertEqual(supported.people[e['from']]['place'], e['place'])
            self.assertLess(supported.people[e['from']]['energy'], before[e['from']])
        self.assertTrue(supported.data['support_used'])
        until(supported, 1, 14)
        self.assertEqual(supported.data['backlog'] + 1, g.data['backlog'])
        self.assertEqual(
            next(e['from'] for e in supported.data['log'] if e.get('trainingAction') == 'verified'), '阿岚'
        )

    def test_duty_or_exhaustion_cancels_formal_support_and_releases_quota(self):
        for cause in ('on_loan', 'exhausted'):
            with self.subTest(cause=cause):
                g = Campaign(18)
                if cause == 'on_loan':
                    g.act({'type': 'order', 'id': 'one'})
                else:
                    g.people['许澄']['energy'] = 25
                g.act({'type': 'order', 'id': 'teach'})
                until(g, 1, 12)
                self.assertFalse(g.data['support_used'])
                self.assertFalse(any(e.get('trainingAction') == 'staff' for e in g.data['log']))
                reply = g.snapshot()['inbox'][-1]
                self.assertIn('支援名额', reply['text'])
                self.assertIn('water', {o['id'] for o in g.snapshot()['orders']})
                if cause == 'on_loan':
                    self.assertEqual(g.people['阿岚']['place'], '下层检修台')
                else:
                    self.assertEqual(g.data['training'], 1)
                g.act({'type': 'order', 'id': 'water'})
                until(g, 1, 14)
                self.assertTrue(
                    any(e.get('socialAction') == 'formal_water' and e['added'] > 0 for e in g.data['log'])
                )

    def test_pupil_trains_another_worker_and_they_later_sign_an_actual_ticket(self):
        g = Campaign(18, map_version=3)
        until(g, 3, 9)
        saved = g.dump()
        g.act({'type': 'order', 'id': 'teach'})
        until(g, 3, 12)
        exam = next(e for e in g.data['log'] if e.get('trainingAction') == 'blind_check')
        graduate = exam['operator']
        self.assertIn(graduate, ('苏牧', '许澄'))
        self.assertEqual(exam['coach'], '阿岚')
        self.assertLess(g.data['log'][int(exam['qualification'][1:]) - 1]['day'], g.day)
        known = [n for n in g.people if any(m['source'] == exam['id'] for m in g.people[n]['memory'])]
        self.assertCountEqual(known, ('苏牧', '许澄', '季师傅', '阿岚'))
        for n in (graduate, '顾言'):
            g.act({'type': 'letter', 'to': n, 'text': '今天工具间谁带谁盲校、谁签了复核？你在场吗？'})
        until(g, 3, 14)
        answers = {e['from']: e['text'] for e in g.snapshot()['inbox'] if e.get('replyTo')}
        self.assertIn(graduate, answers[graduate])
        self.assertNotIn(graduate, answers['顾言'])
        again = Campaign.restore(g.dump())
        control = Campaign.restore(saved)
        until(g, 6, 14)
        until(again, 6, 14)
        until(control, 6, 14)
        checked = [
            e for e in g.data['log'] if e.get('trainingAction') == 'verified' and e['from'] == graduate
        ]
        self.assertTrue(checked)
        self.assertEqual(checked[0]['because'], exam['id'])
        self.assertGreater(checked[0]['day'], exam['day'])
        self.assertFalse(
            any(e.get('trainingAction') == 'verified' and e['from'] == graduate for e in control.data['log'])
        )
        self.assertEqual(g.dump(), again.dump())

    def test_replacing_the_order_before_lunch_cancels_the_class_without_spending_it(self):
        g = Campaign(18)
        g.act({'type': 'order', 'id': 'teach'})
        until(g, 1, 9)
        g.act({'type': 'order', 'id': 'water'})
        until(g, 1, 14)
        self.assertFalse(any(e.get('trainingAction') in ('staff', 'blind_check') for e in g.data['log']))
        self.assertEqual(
            next(e['added'] for e in g.data['log'] if e.get('socialAction') == 'formal_water'), 3
        )

    def test_old_two_lesson_notebook_preserves_only_its_pupils_qualification(self):
        g = Campaign(18)
        until(g, 2, 12)
        old = g.dump()
        for e in old['log']:
            e.pop('trainingAction', None)
        restored = Campaign.restore(old)
        until(restored, 2, 14)
        check = next(e for e in restored.data['log'] if e.get('trainingAction') == 'verified')
        self.assertEqual(check['from'], '阿岚')
        self.assertFalse(
            any(m['tag'] == 'training_pass' for p in restored.people.values() for m in p['memory'])
        )
        self.assertTrue(
            all(
                not any(m['source'] == check['id'] for m in restored.people[n]['memory'])
                for n in ('苏牧', '许澄', '季师傅')
            )
        )

    def test_a_witness_can_distinguish_an_unrelated_name_from_an_attendee(self):
        g = Campaign(18)
        g.act({'type': 'order', 'id': 'teach'})
        until(g, 1, 12)
        g.act({'type': 'letter', 'to': '许澄', 'text': '今天是顾言亲自做的盲校吗？'})
        until(g, 1, 14)
        answer = next(e['text'] for e in reversed(g.snapshot()['inbox']) if e.get('replyTo'))
        self.assertIn('顾言', answer)
        self.assertIn('阿岚', answer)

    def test_passing_the_trial_and_merely_witnessing_it_give_different_answers_before_a_real_ticket(self):
        g = Campaign(18, map_version=3)
        until(g, 3, 9)
        g.act({'type': 'order', 'id': 'teach'})
        until(g, 3, 12)
        exam = next(e for e in g.data['log'] if e.get('trainingAction') == 'blind_check')
        for n in (exam['operator'], exam['reader']):
            g.act({'type': 'letter', 'to': n, 'text': '你自己已经学会校表了吗？你签过真实的工单吗？'})
        until(g, 3, 14)
        answers = {e['from']: e['text'] for e in g.snapshot()['inbox'] if e.get('replyTo')}
        self.assertIn('我自己通过', answers[exam['operator']])
        self.assertIn('还没有', answers[exam['operator']])
        self.assertIn('复核', answers[exam['reader']])
        self.assertNotIn('我自己通过', answers[exam['reader']])

    def test_after_graduating_a_question_about_pump_work_recalls_the_real_ticket(self):
        g = Campaign(18, map_version=3)
        until(g, 3, 9)
        g.act({'type': 'order', 'id': 'teach'})
        until(g, 6, 14)
        receipt = next(e for e in g.data['log'] if e.get('trainingAction') == 'verified' and e['day'] == 6)
        g.act({'type': 'letter', 'to': receipt['from'], 'text': '通过盲校之后，你在泵房独立签过什么工单？'})
        until(g, 6, 16)
        answer = next(e['text'] for e in reversed(g.snapshot()['inbox']) if e.get('replyTo'))
        self.assertIn(receipt['trainingJob'], answer)
        self.assertIn('自己签', answer)

    def test_four_real_canal_shifts_leave_too_little_energy_for_the_next_funded_class(self):
        g = Campaign(18, map_version=3)
        for day in range(1, 5):
            g.act({'type': 'order', 'id': 'water'})
            until(g, day + 1, 8)
        label = next(o['label'] for o in g.snapshot()['orders'] if o['id'] == 'teach')
        self.assertIn('苏牧精力37', label)
        g.act({'type': 'order', 'id': 'teach'})
        until(g, 5, 12)
        self.assertFalse(g.data['support_used'])
        self.assertFalse(any(e.get('trainingAction') == 'blind_check' for e in g.data['log']))
