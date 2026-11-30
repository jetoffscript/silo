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
