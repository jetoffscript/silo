import unittest

from bunker.pixel.campaign import Campaign


def ask(game, name, text):
    game.act({'type':'letter', 'to':name, 'text':text})
    game._step()
    return next(e for e in reversed(game.data['log']) if e['from'] == name and e.get('backend'))


class AdviceAtWork(unittest.TestCase):
    def test_two_people_can_read_different_pages_of_the_same_bench_total(self):
        g = Campaign(18, opening='rupture', map_version=3)
        g.act({'type':'order','id':'one'})
        g._step()
        attending = g.data['site_crew'][0]
        before = g.dump()
        question = '请查今天的检修台账，把现在还没修的件数告诉我。'
        for name, seen in ((attending, True), ('柏宁', False)):
            copy = Campaign.restore(before)
            copy.responder = lambda *_:'我已经查到了，具体数字以后告诉您。'
            row = ask(copy, name, question)
            if seen:
                self.assertIn('09:00', row['text'])
                self.assertIn(f"{g.data['backlog']}件", row['text'])
                self.assertIn(row['because'], [m['source'] for m in copy.people[name]['memory']])
            else:
                self.assertNotIn('已经查到', row['text'])
                self.assertNotIn('because', row)
            self.assertNotIn('以后告诉', row['text'])

    def test_policy_opinion_uses_the_residents_book_and_creates_no_order(self):
        g = Campaign(731, opening='rupture', map_version=3)
        before = g.data['support']
        g.responder = lambda *_:'我会尽快处理好这些事务。'
        result = ask(g,'林禾','水渠现在三格，晚间苗床要两格。清渠与补休只能做一个。你希望我先做哪件？请告诉我你担心什么。')
        self.assertNotIn('处理好', result['text'])
        self.assertTrue(any(w in result['text'] for w in ('先清渠','先补休','先核对')))
        self.assertEqual(g.data['support'], before)
        self.assertNotIn('我读到3格', result['text'])

    def test_water_report_names_source_and_distinguishes_hearsay_from_being_there(self):
        g = Campaign(731, opening='rupture', map_version=3)
        for cmd in ('one','water'):
            g.act({'type':'order','id':cmd})
        while (g.day,g.hour) < (2,8):
            g._step()
        for who, evidence in [('唐梅','我在渠边'),('陈冬','晚班领班写来'),('柏宁','没有')]:
            reply = ask(Campaign.restore(g.dump()),who,'渠口那把尺你最后一趟看到几格？是你自己量的吗？')
            self.assertIn(evidence,reply['text'])
            if who != '柏宁':
                self.assertIn('3格',reply['text'])
                self.assertIn('第1天',reply['text'])
            else:
                self.assertNotIn('because',reply)

    def test_hearsay_about_someone_elses_plans_is_not_the_readers_hobby(self):
        g = Campaign(731,map_version=3)
        reply = ask(g,'苏牧','你听说有人打算不去接下一班了吗？谁是这么对你说的？')
        self.assertNotIn('画',reply['text'])
        self.assertNotIn('because',reply)


class IntakeMail(unittest.TestCase):
    def test_foreman_explains_only_the_actual_forwarded_intake(self):
        g = Campaign(28, opening='seed', profiles='varied', map_version=3)
        g.act(dict(type='advance', target='day'))
        saved = g.dump()
        original = next(e for e in g.snapshot()['inbox'] if e['day']==2 and e.get('intakeSlip'))
        for question in ('为什么今天先查泵房压力表？','昨天下午的水尺是几格，谁告诉你的？'):
            play = Campaign.restore(saved)
            play.act(dict(type='letter', to=original['from'], replyTo=original['id'], text=question))
            state = play.act(dict(type='advance',target='step'))
            answer = state['inbox'][-1]
            self.assertEqual(answer.get('because'), original['intakeSlip'])
            self.assertIn('登记台',answer['text'])
            self.assertIn('0格',answer['text'])
            self.assertNotIn('我在渠边',answer['text'])
        outsider = ask(Campaign.restore(saved),'柏宁','昨天水尺是多少格？')
        self.assertNotEqual(outsider.get('because'), original['intakeSlip'])
        self.assertNotIn('登记台',outsider['text'])

    def test_routine_intake_knows_its_own_order_but_has_no_expedite_notice(self):
        game = Campaign(3, opening="seed", profiles="varied", map_version=3)
        state = game.act(dict(type="advance", target="day"))
        letter = next(e for e in state["inbox"] if e["day"]==2 and e.get("facilityRecord",{}).get("kind")=="opening")
        self.assertNotIn("intakeSlip", letter)
        game.act(dict(type="letter", to=letter["from"], replyTo=letter["id"], text="为什么这么排工？"))
        reply = game.act(dict(type="advance",target="step"))["inbox"][-1]
        self.assertEqual(reply.get("because"), letter["id"])
        self.assertIn("滴灌头", reply["text"])
        self.assertNotIn("登记台转", reply["text"])


class PersonalRepairMail(unittest.TestCase):
    def test_worker_reads_their_own_signature_without_claiming_the_whole_crew(self):
        g = Campaign(4, opening='seed', profiles='varied', map_version=3)
        g.act(dict(type='advance', target='step'))
        report = next(e for e in g.snapshot()['inbox'] if e.get('repairSigner'))
        signer = report['repairSigner']
        source = report['because']
        signed_count = sum(row['count'] for row in report['repairs'])
        saved = g.dump()
        reply = ask(Campaign.restore(saved), signer, '你实际签了几件？')
        self.assertEqual(reply.get('because'), source)
        self.assertIn(f'签了{signed_count}件', reply['text'])
        other = ask(Campaign.restore(saved), '柏宁', '你今天实际签了几件？')
        self.assertNotEqual(other.get('because'), source)
        self.assertNotIn(signer, other['text'])
        self.assertIn('没有我署名', other['text'])

    def test_worker_can_account_for_a_lamp_repair_without_claiming_the_bench_signature(self):
        from bunker.pixel.equipment import inspect_with_lamp, store_finished_lamp

        g = Campaign(3, opening='seed', profiles='varied', map_version=3)
        repair = g._action('卢青', '试亮共同修好的手灯。', 'repair')
        store_finished_lamp(g, ('卢青','雪莉'), repair)
        self.assertEqual(inspect_with_lamp(g, '夜间照明线', '秦雨', 1), 1)
        receipt = g.snapshot()['inbox'][-1]
        saved = g.dump()
        for cmd in ('你实际签了几件？', '你亲自销了几张工单？'):
            play = Campaign.restore(saved)
            play.act(dict(type='letter', to='秦雨', replyTo=receipt['id'], text=cmd))
            reply = play.act(dict(type='advance',target='step'))['inbox'][-1]
            self.assertEqual(reply.get('because'), receipt['because'])
            self.assertIn('复测',reply['text'])
            self.assertIn('1件',reply['text'])
            self.assertIn('没有我署名',reply['text'])

    def test_pupil_counts_her_actual_pump_signature(self):
        g = Campaign(18, opening='routine', map_version=3)
        while (g.day, g.hour) < (2,14):
            g._step()
        receipt = next(e for e in g.data['log'] if e.get('trainingAction') == 'verified')
        reply = ask(g, receipt['from'], '你今天实际签了几件？')
        self.assertEqual(reply.get('because'), receipt['id'])
        self.assertIn('泵房', reply['text'])
        self.assertIn(receipt['trainingJob'], reply['text'])
