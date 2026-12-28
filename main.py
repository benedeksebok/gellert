#!/usr/bin/env python3
"""Gellert – a tank battle with bouncing shots. Run: python3 main.py"""
import json
import math
import os
import random
import sys
import time
from pathlib import Path

import pygame

from art import CREAM, GOLD, INK, PLAYER, WHEEL, Art, color_of
from audio import Audio
from levels import H, W, get_level
from online import ONLINE, Online
from pads import Pads
from ui import BAR, MENU, SIZE, UI
from world import SPECS, TAU, T, Command, World, adiff



def save_folder():
    """The user's own folder. A packaged game unpacks next to __file__ only temporarily, so nothing may be saved there."""
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming"
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share"
    return Path(base) / "Gellert"


SAVE = save_folder() / "save.json"
OLD_SAVE = Path(__file__).with_name("save.json")    # where earlier versions saved
ICON = Path(__file__).with_name("icon.png")
DT = 1 / 60
WIN_DELAY = 3.0             # seconds before the "Level complete" message appears
DUST = (196, 164, 126)      # colour of the dust kicked up
SPRAY = (170, 216, 232)     # colour of the splashing water


class Game(Online, Pads, UI):
    def __init__(self):
        os.environ.setdefault("SDL_WINDOWS_DPI_SCALING", "1")   # draw to real pixels on Windows too
        os.environ.setdefault("SDL_RENDER_VSYNC", "1")          # show every frame in step with the display
        pygame.init()
        self.window = pygame.Window("Gellert", SIZE, resizable=True, allow_high_dpi=True)
        self.window.minimum_size = SIZE[0] // 2, SIZE[1] // 2
        self.full = False
        self.last, self.hulls, self.rolls, self.blend = {}, {}, {}, 1.0   # positions at the previous step, for the in-between frames
        try:                        # window and Dock icon
            self.window.set_icon(pygame.image.load(ICON))
        except (OSError, pygame.error):
            pass
        self.clock, self.art, self.audio = pygame.time.Clock(), Art(), Audio()
        self.save = dict(best=0, unlocked=1, name="Player", address="")
        try:
            data = json.loads((SAVE if SAVE.exists() else OLD_SAVE).read_text())
            self.save.update(best=int(data["best"]), unlocked=max(1, int(data["unlocked"])),
                             name=str(data.get("name", "Player"))[:12], address=str(data.get("address", ""))[:60])
        except (OSError, ValueError, KeyError, TypeError):
            pass
        self.cursor = self.start = 0
        self.view = pygame.Surface((W * T, H * T))
        self.guide, self.p2_aim, self.p2_mouse = True, 0.0, False
        self.parts, self.texts, self.smoke, self.dust, self.shake, self.t = [], [], [], [], 0, 0.0
        self.fire_edge = self.bomb_edge = self.hold = False
        self.players, self.score, self.record = 1, [0, 0], False
        self.init_ui()
        self.init_pads()
        self.init_online()
        self.to_menu()

    # ---- demo behind the menu -------------------------------------------------
    def to_menu(self):
        self.state = "menu"
        self.start = min(self.start, self.save["unlocked"] - 1)
        self.new_demo()

    def new_demo(self):
        self.world = World(get_level(random.randint(1, 30)), 2)
        self.clear_effects()
        self.goals, self.demo_end = [None, None], 1.5

    def clear_effects(self):
        self.parts, self.texts, self.smoke, self.dust = [], [], [], []
        self.art.clear_tracks()

    def demo_commands(self):
        """Simple autopilot for the two demo tanks."""
        out = []
        for p in self.world.players:
            goal = self.goals[p.slot]
            move = self.world.steer(p, *goal) if goal else (0, 0)
            if move == (0, 0) or random.random() < .004:
                self.goals[p.slot] = (random.uniform(1.5, W - 1.5) * T, random.uniform(1.5, H - 1.5) * T)
            foes = [e for e in self.world.enemies if e.alive]
            aim = p.aim
            if foes:
                e = min(foes, key=lambda e: math.hypot(e.x - p.x, e.y - p.y))
                aim += max(-.07, min(.07, (math.atan2(e.y - p.y, e.x - p.x) - aim + math.pi) % TAU - math.pi))
            hit = self.world.trace(p.x, p.y, aim, p.spec.bounces)[1] if random.random() < .06 else None
            out.append(Command(*move, aim, hit is not None and hit.team == 1))
        return out

    # ---- gameplay ---------------------------------------------------------
    def new_run(self, players):
        self.players, self.index, self.lives = players, self.start, 3
        self.score, self.kills, self.shown = [0, 0], [0, 0], [0.0, 0.0]
        self.record = False
        self.seat_pads()
        self.load()

    def load(self, survivors=None):
        self.level, self.number = get_level(self.index), self.index + 1     # after a win index is already the next one
        self.world = World(self.level, self.players, survivors)
        self.clear_effects()
        self.p2_aim = 0.0
        self.pad_aim = None if self.pad_aim is None else 0.0
        self.state, self.timer, self.opened = "intro", 2.4, self.t

    def finish(self):
        for i in (0, 1):
            self.score[i] += self.world.scores[i]
            self.kills[i] += self.world.kills[i]
        won = self.world.status == "won"
        self.bonus = False
        if won:
            self.index += 1
            self.bonus = self.index % 5 == 0
            self.lives += self.bonus
            self.save["unlocked"] = max(self.save["unlocked"], self.index + 1)
        else:
            self.lives -= 1
        if sum(self.score) > self.save["best"]:
            self.save["best"], self.record = sum(self.score), True
        self.write_save()
        self.audio.play("win" if won else "lose")
        self.state, self.timer = ("won" if won else "lost" if self.lives else "over"), 2.0
        self.opened = self.t
        if won:                     # the message appears late, then stays up for the usual time
            self.timer += WIN_DELAY
            self.opened += WIN_DELAY

    def write_save(self):
        try:
            SAVE.parent.mkdir(parents=True, exist_ok=True)
            SAVE.write_text(json.dumps(self.save))
        except OSError:
            pass

    def commands(self, me=None):
        """Commands of the two local players. me: the mouse-controlled tank, if it is not the first one."""
        k, mouse = pygame.key.get_pressed(), pygame.mouse.get_pressed()
        mx, my = self.mouse()
        online, me = me is not None, me or self.world.players[0]
        self.hold = self.hold and mouse[0]
        c1 = Command(k[pygame.K_d] - k[pygame.K_a], k[pygame.K_s] - k[pygame.K_w],
                     math.atan2(my - BAR - me.y, mx - me.x),
                     (mouse[0] and not self.hold) or k[pygame.K_SPACE] or self.fire_edge, self.bomb_edge or k[pygame.K_e])
        self.fire_edge = self.bomb_edge = False
        if mouse[2] and me.alive and not (c1.mx or c1.my):     # right button: drive towards the cursor
            c1.mx, c1.my = self.world.steer(me, mx, my - BAR)
        self.p2_aim += (k[pygame.K_PERIOD] - k[pygame.K_COMMA]) * 2.8 * DT
        c2 = Command(k[pygame.K_RIGHT] - k[pygame.K_LEFT], k[pygame.K_DOWN] - k[pygame.K_UP],
                     self.p2_aim, k[pygame.K_RETURN], k[pygame.K_RSHIFT])
        for slot, c in enumerate((c1, c2)):
            for pad in self.drivers(slot, online):
                self.pad_command(pad, slot, c)
        if self.pad_aim is not None:        # the turret stays put when the stick is released
            c1.aim = self.pad_aim
        return [c1, c2]

    def consume_events(self):
        for s in self.world.shells:         # smoke trail behind the shots
            if int(s.age * 32) != int((s.age - DT) * 32):
                v = math.hypot(s.vx, s.vy)
                self.puff(s.x - s.vx / v * 9, s.y - s.vy / v * 9, 1, 7, .75, 5,
                          (236, 206, 150) if s.charged else (206, 200, 196))
        for name, x, y, data in self.world.events:
            if self.state in ("play", "net"):
                self.audio.play(name)
            if name == "fire":
                self.puff(x, y, 6, 10, .6, 40)
            elif name in ("boom", "death"):
                self.puff(x, y, 22, 24, 1.5, 75, (120, 110, 110))
            elif name == "fizzle":
                self.puff(x, y, 4, 9, .6, 30)
            if name in ("fizzle", "bounce") and data:       # data: the wall tile that was hit
                self.art.mark_hit(x, y, data, name == "fizzle")
            elif name in ("boom", "death"):
                self.art.mark_blast(x, y, self.world.grid, name == "boom")
            elif name == "crate":
                self.art.mark_crate(x, y)
            if name == "death":
                self.burst(x, y, color_of(data), 34, 210)
                self.burst(x, y, GOLD, 14, 120)
                self.shake = max(self.shake, 9)
            elif name == "boom":
                self.burst(x, y, (255, 150, 80), 50, 260)
                self.parts.append([x, y, 0, 0, .35, .35, None])
                self.shake = max(self.shake, 12)
            elif name == "score":
                pts, charged = data
                self.texts.append([x, y, 1.2, f"Ricochet! +{pts}" if charged else f"+{pts}",
                                   GOLD if charged else CREAM])
            else:
                col, n = {"fire": (CREAM, 5), "bounce": (GOLD, 8), "shield": (CREAM, 12), "fizzle": (CREAM, 6),
                          "crate": ((120, 200, 110), 20), "hit": (GOLD, 16)}.get(name, (CREAM, 0))
                self.burst(x, y, col, n, 110)
        self.world.events.clear()

    def kick_dust(self):
        """Dust behind moving tanks: a faster tank kicks up more of it."""
        for t in self.world.tanks:
            v = math.hypot(t.vx, t.vy)
            if self.world.wet(t):       # splashes instead of dust in the water
                if v > 8 and random.random() < .3:
                    a = random.uniform(0, math.tau)
                    c, s = math.cos(a), math.sin(a)
                    self.dust.append([t.x + c * t.radius, t.y + s * t.radius, c * 26, s * 26,
                                      0.0, random.uniform(.4, .8), random.uniform(4, 7), SPRAY])
                continue
            if v < 20 or random.random() > v * DT / 7:
                continue
            ux, uy, side = t.vx / v, t.vy / v, random.choice((-1, 1)) * random.uniform(6, 13)
            back = t.radius * .9
            self.dust.append([t.x - ux * back - uy * side, t.y - uy * back + ux * side,
                              -ux * v * .2 + random.uniform(-12, 12), -uy * v * .2 + random.uniform(-12, 12),
                              0.0, random.uniform(.5, .9), random.uniform(6, 9), DUST])

    def puff(self, x, y, n, size, life, speed, col=(206, 200, 196)):
        for _ in range(n):
            a, v = random.uniform(0, math.tau), random.uniform(.1, 1) * speed
            self.smoke.append([x, y, math.cos(a) * v, math.sin(a) * v, 0.0, life * random.uniform(.7, 1.2),
                               size * random.uniform(.8, 1.2), col])

    def burst(self, x, y, col, n, speed):
        for _ in range(n):
            a, v, life = random.uniform(0, math.tau), random.uniform(.2, 1) * speed, random.uniform(.25, .7)
            self.parts.append([x, y, math.cos(a) * v, math.sin(a) * v, life, life, col])

    def update(self):
        self.t += DT
        self.repeat_pads(DT)
        self.animate_ui(DT)
        self.shake = max(0, self.shake - 30 * DT)
        for p in self.parts:
            p[0] += p[2] * DT
            p[1] += p[3] * DT
            p[2] *= .95
            p[3] *= .95
            p[4] -= DT
        self.parts = [p for p in self.parts if p[4] > 0]
        for p in self.smoke + self.dust:
            p[0] += p[2] * DT
            p[1] += p[3] * DT
            p[2] *= .97
            p[3] *= .97
            p[4] += DT
        self.smoke = [p for p in self.smoke if p[4] < p[5]]
        self.dust = [p for p in self.dust if p[4] < p[5]]
        for t in self.texts:
            t[1] -= 28 * DT
            t[2] -= DT
        self.texts = [t for t in self.texts if t[2] > 0]
        match = self.state in ONLINE and self.update_online(DT)
        if match:
            self.art.update_tracks(self.world, DT)
            if self.session.phase == "play":
                self.kick_dust()
            self.consume_events()
        elif self.state == "menu" or self.state in ONLINE:
            self.world.step(self.demo_commands(), DT)
            self.art.update_tracks(self.world, DT)
            self.kick_dust()
            self.consume_events()
            if self.world.status != "play" or self.world.time > 45:
                self.demo_end -= DT
                if self.demo_end <= 0:
                    self.new_demo()
        elif self.state == "play":
            self.world.step(self.commands(), DT)
            self.art.update_tracks(self.world, DT)
            self.kick_dust()
            self.consume_events()
            if self.world.status != "play":
                self.finish()
        elif self.state in ("intro", "won", "lost"):
            self.timer -= DT
            if self.timer <= 0:
                self.advance()
        self.engine_sound()

    def engine_sound(self):
        """Engines of the moving tanks; the player's own tank is louder than the others."""
        own, others = [], []
        net = self.state == "net"
        if self.state == "play" or net and self.session.phase == "play":
            mine = [self.session.me] if net else self.world.players
            for t in self.world.tanks:
                k = math.hypot(t.vx, t.vy) / SPECS["player"].speed
                if k > .06:
                    (own if t in mine else others).append(k)
        self.audio.drive(own, others, DT)

    def advance(self):
        if self.state == "intro":
            self.state = "play"
            self.fire_edge = self.bomb_edge = False
        elif self.state == "won":
            self.load()
        elif self.state == "lost":
            self.load(self.world.survivors())   # destroyed machines do not come back

    # ---- input ---------------------------------------------------------------
    def event(self, e):
        if e.type == pygame.QUIT:
            return False
        k = self.pad_event(e)
        if k is not None:           # a controller button that stands for a key
            return self.pad_key(k)
        if self.state in ONLINE:
            self.online_event(e)
        elif e.type == pygame.WINDOWFOCUSLOST and self.state == "play":
            self.state = "pause"
        elif e.type == pygame.MOUSEMOTION and self.state == "menu":
            for i in range(MENU):
                if self.menu_rect(i).collidepoint(e.pos):
                    self.cursor = i
        elif e.type == pygame.MOUSEBUTTONDOWN:
            if self.state == "play":
                self.fire_edge |= e.button == 1
                self.bomb_edge |= e.button == 2
            elif self.state in ("intro", "won", "lost") and e.button == 1:
                if self.t - self.opened > .4:   # the last clicks of the battle must not dismiss it
                    self.hold = True            # this click must not fire yet
                    self.advance()
            elif e.button == 1:
                for r, code in self.hot:
                    if r.collidepoint(e.pos):
                        self.hold = True        # this click must not fire yet
                        return self.key(code)
                for i in range(MENU) if self.state == "menu" else ():
                    if self.menu_rect(i).collidepoint(e.pos):
                        self.cursor = i
                        if i == 3 and 320 <= e.pos[0] - self.menu_rect(i).x < 359:   # left arrow
                            self.start = (self.start - 1) % self.save["unlocked"]
                            return True
                        return self.choose()
        elif e.type == pygame.KEYDOWN:
            return self.key(e.key)
        return True

    def toggles(self, k):
        """Toggles that work everywhere; true if the key was one of them."""
        if k == pygame.K_m:
            self.audio.toggle()
        elif k == pygame.K_z:
            self.audio.toggle_music()
        elif k == pygame.K_f:
            try:
                if self.full:
                    self.window.set_windowed()
                else:
                    self.window.set_fullscreen(True)    # True: at the desktop resolution
                self.full = not self.full
            except pygame.error:        # the system may refuse, for example when the window is in the background
                pass
        elif k == pygame.K_t:
            self.guide = not self.guide
        else:
            return False
        return True

    def key(self, k):
        if self.toggles(k):
            return True
        if self.state == "menu":
            if k in (pygame.K_UP, pygame.K_w):
                self.cursor = (self.cursor - 1) % MENU
            elif k in (pygame.K_DOWN, pygame.K_s):
                self.cursor = (self.cursor + 1) % MENU
            elif k in (pygame.K_LEFT, pygame.K_a) and self.cursor == 3:
                self.start = (self.start - 1) % self.save["unlocked"]
            elif k in (pygame.K_RIGHT, pygame.K_d) and self.cursor == 3:
                self.start = (self.start + 1) % self.save["unlocked"]
            elif k in (pygame.K_RETURN, pygame.K_SPACE):
                return self.choose()
            elif k == pygame.K_ESCAPE:
                return False
        elif self.state == "pause":
            if k == pygame.K_q:
                self.to_menu()
            elif k in (pygame.K_ESCAPE, pygame.K_p, pygame.K_RETURN):
                self.state = "play"
        elif self.state == "play" and k in (pygame.K_ESCAPE, pygame.K_p):
            self.state = "pause"
        elif self.state == "over":
            if k == pygame.K_r:
                self.new_run(self.players)
            elif k in (pygame.K_RETURN, pygame.K_ESCAPE):
                self.to_menu()
        elif self.state in ("intro", "won", "lost"):
            if k == pygame.K_ESCAPE:
                self.to_menu()
            elif k == pygame.K_RETURN and self.t >= self.opened:    # not before the delayed message appears
                self.advance()
        return True

    def choose(self):
        if self.cursor < 2:
            self.new_run(self.cursor + 1)
        elif self.cursor == 2:
            self.open_browse()
        elif self.cursor == 3:
            self.start = (self.start + 1) % self.save["unlocked"]
        else:
            return False
        return True

    # ---- drawing ----------------------------------------------------------------
    def draw_world(self, dim=0):
        """The playing field; dim: how many layers of darkening to put on it behind the menus."""
        v, w, art, k = self.view, self.world, self.art, self.k
        dx = dy = 0
        if self.shake:
            dx, dy = (round(random.uniform(-.5, .5) * self.shake) for _ in "xy")
        at = lambda x, y: ((x + dx) * k, (y + BAR + dy) * k)
        pose = {t: self.pose(t) for t in w.tanks}
        # the ground is drawn at logical resolution and scaled up in one go
        v.blit(art.board(w.grid), (0, 0))
        v.blit(art.marks, (0, 0))
        v.blit(art.tracks, (0, 0))
        art.smoke(v, self.dust)
        for p in w.players:
            if p.alive:
                art.light(v, pose[p][0], pose[p][1], 90, (26, 34, 30))
        self.base.fill(INK)
        self.base.blit(v, (dx, BAR + dy))
        if dim:                     # behind the menus moving elements are darkened one by one, doing the whole image would be expensive
            art.smoke(self.base, self.smoke, 1, dx, BAR + dy)
            self.dim(dim)
        art.clear = (lambda x: self.clear(x / k, dim)) if dim else None
        s = self.screen
        pygame.transform.smoothscale(self.base, s.get_size(), s)
        # anything that moves is drawn on the real pixels of the display
        for b in w.bombs:
            art.bomb(s, b, at(b.x, b.y))
        if self.guide and self.state in ("play", "intro", "net"):
            for p in w.players if self.state != "net" else filter(None, [self.session.me]):
                if p.alive:
                    self.draw_guide(p, pose[p], at)
        for t in sorted(w.tanks, key=lambda t: t.y):
            x, y, hull, aim, rolls = pose[t]
            art.tank(s, t, at(x, y), hull, aim, rolls, self.t, w.wet(t))
        if not dim:
            art.smoke(s, self.smoke, k, dx, BAR + dy)
        for b in w.shells:
            art.shell(s, b, at(*self.shell_pos(b)))
        for x, y, _, _, life, full, col in self.parts:
            u = life / full
            if col is None:
                art.dot(s, (255, 214, 150), *at(x, y), 98 * (1 - u * .6), 1 + 10 * u)
            else:
                art.dot(s, col, *at(x, y), 1 + 4 * u)
        for x, y, _, label, col in self.texts:
            self.text(label, 26, x, y + BAR - 24, art.gloom(col, x * k))
        art.clear = None
        if self.state == "intro":
            for p in w.players:
                self.text(f"Player {p.slot + 1}", 24, p.x, p.y + BAR - 36, PLAYER[p.slot])

    # ---- in-between positions ----------------------------------------------------
    # The game takes 60 equal steps per second, but frames are drawn at the pace of the display. Drawing therefore
    # shows everything part-way between the last two steps (self.blend), which keeps the motion smooth.
    def remember(self):
        """Before every step: where everyone is right now."""
        self.hulls = {t: self.hulls.get(t, t.hull) for t in self.world.tanks}
        self.rolls = {t: self.rolls.get(t, (0.0, 0.0)) for t in self.world.tanks}
        self.last = {t: (t.x, t.y, self.hulls[t], t.aim, self.rolls[t]) for t in self.world.tanks}
        self.last.update({s: (s.x, s.y) for s in self.world.shells})

    def follow_hulls(self):
        """The drawn hull does not spin round when reversing: it follows the hull direction or its opposite, whichever is closer."""
        self.hulls = {t: self.follow(self.hulls.get(t, t.hull), t.hull) for t in self.world.tanks}
        for t, hull in self.hulls.items():
            if t not in self.last:
                continue
            x, y, h, _, (left, right) = self.last[t]
            dx, dy, size = t.x - x, t.y - y, 1.25 if t.kind == "tolgy" else 1
            if math.hypot(dx, dy) < T:      # the wheels roll with the distance covered along the hull and with turning
                ahead, turn = (dx * math.cos(hull) + dy * math.sin(hull)) / size, adiff(hull, h) * 13
                self.rolls[t] = left + (ahead + turn) / WHEEL, right + (ahead - turn) / WHEEL

    @staticmethod
    def follow(shown, hull):
        return shown + (hull - shown + math.pi / 2) % math.pi - math.pi / 2

    def pose(self, t):
        """Where to draw the tank, the directions of its hull and turret, and the rotation of its left and right wheels."""
        hull = self.hulls.get(t, t.hull)
        rolls = self.rolls.get(t, (0.0, 0.0))
        x, y, h, a, old = self.last.get(t, (t.x, t.y, hull, t.aim, rolls))
        if math.hypot(t.x - x, t.y - y) > T:        # relocation, not movement
            return t.x, t.y, hull, t.aim, rolls
        k = self.blend
        return (x + (t.x - x) * k, y + (t.y - y) * k, h + adiff(hull, h) * k, a + adiff(t.aim, a) * k,
                tuple(p + (q - p) * k for p, q in zip(old, rolls)))

    def shell_pos(self, s):
        # a shell that is new or was updated from the network has no previous position: work it out from its velocity
        x, y = self.last.get(s, (s.x - s.vx * DT, s.y - s.vy * DT))
        return x + (s.x - x) * self.blend, y + (s.y - y) * self.blend

    def draw_guide(self, p, pose, at):
        """A row of dots up to the last bounce, and a little beyond."""
        pts, _ = self.world.trace(pose[0], pose[1], pose[3], p.spec.bounces)
        budget, off = 1000.0, 34.0
        for n, (a, b) in enumerate(zip(pts, pts[1:])):
            d = math.hypot(b[0] - a[0], b[1] - a[1])
            if n:
                off = 10
            if n == p.spec.bounces:
                budget = min(budget, 150)
            while d and off < min(d, budget):
                k = off / d
                self.art.dot(self.screen, GOLD if n else PLAYER[p.slot],
                             *at(a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k), 2)
                off += 18
            budget -= d
            if budget <= 0:
                break

    def run(self):
        left, alive, then = 0.0, True, time.perf_counter()
        # the display sets the frame rate; the upper limit only matters if it does not make us wait
        cap = max([60, *pygame.display.get_desktop_refresh_rates()]) + 10
        while alive:
            self.clock.tick(cap)
            now = time.perf_counter()
            left, then = min(left + now - then, .1), now
            for e in pygame.event.get():
                if hasattr(e, "pos") and e.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
                    e = pygame.event.Event(e.type, {**e.dict, "pos": self.to_canvas(e.pos)})
                alive = alive and self.event(e)
            while left >= DT:
                self.remember()
                self.update()
                self.follow_hulls()
                left -= DT
            self.blend = left / DT
            self.draw()
            self.present()
        self.close_online()
        pygame.quit()


if __name__ == "__main__":
    Game().run()
    sys.exit()
