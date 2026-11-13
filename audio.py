#!/usr/bin/env python3
"""The song of the 2.0 film, the party: a band that grows as the people come, on the picture's own bars.

audio.py [OUT.wav]   (default audio.wav; 48 kHz stereo, the film's length)

One tune in D at 144 beats a minute (shots.BPM), in two halves: A hops, B sings. The film is cut on its bars,
so every chapter is a stretch of the song:

- the first commit: a music box plays A alone, from the bar the first star lights; a second voice joins when
  the next two people do
- 2014 - 2015: a polka band takes it up, tuba and accordion, oom-pah
- 2016 - 2018: the accordion has the tune, the polka in full
- 2019: strangers, a ska breakdown, B on a plucked string
- Weblate: B over a ska beat, the tune passed from instrument to instrument as the languages come in
- 2021 - 2022: the long wait, B minor, a music box and a ticking hat
- 2023: v1.4.0, the horns
- 2024 - 2025: the music box again, over the band played softly
- 2026: the machines as chiptune; then everyone at once, a tone higher
- the app: a lighter verse
- the party: over a long dominant the machines' blips are turned away at the lock, the people's notes climb
  into it, and on the downbeat it opens: the whole band, a tone up, the fireworks, a heart that beats with the
  kick drum; it snaps shut on the last chord, and the music box has the last word

Everyone who arrives rings a note of the chord on their eighth note, every machine blips on its sixteenth.
"""
import hashlib
import json
import math
import os
import sys
import wave

import numpy as np
from scipy import signal

import clock as C
import shots
from stars import party as PARTY
from stars.people import people

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 48000
SECONDS = shots.FILM_SECONDS
N = int((SECONDS + 3) * SR)          # room for the tails; cut to the film at the end
BEAT, BAR = shots.BEAT, shots.BAR
rng = np.random.default_rng(144)
OUT = np.zeros((N, 2))
SEND = np.zeros((N, 2))              # to the room


def lowpass(x, hz, order=2):
    b, a = signal.butter(order, hz / (SR / 2))
    return signal.lfilter(b, a, x)


def highpass(x, hz, order=2):
    b, a = signal.butter(order, hz / (SR / 2), btype="high")
    return signal.lfilter(b, a, x)


def bandpass(x, lo, hi, order=2):
    b, a = signal.butter(order, [lo / (SR / 2), min(hi, SR / 2.1) / (SR / 2)], btype="band")
    return signal.lfilter(b, a, x)


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def tt(d):
    return np.arange(int(d * SR)) / SR


def put(t, g, pan=0.5, amp=1.0, wet=0.18):
    """Mix mono g in at film second t, panned 0 (left) .. 1 (right) at equal power, with some to the room."""
    i = int(round(t * SR))
    if i >= N or len(g) == 0:
        return
    if i < 0:
        g, i = g[-i:], 0
    j = min(i + len(g), N)
    seg = g[:j - i] * amp
    left, right = math.cos(pan * math.pi / 2), math.sin(pan * math.pi / 2)
    OUT[i:j, 0] += seg * left
    OUT[i:j, 1] += seg * right
    if wet:
        SEND[i:j, 0] += seg * left * wet
        SEND[i:j, 1] += seg * right * wet


def at(bar, beat=0.0):
    """Film second of a beat of a bar of the song."""
    return bar * BAR + beat * BEAT


# ---------------------------------------------------------------- the instruments
def partials(f, t, parts):
    """A sum of (frequency ratio, amplitude, decay per second) sines."""
    out = np.zeros_like(t)
    for r, a, d in parts:
        if f * r < SR / 2.3:
            out += a * np.sin(2 * np.pi * f * r * t + rng.uniform(0, 6.28)) * np.exp(-t * d)
    return out


def harmonics(f, t, n_max, weight, phase=None):
    """Harmonics 1..n_max of f (or of a phase track), amplitude weight(n), below Nyquist."""
    out = np.zeros_like(t)
    ph = 2 * np.pi * f * t if phase is None else phase
    p0 = rng.uniform(0, 6.28)
    for n in range(1, n_max + 1):
        if f * n > SR / 2.3:
            break
        w = weight(n)
        if np.isscalar(w) and w == 0:
            continue
        out += w * np.sin(n * (ph + p0))
    return out


def rise(t, a):
    return np.minimum(t / a, 1.0)


def gate(t, d, rel):
    """1 for d seconds, then an exponential release of rel seconds."""
    return np.where(t < d, 1.0, np.exp(-(t - d) / rel))


def musicbox(m, d=0.0):
    t = tt(1.8)
    return partials(hz(m), t, [(1, 1, 2.0), (2, .22, 4), (3, .06, 6), (4.18, .14, 9), (6.3, .05, 14)]) * rise(t, .002)


def glock(m, d=0.0):
    t = tt(1.4)
    return partials(hz(m), t, [(1, 1, 2.4), (2.76, .35, 6), (5.4, .12, 12), (8.9, .05, 20)]) * rise(t, .001)


def pluck(m, d=0.0):
    """A muted string, short."""
    t = tt(.5)
    return partials(hz(m), t, [(1, 1, 9), (2, .6, 14), (3, .35, 20), (4, .2, 28), (5, .1, 36)]) * rise(t, .002)


def accordion(m, d):
    """Three reeds a hair apart (musette), bellows breathing."""
    f, t = hz(m), tt(d + .1)
    w = lambda n: n ** -.8 * (1.7 if 3 <= n <= 7 else 1.0)
    g = sum(harmonics(f * c, t, 16, w) for c in (.9966, 1.0, 1.0034)) / 3
    return g * rise(t, .025) * gate(t, d, .03) * (1 + .05 * np.sin(2 * np.pi * 5.2 * t)) * .45


def horn(m, d, bright=1.0):
    """Brass: brighter as it blows, a vibrato once the note has settled."""
    f, t = hz(m), tt(d + .15)
    env = rise(t, .035) * (1 - .12 * np.minimum(t / .3, 1.0)) * gate(t, d, .04)
    b = bright * (.3 + .7 * env)
    vib = 1 + .003 * np.sin(2 * np.pi * 5.5 * t) * np.clip((t - .15) / .2, 0, 1)
    ph = 2 * np.pi * f * np.cumsum(vib) / SR
    return harmonics(f, t, 18, lambda n: np.exp(-(n - 1) / (1 + 9 * b)) / n, ph) * env * .55


def flute(m, d):
    f, t = hz(m), tt(d + .12)
    vib = 1 + .004 * np.sin(2 * np.pi * 5 * t) * np.minimum(t / .3, 1.0)
    ph = 2 * np.pi * f * np.cumsum(vib) / SR
    g = np.sin(ph) + .15 * np.sin(2 * ph) + .06 * np.sin(3 * ph)
    breath = bandpass(rng.standard_normal(len(t)), f * .8, f * 3) * .25
    return (g + breath) * rise(t, .04) * gate(t, d, .04) * .55


def chip(m, d, duty=.25):
    """A square-ish pulse, as an old games machine would play it."""
    f, t = hz(m), tt(d)
    g = harmonics(f, t, 40, lambda n: math.sin(math.pi * n * duty) / n)
    env = np.ones_like(t)
    k = min(int(.004 * SR), len(t) // 2)
    if k:
        env[:k], env[-k:] = np.linspace(0, 1, k), np.linspace(1, 0, k)
    return g * env * .45


def upright(m, d):
    f, t = hz(m), tt(d + .06)
    g = partials(f, t, [(1, 1, 2.5), (2, .55, 4), (3, .3, 6), (4, .14, 9), (5, .08, 12)])
    thump = lowpass(rng.standard_normal(len(t)) * np.exp(-t * 80), 300) * .6
    return (g + thump) * rise(t, .004) * gate(t, d, .03)


def tuba(m, d):
    return horn(m, d, bright=.3) * 1.5


def synthbass(m, d):
    f, t = hz(m), tt(d + .03)
    g = harmonics(f, t, 24, lambda n: (1 / n if n % 2 else .3 / n) * math.exp(-n / 6))
    return g * rise(t, .003) * np.exp(-t * 3) * gate(t, d, .015)


def pad(notes, d, amp=.3):
    """Soft strings: three detuned saws a note, slow to come and go."""
    t = tt(d + .8)
    g = np.zeros_like(t)
    for m in notes:
        for c in (.997, 1.0, 1.003):
            g += harmonics(hz(m) * c, t, 8, lambda n: n ** -1.4)
    env = np.minimum(t / .45, 1.0) * gate(t, d, .25)
    return lowpass(g, 2500) * env * amp / (3 * len(notes))


def kick(a=1.0):
    t = tt(.4)
    ph = 2 * np.pi * np.cumsum(45 + 95 * np.exp(-t * 30)) / SR
    return (np.sin(ph) * np.exp(-t * 7) + .25 * rng.standard_normal(len(t)) * np.exp(-t * 300)) * a


def snare(a=1.0):
    t = tt(.25)
    return (bandpass(rng.standard_normal(len(t)), 1200, 7000) * np.exp(-t * 18) * 1.3
            + np.sin(2 * np.pi * 185 * t) * np.exp(-t * 25) * .5) * a


def rim(a=1.0):
    t = tt(.08)
    return (bandpass(rng.standard_normal(len(t)), 1500, 4000) * np.exp(-t * 90) * 2
            + np.sin(2 * np.pi * 820 * t) * np.exp(-t * 70) * .6) * a


def hat(a=1.0, opened=False):
    t = tt(.35 if opened else .06)
    return highpass(rng.standard_normal(len(t)), 7000) * np.exp(-t * (9 if opened else 70)) * a


def crash(a=1.0):
    t = tt(2.6)
    return highpass(rng.standard_normal(len(t)), 3500) * np.exp(-t * 1.6) * a * .6


def clap(a=1.0):
    t = tt(.25)
    env = sum((t >= o) * np.exp(-np.maximum(t - o, 0) * 120) for o in (0, .011, .023))
    env = env + (t >= .03) * np.exp(-np.maximum(t - .03, 0) * 20) * .6
    return bandpass(rng.standard_normal(len(t)), 900, 5000) * env * a * .7


def tom(m, a=1.0):
    t = tt(.4)
    ph = 2 * np.pi * np.cumsum(hz(m) * (1 + .5 * np.exp(-t * 20))) / SR
    return np.sin(ph) * np.exp(-t * 9) * a


def boom(a=1.0, base=48, length=2.5):
    t = tt(length)
    fb = base * np.exp(-t * .7) + 30
    return np.sin(2 * np.pi * np.cumsum(fb) / SR) * np.exp(-t * 1.8) * (1 - np.exp(-t * 200)) * a


VOICES = {"musicbox": musicbox, "glock": glock, "pluck": pluck, "accordion": accordion, "horn": horn,
          "flute": flute, "chip": chip}

# ---------------------------------------------------------------- the tune
PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
QUALITY = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 7, 10), "sus4": (0, 5, 7)}
SCALE = (2, 4, 6, 7, 9, 11, 1)   # D major


def midi(name):
    """"F#5" -> 78."""
    pc, i = PC[name[0]], 1
    if name[1] in "#b":
        pc, i = pc + (1 if name[1] == "#" else -1), 2
    return 12 * (int(name[i:]) + 1) + pc


def chord(name, key=0):
    """"F#m" -> (pitch class of the root, intervals), transposed by key semitones."""
    i = 2 if len(name) > 1 and name[1] in "#b" else 1
    root = (PC[name[0]] + (1 if name[1:i] == "#" else -1 if name[1:i] == "b" else 0) + key) % 12
    return root, QUALITY[name[i:]]


def voicing(name, key=0, lo=62, hi=75):
    """The chord's notes, close together between lo and hi."""
    root, iv = chord(name, key)
    return sorted(m for m in range(lo, hi + 1) if (m - root) % 12 in iv)[:len(iv)]


def bass_note(name, key=0, interval=0, lo=38):
    root, _ = chord(name, key)
    return lo + (root + interval - lo) % 12


def third_below(m, key=0):
    """The note two steps down the major scale of the key (a diatonic third below)."""
    scale = sorted((p + key) % 12 for p in SCALE)
    m2 = m - 1
    steps = 0
    while steps < 2:
        if m2 % 12 in scale:
            steps += 1
            if steps == 2:
                return m2
        m2 -= 1
    return m - 3


# (chords of the bar, its melody as eighth notes: a note, "-" to hold it, "." to rest). "G A" is G then A.
A = [("D", "F#5 F#5 . A5 . F#5 E5 D5"), ("D", "E5 . F#5 . D5 - - ."), ("G", "G5 G5 . B5 . G5 F#5 E5"),
     ("A", "F#5 . E5 . C#5 - A4 ."), ("D", "F#5 F#5 . A5 . F#5 E5 D5"), ("Bm", "B5 . A5 . F#5 - D5 ."),
     ("G A", "G5 . F#5 G5 E5 . C#5 E5"), ("D", "D5 - - . A4 . D5 .")]
B = [("Bm", "D5 - C#5 - B4 - F#4 -"), ("G", "G4 - B4 - D5 - G5 -"), ("D", "F#5 - - E5 D5 - A4 -"),
     ("A", "C#5 - E5 - A5 - - ."), ("Bm", "B5 - A5 - F#5 - D5 -"), ("G", "G5 - F#5 - E5 - D5 -"),
     ("Em A", "E5 - G5 - C#5 - E5 -"), ("D", "D5 - - - - - . .")]
WAIT = [("Bm", "D5 - - - B4 - - -"), ("G", "D5 - - - E5 - D5 -"), ("Bm", "F#5 - - - D5 - - -"),
        ("A", "E5 - - - C#5 - - -")]
SIX = [A[i] for i in (0, 1, 2, 3, 6, 7)]   # A, its middle left out: six bars that still come home


def notes_of(bar, line, key=0):
    """[(film second, midi, seconds)] of a bar's melody."""
    out, toks = [], line.split()
    for k, tok in enumerate(toks):
        if tok in "-.":
            continue
        n = 1
        while k + n < len(toks) and toks[k + n] == "-":
            n += 1
        out.append((at(bar, k / 2), midi(tok) + key, n * BEAT / 2))
    return out


def halves(name):
    """[(beat, chord)] of a bar: "G A" is G on beat 0, A on beat 2."""
    parts = name.split()
    return [(0, parts[0])] if len(parts) == 1 else [(0, parts[0]), (2, parts[1])]


CHORD_AT = {}   # half-bar -> (chord, key): what an arriving note has to fit


def chords_for(bar, name, key):
    for beat, c in halves(name):
        CHORD_AT[bar * 2 + beat // 2] = (c, key)
        if len(halves(name)) == 1:
            CHORD_AT[bar * 2 + 1] = (c, key)


# ---------------------------------------------------------------- the band
def melody(voice, bar, line, key=0, amp=1.0, pan=.5, harmony=None, octave=0):
    for t, m, d in notes_of(bar, line, key):
        put(t, VOICES[voice](m + 12 * octave, d), pan, amp)
        if harmony:
            put(t, VOICES[harmony](third_below(m, key) + 12 * octave, d), 1 - pan, amp * .6)


def comp(style, bar, name, key=0, amp=1.0):
    for beat, c in halves(name):
        span = 4 if len(halves(name)) == 1 else 2
        vo = voicing(c, key)
        if style == "pah":          # polka: the chord on the off beats, on the accordion
            for b in range(beat + 1, beat + span, 2):
                for m in vo:
                    put(at(bar, b), accordion(m, BEAT * .45), .6, amp * .32)
        elif style == "skank":      # ska: an organ chop on every and
            for b in range(beat, beat + span):
                for m in vo:
                    put(at(bar, b + .5), organ_chop(m), .38 if b % 2 else .62, amp * .3)
        elif style == "pad":
            put(at(bar, beat), pad(vo, span * BEAT), .5, amp)
        elif style == "hold":       # the accordion holds the chord's top under the tune
            for m in vo[1:]:
                put(at(bar, beat), accordion(m, span * BEAT * .95), .7, amp * .12)
        elif style == "arp":        # the machines: up and down the chord in sixteenths
            up = [m + 12 for m in vo] + [vo[0] + 24]
            seq = up + up[-2:0:-1]
            for k in range(span * 4):
                put(at(bar, beat + k / 4), chip(seq[k % len(seq)], BEAT / 4 * .8, .125), .3 if k % 2 else .7, amp * .22)


def organ_chop(m, d=.11):
    t = tt(d + .05)
    f = hz(m)
    g = sum(a * np.sin(2 * np.pi * f * r * t) for r, a in ((1, 1), (2, .7), (3, .45), (4, .3), (6, .15), (8, .1))
            if f * r < SR / 2.3)
    click = rng.standard_normal(len(t)) * np.exp(-t * 900) * .3
    return (g * rise(t, .003) * gate(t, d, .012) + click) * .5


def bass(style, bar, name, key=0, amp=1.0):
    parts = halves(name)
    for beat, c in parts:
        span = 4 if len(parts) == 1 else 2
        r = bass_note(c, key)
        if style == "oom":          # polka: the root, then the fifth
            for k, b in enumerate(range(beat, beat + span, 2)):
                put(at(bar, b), tuba(r + (7 if k % 2 else 0) - 12 * (k % 2 == 1 and r + 7 > 50), BEAT * .8), .5, amp * .9)
        elif style == "walk":       # ska: root, fifth, octave, fifth
            steps = (0, 7, 12, 7)[:span]
            for k, s in enumerate(steps):
                put(at(bar, beat + k), upright(r + s, BEAT * .9), .5, amp)
        elif style == "whole":
            put(at(bar, beat), upright(r, span * BEAT * .95), .5, amp)
        elif style == "synth":      # the machines: the root, an octave up on every and
            for k in range(span * 2):
                put(at(bar, beat + k / 2), synthbass(r + (12 if k % 2 else 0), BEAT * .4), .5, amp * .8)


def drums(style, bar, amp=1.0, fill=False, crash_in=False):
    if crash_in:
        put(at(bar), crash(amp), .6, .9)
    for b in range(4):
        last = fill and b == 3
        if style == "brush":
            if b % 2:
                put(at(bar, b), snare(.25 * amp), .45, 1.0)
            else:
                put(at(bar, b), kick(.5 * amp), .5, 1.0, wet=0)
        elif style == "polka":
            put(at(bar, b), (snare(.5 * amp) if b % 2 else kick(.8 * amp)), .45 if b % 2 else .5, 1.0, wet=.1)
            put(at(bar, b + .5), hat(.25 * amp), .65, 1.0)
        elif style in ("ska", "full"):
            if b % 2 == 0:
                put(at(bar, b), kick(amp), .5, 1.0, wet=0)
            elif not last:
                put(at(bar, b), snare(.7 * amp), .45, 1.0, wet=.15)
                put(at(bar, b), rim(.4 * amp), .45, 1.0, wet=.15)
            put(at(bar, b), hat(.25 * amp), .66, 1.0)
            put(at(bar, b + .5), hat(.45 * amp, opened=(b == 3 and not last)), .66, 1.0)
            if style == "full" and b % 2 == 1:
                put(at(bar, b + .75), hat(.2 * amp), .7, 1.0)
        elif style == "light":
            if b == 0:
                put(at(bar, b), kick(.6 * amp), .5, 1.0, wet=0)
            if b % 2:
                put(at(bar, b), rim(.5 * amp), .42, 1.0)
            put(at(bar, b + .5), hat(.3 * amp), .66, 1.0)
        elif style == "tick":       # the long wait: a clock
            put(at(bar, b), hat(.22 * amp), .7 if b % 2 else .3, 1.0)
            if b == 0 and bar % 2 == 0:
                put(at(bar, b), kick(.5 * amp), .5, 1.0, wet=0)
        elif style == "rim":
            if b == 0:
                put(at(bar, b), kick(.6 * amp), .5, 1.0, wet=0)
            if b % 2:
                put(at(bar, b), rim(.6 * amp), .42, 1.0)
            put(at(bar, b + .5), hat(.25 * amp), .66, 1.0)
        elif style == "machine":    # four on the floor, claps, sixteenths
            put(at(bar, b), kick(amp), .5, 1.0, wet=0)
            if b % 2:
                put(at(bar, b), clap(.7 * amp), .5, 1.0)
            for s in range(4):
                put(at(bar, b + s / 4), hat((.35 if s == 2 else .15) * amp), .4 if s % 2 else .6, 1.0, wet=0)
        if last and style != "tick":   # a fill into the next chapter
            for s in range(4):
                put(at(bar, 3 + s / 4), snare((.35 + .15 * s) * amp) if s % 2 == 0 else tom(50 - 3 * s, .6 * amp),
                    .4 + .07 * s, 1.0)


def section(name, bars, key=0, lead=None, harmony=None, octave=0, bass_style=None, comps=(), drum_style=None,
            amp=1.0, lead_amp=1.0, crash_in=False):
    """A chapter of the song: its shot's bars, playing bars of the tune. lead is a voice, or one voice per bar."""
    b0 = round(shots.start(name) / BAR)
    for k, (c, line) in enumerate(bars):
        bar = b0 + k
        chords_for(bar, c, key)
        voice = lead[k] if isinstance(lead, (list, tuple)) else lead
        if voice:
            melody(voice, bar, line, key, .5 * amp * lead_amp, .5, harmony, octave)
        if bass_style:
            bass(bass_style, bar, c, key, .55 * amp)
        for style in comps:
            comp(style, bar, c, key, amp)
        if drum_style:
            drums(drum_style, bar, .8 * amp, fill=(k == len(bars) - 1), crash_in=crash_in and k == 0)
    return b0


# ---------------------------------------------------------------- the chapters
# the first commit: bar 0 is the bare wall at dusk, a held D; from bar 1 the music box, alone
b = round(shots.start("first") / BAR)
chords_for(b, "D", 0)
put(at(b), pad([50, 57, 62, 66], 5 * BAR, .1), .5, 1.0)
for k, (c, line) in enumerate(A[:4]):
    chords_for(b + 1 + k, c, 0)
    melody("musicbox", b + 1 + k, line, amp=.3)
    if k >= 2:   # the next evening, two more: a second voice, a third below
        for t, m, d in notes_of(b + 1 + k, line):
            put(t, musicbox(third_below(m)), .72, .16)
section("early", A[4:], lead="musicbox", harmony="musicbox", bass_style="oom", comps=("pah",), drum_style="brush",
        amp=.6, lead_amp=.8)
section("builders", SIX, lead="accordion", bass_style="oom", comps=("pah",), drum_style="polka", amp=.85)
section("strangers", B[:4], lead="pluck", bass_style="walk", drum_style="rim", amp=.7, lead_amp=.9)
section("weblate", B, lead=["glock", "glock", "accordion", "accordion", "flute", "flute", "horn", "horn"],
        bass_style="walk", comps=("skank",), drum_style="ska", amp=.9)
section("wait", WAIT, lead="musicbox", bass_style="whole", comps=("pad",), drum_style="tick", amp=.65, lead_amp=1.2)
section("1.4", SIX, lead="horn", harmony="horn", bass_style="walk", comps=("skank",), drum_style="ska", amp=1.0,
        crash_in=True)
section("stay", B[4:], lead="musicbox", bass_style="walk", comps=("skank",), drum_style="light", amp=.6, lead_amp=1.3)
section("machines", SIX, lead="chip", bass_style="synth", comps=("arp",), drum_style="machine", amp=.85, lead_amp=.8)
section("everyone", SIX, key=2, lead="horn", harmony="horn", bass_style="walk", comps=("skank", "arp", "hold"),
        drum_style="full", amp=1.05, crash_in=True)
b = round(shots.start("everyone") / BAR)
for k, (c, line) in enumerate(SIX):   # the machines double the horns an octave up
    melody("chip", b + k, line, 2, .1, .35, octave=1)
section("app", B + A[4:], lead=["glock"] * 4 + ["flute"] * 4 + ["glock"] * 4, bass_style="walk", comps=("skank",),
        drum_style="light", amp=.55)

# ---------------------------------------------------------------- the party
P0 = round(shots.start("party") / BAR)
LOCK = PARTY   # the lock's beats

E = 2   # the party is a tone up: in E, its long dominant B
for k in range(LOCK.OPEN_BAR):
    for h in range(2):
        CHORD_AT[(P0 + k) * 2 + h] = ("B" if k < 5 else "B7", 0) if k else ("E", 0)
# bars 0 - 2: the lock comes; a pedal, the music box remembering the tune, a roll that grows
put(at(P0), pad([47, 59, 64, 68], 3 * BAR, .3), .5, 1.0)   # E over B
for k in range(LOCK.OPEN_BAR):
    put(at(P0 + k), upright(35, BAR * .95), .5, .5)          # B, held under all of it
for k, (c, line) in enumerate(A[:2]):
    melody("musicbox", P0 + k, line, E, .3)
for s in range(16):
    put(at(P0 + 2, s / 4), snare(.1 + .25 * s / 16), .45, 1.0)
# bars 3 - 4: the machines try it, a sixteenth apart: a blip as each fires, a cold buzz as the lock says no
put(at(P0 + 3), pad([47, 59, 64, 66], 2 * BAR, .25), .5, 1.0)  # Bsus4: not yet
MACHINES = json.load(open(os.path.join(HERE, "stars", "machines.json")))
for i in range(len(MACHINES)):
    t = LOCK.MACHINES + i * LOCK.VOLLEY
    put(at(P0) + t, chip(83 + (i % 4) * 2, BEAT / 4 * .7), .3 + .4 * (i % 7) / 6, .16)
    buzz = chip(41, .09, .5) + chip(42, .09, .5)
    put(at(P0) + t + .4, buzz, .5, .12)
    put(at(P0) + t + .4, hat(.2), .5, 1.0)
for k in (3, 4):
    put(at(P0 + k), kick(.6), .5, 1.0, wet=0)
# bars 5 - 6: the people, the oldest first, each a note climbing into the keyhole as their streak lands
put(at(P0 + 5), pad([47, 57, 63, 66, 69], 2 * BAR, .35), .5, 1.0)  # B7
FOLK = people()
PENTA_E = [64, 66, 68, 71, 73]
for r in range(len(FOLK)):
    u = r / max(len(FOLK) - 1, 1)
    t = LOCK.PEOPLE + LOCK.SPAN * u ** .75 + .45
    m = PENTA_E[int(u * 15) % 5] + 12 * (int(u * 15) // 5)
    put(at(P0) + t, glock(m), .25 + .5 * (r % 9) / 8, .06)
for s in range(32):   # and a roll into the downbeat
    put(at(P0 + 6, s / 8), snare(.08 + .5 * (s / 32) ** 2), .45, 1.0)
# the shackle lifts (a clunk), and on the downbeat it swings open: the band, a tone up, eight bars
put(at(P0) + LOCK.LIFT, boom(.35, base=90, length=.8), .5, 1.0)
put(at(P0) + LOCK.LIFT, rim(.8), .5, 1.0)
drop = P0 + LOCK.OPEN_BAR
for k, (c, line) in enumerate(A):
    bar = drop + k
    chords_for(bar, c, E)
    melody("horn", bar, line, E, .55, .5, "horn")
    melody("chip", bar, line, E, .08, .35, octave=1)
    bass("walk", bar, c, E, .6)
    comp("skank", bar, c, E, 1.1)
    comp("hold", bar, c, E, 1.0)
    drums("full", bar, .9, fill=(k == len(A) - 1), crash_in=(k in (0, 4)))
for k in range(len(A)):   # the heart beats with the kick: lub on one and three, dub after
    for b in (0, 2):
        put(at(drop + k, b) + .18, kick(.45), .5, 1.0, wet=0)
for k, (t, kind, c, r, rgb) in enumerate(PARTY.schedule()):   # the fireworks: a whistle up, a pop, a crackle
    tp = at(P0) + t
    lw = tt(PARTY.RISE)
    put(tp - PARTY.RISE, np.sin(2 * np.pi * np.cumsum(1500 + 1800 * lw / PARTY.RISE) / SR) * lw / PARTY.RISE * .5,
        .3 + .4 * ((k * 7) % 5) / 4, .05)
    lp = tt(1.8)
    pop = lowpass(rng.standard_normal(len(lp)), 700, 2) * np.exp(-lp * 10)
    crackle = (rng.random(len(lp)) < .006 * np.exp(-lp * 1.5)) * rng.standard_normal(len(lp))
    put(tp, pop * 1.5 + np.tanh(bandpass(crackle, 1500, 9000) * 3) * .4, .3 + .4 * ((k * 3) % 5) / 4, .3)
# it snaps shut on the last chord; the music box has the last word, as it had the first
shut = at(P0) + LOCK.SHUT
for m in voicing("D", E, 52, 76) + [40]:
    put(shut, horn(m, BEAT * 1.5) if m > 45 else tuba(m, BEAT * 1.5), .5, .25)
for m in voicing("D", E, 64, 76):
    put(shut, organ_chop(m, .2), .5, .3)
put(shut, crash(1.0), .55, 1.0)
put(shut, kick(1.0), .5, 1.0, wet=0)
put(shut, boom(.5, base=55, length=2.0), .5, 1.0, wet=0)
put(shut, rim(.9), .5, 1.0)
CHORD_AT.update({(P0 + LOCK.SHUT_BAR) * 2 + h: ("D", E) for h in range(4)})
put(shut, pad([52, 59, 64, 68, 71], 2 * BAR, .3), .5, 1.0)
for t, m, d in notes_of(P0 + LOCK.SHUT_BAR + 1, "D5 - - . A4 . D5 .", E):
    put(t, musicbox(m), .5, .35)

# ---------------------------------------------------------------- who arrives
# everyone rings a note of the chord on their eighth note, high and bright; the first of all a bell
for n, p in enumerate(FOLK):
    t = shots.greets(C.t_of(C.frame_of_date(p["first"])), p["name"])
    if t >= shots.start("party"):
        continue
    h = int(hashlib.sha1(p["name"].encode()).hexdigest(), 16)
    c, key = CHORD_AT.get(int(t / (BAR / 2)), ("D", 0))
    tones = voicing(c, key, 79, 92)
    m = tones[h % len(tones)]
    if n == 0:
        put(t, glock(74) * .8 + glock(86) * .5, .5, .3)
        continue
    put(t, glock(m), .2 + .6 * (h // 97 % 100) / 100, .14)
for n, (name, m) in enumerate(sorted(MACHINES.items(), key=lambda kv: kv[1]["times"][0])):
    t = shots.meets(C.t_of(C.frame_of_date(m["times"][0])))
    if t >= shots.start("party"):
        continue
    c, key = CHORD_AT.get(int(t / (BAR / 2)), ("D", 0))
    tones = voicing(c, key, 86, 99)
    put(t, chip(tones[0], BEAT / 4 * .8), .3 + .4 * (n % 7) / 6, .1)
    put(t + BEAT / 4, chip(tones[-1], BEAT / 4 * .8), .3 + .4 * (n % 7) / 6, .08)

# ---------------------------------------------------------------- the room, and the master
ir_len = int(2.2 * SR)
ti = np.arange(ir_len) / SR
mix = OUT.copy()
for ch in range(2):
    ir = lowpass(rng.standard_normal(ir_len) * np.exp(-ti * 3.0), 5000)
    ir /= np.sqrt(np.sum(ir ** 2))
    mix[:, ch] += signal.fftconvolve(highpass(SEND[:, ch], 150), ir)[:N] * .5
mix = highpass(mix.T, 28).T
L = int(SECONDS * SR)
mix = mix[:L]
T = np.arange(L) / SR
mix *= (np.minimum(T / .3, 1) * np.clip((SECONDS - T) / 1.5, 0, 1))[:, None]
peak = np.max(np.abs(mix))
mix = np.tanh(mix / peak * 1.3) / np.tanh(1.3) * .89

path = sys.argv[1] if len(sys.argv) > 1 else "audio.wav"
with wave.open(path, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((mix * 32767).astype("<i2").tobytes())
print("wrote", path, f"{SECONDS:.1f} s, {SECONDS / BAR:.0f} bars at {shots.BPM} bpm,", len(FOLK), "people,",
      len(MACHINES), "machines")
