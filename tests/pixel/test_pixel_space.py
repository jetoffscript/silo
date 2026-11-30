from collections import deque
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bunker.pixel.space import MAP_VERSION, STAIR, position, route, encounters, layout


class FloorPlanTests(unittest.TestCase):
    def test_all_sites_are_connected_and_stairs_are_the_only_vertical_edges(self):
        for version in (1, 2, MAP_VERSION):
            levels = {f['floor']: f for f in layout(version)['floors']}
            origin = position('', '上层资料室', version)
            for level in levels.values():
                for site in level['sites']:
                    end = position('', site['name'], version)
                    path = route(origin, end, version)
                    self.assertEqual((path[0], path[-1]), (origin, end))
                    for a, b in zip(path, path[1:]):
                        target = levels[b['floor']]
                        self.assertNotEqual(target['tiles'][b['y']][b['x']], '#')
                        self.assertNotIn([b['x'], b['y']], target['obstacles'])
                        self.assertEqual(sum(abs(a[k] - b[k]) for k in a), 1)
                        if a['floor'] != b['floor']:
                            self.assertEqual((b['x'], b['y']), STAIR)

    def test_earlier_edition_layouts_are_identical_to_the_published_maps(self):
        digests = {1: '5853c0952fa3c1698014f9dfca7979e8fcf79566de9c8289100f431362158150',
                   2: '44f532041c0c5383ebc2bbfbe788e5bf53bd7fd540de6fbee97bb2d1d396c4c0'}
        for version, digest in digests.items():
            encoded = json.dumps(layout(version), sort_keys=True, ensure_ascii=False).encode()
            self.assertEqual(hashlib.sha256(encoded).hexdigest(), digest)

    def test_every_open_tile_is_reachable_and_visible_objects_have_solid_footprints(self):
        maps = layout(3)['floors']
        self.assertEqual(len({tuple(m['tiles']) for m in maps}), 3)
        for level in maps:
            objects = {(x, y) for f in level['fixtures'] for x in range(f['x'], f['x'] + f['w'])
                       for y in range(f['y'], f['y'] + f['h'])}
            self.assertEqual(objects, set(map(tuple, level['obstacles'])))
            grid = level['tiles']
            self.assertTrue(all(grid[y][x] == '.' for x, y in objects))
            walkable = {(x, y) for y, row in enumerate(grid) for x, tile in enumerate(row) if tile != '#'} - objects
            seen = {STAIR}
            queue = deque([STAIR])
            while queue:
                x, y = queue.popleft()
                for tile in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if tile in walkable and tile not in seen:
                        queue.append(tile)
                        seen.add(tile)
            self.assertEqual(walkable, seen)
            for y, row in enumerate(grid):
                for x, tile in enumerate(row):
                    if tile == '+':
                        self.assertTrue({(x-1, y), (x+1, y)} <= seen or {(x, y-1), (x, y+1)} <= seen)

    def test_browser_starts_new_maps_and_restores_old_positions_and_routes(self):
        from bunker.pixel.campaign import Campaign
        from bunker.pixel.server import Session
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'manual.json'
            for version in (1, 2):
                session = Session(path, offline=True)
                world = Campaign(18, map_version=version)
                world.act(dict(type='advance', target='step'))
                data = world.dump()
                if version == 1:
                    del data['mapVersion']
                path.write_text(json.dumps(dict(mode='campaign', world=data)))
                restored = session.action(dict(type='load'))
                self.assertEqual(restored['map']['version'], version)
                self.assertEqual(restored['people'], world.snapshot()['people'])
                expected = world.act(dict(type='advance', target='step'))
                self.assertEqual(session.action(dict(type='advance', target='step'))['people'], expected['people'])
                retry = session.action(dict(type='retry'))
                self.assertEqual((retry['map']['version'], retry['seed'], retry['day'], retry['time']), (version, 18, 1, '08:00'))
                self.assertEqual(session.action(dict(type='new', mode='campaign', seed=18))['map']['version'], 3)
                self.assertEqual(Session(path, offline=True).state()['map']['version'], 3)

    def test_new_topology_runs_to_real_key_handoffs_across_seeds(self):
        from bunker.pixel.campaign import Campaign
        for seed, opening in ((18, 'routine'), (19, 'rupture'), (32, 'routine')):
            game = Campaign(seed, opening=opening, map_version=3)
            levels = layout(3)['floors']
            blocked = {l['floor']: {(x, y) for x, y in l['obstacles']} for l in levels}
            while not game.data['outcome']:
                if (game.day, game.hour) == (2, 8) and opening == 'routine':
                    game.act(dict(type='order', id='one'))
                state = game.act(dict(type='advance', target='step'))
                for resident in state['people']:
                    self.assertEqual(resident['position'], resident['route'][-1])
                    for step in resident['route']:
                        f, x, y = step['floor'], step['x'], step['y']
                        self.assertNotIn((x, y), blocked[f])
                        self.assertNotEqual(levels[f-1]['tiles'][y][x], '#')
            self.assertEqual(game.hour, 18)
            final = [r for r in game.data['handovers'] if r['day'] == game.day]
            self.assertEqual({r['station'] for r in final}, {'下层泵房', '中层水渠'})
            if game.data['outcome']['won']:
                self.assertEqual(game.day, 10)
            else:
                self.assertEqual({r['owner'] for r in final}, {'联席班'})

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
        from bunker.pixel.space import arrive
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
        from bunker.pixel.space import layout
        level = layout()['floors'][1]
        blocked = {tuple(p) for p in level['obstacles']}
        self.assertTrue({(9, 5), (10, 5)} <= blocked)
        door = dict(floor=2, x=8, y=7)
        guest = dict(floor=2, x=10, y=4)
        path = route(door, guest)
        self.assertFalse(blocked & {(p['x'], p['y']) for p in path})
        self.assertEqual(path[-1], guest)
        self.assertFalse(layout(1)['floors'][1]['obstacles'])
