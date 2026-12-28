"""Network tests with real connections, without a window: python3 -m unittest"""
import math
import random
import socket
import time
import unittest

import net
from levels import ARENAS, CORNERS, H, W, build_grid, reachable
from net import GOAL, Finder, Guest, Host, parse_address
from world import ROUND, T, Bomb, Command, Duel, World

DT = 1 / 60
LOCAL = "127.0.0.1"


class Arenas(unittest.TestCase):
    def test_fair_and_connected(self):
        for lv in ARENAS:
            g = build_grid(lv)
            w = Duel(lv, [])
            area = reachable(g, CORNERS[0])
            self.assertEqual(g, g[::-1], lv["name"])
            self.assertEqual(g, [row[::-1] for row in g], lv["name"])
            for i, c in enumerate(CORNERS):
                self.assertEqual(g[c[1]][c[0]], ".")
                self.assertIn(c, area, lv["name"])
                for d in CORNERS[:i]:       # nobody can see anyone else at the start
                    self.assertFalse(w.line_clear(*((v + .5) * T for v in c + d)), (lv["name"], c, d))


class DuelRules(unittest.TestCase):
    def test_bomb_triggers_near_rival_only(self):
        for cls, alive in ((Duel, False), (World, True)):
            w = Duel(ARENAS[0], [(0, 0), (1, 1)])
            if cls is World:
                w.foes = lambda a, b: World.foes(w, a, b)
            a, b = w.players
            b.x, b.y = 8.5 * T, 2.5 * T
            w.bombs.append(Bomb(b.x + 20, b.y, a, 1.1))
            w.step([Command()] * 4)
            self.assertEqual(b.alive, alive)

    def test_winner_draw_and_time_limit(self):
        w = Duel(ARENAS[0], [(0, 0), (2, 1), (3, 2)])
        self.assertEqual((w.status, w.winner), ("play", None))
        w.hurt(w.tank_of(0), None, False)
        w.hurt(w.tank_of(3), None, False)
        self.assertEqual((w.status, w.winner), ("over", 2))
        w.hurt(w.tank_of(2), None, False)
        self.assertEqual((w.status, w.winner), ("over", None))
        w = Duel(ARENAS[0], [(0, 0), (1, 1)])
        w.time = ROUND
        self.assertEqual((w.status, w.winner), ("over", None))


class Network(unittest.TestCase):
    def setUp(self):
        self.all = []
        self.host = self.add(Host("Anna", 0))

    def tearDown(self):
        for s in self.all:
            s.close()

    def add(self, s):
        self.all.append(s)
        return s

    def join(self, name):
        g = self.add(Guest(name, LOCAL, self.host.port))
        self.until(lambda: g.phase == "lobby" or g.error)
        return g

    def spin(self, cmds=None):
        for s in self.all:
            if not (isinstance(s, Guest) and (s.error or s.closed)):
                s.update(cmds(s) if cmds else Command(), DT)

    def until(self, done, cmds=None, seconds=8):
        end = time.monotonic() + seconds
        while not done():
            self.assertLess(time.monotonic(), end, "timed out")
            self.spin(cmds)
            time.sleep(.0005)

    def play(self):
        self.host.start()
        self.until(lambda: all(s.phase == "play" for s in self.all if not getattr(s, "error", None)))

    def test_address(self):
        self.assertEqual(parse_address(" 10.0.0.5 "), ("10.0.0.5", net.PORT))
        self.assertEqual(parse_address("pelda.hu:99"), ("pelda.hu", 99))
        for bad in ("", ":5", "a:b", "a:70000"):
            self.assertRaises(ValueError, parse_address, bad)

    def test_lobby_names_full_and_started(self):
        a, b, c = self.join("Béla"), self.join("Béla"), self.join("\x00" + "x" * 40)
        self.until(lambda: None not in a.names)
        self.assertEqual(a.names, ["Anna", "Béla", "Béla 2", "x" * 12])
        self.assertEqual([a.slot, b.slot, c.slot], [1, 2, 3])
        self.assertIn("full", self.join("D").error)
        c.close()
        self.until(lambda: self.host.names[3] is None)
        self.host.start()
        self.assertIn("already started", self.join("E").error)

    def test_host_chooses_arena(self):
        g, n = self.join("Béla"), len(net.ARENAS)
        self.assertIsNone(g.arena)
        self.host.choose_arena(-1)
        self.until(lambda: g.arena == n - 1)
        self.host.choose_arena(1)
        self.until(lambda: g.arena is None)
        self.host.choose_arena(1)
        self.host.choose_arena(1)
        late = self.join("Cili")                # someone who joins later sees it too
        self.until(lambda: late.arena == g.arena == 1)
        self.play()
        for _ in range(2):                      # the same arena in every round
            self.assertEqual({s.level["name"] for s in self.all}, {net.ARENAS[1]["name"]})
            self.host.next_round()
            self.until(lambda: g.round == late.round == self.host.round)
        self.host.choose_arena(1)               # not during a match
        self.assertEqual(self.host.arena, 1)

    def test_finder(self):
        f = Finder(self.host.port)
        self.until(lambda: f.update() or f.games)
        f.close()
        g, = f.games.values()
        self.assertEqual((g["name"], g["port"], g["players"], g["open"], g["same"]),
                         ("Anna", self.host.port, 1, True, True))

    def test_guest_drives_and_quick_click_fires(self):
        g = self.join("Béla")
        self.play()
        tank = self.host.world.tank_of(1)
        x, y = tank.x, tank.y
        for i in range(60):
            self.spin(lambda s: Command(math.cos(tank.aim), 0, None, s is g and i == 5) if s is g else Command())
            time.sleep(.001)
        self.assertGreater(math.hypot(tank.x - x, tank.y - y), 30)
        self.assertEqual(sum(s.owner is tank for s in self.host.world.shells), 1)
        self.until(lambda: abs(g.me.x - tank.x) < 1 and g.world.shells)

    def test_full_match_stays_in_sync(self):
        """Three random robots play the whole match; the guests see the same as the host."""
        a, b = self.join("Béla"), self.join("Cili")
        rng, keep = random.Random(3), {}

        def bot(s):
            me = s.me
            if not me or not me.alive:
                return Command()
            foes = [p for p in s.world.players if p.alive and p is not me]
            if not foes:
                return Command()
            f = min(foes, key=lambda p: math.hypot(p.x - me.x, p.y - me.y))
            mx, my = s.world.steer(me, f.x, f.y)
            if rng.random() < .05:
                direct = math.atan2(f.y - me.y, f.x - me.x)
                keep[s] = next((q for q in [direct] + [rng.uniform(0, 6.28) for _ in range(3)]
                                if s.world.trace(me.x, me.y, q, 2)[1] is f), None)
            aim = keep.get(s)
            return Command(mx, my, aim if aim is not None else me.aim, aim is not None, rng.random() < .003)

        net.INTRO, net.PAUSE, old = .05, .3, (net.INTRO, net.PAUSE)
        try:
            for _ in range(2):              # a rematch is needed too, to check that the score resets
                self.host.start()
                self.assertEqual(sum(self.host.wins), 0)
                seen = 0
                while self.host.phase != "over":
                    self.until(lambda: self.host.phase in ("end", "over"), bot, 120)
                    if self.host.phase == "end" and self.host.round != seen:
                        seen = self.host.round
                        self.until(lambda: all(g.round == seen and g.phase == "end" for g in (a, b)))
                        for g in (a, b):
                            self.assertEqual((g.wins, g.winner, g.world.grid),
                                             (self.host.wins, self.host.winner, self.host.world.grid))
                            self.assertEqual([p.alive for p in g.world.players],
                                             [p.alive for p in self.host.world.players])
                    self.until(lambda: self.host.phase != "end")
                self.assertEqual(max(self.host.wins), GOAL)
                self.until(lambda: a.phase == b.phase == "over")
                self.host.to_lobby()
                self.until(lambda: a.phase == b.phase == "lobby")
        finally:
            net.INTRO, net.PAUSE = old

    def test_leaving_mid_round(self):
        a, b = self.join("Béla"), self.join("Cili")
        self.play()
        b.close()
        self.until(lambda: a.names[2] is None and not a.world.tank_of(2).alive)
        self.assertEqual(self.host.phase, "play")
        a.close()
        self.until(lambda: self.host.phase == "lobby")
        self.assertIn("Béla", self.host.notice)

    def test_host_leaving_ends_guest(self):
        g = self.join("Béla")
        self.play()
        self.host.close()
        self.all.remove(self.host)
        self.until(lambda: g.error)

    def test_garbage_is_dropped(self):
        g = self.join("Béla")
        for junk in (b"\xff\xfe\n", b"[1]\n", b"[" * 4000 + b"\n", b"x" * 9000, b'{"t":"hello"}\n', b"GET / HTTP/1.1\r\n\r\n"):
            s = socket.create_connection((LOCAL, self.host.port))
            s.sendall(junk)
            s.settimeout(.001)
            closed = []

            def gone():
                try:
                    closed.append(1) if not s.recv(4096) else None
                except TimeoutError:
                    pass
                except OSError:
                    closed.append(1)
                return closed
            self.until(gone)
            s.close()
        self.assertEqual(self.host.seated, [0, 1])
        self.play()
        g.link.send(b'{"t":"i","c":[NaN,1e999,0,0,0]}\n')
        self.until(lambda: self.host.phase == "lobby")

    def test_refused(self):
        with socket.socket() as s:
            s.bind((LOCAL, 0))
            port = s.getsockname()[1]
        g = self.add(Guest("Béla", LOCAL, port))
        self.until(lambda: g.error)


if __name__ == "__main__":
    unittest.main()
