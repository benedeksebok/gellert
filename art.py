"""All graphics drawn from code: the greenhouse at night and its machines."""
import math
import random

import pygame

from levels import H, W
from world import BLAST, FUSE, T

INK = (15, 20, 38)
CREAM = (246, 232, 200)
GOLD = (255, 196, 84)
MINT = (96, 226, 190)
PLUM = (206, 140, 255)
COLORS = dict(csira=(150, 200, 92), tovis=(226, 92, 112), inda=(64, 168, 130), spora=(214, 132, 72),
              kereg=(168, 172, 180), szitakoto=(92, 176, 236), tolgy=(190, 96, 58))
PLAYER = [MINT, PLUM, (255, 136, 96), (104, 168, 255)]     # the 3rd and 4th are for network games only
TRACK = (22, 10, 10, 150)    # colour and initial strength of the wheel tracks
WHEEL = 4.6                 # radius of the ball wheels
TREADS, ROLL = 3, 12        # tread stripes on a wheel, and the number of images in one stripe's worth of rolling
SS = 8                      # supersampling


def mix(a, b, k):
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))


def color_of(t):
    return PLAYER[t.slot] if t.team == 0 else COLORS[t.kind]


class Art:
    def __init__(self):
        self.cache, self.static, self.key = {}, None, None
        self.k, self.bases, self.clouds = 1.0, {}, {}
        self.clear = None           # darkening behind the menus: x -> how much of the colours remains
        self.glows, self.puffs, self.floor = {}, {}, None
        self.clear_tracks()

    # ---- wheel tracks ---------------------------------------------------------
    def clear_tracks(self):
        self.tracks = pygame.Surface((W * T, H * T), pygame.SRCALPHA)
        self.last, self.fade = {}, 0.0
        self.marks = pygame.Surface((W * T, H * T), pygame.SRCALPHA)     # lasting marks of the battle

    def update_tracks(self, world, dt):
        """A new imprint every 7 pixels travelled; old ones fade in about 12 seconds."""
        self.fade += dt
        if self.fade >= .25:
            self.fade = 0.0
            self.tracks.fill((0, 0, 0, TRACK[3] // 48 + 1), special_flags=pygame.BLEND_RGBA_SUB)
        for t in world.tanks:
            if world.wet(t):
                self.last[t] = (t.x, t.y)
                continue
            x, y = self.last.setdefault(t, (t.x, t.y))
            if math.hypot(t.x - x, t.y - y) < 7:
                continue
            self.last[t] = (t.x, t.y)
            c, s, k = math.cos(t.hull), math.sin(t.hull), t.radius / 17
            for side in (-1, 1):        # two rows of wheels with slanted ribs
                a, b = (-2, side * 9.5 * k), (2, side * 15 * k)
                pygame.draw.line(self.tracks, TRACK, (t.x + a[0] * c - a[1] * s, t.y + a[0] * s + a[1] * c),
                                 (t.x + b[0] * c - b[1] * s, t.y + b[0] * s + b[1] * c), 3)

    # ---- battle marks --------------------------------------------------------
    def _soot(self, r, strength):
        """Soot stain with an irregular edge."""
        s = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        ph = [random.uniform(0, 6) for _ in range(3)]
        for k in range(12):
            q = 1 - k / 12
            pts = []
            for i in range(36):
                a = i * math.tau / 36
                d = r * q * (.82 + .09 * math.sin(3 * a + ph[0]) + .06 * math.sin(7 * a + ph[1])
                             + .03 * math.sin(13 * a + ph[2]))
                pts.append((r + d * math.cos(a), r + d * math.sin(a)))
            pygame.draw.polygon(s, (14, 8, 8, int(strength * (k + 1) / 12)), pts)
        return s

    def _splinters(self, s, x, y, n, near, far, cols):
        for _ in range(n):
            a, d, ln = random.uniform(0, math.tau), random.uniform(near, far), random.uniform(4, 11)
            b = a + random.uniform(-.5, .5)
            px, py = x + d * math.cos(a), y + d * math.sin(a)
            pygame.draw.line(s, random.choice(cols), (px, py), (px + ln * math.cos(b), py + ln * math.sin(b)),
                             random.choice((1, 2, 2)))

    def mark_hit(self, x, y, tile, deep):
        """Shot mark on the wall: a scrape for a bounce, a hole for an impact."""
        x = min(max(x, tile[0] * T + 5), tile[0] * T + T - 6)
        y = min(max(y, tile[1] * T + 5), tile[1] * T + T - 6)
        r = 13 if deep else 9
        self.marks.blit(self._soot(r, 170 if deep else 120), (x - r, y - r))
        border = tile[0] in (0, W - 1) or tile[1] in (0, H - 1)
        cols = [(146, 166, 152), (112, 134, 124)] if border else [(240, 204, 148), (214, 166, 108)]
        for _ in range(7 if deep else 4):
            a, d = random.uniform(0, math.tau), random.uniform(5, 8 if deep else 6)
            pygame.draw.line(self.marks, random.choice(cols), (x + 2 * math.cos(a), y + 2 * math.sin(a)),
                             (x + d * math.cos(a), y + d * math.sin(a)))
        pygame.draw.circle(self.marks, (16, 9, 10), (x, y), 3.5 if deep else 2)

    def mark_blast(self, x, y, grid, big):
        """Burn mark on the floor, with broken planks for a seed bomb."""
        r = 74 if big else 36
        s = self._soot(r, 205 if big else 165)
        if big:
            for _ in range(13):                         # spreading cracks
                a, d, p = random.uniform(0, math.tau), 12, (r, r)
                while d < random.uniform(34, 62):
                    a += random.uniform(-.35, .35)
                    q = (r + d * math.cos(a), r + d * math.sin(a))
                    pygame.draw.line(s, (10, 6, 8, 235), p, q, 2)
                    p, d = q, d + 9
            hole = []
            for i in range(14):
                d = random.uniform(12, 21)
                hole.append((r + d * math.cos(i * math.tau / 14), r + d * math.sin(i * math.tau / 14)))
            pygame.draw.polygon(s, (9, 6, 10), hole)
            pygame.draw.polygon(s, (128, 88, 62), hole, 2)
            self._splinters(s, r, r, 22, 18, 54, [(150, 106, 74), (112, 76, 56), (70, 46, 38)])
        else:
            self._splinters(s, r, r, 9, 6, 24, [(96, 100, 112), (60, 62, 74), (34, 26, 30)])
        # only faint soot on walls, nothing stays on water or crates
        for j in range(H):
            for i in range(W):
                box = pygame.Rect(i * T - int(x) + r, j * T - int(y) + r, T, T)
                if grid[j][i] != "." and box.colliderect(s.get_rect()):
                    s.fill((255, 255, 255, 80 if grid[j][i] == "#" else 0), box, pygame.BLEND_RGBA_MULT)
        self.marks.blit(s, (int(x) - r, int(y) - r))

    def mark_crate(self, x, y):
        """Spilled soil, splinters and leaves where the crate was broken."""
        soil = self._soot(20, 120)
        self.marks.blit(soil, (x - 20, y - 20))
        self._splinters(self.marks, x, y, 12, 3, 15, [(176, 112, 74), (134, 84, 58), (92, 58, 44)])
        for _ in range(6):
            pygame.draw.circle(self.marks, random.choice([(84, 140, 84), (118, 160, 88)]),
                               (x + random.uniform(-16, 16), y + random.uniform(-16, 16)), random.choice((2, 3)))

    # ---- sprites: facing right, 64x64 ---------------------------------------
    def _canvas(self):
        return pygame.Surface((64 * SS, 64 * SS), pygame.SRCALPHA)

    def set_scale(self, k):
        """k: real pixels per logical pixel; the characters are drawn at this resolution."""
        if k != self.k:
            self.k = k
            self.cache, self.bases, self.clouds = {}, {}, {}

    def sprite(self, part, kind, col, angle, flash=False, roll=0.0):
        """Rotated part in real pixels, with premultiplied alpha, in half-degree steps. roll: rotation of the wheels (rad).
        Returns the image and its top left corner relative to the centre of the tank."""
        step = round(math.degrees(-angle) * 2) % 720
        phase = round(roll * TREADS * ROLL / math.tau) % ROLL if part == "wheels" else 0
        key = (part, kind, col, flash, phase)
        if (key, step) not in self.cache:
            if key not in self.bases:
                tint = (255, 255, 255) if flash else col
                base = self._turret(kind, tint) if part == "turret" else self._canvas()
                if part == "hull":
                    self._body(base, tint)
                elif part == "wheels":
                    self._wheels(base, tint, 13, phase * math.tau / TREADS / ROLL)
                size = round(128 * self.k * (1.25 if kind == "tolgy" else 1))
                base = pygame.transform.smoothscale(base.premul_alpha(), (size, size))
                box = base.get_bounding_rect()      # rotate only the filled part, it is much faster
                self.bases[key] = base.subsurface(box).copy(), (box.x + box.w / 2 - size / 2) / 2, \
                    (box.y + box.h / 2 - size / 2) / 2
            if len(self.cache) >= 500:              # replaces the oldest image
                del self.cache[next(iter(self.cache))]
            base, x, y = self.bases[key]
            img, c, s = pygame.transform.rotozoom(base, step / 2, .5), math.cos(angle), math.sin(angle)
            self.cache[key, step] = (img, x * c - y * s - img.get_width() / 2, x * s + y * c - img.get_height() / 2)
        return self.cache[key, step]

    def portrait(self, kind, col):
        """Tank facing up for the interface icons: a 90x90 image at SS times the size."""
        out = pygame.Surface((90 * SS, 90 * SS), pygame.SRCALPHA)
        for draw in (self._hull, self._turret):
            img = pygame.transform.rotate(draw(kind, col), 90)
            if kind == "tolgy":
                img = pygame.transform.smoothscale_by(img, 1.25)
            out.blit(img, img.get_rect(center=(45 * SS, 45 * SS)))
        return out

    def _hull(self, kind, col):
        s = self._canvas()
        for y in (-13, 13):
            self._wheels(s, col, y)
        self._body(s, col)
        return s

    def _wheels(self, s, col, y, roll=0.0):
        """Three ball wheels on one side instead of a track; the stripes turn forward on the surface of the ball."""
        c = 32 * SS
        for x in (-10, 0, 10):
            pygame.draw.circle(s, INK, (c + x * SS, c + y * SS), 6 * SS)
            pygame.draw.circle(s, mix(col, INK, .68), (c + x * SS, c + y * SS), WHEEL * SS)
            for i in range(TREADS):
                a = (roll + i * math.tau / TREADS + math.pi) % math.tau - math.pi
                lo, hi = max(a - .36, -math.pi / 2), min(a + .36, math.pi / 2)
                if lo >= hi:                # the stripe is on the underside of the wheel
                    continue
                arc = [n * math.pi / 12 for n in range(-6, 7)]
                edge = [(math.sin(lo) * math.cos(f), math.sin(f)) for f in arc] + \
                       [(math.sin(hi) * math.cos(f), math.sin(f)) for f in arc[::-1]]
                pygame.draw.polygon(s, mix(col, INK, .15), [(c + (x + u * WHEEL) * SS, c + (y + v * WHEEL) * SS)
                                                            for u, v in edge])

    def _body(self, s, col):
        c = 32 * SS
        p = lambda x, y: (c + x * SS, c + y * SS)
        dark = mix(col, INK, .6)
        body = [(17, 0), (9, -12), (-11, -12), (-17, -5), (-17, 5), (-11, 12), (9, 12)]
        pygame.draw.polygon(s, INK, [p(x * 1.1, y * 1.1) for x, y in body])
        pygame.draw.polygon(s, mix(col, INK, .25), [p(*q) for q in body])
        pygame.draw.polygon(s, col, [p(x * .78, y * .72) for x, y in body])
        pygame.draw.line(s, dark, p(-15, 0), p(12, 0), SS)      # leaf vein
        for x in (-8, 0):
            pygame.draw.line(s, dark, p(x, 0), p(x + 6, -8), SS)
            pygame.draw.line(s, dark, p(x, 0), p(x + 6, 8), SS)

    def _turret(self, kind, col):
        s, c = self._canvas(), 32 * SS
        p = lambda x, y: (c + x * SS, c + y * SS)
        light = mix(col, CREAM, .5)

        def barrel(a, length, w):
            ca, sa = math.cos(a), math.sin(a)
            for width, cl in ((w + 3, INK), (w, light)):
                q = [(4, -width / 2), (length, -width / 3), (length, width / 3), (4, width / 2)]
                pygame.draw.polygon(s, cl, [p(x * ca - y * sa, x * sa + y * ca) for x, y in q])
            pygame.draw.circle(s, INK, p(length * ca, length * sa), w * .62 * SS)
            pygame.draw.circle(s, light, p(length * ca, length * sa), w * .4 * SS)

        for a in ((-.26, 0, .26) if kind in ("tovis", "tolgy") else (0,)):
            barrel(a, 27 if kind == "szitakoto" else 24, 4 if kind == "szitakoto" else 6)
        if kind == "kereg":
            rect = pygame.Rect(0, 0, 50 * SS, 50 * SS)
            rect.center = (c, c)
            pygame.draw.arc(s, INK, rect.inflate(4 * SS, 4 * SS), -1.05, 1.05, 7 * SS)
            pygame.draw.arc(s, CREAM, rect, -1.0, 1.0, 4 * SS)
        if kind == "szitakoto":
            for y in (-1, 1):
                r = pygame.Rect(0, 0, 18 * SS, 8 * SS)
                r.center = p(-6, 9 * y)
                pygame.draw.ellipse(s, (*CREAM, 150), r)
        pygame.draw.circle(s, INK, p(0, 0), 10 * SS)
        pygame.draw.circle(s, light, p(0, 0), 8 * SS)
        pygame.draw.circle(s, col, p(0, 0), 5 * SS)
        if kind == "spora":
            for k in range(6):
                pygame.draw.circle(s, CREAM, p(6 * math.cos(k * 1.047), 6 * math.sin(k * 1.047)), 1.6 * SS)
        pygame.draw.circle(s, (255, 255, 255), p(-2, -3), 2 * SS)
        return s

    def glow(self, r, col):
        if (r, col) not in self.glows:
            g = pygame.Surface((r * 2, r * 2))
            for i in range(r, 0, -2):
                pygame.draw.circle(g, mix((0, 0, 0), col, (1 - i / r) ** 2), (r, r), i)
            self.glows[r, col] = g
        return self.glows[r, col]

    def light(self, surf, x, y, r, col):
        surf.blit(self.glow(r, col), (x - r, y - r), special_flags=pygame.BLEND_RGB_ADD)

    # ---- level -----------------------------------------------------------------
    def _plank(self, s, x, y, w, h, base, seed, grain=.22):
        """A single plank: grain along its length, with a light top and a dark bottom edge."""
        rng = random.Random(seed)
        p = pygame.Surface((w, h))
        p.fill(base)
        long, wide = max(w, h), min(w, h)
        for _ in range(max(2, wide // 5)):
            off, amp, ph = rng.uniform(2, wide - 2), rng.uniform(.4, 1.8), rng.uniform(0, 6)
            pts = [(i, off + amp * math.sin(i * .05 + ph)) for i in range(0, long + 8, 8)]
            col = mix(base, (24, 12, 10), rng.uniform(.3, 1) * grain)
            pygame.draw.lines(p, col, False, pts if w >= h else [(b, a) for a, b in pts])
        if rng.random() < .16 and wide >= 16:       # knot
            c = (rng.randint(12, long - 12), wide // 2)
            c = c if w >= h else c[::-1]
            for r, k in ((6, .18), (4, .34), (2, .55)):
                pygame.draw.ellipse(p, mix(base, (24, 12, 10), k),
                                    (c[0] - r * (1.5 if w >= h else 1), c[1] - r * (1 if w >= h else 1.5),
                                     r * (3 if w >= h else 2), r * (2 if w >= h else 3)))
        pygame.draw.line(p, mix(base, CREAM, .16), (0, 0), (w, 0) if w >= h else (0, h))
        pygame.draw.rect(p, mix(base, (14, 8, 10), .55), (-1, -1, w + 1, h + 1), 1)
        s.blit(p, (x, y))

    def _parquet(self):
        """Dark walnut herringbone floor (made only once)."""
        s, u, n = pygame.Surface((W * T, H * T)), T // 2, 4
        for j in range(-n, H * 2 + n):
            for i in range(-n, W * 2 + n):
                k, rng = (i - j) % (2 * n), random.Random(i * 613 + j * 89)
                tone = mix((76, 50, 42), (104, 70, 52), rng.random())
                if k == 0:
                    self._plank(s, i * u, j * u, n * u, u, tone, i * 31 + j)
                elif k == 2 * n - 1:
                    self._plank(s, i * u, j * u, u, n * u, mix(tone, (40, 26, 30), .18), i * 37 + j)
        return s

    def board(self, grid):
        key = tuple(map(tuple, grid))
        if key == self.key:
            return self.static
        self.key = key
        if self.floor is None:
            self.floor = self._parquet()
        s = self.floor.copy()
        for j in range(H):
            for i in range(W):
                if grid[j][i] == "o":
                    self._pond(s, grid, i, j)
        shade = pygame.Surface((W * T, H * T), pygame.SRCALPHA)
        for j in range(H):
            for i in range(W):
                if grid[j][i] in "#+":
                    pygame.draw.rect(shade, (12, 5, 8, 120), (i * T + 7, j * T + 9, T, T), border_radius=6)
        s.blit(shade, (0, 0))
        for j in range(H):
            for i in range(W):
                if grid[j][i] == "#":
                    if i in (0, W - 1) or j in (0, H - 1):
                        self._beam(s, i, j)
                    else:
                        self._logs(s, grid, i, j)
                elif grid[j][i] == "+":
                    self._crate(s, i, j)
        self.static = s
        return s

    def _pond(self, s, grid, i, j):
        x, y = i * T, j * T
        pygame.draw.rect(s, (20, 72, 108), (x, y, T, T))
        rng = random.Random(i * 31 + j * 7)
        for _ in range(2):
            a, b = rng.randint(6, 30), rng.randint(8, 40)
            pygame.draw.line(s, (48, 118, 150), (x + a, y + b), (x + a + 12, y + b), 2)
        if rng.random() < .35:
            cx, cy = x + rng.randint(14, 34), y + rng.randint(14, 34)
            pygame.draw.circle(s, (70, 150, 104), (cx, cy), 9)
            pygame.draw.polygon(s, (20, 72, 108), [(cx, cy), (cx + 10, cy - 4), (cx + 10, cy + 4)])
            pygame.draw.circle(s, (244, 178, 204), (cx - 3, cy - 2), 3)
        for dx, dy, r in ((-1, 0, (x, y, 6, T)), (1, 0, (x + T - 6, y, 6, T)),
                          (0, -1, (x, y, T, 6)), (0, 1, (x, y + T - 6, T, 6))):
            if grid[j + dy][i + dx] != "o":     # wooden tub rim
                self._plank(s, *r, (150, 104, 68), i + j)

    def _beam(self, s, i, j):
        """Stained frame beam with iron studs."""
        x, y = i * T, j * T
        corner = i in (0, W - 1) and j in (0, H - 1)
        base = mix((58, 76, 74), (70, 88, 82), random.Random(i * 5 + j * 17).random())
        if j in (0, H - 1):
            for k in (0, 1):
                self._plank(s, x, y + k * 24, T, 24, mix(base, INK, k * .2), i + k * 50, .4)
        else:
            for k in (0, 1):
                self._plank(s, x + k * 24, y, 24, T, mix(base, INK, k * .2), j + k * 50, .4)
        if corner or (i + j) % 3 == 0:
            pygame.draw.circle(s, INK, (x + 24, y + 25), 6)
            pygame.draw.circle(s, (150, 144, 136), (x + 24, y + 24), 5)
            pygame.draw.circle(s, (214, 206, 190), (x + 22, y + 22), 2)

    def _logs(self, s, grid, i, j):
        """Cylindrical logs, lying in the direction of the wall."""
        x, y = i * T, j * T
        link = lambda a, b: 0 < a < W - 1 and 0 < b < H - 1 and grid[b][a] == "#"
        left, right, down = link(i - 1, j), link(i + 1, j), link(i, j + 1)
        flat = left or right
        rng = random.Random(i * 13 + j * 71)
        base, bark = mix((184, 122, 70), (204, 142, 84), rng.random()), (74, 44, 36)
        pygame.draw.rect(s, bark, (x, y, T, T))
        h = T if down else T - 10
        for k in range(2):
            size = (h if flat else T) / 2
            for q in range(int(size)):              # shading of the cylinder
                u = (q + .5) / size
                col = mix(bark, mix(base, CREAM, .22 * max(0, 1 - abs(u - .35) * 4)), math.sin(math.pi * u) ** .6)
                if flat:
                    pygame.draw.line(s, col, (x, y + k * size + q), (x + T - 1, y + k * size + q))
                else:
                    pygame.draw.line(s, col, (x + k * size + q, y), (x + k * size + q, y + h - 1))
            for _ in range(3):                      # cracks
                a, b = rng.randint(2, 26), k * size + rng.uniform(.3, .75) * size
                p, r = (a, b), (a + rng.randint(8, 18), b)
                p, r = (p, r) if flat else (p[::-1], (r[1], min(r[0], h - 2)))
                pygame.draw.line(s, mix(base, bark, .55), (x + p[0], y + p[1]), (x + r[0], y + r[1]))
            if flat:                                # end grain with growth rings at the ends of the wall
                for end, cx in ((left, x + 4), (right, x + T - 5)):
                    if not end:
                        pygame.draw.ellipse(s, bark, (cx - 5, y + k * size + 1, 10, size - 2))
                        pygame.draw.ellipse(s, (232, 190, 130), (cx - 4, y + k * size + 2, 8, size - 4))
                        pygame.draw.ellipse(s, (172, 116, 72), (cx - 2, y + k * size + 6, 4, size - 12), 1)
            elif not down:
                c = (x + int((k + .5) * size), y + h + 1)
                pygame.draw.circle(s, bark, c, 11)
                for r, col in ((9, (232, 190, 130)), (6, (172, 116, 72)), (5, (226, 180, 120)), (2, (150, 96, 60))):
                    pygame.draw.circle(s, col, c, r)

    def _crate(self, s, i, j):
        x, y = i * T, j * T
        wood = (150, 92, 62)
        pygame.draw.rect(s, (48, 28, 28), (x + 2, y + 2, T - 4, T - 4), border_radius=4)
        self._plank(s, x + 3, y + T - 14, T - 6, 10, mix(wood, INK, .35), i + j * 3)     # front side
        for k, r in enumerate(((3, 2, T - 6, 8), (3, T - 22, T - 6, 8), (3, 2, 8, T - 16), (T - 11, 2, 8, T - 16))):
            self._plank(s, x + r[0], y + r[1], r[2], r[3], wood, i * 7 + j + k)
        pygame.draw.rect(s, (40, 26, 28), (x + 11, y + 10, T - 22, T - 32))
        rng = random.Random(i * 11 + j * 5)
        for k in range(7):
            a = k * .9 + rng.random()
            cx, cy = x + 24 + 10 * math.cos(a), y + 18 + 7 * math.sin(a)
            pygame.draw.circle(s, mix((84, 176, 98), (170, 216, 110), rng.random()), (cx, cy), 5)
        pygame.draw.circle(s, (255, 168, 190), (x + 24, y + 17), 4)

    # ---- smoke ------------------------------------------------------------------
    def smoke(self, surf, puffs, k=1, ox=0, oy=0):
        """puffs: [x, y, vx, vy, age, lifetime, size, colour]; they grow and fade. k: scale."""
        out = []
        for x, y, _, _, age, life, size, col in puffs:
            u = age / life
            r, a = int(size * (.55 + .9 * u)) + 1, int((1 - u) * 9)
            key = (r, a, col)
            if key not in self.puffs:
                g = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
                g.fill((*col, 0))
                for q in range(r, 0, -1):
                    pygame.draw.circle(g, (*col, int(a * 15 * min(1, 1.5 * (1 - q / (r + 1))))), (r, r), q)
                self.puffs[key] = g
            img = self.puffs[key]
            if k != 1:
                if key not in self.clouds:
                    self.clouds[key] = pygame.transform.smoothscale_by(img, k)
                img = self.clouds[key]
            out.append((img, (round((x + ox - r) * k), round((y + oy - r) * k))))
        surf.blits(out, False)

    # ---- characters ---------------------------------------------------------------
    # These draw on the pixels of the display: pos is the screen position, sizes are multiplied by self.k.
    def gloom(self, col, x):
        return mix(INK, col, round(self.clear(x) * 16) / 16) if self.clear else col

    def dot(self, surf, col, x, y, r, width=0):
        pygame.draw.aacircle(surf, self.gloom(col, x), (round(x), round(y)), max(1, r * self.k),
                             max(1, round(width * self.k)) if width else 0)

    def tank(self, surf, t, pos, hull, aim, rolls, time, wet=False):
        (x, y), k, col, flash = pos, self.k, color_of(t), t.flash > 0
        if wet:         # expanding ripples instead of a shadow
            for d in (0, .5):
                q = (time * .8 + d) % 1
                self.dot(surf, mix((120, 184, 206), (20, 72, 108), q), x, y, t.radius + 2 + 11 * q, 2)
        else:
            self.dot(surf, (34, 20, 22), x + 4 * k, y + 6 * k, t.radius)

        def put(part, x, y):
            img, left, top = part
            if self.clear:
                img = img.copy()
                img.fill((round(255 * self.clear(x)),) * 3, special_flags=pygame.BLEND_RGB_MULT)
            surf.blit(img, (round(x + left), round(y + top)),
                      special_flags=pygame.BLEND_PREMULTIPLIED)
        # the left wheels are the right ones turned half round, so the rolling direction is reversed there too
        put(self.sprite("wheels", t.kind, col, hull + math.pi, flash, -rolls[0]), x, y)
        put(self.sprite("wheels", t.kind, col, hull, flash, rolls[1]), x, y)
        put(self.sprite("hull", t.kind, col, hull, flash), x, y)
        if t.kind == "tolgy" and t.burst < 1:   # warning before the all-round shot
            self.dot(surf, GOLD, x, y, 26 + t.burst * 40, 3)
        back = t.recoil * 4 * k
        put(self.sprite("turret", t.kind, col, aim, flash), x - math.cos(aim) * back, y - math.sin(aim) * back)
        if t.spec.hp > 1:
            for i in range(t.spec.hp):
                self.dot(surf, GOLD if i < t.hp else (60, 60, 76), x + (i * 10 - 25) * k, y - 38 * k, 4)

    def shell(self, surf, s, pos):
        (x, y), k = pos, self.k
        col = self.gloom(GOLD if s.charged else CREAM, x)
        v = math.hypot(s.vx, s.vy)
        ux, uy = s.vx / v * 14 * k, s.vy / v * 14 * k
        self.light(surf, round(x), round(y), round((22 if s.charged else 14) * k), mix((0, 0, 0), col, .7))
        pygame.draw.line(surf, mix(col, INK, .45), (x - ux, y - uy), (x, y), max(1, round(3 * k)))
        self.dot(surf, color_of(s.owner), x, y, 6)
        self.dot(surf, GOLD if s.charged else CREAM, x, y, 4)

    def bomb(self, surf, b, pos):
        (x, y), k, left = pos, self.k, FUSE - b.age
        on = left < 2 and int(left * 8) % 2
        col = color_of(b.owner)
        if left < 2:
            self.dot(surf, (190, 90, 80), x, y, BLAST, 1)
        for i in range(5):
            a = i * 1.257 + b.age * .4
            self.dot(surf, mix(col, INK, .3), x + 8 * k * math.cos(a), y + 8 * k * math.sin(a), 5)
        self.dot(surf, INK, x, y, 9)
        self.dot(surf, (255, 110, 90) if on else col, x, y, 6)
