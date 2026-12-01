import unittest

from bunker.pixel.campaign import Campaign


class OutsideQuestion(unittest.TestCase):
    def test_residents_answer_in_their_own_voice_without_adopting_mayors_claim(self):
        game = Campaign(4, opening="seed", profiles="varied", map_version=3)
        for name in game.people:
            game.act(dict(type="letter", to=name, text="我说外面全是绿树，你自己想出去看看吗？"))
        game.act(dict(type="advance", target="step"))
        mail = [e for e in game.data["log"] if e.get("outsideStance")]
        self.assertGreaterEqual(len(mail), 10)
        self.assertGreater(len({e["outsideStance"] for e in mail}), 1)
        for letter in mail:
            self.assertNotIn("绿树", letter["text"])
            self.assertFalse(letter.get("outsideInquiry"))
            self.assertFalse(letter.get("because"))

    def test_a_reader_can_carry_their_own_reply_into_a_real_enquiry(self):
        from experiments.pixel_outside_pair import candidates, branch
        common, key, name = next(trial for trial in candidates(13)
                                 if trial[1:] == ('ticket','档案值班员'))
        control, asked = (branch(common, key, name, flag) for flag in (False, True))
        def request(events):
            return next(e for e in events if e.get('keepsakeAction') == 'ask')
        reply = next(e for e in asked if e.get('outsideInquiry'))
        self.assertEqual((reply['time'], reply['to']), ('12:15', '市长'))
        self.assertEqual((request(asked)['from'], request(asked)['to']), (name, '沈安'))
        self.assertEqual(request(asked)['followedUpOn'], reply['id'])
        self.assertNotEqual(request(control)['from'], name)
        self.assertTrue(any(e.get('keepsakeAction') == 'miss' for e in asked))

    def test_relay_can_be_cited_without_giving_access_to_the_object_or_board(self):
        game = Campaign(4, opening='seed', profiles='varied', map_version=3)
        name = '周梨'
        teller = '罗川'
        game._move(teller, game.people[name]['place'], '路过碰见熟人')
        relay = game._talk(teller, name, '我听说有人在登记穿孔纸票，自己没看过。', 'notice_relay')
        game.act(dict(type='letter', to=name, text='穿孔纸票让你想出去看看吗？'))
        game.act(dict(type='advance', target='shift'))
        reply = next(e for e in game.data['log'] if e.get('outsideStance'))
        self.assertIn('罗川', reply['text'])
        self.assertEqual(reply['because'], relay['id'])
        self.assertNotIn('outsideInquiry', reply)

    def test_map_location_and_a_hypothetical_are_not_personal_outside_questions(self):
        game = Campaign(4, opening="seed", profiles="varied", map_version=3)
        for question in ("今晚要不要出去看看中层食堂？", "如果他们说要出去清洁，你会给谁写信？", "你觉得陈冬想去看看外面吗？"):
            game.act(dict(type="letter", to="雪莉", text=question))
        game.act(dict(type="advance", target="shift"))
        self.assertFalse(any(e.get("outsideStance") for e in game.data["log"]))
