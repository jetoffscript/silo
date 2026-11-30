import json
import unittest
from bunker.pixel.choice import options_in, distribution


class Ballot(unittest.TestCase):
    def test_a_preference_for_token_a_cannot_preselect_one_personal_action(self):
        options=['等到交班','签字','先回岗位']
        def measure(seq):
            messages=[dict(role='system',content='照本人所知行动'),dict(role='user',content=json.dumps(dict(可选行动=seq,本人='季师傅')))]
            def biased(prompt,labels):
                menu=json.loads(prompt[1]['content'])
                self.assertEqual(menu['本人'],'季师傅')
                return [8.0 if k=='A' else 0 for k in labels]
            return distribution(messages,options_in(messages),biased)
        forward=measure(options)
        self.assertEqual(forward,measure(list(reversed(options))))
        self.assertTrue(all(abs(v-1/3)<1e-8 for v in forward.values()))

    def test_when_content_matters_it_remains_in_the_distribution(self):
        seq=['等到交班','先签字']
        msgs=[dict(role='system',content=''),dict(role='user',content=json.dumps(dict(可选行动=seq)))]
        def read(prompt,labels):
            menu=json.loads(prompt[1]['content'])['可选行动']
            return [3 if menu[k]=='等到交班' else 0 for k in labels]
        p=distribution(msgs,options_in(msgs),read)
        self.assertGreater(p['等到交班'],.9)
