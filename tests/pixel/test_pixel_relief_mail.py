import unittest

from bunker.pixel.campaign import Campaign


def follow(g, day, hour):
    while (g.day, g.hour) < (day, hour) and not g.data['outcome']:
        g.act({'type': 'advance'})


def station(seed=16, day=2, hour=14, *, negotiated=True):
    g = Campaign(seed, map_version=3, negotiated_relief=negotiated)
    while (g.day, g.hour) < (day, hour):
        if g.hour == 8:
            g.act({'type': 'order', 'id': 'extend'})
        g.act({'type': 'advance'})
    return g


def ask(g, name, text, reply=None):
    action = {'type': 'letter', 'to': name, 'text': text}
    if reply:
        action['replyTo'] = reply
    g.act(action)
    g.act({'type': 'advance'})
    return next(e for e in reversed(g.snapshot()['inbox']) if e['from'] == name and e.get('replyTo'))


class ReliefMail(unittest.TestCase):
    request = '苏牧，日期核清了：今天18时能替阿岚到机械部工具间接一班吗？'

    def test_legacy_stalled_request_can_be_verified_and_signed_but_only_the_handoff_pays(self):
        g = station(negotiated=False)
        old = g.dump()
        r = next(r for r in old['relief'] if r.get('helper') == '苏牧')
        self.assertEqual(r['status'], 'unclear')
        old.pop('negotiatedRelief')
        g = Campaign.restore(old)
        before = g.people['阿岚']['debt']
        reply = ask(g, '苏牧', self.request)
        self.assertIn('签', reply['text'])
        self.assertEqual(g.people['阿岚']['debt'], before)
        self.assertTrue(any(p['from'] == '阿岚' for p in g.snapshot()['proposals']))
        g.act({'type': 'order', 'id': 'one'})
        follow(g, 2, 18)
        r = next(r for r in g.data['relief'] if r.get('helper') == '苏牧')
        self.assertEqual(r['status'], 'done')
        self.assertEqual(g.people['阿岚']['debt'], before - 1)
        self.assertEqual(g.people['苏牧']['place'], '机械部工具间')

    def test_same_request_can_receive_a_counteroffer_that_needs_two_answers_and_a_later_handoff(self):
        original = station()
        g = Campaign.restore(original.dump())
        g.act({'type': 'order', 'id': 'water'})
        counter = ask(g, '苏牧', self.request)
        self.assertIn('第3天', counter['text'])
        self.assertIn('清渠', counter['text'])
        pending = g.dump()
        for yes in (False, True):
            with self.subTest(yes=yes):
                b = Campaign.restore(pending)
                text = '同意改到第3天18时，请跟阿岚本人确认。' if yes else '今天办，明天不改了。'
                result = ask(b, '苏牧', text, counter['id'])
                r = next(r for r in b.data['relief'] if r.get('ask') == original.data['relief'][-1]['ask'])
                self.assertNotEqual(r['status'], 'done')
                if not yes:
                    self.assertNotEqual(r['status'], 'signed')
                    continue
                self.assertEqual(r['due'], 3)
                self.assertEqual(r['status'], 'signed')
                self.assertIn('阿岚', result['text'])
                follow(b, 3, 8)
                b.act({'type': 'order', 'id': 'one'})
                follow(b, 3, 18)
                self.assertEqual(r['status'], 'done')
                self.assertTrue(
                    any(
                        e.get('because') == r['reply'] and e.get('socialAction') == 'covered'
                        for e in b.data['log']
                    )
                )

    def test_old_signed_letter_survives_restore_while_a_new_worker_can_refuse_before_signing(self):
        for modern in (False, True):
            with self.subTest(modern=modern):
                g = Campaign(9, negotiated_relief=modern)
                g.act({'type': 'order', 'id': 'extend'})
                g.act({'type': 'advance', 'target': 'day'})
                g.act({'type': 'order', 'id': 'water'})
                for day in (3, 4, 5):
                    g.act({'type': 'advance', 'target': 'day'})
                    g.act({'type': 'order', 'id': 'extend'})
                follow(g, 5, 16)
                req = next(
                    r
                    for r in g.data['relief']
                    if r.get('broker') == '唐梅' and r['due'] == 5 and r['requester'] == '林禾'
                )
                self.assertEqual(req['helper'], '晚班领班')
                if modern:
                    self.assertEqual(req['status'], 'declined')
                    refusal = next(
                        m
                        for m in g.people['晚班领班']['memory']
                        if m['tag'] == 'sent:declined' and '罗川' in m['text']
                    )
                    self.assertEqual(g.people['晚班领班']['plan']['other'], '罗川')
                    self.assertEqual(g.data['log'][int(refusal['source'][1:]) - 1]['to'], '林禾')
                else:
                    self.assertEqual(req['status'], 'signed')
                    letter = g.data['log'][int(req['reply'][1:]) - 1].copy()
                    old = g.dump()
                    old.pop('negotiatedRelief')
                    restored = Campaign.restore(old)
                    self.assertEqual(restored.data['log'][int(req['reply'][1:]) - 1], letter)
                    follow(restored, 5, 18)
                    preserved = next(r for r in restored.data['relief'] if r.get('reply') == letter['id'])
                    self.assertEqual(preserved['status'], 'failed')
                    self.assertTrue(
                        any(
                            e.get('because') == letter['id'] and '答应的替班没落地' in e['text']
                            for e in restored.data['log']
                        )
                    )

    def test_own_debt_and_relationship_can_make_even_a_corrected_date_insufficient(self):
        tired = station(2, 5, 9)
        answer = ask(tired, '季师傅', '今天18时你愿意替阿岚到机械部工具间接一班吗？')
        self.assertIn('欠2班', answer['text'])
        self.assertNotIn('我已经回签', answer['text'])
        g = station()
        g.people['苏牧']['trust']['阿岚'] = 27
        rejected = ask(g, '苏牧', self.request)
        self.assertIn('不放心', rejected['text'])
        self.assertNotEqual(next(r['status'] for r in g.data['relief'] if r.get('helper') == '苏牧'), 'signed')

    def test_expired_counter_never_becomes_a_signed_shift_without_an_answer(self):
        g = station()
        g.act({'type': 'order', 'id': 'water'})
        counter = ask(g, '苏牧', self.request)
        self.assertIn('第3天', counter['text'])
        follow(g, 3, 18)
        r = next(r for r in g.data['relief'] if r.get('bargain', {}).get('original') == 2)
        self.assertEqual(r['bargain']['state'], 'closed')
        self.assertNotIn('reply', r)
        self.assertIn('点名已过', g.data['log'][int(r['bargain']['closed'][1:]) - 1]['text'])

    def test_wrong_dates_rooms_clock_times_and_third_party_queries_cannot_sign_someone_up(self):
        saved = station().dump()
        for recipient, text in (
            ('苏牧', '明天18时请替阿岚到机械部工具间接一班。'),
            ('苏牧', '今天18时请替阿岚到中层水渠接一班。'),
            ('苏牧', '今天17时请替阿岚到机械部工具间接一班。'),
            ('苏牧', '今晚七点请替阿岚接一班。'),
            ('苏牧', '今天18点半请替阿岚接一班。'),
            ('苏牧', '你已经替阿岚在机械部工具间接过班了吗？'),
            ('孟兰', '今晚18时请替阿岚到机械部工具间接一班。'),
        ):
            with self.subTest(recipient=recipient, text=text):
                g = Campaign.restore(saved)
                ask(g, recipient, text)
                r = next(r for r in g.data['relief'] if r.get('helper') == '苏牧')
                self.assertEqual(r['status'], 'unclear')
                self.assertFalse(r.get('bargain'))

    def test_an_informal_request_can_use_the_named_evening_hour(self):
        g = station()
        answer = ask(g, '苏牧', '今晚六点帮阿岚接个晚班，行吗？')
        self.assertIn('回签给阿岚', answer['text'])

    def test_hypothetical_consent_does_not_change_the_shift_and_a_repeated_yes_cannot_sign_twice(self):
        g = station()
        g.act({'type': 'order', 'id': 'water'})
        counter = ask(g, '苏牧', self.request)
        answer = ask(g, '苏牧', '如果我同意改到第3天，接下来会怎样？', counter['id'])
        self.assertIn('还在商量', answer['text'])
        request = next(r for r in g.data['relief'] if r.get('bargain'))
        self.assertEqual(request['status'], 'countered')
        ack1 = ask(g, '苏牧', '我接受第3天18时。', counter['id'])
        stamp = request['reply']
        ask(g, '苏牧', '同意，就按第3天18时。', counter['id'])
        self.assertEqual(request['reply'], stamp)
        self.assertEqual(ack1['because'], stamp)
        self.assertEqual(sum(e.get('coverAction') == 'agreed' for e in g.data['log']), 1)

    def test_an_applicant_can_refuse_the_counter_after_the_helper_offered_it(self):
        g = station()
        g.act({'type': 'order', 'id': 'water'})
        counter = ask(g, '苏牧', self.request)
        # Same negotiation and labor. Only the applicant's willingness to accept
        # this replacement changes; the mayor's consent cannot stand in for it.
        g.people['阿岚']['trust']['苏牧'] = 29
        answer = ask(g, '苏牧', '同意，先跟阿岚本人确认。', counter['id'])
        self.assertIn('我想另找', answer['text'])
        r = next(r for r in g.data['relief'] if r.get('bargain'))
        self.assertEqual(r['status'], 'declined')
        self.assertNotIn('reply', r)
        no = g.data['log'][int(r['bargain']['closed'][1:]) - 1]
        self.assertEqual((no['from'], no['to']), ('阿岚', '苏牧'))
