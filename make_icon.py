#!/usr/bin/env python3
"""Újrarajzolja az icon.png fájlt a játék saját grafikájából:  python3 make_icon.py"""
import math
import os
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame

import art
from art import CREAM, GOLD, INK, MINT, mix

N = 1024
BOX = pygame.Rect(100, 100, 824, 824)       # a macOS ikonok szokásos margója


def beam(s, a, b, width, col):
    """Vastag, lekerekített végű vonal."""
    n = int(math.dist(a, b) / 3) + 1
    for i in range(n + 1):
        k = i / n
        pygame.draw.circle(s, col, (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k), width / 2)


def draw():
    art.SS = 11
    a = art.Art()
    s = pygame.Surface((N, N), pygame.SRCALPHA)
    # padló: néhány széles deszka, hogy kicsiben is tiszta maradjon
    tones = [(92, 60, 48), (112, 76, 56), (84, 54, 46), (104, 68, 52), (90, 60, 50), (110, 74, 56)]
    for i, tone in enumerate(tones):
        a._plank(s, BOX.x, BOX.y + i * 138, BOX.w, 138, tone, i + 3, .3)
    # zöldre pácolt keret felül, erről pattan a lövés
    pygame.draw.rect(s, (30, 16, 18), (BOX.x, BOX.y + 130, BOX.w, 26))
    a._plank(s, BOX.x, BOX.y, BOX.w, 130, (74, 100, 94), 5, .35)

    muzzle, hit, end = (520, 412), (628, 244), (806, 520)
    glow = pygame.Surface((N, N))
    for w in range(130, 20, -10):
        c = mix((0, 0, 0), GOLD, .055 * (130 - w) / 60)
        layer = pygame.Surface((N, N))
        beam(layer, muzzle, hit, w, c)
        beam(layer, hit, end, w, c)
        glow.blit(layer, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    s.blit(glow, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    beam(s, muzzle, hit, 26, mix(GOLD, CREAM, .5))
    beam(s, hit, end, 34, GOLD)
    for k in range(9):                      # szikrák a pattanásnál
        t = math.pi * (k + .5) / 9
        r1, r2 = 40, 92 if k % 2 else 66
        beam(s, (hit[0] + r1 * math.cos(t), hit[1] + r1 * math.sin(t)),
             (hit[0] + r2 * math.cos(t), hit[1] + r2 * math.sin(t)), 9, CREAM)
    for r, c in ((56, INK), (46, GOLD), (28, CREAM)):
        pygame.draw.circle(s, c, end, r)

    tank, aim = (396, 626), math.atan2(hit[1] - 626, hit[0] - 396)
    shade = pygame.Surface((N, N), pygame.SRCALPHA)
    pygame.draw.circle(shade, (14, 6, 8, 130), (tank[0] + 26, tank[1] + 36), 186)
    s.blit(shade, (0, 0))
    for part, angle in ((a._hull("player", MINT), aim + .45), (a._turret("player", MINT), aim)):
        img = pygame.transform.rotozoom(part, -math.degrees(angle), 1)
        s.blit(img, img.get_rect(center=tank))

    # lekerekített sarkok (élsimítva, dupla méretű maszkból) és vékony perem
    big = pygame.Surface((N * 2, N * 2), pygame.SRCALPHA)
    pygame.draw.rect(big, (255, 255, 255), [v * 2 for v in BOX], border_radius=368)
    s.blit(pygame.transform.smoothscale(big, (N, N)), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    rim = pygame.Surface((N * 2, N * 2), pygame.SRCALPHA)
    pygame.draw.rect(rim, INK, [v * 2 for v in BOX], 28, border_radius=368)
    s.blit(pygame.transform.smoothscale(rim, (N, N)), (0, 0))
    return pygame.transform.smoothscale(s, (512, 512))


if __name__ == "__main__":
    pygame.init()
    pygame.display.set_mode((1, 1))
    pygame.image.save(draw(), Path(__file__).with_name("icon.png"))
