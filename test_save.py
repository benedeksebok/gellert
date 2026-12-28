"""Tests of saved progress, in a temporary folder."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ["SDL_VIDEODRIVER"] = os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame

import main


class Saving(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.new, self.old = Path(folder.name, "a", "Gellert", "save.json"), Path(folder.name, "save.json")
        for name, path in (("SAVE", self.new), ("OLD_SAVE", self.old)):
            patch = mock.patch.object(main, name, path)
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(pygame.quit)

    def test_progress_survives_a_restart(self):
        g = main.Game()
        self.assertEqual((g.save["best"], g.save["unlocked"]), (0, 1))
        g.new_run(1)
        g.advance()
        for e in g.world.enemies:
            g.world.hurt(e, g.world.players[0], False, 99)
        g.update()
        self.assertEqual(g.state, "won")
        self.assertEqual(g.number, 1)           # the header still shows the completed level
        g.draw()
        g.advance()
        self.assertEqual((g.number, g.level["name"]), (2, main.get_level(1)["name"]))
        best = g.save["best"]
        pygame.quit()
        g = main.Game()
        self.assertGreater(best, 0)
        self.assertEqual((g.save["best"], g.save["unlocked"]), (best, 2))

    def test_old_save_is_taken_over(self):
        self.old.write_text(json.dumps(dict(best=700, unlocked=4)))
        g = main.Game()
        self.assertEqual((g.save["best"], g.save["unlocked"]), (700, 4))
        g.write_save()
        self.old.unlink()
        self.assertEqual(json.loads(self.new.read_text())["best"], 700)


if __name__ == "__main__":
    unittest.main()
