import unittest

from bunker.pixel.campaign import Campaign


class PursuitQuestion(unittest.TestCase):
    def test_follow_up_by_item_name_reports_only_the_owners_actual_progress(self):
        game = Campaign(18, opening='seed', profiles='varied', map_version=3)
        for name, question in [('何晓','你那张豆种分辨表做到哪儿了？'), ('农场值班员','取水点图画好了吗？'),
                               ('陈冬','何晓的豆种分辨表做完了吗？')]:
            game.act(dict(type='letter', to=name, text=question))
        game.act(dict(type='advance', target='shift'))
        replies = {e['from']: e for e in game.data['log'] if e.get('replyTo')}
        for name in ('何晓','农场值班员'):
            self.assertIn('还没做出',replies[name]['text'])
        self.assertNotIn('我想给容易混装的豆种',replies['陈冬']['text'])
