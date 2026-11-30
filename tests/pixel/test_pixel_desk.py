import unittest

from bunker.pixel.campaign import Campaign


class MorningDesk(unittest.TestCase):
    def test_find_a_signed_object_the_next_morning_and_when_the_work_requires_it(self):
        g = Campaign(521,opening='routine',map_version=3)
        # Actual initial policies affect who makes which lamp. Use the ordinary
        # world actions, then record the first real signed item from this term.
        for _ in range(70):
            if g.data['outcome']:
                break
            if g.hour == 20 and g.data['workshop']:
                item = g.data['workshop'][0]
                if item['madeDay'] == g.day:
                    g.act(dict(type='advance'))
                    lead = g.snapshot()['deskLead']
                    self.assertEqual(lead['source'],item['source'])
                    self.assertIn(item['makers'],lead['text'])
                    self.assertEqual(lead['object'],'lamp-rack')
                    self.assertEqual(g.snapshot(),Campaign.restore(g.dump()).snapshot())
                    return
            g.act(dict(type='advance'))
        self.fail('本局没有挂上手灯，应另取真实已挂灯的开局')

    def test_a_private_conversation_appears_only_if_the_mayor_is_a_party(self):
        g = Campaign(18)
        g.act(dict(type='letter',to='林禾',text='我答应你明天补休。'))
        original = g.data['log'][-1]
        g.act(dict(type='advance',target='day'))
        lead = g.snapshot()['deskLead']
        self.assertEqual(lead['source'],original['id'])
        self.assertIn('林禾',lead['text'])
        before = g.dump()
        g.snapshot()
        self.assertEqual(before,g.dump())

    def test_before_roll_the_standing_loan_points_to_its_signed_original(self):
        g = Campaign(18, map_version=3)
        g.act({'type':'order', 'id':'extend'})
        paper = next(e for e in g.data['log'] if e.get('loanEnd')==3)
        g.act({'type':'advance', 'target':'day'})
        self.assertEqual((g.day,g.hour),(2,8))
        lead = g.snapshot()['deskLead']
        self.assertEqual(lead['source'], paper['id'])
        self.assertIn('点名',lead['text'])
        g.act({'type':'order','id':'cancel_loan'})
        changed = g.snapshot()['deskLead']
        self.assertNotEqual(changed and changed['source'],paper['id'])
