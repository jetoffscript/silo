"""Third-edition floor plans. Coordinates are in floor tiles including the outer wall.

A partition carries real door openings. A fixture's rectangle is its solid
footprint; the renderer receives that same rectangle. Bridges and floor
finishes are flush with the walking surface.
"""

# Axis, start x/y, length, offsets of door openings along the partition.
PARTITIONS = {
    1: [
        ('v', 10, 1, 5, ()), ('h', 10, 6, 11, (3, 8)),
        ('v', 15, 1, 5, ()), ('v', 20, 1, 5, ()),
        ('v', 20, 7, 5, (2,)), ('h', 20, 12, 7, (4,)),
        ('h', 1, 11, 9, (2,)), ('v', 10, 12, 5, (2,)),
        ('h', 11, 13, 9, (2, 7)), ('v', 15, 14, 3, ()), ('v', 20, 13, 4, (2,)),
    ],
    2: [
        ('v', 6, 1, 7, ()), ('v', 12, 1, 7, ()),
        ('h', 1, 7, 11, (2, 7)), ('h', 1, 11, 5, (3,)),
        ('v', 6, 11, 6, ()), ('h', 20, 12, 7, (4,)),
        ('v', 20, 13, 4, ()), ('v', 23, 13, 4, (1,)),
    ],
    3: [
        ('v', 10, 1, 10, (3,)), ('h', 1, 11, 10, (6,)),
        ('h', 11, 6, 7, (3,)), ('v', 18, 1, 7, (3,)),
        ('h', 18, 8, 9, (5,)), ('v', 22, 1, 7, (4,)),
        ('v', 6, 12, 5, (3,)), ('h', 11, 12, 10, (3,)),
        ('v', 18, 13, 4, ()), ('v', 21, 11, 6, (3,)),
    ],
}

# Corners cut out of the excavation: stepped rock in the pump house, airlock
# shoulders outside the registry. These are part of the outer shell.
ROCK = {1: [(1, 1, 2, 1), (1, 2, 1, 1), (25, 15, 2, 2), (24, 16, 1, 1)],
        2: [], 3: [(1, 1, 1, 1), (25, 1, 2, 1), (26, 2, 1, 1)]}

# kind, x, y, width, height
FIXTURES = {
    1: [
        ('engine-pit', 3, 4, 6, 4), ('lathe', 5, 1, 4, 2),
        ('bunks', 11, 1, 3, 2), ('lamp-rack', 16, 1, 4, 2),
        ('pump', 22, 2, 4, 3), ('meters', 25, 6, 2, 2),
        ('workbench', 16, 10, 3, 2), ('dispatch', 1, 13, 3, 2),
        ('instrument', 11, 15, 3, 2), ('bunks', 16, 14, 2, 2),
        ('crates', 22, 14, 2, 2), ('board', 10, 7, 3, 2),
    ],
    2: [
        ('dispatch', 1, 1, 3, 2), ('galley', 7, 1, 5, 1),
        ('galley-back', 7, 2, 4, 1), ('dining-table', 8, 3, 3, 1),
        ('dining-bench', 9, 5, 2, 1), ('pantry', 7, 6, 1, 1),
        ('pantry', 11, 6, 1, 1), ('reservoir', 15, 1, 3, 4),
        ('flume', 16, 5, 2, 3), ('flume', 16, 10, 2, 5),
        ('nursery', 20, 2, 2, 5), ('nursery', 24, 2, 2, 5),
        ('vines', 8, 11, 2, 5), ('greens', 12, 11, 2, 5),
        ('crates', 1, 14, 3, 2), ('seeds', 21, 16, 2, 1),
        ('dispatch', 25, 13, 2, 1), ('board', 10, 8, 3, 2),
        ('exchange', 20, 10, 3, 1),
    ],
    3: [
        ('archive-stack', 2, 2, 6, 1), ('archive-stack', 2, 5, 6, 1),
        ('archive-stack', 2, 8, 6, 1), ('registry', 12, 2, 5, 2),
        ('lockers', 19, 1, 3, 2), ('patch', 24, 3, 3, 2),
        ('document', 1, 13, 4, 2), ('crates', 8, 14, 3, 2),
        ('switchboard', 12, 14, 4, 2), ('reading', 23, 12, 3, 2),
        ('archive-stack', 23, 15, 3, 1), ('board', 16, 9, 3, 2),
        ('post-tubes', 11, 7, 2, 3),
    ],
}

SITES = {
    1: [('机械部',4,3),('机械部夜班室',13,4),('机械部工具间',18,4),
        ('下层泵房',23,5),('下层工单室',3,15),('下层仪表间',13,14),
        ('下层休息室',17,16),('下层库房',24,14),('下层换班板',12,9),
        ('下层检修台',17,12),('主水表间',24,7)],
    2: [('农场值班室',3,4),('农场门口',6,8),('中层水渠',18,4),
        ('中层苗圃',23,4),('中层仓房',3,13),('中层种植区',10,14),
        ('中层种子库',22,14),('中层值班室',25,14),('中层食堂',9,4),
        ('中层联班交接台',20,9),('中层换班板',12,10)],
    3: [('上层档案室',5,4),('上层登记台',14,4),('上层灯具间',20,4),
        ('上层线路间',25,5),('上层文书室',3,15),('上层仓房',8,13),
        ('上层接线台',15,13),('上层资料室',24,14),('上层换班板',17,11)],
}

# Floor finish, x, y, width, height. Overlapping finishes are laid in order.
SURFACES = {
    1: [('foundry',1,1,9,10), ('grate',2,3,8,6), ('pump-deck',21,1,6,11),
        ('service',10,9,10,3), ('linoleum',11,1,4,5), ('linoleum',16,14,4,3)],
    2: [('soil',7,10,9,7), ('soil',19,1,8,8), ('kitchen',7,1,5,6),
        ('quay',14,1,5,16), ('bridge',15,8,4,2), ('bridge',15,15,4,1)],
    3: [('parquet',1,1,9,10), ('registry',11,1,7,5), ('runner',13,6,3,7),
        ('runner',14,9,10,2), ('linoleum',19,1,8,7), ('parquet',22,11,5,6)],
}


def cells(floor, width, height, stair):
    grid = [['#' if x in (0, width-1) or y in (0, height-1) else '.'
             for x in range(width)] for y in range(height)]
    for x, y, w, h in ROCK[floor]:
        for row in grid[y:y+h]:
            row[x:x+w] = ['#'] * w
    for axis, x, y, length, doors in PARTITIONS[floor]:
        for i in range(length):
            grid[y + (i if axis == 'v' else 0)][x + (i if axis == 'h' else 0)] = '+' if i in doors else '#'
    grid[stair[1]][stair[0]] = '='
    return tuple(''.join(row) for row in grid)


def rectangles(items):
    return [dict(kind=kind, x=x, y=y, w=w, h=h) for kind, x, y, w, h in items]
