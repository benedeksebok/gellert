"""Tests without a window: python3 -m unittest"""
import math
import unittest

from levels import LEVELS, SPAWNS, build_grid, generate, get_level, reachable
from world import SPECS, T, Bomb, Command, Shell, World

IDLE = [Command(), Command()]


def arena(enemies=(("tovis", 20, 2),), **kw):
    return World(dict(enemies=list(enemies), **kw), seed=1)


def shot(w, x, y, vx, vy, bounces=1, owner=None):
    s = Shell(x * T, y * T, vx, vy, bounces, owner or w.players[0])
    w.shells.append(s)
    return s


class Levels(unittest.TestCase):
    def test_all_levels_are_playable(self):
        for i in range(60):
            lv = get_level(i)
            g = build_grid(lv)
            area = reachable(g, SPAWNS[0], True)
            spots = SPAWNS + [(x, y) for _, x, y in lv["enemies"]]
            self.assertTrue(lv["enemies"])
            self.assertEqual(len(set(spots)), len(spots))
            for x, y in spots:
                self.assertEqual(g[y][x], ".", (i, x, y))
                self.assertIn((x, y), area, i)

    def test_generator_is_deterministic(self):
        self.assertEqual(generate(20), generate(20))


class Rules(unittest.TestCase):
    def test_bounce_reflects_and_charges_then_expires(self):
        w = arena(walls=[(10, 1, 1, 12)])
        s = shot(w, 9.5, 11.5, 300, 0)
        for _ in range(10):
            w.move_shell(s, 1 / 60)
        self.assertTrue(s.charged and s.vx < 0)
        s.vx = 300
        for _ in range(10):
            if s.alive:
                w.move_shell(s, 1 / 60)
        self.assertFalse(s.alive)

    def test_plain_shell_breaks_crate_on_level_three(self):
        w = World(get_level(2), seed=1)
        p = w.players[0]
        p.x, p.y = 11.5 * T, 6.5 * T
        self.assertEqual(len(w.trace(p.x, p.y, 0, 1)[0]), 2)     # the aim line ends at the crate too
        w.fire(p, 0)
        s = w.shells[0]
        for _ in range(30):
            if s.alive:
                w.move_shell(s, 1 / 60)
        self.assertFalse(s.alive)
        self.assertEqual(w.grid[6][13], ".")

    def test_player_shell_bounces_off_two_walls(self):
        w = arena(walls=[(10, 1, 1, 12)])
        w.fire(w.players[0], -.9)
        s = w.shells[0]
        for _ in range(1200):
            if s.alive:
                w.move_shell(s, 1 / 60)
        bounces = sum(e[0] == "bounce" for e in w.events)
        self.assertEqual((bounces, s.alive, w.events[-1][0]), (2, False, "fizzle"))

    def test_shield_needs_charged_shell(self):
        for charged, alive in ((False, True), (True, False)):
            w = arena([("kereg", 10, 6)])
            s = shot(w, 9.8, 6.5, 300, 0)
            s.charged = charged
            for _ in range(20):
                if s.alive:
                    w.move_shell(s, 1 / 60)
            self.assertEqual(w.enemies[0].alive, alive)
            self.assertEqual(w.scores[0], 0 if alive else 600)

    def test_shell_limit(self):
        w = arena()
        for _ in range(8):
            w.players[0].cool = 0
            w.fire(w.players[0])
        self.assertEqual(len(w.shells), SPECS["player"].max_shells)

    def test_shells_cancel(self):
        w = arena()
        shot(w, 9, 6, 100, 0), shot(w, 9.1, 6, -100, 0, owner=w.enemies[0])
        w.step(IDLE)
        self.assertEqual(w.shells, [])

    def test_bomb_breaks_crates_and_chains(self):
        w = arena(crates=[(10, 6, 1, 1)])
        p = w.players[0]
        a, b = Bomb(9.5 * T, 6.5 * T, p), Bomb(8.5 * T, 6.5 * T, p)
        w.bombs += [a, b]
        w.explode(a)
        self.assertFalse(b.alive)
        self.assertEqual(w.grid[6][10], ".")

    def test_steer_reaches_cursor_around_obstacles(self):
        for i in range(30):
            lv = dict(get_level(i), enemies=[("tovis", 1, 1)])
            g = build_grid(lv)
            for goal in sorted(reachable(g, SPAWNS[0]) - {(1, 1), (1, 2), (2, 1), (2, 2)})[::23]:
                w = World(lv, seed=1)
                p, x, y = w.players[0], (goal[0] + .5) * T, (goal[1] + .5) * T
                for _ in range(1500):
                    mx, my = w.steer(p, x, y)
                    if not (mx or my):
                        break
                    w.drive(p, mx, my, 1 / 60)
                self.assertLess(math.hypot(p.x - x, p.y - y), 12, (i, goal))

    def test_pond_slows_to_a_third(self):
        for lake, way in (([], 1), ([(4, 4, 6, 4)], 3)):
            w = arena(ponds=lake)
            p = w.players[0]
            p.x, p.y, p.hull = 6 * T, 6 * T, 0
            for _ in range(30):
                w.drive(p, 1, 0, 1 / 60)
            self.assertAlmostEqual(p.x - 6 * T, 135 * .5 / way)

    def test_steer_enters_pond_only_when_needed(self):
        w = arena(ponds=[(6, 4, 3, 4)])
        p = w.players[0]
        p.x, p.y = 4.5 * T, 5.5 * T
        self.assertFalse(any(w.grid[j][i] == "o" for i, j in w.route(p, (15, 2))))
        for x, y in ((7.5 * T, 5.5 * T), (12.5 * T, 6.5 * T), (4.5 * T, 5.5 * T)):     # in, out, back
            for _ in range(1500):
                move = w.steer(p, x, y)
                if move == (0, 0):
                    break
                w.drive(p, *move, 1 / 60)
            self.assertLess(math.hypot(p.x - x, p.y - y), 12)

    def test_survivors_persist(self):
        w = arena([("csira", 10, 3), ("csira", 10, 9)])
        w.hurt(w.enemies[0], None, False)
        w2 = World(dict(enemies=[("csira", 10, 3), ("csira", 10, 9)]), survivors=w.survivors())
        self.assertEqual([e.origin for e in w2.enemies], [1])

    def test_coop_one_survivor_is_enough(self):
        w = World(dict(enemies=[("csira", 10, 3)]), players=2)
        w.hurt(w.players[0], None, False)
        self.assertEqual(w.status, "play")
        w.hurt(w.enemies[0], None, False)
        self.assertEqual(w.status, "won")


class Simulation(unittest.TestCase):
    def test_long_runs_stay_valid(self):
        """A bot plays every level; nobody may end up inside a wall."""
        for i in range(len(LEVELS) + 8):
            w = World(get_level(i), players=1 + i % 2, seed=i)
            for f in range(1500):
                cmds = []
                for p in w.players:
                    e = min((e for e in w.enemies if e.alive), key=lambda e: math.hypot(e.x - p.x, e.y - p.y))
                    cmds.append(Command(math.cos(f / 50 + p.slot), math.sin(f / 37), math.atan2(e.y - p.y, e.x - p.x),
                                        f % 20 == 0, f % 400 == 399))
                w.step(cmds + IDLE)
                for t in w.tanks:
                    self.assertIn(w.tile(t.x, t.y), ".o")
                for s in w.shells:
                    self.assertFalse(w.wall(s.x, s.y))
                if w.status != "play":
                    break


if __name__ == "__main__":
    unittest.main()
