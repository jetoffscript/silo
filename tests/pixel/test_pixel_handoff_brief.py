import unittest

from bunker.pixel.campaign import Campaign


class HandoffBrief(unittest.TestCase):
    def test_evening_reports_only_todays_actual_key_holders(self):
        game = Campaign(18, map_version=3)
        for until in (12, 14, 16, 18, 20):
            while game.hour < until:
                game.act({'type': 'advance'})
            brief = game._brief()
            if until < 14:
                self.assertIn('14时核水', brief)
            else:
                self.assertNotIn('14时核水', brief)
            if until >= 16:
                self.assertNotIn('16时议班', brief)
            if until >= 18:
                self.assertNotIn('18时交钥匙', brief)
                for receipt in game.data['handovers']:
                    self.assertIn(receipt['who'], brief)
                    self.assertIn(receipt['station'], brief)

    def test_petition_cites_the_readings_its_signers_actually_signed(self):
        game = Campaign(18, opening='rupture', map_version=3)
        for order in ('extend', 'rest'):
            game.act({'type':'order', 'id':order})
        while game.hour < 14:
            game.act({'type':'advance'})
        game.act({'type':'order', 'id':'water'})
        while game.hour < 16:
            game.act({'type':'advance'})
        memo = next(e for e in game.snapshot()['board'] if e.get('tag') == 'petition')
        self.assertNotIn('短班', memo['text'])
        self.assertNotIn('多日', memo['text'])
        witness = game.data['log'][int(memo['because'][1:]) - 1]
        self.assertIn(witness['from'], memo['from'])
        self.assertIn('零格', memo['text'])
        self.assertIn('零格', witness['text'])

    def test_roll_call_names_the_batch_the_bench_starts_with(self):
        for opening, expected in [('oldworks', '尾渠回位阀的弹簧'), ('rupture', '未分项')]:
            with self.subTest(opening=opening):
                game = Campaign(18, opening=opening, map_version=3)
                if opening == 'oldworks':
                    game.act({'type':'prioritize', 'source':game.data['machineWear']['gate']['source']})
                game.act({'type':'order', 'id':'one'})
                game.act({'type':'advance'})
                for who in game.data['site_crew']:
                    row = next(m for m in game.people[who]['memory'] if m['tag'] == 'worked')
                    self.assertIn(expected, row['text'])
                    self.assertNotIn('漏油的垫圈', row['text'])

    def test_form_deadline_is_checked_again_before_the_letter_is_written(self):
        game = Campaign(18, map_version=3)
        while game.hour < 18:
            game.act({'type':'advance'})
        options = game.snapshot()['mailDeadlines']
        self.assertEqual([option['label'] for option in options], ['明天中午前'])
        before = game.dump()
        with self.assertRaises(ValueError):
            game.act({'type':'letter', 'to':'林禾', 'text':'请在今天中午前替我转告唐梅：“收到”。', 'mailDeadline':720})
        self.assertEqual(game.dump(), before)
