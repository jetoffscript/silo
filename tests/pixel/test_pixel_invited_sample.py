import unittest
from bunker.pixel.campaign import Campaign


def table(note):
    g=Campaign(69,opening='routine',map_version=3)
    while (g.day,g.hour)<(7,8):
        if g.hour==8 and g.day in (2,4,6):g.act(dict(type='order',id='teach'))
        g._step()
    g.act(dict(type='notice',postedAt='中层换班板',text=note,gathering=dict(place='中层食堂',day=7)))
    while g.hour!=19:g._step()
    return g


class PersonalBag(unittest.TestCase):
    def test_a_public_guest_can_bring_a_sample_they_actually_made(self):
        game=table('下午收完菜，我想听听哪种收成标记最容易褪色，谁手头有索引样页也请带来。')
        packed=[e for e in game.data['log'] if e.get('tableAction')=='pack_sample']
        shown=[e for e in game.data['log'] if e.get('carriedFrom') and e.get('tableAction')=='account']
        self.assertTrue(shown)
        packet=next(e for e in packed if e['id']==shown[0]['carriedFrom'])
        self.assertEqual(shown[0]['from'],packet['from'])
        original=game.data['log'][int(shown[0]['because'][1:])-1]
        self.assertEqual(original['from'],packet['from'])
        self.assertLess(int(original['id'][1:]),int(packet['id'][1:]))
        self.assertLess(int(packet['id'][1:]),int(shown[0]['id'][1:]))

    def test_ordinary_or_negative_invitation_cannot_produce_a_demonstration(self):
        for note in ('今晚只聚一聚，聊聊手头的事情。','这次不要带索引样页，先听大家聊菜筐上的收成标记。'):
            game=table(note)
            self.assertFalse(any(e.get('carriedFrom') for e in game.data['log']))

    def test_attendee_can_tell_difference_between_an_invitation_and_actual_showing(self):
        game=table('这次不要带索引样页，先听大家聊菜筐上的收成标记。')
        game.act(dict(type='letter',to='罗川',text='今晚食堂讲菜筐标记，你把那张索引样页拿出来了吗？'))
        game._step()
        reply=game.snapshot()['inbox'][-1]
        self.assertIn('展示',reply['text'])
        self.assertNotIn('读到的通告',reply['text'])

    def test_one_letter_may_ask_about_a_signed_experiment_and_an_unknown_future(self):
        game=Campaign(69,opening='routine',map_version=3)
        while (game.day,game.hour)!=(6,14):
            if game.hour==8 and game.day in (2,4,6):game.act(dict(type='order',id='teach'))
            game._step()
        game.act(dict(type='letter',to='许澄',text='今天中午是谁开封，谁自己报压？苏牧下次能带别人吗？'))
        game._step()
        reply=game.snapshot()['inbox'][-1]
        exam=next(e for e in game.data['log'] if e.get('trainingAction')=='blind_check' and e['day']==6)
        self.assertIn(exam['reader']+'当面开封',reply['text'])
        self.assertIn(exam['operator']+'独自调零',reply['text'])
        self.assertIn('下次',reply['text'])
        self.assertIsNotNone(reply['because'])
