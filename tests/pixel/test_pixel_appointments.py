import unittest
from bunker.pixel.campaign import Campaign


class AppointmentEvidence(unittest.TestCase):
    def test_declining_an_invitation_cannot_become_a_completed_job(self):
        g=Campaign(404,opening='routine',map_version=3)
        while g.hour < 16:
            g.act(dict(type='advance'))
        declined = next(m for m in g.people['许澄']['memory'] if m['tag']=='declined' and '何晓' in m['participants'])
        g.responder = lambda *_:'我们去了资料室，而且何晓已经抄好线路清单。'
        g.act(dict(type='letter',to='许澄',text='我问的是你能不能帮我抄线路清单；你和何晓去资料室的约定后来怎样？'))
        g.act(dict(type='advance'))
        answer=g.snapshot()['inbox'][-1]
        self.assertEqual(answer['because'],declined['source'])
        self.assertIn('这回别等我了',answer['text'])
        self.assertIn('线路清单',answer['text'])
        self.assertIn('没有',answer['text'])
        self.assertNotIn('已经抄好',answer['text'])
