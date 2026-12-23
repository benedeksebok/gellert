"""Levels: 12 designed by hand, then endless generated "Wilds" levels.

Every shape is (x, y, width, height) in tiles. The playing field is 1..22 x 1..12,
surrounded by walls. Symbols: '#' log wall, '+' breakable crate, 'o' pond, '.' floor.
Enemies: (kind, x, y).
"""
import random
from collections import deque

W, H = 24, 14
SPAWNS = [(2, 5), (2, 8)]
CORNERS = [(2, 2), (21, 11), (21, 2), (2, 11)]     # network starting positions; the first two are diagonally opposite

LEVELS = [
    dict(name="Open Door", hint="Hold right button or use WASD to move, left button to fire",
         walls=[(8, 4, 1, 6), (14, 2, 1, 3), (14, 9, 1, 3)],
         enemies=[("csira", 18, 6)]),
    dict(name="Two Beds", hint="A shot that bounces off a wall heats up: it is stronger and scores double",
         walls=[(6, 3, 5, 1), (12, 10, 5, 1)], crates=[(11, 3, 2, 1), (10, 10, 2, 1)],
         enemies=[("csira", 18, 3), ("csira", 19, 10)]),
    dict(name="Row of Thorns", hint="Planter crates can be shot apart. The Thorn stands still but fires three shots at once",
         walls=[(7, 6, 3, 2), (13, 1, 1, 4), (13, 9, 1, 4)], crates=[(13, 5, 1, 4)],
         enemies=[("tovis", 20, 6), ("csira", 17, 2), ("csira", 17, 11)]),
    dict(name="Fish Pond", hint="Ponds slow tanks to a third of their speed, but shots fly over them freely",
         ponds=[(9, 4, 6, 6)], walls=[(5, 2, 1, 2), (5, 10, 1, 2), (18, 5, 1, 4)],
         enemies=[("tovis", 20, 4), ("tovis", 20, 9), ("csira", 12, 2)]),
    dict(name="Tough Bark", hint="The Bark is shielded in front: use a ricochet, a shot from behind or a seed bomb",
         walls=[(7, 2, 6, 1), (7, 11, 6, 1), (10, 6, 1, 2)], crates=[(16, 4, 1, 6)],
         enemies=[("kereg", 19, 6), ("csira", 14, 4)]),
    dict(name="Creeper", hint="The Vine bounces its shots off walls: even cover is not safe",
         walls=[(6, 3, 1, 8), (11, 1, 1, 5), (11, 8, 1, 5), (16, 3, 1, 8)],
         enemies=[("inda", 20, 6), ("csira", 13, 2), ("csira", 13, 11)]),
    dict(name="Spore Cloud", hint="You can plant seed bombs too, with the middle button or E",
         walls=[(5, 5, 2, 1), (5, 8, 2, 1), (17, 5, 2, 1), (17, 8, 2, 1)],
         crates=[(9, 2, 1, 10), (14, 2, 1, 10)],
         enemies=[("spora", 12, 3), ("spora", 12, 10), ("tovis", 21, 6)]),
    dict(name="Dragonflies", hint="Fast, and they aim where you are heading",
         ponds=[(7, 2, 3, 3), (7, 9, 3, 3)], walls=[(13, 5, 4, 1), (13, 8, 4, 1)],
         enemies=[("szitakoto", 20, 3), ("szitakoto", 20, 10)]),
    dict(name="Tile Maze", hint="",
         walls=[(5, 1, 1, 4), (5, 9, 1, 4), (8, 4, 4, 1), (8, 9, 4, 1),
                (14, 1, 1, 5), (14, 8, 1, 5), (17, 6, 3, 2)],
         enemies=[("inda", 21, 2), ("inda", 21, 11), ("kereg", 15, 6), ("spora", 10, 6)]),
    dict(name="Islands", hint="",
         ponds=[(6, 1, 2, 5), (6, 8, 2, 5), (16, 1, 2, 5), (16, 8, 2, 5)],
         walls=[(11, 3, 2, 2), (11, 9, 2, 2)], crates=[(11, 6, 2, 2)],
         enemies=[("tovis", 20, 2), ("tovis", 20, 11), ("szitakoto", 14, 2), ("kereg", 20, 6)]),
    dict(name="Last Guard", hint="",
         walls=[(7, 3, 2, 2), (7, 9, 2, 2), (12, 6, 2, 2), (17, 3, 2, 2), (17, 9, 2, 2)],
         crates=[(7, 6, 1, 2), (18, 6, 1, 2)],
         enemies=[("kereg", 15, 4), ("kereg", 15, 9), ("inda", 21, 2),
                  ("szitakoto", 21, 11), ("spora", 13, 2)]),
    dict(name="The Old Oak", hint="It takes six hits; a ricochet counts as two",
         walls=[(6, 3, 1, 2), (6, 9, 1, 2), (10, 2, 2, 1), (10, 11, 2, 1)],
         crates=[(11, 5, 1, 4)], enemies=[("tolgy", 18, 6), ("csira", 20, 2), ("csira", 20, 11)]),
]


def arena(name, **parts):
    """Network level: only the top left quarter has to be given, the rest is mirrored."""
    lv = dict(name=name, hint="", enemies=[])
    for key, rects in parts.items():
        lv[key] = [r for x, y, w, h in rects
                   for r in ((x, y, w, h), (W - x - w, y, w, h), (x, H - y - h, w, h), (W - x - w, H - y - h, w, h))]
    return lv


ARENAS = [
    arena("Four Corners", walls=[(11, 2, 1, 2), (2, 6, 2, 1), (10, 6, 2, 1), (5, 4, 3, 1)]),
    arena("Mirror Lake", walls=[(5, 3, 1, 2), (11, 1, 1, 2), (1, 6, 2, 1)], ponds=[(9, 5, 3, 2)], crates=[(7, 1, 1, 2)]),
    arena("Crate Depot", walls=[(11, 3, 1, 2)], crates=[(6, 1, 1, 3), (2, 5, 3, 1), (8, 5, 1, 2)]),
    arena("Inner Court", walls=[(5, 2, 1, 3), (8, 4, 3, 1), (8, 5, 1, 2), (11, 1, 1, 2), (2, 6, 1, 1)]),
    arena("Between Ponds", walls=[(10, 6, 1, 1), (9, 2, 1, 2), (2, 6, 1, 1), (5, 5, 2, 1)],
          ponds=[(6, 1, 2, 3), (11, 3, 1, 2)]),
    arena("The Cross", walls=[(11, 4, 1, 3), (6, 6, 3, 1), (4, 3, 2, 1)], crates=[(11, 2, 1, 1), (2, 6, 1, 1)]),
]

COST = dict(csira=1, tovis=2, spora=2, inda=3, kereg=3, szitakoto=3, tolgy=8)


def build_grid(level):
    g = [["#" if x in (0, W - 1) or y in (0, H - 1) else "." for x in range(W)] for y in range(H)]
    for key, ch in (("ponds", "o"), ("walls", "#"), ("crates", "+")):
        for x, y, w, h in level.get(key, []):
            for j in range(y, y + h):
                for i in range(x, x + w):
                    g[j][i] = ch
    return g


def reachable(grid, start, through_crates=False):
    ok = ".+" if through_crates else "."
    seen, q = {start}, deque([start])
    while q:
        x, y = q.popleft()
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if n not in seen and grid[n[1]][n[0]] in ok:
                seen.add(n)
                q.append(n)
    return seen


def generate(index):
    """Deterministic: the same index always gives the same level."""
    rng = random.Random(index * 7919 + 13)
    while True:
        lv = dict(name=f"Wilds {index - len(LEVELS) + 1}", hint="", walls=[], crates=[], ponds=[])
        mirror = rng.random() < .6
        for _ in range(rng.randint(4, 6)):
            w, h = rng.choice([(1, 3), (1, 4), (3, 1), (4, 1), (2, 2), (2, 1), (1, 2)])
            x, y = rng.randint(4, 19 - w), rng.randint(1, 13 - h)
            kind = rng.choices(["walls", "crates", "ponds"], [6, 2, 2])[0]
            lv[kind].append((x, y, w, h))
            if mirror:
                lv[kind].append((x, H - y - h, w, h))
        g = build_grid(lv)
        area = reachable(g, SPAWNS[0])
        floor = sum(row.count(".") for row in g)
        if len(area) != floor or SPAWNS[1] not in area:
            continue
        budget = min(7 + (index - len(LEVELS)) // 2, 20)
        enemies, spots = [], [p for p in area if p[0] >= 12]
        rng.shuffle(spots)
        if (index + 1) % 12 == 0:
            enemies.append(("tolgy", *spots.pop()))
            budget -= COST["tolgy"]
        while budget > 0 and len(enemies) < 8 and spots:
            p = spots.pop()
            if any(abs(p[0] - e[1]) + abs(p[1] - e[2]) < 3 for e in enemies):
                continue
            kind = rng.choice([k for k, c in COST.items() if c <= budget and k != "tolgy"])
            enemies.append((kind, *p))
            budget -= COST[kind]
        lv["enemies"] = enemies
        return lv


def get_level(index):
    return LEVELS[index] if index < len(LEVELS) else generate(index)
