import unittest

from bunker.pixel.campaign import Campaign
from tests.pixel.test_pixel_same_shift import rotate_to


def ask_from(state, to, text):
    game=Campaign.restore(state)
    game.act({'type':'letter','to':to,'text':text})
    game._step()
    reply=next(e for e in reversed(game.snapshot()['inbox']) if e.get('replyTo') and e['from']==to)
    return game,reply


class ShiftTestimony(unittest.TestCase):
    def test_recipient_can_correct_the_mayors_premise_that_the_worker_never_came(self):
        world=Campaign(18,map_version=3)
        rotate_to(world,4,8)
        g,e=ask_from(world.dump(),'季师傅','有人说苏牧昨天没去替你，昨晚你等空了。你亲眼看到的呢？')
        self.assertIn('苏牧实际替岗',e['text'])
        own=next(m for m in g.people['季师傅']['memory'] if m['source']==e['because'])
        self.assertEqual((own['tag'],own['day'],own['place']),('paid',3,'机械部夜班室'))
        self.assertNotIn('没法跟你说原因',e['text'])

    def test_bystander_can_read_the_intention_without_testifying_that_the_pair_arrived(self):
        world=Campaign(18,map_version=3)
        rotate_to(world,4,8)
        g,e=ask_from(world.dump(),'雪莉','昨天苏牧替季师傅接班的时候，你亲眼看见他们交班了吗？')
        self.assertIn('没有亲历',e['text'])
        own=next(m for m in g.people['雪莉']['memory'] if m['source']==e['because'])
        self.assertEqual(own['basis'],'公开原文')
        self.assertNotIn('我在场',e['text'])

    def test_a_different_relief_worker_does_not_take_credit_from_a_rumour(self):
        world=Campaign(0,map_version=3)
        rotate_to(world,4,8)
        g,e=ask_from(world.dump(),'孟兰','听说你昨天没去替顾言，究竟发生了什么？')
        self.assertIn('轮休簿上已还过这班',e['text'])
        cited=next(m for m in g.people['孟兰']['memory'] if m['source']==e['because'])
        self.assertEqual(cited['tag'],'sent:failed_cover')
        self.assertNotIn('我亲手签了',e['text'])
