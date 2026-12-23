"""Sounds and music synthesised at run time – no sound files needed."""
import array
import math
import random

import pygame

RATE = 22050
MUSIC_VOL = .38
OWN_ENGINE = .16            # the player's own engine at full speed
OTHER_ENGINE = .045         # that of another tank
OTHERS_MAX = .09            # all the others together: always quieter than the player's own


def _sound(samples, vol):
    peak = max(1e-6, max(map(abs, samples)))
    buf = array.array("h", (int(s / peak * 30000) for s in samples))
    snd = pygame.mixer.Sound(buffer=buf.tobytes())
    snd.set_volume(vol)
    return snd


def _dull(samples, cutoff):
    """Two-pass low-pass filter: this makes the sound muffled."""
    k = 1 - math.exp(-math.tau * cutoff / RATE)
    a = b = 0.0
    out = []
    for s in samples:
        a += (s - a) * k
        b += (a - b) * k
        out.append(b)
    return out


def _room(samples, size=.055, amount=.45, tail=.3):
    """Feedback echo: this makes it boom as if in a large hall."""
    out = list(samples) + [0.0] * int(RATE * tail)
    d1, d2 = int(RATE * size), int(RATE * size * 1.37)
    for i in range(d1, len(out)):
        out[i] += amount * out[i - d1] * .6
        if i >= d2:
            out[i] += amount * out[i - d2] * .4
    n = int(RATE * .05)                 # click-free fade-out
    for i in range(n):
        out[-1 - i] *= i / n
    return out


def _thump(f0, f1, dur, noise=0.0, decay=5.0, cutoff=600, tail=.3):
    rng, ph, out = random.Random(3), 0.0, []
    n = int(RATE * dur)
    for i in range(n):
        k = i / n
        ph += math.tau * (f1 + (f0 - f1) * math.exp(-5 * k)) / RATE
        # thanks to the overtone the deep sound can be heard on small speakers too
        body = math.sin(ph) + .35 * math.sin(2 * ph) + .12 * math.sin(3 * ph)
        out.append((body * (1 - noise) + rng.uniform(-1, 1) * 2.5 * noise)
                   * math.exp(-decay * k) * min(1, i / 90) * min(1, (n - i) / 200))
    return _room(_dull(out, cutoff), tail=tail)


def _engine(freq, seed):
    """Two-second engine hum that loops seamlessly (freq: a multiple of half a Hz)."""
    rng, n = random.Random(seed), RATE * 2
    out = []
    for i in range(n):
        t = i / RATE
        ph = math.tau * freq * t + .5 * math.sin(math.tau * 1.5 * t)
        hum = sum(math.sin(k * ph) / k for k in range(1, 7))
        throb = .75 + .25 * math.sin(math.tau * freq / 4 * t)
        out.append(hum * throb + rng.uniform(-.7, .7))
    return _dull(out * 2, 420)[n:]      # the second pass plays with the filter already settled: no click when looping


def _chime(freqs, step):
    out = [0.0] * int(RATE * (step * len(freqs) + .5))
    for j, f in enumerate(freqs):
        start = int(j * step * RATE)
        for i in range(int(.5 * RATE)):
            out[start + i] += math.sin(math.tau * f * i / RATE) * math.exp(-i / RATE * 7) * min(1, i / 120) \
                * min(1, (.5 * RATE - i) / 300)
    return _room(_dull(out, 700))


def _music():
    """Creeping, pulsing theme in E minor: double bass, muffled drum and marimba, 100 BPM, 8 bars."""
    beat = .6
    n = int(RATE * beat * 32)
    out, cache = [0.0] * n, {}
    rng = random.Random(8)

    def put(at, samples, vol):
        start = int(at * beat * RATE)
        for i, s in enumerate(samples):
            out[(start + i) % n] += s * vol

    def note(midi, dur, fade, overtone, level):
        key = (midi, dur, fade, overtone)
        if key not in cache:
            w, m = math.tau * 440 * 2 ** ((midi - 69) / 12) / RATE, int(dur * RATE)
            cache[key] = [(math.sin(w * i) + level * math.sin(w * overtone * i) * math.exp(-i / RATE * 9))
                          * math.exp(-i / RATE * fade) * min(1, i / 150) * min(1, (m - i) / 400) for i in range(m)]
        return cache[key]

    kick, ph = [], 0.0
    for i in range(int(.24 * RATE)):
        ph += math.tau * (46 + 70 * math.exp(-i / RATE * 30)) / RATE
        kick.append(math.sin(ph) * math.exp(-i / RATE * 14) * min(1, i / 60))
    brush = _dull([rng.uniform(-1, 1) * math.exp(-i / RATE * 38) for i in range(int(.12 * RATE))], 1800)

    # (position within the bar, semitones from the root note)
    bass = [(0, 0), (.75, 0), (1.5, 7), (2.5, 10), (3.25, 7)]
    roots = [40, 40, 45, 43, 40, 40, 36, 47]
    tune = {0: [(0, 71), (.75, 74), (1.5, 76)], 1: [(.5, 79), (1, 78), (2, 74), (3, 71)],
            2: [(0, 72), (1.5, 76), (2.25, 69)], 3: [(.5, 74), (1.25, 71), (2, 67)],
            4: [(0, 76), (.75, 74), (1.5, 71), (3, 67)], 5: [(.5, 66), (1.5, 67), (2.5, 71)],
            6: [(0, 72), (.75, 71), (1.5, 67), (2.5, 64)], 7: [(.5, 66), (1.5, 69), (2.5, 63)]}
    for bar, root in enumerate(roots):
        for at, step in bass:
            put(bar * 4 + at, note(root + step, .7, 3.2, 2, .5), .5)
        for at in (0, 2, 2.75) if bar % 2 else (0, 2):
            put(bar * 4 + at, kick, .6)
        for at in (1, 1.75, 3, 3.5):
            put(bar * 4 + at, brush, .45 if at in (1, 3) else .25)
        for at, midi in tune[bar]:
            tone = note(midi - 12, .8, 5, 4, .3)
            put(bar * 4 + at, tone, .3)
            put(bar * 4 + at + .75, tone, .09)      # quiet echo
    return _dull(out, 1500)


class Audio:
    def __init__(self):
        self.on, self.music_on, self.sounds = True, True, {}      # on: sound effects only
        try:
            pygame.mixer.quit()     # pygame.init() has already started it with the default format
            pygame.mixer.init(RATE, -16, 1, 512, allowedchanges=0)
            pygame.mixer.set_num_channels(24)
        except pygame.error:
            return
        if pygame.mixer.get_init() != (RATE, -16, 1):
            pygame.mixer.quit()
            return
        mk = lambda vol, *a, **k: _sound(_thump(*a, **k), vol)
        self.sounds = dict(
            fire=mk(.36, 190, 62, .2, .25, cutoff=650), bounce=mk(.24, 330, 210, .1, cutoff=700),
            shield=mk(.36, 290, 150, .22, .1, cutoff=800), fizzle=mk(.2, 130, 70, .1, .5, cutoff=500),
            drop=mk(.34, 90, 130, .16, cutoff=500), hit=mk(.45, 150, 60, .22, .3),
            crate=mk(.4, 120, 55, .26, .6), death=mk(.6, 130, 36, .6, .45, 4.5, 480, .5),
            boom=mk(.75, 95, 28, .9, .5, 4, 380, .7),
            win=_sound(_chime((196, 247, 294, 392), .17), .42),
            lose=_sound(_chime((165, 139, 110), .27), .42))
        self.engines = [_sound(_engine(f, i), 0) for i, f in enumerate((54, 42))]     # own, others
        self.levels = [0.0, 0.0]
        for s in self.engines:
            s.play(-1)
        self.music = _sound(_music(), MUSIC_VOL)
        self.music.play(-1)

    def play(self, name):
        if self.on and name in self.sounds:
            self.sounds[name].play()

    def drive(self, own, others, dt):
        """Engine sound. own, others: speeds of the moving tanks relative to the player's top speed (0..1)."""
        if not self.sounds:
            return
        loud = lambda k: .6 + .4 * min(1, k)
        goals = (OWN_ENGINE * max(map(loud, own), default=0),
                 min(OTHERS_MAX, OTHER_ENGINE * sum(map(loud, others))))
        for i, goal in enumerate(goals):    # gentle ramp up and down, to avoid clicking
            v = self.levels[i] + ((goal if self.on else 0) - self.levels[i]) * min(1, dt * 10)
            self.levels[i] = v if v > .001 else 0.0
            self.engines[i].set_volume(self.levels[i])

    def toggle(self):
        self.on = not self.on
        if not self.on:             # silence the effects that are playing right now too
            for s in self.sounds.values():
                s.stop()

    def toggle_music(self):
        self.music_on = not self.music_on
        if self.sounds:
            self.music.set_volume(MUSIC_VOL if self.music_on else 0)
