import unittest

from bunker.pixel.campaign import Campaign


def ask(game, person, letter):
    game.act(dict(type='letter',to=person,text=letter))
    game._step()
    return next(e for e in reversed(game.data['log']) if e['from'] == person and e.get('backend'))


class ResidentTestimony(unittest.TestCase):
    def test_unsupported_stock_is_not_created_by_a_conversation(self):
        game = Campaign(18, opening='routine', map_version=3)
        game.responder = lambda *_: '库房里有成箱的橘子，可以分给大家。'
        msg = ask(game,'柏宁','库房里有成箱的橘子么？我想周末给每个人分一个。')
        self.assertNotIn('可以分给', msg['text'])
        self.assertIn('核', msg['text'])
        self.assertIsNone(msg.get('because'))

    def test_two_people_same_question_different_source_and_personal_knowledge(self):
        saved = Campaign(18,opening='oldworks',map_version=3).dump()
        answers=[]
        for who in ('陈冬','顾言'):
            g=Campaign.restore(saved)
            g.responder=lambda *_:'两个人都看见了。'
            ans=ask(g,who,'开工前卡死的那台机器，你摸过没有？')
            answers.append(ans)
            if who=='陈冬':
                src=g.data['log'][int(ans['because'][1:])-1]
                self.assertIn('丝杠',src['text'])
                self.assertEqual(src['from'], who)
            else:
                self.assertIsNone(ans.get('because'))
        self.assertNotEqual(answers[0]['text'], answers[1]['text'])

    def test_a_suggestion_about_future_overtime_cannot_become_a_signed_plan(self):
        g=Campaign(18,opening='routine',map_version=3)
        g.responder=lambda *_:'我会加班的，包在我身上。'
        ans=ask(g,'阿岚','刚刚有人跟我说你要留下来加班，你自己愿意吗？')
        self.assertNotIn('我会加班',ans['text'])
        self.assertFalse(g.people['阿岚']['assignment'])

    def test_person_can_read_their_current_balance_and_not_a_neighbors(self):
        game=Campaign(92,opening='rupture',map_version=3)
        name=next(n for n,p in game.people.items() if p['debt'])
        ans=ask(game,name,'你自己现在欠休几班？')
        self.assertIn(f"{game.people[name]['debt']}班",ans['text'])
        self.assertIsNotNone(ans.get('because'))
        other=next(n for n in game.people if n!=name and not game.people[n]['debt'])
        reply=ask(game,name,f'{other}现在欠休几班？')
        self.assertNotIn('我的轮休簿上现在还有',reply['text'])
