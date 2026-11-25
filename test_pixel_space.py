import unittest
from pixel_space import INDEX, TILES, STAIR, position, route, encounters


class FloorPlanTests(unittest.TestCase):
    def test_all_sites_are_connected_and_stairs_are_the_only_vertical_edges(self):
        origin = position('', '上层资料室')
        for name in INDEX:
            end = position('', name)
            path = route(origin, end)
            self.assertEqual((path[0], path[-1]), (origin,end))
            for a,b in zip(path,path[1:]):
                self.assertNotEqual(TILES[b['y']][b['x']], '#')
                self.assertEqual(sum(abs(a[k]-b[k]) for k in a), 1)
                if a['floor'] != b['floor']:
                    self.assertEqual((b['x'],b['y']),STAIR)

    def test_cross_floor_and_stationary_people_do_not_generate_spurious_meetings(self):
        origin = position('', '下层泵房')
        path = route(origin, position('', '下层换班板'))
        parked = path[3]
        above = dict(parked,floor=2)
        events = list(encounters({'甲':path,'乙':[parked],'丙':[above]}))
        self.assertEqual(len(events),1)
        a,b,tick,p=events[0]
        self.assertEqual({a,b},{'甲','乙'})
        self.assertEqual(p['floor'],1)
        self.assertGreater(tick,0)
