import tempfile
import unittest
from pathlib import Path

from bunker.pixel.server import Session, StaleWindow
from bunker.pixel.game import Shift


class Responder:
    def __call__(self, messages):
        return '收到了。'

    def sample_action(self, messages, seed):
        import json
        return json.loads(messages[-1]['content'])['可选行动'][0]


class PixelShiftTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.s = Session(Path(self.directory.name)/'save.json')
        self.s.model = Responder()
        self.s.world = Shift(2010,self.s.model)

    def test_notice_and_private_deliveries_are_separate_from_formal_orders(self):
        self.s.action(dict(type='notice',text='今晚轮休。'))
        rows=self.s.world.snapshot()
        self.assertTrue(rows['orders'])
        observers=[n for n,p in self.s.world.game.world.people.items() if any('今晚轮休' in t for t in p.observations)]
        self.assertEqual(observers,['晚班领班'])
        self.s.action(dict(type='letter',to='林禾',text='保留这封私信；给陈冬：不外传'))
        sent=[e for e in self.s.world.events if '保留这封私信' in e['text']]
        self.assertEqual([e['to'] for e in sent],['林禾'])

    def test_private_question_about_original_term_uses_personal_evidence(self):
        query = '协调席最终说试一班还是三班？你是亲自参加，还是听人转述的？'
        def ask(name):
            game = Shift(2010, self.s.model)
            game.act(dict(type='letter', to=name, text=query))
            return [e['text'] for e in game.events if e['from'] == name and e['to'] == '市长'][-1]
        self.assertIn('我提出', ask('雪莉'))
        self.assertIn('我签', ask('农场值班员'))
        self.assertNotIn('联合值班先试行一班', ask('江柏'))
        self.assertIn('没有', ask('江柏'))

    def test_saved_fork_deduplication_and_clock(self):
        self.s.action(dict(type='save'))
        command=dict(type='order',id='one',requestId='a',expectedRevision=self.s.rev)
        state=self.s.action(command)
        self.assertEqual(self.s.action(command),state)
        self.assertEqual(state['nextShift']['shifts'], 1)
        with self.assertRaises(StaleWindow):
            self.s.action(dict(type='advance',target='step',expectedRevision=0))
        end=self.s.action(dict(type='advance',target='shift'))
        self.assertEqual(end['time'],'08:17')
        self.assertTrue(end['shiftComplete'])
        self.assertIsNone(end['outcome'])
        back=self.s.action(dict(type='load'))
        self.assertEqual(back['time'],'08:13')
        self.assertEqual(len(back['people']),24)
        three = self.s.action(dict(type='order',id='three'))
        self.assertEqual(three['nextShift']['shifts'], 3)
        self.assertTrue(self.s.action(dict(type='advance',target='shift'))['shiftComplete'])

    def test_failed_model_rolls_back_the_entire_clock_tick(self):
        class Unavailable(Responder):
            def sample_action(self, messages, seed):
                raise RuntimeError('模型服务离线')

        self.s.model = Unavailable()
        self.s.world = Shift(2010,self.s.model)
        before = self.s.state()
        with self.assertRaises(RuntimeError):
            self.s.action(dict(type='order',id='one'))
        self.assertEqual(self.s.state(),before)

    def test_listening_does_not_disclose_resident_mail_or_change_time(self):
        self.s.action({'type':'order','id':'one'})
        self.s.action({'type':'advance','target':'shift'})
        original = self.s.state()
        mayor = self.s.action({'type':'perspective','value':'mayor'})
        self.assertEqual(original['time'],mayor['time'])
        self.assertEqual(original['people'],mayor['people'])
        self.assertEqual(original['inbox'],mayor['inbox'])
        self.assertGreater(len(original['events']), len(mayor['events']))
        for event in mayor['events']:
            if event['kind']=='letter':
                self.assertIn('市长',(event['from'],event['to']))
        restored = self.s.action({'type':'perspective','value':'observer'})
        self.assertEqual(original['events'],restored['events'])

    def test_relaunch_recovers_live_state_and_keeps_manual_fork(self):
        self.s.action(dict(type='save'))
        self.s.action(dict(type='notice',text='现场已张贴。'))
        command = dict(type='perspective',value='mayor',requestId='view1',expectedRevision=self.s.rev)
        old = self.s.action(command)
        reopened = Session(self.s.path)
        self.assertTrue(reopened.state()['resumed'])
        self.assertEqual(reopened.action(command)['revision'],old['revision'])
        self.assertEqual(reopened.state()['perspective'],'mayor')
        self.assertIn('现场已张贴。',[e['text'] for e in reopened.state()['board']])
        fork = reopened.action(dict(type='load'))
        self.assertFalse(fork['board'])
        self.assertEqual(fork['time'],'08:13')

    def test_environment_shows_the_world_that_survives_reload(self):
        s = Session(self.s.path)
        self.assertIsNone(s.state()['environment'])
        state = s.action(dict(type='new',mode='campaign',seed=18))
        self.assertEqual(state['environment']['water'],4)
        while not state['outcome']:
            state = s.action(dict(type='advance',target='day'))
        latest = next(e for e in reversed(state['inbox']) if e['from'] == '唐梅' and e['text'].startswith('水表还剩'))
        self.assertIn(f"水表还剩{state['environment']['water']}格", latest['text'])
        self.assertEqual(state['environment']['board'], 'routine' if state['outcome']['won'] else 'takeover')
        self.assertEqual(Session(s.path).state()['environment'],state['environment'])
