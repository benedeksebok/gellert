"""Minden grafika kódból rajzolva: az éjszakai üvegház és a gépei."""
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
PLAYER = [MINT, PLUM, (255, 136, 96), (104, 168, 255)]     # a 3. és 4. csak hálózaton
TRACK = (22, 10, 10, 150)    # a keréknyom színe és kezdeti erőssége
SS = 4                      # túlmintavételezés


def mix(a, b, k):
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))


def color_of(t):
    return PLAYER[t.slot] if t.team == 0 else COLORS[t.kind]


class Art:
    def __init__(self):
        self.cache, self.static, self.key = {}, None, None
        self.glows, self.puffs, self.floor = {}, {}, None
        self.clear_tracks()

    # ---- keréknyomok ----------------------------------------------------------
    def clear_tracks(self):
        self.tracks = pygame.Surface((W * T, H * T), pygame.SRCALPHA)
        self.last, self.fade = {}, 0.0
        self.marks = pygame.Surface((W * T, H * T), pygame.SRCALPHA)     # a csata maradandó nyomai

    def update_tracks(self, world, dt):
        """Megtett 7 képpontonként új lenyomat; a régiek kb. 12 másodperc alatt eltűnnek."""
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
            for side in (-1, 1):        # két keréksor, ferde bordákkal
                a, b = (-2, side * 9.5 * k), (2, side * 15 * k)
                pygame.draw.line(self.tracks, TRACK, (t.x + a[0] * c - a[1] * s, t.y + a[0] * s + a[1] * c),
                                 (t.x + b[0] * c - b[1] * s, t.y + b[0] * s + b[1] * c), 3)

    # ---- csatanyomok ---------------------------------------------------------
    def _soot(self, r, strength):
        """Szabálytalan szélű koromfolt."""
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
        """Lövésnyom a falon: pattanásnál horzsolás, becsapódásnál lyuk."""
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
        """Égésnyom a padlón; magbombánál beszakadt deszkákkal."""
        r = 74 if big else 36
        s = self._soot(r, 205 if big else 165)
        if big:
            for _ in range(13):                         # szétfutó repedések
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
        # a falon csak halvány korom, a vízen és a ládán semmi nem marad
        for j in range(H):
            for i in range(W):
                box = pygame.Rect(i * T - int(x) + r, j * T - int(y) + r, T, T)
                if grid[j][i] != "." and box.colliderect(s.get_rect()):
                    s.fill((255, 255, 255, 80 if grid[j][i] == "#" else 0), box, pygame.BLEND_RGBA_MULT)
        self.marks.blit(s, (int(x) - r, int(y) - r))

    def mark_crate(self, x, y):
        """Kiborult föld, szilánkok és levelek a széttört láda helyén."""
        soil = self._soot(20, 120)
        self.marks.blit(soil, (x - 20, y - 20))
        self._splinters(self.marks, x, y, 12, 3, 15, [(176, 112, 74), (134, 84, 58), (92, 58, 44)])
        for _ in range(6):
            pygame.draw.circle(self.marks, random.choice([(84, 140, 84), (118, 160, 88)]),
                               (x + random.uniform(-16, 16), y + random.uniform(-16, 16)), random.choice((2, 3)))

    # ---- sprite-ok: jobbra néznek, 64x64 ------------------------------------
    def _canvas(self):
        return pygame.Surface((64 * SS, 64 * SS), pygame.SRCALPHA)

    def sprite(self, part, kind, col, angle, flash=False):
        step = int(round(math.degrees(-angle) / 4)) % 90
        key = (part, kind, col, step, flash)
        if key not in self.cache:
            base = (self._hull if part == "hull" else self._turret)(kind, (255, 255, 255) if flash else col)
            if kind == "tolgy":
                base = pygame.transform.smoothscale_by(base, 1.25)
            self.cache[key] = pygame.transform.rotozoom(base, step * 4, 1 / SS)
        return self.cache[key]

    def _hull(self, kind, col):
        s, c = self._canvas(), 32 * SS
        p = lambda x, y: (c + x * SS, c + y * SS)
        dark = mix(col, INK, .6)
        for x in (-10, 0, 10):          # hat gömbkerék lánctalp helyett
            for y in (-13, 13):
                pygame.draw.circle(s, INK, p(x, y), 6 * SS)
                pygame.draw.circle(s, dark, p(x, y), 4 * SS)
        body = [(17, 0), (9, -12), (-11, -12), (-17, -5), (-17, 5), (-11, 12), (9, 12)]
        pygame.draw.polygon(s, INK, [p(x * 1.1, y * 1.1) for x, y in body])
        pygame.draw.polygon(s, mix(col, INK, .25), [p(*q) for q in body])
        pygame.draw.polygon(s, col, [p(x * .78, y * .72) for x, y in body])
        pygame.draw.line(s, dark, p(-15, 0), p(12, 0), SS)      # levélér
        for x in (-8, 0):
            pygame.draw.line(s, dark, p(x, 0), p(x + 6, -8), SS)
            pygame.draw.line(s, dark, p(x, 0), p(x + 6, 8), SS)
        return s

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

    # ---- pálya -----------------------------------------------------------------
    def _plank(self, s, x, y, w, h, base, seed, grain=.22):
        """Egy szál deszka: erezet a hossza mentén, világos felső és sötét alsó éllel."""
        rng = random.Random(seed)
        p = pygame.Surface((w, h))
        p.fill(base)
        long, wide = max(w, h), min(w, h)
        for _ in range(max(2, wide // 5)):
            off, amp, ph = rng.uniform(2, wide - 2), rng.uniform(.4, 1.8), rng.uniform(0, 6)
            pts = [(i, off + amp * math.sin(i * .05 + ph)) for i in range(0, long + 8, 8)]
            col = mix(base, (24, 12, 10), rng.uniform(.3, 1) * grain)
            pygame.draw.lines(p, col, False, pts if w >= h else [(b, a) for a, b in pts])
        if rng.random() < .16 and wide >= 16:       # göcs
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
        """Halszálkás, sötét diófa padló (egyszer készül el)."""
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
            if grid[j + dy][i + dx] != "o":     # fa dézsaperem
                self._plank(s, *r, (150, 104, 68), i + j)

    def _beam(self, s, i, j):
        """Pácolt keretgerenda vascsapokkal."""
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
        """Hengeres rönkök; a fal iránya szerint fekszenek."""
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
            for q in range(int(size)):              # henger árnyékolása
                u = (q + .5) / size
                col = mix(bark, mix(base, CREAM, .22 * max(0, 1 - abs(u - .35) * 4)), math.sin(math.pi * u) ** .6)
                if flat:
                    pygame.draw.line(s, col, (x, y + k * size + q), (x + T - 1, y + k * size + q))
                else:
                    pygame.draw.line(s, col, (x + k * size + q, y), (x + k * size + q, y + h - 1))
            for _ in range(3):                      # repedések
                a, b = rng.randint(2, 26), k * size + rng.uniform(.3, .75) * size
                p, r = (a, b), (a + rng.randint(8, 18), b)
                p, r = (p, r) if flat else (p[::-1], (r[1], min(r[0], h - 2)))
                pygame.draw.line(s, mix(base, bark, .55), (x + p[0], y + p[1]), (x + r[0], y + r[1]))
            if flat:                                # bütük évgyűrűkkel a fal végein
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
        self._plank(s, x + 3, y + T - 14, T - 6, 10, mix(wood, INK, .35), i + j * 3)     # elülső oldal
        for k, r in enumerate(((3, 2, T - 6, 8), (3, T - 22, T - 6, 8), (3, 2, 8, T - 16), (T - 11, 2, 8, T - 16))):
            self._plank(s, x + r[0], y + r[1], r[2], r[3], wood, i * 7 + j + k)
        pygame.draw.rect(s, (40, 26, 28), (x + 11, y + 10, T - 22, T - 32))
        rng = random.Random(i * 11 + j * 5)
        for k in range(7):
            a = k * .9 + rng.random()
            cx, cy = x + 24 + 10 * math.cos(a), y + 18 + 7 * math.sin(a)
            pygame.draw.circle(s, mix((84, 176, 98), (170, 216, 110), rng.random()), (cx, cy), 5)
        pygame.draw.circle(s, (255, 168, 190), (x + 24, y + 17), 4)

    # ---- füst -------------------------------------------------------------------
    def smoke(self, surf, puffs):
        """puffs: [x, y, vx, vy, kor, élettartam, méret, szín]; tágul, közben elhalványul."""
        out = []
        for x, y, _, _, age, life, size, col in puffs:
            k = age / life
            r, a = int(size * (.55 + .9 * k)) + 1, int((1 - k) * 9)
            key = (r, a, col)
            if key not in self.puffs:
                g = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
                for q in range(r, 0, -1):
                    pygame.draw.circle(g, (*col, int(a * 15 * min(1, 1.5 * (1 - q / (r + 1))))), (r, r), q)
                self.puffs[key] = g
            out.append((self.puffs[key], (x - r, y - r)))
        surf.blits(out, False)

    # ---- szereplők ----------------------------------------------------------------
    def tank(self, surf, t, time, wet=False):
        col, flash = color_of(t), t.flash > 0
        if wet:         # árnyék helyett táguló vízgyűrűk
            for k in (0, .5):
                q = (time * .8 + k) % 1
                pygame.draw.circle(surf, mix((120, 184, 206), (20, 72, 108), q), (t.x, t.y), t.radius + 2 + 11 * q, 2)
        else:
            pygame.draw.circle(surf, (34, 20, 22), (t.x + 4, t.y + 6), t.radius)
        hull = self.sprite("hull", t.kind, col, t.hull, flash)
        surf.blit(hull, hull.get_rect(center=(t.x, t.y)))
        if t.kind == "tolgy" and t.burst < 1:   # figyelmeztetés a körkörös lövés előtt
            pygame.draw.circle(surf, GOLD, (t.x, t.y), 26 + t.burst * 40, 3)
        tur = self.sprite("turret", t.kind, col, t.aim, flash)
        k = t.recoil * 4
        surf.blit(tur, tur.get_rect(center=(t.x - math.cos(t.aim) * k, t.y - math.sin(t.aim) * k)))
        if t.spec.hp > 1:
            for i in range(t.spec.hp):
                pygame.draw.circle(surf, GOLD if i < t.hp else (60, 60, 76),
                                   (t.x - 25 + i * 10, t.y - 38), 4)

    def shell(self, surf, s):
        col = GOLD if s.charged else CREAM
        v = math.hypot(s.vx, s.vy)
        ux, uy = s.vx / v, s.vy / v
        self.light(surf, s.x, s.y, 22 if s.charged else 14, mix((0, 0, 0), col, .7))
        pygame.draw.line(surf, mix(col, INK, .45), (s.x - ux * 14, s.y - uy * 14), (s.x, s.y), 3)
        pygame.draw.circle(surf, color_of(s.owner), (s.x, s.y), 6)
        pygame.draw.circle(surf, col, (s.x, s.y), 4)

    def bomb(self, surf, b):
        left = FUSE - b.age
        on = left < 2 and int(left * 8) % 2
        col = color_of(b.owner)
        if left < 2:
            pygame.draw.circle(surf, (190, 90, 80), (b.x, b.y), BLAST, 1)
        for k in range(5):
            a = k * 1.257 + b.age * .4
            pygame.draw.circle(surf, mix(col, INK, .3), (b.x + 8 * math.cos(a), b.y + 8 * math.sin(a)), 5)
        pygame.draw.circle(surf, INK, (b.x, b.y), 9)
        pygame.draw.circle(surf, (255, 110, 90) if on else col, (b.x, b.y), 6)
