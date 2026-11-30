import unittest

from bunker.pixel.campaign import Campaign
from bunker.pixel.perspective import mayor_view


class DeliveryReceipt(unittest.TestCase):
    def setUp(self):
        self.game = Campaign(18, map_version=3)
        self.game.act(dict(type='letter',to='江柏',text='请明天转告顾言：“请留下蓝色工签”。'))
        self.game.act(dict(type='advance'))
        self.intent = self.game.snapshot()['inbox'][-1]['id']

    def request(self, game, text='你投出去以后，给我回个信。'):
        game.act(dict(type='letter',to='江柏',text=text,replyTo=self.intent))

    def test_receipt_comes_once_from_the_messenger_after_actual_delivery(self):
        asked = Campaign.restore(self.game.dump())
        self.request(asked)
        self.request(asked)
        for g in (asked, self.game):
            while (g.day, g.hour) < (2, 8):
                g.act(dict(type='advance'))
            self.assertFalse(any(e.get('deliveryReceipt') for e in g.data['log']))
        asked = Campaign.restore(asked.dump())
        for g in (asked, self.game):
            while (g.day, g.hour) < (2, 16):
                g.act(dict(type='advance'))
        actual = [r for r in asked.snapshot()['inbox'] if r.get('deliveryReceipt')]
        self.assertEqual(len(actual), 1)
        row = actual[0]
        proof = asked.data['log'][int(row['because'][1:])-1]
        self.assertEqual((proof['from'],proof['to']), ('江柏','顾言'))
        self.assertEqual(row['from'], '江柏')
        self.assertIn(proof['time'], row['text'])
        self.assertNotIn('顾言读', row['text'])
        self.assertFalse(any(e['id'] == proof['id'] for e in mayor_view(asked.snapshot())['events']))
        self.assertFalse(any(e.get('deliveryReceipt') for e in self.game.snapshot()['inbox']))

    def test_unknown_thread_or_negation_does_not_subscribe_anyone(self):
        self.request(self.game, '投出去以后不用给我回信。')
        self.game.act(dict(type='letter',to='雪莉',text='有后续就告诉我。'))
        while (self.game.day, self.game.hour) < (2, 12):
            self.game.act(dict(type='advance'))
        self.assertFalse(any(e.get('deliveryReceipt') for e in self.game.snapshot()['inbox']))
