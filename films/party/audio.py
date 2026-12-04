#!/usr/bin/env python3
"""The song of the 2.0 film, the party: happy 90s rave, on the picture's own bars.

audio.py [OUT.wav]   (default films/party/audio.wav; 48 kHz stereo, the film's length)

144 beats a minute (shots.BPM), in B minor and D, somewhere between Giorgio Moroder and Armin van Buuren, with the
Party Animals, the Chemical Brothers, Daft Punk, Orbital, Basement Jaxx and Underworld at the party, and the old
racing games' menus in mind: an I Feel Love sequencer, a vocoder robot, gabber kicks, hardbass, donks, kicks that
squeak and ring, de zaag, brass, four on the floor and
breakbeats, rolling bass and wobs, supersaws that pump with the kick, rave piano, an M1 organ, a hoover, an acid
line, flangers, lasers, a siren and an air horn, and everything panned about.
The film is cut on its bars, and the track grows with the people. It starts muffled, as if from the next room,
and opens as more of them come:

- the first commit: a pad and a piano riff, from the bar the first star lights; an arpeggio when the first collaborator comes
- 2014 - 2015: the kick and the bass; v1.0.0 the first firework, gold, a bar after Windows'
- 2016 - 2018: hats, claps, piano stabs; the filter opens all the way
- 2019: new faces, a breakbeat and organ stabs
- Weblate: the first drop, the anthem on a supersaw lead
- 2021 - 2022: the long wait, a breakdown, and a riser out of it
- 2023: v1.4.0, the second drop, a hoover; its firework on the last bar
- 2024 - 2025: the groove, filtered
- 2026: the machines as an acid line; then everyone at once, a tone higher, the third drop
- the app: a pause menu, electric piano over a shuffle
- the party: bells as the faces bloom, a build; the machines' blips are turned away at the lock, the people's
  notes climb into it; the shackle lifts with a click into a beat of silence, and on the downbeat it opens: the
  last drop, a step louder than the rest, the fireworks, a heart that beats with the kick; after eight bars a
  bar's build under the heart (the anthem rests, the band drives on), then a third phrase lifts it higher; it snaps shut on one last hit of
  everything at once, and it winds down: the chord rings as the filter shuts on it, the hoover and
  the horn echo away left and right

Everyone who arrives rings a bell on their eighth note, in the chord; every machine blips on its sixteenth. The
kicks, open hats, drop hits and lasers go to beats.json, and the picture dances to them (shots.py).
"""
import hashlib
import json
import math
import os
import sys
import wave

import numpy as np
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))   # films/party: the film's own files
ROOT = os.path.dirname(os.path.dirname(HERE))       # the repository: the world's parts, stars/
sys.path[:0] = [HERE, ROOT]
import clock as C  # noqa: E402
import shots  # noqa: E402
from stars import party as PARTY  # noqa: E402
from stars.people import people  # noqa: E402

SR = 48000
SECONDS = shots.FILM_SECONDS
N = int((SECONDS + 3) * SR)          # room for the tails; cut to the film at the end
BEAT, BAR = shots.BEAT, shots.BAR
STEP = BEAT / 4                      # a sixteenth
rng = np.random.default_rng(144)
BUSES = ("drums", "bass", "wob", "pads", "lead", "keys", "arps", "bells", "fx")
BUS = {k: np.zeros((N, 2)) for k in BUSES}
SEND = np.zeros((N, 2))              # to the room
ECHO = np.zeros((N, 2))              # to the dotted-eighth delay
KICKS = []                           # when the kick hits: the pads and the bass duck under it
PUMPS = []                           # the breath's kicks on two and four: the mix ducks under them half as deep
HEART = []                           # the breath's lub and dub: the bass ducks deeper under them, so the heart is on top
BREATH_HATS = []                     # the breath's open hats (beats.json "pump_hat"; "pump" is PUMPS)
HATS, HITS, LASERS = [], [], []      # the open hats, the drops' hits, the lasers: the picture dances to them too


def lowpass(x, hz, order=2):
    b, a = signal.butter(order, min(hz, SR * .45) / (SR / 2))
    return signal.lfilter(b, a, x, axis=0)


def highpass(x, hz, order=2):
    b, a = signal.butter(order, hz / (SR / 2), btype="high")
    return signal.lfilter(b, a, x, axis=0)


def bandpass(x, lo, hi, order=2):
    b, a = signal.butter(order, [lo / (SR / 2), min(hi, SR / 2.1) / (SR / 2)], btype="band")
    return signal.lfilter(b, a, x, axis=0)


def rbj_lowpass(fc, q):
    w = 2 * math.pi * min(max(fc, 20.0), SR * .45) / SR
    alpha, c = math.sin(w) / (2 * q), math.cos(w)
    b = np.array([(1 - c) / 2, 1 - c, (1 - c) / 2])
    a = np.array([1 + alpha, -2 * c, 1 - alpha])
    return b / a[0], a / a[0]


def sweep(x, cutoff, q=.707, block=128):
    """A lowpass whose cutoff (Hz, one per sample) moves: biquads block by block, the state carried over."""
    y = np.empty_like(x)
    zi = np.zeros(2)
    for i in range(0, len(x), block):
        b, a = rbj_lowpass(cutoff[i], q)
        y[i:i + block], zi = signal.lfilter(b, a, x[i:i + block], zi=zi)
    return y


def hz(m):
    return 440.0 * 2 ** ((np.asarray(m) - 69) / 12)


def tt(d):
    return np.arange(max(int(d * SR), 1)) / SR


def rise(t, a):
    return np.minimum(t / a, 1.0)


def gate(t, d, rel):
    """1 for d seconds, then an exponential release of rel seconds."""
    return np.where(t < d, 1.0, np.exp(-np.maximum(t - d, 0) / rel))


def put(bus, t, g, pan=.5, amp=1.0, wet=.15, echo=0.0):
    """Mix g (mono, or stereo as (n, 2)) into a bus at film second t, panned 0 (left) .. 1 (right)."""
    i = int(round(t * SR))
    if i >= N or len(g) == 0:
        return
    if i < 0:
        g, i = g[-i:], 0
    j = min(i + len(g), N)
    seg = np.asarray(g[:j - i]) * amp
    if seg.ndim == 1:
        seg = np.stack([seg * math.cos(pan * math.pi / 2), seg * math.sin(pan * math.pi / 2)], axis=1)
    BUS[bus][i:j] += seg
    if wet:
        SEND[i:j] += seg * wet
    if echo:
        ECHO[i:j] += seg * echo


def at(bar, beat=0.0):
    """Film second of a beat of a bar of the song."""
    return bar * BAR + beat * BEAT


def bar_of(name):
    return round(shots.start(name) / BAR)


# ---------------------------------------------------------------- oscillators
def phase(f, n, p0=None):
    inc = (np.full(n, float(f)) if np.ndim(f) == 0 else np.asarray(f, dtype=float)) / SR
    return (rng.random() if p0 is None else p0) + np.cumsum(inc), inc


def saw(f, t, p0=None):
    """A band-limited saw (polyBLEP); f in Hz, a number or one per sample."""
    ph, dt = phase(f, len(t), p0)
    ph %= 1.0
    s = 2 * ph - 1
    m = ph < dt
    x = ph[m] / dt[m]
    s[m] -= 2 * x - x * x - 1
    m = ph > 1 - dt
    x = (ph[m] - 1) / dt[m]
    s[m] -= x * x + 2 * x + 1
    return s


def pulse(f, t, duty=.5):
    p0 = rng.random()
    return saw(f, t, p0) - saw(f, t, (p0 + duty) % 1.0)


def sine(f, t, p0=None):
    ph, _ = phase(f, len(t), p0)
    return np.sin(2 * np.pi * ph)


# ---------------------------------------------------------------- the instruments
def supersaw(notes, d, spread=.22, voices=7, a=.02, r=.25, cut=5000):
    """A stack of detuned saws for every note, odd voices left, even right; low-passed."""
    t = tt(d + r)
    out = np.zeros((len(t), 2))
    for m in notes:
        for v in range(voices):
            det = (v / (voices - 1) - .5) * 2 * spread
            s = saw(hz(m + det), t) * (1.0 if v == voices // 2 else .75)
            side = v % 2
            out[:, 0] += s * (1 - side * .6)
            out[:, 1] += s * (.4 + side * .6)
    out = lowpass(out, cut) / (voices * max(len(notes), 1)) * 2.2
    return out * (rise(t, a) * gate(t, d, r / 3))[:, None]


def pluck(m, d=STEP * 2, cut=6000, voices=5):
    """A trance pluck: detuned saws through a filter that closes fast."""
    t = tt(d + .25)
    g = sum(saw(hz(m + (v / (voices - 1) - .5) * .25), t) for v in range(voices)) / voices
    g = sweep(g, cut * np.exp(-t * 14) + 300, .9, 64)
    return g * rise(t, .002) * np.exp(-t * 6) * gate(t, d, .06) * 1.4


def lead(m, d):
    """The anthem's voice: a bright supersaw, an octave under it, a slow vibrato."""
    t = tt(d + .2)
    vib = .12 * np.sin(2 * np.pi * 5.2 * t) * np.clip((t - .2) / .3, 0, 1)
    out = np.zeros((len(t), 2))
    for v in range(7):
        out[:, v % 2] += saw(hz(m + (v / 6 - .5) * .3 + vib), t)
    out += saw(hz(m - 12 + vib), t)[:, None] * .5
    out = lowpass(out, 7000) / 5
    return out * (rise(t, .01) * gate(t, d, .08))[:, None]


def piano(m, d=.5, vel=1.0):
    """A rave piano: bright, a little out of tune with itself, a hammer on every note."""
    f = float(hz(m))
    t = tt(min(d, 1.6) + .35)
    g = np.zeros_like(t)
    for n in range(1, 14):
        fn = f * n * math.sqrt(1 + .0004 * n * n)
        if fn > SR / 2.3:
            break
        a = vel ** (.4 + .08 * n) / n ** 1.05
        p = rng.uniform(0, 6.3)
        g += a * (np.sin(2 * np.pi * fn * t + p) + .5 * np.sin(2 * np.pi * fn * 1.002 * t + p)) * np.exp(-t * (1.4 + .5 * n))
    hammer = bandpass(rng.standard_normal(len(t)), 900, 5000) * np.exp(-t * 180) * .25
    return (g * .5 + hammer) * gate(t, d, .07) * rise(t, .001)


def organ(m, d=STEP * 1.6):
    """The M1 organ: a bright, punchy stab."""
    f = float(hz(m))
    t = tt(d + .08)
    g = sum(a * np.sin(2 * np.pi * f * r * t) for r, a in ((.5, .6), (1, 1), (2, .8), (3, .5), (4, .45), (6, .2), (8, .15))
            if f * r < SR / 2.3)
    click = bandpass(rng.standard_normal(len(t)), 2000, 8000) * np.exp(-t * 600) * .4
    return (g * np.exp(-t * 7) + click) * gate(t, d, .02) * .45


def epiano(m, d=.6):
    """An FM electric piano, for the pause menu."""
    f = float(hz(m))
    t = tt(d + .5)
    mod = np.sin(2 * np.pi * f * t) * 1.6 * np.exp(-t * 6)
    g = np.sin(2 * np.pi * f * t + mod) + .25 * np.sin(2 * np.pi * f * 2 * t + mod * .5) * np.exp(-t * 3)
    trem = 1 + .15 * np.sin(2 * np.pi * 4.5 * t)
    return g * np.exp(-t * 1.6) * gate(t, d, .12) * trem * rise(t, .002) * .5


def hoover(m, d):
    """The hoover: detuned pulses and a saw an octave under, swooping up into the note."""
    t = tt(d + .3)
    pitch = m - 7 * np.exp(-t / .04) + .2 * np.sin(2 * np.pi * 6 * t) * np.clip((t - .2) / .2, 0, 1)
    out = np.zeros((len(t), 2))
    for k, det in enumerate((-.3, -.12, .12, .3)):
        out[:, k % 2] += pulse(hz(pitch + det), t, .3 + .1 * k)
    out += saw(hz(pitch - 12), t)[:, None] * .8
    out = lowpass(out, 3800) / 3
    return np.tanh(out * 1.6) * (rise(t, .005) * gate(t, d, .12))[:, None]


def vox(m, d, vowel="a"):
    """A sung 'ah' or 'oh', from formants."""
    t = tt(d + .2)
    src = saw(hz(m) * (1 + .006 * np.sin(2 * np.pi * 5.5 * t)), t)
    formants = {"a": ((800, 1.0, 90), (1150, .5, 100), (2900, .25, 150)),
                "o": ((450, 1.0, 70), (800, .45, 90), (2830, .1, 140))}[vowel]
    g = sum(a * bandpass(src, f - bw, f + bw) for f, a, bw in formants)
    return g * rise(t, .03) * gate(t, d, .08) * 3


def bell(m, d=1.6):
    """An FM bell: the arrivals."""
    f = float(hz(m))
    t = tt(d)
    mod = np.sin(2 * np.pi * f * 3.5 * t) * 2.5 * np.exp(-t * 5)
    return np.sin(2 * np.pi * f * t + mod) * np.exp(-t * 2.6) * rise(t, .001)


def chip(m, d, duty=.25):
    """A square pulse, as an old games machine would play it: the machines."""
    t = tt(d)
    g = pulse(hz(m), t, duty) * .45
    k = min(int(.003 * SR), len(t) // 2)
    if k:
        g[:k] *= np.linspace(0, 1, k)
        g[-k:] *= np.linspace(1, 0, k)
    return g


def bass_note(m, d, cut=900):
    """Saw and sub, plucked."""
    t = tt(d + .04)
    g = saw(hz(m), t) * .6 + sine(hz(m), t) * .8
    g = sweep(g, cut * (1 + 2 * np.exp(-t * 25)), .8, 64)
    return g * rise(t, .002) * gate(t, d, .02) * np.exp(-t * 1.5)


def acid(m, d, accent=False, cut=600, slide_from=None):
    """A 303: a saw through a resonant filter that snaps open on every note, harder on an accent."""
    t = tt(d)
    f = hz(m) if slide_from is None else hz(m + (slide_from - m) * np.exp(-t / .02))
    g = saw(f, t)
    env = cut * (1 + (5 if accent else 2.5) * np.exp(-t * (9 if accent else 16)))
    g = sweep(g, env, 6.0 if accent else 4.0, 32)
    return np.tanh(g * 1.4) * gate(t, d * .9, .01) * (1.0 if accent else .7) * .5


# drums
def kick(a=1.0):
    t = tt(.38)
    ph = np.cumsum(48 + 110 * np.exp(-t * 28)) / SR
    g = np.sin(2 * np.pi * ph) * np.exp(-t * 10) + bandpass(rng.standard_normal(len(t)), 1500, 6000) * np.exp(-t * 500) * .35
    return np.tanh(g * 1.1) * a


METAL = (205.3, 304.4, 369.6, 522.7, 540.0, 800.0)   # the 808's cymbal, six squares


def hat(a=1.0, opened=False):
    t = tt(.32 if opened else .06)
    g = sum(np.sign(np.sin(2 * np.pi * f * 1.7 * t)) for f in METAL) / 6 + rng.standard_normal(len(t)) * .5
    return lowpass(highpass(g, 7500), 13000) * np.exp(-t * (11 if opened else 75)) * a * 1.1


def clap(a=1.0):
    t = tt(.3)
    env = sum((t >= o) * np.exp(-np.maximum(t - o, 0) * 140) for o in (0, .009, .019))
    env = env + (t >= .027) * np.exp(-np.maximum(t - .027, 0) * 17) * .7
    return bandpass(rng.standard_normal(len(t)), 900, 5500) * env * a * .9


def snare(a=1.0):
    t = tt(.22)
    return (bandpass(rng.standard_normal(len(t)), 1200, 8000) * np.exp(-t * 20) * 1.2
            + np.sin(2 * np.pi * 190 * t) * np.exp(-t * 28) * .6) * a


def crash(a=1.0):
    t = tt(2.8)
    g = highpass(rng.standard_normal(len(t)) + sum(np.sign(np.sin(2 * np.pi * f * 2.3 * t)) for f in METAL) * .1, 3500)
    return g * np.exp(-t * 1.4) * a * .5


def boom(a=1.0, base=48, length=2.2):
    t = tt(length)
    fb = base * np.exp(-t * .7) + 28
    return np.sin(2 * np.pi * np.cumsum(fb) / SR) * np.exp(-t * 1.8) * (1 - np.exp(-t * 200)) * a


def lock_click(a=1.0):
    """The shackle letting go: a click of metal (noise, 2 - 6 kHz, 3 ms), three partials ringing 80 ms, a small
    thud under them."""
    t = tt(.16)
    c = bandpass(rng.standard_normal(len(t)), 2000, 6000) * np.exp(-t / .001)
    m = sum(np.sin(2 * np.pi * f * t) * w for f, w in ((1900, 1.0), (3100, .7), (4700, .45))) * np.exp(-t / .0174) * .35
    th = np.sin(2 * np.pi * 180 * t) * np.exp(-t * 45) * .7
    return (c * 1.2 + m + th) * a


def riser(d, a=1.0):
    """White noise climbing to the drop, and a saw climbing with it."""
    t = tt(d)
    u = t / d
    g = sweep(rng.standard_normal(len(t)), 300 * 40 ** u, 2.0, 256) * u ** 2
    g += saw(hz(48 + 24 * u ** 1.5), t) * .15 * u ** 2
    return g * a


def kick_at(t, a=1.0):
    put("drums", t, kick(a), .5, 1.0, wet=0)
    KICKS.append(t)


# ---------------------------------------------------------------- the harmony
PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
QUALITY = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 7, 10), "sus4": (0, 5, 7), "maj7": (0, 4, 7, 11),
           "m7": (0, 3, 7, 10), "6": (0, 4, 7, 9)}


def midi(name):
    """"F#5" -> 78."""
    pc, i = PC[name[0]], 1
    if name[1] in "#b":
        pc, i = pc + (1 if name[1] == "#" else -1), 2
    return 12 * (int(name[i:]) + 1) + pc


def chord(name, key=0):
    i = 2 if len(name) > 1 and name[1] in "#b" else 1
    root = (PC[name[0]] + (1 if name[1:i] == "#" else -1 if name[1:i] == "b" else 0) + key) % 12
    return root, QUALITY[name[i:]]


def voicing(name, key=0, lo=59, hi=74):
    root, iv = chord(name, key)
    return sorted(m for m in range(lo, hi + 1) if (m - root) % 12 in iv)[:len(iv)]


def root_note(name, key=0, lo=33):
    return lo + (chord(name, key)[0] - lo) % 12


def notes_of(bar, line, key=0):
    """[(film second, midi, seconds)] of a bar's line: notes, "-" to hold, "." to rest, on an even grid."""
    toks = line.split()
    step = 4 * BEAT / len(toks)
    out = []
    for k, tok in enumerate(toks):
        if tok in "-.":
            continue
        n = 1
        while k + n < len(toks) and toks[k + n] == "-":
            n += 1
        out.append((at(bar) + k * step, midi(tok) + key, n * step))
    return out


CHORD_AT = {}   # half-bar -> (chord, key): what an arriving bell has to fit


def mark(bar, name, key):
    for h in range(2):
        CHORD_AT[bar * 2 + h] = (name, key)


P = ["Bm", "G", "D", "A"]   # vi IV I V, the happy one
RIFF = ["D6 . . B5 . . F#5 . B5 . . C#6 . . D6 .", "B5 . . G5 . . D5 . G5 . . A5 . . B5 .",
        "A5 . . F#5 . . D5 . F#5 . . G5 . . A5 .", "C#6 . . A5 . . E5 . A5 . . B5 . . C#6 ."]
RIFF_OF = dict(zip(P, RIFF))
ANTHEM = [("Bm", "F#5 - - D5 F#5 - A5 -"), ("G", "G5 - - - - - D5 E5"), ("D", "F#5 - - D5 F#5 - A5 -"),
          ("A", "E5 - - - C#5 - E5 -"), ("Bm", "F#5 - - D5 F#5 - B5 -"), ("G", "D6 - - - B5 - A5 G5"),
          ("D", "A5 - - - F#5 - D5 -"), ("A", "E5 - - - - - . .")]
# the last drop's third phrase, after its breath on vi: IV I V, the anthem's step climbing a third and then a sixth
# higher, to the seventh, which the lock's shut resolves; a choir under it in half notes, going the other way
THIRD = [("G", "B5 - - G5 B5 - D6 -"), ("D", "F#6 - - D6 F#6 - D6 E6"), ("A", "E6 - - - - - F#6 G6")]
CHOIR = ["D5 - B4 -", "A4 - D5 -", "C#5 - E5 -"]
MENU = [("Gmaj7", "F#5 . . D5 . . B4 . . . A4 . B4 . D5 ."), ("A6", "E5 . . C#5 . . A4 . . . F#4 . A4 . C#5 ."),
        ("F#m7", "C#5 . . A4 . . F#4 . . . E4 . F#4 . A4 ."), ("Bm7", "D5 . . . A4 . . . F#5 . . . E5 . . .")]
STABS = (0, 3, 6, 10, 12)   # the rave piano's rhythm, in sixteenths


# ---------------------------------------------------------------- the parts
def pads(bar, name, key, amp=1.0, cut=4000):
    put("pads", at(bar), supersaw(voicing(name, key, 57, 72), BAR, cut=cut), amp=.35 * amp, wet=.3)


def four(bar, amp=1.0, hats=True, clap_on=True, closed16=False):
    for b in range(4):
        kick_at(at(bar, b), amp)
        if hats:
            put("drums", at(bar, b + .5), hat(.5 * amp, opened=True), .72)
            HATS.append(at(bar, b + .5))
        if clap_on and b % 2:
            put("drums", at(bar, b), clap(.7 * amp), .48, wet=.2)
        if closed16:
            for s in (0, 1, 3):
                put("drums", at(bar, b + s / 4), hat(.22 * amp), .15 if s % 2 else .85, wet=0)


BREAK = {"k": (0, 2, 10, 11), "s": (4, 12), "g": (7, 9, 15), "h": tuple(range(0, 16, 2))}


def breakbeat(bar, amp=1.0, kicks=True):
    for s in BREAK["k"] if kicks else ():
        put("drums", at(bar, s / 4), kick(.8 * amp), .5, wet=0)
    for s in BREAK["s"]:
        put("drums", at(bar, s / 4), snare(.75 * amp), .45, wet=.18)
    for s in BREAK["g"]:
        put("drums", at(bar, s / 4), snare(.25 * amp), .55, wet=.1)
    for s in BREAK["h"]:
        put("drums", at(bar, s / 4 + (.06 if s % 4 else 0)), hat(.3 * amp), .8 if s % 4 else .3, wet=0)


def rolling(bar, name, key, amp=1.0, cut=900):
    """Trance bass: the sixteenths after each kick."""
    r = root_note(name, key)
    for b in range(4):
        for s in (1, 2, 3):
            put("bass", at(bar, b + s / 4), bass_note(r + (12 if s == 2 else 0), STEP * .8, cut), .5, .55 * amp, wet=0)


def offbass(bar, name, key, amp=1.0):
    """House bass: on every and, an octave up on the last."""
    r = root_note(name, key)
    for b in range(4):
        put("bass", at(bar, b + .5), bass_note(r + (12 if b == 3 else 0), BEAT * .45, 700), .5, .6 * amp, wet=0)


def stabs(bar, name, key, amp=1.0, voice="piano"):
    vo = voicing(name, key, 62, 76)
    for k, s in enumerate(STABS):   # left, right, left: the stabs bounce across
        for m in vo:
            g = piano(m, STEP * 1.5, .9) if voice == "piano" else organ(m)
            put("keys", at(bar, s / 4), g, (.2 if k % 2 else .8) + .05 * (m % 3), .22 * amp, wet=.2,
                echo=.15 if voice == "piano" else 0)


def arp(bar, name, key, amp=1.0, cut=3000, voice="pluck", echo=.25):
    vo = voicing(name, key, 66, 81)
    up = vo + [vo[0] + 12]
    seq = up + up[-2:0:-1]
    for k in range(16):
        m = seq[k % len(seq)]
        g = pluck(m, STEP * .9, cut, 3) if voice == "pluck" else chip(m + 12, STEP * .8, .125)
        put("arps", at(bar, k / 4), g, .5, .12 * amp, wet=.1, echo=echo)


def riff(bar, name, key, amp=1.0, voice="pluck", cut=7000):
    for k, (t, m, d) in enumerate(notes_of(bar, RIFF_OF[name], key)):
        g = pluck(m, d, cut) if voice == "pluck" else piano(m, d * 1.5, .8)
        put("lead", t, g, .3 if k % 2 else .7, .3 * amp, wet=.25, echo=.35)


def anthem(bar, line, key, amp=1.0):
    for t, m, d in notes_of(bar, line, key):
        put("lead", t, lead(m, d), .5, .32 * amp, wet=.3, echo=.3)


def hoover_hit(t, name, key, amp=1.0):
    put("lead", t, hoover(root_note(name, key, 45) + 12, BEAT * 1.6), .5, .35 * amp, wet=.25)


def vox_chops(bar, name, key, amp=1.0):
    vo = voicing(name, key, 64, 78)
    for k, b in enumerate((.5, 1.5, 2.5, 3.5)):
        put("keys", at(bar, b), vox(vo[k % len(vo)], BEAT * .4, "a" if k % 2 else "o"), .12 + .76 * (k % 2), .15 * amp,
            wet=.3, echo=.2)


def drop_hit(t, a=1.0):
    HITS.append(t)
    put("fx", t, crash(a), .55, 1.0, wet=.3)
    put("fx", t, boom(.5 * a), .5, 1.0, wet=0)


def build(t0, t1, a=1.0):
    """A riser and a snare roll that quickens into t1, and a crash backwards into it."""
    put("fx", t0, riser(t1 - t0, a) * .2, .5, 1.0, wet=.2)
    n = int(round((t1 - t0) / STEP))
    for k in range(n):
        u = k / max(n - 1, 1)
        for sub in ((0,) if u < .5 else (0, 1)):
            put("drums", t0 + k * STEP + sub * STEP / 2, snare((.1 + .55 * u ** 2) * a), .45, wet=.15)
    rev = crash(.6 * a)[::-1][-int(1.2 * SR):]
    put("fx", t1 - len(rev) / SR, rev, .5, 1.0, wet=.2)


WOBS = [(2, 2), (1, 3), (2, 4), (3, 1.5), (4, 2), (1.5, 3)]   # wobs a beat, each half of a bar, bar after bar


def wob(bar, name, key, amp=1.0, k=0, cut=2600):
    """The wob: a reese (two saws a hair apart and a pulse an octave up) through a resonant filter that a
    tempo LFO opens and shuts, distorted, over a clean sub; every half bar a new rate."""
    r = root_note(name, key, 33)
    f = float(hz(r))
    for h in range(2):
        rate = WOBS[k % len(WOBS)][h]
        d = 2 * BEAT
        t = tt(d + .02)
        g = saw(f * 2 ** (-.15 / 12), t) + saw(f * 2 ** (.15 / 12), t) + .5 * pulse(f * 2, t, .4)
        lfo = .5 - .5 * np.cos(2 * np.pi * t / BEAT * rate)
        g = np.tanh(sweep(g, 110 * (cut / 110) ** lfo, 4.5, 32) * 2.5)
        put("wob", at(bar, 2 * h), (g * .55 + sine(f, t) * .55) * rise(t, .004) * gate(t, d - .012, .01), .5, .5 * amp, wet=0)


def laser(t, pan=.5, amp=1.0):
    """Pew: a sine falling fast."""
    LASERS.append((t, pan))
    g = tt(.18)
    put("fx", t, np.sin(2 * np.pi * np.cumsum(180 + 3200 * np.exp(-g * 26)) / SR) * np.exp(-g * 12), pan, .12 * amp,
        wet=.2, echo=.5)


def siren(t, d, amp=1.0):
    """A rave siren: climbing, wailing."""
    g = tt(d)
    u = g / d
    semis = 74 + 12 * u + 1.2 * np.sin(2 * np.pi * 6 * g)
    put("fx", t, bandpass(saw(hz(semis), g), 500, 5000) * u * .5, .5, .1 * amp, wet=.3, echo=.3)


def moroder(bar, name, key, amp=1.0, cut=1400):
    """The sequencer bass of I Feel Love: sixteenths, root, octave, fifth, octave, each echoed a 32nd later."""
    r = root_note(name, key, 33) + 12
    for k in range(16):
        m = r + (0, 12, 7, 12)[k % 4]
        g = bass_note(m, STEP * .55, cut)
        put("bass", at(bar, k / 4), g, .5, .42 * amp, wet=0)
        put("bass", at(bar, k / 4) + STEP / 2, g, .3 if k % 2 else .7, .18 * amp, wet=0)


def gabber(t, a=1.0):
    """A hardcore kick: long, low and distorted till it rings."""
    g = tt(.42)
    ph = np.cumsum(52 + 160 * np.exp(-g * 22)) / SR
    k = np.tanh(np.sin(2 * np.pi * ph) * np.exp(-g * 3.5) * 9) * np.exp(-g * 4)
    put("drums", t, highpass(lowpass(k, 3200), 45) * a * .4, .5, 1.0, wet=0)


VOWELS = {"a": (730, 1090, 2440), "i": (270, 2290, 3010), "u": (300, 870, 2240), "o": (570, 840, 2410),
          "n": (250, 1700, 2600)}


def robot(t, syllables, amp=1.0):
    """A vocoder robot: a saw on each syllable's note through the formants of its vowels (gliding from the first
    to the last), its consonant a burst of noise. syllables: (consonant, vowels, note, seconds)."""
    for cons, vowels, note, d in syllables:
        n = tt(d)
        src = saw(float(hz(note)), n) + .3 * saw(float(hz(note + 12)), n)
        u = n / d
        out = np.zeros_like(n)
        parts = [VOWELS[v] for v in vowels]
        for j, (f1, f2, f3) in enumerate(parts):
            w = np.clip(1 - abs(u * (len(parts) - 1) - j), 0, 1) if len(parts) > 1 else np.ones_like(u)
            out += w * (bandpass(src, f1 * .85, f1 * 1.15) + .6 * bandpass(src, f2 * .9, f2 * 1.1)
                        + .3 * bandpass(src, f3 * .92, f3 * 1.08))
        out *= rise(n, .015) * gate(n, d * .85, .03) * 2.5
        burst = {"k": (1500, 4500, .03), "t": (3000, 9000, .02), "p": (200, 1500, .02), "": None}[cons[:1]]
        if burst:
            b = tt(burst[2])
            put("keys", t, bandpass(rng.standard_normal(len(b)), burst[0], burst[1]) * np.exp(-b / burst[2] * 3), .5,
                .25 * amp, wet=.2)
        put("keys", t + (burst[2] if burst else 0), out, .5, .3 * amp, wet=.25, echo=.25)
        if cons.endswith("s"):   # and a hiss to end on
            h = tt(.16)
            put("keys", t + d * .8, highpass(rng.standard_normal(len(h)), 5000) * np.exp(-h * 14), .5, .12 * amp, wet=.2)


def qtpass(t, key=0, amp=1.0):
    """Q - T - Pass."""
    robot(t, [("k", "iu", 76 + key, .32), ("t", "i", 74 + key, .3), ("ps", "a", 71 + key, .5)], amp)


def twopointoh(t, key=0, amp=1.0):
    """Two point oh."""
    robot(t, [("t", "u", 74 + key, .3), ("p", "oin", 76 + key, .3), ("", "ou", 78 + key, .55)], amp)


def brass(bar, name, key, amp=1.0):
    """A horn section's stabs, scooped up into the note, on the and of two and of four."""
    for b in (1.5, 3.5):
        g = tt(BEAT * .45 + .1)
        out = np.zeros_like(g)
        for m in voicing(name, key, 64, 79):
            pitch = m - .5 * np.exp(-g / .03)
            out += sum(saw(hz(pitch + det), g) for det in (-.07, .07))
        out = sweep(out, 1200 + 5000 * np.exp(-g * 9), .8, 128) * rise(g, .008) * gate(g, BEAT * .45, .04)
        put("keys", at(bar, b), out, .35 if b < 2 else .65, .07 * amp, wet=.25)


def cowbell(t, a=1.0):
    g = tt(.25)
    out = bandpass(np.sign(np.sin(2 * np.pi * 540 * g)) + np.sign(np.sin(2 * np.pi * 800 * g)), 500, 3000)
    put("drums", t, out * np.exp(-g * 22) * a * .25, .7, 1.0, wet=.15)


def conga(t, m, a=1.0):
    g = tt(.3)
    ph = np.cumsum(float(hz(m)) * (1 + .4 * np.exp(-g * 40))) / SR
    put("drums", t, np.sin(2 * np.pi * ph) * np.exp(-g * 14) * a * .4, .3 if m < 60 else .4, 1.0, wet=.15)


def donk(t, m, a=1.0):
    """The donk of hard bounce: a hollow knock, struck and pitched, on the off beats."""
    g = tt(.22)
    f = float(hz(m))
    mod = np.sin(2 * np.pi * f * 1.41 * g) * 3.2 * np.exp(-g * 38)
    k = np.sin(2 * np.pi * f * (1 + .25 * np.exp(-g * 60)) * g + mod) * np.exp(-g * 16) * rise(g, .0015)
    put("keys", t, np.tanh(k * 1.6), .5, .32 * a, wet=.12)


def donks(bar, name, key, a=1.0):
    r = root_note(name, key, 57)
    for b in range(4):
        donk(at(bar, b + .5), r + (12 if b == 3 else 0), a)


def hardbass(bar, name, key, a=1.0):
    """Hardbass: a distorted saw on every and, bending down into the note: bouncy."""
    r = root_note(name, key, 33) + 12
    for b in range(4):
        g = tt(BEAT * .45)
        pitch = r + 5 * np.exp(-g / .012)
        x = saw(hz(pitch), g) + saw(hz(pitch + .12), g) + .8 * sine(float(hz(r - 12)), g)
        x = np.tanh(lowpass(x, 1800) * 3.5) * rise(g, .002) * gate(g, BEAT * .38, .02)
        put("bass", at(bar, b + .5), x, .5, .4 * a, wet=0)


def piepkick(t, m, a=1.0):
    """A kick that squeaks in and rings on as a tone: a pitch from high down to the note, then a distorted tail
    on it, as hardstyle does."""
    g = tt(.45)
    f = float(hz(m))
    ph = np.cumsum(f + 1400 * np.exp(-g * 70) + 120 * np.exp(-g * 18)) / SR
    k = np.sin(2 * np.pi * ph) * np.exp(-g * 4.5)
    k = lowpass(np.tanh(k * 6), 4500) * rise(g, .001)
    put("drums", t, highpass(k, 40), .5, .32 * a, wet=0)


def piepkicks(bar, name, key, a=1.0):
    for b in range(4):
        piepkick(at(bar, b), root_note(name, key, 33) + 12, a)


def zaag(t, m, d, a=1.0):
    """De zaag: seven saws a hair apart, distorted, through a filter that screeches open as the note slides in."""
    g = tt(d + .08)
    pitch = m - 2 * np.exp(-g / .03)
    x = sum(saw(hz(pitch + det), g) for det in (-.3, -.18, -.07, 0, .07, .18, .3)) / 4
    x = np.tanh(x * 4)
    x = sweep(x, 900 + 3600 * (1 - np.exp(-g * 9)), 2.5, 128)
    out = np.stack([x, np.concatenate([np.zeros(int(.009 * SR)), x[:-int(.009 * SR)]])], axis=1)
    put("lead", t, out * (rise(g, .006) * gate(g, d, .05))[:, None], .5, .055 * a, wet=.2, echo=.15)


def zaag_line(bar, line, key, a=1.0, octave=-12):
    for t, m, d in notes_of(bar, line, key):
        zaag(t, m + octave, d, a)


def blast(d):
    """One blast of the air horn: three saws a fifth and an octave apart, sagging as it blows."""
    g = tt(d + .05)
    bend = -.6 * np.minimum(g / .08, 1)
    out = sum(saw(hz(m + bend + det), g) for m in (64, 71, 76) for det in (-.08, .08))
    return np.tanh(bandpass(out, 300, 4000) * 1.5) * rise(g, .006) * gate(g, d, .03)


def airhorn(t, amp=1.0):
    """BRAP BRAP BRAAAP."""
    for o, d in ((0, .14), (.21, .14), (.42, .55)):
        put("fx", t + o, blast(d), .5, .12 * amp, wet=.3, echo=.15)


def orch_hit(t, name, key, amp=1.0):
    """The orchestra hit of every hip house and rave record (Stravinsky's, by way of a Fairlight): brass and
    strings and a timpani, a chord all at once, and gone."""
    g = tt(.5)
    body = sum(saw(hz(m + det), g) for m in voicing(name, key, 55, 79) for det in (-.07, .07))
    body = lowpass(body, 3200) * np.exp(-g / .13) * rise(g, .004)
    hit = lowpass(rng.standard_normal(len(g)), 2600) * np.exp(-g / .025) * .7
    timp = sine(hz(root_note(name, key, 33)), g) * np.exp(-g / .22) * 1.3
    put("fx", t, np.tanh((body * .3 + hit + timp) * 1.3), .5, .2 * amp, wet=.35, echo=.12)


def whistle(t, amp=1.0):
    """The rave whistle: two blasts, trilling with the pea inside it."""
    for o, d in ((0, .15), (.21, .34)):
        g = tt(d + .03)
        f = 2900 + 140 * np.sin(2 * np.pi * 31 * g)
        w = np.sin(2 * np.pi * np.cumsum(f) / SR) + .12 * bandpass(rng.standard_normal(len(g)), 2400, 4200)
        put("fx", t + o, w * rise(g, .012) * gate(g, d, .025), .7, .06 * amp, wet=.3)


def throw(t, g, amp, repeats=8, fb=.55):
    """A dub throw: g again and again a dotted eighth apart, left and right, darker and softer each time."""
    for k in range(1, repeats + 1):
        put("fx", t + k * 3 * STEP, lowpass(g, max(6000 * .72 ** k, 350)), .15 if k % 2 else .85, amp * fb ** k, wet=.45)


FLANGES = []   # (bus, from, to, cycles a second, mix): the jets


def flange(buses, t0, t1, rate, mix=.6):
    for b in buses:
        FLANGES.append((b, t0, t1, rate, mix))


def flanger(x, rate, mix, base=.8, depth=5.0, fb=.55):
    """A flanger: the signal over itself a moment later, the moment sweeping between base and base + depth
    milliseconds, the right channel a quarter turn behind the left; fed back twice round."""
    n = len(x)
    t = np.arange(n) / SR
    idx = np.arange(n, dtype=float)
    out = np.empty_like(x)
    for ch in range(2):
        lag = (base + depth * (.5 - .5 * np.cos(2 * np.pi * rate * t + ch * np.pi / 2))) * SR / 1000
        y = x[:, ch]
        for _ in range(2):
            y = x[:, ch] + fb * np.interp(idx - lag, idx, y, left=0.0)
        out[:, ch] = (x[:, ch] + mix * np.interp(idx - lag, idx, y, left=0.0)) / (1 + .5 * mix)
    return out


# ---------------------------------------------------------------- the chapters
# the first commit: the pad muffled, as from the next room; the piano's riff from the bar the first star lights
b = bar_of("first")
mark(b, "Bm", 0)
pads(b, "Bm", 0, .35, 2000)
rev = crash(.4)[::-1][-int(1.0 * SR):]
put("fx", at(b + 1) - len(rev) / SR, rev, .5, 1.0)
for k, c in enumerate(P):
    bar = b + 1 + k
    mark(bar, c, 0)
    pads(bar, c, 0, .4, 2500)
    riff(bar, c, 0, .45, voice="piano")
    if k >= 2:   # the next evening, the first collaborator: the arpeggio, and the sequencer starts under it
        arp(bar, c, 0, .4, 2000)
        moroder(bar, c, 0, .5, 700)
put("fx", at(b + 1), boom(.3, base=60, length=1.5), .5, 1.0)

# 2014 - 2018: the kick and the sequencer, then the hats, the claps and the piano. One thing at a time.
for name, chords in (("early", P), ("builders", P + ["G", "A"])):
    b = bar_of(name)
    for k, c in enumerate(chords):
        bar = b + k
        mark(bar, c, 0)
        pads(bar, c, 0, .7)
        moroder(bar, c, 0, 1.0, 900 if name == "early" else 1400)
        if name == "early":
            riff(bar, c, 0, .8)
            for beat in range(4):
                kick_at(at(bar, beat), .8)
        else:
            four(bar, .9, hats=True, clap_on=k >= 2)
            if k < 4:
                riff(bar, c, 0, .8)
            if k >= 2:
                stabs(bar, c, 0, .7)
    if name == "builders":
        build(at(b + 4), at(b + 6), .8)

# 2019: new faces, a breakbeat, the wob and organ stabs, a hoover to say hello
b = bar_of("fixes")
drop_hit(at(b), .7)
hoover_hit(at(b), "Bm", 0, .8)
for k, c in enumerate(P):
    bar = b + k
    mark(bar, c, 0)
    breakbeat(bar)
    wob(bar, c, 0, .9, k)
    donks(bar, c, 0, .7)
    stabs(bar, c, 0, .8, voice="organ")
flange(["drums"], at(b), at(b + 4), 1 / (2 * BAR), .75)   # the break through a jet
build(at(b + 3), at(b + 4), .6)

# Weblate: the first drop, the anthem; the bass rolls, then wobs
b = bar_of("weblate")
drop_hit(at(b))
for k, (c, line) in enumerate(ANTHEM):
    bar = b + k
    mark(bar, c, 0)
    four(bar)
    if k < 4:   # hardbass and donks, then the wobs
        hardbass(bar, c, 0)
        donks(bar, c, 0)
    else:
        wob(bar, c, 0, 1.0, k)
        donks(bar, c, 0, .7)
    pads(bar, c, 0, .9, 5000)
    anthem(bar, line, 0)
    if k % 2:
        laser(at(bar, 3.5), .2 if k % 4 == 1 else .8)
drop_hit(at(b + 4), .6)
flange(["pads"], at(b), at(b + 8), 1 / (2 * BAR), .5)

# the long wait: no drums, the pad and the piano, a riser out of it
b = bar_of("wait")
for k, c in enumerate(["G", "A", "Bm", "A"]):
    bar = b + k
    mark(bar, c, 0)
    pads(bar, c, 0, .45, 3000)
    for m in voicing(c, 0, 55, 70):
        put("keys", at(bar), piano(m, BAR * .9, .6), .5, .09, wet=.4, echo=.2)
    if k >= 2:
        riff(bar, c, 0, .3, voice="piano")
flange(["pads", "keys"], at(b), at(b + 4), 1 / (4 * BAR), .7)
build(at(b + 2), at(b + 4), 1.0)

# 1.4.0: the riff on a supersaw pluck over the wob, a horn section answering, voices in the second half
b = bar_of("1.4")
drop_hit(at(b))
hoover_hit(at(b), "Bm", 0)
for k, c in enumerate(P + ["G", "A"]):
    bar = b + k
    mark(bar, c, 0)
    four(bar)
    if k < 2:
        wob(bar, c, 0, 1.0, k)
    else:   # then hard: the bass bounces, the kicks squeak, the donks knock
        hardbass(bar, c, 0)
        piepkicks(bar, c, 0)
        donks(bar, c, 0)
    pads(bar, c, 0, .7, 5000)
    riff(bar, c, 0, 1.0)
    brass(bar, c, 0, 1.2)
    if k >= 4:
        vox_chops(bar, c, 0, .8)
    if k % 2:
        laser(at(bar, 3.5), .2 if k % 4 == 1 else .8)
        laser(at(bar, 3.75), .8 if k % 4 == 1 else .2, .7)
hoover_hit(at(b + 4), "G", 0, .7)
flange(["pads"], at(b), at(b + 6), 1 / (2 * BAR), .5)
build(at(b + 5), at(b + 6), .5)

# everyone: a tone up, the anthem over gabber kicks and the wob, voices from the middle on
b = bar_of("everyone")
lines = [ANTHEM[i] for i in (0, 1, 2, 3, 5, 7)]
drop_hit(at(b))
hoover_hit(at(b), "Bm", 2)
airhorn(at(b))
for k, c in enumerate(P + ["G", "A"]):
    bar = b + k
    mark(bar, c, 2)
    four(bar)
    for beat in range(4):
        gabber(at(bar, beat), .7)
    if k < 4:
        hardbass(bar, c, 2)
        donks(bar, c, 2)
    else:
        wob(bar, c, 2, 1.0, k)
    piepkicks(bar, c, 2, .8)
    pads(bar, c, 2, .8, 5500)
    anthem(bar, lines[k][1], 2, .9)
    zaag_line(bar, lines[k][1], 2)   # and the zaag under it, an octave down
    if k >= 3:
        vox_chops(bar, c, 2, .7)
    if k % 2:
        laser(at(bar, 3.5), .2 if k % 4 == 1 else .8)
        laser(at(bar, 3.75), .8 if k % 4 == 1 else .2, .7)
hoover_hit(at(b + 4), "G", 2, .7)
flange(["pads"], at(b), at(b + 6), 1 / (2 * BAR), .5)
build(at(b + 5), at(b + 6), .5)

# 2024 - 2025: the groove, filtered (the master filter takes it a room away)
b = bar_of("stay")
for k, c in enumerate(P):
    bar = b + k
    mark(bar, c, 0)
    for beat in range(4):
        kick_at(at(bar, beat), .8)
        put("drums", at(bar, beat + .5), hat(.35, True), .72)
        HATS.append(at(bar, beat + .5))
    wob(bar, c, 0, .9, k + 2, 1600)
    pads(bar, c, 0, .8, 3000)
    riff(bar, c, 0, .7, voice="piano")

# 2026: the machines, an acid line over four on the floor, a games machine's arpeggio on top
b = bar_of("machines")
ACID = [(0, 0, 1, None), (2, 12, 0, None), (3, 0, 0, None), (5, 10, 1, None), (6, 12, 0, 10), (8, 0, 1, None),
        (9, 7, 0, None), (10, 12, 1, 7), (12, 0, 0, None), (13, 3, 1, None), (14, 5, 0, 3), (15, 12, 1, None)]
for k, c in enumerate(["Bm", "Bm", "Bm", "Bm", "G", "A"]):
    bar = b + k
    mark(bar, c, 0)
    four(bar, 1.0, hats=True, clap_on=True, closed16=True)
    r = root_note(c, 0, 33) + 12
    for s, iv, acc, slide in ACID:   # (sixteenth, interval, accent, slide from)
        put("bass", at(bar, s / 4), acid(r + iv, STEP * (1.6 if slide is not None else .95), bool(acc), 300 + 250 * k,
                                         None if slide is None else r + slide), .5, 1.3, wet=.08, echo=.12)
    arp(bar, c, 0, 1.3, voice="chip")
    if k >= 4:
        pads(bar, c, 0, .7, 5000)
flange(["bass"], at(b), at(b + 6), 1 / BAR, .35)   # the 303 through a jet
qtpass(at(b + 2, 1))          # and a robot sings
twopointoh(at(b + 3, 1))
siren(at(b + 4), 2 * BAR)
build(at(b + 4), at(b + 6), .9)

# the app: a pause menu; electric piano and a soft lead over a shuffle, a capture every two bars
b = bar_of("app")
for k in range(shots.APP_BARS):
    bar = b + k
    c, line = MENU[k % 4]
    mark(bar, c, 0)
    for beat in range(4):
        if beat % 2 == 0:
            kick_at(at(bar, beat), .55)
        else:
            put("drums", at(bar, beat), snare(.25), .45, wet=.25)
        for s in (0, 2):   # a shuffle: the off sixteenth late
            put("drums", at(bar, beat + s / 4 + (.07 if s else 0)), hat(.2), .66, wet=0)
    for s in (3, 6, 11, 14):   # a cowbell, and congas talking back
        cowbell(at(bar, s / 4), .8)
    for s, m in ((2, 57), (7, 62), (10, 57), (13, 60), (15, 62)):
        conga(at(bar, s / 4), m, .7)
    for s in (0, 3, 6, 10):
        for m in voicing(c, 0, 60, 76):
            put("keys", at(bar, s / 4), epiano(m, STEP * 2.5), .45, .18, wet=.25, echo=.15)
    put("bass", at(bar), bass_note(root_note(c, 0), BEAT * 1.5, 500), .5, .5, wet=0)
    put("bass", at(bar, 2.5), bass_note(root_note(c, 0) + 7, BEAT * .9, 500), .5, .4, wet=0)
    if k >= shots.APP_BARS // 2:   # the lead in the second half
        for t, m, d in notes_of(bar, line):
            put("lead", t, epiano(m + 12, d), .55, .24, wet=.3, echo=.3)
            put("lead", t, bell(m + 12, .8), .55, .06, wet=.3, echo=.3)

# ---------------------------------------------------------------- the party
P0 = bar_of("party")
LOCK = PARTY   # the lock's beats
E = 2          # the party is a tone up: in E, over its long dominant B
for k in range(LOCK.OPEN_BAR):
    c = "A" if k < 3 else "Asus4" if k < 5 else "A7"
    mark(P0 + k, c, E)
    pads(P0 + k, c, E, .9, 1500 + 700 * k)
    put("bass", at(P0 + k), bass_note(root_note("A", E), BAR * .95, 400), .5, .5, wet=0)
for k in range(3):   # bars 0 - 2: the kick comes back, and the riff on the piano
    for beat in range(4):
        kick_at(at(P0 + k, beat), .7)
    riff(P0 + k, "A", E, .5, voice="piano")
build(at(P0 + 1), at(P0 + 3), .4)
# the faces bloom (build_scene.py opens them 2.5 to 5 s into the party): soft bells under the build, two a
# sixteenth, up the B chord and from left to right
BLOOM = [71, 75, 78, 83, 87, 90, 95]
n = int(round(2.5 / STEP))
for k in range(n):
    i = k * 4 // n + (0, 2, 1, 3)[k % 4]
    u = k / (n - 1)
    put("bells", at(P0) + 2.5 + k * STEP, bell(BLOOM[i], 1.2), .15 + .7 * u, .06, wet=.5, echo=.2)
    put("bells", at(P0) + 2.5 + k * STEP, bell(BLOOM[max(i - 1, 0)], 1.2), .85 - .7 * u, .04, wet=.5, echo=.2)
# bars 3 - 4: the machines try it, a sixteenth apart: a blip as each fires, a cold buzz as the lock says no
MACHINES = json.load(open(os.path.join(ROOT, "stars", "machines.json")))
for i in range(len(MACHINES)):
    t = at(P0) + LOCK.MACHINES + i * LOCK.VOLLEY
    put("fx", t, chip(83 + (i % 4) * 2, STEP * .7), .3 + .4 * (i % 7) / 6, .2, wet=.1)
    put("fx", t + .4, chip(41, .09, .5) + chip(42, .09, .5), .5, .14, wet=.05)
    put("fx", t + .4, hat(.25), .5, 1.0, wet=0)
# bars 5 - 6: the people, the oldest first, each a bell climbing into the keyhole as their streak lands
FOLK = people()
PENTA_E = [64, 66, 68, 71, 73]
for r in range(len(FOLK)):
    u = r / max(len(FOLK) - 1, 1)
    t = at(P0) + LOCK.PEOPLE + LOCK.SPAN * u ** .75 + .45
    step = int(u * 15)
    put("bells", t, bell(PENTA_E[step % 5] + 12 * (step // 5) + 12, 1.0), .25 + .5 * (r % 9) / 8, .07, echo=.2)
build(at(P0 + 5), at(P0) + LOCK.LIFT, 1.0)
qtpass(at(P0 + 5, .5), E, 1.2)
twopointoh(at(P0 + 6, .5), E, 1.2)
for k, b in enumerate((2, 1.5, 1, .75, .5, .25)):   # a hardcore roll: eighths, then sixteenths, up to the lift
    gabber(at(P0) + LOCK.LIFT - b * BEAT, .5 + .09 * k)
siren(at(P0 + 5), 2 * BAR - BEAT, .8)
flange(["drums", "pads", "keys", "arps"], at(P0), at(P0) + LOCK.LIFT, 1 / (3.5 * BAR), .7)
# the shackle lifts: the band stops (the mix mutes it, LIFT to the downbeat), a click of metal and a short thud in
# the breath, and on the downbeat it swings open: the last drop, twelve bars: the anthem (eight), a bar's breath,
# and the third phrase (three) that lifts it into the shut
put("fx", at(P0) + LOCK.LIFT, boom(.4, base=90, length=.25) * np.exp(-tt(.25) * 12), .5, 1.0)
put("fx", at(P0) + LOCK.LIFT, lock_click(1.0), .5, 1.0, wet=.35)
put("fx", at(P0) + LOCK.LIFT + STEP, lock_click(.45), .55, 1.0, wet=.35)
drop = P0 + LOCK.OPEN_BAR
breath = drop + len(ANTHEM)
third = breath + 1
assert third + len(THIRD) == P0 + LOCK.SHUT_BAR, "the last drop is written for twelve bars (shots.SHUT_BAR)"
drop_hit(at(drop), 1.2)
for k, (c, line) in enumerate(ANTHEM):
    bar = drop + k
    mark(bar, c, E)
    four(bar, 1.0)
    if k < 4:
        hardbass(bar, c, E)
        donks(bar, c, E)
    else:
        wob(bar, c, E, 1.0, k)
        piepkicks(bar, c, E, .9)
        zaag_line(bar, line, E)
        donks(bar, c, E, .6)
    pads(bar, c, E, .9, 6000)
    anthem(bar, line, E, 1.0)
    if k < 4:   # first the horns answer the anthem; then the gabber, the riff and the voices lift it
        brass(bar, c, E, 1.2)
    else:
        riff(bar, c, E, .5)
        vox_chops(bar, c, E, .7)
        for beat in range(4):
            gabber(at(bar, beat), .7)
    if k % 2:
        laser(at(bar, 3.5), .2 if k % 4 == 1 else .8)
        laser(at(bar, 3.75), .8 if k % 4 == 1 else .2, .7)
    for beat in (0, 2):   # the heart beats with the kick: lub on one and three, dub after
        put("drums", at(bar, beat) + .18, kick(.45), .5, 1.0, wet=0)
for k in (0, 4):
    hoover_hit(at(drop + k), ANTHEM[k][0], E, .9)
drop_hit(at(drop + 4), .7)
twopointoh(at(drop + 4, 1), E, 1.0)
airhorn(at(drop))
airhorn(at(drop + 4), .8)
# the breath (drop bar 8, on vi): the lock's heart beats on top, lub on one and three and dub after (as
# stars/padlock.py beats it), and the band does not stop under it: it builds into the third phrase. The kick runs on
# under the heart (on two and four too, softer, and those only duck the mix: the picture beats with the heart, so
# beats.json keeps one and three), the hardbass bounces on Bm and grows, the pads climb, closed hats tick in, a
# snare roll quickens and a riser climbs, the room filter opens through the bar (master filter, below), and in the
# last beat a hardcore roll; and the people's bells climb over it into the third phrase
mark(breath, "Bm", E)
pads(breath, "Bm", E, 1.1, 6000)
for beat in (0, 2):
    kick_at(at(breath, beat), .95)
    put("drums", at(breath, beat) + .18, kick(.7), .5, 1.0, wet=0)
    HEART.extend([at(breath, beat), at(breath, beat) + .18])
# the band under the heart has its own noise, so every sound made after it keeps the noise it has
_rng, rng = rng, np.random.default_rng(1080)
for beat in (1, 3):   # the kick on two and four keeps time, well under the heart's lub (.95) and dub (.7)
    put("drums", at(breath, beat), kick(.38), .5, 1.0, wet=0)
    PUMPS.append(at(breath, beat))
for beat in range(4):
    put("drums", at(breath, beat + .5), hat(.3 + .1 * beat, opened=True), .72)
    BREATH_HATS.append(at(breath, beat + .5))
    for s in (1, 3):
        put("drums", at(breath, beat + s / 4), hat(.1 + .05 * beat), .15 if s == 1 else .85, wet=0)
hardbass(breath, "Bm", E, .5)
rolling(breath, "Bm", E, .7, 700)
arp(breath, "Bm", E, 1.0, 4500, echo=0.0)   # dry: no echo tails into the third phrase's G
build(at(breath), at(third), .9)
for k, b in enumerate((.75, .5, .25)):   # and a hardcore roll in the last beat, up to the third phrase
    gabber(at(third) - b * BEAT, .45 + .1 * k)
rng = _rng
for k, m in enumerate(PENTA_E + [m + 12 for m in PENTA_E[:3]]):
    put("bells", at(breath, k / 2), bell(m + 12, 1.6), .25 + .5 * (k % 2), .12, wet=.5, echo=.25)
crash(.7)   # the reverse crash that went up into the third phrase before the build: drawn, so the rng runs on as it did
# the third phrase: everything at once, the anthem higher, a choir under it, a hoover on every bar
for k, (c, line) in enumerate(THIRD):
    bar = third + k
    mark(bar, c, E)
    four(bar, 1.0, closed16=True)
    for beat in range(4):
        gabber(at(bar, beat), .75)
        if beat % 2 == 0:
            put("drums", at(bar, beat) + .18, kick(.45), .5, 1.0, wet=0)
    piepkicks(bar, c, E, .9)
    wob(bar, c, E, 1.0, k + 2)
    hardbass(bar, c, E, .6)
    donks(bar, c, E, .7)
    pads(bar, c, E, 1.0, 7000)
    anthem(bar, line, E, 1.0)
    zaag_line(bar, line, E)
    for t, m, d in notes_of(bar, CHOIR[k], E):
        put("keys", t, vox(m, d * .95, "a"), .5, .14, wet=.4, echo=.1)
    riff(bar, c, E, .5)
    arp(bar, c, E, 1.0, 5000)
    hoover_hit(at(bar), c, E, .8)
    laser(at(bar, 3.5), .2 if k % 2 else .8)
    laser(at(bar, 3.75), .8 if k % 2 else .2, .7)
drop_hit(at(third), 1.0)
airhorn(at(third), .9)
qtpass(at(third, 1), E, 1.0)
twopointoh(at(third + 1, 1), E, 1.0)
flange(["pads"], at(drop), at(P0) + LOCK.SHUT, 1 / (2 * BAR), .5)
build(at(third + len(THIRD) - 1), at(P0) + LOCK.SHUT, .6)


def firework(t, kind, k, up=None, pan=None, loud=1.0):
    """A shell: a whistle as it climbs (for up seconds), a bang (a low thump and a crack on top) and a crackle as
    it falls. The letters rain down glittering, and a release's number a little; the two hearts bang louder. pan:
    where it is, if not one of the party's own places; loud: how much louder a release's whistle is (1.4's in its
    drop)."""
    up = PARTY.RISE if up is None else up
    lw = tt(up)
    u = lw / up
    w = np.sin(2 * np.pi * np.cumsum(1500 + 1800 * u) / SR) + .25 * bandpass(rng.standard_normal(len(lw)), 2000, 6000)
    # (a release's whistle is all that is heard of its climb, and 1.4's shell is never seen: as loud as the band
    # at its end, not ten decibels under it)
    put("fx", t - up, w * u, pan if pan is not None else .3 + .4 * ((k * 7) % 5) / 4,
        .55 * loud if kind == "version" else .16, wet=.2)
    pan = pan if pan is not None else .3 + .4 * ((k * 3) % 5) / 4
    lp = tt(1.8)
    pop = lowpass(rng.standard_normal(len(lp)), 700, 2) * np.exp(-lp * 10)
    crack = bandpass(rng.standard_normal(len(lp)), 1000, 5000) * np.exp(-lp / .03) * rise(lp, .0005)
    crackle = (rng.random(len(lp)) < .006 * np.exp(-lp * 1.5)) * rng.standard_normal(len(lp))
    crackle = np.tanh(highpass(crackle, 4000) * 3)
    loud = 6.0 if kind == "heart" else 1.0
    put("fx", t, pop * 1.2 * loud + crack * 4.0 + crackle * 1.3, pan, .25)
    if kind in ("chrysanthemum", "palm"):   # the pops at the end of its fall, heard: a sharp click on each one the
        B = PARTY.bursts()[k]               # picture shows, as it pops, left or right as it flew (from its own
        r2 = np.random.default_rng(1000 + k)   # noise: the song's rng, drawn on after the fireworks, stays as it was)
        life, lk = PARTY.Party.life(kind), tt(.004)
        for i in np.flatnonzero(B["crackle"]):
            click = np.tanh(highpass(r2.standard_normal(len(lk)) * np.exp(-lk / .0007), 3000) * 4)
            put("fx", t + (B["pop0"] + B["popw"] * B["own"][i]) * life, click,
                min(max(pan + .3 * B["d"][i][0], 0.0), 1.0), .45 * r2.uniform(.6, 1.0), wet=.3)
    if kind in ("letters", "version"):   # the gold rains down: a glitter, wide, for five seconds (a number's two)
        lg = tt(5.0 if kind == "letters" else 2.0)
        sparks = (rng.random((len(lg), 2)) < .004 * np.exp(-lg / 1.6)[:, None]) * rng.standard_normal((len(lg), 2))
        put("fx", t + .05, highpass(sparks, 5000) * np.minimum(lg / .3, 1)[:, None], .5, 2.0 if kind == "letters" else 1.2,
            wet=.4)


for k, (t, kind, c, r, rgb) in enumerate(PARTY.schedule()):   # the fireworks
    firework(at(P0) + t, kind, k)
# it snaps shut on the last chord: everything at once, once, and then it winds down
shut = at(P0) + LOCK.SHUT
mark(P0 + LOCK.SHUT_BAR, "D", E)
mark(P0 + LOCK.SHUT_BAR + 1, "D", E)
# the chord rings on to the end of the film as the room closes in on it, the filter slowly shutting
out_len = at(P0 + shots.OUT_BAR) - shut
ring = supersaw(voicing("D", E, 52, 76), out_len, cut=9000, r=.8)
rt = np.arange(len(ring)) / SR
closing = 250 + 8750 * np.exp(-rt / 1.8)
for ch in range(2):
    ring[:, ch] = sweep(ring[:, ch], closing, .9, 256) * np.exp(-rt / 5.0)
put("pads", shut, ring, amp=.6, wet=.6)
for k, m in enumerate(voicing("D", E, 64, 84)):   # and as the name comes up, the chord once more, softly, on bells
    put("bells", at(P0 + shots.TITLE_BAR) + k * BEAT / 4, bell(m, 4.0), .3 + .4 * (k % 2), .25, wet=.8, echo=.3)
put("lead", shut, lead(midi("F#6") + E, BEAT * 2), .5, .3, wet=.5, echo=.3)   # the third phrase's seventh, resolved
# (the shackle drops home under the hit, no bounce, no click of its own; the noise two clicks once drew here is drawn
# still, so every sound made after this line keeps the noise it has)
rng.standard_normal(2 * len(tt(.16)))
for k in range(shots.TITLE_BAR, shots.OUT_BAR):   # and from the end title on the shut heart beats softly, once a bar
    put("drums", at(P0 + k), kick(.3), .5, 1.0, wet=.2)
    put("drums", at(P0 + k) + .18, kick(.18), .5, 1.0, wet=.2)
hoover_hit(shut, "D", E, 1.2)
throw(shut, hoover(root_note("D", E, 45) + 12, BEAT * 1.6), .3)   # and the hoover and the horn echo away
throw(shut, blast(.55), .1)
wd = tt(2.6)   # a whoosh, falling
put("fx", shut + .1, sweep(rng.standard_normal(len(wd)), 9000 * (1 / 40) ** (wd / 2.6), 1.5, 256) * (1 - wd / 2.6) ** 2,
    .5, .12, wet=.4)
for m in voicing("D", E, 62, 78):
    put("keys", shut, piano(m, BEAT * 2, 1.0), .5, .3, wet=.6)
    put("keys", shut, organ(m, BEAT), .5, .25, wet=.4)
put("wob", shut, (sine(float(hz(40)), tt(1.2)) * np.exp(-tt(1.2) * 3)), .5, .9, wet=0)
drop_hit(shut, 1.4)
kick_at(shut, 1.2)
put("fx", shut, boom(.8, base=40, length=2.5), .5, 1.0, wet=0)
airhorn(shut - .42 - .02)   # BRAP BRAP, and the last BRAAAP is the lock

# ---------------------------------------------------------------- who arrives
# everyone rings a bell of the chord on their eighth note; the first of all a big one; every machine blips. From
# 2019 on the band is loud, and the bells and the blips ring louder with it, so they are still heard
BELL_DB = {"fixes": 4, "weblate": 4, "1.4": 4, "everyone": 6}
BLIP_DB = {"machines": 6, "everyone": 6}


def louder(t, table):
    return 10 ** (table.get(shots.SHOTS[shots.shot_index(t)]["name"], 0) / 20)


for n, p in enumerate(FOLK):
    t = shots.greets(C.t_of(C.frame_of_date(p["first"])), p["name"])
    if t >= shots.start("party"):
        continue
    h = int(hashlib.sha1(p["name"].encode()).hexdigest(), 16)
    c, key = CHORD_AT.get(int(t / (BAR / 2)), ("D", 0))
    tones = voicing(c, key, 79, 92)
    if n == 0:
        put("bells", t, bell(74, 3.0), .5, .28, echo=.4)
        put("bells", t, bell(86, 3.0), .5, .17, echo=.4)
        continue
    put("bells", t, bell(tones[h % len(tones)]), .2 + .6 * (h // 97 % 100) / 100, .13 * louder(t, BELL_DB), echo=.3)
for d in shots.DONORS:   # a donor rings as anyone arriving does (greeted after everyone, so no one's bell moves)
    t = shots.greets(C.t_of(C.frame_of_date(d["since"])), d["key"])
    if t >= shots.start("party"):
        continue
    h = int(hashlib.sha1(d["key"].encode()).hexdigest(), 16)
    c, key = CHORD_AT.get(int(t / (BAR / 2)), ("D", 0))
    tones = voicing(c, key, 79, 92)
    put("bells", t, bell(tones[h % len(tones)]), .2 + .6 * (h // 97 % 100) / 100, .13 * louder(t, BELL_DB), echo=.3)
# a platform taking QtPass in (stars/distros.json) is a hug, and a hug is an orchestra hit; Debian's a whistle too
for plat in sorted(json.load(open(os.path.join(ROOT, "stars", "distros.json"), encoding="utf-8"))["platforms"],
                   key=lambda p: p["date"]):
    t = shots.greets(C.t_of(C.frame_of_date(C.ts(plat["date"]))), "#" + plat["name"])
    if t >= shots.start("party"):
        continue
    c, key = CHORD_AT.get(int(t / (BAR / 2)), ("D", 0))
    orch_hit(t, c, key)
    if plat["name"] == "Debian":
        whistle(t + BEAT)
# the releases before the party (shots.RELEASES, stars/party.py releases()): a shell goes up on the day the release
# was tagged and bursts on the beat into its number in gold, out in the world, past the band's muffled room: its
# bang, a soft crash, a low thump, and the chord on bells a sixteenth apart, as the name's at the end. Their noise is
# their own, so every other sound keeps the noise it has (nothing goes to HITS: beats.json is as it was)
_rng, rng = rng, np.random.default_rng(1015)
for (text, day, t, (az, el)), rel in zip(shots.RELEASES, PARTY.releases()):
    pan = .5 + .3 * math.sin(math.radians(az))       # where it bursts: 1.0 on the left, 1.4 on the right
    up = louder(t, BELL_DB)                          # (4 dB more in 1.4's drop, as its arrivals' bells)
    firework(t, "version", 0, rel[7], pan, up)
    put("fx", t, crash(.35 * up), pan, 1.0, wet=.3)
    put("fx", t, boom(.35, base=55, length=1.6), .5, 1.0, wet=0)
    c, key = CHORD_AT.get(int(round(t / (BAR / 2))), ("D", 0))   # D at 12.5 s, A at 60.0 s
    for j, m in enumerate(voicing(c, key, 74, 88)):
        put("bells", t + j * BEAT / 4, bell(m, 2.5), .3 + .4 * (j % 2), .2 * up, wet=.6, echo=.3)
rng = _rng
for n, (name, m) in enumerate(sorted(MACHINES.items(), key=lambda kv: kv[1]["times"][0])):
    t = shots.meets(C.t_of(C.frame_of_date(m["times"][0])))
    if t >= shots.start("party"):
        continue
    c, key = CHORD_AT.get(int(t / (BAR / 2)), ("D", 0))
    tones = voicing(c, key, 86, 99)
    put("bells", t, chip(tones[0], STEP * .8), .3 + .4 * (n % 7) / 6, .1 * louder(t, BLIP_DB))
    put("bells", t + STEP, chip(tones[-1], STEP * .8), .3 + .4 * (n % 7) / 6, .08 * louder(t, BLIP_DB))

# ---------------------------------------------------------------- the mix
T = np.arange(N) / SR
# the shackle lifts and the band stops: from LIFT to the downbeat it is out (a 10 ms fall), and the room with it;
# the bells, the echoes and the lock's click ring on in the breath
g0, g1 = int((at(P0) + LOCK.LIFT) * SR), int(at(drop) * SR)
hole = np.ones(N)
hole[g0:g1] = 0.0
hole[g0:g0 + int(.01 * SR)] = np.linspace(1, 0, int(.01 * SR))
for k in ("drums", "bass", "wob", "pads", "lead", "keys", "arps"):
    BUS[k] *= hole[:, None]
SEND *= hole[:, None]
# the jets
for name, t0, t1, rate, mix in FLANGES:
    i0, i1 = int(t0 * SR), min(int(t1 * SR), N)
    seg = BUS[name][i0:i1]
    wet = flanger(seg, rate, mix)
    fade = np.ones(len(seg))
    k = min(int(.25 * SR), len(seg) // 2)
    fade[:k], fade[-k:] = np.linspace(0, 1, k), np.linspace(1, 0, k)
    BUS[name][i0:i1] = seg + (wet - seg) * fade[:, None]
# the arpeggios swing across, one sweep a bar; the wob's top is wide, its sub in the middle
mono = BUS["arps"].mean(1)
pan = .5 + .42 * np.sin(2 * np.pi * np.arange(N) / SR / BAR)
BUS["arps"] = np.stack([mono * np.cos(pan * np.pi / 2), mono * np.sin(pan * np.pi / 2)], axis=1) * 1.4
top = highpass(BUS["wob"], 220)
low = BUS["wob"] - top
haas = int(.011 * SR)
BUS["wob"] = low + np.stack([top[:, 0], np.concatenate([np.zeros(haas), top[:-haas, 1]])], axis=1)
# the kick ducks the pads and the bass
# (half as deep under the breath's kicks on two and four; under the heart's lub and dub in the breath the bass
# goes down further, so the heart stands on top of the band)
duck, heart = np.zeros(N), np.zeros(N)
for ts, g, into in ((KICKS, 1.0, duck), (PUMPS, .5, duck), (HEART, 1.0, duck), (HEART, 1.0, heart)):
    for t in ts:
        if int(t * SR) < N:
            into[int(t * SR)] = max(into[int(t * SR)], g)
kern = np.exp(-np.arange(int(.25 * SR)) / SR / .09)
duck = np.minimum(signal.fftconvolve(duck, kern)[:N], 1.0)
heart = np.minimum(signal.fftconvolve(heart, kern)[:N], 1.0)
BUS["pads"] *= (1 - .75 * duck)[:, None]
BUS["bass"] *= ((1 - .45 * duck) * (1 - .6 * heart))[:, None]
BUS["wob"] *= (1 - .5 * duck)[:, None]
# and the last sixteenth of the breath the bass, the pads and the arpeggio drop out, so the third phrase lands
g0, g1, r = int((at(third) - STEP) * SR), int(at(third) * SR), int(.004 * SR)
gap = np.ones(N)
gap[g0:g1] = 0.0
gap[g0 - r:g0] = np.linspace(1, 0, r)
for k in ("bass", "pads", "arps"):
    BUS[k] *= gap[:, None]
# the delay: dotted eighths, ping-pong, fading
d = int(3 * STEP * SR)
echo = np.zeros((N, 2))
src = lowpass(highpass(ECHO, 300), 6000)
for k in range(1, 6):
    g = .5 ** k
    side = k % 2
    echo[k * d:, side] += (src[:N - k * d, 0] + src[:N - k * d, 1] * .3) * g
GAIN = {"drums": .8, "bass": .7, "wob": .55, "pads": 1.4, "lead": 1.9, "keys": 1.2, "arps": 1.1, "bells": .6, "fx": .55}
for k in ("pads", "lead", "keys", "arps", "bells"):   # the lows are the kick's and the bass's
    BUS[k] = highpass(BUS[k], 170)
if os.environ.get("AUDIO_STEMS"):   # how loud each bus is in each chapter, in dB: for mixing
    BUS["echo"] = echo
    print("chapter    " + " ".join(f"{k:>6s}" for k in BUS))
    for i, sh in enumerate(shots.SHOTS):
        a, z = int(shots.STARTS[i] * SR), int((shots.STARTS[i] + sh["dur"]) * SR)
        print(f"{sh['name']:10s} " + " ".join(f"{20 * np.log10(np.sqrt(np.mean((BUS[k][a:z] * GAIN.get(k, .9)) ** 2)) + 1e-9):6.1f}"
                                            for k in BUS))
    del BUS["echo"]
music = sum(BUS[k] * GAIN[k] for k in ("drums", "bass", "wob", "pads", "lead", "keys", "arps")) + echo * .55
# the master filter: a room away at the first commit, opening as people come, and shut again for the breaks (the
# last drop's breath shuts it only to open it again through its bar, a build)
cut_keys = [(0, 500), (shots.start("early"), 1500), (shots.start("builders"), 2600),
            (shots.start("builders") + 4 * BAR, 5000), (shots.start("fixes") - .05, 18000),
            (shots.start("wait"), 18000), (shots.start("wait") + .3, 1200), (shots.start("1.4") - .3, 9000),
            (shots.start("1.4"), 18000), (shots.start("stay"), 18000), (shots.start("stay") + .3, 2200),
            (shots.start("machines") - .3, 3500), (shots.start("machines"), 18000), (shots.start("app"), 18000),
            (shots.start("app") + .3, 7000), (shots.start("party") - .3, 7000), (shots.start("party"), 600),
            (at(P0 + 5), 1500), (at(P0) + LOCK.LIFT, 9000), (at(drop) - .01, 9000), (at(drop), 18000),
            (at(breath), 18000), (at(breath) + .2, 3500), (at(third) - .05, 16000), (at(third), 18000), (N / SR, 18000)]
ks, vs = zip(*cut_keys)
cutoff = np.exp(np.interp(T, ks, np.log(vs)))
for ch in range(2):
    music[:, ch] = sweep(music[:, ch], cutoff, .9, 256)
mix = music + BUS["bells"] * GAIN["bells"] + BUS["fx"] * GAIN["fx"]
# the room
ir_len = int(2.4 * SR)
ti = np.arange(ir_len) / SR
for ch in range(2):
    ir = lowpass(rng.standard_normal(ir_len) * np.exp(-ti * 2.6), 6000)
    ir /= np.sqrt(np.sum(ir ** 2))
    mix[:, ch] += signal.fftconvolve(highpass(SEND[:, ch], 250), ir)[:N] * .25
mix = highpass(mix, 25)
# the CVE's few frames (shots.glitch): the song catches like a scratched disc, a sixteenth over and over, crushed
# to a few bits, for the beat the sky is a lattice; the fix lets it run on
c0 = int(shots.cve_at() * SR)
n16 = int(BEAT / 4 * SR)
piece = mix[c0:c0 + n16].copy()
crushed = np.round(np.repeat(piece[::6], 6, axis=0)[:n16] * 12) / 12            # sample-and-hold, and 4-odd bits
loop = np.concatenate([crushed * (1 - .12 * k) for k in range(4)])
edge = np.minimum(1, np.minimum(np.arange(len(loop)), len(loop) - 1 - np.arange(len(loop))) / (.004 * SR))
mix[c0:c0 + len(loop)] = loop * edge[:, None] + mix[c0:c0 + len(loop)] * (1 - edge[:, None]) * 0
L = int(SECONDS * SR)
mix = mix[:L]
Tl = T[:L]
FADE = 2.5   # the song's fade: it starts under the picture's (finish.sh FADE 2 s, then BLACK 1.1 s of the end card
# on black) and runs to the film's last frame, where the end card is gone too. Not finish.sh's FADE, on purpose
mix *= (np.minimum(Tl / .2, 1) * np.sin(np.pi / 2 * np.clip((SECONDS - Tl) / FADE, 0, 1)) ** 2)[:, None]
# the master: a glue compressor on the whole (stereo linked, 3:1 above where the loud parts sit), then a
# look-ahead limiter


def one_pole(x, seconds):
    a = math.exp(-1 / (seconds * SR))
    return signal.lfilter([1 - a], [1, -a], x)


level = np.sqrt(one_pole((mix ** 2).mean(1), .03)) + 1e-9
db = 20 * np.log10(level)
threshold = np.percentile(db[db > -60], 85) - 4
reduce_db = np.maximum(db - threshold, 0) * (1 - 1 / 3.0)
reduce_db = np.maximum(one_pole(reduce_db, .12), reduce_db * .6)   # quick to grab, slow to let go
mix *= (10 ** (-reduce_db / 20))[:, None]
mix /= np.sqrt(np.mean(mix ** 2)) / 10 ** (-13.5 / 20)             # about -13.5 dB RMS over the film
# the last drop a step above the rest: everything before it 2 dB down, the step taken in the breath before the
# downbeat, where the band is out
mid = at(drop) - BEAT / 2
mix *= (10 ** (np.interp(Tl, (mid - .075, mid + .075), (-2.0, 0.0)) / 20))[:, None]
# and a limiter that looks 4 ms ahead and holds its ceiling, 2 dB under full scale, between the samples too
from scipy.ndimage import minimum_filter1d, uniform_filter1d  # noqa: E402
mix *= 10 ** (-1.4 / 20)
look = 2 * int(.004 * SR) + 1
over = np.max([np.abs(signal.resample_poly(mix[:, ch], 4, 1)[:len(mix) * 4]).reshape(-1, 4).max(1)
               for ch in range(2)], axis=0)
gain = np.minimum(1.0, 10 ** (-2.0 / 20) / np.maximum(over, 1e-9))
gain = uniform_filter1d(minimum_filter1d(gain, look), look)
mix = np.clip(mix * gain[:, None], -.97, .97)

if os.environ.get("AUDIO_STEMS"):   # and the last drop bar by bar, as heard (dB RMS of the master): the breath
    for bar in range(drop, third + len(THIRD)):       # must not sag under the bar before it, and rises into the third
        q = [20 * np.log10(np.sqrt(np.mean(mix[int(at(bar, b) * SR):int(at(bar, b + 1) * SR)] ** 2)) + 1e-9)
             for b in range(4)]
        a, z = int(at(bar) * SR), int(at(bar + 1) * SR)
        name = "breath" if bar == breath else "third %d" % (bar - third) if bar >= third else "anthem %d" % (bar - drop)
        print(f"{name:10s} {at(bar):7.2f} s {20 * np.log10(np.sqrt(np.mean(mix[a:z] ** 2)) + 1e-9):6.1f} dB   "
              "beats " + " ".join(f"{v:6.1f}" for v in q))

# what the picture dances to (shots.py reads it): the same beats the song plays
with open(os.path.join(HERE, "beats.json"), "w") as fh:
    json.dump({"kick": sorted(set(round(t, 4) for t in KICKS)), "hat": sorted(round(t, 4) for t in HATS),
               "pump": sorted(round(t, 4) for t in PUMPS), "pump_hat": sorted(round(t, 4) for t in BREATH_HATS),
               "hit": sorted(round(t, 4) for t in HITS), "laser": sorted((round(t, 4), pan) for t, pan in LASERS)},
              fh, indent=0)

path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "audio.wav")
with wave.open(path, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((mix * 32767).astype("<i2").tobytes())
print("wrote", path, f"{SECONDS:.1f} s, {SECONDS / BAR:.0f} bars at {shots.BPM} bpm,", len(FOLK), "stars (people and their accounts),",
      len(MACHINES), "machines")
