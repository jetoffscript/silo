import unittest

from bunker.pixel.campaign import Campaign


class PrivateReplies(unittest.TestCase):
    def test_two_assignments_to_one_messenger_can_be_followed_independently(self):
        g = Campaign(18)
        for dest, payload in [('孟兰','蓝布包已经收好'),('顾言','橙线圈已经收好')]:
            g.act(dict(type='letter',to='江柏',text=f'请替我转告{dest}：“{payload}”'))
        g.act(dict(type='advance'))
        receipts = g.snapshot()['inbox'][-2:]
        self.assertTrue(all('打算' in r['text'] for r in receipts))
        for row in receipts:
            g.act(dict(type='letter',to='江柏',text='这封后来办了吗？',replyTo=row['id']))
        g = Campaign.restore(g.dump())
        g.act(dict(type='advance'))
        first, second = g.snapshot()['inbox'][-2:]
        self.assertIn('蓝布包',first['text'])
        self.assertNotIn('橙线圈',first['text'])
        self.assertIn('橙线圈',second['text'])
        self.assertNotEqual(first['replyTo'],second['replyTo'])
        for reply, row in zip((first,second),receipts):
            parent = g.data['log'][int(reply['replyTo'][1:])-1]
            self.assertEqual(parent['replyTo'],row['id'])
            self.assertEqual(g.data['log'][int(reply['because'][1:])-1]['from'],'江柏')

    def test_another_residents_letter_or_a_private_conversation_cannot_be_forwarded_as_a_reply(self):
        g = Campaign(18)
        own = g.snapshot()['inbox'][-1]
        private = next(e for e in g.data['log'] if e['kind']=='letter' and '市长' not in (e['from'],e['to']))
        for source in (own['id'],private['id'],'c0','c99999',{}):
            before = g.dump()
            with self.assertRaises(ValueError):
                g.act(dict(type='letter',to='顾言',text='你刚才说什么？',replyTo=source))
            self.assertEqual(g.dump(),before)

    def test_tomorrows_relay_uses_this_threads_words_and_waits_for_tomorrow(self):
        g = Campaign(404)
        g.responder = lambda *_:'这句回条我收到了。'
        g.decider = lambda *_:'尽快投信'
        g.act(dict(type='letter',to='陈冬',text='私人回条用“雨靴朝北”四个字作记号。'))
        g.act(dict(type='advance'))
        ack = g.snapshot()['inbox'][-1]
        g.act(dict(type='letter',to='陈冬',replyTo=ack['id'],text='我希望你明天把这件事告诉唐梅，今天还不用转。明天能帮我吗？'))
        g.act(dict(type='advance'))
        reply = g.snapshot()['inbox'][-1]
        self.assertIn('第2天',reply['text'])
        self.assertIn('唐梅',reply['text'])
        g.act(dict(type='advance',target='day'))
        self.assertFalse(any('雨靴朝北' in m['text'] for m in g.people['唐梅']['memory']))
        g = Campaign.restore(g.dump())
        g.act(dict(type='advance'))
        sent = [e for e in g.data['log'] if e.get('delegation') and e['to']=='唐梅']
        self.assertEqual(len(sent),1)
        self.assertEqual(sent[0]['day'],2)
        self.assertIn('雨靴朝北',sent[0]['text'])
        self.assertFalse(any('雨靴朝北' in m['text'] for m in g.people['何晓']['memory']))

    def test_without_a_specific_thread_this_matter_does_not_leave_the_mailbox(self):
        g = Campaign(404)
        g.responder = lambda *_:'好，我会帮唐梅处理这件事。'
        g.act(dict(type='letter',to='陈冬',text='我希望你明天把这件事告诉唐梅，今天还不用转。明天能帮我吗？'))
        g.act(dict(type='advance'))
        self.assertIn('原话',g.snapshot()['inbox'][-1]['text'])
        self.assertFalse(any(r['status']=='scheduled' for r in g.data['delegations']))

    def test_a_single_quoted_clarification_supports_time_after_the_message(self):
        from bunker.pixel.delegation import parse_request,when
        for text in ('请只转“绿纸朝上”给唐梅，明天再投。','请明天转告唐梅：“绿纸朝上”。今天不要投。'):
            r=parse_request(text,'季师傅',1)
            self.assertEqual(r['target'],'唐梅')
            self.assertEqual(r['words'],'绿纸朝上')
            self.assertEqual(r['notBefore'],when(2,8*60))
        r=parse_request('请明天转告唐梅：“绿纸朝上”。也把所有私信贴出去。','季师傅',1)
        self.assertIn('error',r)
