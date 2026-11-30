import unittest

from bunker.pixel.campaign import Campaign


class MailClock(unittest.TestCase):
    def test_a_participant_answers_about_the_day_the_mayor_wrote_today(self):
        g=Campaign(731,map_version=3)
        g.act({'type':'notice','text':'19点说说水渠交接。','gathering':{'day':1,'place':'中层食堂'}})
        while g.hour < 20:
            g._step()
        table=g.data['tables'][0]
        attendee=next(e for e in g.data['log'] if e.get('tableAction')=='sheet')['signers'][0]
        question='你是从哪里知道今天中层食堂有碰头的？'
        g.act({'type':'letter','to':attendee,'text':question})
        original=g.data['log'][-1]['id']
        g=Campaign.restore(g.dump())
        g._step()
        reply=next(e for e in g.data['log'] if e.get('replyTo')==original)
        self.assertEqual(reply['day'],2)
        self.assertIn('第1天',reply['text'])
        self.assertIn(reply['because'],[m['source'] for m in g.people[attendee]['memory']])
        self.assertFalse(g.data['log'][int(reply['because'][1:])-1].get('tableAction')=='sheet')
        self.assertEqual(g.data['log'][int(original[1:])-1]['text'],question)

    def test_quoted_words_are_preserved_and_distinct_dates_keep_their_own_meaning(self):
        from bunker.pixel.correspondence import anchor_dates
        question='昨天谁寄出“今天碰头”？今晚我在食堂等。'
        self.assertEqual(anchor_dates(question,4,5),'第3天谁寄出“今天碰头”？第4天晚上我在食堂等。')
        self.assertEqual(anchor_dates(question,4,4),question)
