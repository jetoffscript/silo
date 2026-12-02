import unittest

from bunker.pixel.campaign import Campaign


class QuarterClock(unittest.TestCase):
    def test_play_and_fast_forward_share_one_clock(self):
        game = Campaign(4, opening='formal', profiles='varied', map_version=3)
        fast = Campaign.restore(game.dump())
        game.act(dict(type='advance', target='quarter'))
        self.assertEqual(game.time, '08:15')
        while game.minute < 18 * 60:
            game.act(dict(type='advance', target='quarter'))
        fast.act(dict(type='advance', target='shift'))
        self.assertEqual(game.dump(), fast.dump())

    def test_heard_low_reading_can_interrupt_and_resume_a_trip(self):
        from bunker.pixel import break_walk
        from bunker.pixel.space import position, route
        for reading in (1, 5):
            game = Campaign(7, opening='formal', profiles='varied', map_version=3)
            game.data.update(hour=12, minuteOfHour=2)
            name = '林禾'
            person = game.people[name]
            origin = position(name, '中层换班板', 3)
            destination = position(name, '中层食堂', 3)
            person.update(route=[origin], concern=65, breakDay=1,
                          breakTrip=dict(site='中层食堂', purpose='去食堂', wait=0,
                                         steps=route(origin, destination, 3)[1:]))
            person['trust']['陈冬'] = 72
            news = game._letter('陈冬', name, f'刚才水表读到{reading}格。')
            person['walkNews'] = dict(pending=dict(sender='陈冬', due=1, value=reading,
                                                  kind='water', site='中层水渠', source=news['id']))
            break_walk.reconsider(game, name, game.minute)
            break_walk.advance(game, 12 * 60 + 59)
            checks = [e for e in game.data['log'] if e.get('because') == news['id'] and e.get('walkAction') == 'checked']
            self.assertEqual(len(checks), int(reading == 1))
            self.assertEqual(person['place'], '中层食堂')
