"""Controllers: which one drives which tank, and how their buttons work in the menus."""
import math

import pygame
from pygame._sdl2 import controller

from online import BOARDS, ONLINE

STICK, TRIGGER = .25, .4        # how far a stick or a trigger must move to count
A, B, X, Y = (getattr(pygame, "CONTROLLER_BUTTON_" + n) for n in "ABXY")
START = pygame.CONTROLLER_BUTTON_START
NAMES = {A: "A", B: "B", Y: "Y", START: "Menu"}
ENTER, ESC = pygame.K_RETURN, pygame.K_ESCAPE
COMMON = {X: pygame.K_t, pygame.CONTROLLER_BUTTON_BACK: pygame.K_f,       # aim line, full screen
          pygame.CONTROLLER_BUTTON_LEFTSHOULDER: pygame.K_m, pygame.CONTROLLER_BUTTON_RIGHTSHOULDER: pygame.K_z,
          pygame.CONTROLLER_BUTTON_DPAD_UP: pygame.K_UP, pygame.CONTROLLER_BUTTON_DPAD_DOWN: pygame.K_DOWN,
          pygame.CONTROLLER_BUTTON_DPAD_LEFT: pygame.K_LEFT, pygame.CONTROLLER_BUTTON_DPAD_RIGHT: pygame.K_RIGHT}
TILT = {(pygame.CONTROLLER_AXIS_LEFTX, -1): pygame.K_LEFT, (pygame.CONTROLLER_AXIS_LEFTX, 1): pygame.K_RIGHT,
        (pygame.CONTROLLER_AXIS_LEFTY, -1): pygame.K_UP, (pygame.CONTROLLER_AXIS_LEFTY, 1): pygame.K_DOWN}
PAUSED = {A: ESC, B: ESC, START: ESC, Y: pygame.K_q}
SKIP = {A: ENTER, START: ENTER}
KEYS = dict(menu=SKIP, intro=SKIP, won=SKIP, lost=SKIP, play={START: ESC}, pause=PAUSED,
            over={A: pygame.K_r, B: ENTER, START: ENTER},
            browse={A: ENTER, B: ESC, START: ENTER}, connect={B: ESC}, lobby={A: ENTER, B: ESC, START: ENTER})

TYPING = {A: ENTER, X: pygame.K_BACKSPACE, B: ESC, START: ESC}
STEPPED = ("menu", "browse", "lobby")        # states where the left stick and held directions step through choices
STEPS = {pygame.K_LEFT: (-1, 0), pygame.K_RIGHT: (1, 0), pygame.K_UP: (0, -1), pygame.K_DOWN: (0, 1)}


class Pads:
    """The controller half of the Game class. In the menus every button stands for a key."""

    def init_pads(self):
        controller.init()
        self.pads = {}                  # instance id: controller, in the order they were connected
        self.seats = [None, None]       # two players: the instance id of each player's controller
        self.pad_aim = None             # where a controller points the first tank; None: the mouse aims
        self.pad_used = False           # was a controller the last device used?
        self.tilted, self.bombing = {}, set()
        self.held = None                # direction held down in a menu: [source, key, seconds until it repeats]
        self.board = None               # selected column and row of the on-screen keyboard, if it is open

    # ---- who drives what --------------------------------------------------------
    def seat_pads(self):
        """At the start of a run: a lone controller goes to player 2, because player 1 has the mouse."""
        ids = list(self.pads)
        self.seats = ids[:2] if len(ids) > 1 else [None, *ids] if ids else [None, None]

    def drivers(self, slot, online=False):
        """Controllers of a local tank. Alone or on the network every controller drives the only one."""
        if online or self.players == 1:
            return list(self.pads.values()) if slot == 0 else []
        return [self.pads[self.seats[slot]]] if self.seats[slot] in self.pads else []

    def pad_command(self, pad, slot, c):
        """Adds the state of the controller to the command of a tank."""
        axis = lambda i: max(-1.0, pad.get_axis(i) / 32767)
        x, y = axis(pygame.CONTROLLER_AXIS_LEFTX), axis(pygame.CONTROLLER_AXIS_LEFTY)
        if math.hypot(x, y) > STICK:
            c.mx, c.my = x, y
        x, y = axis(pygame.CONTROLLER_AXIS_RIGHTX), axis(pygame.CONTROLLER_AXIS_RIGHTY)
        if math.hypot(x, y) > STICK:
            c.aim = math.atan2(y, x)
            if slot:
                self.p2_aim = c.aim
            else:
                self.pad_aim = c.aim
        c.fire = c.fire or axis(pygame.CONTROLLER_AXIS_TRIGGERRIGHT) > TRIGGER
        if axis(pygame.CONTROLLER_AXIS_TRIGGERLEFT) <= TRIGGER:
            self.bombing.discard(pad)
        elif pad not in self.bombing:   # one pull, one bomb
            self.bombing.add(pad)
            c.bomb = True

    # ---- input ------------------------------------------------------------------
    def pad_event(self, e):
        """Handles controller events. Returns the key that the event stands for, if any."""
        if e.type == pygame.CONTROLLERDEVICEADDED:
            try:
                pad = controller.Controller(e.device_index)
                i = pad.as_joystick().get_instance_id()
            except pygame.error:        # already unplugged
                return None
            self.pads[i] = pad
            if i not in self.seats and None in self.seats:
                self.seats[1 if self.seats[1] is None else 0] = i
        elif e.type == pygame.CONTROLLERDEVICEREMOVED:
            self.held = None
            self.bombing.discard(self.pads.pop(e.instance_id, None))
            self.seats = [None if i == e.instance_id else i for i in self.seats]
            self.tilted = {k: v for k, v in self.tilted.items() if k[0] != e.instance_id}
            if self.state == "play":
                self.state = "pause"
        elif e.type == pygame.CONTROLLERBUTTONDOWN:
            self.pad_used = True
            k = {**COMMON, **self.pad_keys()}.get(e.button)
            if k in STEPS:
                self.held = [e.button, k, .4]
            return k
        elif e.type == pygame.CONTROLLERBUTTONUP:
            self.release(e.button)
        elif e.type == pygame.CONTROLLERAXISMOTION:
            v = e.value / 32767
            self.pad_used = self.pad_used or abs(v) > .5
            old = self.tilted.get((e.instance_id, e.axis), 0)
            new = (v > 0) - (v < 0) if abs(v) > .6 else 0 if abs(v) < .3 else old
            self.tilted[e.instance_id, e.axis] = new
            if new != old:
                self.release(("axis", e.axis))
                k = TILT.get((e.axis, new))
                if k and self.state in STEPPED:          # the left stick steps through the menus
                    self.held = [("axis", e.axis), k, .4]
                    return k
        elif e.type == pygame.KEYDOWN:
            self.pad_used, self.board = False, None
        elif e.type == pygame.MOUSEBUTTONDOWN or e.type == pygame.MOUSEMOTION and sum(map(abs, e.rel)) > 2:
            self.pad_used, self.pad_aim = False, None       # the mouse takes over; a tiny nudge does not count
            if e.type == pygame.MOUSEBUTTONDOWN:
                self.board = None
        return None

    def release(self, source):
        if self.held and self.held[0] == source:
            self.held = None

    def repeat_pads(self, dt):
        """A direction held down in a menu repeats, like on a keyboard."""
        if self.held and self.state in STEPPED:
            self.held[2] -= dt
            if self.held[2] <= 0:
                self.held[2] = .1
                self.pad_key(self.held[1])

    def pad_key(self, k):
        """Carries out the key that a button stands for. False: quit the game."""
        if self.toggles(k):
            return True
        if self.state not in ONLINE:
            return self.key(k)
        if self.state == "browse" and self.board:
            self.board_key(k)
        elif self.state == "browse" and k == ENTER and self.pick in BOARDS:
            self.board = [0, 0]
        else:
            self.online_key(pygame.event.Event(pygame.KEYDOWN, key=k, mod=0))
        return True

    def board_key(self, k):
        rows, (x, y) = BOARDS[self.pick], self.board
        if k in STEPS:
            self.board = [(x + STEPS[k][0]) % len(rows[0]), (y + STEPS[k][1]) % len(rows)]
        elif k == ENTER:
            self.type_text(rows[y][x])
        elif k == pygame.K_BACKSPACE:
            self.save[self.pick] = self.save[self.pick][:-1]
        elif k == ESC:                  # done: on to the button below the field
            self.board, self.pick = None, "host" if self.pick == "name" else "join"

    def pad_keys(self):
        """What the buttons stand for in the current state."""
        if self.state == "browse" and self.board:
            return TYPING
        if self.state != "net":
            return KEYS.get(self.state, {})
        if self.leaving:
            return PAUSED
        return {START: ESC, A: ENTER} if self.session.phase == "over" else {START: ESC}

    def key_label(self, code, label):
        """The label of an on-screen button: the controller's own button if that was used last."""
        return next((NAMES[b] for b, k in self.pad_keys().items() if k == code), label) if self.pad_used else label
