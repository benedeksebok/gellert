"""Hálózati játék: kapcsolat, helyi játszmakereső, valamint a házigazda és a vendég oldala.

A szimuláció csak a házigazdánál fut. A vendégek a parancsaikat küldik, és a pálya állapotát kapják vissza.
Az üzenetek soronként egy-egy JSON objektumok TCP-n. A keresés UDP-szórással megy ugyanazon a porton.
Nem függ a pygame-től, így ablak nélkül is tesztelhető.
"""
import json
import math
import os
import random
import socket
import threading
import time

from levels import ARENAS, H, W
from world import TAU, T, Bomb, Command, Duel, Shell

PORT = 45454
VERSION = 1
SEATS = 4
GOAL = 5                    # ennyi nyert kör kell a győzelemhez
NAME_LEN = 12
INTRO, PAUSE = 2.5, 3.5     # a kör előtti és utáni szünet (másodperc)
TIMEOUT = 10.0              # ennyi csend után szakadtnak számít a kapcsolat
QUERY = b"GELLERT?"
BAD = (TypeError, ValueError, KeyError, IndexError, AttributeError, OverflowError)


def clean_name(s, default="Játékos"):
    s = "".join(c for c in str(s)[:100] if c.isprintable()).strip()[:NAME_LEN].strip()
    return s or default


def own_ip():
    """A gép helyi címe. A connect itt nem küld csomagot, csak útvonalat választ."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def parse_address(s):
    """'cím' vagy 'cím:port' -> (cím, port); ValueError, ha hibás."""
    host, _, port = s.strip().partition(":")
    port = int(port) if port else PORT
    if not host or not 0 < port < 65536:
        raise ValueError(s)
    return host, port


def number(v, low=-1e5, high=1e5):
    v = float(v)
    if not math.isfinite(v):
        raise ValueError(v)
    return min(max(v, low), high)


def pack(msg):
    return json.dumps(msg, separators=(",", ":")).encode() + b"\n"


class Link:
    """Nem blokkoló, soronként JSON-t szállító TCP-kapcsolat."""
    def __init__(self, sock, limit):
        sock.setblocking(False)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.sock, self.limit = sock, limit     # limit: a leghosszabb elfogadott sor
        self.inb, self.out = b"", bytearray()
        self.alive, self.born, self.heard = True, time.monotonic(), time.monotonic()

    def close(self):
        self.alive = False
        self.sock.close()

    def send(self, data):
        if self.alive:
            self.out += data if isinstance(data, bytes) else pack(data)
            self.flush()
            if len(self.out) > 1 << 20:         # a túloldal már nem olvas
                self.close()

    def flush(self):
        try:
            while self.out:
                del self.out[:self.sock.send(self.out)]
        except (BlockingIOError, InterruptedError):
            pass
        except OSError:
            self.close()

    def poll(self):
        """A beérkezett üzenetek; hiba vagy bontás után alive hamis."""
        if not self.alive:
            return []
        self.flush()
        ended = not self.alive
        for _ in range(32):
            if ended:
                break
            try:
                data = self.sock.recv(65536)
            except (BlockingIOError, InterruptedError):
                break
            except OSError:
                data = b""
            if data:
                self.inb += data
                self.heard = time.monotonic()
            else:
                ended = True
        *lines, self.inb = self.inb.split(b"\n")
        out = []
        try:
            for line in lines:
                msg = json.loads(line) if len(line) <= self.limit else None
                if not isinstance(msg, dict):
                    raise ValueError("hibás üzenet")
                out.append(msg)
        except (ValueError, RecursionError):
            ended = True
        if ended or len(self.inb) > self.limit or time.monotonic() - self.heard > TIMEOUT:
            self.close()
        return out


class Finder:
    """A helyi hálózaton futó játszmák keresése."""
    def __init__(self, port=PORT):
        self.port, self.games, self.next = port, {}, 0.0
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        self.sock.setblocking(False)

    def update(self):
        now = time.monotonic()
        if now >= self.next:
            self.next = now + 1
            for ip in {"255.255.255.255", own_ip().rpartition(".")[0] + ".255", "127.0.0.1"}:
                try:
                    self.sock.sendto(QUERY, (ip, self.port))
                except OSError:         # nincs hálózat vagy engedély: a többi cím még működhet
                    pass
        for _ in range(64):
            try:
                data, (ip, _) = self.sock.recvfrom(2048)
            except BlockingIOError:
                break
            except OSError:             # Windowson így jelentkezik, ha egy címen nem figyel senki
                continue
            try:
                m = json.loads(data)
                key = str(m["id"])[:32]
                old = self.games.get(key)
                if old and old["ip"] != "127.0.0.1" and ip == "127.0.0.1":
                    ip = old["ip"]      # ugyanaz a gép két címen is válaszolt
                game = dict(ip=ip, port=int(number(m["port"], 1, 65535)), name=clean_name(m["name"]),
                            players=int(number(m["players"], 0, SEATS)), open=bool(m["open"]),
                            same=m["v"] == VERSION, seen=now)
            except (*BAD, RecursionError):
                continue
            if old or len(self.games) < 50:
                self.games[key] = game
        self.games = {k: g for k, g in self.games.items() if now - g["seen"] < 3.5}

    def close(self):
        self.sock.close()


class Session:
    """A felület ezt látja, akár házigazda, akár vendég a játékos.

    phase: connect | lobby | intro | play | end | over
    """
    host = False

    def __init__(self, name):
        self.name, self.slot = clean_name(name), 0
        self.names, self.wins = [None] * SEATS, [0] * SEATS
        self.phase, self.phase_t = "connect", 0.0
        self.round, self.winner, self.world, self.level = 0, None, None, None
        self.error = None           # ha nem None, a kapcsolatnak vége
        self.notice = ""

    def enter(self, phase):
        self.phase, self.phase_t = phase, 0.0

    def begin(self, n, arena, spawns):
        self.round, self.winner, self.level = n, None, ARENAS[arena]
        self.world = Duel(self.level, spawns)
        self.enter("intro")

    @property
    def me(self):
        return self.world.tank_of(self.slot) if self.world else None


class Host(Session):
    host = True

    def __init__(self, name, port=PORT):
        """OSError, ha a port foglalt."""
        super().__init__(name)
        self.names[0] = self.name
        self.links, self.pending = {}, []       # hely -> kapcsolat; még be nem mutatkozott kapcsolatok
        self.inputs, self.held, self.tick, self.beat = {}, {}, 0, 0.0
        self.order = []
        self.id = f"{random.SystemRandom().getrandbits(64):x}"
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.udp = None
        try:
            if os.name != "nt":
                self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server.bind(("", port))
            self.server.listen(8)
            self.server.setblocking(False)
        except OSError:
            self.server.close()
            raise
        self.port = self.server.getsockname()[1]
        try:                                    # enélkül is játszható, csak a kereső nem látja
            self.udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.udp.setblocking(False)
            self.udp.bind(("", self.port))
        except OSError:
            self.udp.close()
            self.udp = None
        self.address = own_ip()
        self.enter("lobby")

    @property
    def seated(self):
        return [i for i, n in enumerate(self.names) if n is not None]

    def broadcast(self, msg):
        data = pack(msg)
        for link in self.links.values():
            link.send(data)

    def close(self):
        for link in [*self.links.values(), *self.pending]:
            link.close()
        self.server.close()
        if self.udp:
            self.udp.close()

    # ---- kapcsolatok ----------------------------------------------------------
    def answer_queries(self):
        for _ in range(32 if self.udp else 0):
            try:
                data, addr = self.udp.recvfrom(64)
                if data == QUERY:
                    self.udp.sendto(pack(dict(id=self.id, v=VERSION, name=self.name, port=self.port,
                                              players=len(self.seated), open=self.can_join())), addr)
            except BlockingIOError:
                break
            except OSError:
                continue

    def can_join(self):
        return self.phase == "lobby" and None in self.names

    def accept(self):
        for _ in range(8):
            try:
                sock, _ = self.server.accept()
            except OSError:
                break
            if len(self.pending) >= 8:
                sock.close()
                continue
            try:
                self.pending.append(Link(sock, 4096))
            except OSError:
                sock.close()
        for link in self.pending[:]:
            msgs = link.poll()
            if msgs and link.alive:
                self.pending.remove(link)
                self.greet(link, msgs[0])
            elif not link.alive or time.monotonic() - link.born > 5:
                link.close()
                self.pending.remove(link)

    def greet(self, link, msg):
        why = None
        if msg.get("t") != "hello" or msg.get("v") != VERSION:
            why = "A két játék verziója eltér."
        elif self.phase != "lobby":
            why = "A játszma már elkezdődött."
        elif None not in self.names:
            why = "A játszma megtelt."
        if why:
            link.send(dict(t="no", why=why))
            link.close()
            return
        slot = self.names.index(None)
        name, n = clean_name(msg.get("name", "")), 2
        base = name
        while name in self.names:               # két egyforma név ne legyen
            name, n = f"{base[:NAME_LEN - 2]} {n}", n + 1
        self.names[slot], self.links[slot] = name, link
        self.notice = ""
        link.send(dict(t="hi", slot=slot))
        self.broadcast(dict(t="lobby", names=self.names, why=""))

    def read_inputs(self):
        for slot, link in list(self.links.items()):
            try:
                for m in link.poll():
                    if m.get("t") == "i":
                        mx, my, aim, fire, bomb = m["c"]
                        old = self.inputs.get(slot)
                        c = Command(number(mx, -1, 1), number(my, -1, 1), number(aim) % TAU, bool(fire), bool(bomb))
                        if old:                 # két képkocka közti rövid kattintás se vesszen el
                            c.fire, c.bomb = c.fire or old.fire, c.bomb or old.bomb
                        self.inputs[slot] = c
                        self.held[slot] = (bool(fire), bool(bomb))
            except BAD:
                link.close()
            if not link.alive:
                self.drop(slot)

    def drop(self, slot):
        gone = self.names[slot]
        self.links.pop(slot).close()
        self.names[slot], self.wins[slot] = None, 0
        self.inputs.pop(slot, None)
        tank = self.world.tank_of(slot) if self.phase in ("intro", "play") else None
        if tank:
            self.world.hurt(tank, None, False, 99)
        if self.phase != "lobby" and len(self.seated) < 2:
            self.to_lobby(f"{gone} kilépett, nincs elég játékos.")
        else:
            self.notice = f"{gone} kilépett."
            self.broadcast(dict(t="names", names=self.names, wins=self.wins, why=self.notice))

    # ---- játszma ----------------------------------------------------------------
    def to_lobby(self, why=""):
        self.notice = why
        self.enter("lobby")
        self.broadcast(dict(t="lobby", names=self.names, why=why))

    def start(self):
        if self.phase == "lobby" and len(self.seated) > 1:
            self.wins, self.round, self.notice = [0] * SEATS, 0, ""
            self.next_round()

    def next_round(self):
        if not self.order:
            self.order = random.sample(range(len(ARENAS)), len(ARENAS))
        arena, n = self.order.pop(), self.round + 1
        spawns = [(slot, (k + 2 * n) % 4) for k, slot in enumerate(self.seated)]
        self.begin(n, arena, spawns)
        self.inputs, self.held, self.tick = {}, {}, 0
        self.broadcast(dict(t="round", n=n, arena=arena, spawns=spawns, names=self.names, wins=self.wins))

    def update(self, cmd, dt):
        self.phase_t += dt
        self.answer_queries()
        self.accept()
        self.read_inputs()
        self.beat += dt
        if self.beat >= 1:
            self.beat = 0.0
            self.broadcast(dict(t="ping"))
        if self.phase == "intro" and self.phase_t >= INTRO:
            self.enter("play")
            self.broadcast(dict(t="go"))
        elif self.phase == "play":
            self.play(cmd, dt)
        elif self.phase == "end" and self.phase_t >= PAUSE:
            if max(self.wins) >= GOAL:
                self.enter("over")
                self.broadcast(dict(t="over"))
            else:
                self.next_round()

    def play(self, cmd, dt):
        w = self.world
        cmds = [self.inputs.get(i) or Command() for i in range(SEATS)]
        cmds[self.slot] = cmd
        w.step(cmds, dt)
        for slot, c in self.inputs.items():     # a lenyomva tartott gomb marad, az egyszeri kattintás elfogyott
            c.fire, c.bomb = self.held[slot]
        if w.events:
            self.broadcast(dict(t="e", e=[[n, round(x, 1), round(y, 1), d.slot if n == "death" else d]
                                          for n, x, y, d in w.events]))
        self.tick += 1
        over = w.status != "play"
        if over or self.tick % 2:
            data = pack(self.snapshot())
            for link in self.links.values():
                if len(link.out) < 8192:        # lassú vonalon inkább kihagyunk pár képet
                    link.send(data)
        if over:
            self.winner = w.winner
            if self.winner is not None:
                self.wins[self.winner] += 1
            self.enter("end")
            self.broadcast(dict(t="end", winner=self.winner, wins=self.wins))

    def snapshot(self):
        r, w = lambda v: round(v, 1), self.world
        return dict(t="s", time=round(w.time, 2),
                    p=[[p.slot, r(p.x), r(p.y), round(p.hull % TAU, 3), round(p.aim % TAU, 3), r(p.vx), r(p.vy),
                        int(p.alive), round(p.recoil, 2)] for p in w.players],
                    s=[[r(s.x), r(s.y), r(s.vx), r(s.vy), int(s.charged), s.owner.slot, round(s.age, 3)]
                       for s in w.shells],
                    b=[[r(b.x), r(b.y), b.owner.slot, round(b.age, 2)] for b in w.bombs])


class Guest(Session):
    def __init__(self, name, host, port=PORT):
        super().__init__(name)
        self.link, self.closed, self.beat, self.stale = None, False, 0.0, 0.0
        self.result = []            # a háttérszál ide teszi a kapcsolatot vagy a hibát
        threading.Thread(target=self.connect, args=(host, port), daemon=True).start()

    def connect(self, host, port):
        try:
            sock = socket.create_connection((host, port), timeout=6)
        except (OSError, UnicodeError) as e:
            self.result.append(e)
            return
        self.result.append(sock)
        if self.closed:             # közben meggondolta magát
            sock.close()

    def close(self):
        self.closed = True
        if self.link:
            self.link.close()
        elif self.result and isinstance(self.result[0], socket.socket):
            self.result[0].close()

    def update(self, cmd, dt):
        self.phase_t += dt
        if not self.link:
            if not self.result:
                return
            try:
                if isinstance(self.result[0], Exception):
                    raise OSError
                self.link = Link(self.result[0], 1 << 18)
            except OSError:
                self.error = "Nem sikerült csatlakozni. Ellenőrizd a címet és a tűzfalat."
                return
            self.link.send(dict(t="hello", v=VERSION, name=self.name))
        self.fresh = False
        try:
            for m in self.link.poll():
                self.apply(m)
        except BAD:
            self.link.close()
        if not self.link.alive:
            self.error = self.error or "Megszakadt a kapcsolat a házigazdával."
            return
        if self.phase == "play":
            if not self.fresh:
                self.coast(dt)
            me = self.me
            if me and me.alive:
                me.aim = cmd.aim if cmd.aim is not None else me.aim     # a saját torony azonnal fordul
                self.link.send(dict(t="i", c=[round(cmd.mx, 3), round(cmd.my, 3), round(me.aim, 3),
                                              int(bool(cmd.fire)), int(bool(cmd.bomb))]))
        self.beat += dt
        if self.beat >= 1:
            self.beat = 0.0
            self.link.send(dict(t="ping"))

    def roster(self, m):
        names = [None if n is None else clean_name(n) for n in m["names"]]
        if len(names) != SEATS:
            raise ValueError("hibás névsor")
        self.names = names
        self.notice = str(m.get("why", ""))[:80]
        if "wins" in m:
            self.score(m)

    def score(self, m):
        wins = [int(number(v, 0, GOAL)) for v in m["wins"]]
        if len(wins) != SEATS:
            raise ValueError("hibás állás")
        self.wins = wins

    def apply(self, m):
        t = m.get("t")
        if t == "hi":
            self.slot = range(SEATS)[m["slot"]]
        elif t == "no":
            self.error = str(m["why"])[:80]
        elif t == "lobby":
            self.roster(m)
            self.enter("lobby")
        elif t == "names":
            self.roster(m)
        elif t == "round":
            self.roster(m)
            self.begin(int(m["n"]), range(len(ARENAS))[m["arena"]],
                       [(range(SEATS)[s], range(4)[c]) for s, c in m["spawns"]])
        elif t == "go":
            self.enter("play")
        elif t == "over":
            self.enter("over")
        elif t == "end":
            self.winner = None if m["winner"] is None else range(SEATS)[m["winner"]]
            self.score(m)
            self.enter("end")
        elif t == "e":
            self.events(m["e"])
        elif t == "s":
            self.snapshot(m)

    def events(self, items):
        w = self.world
        for name, x, y, data in items:
            x, y = number(x), number(y)
            if name == "death":
                data = w.tank_of(data)
                data.alive = False
            elif name == "crate":
                if w.tile(x, y) == "+":
                    w.break_crate(int(x // T), int(y // T))
                continue                        # a break_crate már felvette az eseményt
            elif name in ("bounce", "fizzle") and data is not None:
                data = (range(W)[data[0]], range(H)[data[1]])
            w.events.append((str(name), x, y, data))

    def snapshot(self, m):
        w = self.world
        w.time = number(m["time"])
        for slot, *v in m["p"]:
            p = w.tank_of(slot)
            p.x, p.y, p.hull, p.aim, p.vx, p.vy, alive, p.recoil = map(number, v)
            p.alive = bool(alive)
        w.shells = []
        for x, y, vx, vy, charged, slot, age in m["s"]:
            s = Shell(number(x), number(y), number(vx) or .01, number(vy) or .01, 0, w.players[0])
            s.owner, s.charged, s.age = w.tank_of(slot) or s.owner, bool(charged), number(age)
            w.shells.append(s)
        w.bombs = [Bomb(number(x), number(y), w.tank_of(slot) or w.players[0], number(age))
                   for x, y, slot, age in m["b"]]
        self.fresh, self.stale = True, 0.0

    def coast(self, dt):
        """Két állapot között mindenki halad tovább a legutóbbi sebességével."""
        self.stale += dt
        if self.stale > .15:        # elakadt a vonal: inkább álljon a kép, mint hogy kitaláljuk
            return
        w = self.world
        w.time += dt
        for p in w.tanks:
            x, y = p.x + p.vx * dt, p.y + p.vy * dt
            if not w.wall(x, y):
                p.x, p.y = x, y
            p.recoil = max(0, p.recoil - dt * 6)
        for s in w.shells:
            s.x, s.y, s.vx, s.vy, _ = w.advance(s.x, s.y, s.vx, s.vy, dt)
            s.age += dt
        for b in w.bombs:
            b.age += dt
