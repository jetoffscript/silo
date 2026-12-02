"""Walkable floor plans shared by simulation, renderer and encounter detection."""
from collections import deque
from functools import lru_cache
from itertools import combinations

from bunker.pixel import architecture

WIDTH, HEIGHT = 28, 18
STAIR = (14, 9)
# Each floor opens onto a central east-west landing. Rooms have real doors.
SITES = {
    1: [('机械部',3,4),('机械部夜班室',8,4),('机械部工具间',18,4),('下层泵房',24,4),
        ('下层工单室',3,14),('下层仪表间',8,14),('下层休息室',18,14),('下层库房',24,14),
        ('下层换班板',12,9),('下层检修台',21,8),('主水表间',23,5)],
    2: [('农场值班室',3,4),('农场门口',6,8),('中层水渠',18,4),('中层苗圃',24,4),
        ('中层仓房',3,14),('中层种植区',8,14),('中层种子库',18,14),('中层值班室',24,14),
        ('中层食堂',9,4),('中层联班交接台',17,9),('中层换班板',12,9)],
    3: [('上层档案室',3,4),('上层登记台',8,4),('上层灯具间',18,4),('上层线路间',24,4),
        ('上层文书室',3,14),('上层仓房',8,14),('上层接线台',18,14),('上层资料室',24,14),
        ('上层换班板',12,9)],
}
ALIASES = {'下层工具间':'机械部工具间','联班交接台':'中层联班交接台','休息区':'下层休息室'}
INDEX = {name:(f,x,y) for f, sites in SITES.items() for name,x,y in sites}


def tiles():
    cells = [['.']*WIDTH for _ in range(HEIGHT)]
    for y, row in enumerate(cells):
        for x in range(WIDTH):
            if x in (0, WIDTH-1) or y in (0, HEIGHT-1):
                row[x]='#'
            elif y in (7,11):
                row[x]='+' if x in (3,8,14,18,24) else '#'
            elif (y<7 or y>11) and x in (6,12,16,21):
                row[x]='#'
    cells[9][14]='='
    return tuple(''.join(row) for row in cells)


TILES = tiles()
CONTROL_MAP_VERSION = 2
MAP_VERSION = 3
# Footprints on the dining room floor. Seats at (9,4) and (10,4) can
# be approached from the aisle beside the west end of the long bench.
OBSTACLES = {
    2: frozenset([(x, 1) for x in range(7, 12)] +
                 [(x, 2) for x in range(7, 11)] +
                 [(x, 3) for x in range(8, 11)] +
                 [(9, 5), (10, 5), (7, 6), (11, 6)])
}


@lru_cache(maxsize=None)
def floor_tiles(floor, version):
    return architecture.cells(floor, WIDTH, HEIGHT, STAIR) if version >= 3 else TILES


@lru_cache(maxsize=None)
def obstacles(floor, version):
    if version >= 3:
        return frozenset((x + dx, y + dy)
                         for _, x, y, w, h in architecture.FIXTURES[floor]
                         for dx in range(w) for dy in range(h))
    return OBSTACLES.get(floor, ()) if version >= 2 else ()


def sites_for(version):
    return architecture.SITES if version >= 3 else SITES


def layout(version=MAP_VERSION):
    floors = []
    for floor, sites in sites_for(version).items():
        level = dict(floor=floor, tiles=list(floor_tiles(floor, version)),
                     obstacles=[list(pt) for pt in sorted(obstacles(floor, version))],
                     sites=[dict(name=n, x=x, y=y) for n, x, y in sites])
        if version >= 3:
            level['fixtures'] = architecture.rectangles(architecture.FIXTURES[floor])
            level['surfaces'] = architecture.rectangles(architecture.SURFACES[floor])
        floors.append(level)
    return dict(width=WIDTH, height=HEIGHT, version=version, floors=floors)


CURRENT_INDEX = {name: (f, x, y) for f, sites in architecture.SITES.items() for name, x, y in sites}


def point(triple):
    floor,x,y=triple
    return dict(floor=floor,x=x,y=y)


def position(name,place,version=MAP_VERSION):
    key=ALIASES.get(place,place)
    if key not in INDEX:
        from bunker.simulation.world import ROSTER
        key=ROSTER[name]['地点']
    return point((CURRENT_INDEX if version >= 3 else INDEX)[key])


@lru_cache(maxsize=4096)
def _path(start,end,version):
    queue=deque([start])
    previous={start:None}
    while queue:
        cell=queue.popleft()
        if cell==end:
            result=[]
            while cell is not None:
                result.append(cell)
                cell=previous[cell]
            return tuple(reversed(result))
        f,x,y=cell
        options=[(f,x+1,y),(f,x-1,y),(f,x,y+1),(f,x,y-1)]
        if (x,y)==STAIR:
            options.extend([(f-1,x,y),(f+1,x,y)])
        for nxt in options:
            level,nx,ny=nxt
            if (level in SITES and 0 <= nx < WIDTH and 0 <= ny < HEIGHT and floor_tiles(level, version)[ny][nx] != '#'
                    and (nx, ny) not in obstacles(level, version) and nxt not in previous):
                previous[nxt]=cell
                queue.append(nxt)
    raise ValueError('两个地点之间没有可通行的路线。')


def route(start,end,version=MAP_VERSION):
    def key(p):
        return p['floor'],p['x'],p['y']
    return [point(cell) for cell in _path(key(start),key(end),version)]


def encounters(routes):
    """First contact per pair this journey, ordered by time then resident name."""
    walked={n:r for n,r in routes.items() if r}
    seen=set()
    for tick in range(1,max((len(r) for r in walked.values()),default=0)):
        nearby={}
        for name,path in sorted(walked.items()):
            p=path[min(tick,len(path)-1)]
            key=(p['floor'],p['x'],p['y'])
            nearby.setdefault(key,[]).append(name)
        for (f,x,y),names in nearby.items():
            pairs=list(combinations(names,2))
            for key in ((f,x+1,y),(f,x,y+1)):
                pairs.extend((a,b) for a in names for b in nearby.get(key,[]))
            for a,b in pairs:
                pair=tuple(sorted((a,b)))
                if pair in seen or (tick>=len(walked[a]) and tick>=len(walked[b])):
                    continue
                if all(tick >= len(walked[n]) or walked[n][tick] == walked[n][tick - 1] for n in pair):
                    continue
                seen.add(pair)
                yield *pair,tick,point((f,x,y))


def arrive(name, place, occupied, version=MAP_VERSION):
    """Reserve the closest free floor tile within the destination room.

    Doorways delimit rooms. For an open landing the search stays within three
    tiles of the site, so a queue never moves to the other end of the floor.
    Existing people supply their actual coordinates, including earlier arrivals.
    """
    anchor = position(name, place, version)
    f, x, y = anchor['floor'], anchor['x'], anchor['y']
    busy = {(p['x'], p['y']) for p in occupied if p['floor'] == f}
    queue = deque([(x, y, 0)])
    visited = {(x, y)}
    while queue:
        cx, cy, distance = queue.popleft()
        if (cx, cy) not in busy:
            return point((f, cx, cy))
        if distance == 3:
            continue
        for nx, ny in ((cx+1,cy),(cx-1,cy),(cx,cy+1),(cx,cy-1)):
            if (nx, ny) in visited or floor_tiles(f, version)[ny][nx] != '.' or (nx, ny) in obstacles(f, version):
                continue
            visited.add((nx, ny))
            queue.append((nx, ny, distance+1))
    return anchor


def route_beside(start, neighbor, occupied, version=MAP_VERSION):
    """Shortest unoccupied walk to an orthogonal neighbor on the same floor."""
    level = start['floor']
    if level != neighbor['floor']:
        return None
    origin = start['x'], start['y']
    goal = neighbor['x'], neighbor['y']
    busy = {(p['x'], p['y']) for p in occupied if p['floor']==level} | {goal}
    grid = floor_tiles(level, version)
    fixtures = obstacles(level, version)
    previous = {origin: None}
    queue = deque([origin])
    while queue:
        cell = queue.popleft()
        x, y = cell
        if cell not in busy and abs(x-goal[0]) + abs(y-goal[1]) == 1:
            path = []
            while cell is not None:
                path.append(point((level, *cell)))
                cell = previous[cell]
            return list(reversed(path))
        for nxt in ((x+1,y), (x-1,y), (x,y+1), (x,y-1)):
            nx, ny = nxt
            if (nxt in previous or nxt in busy or nxt in fixtures or
                    not (0<=nx<WIDTH and 0<=ny<HEIGHT) or grid[ny][nx]=='#'):
                continue
            previous[nxt] = cell
            queue.append(nxt)
    return None
