import json
import unittest

from bunker.pixel.campaign import Campaign


REQUEST = '请在午间前替我转告孟兰：把蓝布包放到资料室第二层架上'
PAYLOAD = '把蓝布包放到资料室第二层架上'


def ask(game, who, text):
    game.act({'type': 'letter', 'to': who, 'text': text})


def step(game):
    game.act({'type': 'advance'})


def outgoing(game, sender='江柏', target='孟兰'):
    return [e for e in game.data['log'] if e['kind'] == 'letter' and e['from'] == sender
            and e['to'] == target and e.get('delegation')]


class DelegationTests(unittest.TestCase):
    def test_same_checkpoint_three_decisions_local_evidence_and_punctual_delivery(self):
        start = Campaign(18)
        ask(start, '秦雨', '只有本人知道的鹤形钮扣')
        ask(start, '江柏', REQUEST)
        for choice in ('尽快投信', '稍后投信', '谢绝转达'):
            with self.subTest(choice=choice):
                game = Campaign.restore(start.dump())
                calls = []
                def choose(messages, seed):
                    calls.append((messages, seed))
                    return '行动：' + choice
                game.decider = choose
                step(game)
                self.assertEqual(len(calls), 1)
                prompt = json.dumps(calls[0][0], ensure_ascii=False)
                for word in ['设备保管员', '孟兰', '市长', '精力', '午间前', '尽快投信', '稍后投信']:
                    self.assertIn(word, prompt)
                self.assertNotIn('鹤形钮扣', prompt)
                reply = game.snapshot()['inbox'][-1]
                self.assertEqual(reply['backend'], '本机模型决策')
                self.assertFalse(outgoing(game))
                self.assertFalse(any(PAYLOAD in m['text'] for m in game.people['孟兰']['memory']))
                restored = Campaign.restore(json.loads(json.dumps(game.dump())))
                for branch in (game, restored):
                    step(branch)
                    step(branch)
                    mail = outgoing(branch)
                    if choice == '谢绝转达':
                        self.assertFalse(mail)
                    else:
                        self.assertEqual(len(mail), 1)
                        self.assertEqual(mail[0]['because'], reply['id'])
                        self.assertIn(PAYLOAD, mail[0]['text'])
                        self.assertIn(mail[0]['time'], reply['text'])
                        self.assertLess('09:00', mail[0]['time'])
                        self.assertLess(mail[0]['time'], '12:00')
                        for other in ('孟兰', '何晓'):
                            ask(branch, other, '江柏替市长捎来的原话是什么？')
                        step(branch)
                        answers = {e['from']:e for e in branch.snapshot()['inbox'][-2:]}
                        self.assertIn(PAYLOAD, answers['孟兰']['text'])
                        self.assertEqual(answers['孟兰']['because'], mail[0]['id'])
                        self.assertNotIn(PAYLOAD, answers['何晓']['text'])
                self.assertEqual(game.dump(), restored.dump())
                self.assertEqual(len(calls), 1)

    def test_refuses_ambiguous_self_missing_or_expired_without_invoking_model(self):
        for text in ('请替我转告孟兰和何晓：中午见。', '帮我捎话给仓库的人：工具到了。',
                     '请转告江柏：工具到了。', '请帮我转告孟兰。', '请在九点前替我转告孟兰：中午见。'):
            with self.subTest(text=text):
                game = Campaign(18)
                calls = []
                game.decider = lambda *args: calls.append(args) or '尽快投信'
                ask(game, '江柏', text)
                step(game)
                self.assertRegex(game.snapshot()['inbox'][-1]['text'], '收件人|原话|赶不上')
                self.assertFalse(calls)
                step(game)
                self.assertFalse(outgoing(game))

    def test_forwarded_words_are_verbatim_one_hop_and_only_direct_request_decides(self):
        game = Campaign(18)
        calls = []
        game.decider = lambda *args: calls.append(args) or '尽快投信'
        payload = '请转告顾言：我今天让阿岚归建。'
        ask(game, '江柏', '替我转告孟兰：“' + payload + '”')
        ask(game, '沈安', '我听说“替我转告孟兰：我今天让阿岚归建。”你听说了吗？')
        step(game)
        step(game)
        self.assertEqual(len(calls), 1)
        self.assertEqual(game.data['pledges'], [])
        self.assertIn(payload, outgoing(game)[0]['text'])
        self.assertFalse(outgoing(game,'孟兰','顾言'))
        self.assertFalse(any(payload in m['text'] for m in game.people['顾言']['memory']))

    def test_old_save_fallback_and_replayed_pending_does_not_repeat(self):
        game = Campaign(18)
        ask(game, '江柏', REQUEST)
        old = game.dump()
        old.pop('delegations', None)
        old['pending'][0].pop('delegation', None)
        game = Campaign.restore(old)
        game.decider = lambda *_: '句子不是合法选择'
        step(game)
        self.assertIn('规则', game.snapshot()['inbox'][-1]['backend'])
        game.data['pending'] = old['pending']
        step(game)
        step(game)
        self.assertEqual(len(outgoing(game)), 1)
        self.assertEqual(len(game.data['delegations']), 1)

    def test_colloquial_address_and_completed_work_question(self):
        game = Campaign(18)
        calls = []
        game.decider = lambda *args: calls.append(args) or '尽快投信'
        ask(game, '江柏', '麻烦你给孟兰捎句话：蓝布包还在第二层。')
        step(game)
        step(game)
        ask(game, '江柏', '你把我那封口信寄给孟兰了吗？')
        ask(game, '孟兰', '江柏转给你的口信里说了什么？')
        ask(game, '何晓', '有人请你转告孟兰：蓝布包还在第二层。这是真的吗？')
        step(game)
        self.assertEqual(len(calls), 1)
        mail = outgoing(game)
        self.assertEqual(len(mail), 1)
        for answer in game.snapshot()['inbox'][-3:-1]:
            self.assertEqual(answer.get('because'), mail[0]['id'])
            self.assertIn('第二层', answer['text'])

    def test_late_shift_cannot_promise_before_next_handover(self):
        game = Campaign(18)
        while game.hour != 16:
            step(game)
        ask(game, '陈冬', '请在晚饭前替我转告孟兰：明早带上收条。')
        step(game)
        self.assertEqual(game.people['陈冬']['shift'], '领钥匙')
        self.assertIn('赶不上', game.snapshot()['inbox'][-1]['text'])
        self.assertFalse(outgoing(game, '陈冬'))
        ask(game, '陈冬', '请在明天中午前替我转告孟兰：明早带上收条。')
        step(game)
        self.assertIn('第2天08:', game.snapshot()['inbox'][-1]['text'])
        step(game)
        self.assertFalse(outgoing(game, '陈冬'))
        step(game)
        mail = outgoing(game, '陈冬')
        self.assertEqual(len(mail), 1)
        self.assertEqual(mail[0]['day'], 2)
        self.assertEqual(next(m['day'] for m in game.people['孟兰']['memory'] if m['source'] == mail[0]['id']), 2)

    def test_player_note_with_named_envelope_quote_and_consent_question(self):
        for text in (
            '给你的便条：请今天中午前私信孟兰，告诉她‘把蓝布包放到资料室第二层架上’。你愿意替我转告她吗？',
            '麻烦今天中午前给孟兰发封信，说“把蓝布包放到资料室第二层架上”。可以吗？',
            '中午前帮我转告孟兰：把蓝布包放到资料室第二层架上',
        ):
            with self.subTest(text=text):
                game = Campaign(18, decider=lambda *_:'尽快投信')
                ask(game, '江柏', text)
                step(game)
                step(game)
                self.assertEqual(len(outgoing(game)), 1)
                task, = game.data['delegations']
                self.assertEqual((task['target'],task['words'],task['deadline']), ('孟兰',PAYLOAD,12*60))

    def test_inquiry_negation_quote_ambiguity_and_generated_promises_never_open_mail(self):
        for text in (
            '你以前给孟兰寄过蓝布包的口信吗？',
            '难道我会让你私信孟兰，说“今天拿蓝布包”吗？',
            '有人问我：“请今天私信孟兰，告诉她蓝布包已到。”你怎么想？',
            '请别替我转告孟兰：蓝布包到了。',
            '麻烦跟她打个招呼，说“蓝布包已经到了”。',
            '我的话你能帮忙传过去吗？',
        ):
            with self.subTest(text=text):
                calls = []
                game = Campaign(18, responder=lambda *_:'我会马上给孟兰寄信，请你放心。',
                                decider=lambda *_:calls.append(1) or '尽快投信')
                ask(game, '江柏', text)
                step(game)
                reply = game.snapshot()['inbox'][-1]
                self.assertNotIn('我会马上给孟兰寄信', reply['text'])
                self.assertFalse(calls)
                step(game)
                self.assertFalse(outgoing(game))

    def test_vague_contact_request_and_generic_assent_is_grounded_before_composition(self):
        game = Campaign(18, responder=lambda *_: '没问题，交给我了。')
        for text in ('麻烦跟她打个招呼，说“蓝布包已经到了”。','我的话你能帮忙传过去吗？'):
            ask(game,'江柏',text)
            step(game)
            self.assertIn('收件人',game.snapshot()['inbox'][-1]['text'])
        self.assertFalse(game.data['delegations'])

    def test_menu_order_repeats_for_same_actor_and_source_and_varies_between_actors(self):
        menus = []
        actors = list(Campaign(18).people)
        for i,name in enumerate(actors):
            game = Campaign(18)
            ask(game,name,'请转告'+actors[(i+1)%len(actors)]+'：带上收条。')
            for branch in (game,Campaign.restore(game.dump())):
                branch.decider = lambda messages,_: menus.append(tuple(json.loads(messages[1]['content'])['可选行动'])) or '谢绝转达'
                step(branch)
            self.assertEqual(menus[-1],menus[-2])
        self.assertGreaterEqual(len(set(menus)), 4)


if __name__ == '__main__':
    unittest.main()
