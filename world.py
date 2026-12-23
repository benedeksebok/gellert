"""The simulation of the game. It does not depend on pygame, so it can be tested without a window."""
import heapq
import math
import random
from dataclasses import dataclass, field

from levels import CORNERS, H, SPAWNS, W, build_grid

T = 48                      # tile size (pixels)
R = 17                      # tank radius
TAU = math.tau
BLAST = 98                  # blast radius of a seed bomb
FUSE = 6.0
ROUND = 120                 # longest duration of a network round (seconds)
WADE = 3                    # how many times slower a tank is in water


@dataclass(frozen=True)
class Spec:
    name: str
    speed: float = 0
    shell_speed: float = 250
    bounces: int = 1
    max_shells: int = 1
    cooldown: float = 2.0
    turn: float = 2.2       # turret turning speed (rad/s)
    bombs: int = 0
    hp: int = 1
    points: int = 100
    fan: int = 1
    move: str = "still"     # still | wander | hunt
    lead: bool = False
    shield: bool = False


SPECS = {
    "player": Spec("Player", 135, 290, 2, 5, .16, 99, bombs=2),
    "csira": Spec("Sprout", 55, 215, 0, 1, 2.2, 1.5, move="wander"),
    "tovis": Spec("Thorn", 0, 230, 0, 3, 2.8, 1.5, points=150, fan=3),
    "inda": Spec("Vine", 60, 260, 2, 2, 2.0, 2.6, points=250, move="wander"),
    "spora": Spec("Spore", 95, 220, 0, 1, 3.2, 1.8, bombs=3, points=200, move="wander"),
    "kereg": Spec("Bark", 48, 240, 1, 2, 2.2, 1.3, points=300, move="hunt", shield=True),
    "szitakoto": Spec("Dragonfly", 125, 370, 0, 2, 1.7, 3.2, points=300, move="hunt", lead=True),
    "tolgy": Spec("Old Oak", 34, 240, 1, 16, 1.5, 1.6, hp=6, points=1500, fan=3, move="hunt"),
}


@dataclass(eq=False)
class Tank:
    kind: str
    x: float
    y: float
    team: int               # 0 = players, 1 = greenhouse
    slot: int = 0
    origin: int = -1        # index in the level's list of enemies
    hull: float = 0.0
    aim: float = 0.0
    hp: int = 1
    alive: bool = True
    cool: float = 0.0
    bomb_cool: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    flash: float = 0.0
    recoil: float = 0.0
    burst: float = 6.0
    think: float = 0.0
    want: float = 0.0       # where it is turning the turret
    locked: bool = False
    goal: tuple = None
    repath: float = 0.0
    path: list = field(default_factory=list)

    @property
    def spec(self):
        return SPECS[self.kind]

    @property
    def radius(self):
        return 21 if self.kind == "tolgy" else R


@dataclass(eq=False)
class Shell:
    x: float
    y: float
    vx: float
    vy: float
    bounces: int
    owner: Tank
    age: float = 0.0
    charged: bool = False
    alive: bool = True


@dataclass(eq=False)
class Bomb:
    x: float
    y: float
    owner: Tank
    age: float = 0.0
    alive: bool = True


@dataclass
class Command:
    mx: float = 0
    my: float = 0
    aim: float = None
    fire: bool = False
    bomb: bool = False


def adiff(a, b):
    return (a - b + math.pi) % TAU - math.pi


def turn_to(a, b, step):
    d = adiff(b, a)
    return b if abs(d) <= step else a + math.copysign(step, d)


class World:
    def __init__(self, level, players=1, survivors=None, seed=None):
        self.rng = random.Random(seed)
        self.grid = build_grid(level)
        self.events = []    # (name, x, y, data) – read by the drawing and the sound
        self.shells, self.bombs = [], []
        self.players = [Tank("player", (x + .5) * T, (y + .5) * T, 0, slot=i)
                        for i, (x, y) in enumerate(SPAWNS[:players])]
        self.enemies = []
        for i, (kind, x, y) in enumerate(level["enemies"]):
            if survivors is None or i in survivors:
                t = Tank(kind, (x + .5) * T, (y + .5) * T, 1, origin=i, hull=math.pi,
                         aim=math.pi, want=math.pi, hp=SPECS[kind].hp)
                t.cool = self.rng.uniform(1.0, 2.2)
                t.bomb_cool = self.rng.uniform(1, 4)
                self.enemies.append(t)
        self.scores = [0, 0]
        self.kills = [0, 0]
        self.time = 0.0

    # ---- state ---------------------------------------------------------
    @property
    def tanks(self):
        return [t for t in self.players + self.enemies if t.alive]

    @property
    def status(self):
        if not any(p.alive for p in self.players):
            return "lost"
        if not any(e.alive for e in self.enemies):
            return "won"
        return "play"

    def foes(self, a, b):
        return a.team != b.team

    def survivors(self):
        return {e.origin for e in self.enemies if e.alive}

    def tile(self, x, y):
        i, j = int(x // T), int(y // T)
        return self.grid[j][i] if 0 <= i < W and 0 <= j < H else "#"

    def wall(self, x, y):
        return self.tile(x, y) in "#+"

    def wet(self, t):
        return self.tile(t.x, t.y) == "o"

    def line_clear(self, ax, ay, bx, by):
        n = max(1, int(math.hypot(bx - ax, by - ay) / 8))
        return not any(self.wall(ax + (bx - ax) * i / n, ay + (by - ay) * i / n)
                       for i in range(n + 1))

    # ---- shell path ------------------------------------------------------
    def advance(self, x, y, vx, vy, dt):
        """One small step, reflecting on each axis -> x, y, vx, vy, collision, tile."""
        hit = None
        nx = x + vx * dt
        edge = nx + math.copysign(4, vx)
        if self.wall(edge, y):
            hit, vx, nx = (int(edge // T), int(y // T)), -vx, x
        ny = y + vy * dt
        edge = ny + math.copysign(4, vy)
        if self.wall(nx, edge):
            hit, vy, ny = (int(nx // T), int(edge // T)), -vy, y
        return nx, ny, vx, vy, hit

    def trace(self, x, y, angle, bounces, max_len=1100):
        """Plays the shot in advance. Returns the turning points and the tank that was hit."""
        step = 9
        vx, vy = math.cos(angle) * step, math.sin(angle) * step
        pts, targets, me = [(x, y)], self.tanks, None
        for t in targets:
            if math.hypot(t.x - x, t.y - y) < 2:
                me = t
        for i in range(int(max_len / step)):
            x, y, vx, vy, hit = self.advance(x, y, vx, vy, 1)
            if hit:
                pts.append((x, y))
                bounces -= 1
                if bounces < 0 or self.grid[hit[1]][hit[0]] == "+":    # the crate absorbs the shot
                    return pts, None
            for t in targets:
                if (t is not me or len(pts) > 1) and (t.x - x) ** 2 + (t.y - y) ** 2 < (t.radius + 2) ** 2:
                    pts.append((x, y))
                    return pts, t
        pts.append((x, y))
        return pts, None

    # ---- actions ---------------------------------------------------------
    def fire(self, t, angle=None, forced=False):
        s = t.spec
        live = sum(1 for b in self.shells if b.owner is t and b.alive)
        if not forced and (t.cool > 0 or live + s.fan > s.max_shells):
            return False
        base = t.aim if angle is None else angle
        n = 1 if forced else s.fan
        for k in range(n):
            a = base + (k - (n - 1) / 2) * .26
            x, y = t.x, t.y
            for _ in range(13):     # up to the muzzle, but never through a wall
                qx, qy = x + math.cos(a) * 2, y + math.sin(a) * 2
                if self.wall(qx + math.copysign(4, math.cos(a)), qy) or \
                        self.wall(qx, qy + math.copysign(4, math.sin(a))):
                    break
                x, y = qx, qy
            self.shells.append(Shell(x, y, math.cos(a) * s.shell_speed, math.sin(a) * s.shell_speed,
                                     s.bounces, t))
        if not forced:
            t.cool = s.cooldown * (self.rng.uniform(.8, 1.3) if t.team else 1)
        t.recoil = 1.0
        self.events.append(("fire", t.x + math.cos(base) * 26, t.y + math.sin(base) * 26, base))
        return True

    def drop(self, t):
        if t.bomb_cool > 0 or sum(b.owner is t for b in self.bombs) >= t.spec.bombs:
            return False
        self.bombs.append(Bomb(t.x, t.y, t))
        t.bomb_cool = .4 if t.team == 0 else self.rng.uniform(3, 6)
        self.events.append(("drop", t.x, t.y, None))
        return True

    def hurt(self, t, owner, charged, amount=1):
        if not t.alive:
            return
        t.hp -= amount
        t.flash = .18
        if t.hp > 0:
            self.events.append(("hit", t.x, t.y, None))
            return
        t.alive = False
        self.events.append(("death", t.x, t.y, t))
        if t.team == 1 and owner is not None and owner.team == 0:
            pts = t.spec.points * (2 if charged else 1)
            self.scores[owner.slot] += pts
            self.kills[owner.slot] += 1
            self.events.append(("score", t.x, t.y, (pts, charged)))

    def explode(self, b):
        if not b.alive:
            return
        b.alive = False
        self.events.append(("boom", b.x, b.y, None))
        for t in self.tanks:
            if math.hypot(t.x - b.x, t.y - b.y) < BLAST:
                self.hurt(t, b.owner, False, 2)
        for j in range(1, H - 1):
            for i in range(1, W - 1):
                if self.grid[j][i] == "+" and math.hypot((i + .5) * T - b.x, (j + .5) * T - b.y) < BLAST:
                    self.break_crate(i, j)
        for o in self.bombs:
            if o.alive and math.hypot(o.x - b.x, o.y - b.y) < BLAST:
                self.explode(o)

    def break_crate(self, i, j):
        self.grid[j][i] = "."
        self.events.append(("crate", (i + .5) * T, (j + .5) * T, None))

    # ---- movement ----------------------------------------------------------
    def push_out(self, t):
        ci, cj, r = int(t.x // T), int(t.y // T), t.radius
        for j in range(max(0, cj - 1), min(H, cj + 2)):
            for i in range(max(0, ci - 1), min(W, ci + 2)):
                if self.grid[j][i] in ".o":
                    continue
                qx = min(max(t.x, i * T), (i + 1) * T)
                qy = min(max(t.y, j * T), (j + 1) * T)
                dx, dy = t.x - qx, t.y - qy
                d = math.hypot(dx, dy)
                if 0 < d < r:
                    t.x += dx / d * (r - d)
                    t.y += dy / d * (r - d)

    def drive(self, t, mx, my, dt):
        ox, oy = t.x, t.y
        n = math.hypot(mx, my)
        if n > .15:
            a = math.atan2(my, mx)
            if abs(adiff(a, t.hull)) > math.pi * .6:    # reverse rather than turn round
                t.hull += math.pi
            t.hull = turn_to(t.hull, a, 9 * dt)
            v = t.spec.speed * min(1, n) * max(0, math.cos(adiff(a, t.hull)))
            if self.wet(t):
                v /= WADE
            t.x += math.cos(a) * v * dt
            t.y += math.sin(a) * v * dt
        for o in self.tanks:
            if o is not t:
                dx, dy = t.x - o.x, t.y - o.y
                d, need = math.hypot(dx, dy), t.radius + o.radius
                if 0 < d < need:
                    t.x += dx / d * (need - d)
                    t.y += dy / d * (need - d)
        self.push_out(t)
        self.push_out(t)
        if self.wall(t.x, t.y):
            t.x, t.y = ox, oy
        t.vx, t.vy = (t.x - ox) / dt, (t.y - oy) / dt

    # ---- computer-controlled enemies -----------------------------------------
    def route(self, t, goal):
        """Fastest route tile by tile (Dijkstra); water costs as many times more as it is slower."""
        start = (int(t.x // T), int(t.y // T))
        prev, best, heap = {start: None}, {start: 0}, [(0, start)]
        while heap:
            d, c = heapq.heappop(heap)
            if c == goal:
                break
            if d > best[c]:
                continue
            for n in ((c[0] + 1, c[1]), (c[0] - 1, c[1]), (c[0], c[1] + 1), (c[0], c[1] - 1)):
                kind = self.grid[n[1]][n[0]]
                if kind in "#+":
                    continue
                cost = d + (WADE if kind == "o" else 1)
                if cost < best.get(n, 1e9):
                    best[n], prev[n] = cost, c
                    heapq.heappush(heap, (cost, n))
        if goal not in prev:
            return []
        path, c = [], goal
        while c != start:
            path.append(c)
            c = prev[c]
        return path[::-1]

    def drivable(self, t, x, y, ok="."):
        """Does the tank fit if it drives straight to the point (x, y), only over the ok tiles?"""
        dx, dy = x - t.x, y - t.y
        d = math.hypot(dx, dy) or 1
        n, side = int(d / 8) + 1, t.radius - 1
        ox, oy = -dy / d * side, dx / d * side
        return all(self.tile(t.x + dx * i / n + ox * k, t.y + dy * i / n + oy * k) in ok
                   for i in range(n + 1) for k in (-1, 0, 1))

    def steer(self, t, x, y):
        """Direction towards the point (x, y) on the fastest route; (0, 0) if it is already there."""
        if math.hypot(x - t.x, y - t.y) < 10:
            return 0, 0
        gx, gy = x, y
        if not self.drivable(t, x, y):
            path = self.route(t, (int(x // T), int(y // T)))
            if path:    # the farthest point of the route that can be reached dry and in a straight line
                spots = [((i + .5) * T, (j + .5) * T) for i, j in path]
                dry = next((p for p in reversed(spots) if self.drivable(t, *p)), None)
                own = ((t.x // T + .5) * T, (t.y // T + .5) * T)
                gx, gy = dry or (spots[0] if self.drivable(t, *spots[0], ".o") else own)
        d = math.hypot(gx - t.x, gy - t.y)
        return ((gx - t.x) / d, (gy - t.y) / d) if d > 1 else (0, 0)

    def danger(self, t):
        """Direction for dodging approaching shells and bombs."""
        if t.kind not in ("inda", "szitakoto", "spora"):
            reach = 0
        else:
            reach = 170 if t.kind == "szitakoto" else 120
        for s in self.shells:
            dx, dy = t.x - s.x, t.y - s.y
            d = math.hypot(dx, dy)
            if d < reach and (s.owner is not t or s.charged):
                v = math.hypot(s.vx, s.vy)
                ux, uy = s.vx / v, s.vy / v
                side = ux * dy - uy * dx
                if ux * dx + uy * dy > 0 and abs(side) < t.radius + 10:
                    k = 1 if side >= 0 else -1
                    if self.tile(t.x - uy * k * 34, t.y + ux * k * 34) != ".":
                        k = -k
                    return -uy * k, ux * k
        for b in self.bombs:
            dx, dy = t.x - b.x, t.y - b.y
            d = math.hypot(dx, dy)
            if d < BLAST + 20 and (b.owner.team == 1 or b.age > 1):
                return (dx / d, dy / d) if d > 1 else (math.cos(t.hull), math.sin(t.hull))
        return None

    def brain(self, t, dt):
        s = t.spec
        foes = [p for p in self.players if p.alive]
        if not foes:
            return Command(aim=t.aim)
        foe = min(foes, key=lambda p: math.hypot(p.x - t.x, p.y - t.y))
        dist = math.hypot(foe.x - t.x, foe.y - t.y)

        # aiming: try a few candidate directions on the real shell path
        t.think -= dt
        if t.think <= 0:
            t.think = self.rng.uniform(.1, .16)
            tx, ty = foe.x, foe.y
            if s.lead:
                lag = dist / s.shell_speed
                tx, ty = tx + foe.vx * lag, ty + foe.vy * lag
            direct = math.atan2(ty - t.y, tx - t.x)
            t.locked = self.line_clear(t.x, t.y, foe.x, foe.y)
            if t.locked:
                t.want = direct + self.rng.uniform(-.06, .06)
            elif s.bounces:
                held = self.trace(t.x, t.y, t.want, s.bounces)[1]
                if held is None or held.team:
                    t.want = direct if t.kind != "inda" else t.want
                    for _ in range(4):
                        a = self.rng.uniform(0, TAU)
                        hit = self.trace(t.x, t.y, a, s.bounces)[1]
                        if hit is not None and hit.team == 0:
                            t.want = a
                            break
            else:
                t.want = direct + .5 * math.sin(self.time * 1.3 + t.origin)
        aim = turn_to(t.aim, t.want, s.turn * dt)
        shoot = False
        if t.cool <= 0 and abs(adiff(aim, t.want)) < .08:
            hit = self.trace(t.x, t.y, aim, s.bounces)[1]
            shoot = hit is not None and hit.team == 0
            if not shoot:
                shoot = s.lead and t.locked and (hit is None or hit.team == 0)
                t.cool = 0 if shoot else .1     # short pause before the next try

        # movement
        mx = my = 0
        if s.move != "still":
            flee = self.danger(t)
            if flee:
                mx, my = flee
                t.path = []
            else:
                t.repath -= dt
                if t.repath <= 0 or (not t.path and s.move == "wander"):
                    t.repath = self.rng.uniform(.7, 1.1) if s.move == "hunt" else self.rng.uniform(3, 6)
                    if s.move == "hunt":
                        goal = (int(foe.x // T), int(foe.y // T))
                    else:
                        goal = (self.rng.randint(1, W - 2), self.rng.randint(1, H - 2))
                    # does not enter a pond to wander, but does to hunt
                    dry = s.move == "hunt" or self.grid[goal[1]][goal[0]] == "."
                    t.path = self.route(t, goal) if dry else []
                keep = 250 if t.kind == "szitakoto" else 190
                if s.move == "hunt" and t.locked and dist < keep:
                    if t.kind == "szitakoto":   # circles around the target
                        k = 1 if math.sin(self.time * .9 + t.origin) > 0 else -1
                        mx, my = -(foe.y - t.y) / dist * k, (foe.x - t.x) / dist * k
                elif t.path:
                    gx, gy = (t.path[0][0] + .5) * T, (t.path[0][1] + .5) * T
                    d = math.hypot(gx - t.x, gy - t.y)
                    if d < 7:
                        t.path.pop(0)
                    else:
                        mx, my = (gx - t.x) / d, (gy - t.y) / d

        if t.kind == "tolgy":
            t.burst -= dt
            if t.burst <= 0:
                t.burst = 6.5
                for k in range(10):
                    self.fire(t, aim + k * TAU / 10, forced=True)
        mates = any(e is not t and math.hypot(e.x - t.x, e.y - t.y) < BLAST for e in self.enemies if e.alive)
        return Command(mx, my, aim, shoot, s.bombs > 0 and dist < 420 and not mates)

    # ---- one frame ------------------------------------------------------------
    def step(self, commands, dt=1 / 60):
        self.time += dt
        for t in self.tanks:
            cmd = commands[t.slot] if t.team == 0 else self.brain(t, dt)
            t.cool = max(0, t.cool - dt)
            t.bomb_cool = max(0, t.bomb_cool - dt)
            t.flash = max(0, t.flash - dt)
            t.recoil = max(0, t.recoil - dt * 6)
            if cmd.aim is not None:
                t.aim = cmd.aim
            self.drive(t, cmd.mx, cmd.my, dt)
            if cmd.fire:
                self.fire(t)
            if cmd.bomb:
                self.drop(t)
        for _ in range(2):
            for s in self.shells:
                if s.alive:
                    self.move_shell(s, dt / 2)
            self.shell_pairs()
        for b in self.bombs:
            b.age += dt
            near = b.age > 1 and any(self.foes(t, b.owner) and math.hypot(t.x - b.x, t.y - b.y) < 46
                                     for t in self.tanks)
            if b.age > FUSE or near:
                self.explode(b)
        self.shells = [s for s in self.shells if s.alive]
        self.bombs = [b for b in self.bombs if b.alive]

    def move_shell(self, s, dt):
        s.age += dt
        s.x, s.y, s.vx, s.vy, hit = self.advance(s.x, s.y, s.vx, s.vy, dt)
        if hit:
            i, j = hit
            if self.grid[j][i] == "+":
                self.break_crate(i, j)
                s.alive = False
                return
            if s.bounces <= 0:
                s.alive = False
                self.events.append(("fizzle", s.x, s.y, hit))
                return
            s.bounces -= 1
            s.charged = True
            self.events.append(("bounce", s.x, s.y, hit))
        for b in self.bombs:
            if b.alive and math.hypot(b.x - s.x, b.y - s.y) < 14 and (s.owner is not b.owner or s.age > .2):
                s.alive = False
                self.explode(b)
                return
        for t in self.tanks:
            if t is s.owner and not s.charged and s.age < .3:
                continue
            dx, dy = s.x - t.x, s.y - t.y
            d = math.hypot(dx, dy)
            if d >= t.radius + 3:
                continue
            if t.spec.shield and not s.charged and abs(adiff(math.atan2(dy, dx), t.aim)) < 1.05:
                nx, ny = dx / (d or 1), dy / (d or 1)
                dot = s.vx * nx + s.vy * ny
                if dot < 0:
                    s.vx, s.vy = s.vx - 2 * dot * nx, s.vy - 2 * dot * ny
                s.x, s.y = t.x + nx * (t.radius + 5), t.y + ny * (t.radius + 5)
                s.charged, s.bounces = True, 0
                if self.wall(s.x, s.y):
                    s.alive = False
                self.events.append(("shield", s.x, s.y, None))
                return
            s.alive = False
            self.hurt(t, s.owner, s.charged, 2 if s.charged else 1)
            return

    def shell_pairs(self):
        live = [s for s in self.shells if s.alive]
        for i, a in enumerate(live):
            for b in live[i + 1:]:
                if a.alive and b.alive and (a.x - b.x) ** 2 + (a.y - b.y) ** 2 < 81 \
                        and not (a.owner is b.owner and max(a.age, b.age) < .2):
                    a.alive = b.alive = False
                    self.events.append(("fizzle", a.x, a.y, None))


class Duel(World):
    """Network round: free-for-all, without computer-controlled enemies."""
    def __init__(self, level, spawns):
        """spawns: pairs of (player index, corner index)."""
        super().__init__(dict(level, enemies=[]), 0)
        for slot, corner in spawns:
            x, y = ((c + .5) * T for c in CORNERS[corner])
            a = math.atan2(H * T / 2 - y, W * T / 2 - x)
            self.players.append(Tank("player", x, y, 0, slot=slot, hull=a, aim=a))

    def foes(self, a, b):
        return a is not b

    @property
    def status(self):
        return "play" if len(self.tanks) > 1 and self.time < ROUND else "over"

    @property
    def winner(self):
        """Index of the only survivor; None if it is a draw."""
        left = self.tanks
        return left[0].slot if len(left) == 1 else None

    def tank_of(self, slot):
        return next((p for p in self.players if p.slot == slot), None)
