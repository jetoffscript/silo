import unittest

from bunker.pixel.campaign import Campaign
from bunker.pixel.space import layout


class EverydayWalks(unittest.TestCase):
    def test_new_terms_can_share_multiple_real_encounters_and_old_saves_keep_the_old_walk_rule(self):
        g=Campaign(18,map_version=3)
        old=g.dump()
        old.pop('everydayWalks',None)
        legacy=Campaign.restore(old)
        for game in (g,legacy):
            multi=False
            while not game.data['outcome']:
                first=len(game.data['log'])
                game._step()
                if game.day<2:continue
                pairs={tuple(sorted((e['from'],e['to']))) for e in game.data['log'][first:] if e.get('duringWalk')}
                multi|=len(pairs)>1
            self.assertEqual(multi,game is g)
        self.assertFalse(any(e.get('walkAction')=='news' for e in legacy.data['log']))

    def test_firsthand_news_precedes_the_walk_and_only_the_two_people_hear_it(self):
        g=Campaign(4,map_version=3)
        while not g.data['outcome']:g._step()
        news=[e for e in g.data['log'] if e.get('walkAction')=='news']
        self.assertTrue(news)
        for e in news:
            fact=g.data['log'][int(e['because'][1:])-1]
            self.assertNotEqual(fact['kind'],'letter')
            self.assertLess((fact['day'],fact['time']),(e['day'],e['time']))
            self.assertTrue(e['duringWalk'])
            first,second=e['positions']
            self.assertEqual(first['floor'],second['floor'])
            self.assertLessEqual(abs(first['x']-second['x'])+abs(first['y']-second['y']),1)
            knows={n for n,p in g.people.items() if any(m['source']==e['id'] for m in p['memory'])}
            self.assertEqual(knows,{e['from'],e['to']})
