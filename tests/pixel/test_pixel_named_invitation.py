import unittest

from bunker.pixel.campaign import Campaign


class NamedInvitations(unittest.TestCase):
    def test_only_direct_words_on_the_paper_change_its_destination(self):
        from bunker.pixel.invite_choice import addressees
        g = Campaign(18,map_version=3)
        self.assertEqual(addressees('其他岗位的人请来食堂，不必去资料室。顾言、林禾请先去资料室。', '中层食堂',g.people),
                         [({'顾言','林禾'}, '上层资料室', False)])
        self.assertEqual(addressees('这场只请顾言、林禾两位来核实轮休签字；其他人无需来资料室。','上层资料室',g.people),
                         [({'顾言','林禾'}, '上层资料室', True)])
        for words in ('据说顾言请先去资料室。', '有人问“顾言请先去资料室”。', '顾言不用去资料室。',
                      '顾言提到林禾把工签带来了。', '请确认顾言去了资料室没有。'):
            self.assertEqual(addressees(words,'中层食堂',g.people),[])

    def test_directed_to_a_room_without_a_table_can_arrive_but_never_sign_or_meet_anyone_there(self):
        g = Campaign(18,map_version=3)
        g.act({'type':'notice','text':'顾言请先去资料室。','postedAt':'三层换班板',
               'gathering':{'day':1,'place':'中层食堂'}})
        while g.hour<18:g._step()
        # Use a cooperative test double only for this person's own legal menu.
        g.decider=lambda m,seed: '去上层资料室'
        while g.hour<19:g._step()
        visit=next(e for e in g.data['log'] if e.get('tableAction')=='visit_empty' and e['from']=='顾言')
        self.assertIn(visit['because'],[m['source'] for m in g.people['顾言']['memory']])
        self.assertEqual(visit['place'],'上层资料室')
        self.assertFalse(any(e.get('tableAction')=='sheet' and '顾言' in e['signers'] for e in g.data['log']))
