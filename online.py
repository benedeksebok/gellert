"""Hálózati játék felülete: játszmakereső, váróterem és a meccs képernyői."""
import math

import pygame

from art import CREAM, GOLD, MINT, PLAYER, PLUM, mix
from net import GOAL, NAME_LEN, PORT, SEATS, Finder, Guest, Host, clean_name, parse_address
from ui import BAR, DARK, DIM, RED, SIZE, STEEL
from world import ROUND, Command

ONLINE = ("browse", "connect", "lobby", "net")
ADDRESS_LEN = 60


class Online:
    """A Game osztály hálózati fele. A játszmát a self.session vezeti, ez csak megjeleníti."""

    def init_online(self):
        self.session = self.finder = None
        self.pick, self.error, self.leaving = "host", "", False
        self.result_heard = None        # melyik kör eredményhangja szólt már

    # ---- állapotváltások --------------------------------------------------------
    def open_browse(self, error=""):
        self.close_online()
        self.state, self.error, self.pick = "browse", error, "host"
        try:
            self.finder = Finder()
        except OSError:
            self.finder = None
        pygame.key.start_text_input()

    def close_online(self):
        for s in (self.session, self.finder):
            if s:
                s.close()
        self.session = self.finder = None
        self.leaving = False

    def leave_net(self, error=""):
        """Vissza a keresőhöz; a háttérben újra a bemutató megy."""
        if self.state == "net":
            self.new_demo()
        self.open_browse(error)

    def host_game(self):
        self.store_names()
        try:
            session = Host(self.save["name"])
        except OSError:
            self.error = f"A(z) {PORT}-es port foglalt. Fut már egy játszma ezen a gépen?"
            return
        self.close_online()
        self.session, self.state = session, "lobby"

    def join_game(self, host, port):
        self.store_names()
        self.close_online()
        self.session, self.state = Guest(self.save["name"], host, port), "connect"

    def store_names(self):
        self.save["name"] = clean_name(self.save["name"])
        self.write_save()

    # ---- képkockánként -------------------------------------------------------------
    def update_online(self, dt):
        """Igaz, ha hálózati meccs látszik; hamis, ha a bemutatót kell léptetni."""
        if self.finder:
            self.finder.update()
            if isinstance(self.pick, tuple) and self.pick[1] not in self.finder.games:
                self.pick = "host"
        s = self.session
        if not s:
            return False
        s.update(self.net_command(), dt)
        if s.error:
            self.leave_net(s.error)
            return False
        if s.phase in ("connect", "lobby"):
            if self.state == "net":
                self.new_demo()
                self.leaving = False
            self.state = s.phase
            return False
        if s.world is not self.world:       # új kör
            self.world, self.state = s.world, "net"
            self.clear_effects()
            self.fire_edge = self.bomb_edge = False
        if s.phase == "end" and self.result_heard is not s.world:
            self.result_heard = s.world
            self.audio.play("win" if s.winner == s.slot else "lose")
        return True

    def net_command(self):
        s = self.session
        me = s.me if self.state == "net" else None
        if not me or s.phase != "play":
            self.fire_edge = self.bomb_edge = False
            return Command()
        if self.leaving or not pygame.key.get_focused():
            self.fire_edge = self.bomb_edge = False
            return Command(aim=me.aim)
        return self.commands(me)[0]

    # ---- bemenet ----------------------------------------------------------------------
    def picks(self):
        games = [("game", k) for k in self.finder.games][:6] if self.finder else []
        return ["name", "host", "address", "join", *games]

    def pick_rect(self, p):
        if isinstance(p, tuple):
            return pygame.Rect(620, 236 + (self.picks().index(p) - 4) * 66, 440, 54)
        return pygame.Rect(64, dict(name=236, host=306, address=436, join=506)[p], 440, 54)

    def online_event(self, e):
        if e.type == pygame.KEYDOWN:
            self.online_key(e)
        elif e.type == pygame.TEXTINPUT and self.state == "browse":
            self.type_text(e.text)
        elif e.type == pygame.MOUSEMOTION and self.state == "browse" and self.pick not in ("name", "address"):
            for p in self.picks():          # gépelés közben az egér ne vigye el a mezőt
                if p not in ("name", "address") and self.pick_rect(p).collidepoint(e.pos):
                    self.pick = p
        elif e.type == pygame.MOUSEBUTTONDOWN:
            if self.state == "net" and self.session.phase == "play" and not self.leaving:
                self.fire_edge |= e.button == 1
                self.bomb_edge |= e.button == 2
            elif e.button == 1:
                for r, code in self.hot:
                    if r.collidepoint(e.pos):
                        self.hold = True
                        self.online_key(pygame.event.Event(pygame.KEYDOWN, key=code, mod=0))
                        return
                if self.state == "browse":
                    for p in self.picks():
                        if self.pick_rect(p).collidepoint(e.pos):
                            self.pick = p
                            if p not in ("name", "address"):
                                self.activate()
                            return

    def type_text(self, text):
        key, limit = {"name": ("name", NAME_LEN), "address": ("address", ADDRESS_LEN)}.get(self.pick, (None, 0))
        if key:
            text = "".join(c for c in text if c.isprintable() and (key == "name" or not c.isspace()))
            self.save[key] = (self.save[key] + text)[:limit]

    def activate(self):
        self.error = ""
        if self.pick == "name":
            self.pick = "host"
        elif self.pick == "host":
            self.host_game()
        elif self.pick in ("address", "join"):
            try:
                self.join_game(*parse_address(self.save["address"]))
            except ValueError:
                self.error, self.pick = "Írj be egy IP-címet, például 192.168.1.20", "address"
        else:
            g = self.finder.games[self.pick[1]]
            if not g["same"]:
                self.error = "Ott a játék másik verziója fut."
            elif not g["open"]:
                self.error = "Ez a játszma megtelt vagy már elkezdődött."
            else:
                self.join_game(g["ip"], g["port"])

    def online_key(self, e):
        k, s = e.key, self.session
        enter = k in (pygame.K_RETURN, pygame.K_KP_ENTER)
        if self.state == "browse":
            typing = self.pick in ("name", "address")
            if k == pygame.K_ESCAPE:
                self.store_names()
                self.close_online()
                self.state = "menu"
            elif k in (pygame.K_UP, pygame.K_DOWN, pygame.K_TAB):
                p = self.picks()
                self.pick = p[(p.index(self.pick) + (-1 if k == pygame.K_UP else 1)) % len(p)]
            elif k in (pygame.K_LEFT, pygame.K_RIGHT) and not typing:
                games = self.picks()[4:]
                self.pick = games[0] if k == pygame.K_RIGHT and games else "host"
            elif enter:
                self.activate()
            elif k == pygame.K_BACKSPACE and typing:
                self.save[self.pick] = self.save[self.pick][:-1]
            elif k == pygame.K_v and typing and e.mod & (pygame.KMOD_CTRL | pygame.KMOD_META):
                try:
                    self.type_text(pygame.scrap.get_text())
                except pygame.error:
                    pass
            elif not typing:
                self.toggles(k)
        elif self.state == "connect":
            if k == pygame.K_ESCAPE:
                self.leave_net()
        elif self.state == "lobby":
            if k == pygame.K_ESCAPE:
                self.leave_net()
            elif enter and s.host:
                s.start()
            else:
                self.toggles(k)
        elif self.leaving:
            if k == pygame.K_q:
                self.leave_net()
            elif k == pygame.K_ESCAPE or enter:
                self.leaving = False
        elif k in (pygame.K_ESCAPE, pygame.K_p):
            self.leaving = True
        elif enter and s.phase == "over" and s.host:
            s.to_lobby()
        else:
            self.toggles(k)

    # ---- rajzolás -----------------------------------------------------------------------
    def draw_online(self):
        if self.state == "net":
            self.draw_match()
            return
        pygame.mouse.set_visible(True)
        s = self.screen
        self.draw_world()
        s.blit(self.veil, (0, 0))
        s.blit(self.veil, (0, 0))
        s.blit(self.scan, (0, 0))
        self.title("HÁLÓZATI JÁTÉK", 96, 64, 92, "left")
        self.neon(64, 620, 152, mix(GOLD, DARK, .45))
        if self.state == "browse":
            self.draw_browse()
        elif self.state == "lobby":
            self.draw_lobby()
        else:
            self.panel("Csatlakozás", "Várakozás a házigazdára…", col=MINT,
                       keys=[("Esc", "mégse", pygame.K_ESCAPE)])

    def field(self, p, label, value, hint=""):
        """Választható sor: gomb, vagy szövegmező, ha a value nem None."""
        r, on = self.pick_rect(p), self.pick == p
        if value is None:
            self.slab(r.x, r.y, r.w, r.h, MINT if on else STEEL, None if on else (70, 80, 112))
            self.text(label, 34, r.x + 36, r.centery + 1, DARK if on else CREAM, "left", "title", not on)
            return
        self.slab(r.x, r.y, r.w, r.h, (22, 26, 42), MINT if on else (70, 80, 112))
        self.text(label, 18, r.x + 36, r.centery, MINT if on else DIM, "left")
        x, f = r.x + 130, self.font(24, "body")[0]
        while value and f.size(value)[0] > r.right - x - 24:    # hosszú címnek a vége látsszon
            value = value[1:]
        w = self.text(value, 24, x, r.centery, CREAM, "left") if value else 0
        if not value and not on:
            self.text(hint, 20, x, r.centery, DIM, "left")
        if on and self.t % 1 < .55:
            self.screen.fill(CREAM, (x + w + 3, r.centery - 13, 2, 26))

    def draw_browse(self):
        self.text("ÚJ JÁTSZMA INDÍTÁSA", 18, 68, 210, GOLD, "left")
        self.field("name", "NEVED", self.save["name"], "Játékos")
        self.field("host", "ÚJ JÁTSZMA", None)
        self.text("CSATLAKOZÁS CÍM ALAPJÁN", 18, 68, 410, GOLD, "left")
        self.field("address", "IP-CÍM", self.save["address"], "192.168.1.20")
        self.field("join", "CSATLAKOZÁS", None)
        self.text("JÁTSZMÁK A HELYI HÁLÓZATON", 18, 624, 210, GOLD, "left")
        games = self.picks()[4:]
        for p in games:
            g, r, on = self.finder.games[p[1]], self.pick_rect(p), self.pick == p
            ok = g["open"] and g["same"]
            self.slab(r.x, r.y, r.w, r.h, MINT if on else STEEL, None if on else (70, 80, 112))
            ink = DARK if on else CREAM if ok else DIM
            self.text(g["name"], 24, r.x + 36, r.centery - 9, ink, "left", shadow=False)
            self.text(g["ip"], 16, r.x + 36, r.centery + 14, ink if on else DIM, "left", shadow=False)
            note = "más verzió" if not g["same"] else f"{g['players']}/{SEATS} játékos" if ok else "nem elérhető"
            self.text(note, 20, r.right - 24, r.centery, ink, "right", shadow=False)
        if not games:
            self.text("Keresés" + "." * (1 + int(self.t * 2) % 3), 24, 624, 262, CREAM, "left")
            self.text("Ha nem jelenik meg a játszma, írd be a házigazda IP-címét.", 20, 624, 296, DIM, "left")
        if self.error:
            self.text(self.error, 24, 68, 606, RED, "left")
        self.footer(("nyilak", "választás"), ("Enter", "indítás"), ("Esc", "vissza"))

    def draw_lobby(self):
        s = self.session
        self.text("JÁTÉKOSOK", 18, 68, 196, GOLD, "left")
        for i, name in enumerate(s.names):
            y, col = 218 + i * 78, PLAYER[i]
            self.slab(64, y, 440, 64, (22, 26, 42), col if name else STEEL, 235)
            self.icon("player", i, 122, y + 32, .9, name is not None)
            self.text(name or "üres hely", 26, 170, y + 32, CREAM if name else DIM, "left")
            tag = "te" if i == s.slot else "házigazda" if i == 0 else ""
            if tag and name:
                self.text(tag, 18, 474, y + 32, col, "right")
        x = 624
        if s.host:
            self.text("A TE CÍMED", 18, x, 196, GOLD, "left")
            self.text(s.address, 46, x, 240, CREAM, "left", "title")
            lines = ["A helyi hálózaton a többiek maguktól megtalálják", "a játszmát, vagy beírhatják ezt a címet.", "",
                     "Interneten a nyilvános IP-címedet add meg nekik,",
                     "és a routeren továbbítsd erre a gépre", f"a {s.port}-es TCP-portot."]
        else:
            self.text("VÁRAKOZÁS", 18, x, 196, GOLD, "left")
            lines = ["A játszmát a házigazda indítja el."]
        top = 290 if s.host else 232
        for i, line in enumerate(lines):
            self.text(line, 20, x, top + i * 28, DIM, "left")
        y = top + len(lines) * 28 + 26
        self.text("SZABÁLYOK", 18, x, y, GOLD, "left")
        for i, line in enumerate(("Mindenki mindenki ellen, egyetlen találat kiiktat.",
                                  "A kört az utolsó talpon maradó nyeri.",
                                  f"A győzelemhez {GOAL} kör kell.",
                                  f"{ROUND // 60} perc után a kör döntetlen.")):
            self.text(line, 20, x, y + 30 + i * 28, CREAM, "left")
        if s.notice:
            self.text(s.notice, 24, 68, 556, RED, "left")
        ready = sum(n is not None for n in s.names) > 1
        keys = [("Esc", "kilépés", pygame.K_ESCAPE)]
        if s.host and ready:
            keys.insert(0, ("Enter", "indítás", pygame.K_RETURN))
        elif s.host:
            self.text("Legalább két játékos kell az indításhoz.", 20, 68, 590, DIM, "left")
        self.draw_buttons(keys, SIZE[0] // 2, 642, MINT)

    def draw_net_bar(self):
        s = self.session
        self.bar_base()
        mid = BAR // 2 - 2
        left = max(0, math.ceil(ROUND - s.world.time))
        self.slab(-20, 0, 92, BAR - 4, MINT)
        self.text(f"{s.round:02}", 46, 40, mid, DARK, face="title", shadow=False)
        self.text(f"KÖR   {left // 60}:{left % 60:02}", 15, 102, mid - 14, RED if left <= 15 else MINT, "left")
        self.text(s.level["name"], 22, 98, mid + 9, CREAM, "left")
        tanks = s.world.players
        for k, p in enumerate(tanks):
            x, col = SIZE[0] - 224 * (len(tanks) - k), PLAYER[p.slot]
            self.slab(x, 0, 208, BAR - 4, STEEL if p.alive else DARK, col if p.alive else mix(col, DARK, .6))
            name = s.names[p.slot] or "kilépett"
            self.text(name, 17, x + 30, mid - 13, col if p.alive else DIM, "left")
            for i in range(GOAL):               # nyert körök
                c = (x + 32 + i * 14, mid + 12)
                pygame.draw.circle(self.screen, GOLD if i < s.wins[p.slot] else DARK, c, 5)
                pygame.draw.circle(self.screen, GOLD if i < s.wins[p.slot] else DIM, c, 5, 1)
            self.draw_ammo(p, x + 106, mid + 12)
        self.neon(0, SIZE[0], BAR - 4, MINT)

    def draw_match(self):
        s = self.session
        self.draw_world()
        self.draw_net_bar()
        col = PLAYER[s.slot]
        if self.leaving:
            self.panel("Kilépsz?", "A játszma közben is megy tovább.", col=PLUM, tag="MENÜ",
                       keys=[("Esc", "folytatás", pygame.K_ESCAPE), ("Q", "kilépés", pygame.K_q)])
        elif s.phase == "intro":
            for p in s.world.players:
                self.text("TE" if p.slot == s.slot else s.names[p.slot] or "", 24, p.x, p.y + BAR - 36, PLAYER[p.slot])
            self.panel(s.level["name"], "Maradj utolsóként talpon!", col=col, tag=f"{s.round}. KÖR")
        elif s.phase == "end" and s.phase_t > .9:
            if s.winner is None:
                self.panel("Döntetlen", "Ezt a kört senki nem nyerte.", col=CREAM, tag=f"{s.round}. KÖR")
            else:
                name = s.names[s.winner] or "Kilépett játékos"
                self.panel("Tiéd a kör" if s.winner == s.slot else f"{name} nyert",
                           f"Nyert körök: {s.wins[s.winner]} / {GOAL}", col=PLAYER[s.winner], tag=f"{s.round}. KÖR")
        elif s.phase == "over":
            rank = sorted((i for i in range(SEATS) if s.names[i]), key=lambda i: -s.wins[i])
            best = max(range(SEATS), key=lambda i: s.wins[i])
            keys = [("Enter", "váróterem", pygame.K_RETURN)] if s.host else []
            self.panel("Győztél!" if best == s.slot else f"{s.names[best] or 'Senki'} győzött",
                       *[f"{s.names[i]}: {s.wins[i]} kör" for i in rank],
                       *([] if s.host else ["Várakozás a házigazdára…"]),
                       col=PLAYER[best], tag="VÉGE", keys=keys + [("Esc", "kilépés", pygame.K_ESCAPE)])
        aiming = s.phase in ("intro", "play") and not self.leaving
        pygame.mouse.set_visible(not aiming)
        if aiming:
            self.crosshair(col)
