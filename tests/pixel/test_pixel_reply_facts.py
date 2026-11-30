import unittest

from bunker.pixel.campaign import Campaign


class FactualMail(unittest.TestCase):
    def setUp(self):
        self.game=Campaign(404,opening='routine',map_version=3)
        self.game.responder=lambda *_:'我已经安排阿岚把长凳送过去了，昨天我还去了没有记录的仓库。'

    def ask(self,letter):
        self.game.act(dict(type='letter',to='江柏',text=letter))
        self.game.act(dict(type='advance'))
        return self.game.snapshot()['inbox'][-1]

    def test_clarifying_who_owns_an_unregistered_delivery_cannot_switch_the_executor(self):
        response=self.ask('去工具间找阿岚领长凳，领完给我回信。')
        self.assertEqual(response['backend'],'本人记录')
        self.assertIn('长凳',response['text'])
        self.assertIn('交接单',response['text'])
        self.assertNotIn('安排阿岚',response['text'])

    def test_unobserved_past_cannot_fall_back_to_an_invented_trip(self):
        response=self.ask('昨天你和孟兰是不是偷偷去了没有记录的仓库核过零件？')
        self.assertEqual(response['backend'],'本人记录')
        self.assertNotIn('告诉孟兰',response['text'])
        self.assertNotIn('我还去了',response['text'])

    def test_no_order_and_a_personal_refusal_are_different(self):
        self.game.act(dict(type='letter',to='林禾',text='你刚才为什么不去？你是担心没人接水渠，还是不愿意去修泵？'))
        self.game.act(dict(type='advance'))
        answer=self.game.snapshot()['inbox'][-1]
        self.assertIn('没有收到',answer['text'])
        self.assertIn('中层水渠',answer['text'])
