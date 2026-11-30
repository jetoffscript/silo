import unittest

from bunker.pixel.campaign import Campaign


class Promises(unittest.TestCase):
    def test_describing_a_request_or_reporting_someone_elses_plan_is_not_a_promise(self):
        g = Campaign(18)
        for text in ('林禾今天想补休。', '雪莉说林禾明天补休。', '请查一下林禾今天的补休记录。',
                     '记得今天林禾提过补休这件事。', '林禾今天不补休。', '取消林禾今天的归建。', '如果能派到替班员，林禾今天补休。'):
            g.act(dict(type='notice', text=text))
        self.assertEqual(g.data['pledges'], [])

    def test_independent_promises_have_their_own_days_people_and_tasks(self):
        g = Campaign(18)
        g.act(dict(type='notice', text='林禾今天补休，陈冬明天归原岗。'))
        self.assertEqual([(p['to'],p['due'],p['kind']) for p in g.data['pledges']],
                         [('林禾',1,'rest'),('陈冬',2,'return')])

    def test_repeated_words_about_one_shift_do_not_triple_trust_or_grievance(self):
        start = Campaign(18)
        for do_rest in (True,False):
            result = []
            for repeats in (1,3):
                g = Campaign.restore(start.dump())
                for _ in range(repeats):
                    g.act(dict(type='letter',to='林禾',text='我答应你，今天补休。'))
                sources = [e['id'] for e in g.data['log'] if e['from'] == '市长']
                if do_rest:
                    g.act(dict(type='order',id='rest'))
                g.act(dict(type='advance',target='shift'))
                receipts = [e for e in g.snapshot()['inbox'] if 'promiseKept' in e]
                self.assertEqual(len(receipts),1)
                self.assertIn(receipts[0]['because'],sources)
                result.append((g.people['林禾']['trust']['市长'],g.people['林禾']['grievance']))
            self.assertEqual(*result)
