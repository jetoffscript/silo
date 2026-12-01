import unittest
from bunker.pixel import jobs
from bunker.pixel.campaign import Campaign


class TomorrowPriority(unittest.TestCase):
    def after_roll(self):
        game = Campaign(18,opening="oldworks",map_version=3)
        game.act(dict(type='advance',target='step'))
        return game

    def test_signed_evening_queue_and_dawn_apply_to_same_batch(self):
        g = self.after_roll()
        old_prior = jobs.next_lot(g)['source']
        option = jobs.priority(g)
        self.assertEqual(option['forDay'],2)
        ref = next(s for s in option['eligible'] if s!=old_prior)
        g.act(dict(type='prioritize',source=ref,forDay=2))
        self.assertEqual(jobs.next_lot(g)['source'],old_prior)
        fork = Campaign.restore(g.dump())
        for game in (g,fork):
            game.act(dict(type='advance',target='day'))
            self.assertEqual(jobs.next_lot(game)['source'],ref)
            self.assertEqual(jobs.priority(game)['chosen'],ref)
            state = game.act(dict(type='advance',target='step'))
            report = next(e for e in state['inbox'] if e.get('priorityOrder') and e['day']==2)
            self.assertEqual(report['repairs'][0]['source'], ref)
        self.assertEqual(g.dump(),fork.dump())

    def test_finished_batch_removed_and_wrong_day_refused(self):
        g=self.after_roll()
        ref=jobs.priority(g)['eligible'][0]
        for wrong in [1,3,None,True]:
            with self.assertRaises(ValueError):
                g.act(dict(type='prioritize',source=ref,forDay=wrong))
        g.act(dict(type='prioritize',source=ref,forDay=2))
        signed=jobs.priority(g)['order']
        jobs.settle(g,10,source=ref)
        state=g.act(dict(type='advance',target='day'))
        self.assertIsNone(jobs.priority(g)['chosen'])
        self.assertTrue(any(e.get('because')==signed and e.get('priorityStatus')=='cleared'
                            for e in state['inbox']))
