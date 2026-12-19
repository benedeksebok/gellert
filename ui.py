"""Felület: fejléc, menü és üzenetpanelek ferde, neonfényű stílusban."""
import math

import pygame

from art import CREAM, GOLD, INK, MINT, PLAYER, PLUM, color_of, mix
from levels import H, LEVELS, W, get_level
from world import T, Tank

BAR = 64
SIZE = (W * T, H * T + BAR)
RED = (255, 92, 108)
OCHRE = (214, 158, 46)       # a nagy címfeliratok színe
DARK = (11, 13, 24)
STEEL = (38, 44, 66)
DIM = (136, 146, 172)
TITLES = ("dincondensed", "impact", "bahnschrift", "dejavusanscondensed")
MENU = 5                     # a főmenü sorainak száma
BODIES = ("avenirnextcondensed", "bahnschrift", "arialnarrow", "dejavusans")


class UI:
    """A Game osztály rajzoló fele; az állapotot onnan olvassa."""

    def init_ui(self):
        find = lambda names: next((p for p in (pygame.font.match_font(n, bold=True) or pygame.font.match_font(n)
                                               for n in names) if p), None)
        self.paths = dict(title=find(TITLES), body=find(BODIES))
        self.fonts, self.labels, self.boxes = {}, {}, {}
        self.hot = []                   # kattintható gombok: (téglalap, billentyűkód)
        self.slide = [0.0] * MENU          # a menügombok kicsúszása
        self.shown = [0.0, 0.0]         # pörgő pontszám
        self.k, self.origin = 0.0, (0, 0)       # nagyítás és a kép bal felső sarka az ablakban
        # a játéktér a fix, SIZE méretű képen; alfacsatorna nélkül, mert az ablaké elrontaná a feliratok keverését
        self.base = pygame.Surface(SIZE, 0, 32, (0xff0000, 0xff00, 0xff, 0))
        self.screen = None              # a vászon a kijelző valódi képpontjaival
        self.veils = {}                 # a menük mögötti sötétítés

    # ---- vászon --------------------------------------------------------------
    # Minden koordináta a SIZE méretű logikai képre vonatkozik. A felirat és a felület viszont a kijelző
    # valódi képpontjain készül, ezért bármilyen ablakméretnél és képaránynál éles marad.
    def begin_frame(self):
        """Az ablakba férő legnagyobb, arányos vászon; a maradék fekete sáv."""
        win = self.window.get_surface()
        ww, wh = win.get_size()
        k = min(ww / SIZE[0], wh / SIZE[1])
        r = pygame.Rect(0, 0, min(ww, round(SIZE[0] * k)), min(wh, round(SIZE[1] * k)))
        r.topleft = (ww - r.w) // 2, (wh - r.h) // 2
        if k != self.k:
            self.k = k
            self.fonts, self.labels, self.boxes = {}, {}, {}
            self.art.set_scale(k)
        for bar in ((0, 0, ww, r.y), (0, r.bottom, ww, wh - r.bottom), (0, 0, r.x, wh), (r.right, 0, ww - r.right, wh)):
            win.fill((0, 0, 0), bar)
        if self.screen is None or self.screen.get_size() != r.size:
            self.screen = pygame.Surface(r.size, 0, self.base)
        self.origin = r.topleft

    def present(self):
        """A kész vászon kirakása az ablakba."""
        self.window.get_surface().blit(self.screen, self.origin)
        self.window.flip()

    def to_canvas(self, pos):
        """Az ablakon belüli egérhely a logikai képen."""
        if not self.k:
            return pos
        dpi = self.window.get_surface().get_width() / self.window.size[0]
        return tuple((p * dpi - o) / self.k for p, o in zip(pos, self.origin))

    def mouse(self):
        return self.to_canvas(pygame.mouse.get_pos())

    def fill(self, col, x, y, w, h, flags=0):
        """Téglalap egész képpontra igazított élekkel."""
        a, b = round(x * self.k), round(y * self.k)
        self.screen.fill(col, (a, b, max(1, round((x + w) * self.k) - a), max(1, round((y + h) * self.k) - b)), flags)

    def shape(self, key, x, y, w, h, paint, rim=None):
        """Élsimított alakzat: nagyban rajzolja, lekicsinyíti, és megőrzi. paint(felület, p, q): p(x, y) a pont, q a lépték.
        rim: a szélső szín, ha végig egyforma; így a kirakás feleannyi idő."""
        pad = math.ceil(2 * self.k)
        if key not in self.boxes:
            if len(self.boxes) > 300:
                self.boxes.clear()
            n = 2 if self.k >= 2 else 4
            size = math.ceil(w * self.k) + 2 * pad, math.ceil(h * self.k) + 2 * pad
            s, q = pygame.Surface((size[0] * n, size[1] * n), pygame.SRCALPHA), self.k * n
            if rim:
                s.fill((*rim, 0))
            paint(s, lambda a, b: (a * q + pad * n, b * q + pad * n), q)
            # a kicsinyítés sötét szegélyt húzna az élek köré: ez ellen véd a rim háttérszín vagy az előszorzott alfa
            self.boxes[key] = pygame.transform.smoothscale(s if rim else s.premul_alpha(), size)
        self.screen.blit(self.boxes[key], (round(x * self.k) - pad, round(y * self.k) - pad),
                         special_flags=0 if rim else pygame.BLEND_PREMULTIPLIED)

    def poly(self, pts, col):
        x, y = min(p[0] for p in pts), min(p[1] for p in pts)
        q = tuple((round(a - x, 2), round(b - y, 2)) for a, b in pts)
        self.shape(("poly", q, col), x, y, max(p[0] for p in q), max(p[1] for p in q),
                   lambda s, p, _: pygame.draw.polygon(s, col, [p(*c) for c in q]), col)

    def disc(self, x, y, r, col, width=0):
        """Kör, vagy width vastag gyűrű."""
        self.shape(("disc", r, col, width), x - r, y - r, 2 * r, 2 * r,
                   lambda s, p, q: pygame.draw.circle(s, col, p(r, r), r * q, round(width * q)), col)

    def rounded(self, x, y, w, h, r, col, edge=None, width=1):
        """Lekerekített téglalap, belső szegéllyel."""
        def paint(s, p, q):
            box = pygame.Rect(p(0, 0), (round(w * q), round(h * q)))
            pygame.draw.rect(s, col, box, border_radius=round(r * q))
            if edge:
                pygame.draw.rect(s, edge, box, max(1, round(width * q)), border_radius=round(r * q))
        self.shape(("rounded", w, h, r, col, edge, width), x, y, w, h, paint, edge or col)

    def dim(self, times):
        """Balról jobbra világosodó sötétítés és letapogatási csíkok a menük mögötti játéktéren."""
        if times not in self.veils:
            s = pygame.Surface(SIZE, pygame.SRCALPHA)
            for x in range(SIZE[0]):
                clear = self.clear(x, times)
                for y in range(4):
                    k = clear * (1 - 34 / 255 * (y == 0))
                    s.set_at((x, y), (*(int(c * (1 - 34 / 255 * (y == 0))) for c in DARK), round(255 * (1 - k))))
            for y in range(4, SIZE[1], 4):
                s.blit(s, (0, y), (0, 0, SIZE[0], 4), special_flags=pygame.BLEND_RGBA_MAX)
            self.veils[times] = s
        self.base.blit(self.veils[times], (0, 0))

    @staticmethod
    def clear(x, times):
        """A sötétítés ekkora része hagyja meg a színeket az x oszlopban (0–1)."""
        u = min(1, max(0, x / SIZE[0]))
        return (1 - int(242 - 150 * u ** 1.5) / 255) ** times if times else 1.0

    # ---- építőelemek ---------------------------------------------------------
    def font(self, size, face):
        """A betűkészlet a valódi képpontméretben, és a nagybetűk közepe."""
        if (size, face) not in self.fonts:
            f = pygame.font.Font(self.paths[face], max(1, round(size * self.k)))
            img = f.render("H", True, CREAM)
            box = img.get_bounding_rect()
            # törzsszöveg: a nagybetűk közepe a kép tetejétől; cím (csupa nagybetű): a betűmagasság fele
            self.fonts[size, face] = f, box.height / 2 if face == "title" else box.centery
        return self.fonts[size, face]

    def width(self, s, size, face="body"):
        return self.font(size, face)[0].size(s)[0] / self.k

    def text(self, s, size, x, y, col=CREAM, align="center", face="body", shadow=True):
        """Szöveg úgy, hogy a nagybetűk függőleges közepe y-ra essen. Visszaadja a szélességét."""
        f, mid = self.font(size, face)
        if len(self.labels) > 500:
            self.labels.clear()
        for c, d in ((DARK, 2), (col, 0)) if shadow else ((col, 0),):
            key = (s, size, c, face)
            if key not in self.labels:
                img = f.render(s, True, c)
                # az ékezet eltolhatja a címbetűket, ezért ott a betűk tényleges aljához igazítunk
                self.labels[key] = img, img.get_bounding_rect().bottom - mid if face == "title" else mid
            img, middle = self.labels[key]
            left = (x + d) * self.k - {"left": 0, "center": img.get_width() / 2, "right": img.get_width()}[align]
            self.screen.blit(img, (round(left), round((y + d) * self.k - middle)))
        return img.get_width() / self.k

    def slab(self, x, y, w, h, col, edge=None, alpha=255, skew=None):
        """Ferde oldalú panel, balról jobbra sötétedő kitöltéssel."""
        skew = int(h * .3) if skew is None else skew

        def paint(s, p, q):
            rows = round(h * q)
            for i in range(rows):
                u = i / rows
                a, b = p(skew * (1 - u), 0)
                pygame.draw.line(s, (*mix(col, DARK, .45 * u), alpha), (a, b + i), (a + w * q, b + i))
            if edge:
                pts = [p(skew, 0), p(w + skew, 0), p(w, h), p(0, h)]
                pygame.draw.lines(s, edge, True, pts, round(2 * q))
                for c in pts:
                    pygame.draw.circle(s, edge, c, q)
        self.shape(("slab", w, h, col, edge, alpha, skew), x, y, w + skew, h, paint, edge or col)

    def neon(self, x1, x2, y, col, width=2):
        """Fénylő vízszintes vonal."""
        for k in range(8, 0, -2):
            self.fill(mix((0, 0, 0), col, .07), x1, y - k, x2 - x1, k * 2 + width, pygame.BLEND_RGB_ADD)
        self.fill(col, x1, y, x2 - x1, width)

    def icon(self, kind, slot, x, y, scale, alive=True):
        col, r = color_of(Tank(kind, 0, 0, 0 if kind == "player" else 1, slot=slot)), 45 * scale

        def paint(s, p, q):
            img = self.art.portrait(kind, col)
            if not alive:
                img.fill((70, 76, 100, 110), special_flags=pygame.BLEND_RGBA_MULT)
            img = pygame.transform.smoothscale(img, (round(2 * r * q),) * 2)
            s.blit(img, p(0, 0))
        self.shape(("icon", kind, slot, scale, alive), x - r, y - r, 2 * r, 2 * r, paint)

    def keycap(self, label, x, y, col):
        """Billentyű- vagy egérgomb-rajz; visszaadja a jobb szélét."""
        w = max(30, round(self.width(label, 20)) + 18)
        self.rounded(x, y - 13, w, 30, 6, mix(col, DARK, .65))
        self.rounded(x, y - 15, w, 28, 6, STEEL, col)
        self.text(label, 20, x + w / 2, y - 1, shadow=False)
        return x + w + 6

    # ---- fejléc -----------------------------------------------------------------
    def animate_ui(self, dt):
        for i in range(MENU):
            self.slide[i] += ((i == self.cursor) - self.slide[i]) * min(1, dt * 14)
        for i, total in enumerate(self.totals()):
            self.shown[i] += (total - self.shown[i]) * min(1, dt * 9)
            if abs(total - self.shown[i]) < 1:
                self.shown[i] = total

    def totals(self):
        if self.state == "menu":
            return [0, 0]
        done = self.state in ("won", "lost", "over")      # ekkor a pálya pontja már be van számolva
        return [a + (0 if done else b) for a, b in zip(self.score, self.world.scores)]

    def draw_ammo(self, p, x, y):
        """Maradék lövések (ferde csíkok) és magbombák (pöttyök)."""
        w, col = self.world, PLAYER[p.slot]
        shells = p.spec.max_shells - sum(s.owner is p for s in w.shells)
        bombs = p.spec.bombs - sum(b.owner is p for b in w.bombs)
        for i in range(p.spec.max_shells):
            q = [(x + i * 13 + 4, y - 6), (x + i * 13 + 13, y - 6), (x + i * 13 + 9, y + 6), (x + i * 13, y + 6)]
            self.poly(q, col if p.alive and i < shells else STEEL)
        for i in range(p.spec.bombs):
            self.disc(x + 80 + i * 17, y, 6, GOLD if p.alive and i < bombs else STEEL)
            self.disc(x + 80 + i * 17, y, 2, DARK)

    def bar_base(self):
        def paint(s, p, q):
            for x in range(-BAR, SIZE[0], 14):      # ferde szövetminta
                pygame.draw.polygon(s, (18, 21, 36), [p(x - 2, BAR), p(x + 2, BAR), p(x + BAR + 2, 0), p(x + BAR - 2, 0)])
        self.fill(DARK, 0, 0, SIZE[0], BAR)
        self.shape("bar", 0, 0, SIZE[0], BAR, paint)

    def draw_bar(self):
        self.bar_base()
        mid = BAR // 2 - 2
        # pálya
        self.slab(-20, 0, 92, BAR - 4, MINT)
        self.text(f"{self.index + 1:02}", 46, 40, mid, DARK, face="title", shadow=False)
        self.text("PÁLYA", 15, 102, mid - 14, MINT, "left")
        self.text(self.level["name"], 25, 98, mid + 9, CREAM, "left")
        # pontszám és tár
        if self.players == 1:
            self.slab(404, 0, 330, BAR - 4, STEEL, GOLD)
            self.text("PONT", 15, 440, mid - 14, GOLD, "left")
            self.text(f"{round(self.shown[0]):06}", 40, 434, mid + 11, CREAM, "left", "title")
            self.draw_ammo(self.world.players[0], 600, mid + 2)
        else:
            for i, p in enumerate(self.world.players):
                x = 348 + i * 226
                self.slab(x, 0, 210, BAR - 4, STEEL, PLAYER[i])
                self.text(f"{i + 1}. JÁTÉKOS", 15, x + 30, mid - 14, PLAYER[i], "left")
                self.text(f"{round(self.shown[i]):05}", 32, x + 24, mid + 11, CREAM, "left", "title")
                self.draw_ammo(p, x + 104, mid + 10)
        # ellenfelek: a kilőttek elszürkülnek
        alive = self.world.survivors()
        foes = self.level["enemies"]
        gap = min(27, 190 // len(foes))
        for i, (kind, _, _) in enumerate(foes):
            self.icon(kind, 0, 1024 - (len(foes) - i) * gap, mid, .52, i in alive)
        # életek
        low = self.lives <= 1 and self.state == "play" and math.sin(self.t * 7) > 0
        self.slab(1040, 0, 140, BAR - 4, RED if low else STEEL, RED)
        self.icon("player", 0, 1082, mid, .72)
        self.text(f"×{self.lives}", 38, 1104, mid + 2, CREAM, "left", "title")
        self.neon(0, SIZE[0], BAR - 4, MINT)

    # ---- üzenetek -------------------------------------------------------------------
    def panel(self, title, *lines, col=CREAM, tag="", keys=()):
        """Középre csúszó ferde panel. keys: (billentyű, felirat, billentyűkód) gombok az aljára."""
        cx = SIZE[0] // 2
        h = 132 + 34 * len(lines) + (58 if keys else 0)
        y = BAR + (SIZE[1] - BAR - h) // 2
        # 75%-os sötétítés: szorzás, majd hozzáadás (nagy felületen gyorsabb az átlátszó képnél)
        self.fill((65, 65, 65), 0, y - 12, SIZE[0], h + 24, pygame.BLEND_RGB_MULT)
        self.fill(mix((0, 0, 0), DARK, .75), 0, y - 12, SIZE[0], h + 24, pygame.BLEND_RGB_ADD)
        self.neon(0, SIZE[0], y - 12, col)
        self.neon(0, SIZE[0], y + h + 10, col)
        wide = max([760] + [round(self.width(t, 25)) + 130 for t in lines])
        self.slab(cx - wide // 2 - 20, y, wide, h, (24, 28, 46), col, 240, 40)
        if tag:
            self.slab(cx - wide // 2 + 40, y - 14, 170, 28, col)
            self.text(tag, 18, cx - wide // 2 + 129, y, DARK, shadow=False)
        self.title(title.upper(), 74, cx, y + 62)
        for i, line in enumerate(lines):
            self.text(line, 25, cx, y + 126 + i * 34)
        if keys:
            self.draw_buttons(keys, cx, y + h - 32, col)

    def draw_buttons(self, keys, cx, y, col):
        """Kattintható gombok; a helyüket a self.hot őrzi az egérkezeléshez."""
        size = lambda t: round(self.width(t, 20))
        widths = [max(30, size(k) + 18) + size(v) + 34 for k, v, _ in keys]
        x = int(cx - (sum(widths) + 18 * (len(keys) - 1)) / 2)
        for (label, text, code), w in zip(keys, widths):
            r = pygame.Rect(x, y - 21, w, 42)
            on = r.collidepoint(self.mouse())
            self.rounded(*r, 9, mix(col, DARK, .6 if on else .85), col if on else mix(col, DARK, .5), 2)
            right = self.keycap(label, x + 11, y + 1, col)
            self.text(text, 20, right + 2, y, CREAM if on else DIM, "left")
            self.hot.append((r, code))
            x += w + 18

    def title(self, s, size, x, y, align="center"):
        """Nagy címfelirat: egyszínű okkersárga, árnyék nélkül."""
        self.text(s, size, x, y, OCHRE, align, "title", False)

    # ---- menü ----------------------------------------------------------------------
    def menu_rect(self, i):
        return pygame.Rect(64, 316 + i * 70, 400, 56)

    def draw_menu(self):
        self.draw_world(1)
        self.title("GELLERT", 190, 64, 138, "left")
        # a cím alatt végigfutó, a széleken visszapattanó lövés
        self.neon(64, 620, 232, mix(GOLD, DARK, .45))
        u = (self.t * .45) % 2
        x = 64 + 556 * abs(u - 1)
        self.art.light(self.screen, round(x * self.k), round(233 * self.k), round(40 * self.k), GOLD)
        self.disc(x, 233, 5, CREAM)
        self.text("•  •  •  •  •  •  •  •  •  •  •  •  •  •  •  •  •  •  •  •  •  •  •  •  •  •  •  •", 22, 66, 262, CREAM, "left")

        lv = get_level(self.start)
        labels = [("EGY JÁTÉKOS", ""), ("KÉT JÁTÉKOS", ""), ("HÁLÓZATI JÁTÉK", ""),
                  (f"PÁLYA {self.start + 1:02}", lv["name"]), ("KILÉPÉS", "")]
        for i, (label, note) in enumerate(labels):
            r, k = self.menu_rect(i), self.slide[i]
            on = i == self.cursor
            col = RED if i == 4 else MINT
            x = r.x + int(k * 22)
            self.slab(x, r.y, r.w, r.h, col if on else STEEL, None if on else (70, 80, 112), 255 if on else 215)
            if on:
                self.slab(x - 26, r.y, 12, r.h, GOLD)
            ink = DARK if on else CREAM
            self.text(label, 40, x + 36, r.centery + 1, ink, "left", "title", not on)
            if note:
                self.text(note, 20, x + 180, r.centery, ink, "left", shadow=False)
            if i == 3:
                for d in (-1, 1):
                    cx = x + (318 if d < 0 else 356)
                    self.poly([(cx + 7 * d, r.centery), (cx - 5 * d, r.centery - 9), (cx - 5 * d, r.centery + 9)], ink)

        self.card(660, 300, 0, [("Mozgás", ["WASD"], ["jobb gomb"]), ("Célzás", ["egér"], []),
                                ("Lövés", ["bal gomb"], ["szóköz"]), ("Magbomba", ["középső gomb"], ["E"])])
        self.card(660, 488, 1, [("Mozgás", ["nyilak"], ["bal kar"]), ("Torony", [",", "."], ["jobb kar"]),
                                ("Lövés", ["Enter"], ["RB"]), ("Magbomba", ["jobb Shift"], ["LB"])])
        # rekord és gyorsgombok
        self.slab(800, 40, 300, 84, STEEL, GOLD, 225)
        self.text("REKORD", 18, 846, 60, GOLD, "left")
        self.text(f"{self.save['best']:06}", 50, 840, 94, CREAM, "left", "title")
        self.text("ELÉRT PÁLYA", 18, 1000, 60, GOLD, "left")
        self.text(f"{self.save['unlocked']:02}", 50, 996, 94, CREAM, "left", "title")
        self.footer(("nyilak", "választás"), ("Enter", "indítás"), ("T", "célzóvonal"),
                    ("M", "hang be" if self.audio.on else "hang ki"),
                    ("Z", "zene be" if self.audio.music_on else "zene ki"), ("F", "teljes képernyő"), ("P", "szünet"))

    def footer(self, *keys):
        """Gyorsgombok a képernyő alján."""
        self.fill(DARK, 0, SIZE[1] - 46, SIZE[0], 46)
        self.neon(0, SIZE[0], SIZE[1] - 48, MINT)
        x = 64
        for k, v in keys:
            x = self.keycap(k, x, SIZE[1] - 22, MINT)
            x += self.text(v, 20, x, SIZE[1] - 23, DIM, "left") + 24 if v else 0

    def card(self, x, y, slot, rows):
        """Irányítási kártya valódi billentyűrajzokkal."""
        active = self.cursor == 1 or (slot == 0 and self.cursor != 1)
        col = PLAYER[slot] if active else mix(PLAYER[slot], DARK, .55)
        self.slab(x, y, 420, 172, (22, 26, 42), col, 228, 30)
        self.icon("player", slot, x + 62, y + 54, 1.15)
        self.text(str(slot + 1), 58, x + 48, y + 122, col, face="title")
        for i, (name, keys, other) in enumerate(rows):
            yy = y + 28 + i * 39
            self.text(name, 20, x + 106, yy, DIM, "left")
            kx = x + 204
            for k in keys:
                kx = self.keycap(k, kx, yy, col)
            if other:
                kx += self.text("/", 20, kx, yy, DIM, "left") + 6
                for k in other:
                    kx = self.keycap(k, kx, yy, col)

    # ---- állapotok ---------------------------------------------------------------------
    def draw(self):
        self.hot = []
        self.begin_frame()
        if self.state == "menu":
            self.draw_menu()
            pygame.mouse.set_visible(True)
            return
        if self.state in ("browse", "connect", "lobby", "net"):
            self.draw_online()
            return
        self.draw_world()
        self.draw_bar()
        lv = self.level
        if self.state == "intro":
            self.panel(lv["name"], *([lv["hint"]] if lv["hint"] else []), col=MINT, tag=f"{self.index + 1}. PÁLYA")
        elif self.state == "won" and self.t >= self.opened:
            extra = ["Plusz egy élet!"] if self.bonus else []
            if self.index == len(LEVELS):
                extra.append("Az üvegház felszabadult! Innen a végtelen Vadon következik.")
            self.panel("Pálya teljesítve", *extra, col=GOLD, tag="GYŐZELEM")
        elif self.state == "lost":
            self.panel("Kilőttek", f"Maradék élet: {self.lives}. A kilőtt ellenfelek nem térnek vissza.",
                       col=RED, tag="TALÁLAT")
        elif self.state == "over":
            total = sum(self.score)
            kills = f"Kilőtt ellenfelek: {self.kills[0]}" if self.players == 1 else \
                f"Kilőtt ellenfelek: 1. játékos {self.kills[0]}, 2. játékos {self.kills[1]}"
            self.panel("Vége a játéknak", f"{total} pont", kills,
                       "Új rekord!" if self.record else f"Rekord: {self.save['best']} pont",
                       col=GOLD if self.record else RED, tag="ÚJ REKORD" if self.record else "VÉGE",
                       keys=[("R", "új játék", pygame.K_r), ("Enter", "menü", pygame.K_RETURN)])
        elif self.state == "pause":
            self.panel("Szünet", col=PLUM, tag="MEGÁLLÍTVA",
                       keys=[("Esc", "folytatás", pygame.K_ESCAPE), ("Q", "kilépés a menübe", pygame.K_q)])
        playing = self.state in ("play", "intro")
        pygame.mouse.set_visible(not playing)
        if playing:
            self.crosshair(PLAYER[0])

    def crosshair(self, col):
        x, y = self.mouse()
        self.disc(x, y, 13, INK, 5)
        self.disc(x, y, 12, col, 2)
        self.disc(x, y, 2, CREAM)

