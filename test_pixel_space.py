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

    def test_diners_take_separate_adjacent_spots_and_keep_the_table_in_the_same_room(self):
        from pixel_space import arrive
        host = arrive('周梨', '中层食堂', [])
        guest = arrive('阿岚', '中层食堂', [host])
        self.assertEqual((host['x'],host['y']), (9,4))
        self.assertEqual((guest['x'],guest['y']), (10,4))
        group = [host, guest]
        for _ in range(6):
            arriving = arrive('阿岚', '中层食堂', group)
            self.assertNotIn(arriving, group)
            self.assertTrue(6 < arriving['x'] < 12 and arriving['y'] < 7)
            group.append(arriving)

    def test_dining_bench_is_solid_but_either_place_setting_remains_reachable(self):
        from pixel_space import layout
        level = layout()['floors'][1]
        blocked = {tuple(p) for p in level['obstacles']}
        self.assertTrue({(9, 5), (10, 5)} <= blocked)
        door = dict(floor=2, x=8, y=7)
        guest = dict(floor=2, x=10, y=4)
        path = route(door, guest)
        self.assertFalse(blocked & {(p['x'], p['y']) for p in path})
        self.assertEqual(path[-1], guest)
        self.assertFalse(layout(1)['floors'][1]['obstacles'])
