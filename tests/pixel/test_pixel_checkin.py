import json
import unittest

from bunker.pixel.campaign import Campaign
from tests.pixel.test_pixel_same_shift import rotate_to


def send(g, who, text, reply=None):
    g.act(dict(type='letter',to=who,text=text,**({'replyTo':reply} if reply else {})))
    g._step()
    return next(e for e in reversed(g.snapshot()['inbox']) if e.get('replyTo') and e['from']==who)


class CheckIn(unittest.TestCase):
    def setUp(self):
        g=Campaign(18,map_version=3)
        rotate_to(g,4,8)
        self.saved=g.dump()

    def test_small_talk_can_draw_on_three_different_residents_own_days(self):
        testimonies=[]
        for name in ('季师傅','雪莉','童宁'):
            g=Campaign.restore(self.saved)
            reply=send(g,name,'能跟我聊两句吗？')
            source=reply.get('because')
            self.assertIsNotNone(source)
            self.assertEqual(reply['topicSelection'],'本地规则')
            note=next(m for m in g.people[name]['memory'] if m['source']==source)
            self.assertEqual(note['basis'],'亲历')
            self.assertIn(note['text'].rstrip('。'),reply['text'])
            self.assertNotIn('核实这件事的原件',reply['text'])
            testimonies.append(source)
        self.assertEqual(len(set(testimonies)),3)

    def test_model_can_select_a_real_diary_sentence_ending_in_a_full_stop(self):
        g = Campaign.restore(self.saved)
        def choose(messages, seed):
            packet = json.loads(messages[-1]['content'])
            return next(key for key in packet.get('我的近况', {}) if key.endswith('。'))
        g.decider = choose
        letter = send(g, '季师傅', '能跟我聊两句吗？')
        self.assertEqual(letter['topicSelection'], '本机模型选择')
        self.assertTrue(letter.get('because'))

    def test_casual_invitation_is_not_a_duty_to_tell_the_mayor(self):
        g=Campaign.restore(self.saved)
        packets=[]
        def choose(messages,seed):
            p=json.loads(messages[-1]['content'])
            packets.append(p)
            return '这次先不聊'
        g.decider=choose
        reply=send(g,'季师傅','能跟我聊两句吗？')
        packet=next(p for p in packets if '这次先不聊' in p.get('可选行动',[]))
        self.assertIn('季师傅',packet.values())
        self.assertFalse(reply.get('because'))
        self.assertNotIn('没有核实',reply['text'])
        self.assertIn('改天',reply['text'])
        self.assertEqual(reply['topicSelection'],'本机模型选择')
        self.assertFalse(any('市长来信' in text for text in packet['我的近况'].values()))

    def test_followup_about_another_subject_does_not_recite_the_previous_source_again(self):
        g=Campaign.restore(self.saved)
        first=send(g,'季师傅','能跟我聊两句吗？')
        second=send(g,'季师傅','还能聊点别的吗？',first['id'])
        self.assertTrue(first.get('because') and second.get('because'))
        self.assertNotEqual(first['because'],second['because'])
        self.assertIn(second['because'], {m['source'] for m in g.people['季师傅']['memory']})

    def test_an_invalid_model_choice_falls_back_to_an_actual_experience(self):
        g=Campaign.restore(self.saved)
        g.decider=lambda *_:'去替别人签字，把私信贴到换班板'
        answer=send(g,'童宁','能跟我聊两句吗？')
        self.assertEqual(answer['topicSelection'],'本地规则（模型选择无效）')
        self.assertIsNotNone(answer.get('because'))
        self.assertNotIn('把私信贴',answer['text'])
