"""Controller tests with SDL's virtual controllers, without a window on the screen."""
import ctypes
import math
import os
import unittest
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["SDL_JOYSTICK_HIDAPI"] = os.environ["SDL_XINPUT_ENABLED"] = "0"      # leave the real ones alone
os.environ["SDL_JOYSTICK_RAWINPUT"] = os.environ["SDL_DIRECTINPUT_ENABLED"] = "0"
os.environ["SDL_JOYSTICK_WGI"] = "0"

import pygame

import main
from pads import A, B, START, X, Y

DLL = Path(pygame.__file__).with_name("SDL2.dll")
LX, LY, RX, RY, LT, RT = range(6)


@unittest.skipUnless(DLL.exists(), "needs the SDL2.dll of pygame")
class Controllers(unittest.TestCase):
    def setUp(self):
        self.sdl = ctypes.CDLL(str(DLL))
        self.sdl.SDL_JoystickOpen.restype = ctypes.c_void_p
        self.game = main.Game()
        self.game.write_save = lambda: None
        self.game.pad_aim = None
        self.pump()
        self.game.pads.clear()          # in case a real one got through
        self.game.seats = [None, None]
        self.count = 0

    def tearDown(self):
        self.game.close_online()
        pygame.quit()

    def pump(self):
        return all([self.game.event(e) for e in pygame.event.get()])

    def plug(self):
        i = self.sdl.SDL_JoystickAttachVirtual(1, 6, 15, 0)
        self.assertGreaterEqual(i, 0)
        joy = ctypes.c_void_p(self.sdl.SDL_JoystickOpen(i))
        for t in (LT, RT):
            self.sdl.SDL_JoystickSetVirtualAxis(joy, t, ctypes.c_int16(-32768))
        self.count += 1
        self.pump()
        self.assertEqual(len(self.game.pads), self.count)
        return joy, i

    def axis(self, pad, axis, v):
        self.sdl.SDL_JoystickSetVirtualAxis(pad[0], axis, ctypes.c_int16(round(v * 32767)))
        self.pump()

    def press(self, pad, button):
        for down in (1, 0):
            self.sdl.SDL_JoystickSetVirtualButton(pad[0], button, ctypes.c_uint8(down))
            alive = self.pump()
        return alive

    def begin(self, players):
        self.game.new_run(players)
        self.game.advance()
        self.assertEqual(self.game.state, "play")

    def test_triggers_and_sticks_of_two_players(self):
        pads = self.plug(), self.plug()
        self.begin(2)
        self.assertFalse(any(c.fire or c.bomb or c.mx or c.my for c in self.game.commands()))
        for me in (0, 1):
            self.axis(pads[me], RT, 1)
            c = self.game.commands()
            self.assertEqual((bool(c[me].fire), bool(c[1 - me].fire), bool(c[me].bomb)), (True, False, False))
            self.axis(pads[me], RT, -1)
            self.axis(pads[me], LT, 1)
            c = self.game.commands()
            self.assertEqual((bool(c[me].bomb), bool(c[1 - me].bomb), bool(c[me].fire)), (True, False, False))
            self.assertFalse(self.game.commands()[me].bomb)     # one pull, one bomb
            self.axis(pads[me], LT, -1)
            self.axis(pads[me], LX, -1)
            self.axis(pads[me], RY, 1)
            c = self.game.commands()
            self.assertAlmostEqual(c[me].mx, -1, 2)
            self.assertFalse(c[1 - me].mx)
            self.assertAlmostEqual(c[me].aim, math.pi / 2, 2)
            self.axis(pads[me], LX, 0)
            self.axis(pads[me], RY, 0)
            self.assertAlmostEqual(self.game.commands()[me].aim, math.pi / 2, 2)    # the turret stays put

    def test_lone_controller(self):
        pad = self.plug()
        self.axis(pad, RT, 1)
        self.begin(1)
        self.assertTrue(self.game.commands()[0].fire)
        self.begin(2)
        self.assertEqual([bool(c.fire) for c in self.game.commands()], [False, True])
        me = self.game.world.players[0]
        self.assertTrue(self.game.commands(me)[0].fire)         # network game: always the own tank

    def test_menu_button_and_menus(self):
        pad, g = self.plug(), self.game
        g.cursor = 0
        self.axis(pad, LY, 1)
        self.axis(pad, LY, .9)
        self.assertEqual(g.cursor, 1)
        self.axis(pad, LY, 0)
        self.assertTrue(self.press(pad, A))
        self.assertEqual((g.state, g.players), ("intro", 2))
        self.press(pad, A)
        for state in ("pause", "play", "pause"):
            self.press(pad, START)
            self.assertEqual(g.state, state)
        g.draw()                        # the panel shows the controller's buttons
        self.assertEqual(g.key_label(pygame.K_q, "Q"), "Y")
        self.press(pad, Y)
        self.assertEqual(g.state, "menu")
        self.assertTrue(self.press(pad, B))         # must not quit the game
        g.draw()

    def test_x_toggles_the_aim_line(self):
        pad, g = self.plug(), self.game
        self.begin(1)
        for shown in (False, True):
            self.press(pad, X)
            self.assertEqual((g.guide, g.state), (shown, "play"))

    def test_shoulder_and_view_buttons(self):
        pad, g, seen = self.plug(), self.game, []
        toggles, g.toggles = g.toggles, lambda k: seen.append(k) or toggles(k)
        self.begin(1)
        on, music = g.audio.on, g.audio.music_on
        self.press(pad, pygame.CONTROLLER_BUTTON_LEFTSHOULDER)
        self.press(pad, pygame.CONTROLLER_BUTTON_RIGHTSHOULDER)
        self.press(pad, pygame.CONTROLLER_BUTTON_BACK)
        self.assertEqual(seen, [pygame.K_m, pygame.K_z, pygame.K_f])
        self.assertEqual((g.audio.on, g.audio.music_on, g.state), (not on, not music, "play"))

    def test_on_screen_keyboard(self):
        pad, g = self.plug(), self.game
        g.save.update(name="", address="")
        g.open_browse()
        g.pick = "address"
        self.press(pad, A)
        self.press(pad, A)                                              # 0
        self.press(pad, pygame.CONTROLLER_BUTTON_DPAD_RIGHT)
        self.press(pad, A)                                              # 1
        g.draw()
        self.press(pad, X)
        self.assertEqual(g.save["address"], "0")
        self.press(pad, B)
        self.assertEqual((g.state, g.pick, g.board), ("browse", "join", None))
        g.pick = "name"
        self.press(pad, A)
        self.axis(pad, LY, 1)
        self.press(pad, A)
        self.axis(pad, LY, 0)
        g.draw()
        self.assertEqual(g.save["name"], "N")
        self.press(pad, START)
        self.press(pad, B)
        self.assertEqual(g.state, "menu")

    def test_arena_and_footer(self):
        pad, g = self.plug(), self.game
        click = lambda code: g.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=next(
            r.center for r, c in g.hot if c == code)))
        g.open_browse()
        g.draw()
        click(pygame.K_DOWN)
        self.assertEqual(g.pick, "address")
        g.pick = "host"
        g.host_game()
        self.assertEqual(g.state, "lobby")
        self.press(pad, pygame.CONTROLLER_BUTTON_DPAD_RIGHT)
        self.axis(pad, LX, 1)
        self.axis(pad, LX, 0)
        self.assertEqual(g.session.arena, 1)
        g.draw()
        click(pygame.K_LEFT)
        g.draw()
        click(pygame.K_LEFT)
        self.assertIsNone(g.session.arena)
        g.draw()
        click(pygame.K_RIGHT)
        self.assertEqual(g.session.arena, 0)
        self.press(pad, B)
        g.draw()
        click(pygame.K_RETURN)                  # NEW MATCH is selected
        self.assertEqual(g.state, "lobby")
        g.online_key(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0))
        g.draw()
        click(pygame.K_ESCAPE)
        self.assertEqual(g.state, "menu")

    def test_footer_of_the_main_menu(self):
        g, seen = self.game, []
        toggles, g.toggles = g.toggles, lambda k: seen.append(k) or toggles(k)
        click = lambda code: g.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=next(
            r.center for r, c in g.hot if c == code)))
        g.cursor = 4
        g.draw()
        on, music, guide = g.audio.on, g.audio.music_on, g.guide
        for code in (pygame.K_t, pygame.K_m, pygame.K_z, pygame.K_f):
            self.assertTrue(click(code))
        self.assertEqual(seen, [pygame.K_t, pygame.K_m, pygame.K_z, pygame.K_f])
        self.assertEqual((g.audio.on, g.audio.music_on, g.guide), (not on, not music, not guide))
        click(pygame.K_DOWN)
        self.assertEqual((g.state, g.cursor), ("menu", 0))
        self.assertTrue(g.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=g.menu_rect(3).center)))
        g.cursor = 0
        click(pygame.K_RETURN)
        self.assertEqual((g.state, g.players), ("intro", 1))
        g.state = "pause"
        g.draw()
        click(pygame.K_q)                       # the buttons of the panels still work
        self.assertEqual(g.state, "menu")
        g.cursor = 4
        self.assertFalse(g.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=g.menu_rect(4).center)))

    def test_held_direction_repeats(self):
        pad, g = self.plug(), self.game
        g.cursor = 0
        self.axis(pad, LY, 1)
        for _ in range(33):             # .55 s: one step at once, then at .4 and .5 s
            g.update()
        self.assertEqual(g.cursor, 3)
        self.axis(pad, LY, 0)
        for _ in range(60):
            g.update()
        self.assertEqual(g.cursor, 3)

    def test_unplugging_pauses_and_replugging_restores_the_seat(self):
        first, second = self.plug(), self.plug()
        self.begin(2)
        keep = self.game.seats[1]
        self.sdl.SDL_JoystickDetachVirtual(first[1])
        self.pump()
        self.assertEqual((self.game.state, self.game.seats), ("pause", [None, keep]))
        self.count = 1
        self.plug()
        self.assertEqual(self.game.seats[1], keep)
        self.assertIsNotNone(self.game.seats[0])


if __name__ == "__main__":
    unittest.main()
