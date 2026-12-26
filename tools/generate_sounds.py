#!/usr/bin/env python3
"""Make every Paw Haven sound: 24-bit, 48,000 Hz, stereo WAV files.

All sounds but the pets' own are made here from scratch (no recordings). Sounds placed around
the player are made in mono and written the same on both sides, so NVGT can
pan them; background sounds for places are true stereo.

Run:            python3 tools/generate_sounds.py
Only some:      python3 tools/generate_sounds.py coins.wav hatch.wav
"""

import math
import os
import random
import sys
import wave

RATE = 48000
TAU = 2.0 * math.pi
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sounds")


def to24(v):
    v = max(-0.98, min(0.98, v))
    return int(round(v * 8388607.0)).to_bytes(3, "little", signed=True)


def write_stereo(name, left, right):
    n = min(len(left), len(right))
    data = bytearray()
    for i in range(n):
        data += to24(left[i])
        data += to24(right[i])
    with wave.open(os.path.join(OUT, name), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(3)
        w.setframerate(RATE)
        w.writeframes(bytes(data))


def write_mono(name, s):
    write_stereo(name, s, s)


def secs(t):
    return int(RATE * t)


def lowpass(s, a):
    y = 0.0
    out = []
    for v in s:
        y += a * (v - y)
        out.append(y)
    return out


def fade(s, fin=0.003, fout=0.02):
    n = len(s)
    a = min(secs(fin), n // 3)
    b = min(secs(fout), n // 2)
    s = list(s)
    for i in range(a):
        s[i] *= i / max(1, a)
    for i in range(b):
        s[n - 1 - i] *= i / max(1, b)
    return s


def loopify(s, ms=40):
    """Crossfade the end into the start so it loops without a click."""
    f = min(secs(ms / 1000.0), len(s) // 4)
    out = list(s[:-f])
    for i in range(f):
        t = i / f
        out[i] = s[i] * math.sin(t * math.pi / 2) + s[len(s) - f + i] * math.cos(t * math.pi / 2)
    return out


def noise(n, seed):
    r = random.Random(seed)
    return [r.uniform(-1.0, 1.0) for _ in range(n)]


def mix(*parts):
    n = max(len(p) for p in parts)
    out = [0.0] * n
    for p in parts:
        for i, v in enumerate(p):
            out[i] += v
    return out


def place(buf, s, at):
    start = secs(at)
    for i, v in enumerate(s):
        if start + i < len(buf):
            buf[start + i] += v


def tone(f, dur, vol=0.5, decay=6.0, harm=(1.0, 0.3, 0.1)):
    out = []
    for i in range(secs(dur)):
        t = i / RATE
        v = sum(h * math.sin(TAU * f * (k + 1) * t) for k, h in enumerate(harm))
        out.append(v * vol * math.exp(-t * decay))
    return fade(out, 0.002, 0.03)


def sweep(f0, f1, dur, vol=0.5, harm=(1.0, 0.4, 0.2), env=None):
    out = []
    ph = 0.0
    n = secs(dur)
    for i in range(n):
        t = i / n
        f = f0 + (f1 - f0) * t
        ph += TAU * f / RATE
        e = env(t) if env else math.sin(math.pi * t)
        out.append(sum(h * math.sin(ph * (k + 1)) for k, h in enumerate(harm)) * vol * e)
    return fade(out, 0.003, 0.02)


def chord(notes, dur, decay=5.0, vol=0.3):
    """Stereo arpeggio: notes are (start seconds, frequency)."""
    n = secs(dur)
    left = [0.0] * n
    right = [0.0] * n
    for idx, (st, f) in enumerate(notes):
        pan = (idx % 3 - 1) * 0.35
        t0 = secs(st)
        for i in range(t0, n):
            t = (i - t0) / RATE
            v = (math.sin(TAU * f * t) + 0.3 * math.sin(TAU * f * 2 * t) + 0.12 * math.sin(TAU * f * 3 * t)) * math.exp(-t * decay) * vol
            left[i] += v * (1.0 - pan)
            right[i] += v * (1.0 + pan)
    return fade(left, 0.002, 0.08), fade(right, 0.002, 0.08)


# ---------- Pet voices ----------
# Each pet's own sound (sounds/pet_*.wav) is made from a real animal
# recording by tools/make_pet_sounds.py, not here.


def egg_wobble():
    s = [0.0] * secs(0.5)
    for st, f in ((0.0, 320), (0.16, 280), (0.32, 340)):
        place(s, tone(f, 0.12, 0.45, 30, (1.0, 0.5, 0.25)), st)
    return fade(s)


def hatch():
    left, right = chord([(0.35, 523.25), (0.45, 659.25), (0.55, 783.99), (0.7, 1046.5)], 1.6, 3.5)
    r = random.Random(8)
    for k in range(4):
        crack = [v * math.exp(-i / 300) for i, v in enumerate(noise(secs(0.04), 10 + k))]
        at = k * 0.08
        place(left, [c * 0.6 for c in crack], at)
        place(right, [c * 0.6 for c in crack], at)
    return left, right


# ---------- Needs and tasks ----------

def need_chime():
    return chord([(0.0, 880.0), (0.09, 1174.66)], 0.6, 6.0, 0.25)


def task_sleep():
    out = []
    n = secs(2.0)
    nz = lowpass(noise(n, 11), 0.05)
    for i in range(n):
        t = i / RATE
        breath = max(0.0, math.sin(TAU * 0.5 * t)) ** 2
        out.append((nz[i] * 0.9 + 0.25 * math.sin(TAU * 90 * t) * breath) * breath * 0.6)
    return loopify(out)


def task_wash():
    n = secs(2.0)
    nz = noise(n, 12)
    hi = [v - l for v, l in zip(nz, lowpass(nz, 0.2))]
    r = random.Random(13)
    out = [h * 0.15 for h in hi]
    for k in range(14):
        place(out, sweep(r.uniform(400, 900), r.uniform(900, 1600), 0.05, 0.25, (1.0,)), r.uniform(0.0, 1.9))
    return loopify(out)


def task_play():
    out = [0.0] * secs(1.6)
    for k, at in enumerate((0.0, 0.5, 0.9, 1.2)):
        place(out, sweep(300 - k * 30, 160, 0.18, 0.5, (1.0, 0.3)), at)
    return loopify(out, 20)


def task_vet():
    out = [0.0] * secs(1.0)
    place(out, tone(1500, 0.12, 0.3, 4, (1.0,)), 0.0)
    return loopify(out, 10)


def task_bowl():
    out = [0.0] * secs(0.8)
    r = random.Random(16)
    for k in range(10):
        place(out, tone(r.uniform(2500, 4000), 0.05, 0.2, 60, (1.0, 0.3)), 0.05 + k * 0.06)
    place(out, tone(700, 0.3, 0.3, 12, (1.0, 0.6, 0.3)), 0.0)
    return fade(out)


# ---------- Rewards and shops ----------

def coins():
    out = [0.0] * secs(0.7)
    for k, f in enumerate((1975.5, 2637.0, 2349.3, 3136.0)):
        place(out, tone(f, 0.35, 0.22, 9, (1.0, 0.5, 0.3)), k * 0.07)
    return fade(out)


def grow_up():
    return chord([(0.0, 523.25), (0.12, 659.25), (0.24, 783.99), (0.36, 1046.5), (0.5, 1318.5)], 1.4, 3.5)


def eat():
    out = [0.0] * secs(0.6)
    for k in range(4):
        crunch = [v * math.exp(-i / 700) * 0.5 for i, v in enumerate(lowpass(noise(secs(0.08), 20 + k), 0.4))]
        place(out, crunch, k * 0.14)
    return fade(out)


def drink():
    out = [0.0] * secs(0.6)
    for k in range(4):
        place(out, sweep(300, 700, 0.1, 0.35, (1.0, 0.3)), k * 0.13)
    return fade(out)


def buy():
    out = [0.0] * secs(0.6)
    place(out, [v * math.exp(-i / 500) * 0.5 for i, v in enumerate(noise(secs(0.06), 30))], 0.0)
    place(out, tone(2093, 0.5, 0.3, 6, (1.0, 0.4, 0.2)), 0.08)
    place(out, tone(2637, 0.4, 0.25, 6, (1.0, 0.4, 0.2)), 0.16)
    return fade(out)


def no_money():
    out = [0.0] * secs(0.4)
    place(out, tone(180, 0.15, 0.4, 4, (1.0, 0.6, 0.4, 0.3)), 0.0)
    place(out, tone(150, 0.2, 0.4, 4, (1.0, 0.6, 0.4, 0.3)), 0.17)
    return fade(out)


def trade():
    l1 = sweep(400, 900, 0.3, 0.3, (1.0, 0.2))
    left, right = chord([(0.3, 783.99), (0.4, 987.77)], 0.9, 5.0, 0.25)
    place(left, l1, 0.0)
    place(right, list(reversed(l1)), 0.0)
    return left, right


def gift():
    return chord([(0.0, 659.25), (0.1, 783.99), (0.2, 987.77), (0.3, 1318.5), (0.45, 1567.98)], 1.5, 3.0)


def info():
    out = tone(1200, 0.12, 0.2, 18, (1.0, 0.3))
    return out


# ---------- Travel ----------

def walk():
    out = [0.0] * secs(1.0)
    for k in range(4):
        step = [v * math.exp(-i / 500) * 0.45 for i, v in enumerate(lowpass(noise(secs(0.07), 40 + k), 0.25))]
        place(out, step, k * 0.25)
    return loopify(out, 10)


# ---------- Places (true stereo, 4 second loops) ----------

def amb(seed, base_cut, base_vol, events):
    n = secs(4.2)
    l = [v * base_vol for v in lowpass(noise(n, seed), base_cut)]
    r = [v * base_vol for v in lowpass(noise(n, seed + 1), base_cut)]
    rnd = random.Random(seed + 2)
    for make, count in events:
        for k in range(count):
            s = make(rnd)
            at = rnd.uniform(0.0, 3.9)
            pan = rnd.uniform(-0.8, 0.8)
            place(l, [v * (1 - pan) for v in s], at)
            place(r, [v * (1 + pan) for v in s], at)
    return loopify(l, 150), loopify(r, 150)


def amb_home():
    return amb(70, 0.02, 0.05, [(lambda r: tone(2400, 0.03, 0.05, 80, (1.0,)), 8)])


def amb_town():
    return amb(80, 0.05, 0.12, [(lambda r: sweep(r.uniform(180, 260), r.uniform(150, 300), 0.25, 0.04, (1.0, 0.5, 0.3)), 14)])


def amb_shop():
    return amb(90, 0.04, 0.07, [(lambda r: tone(r.choice([1318.5, 1568.0, 1760.0]), 0.6, 0.04, 4, (1.0, 0.3)), 3)])


def amb_park():
    return amb(100, 0.03, 0.06, [(lambda r: sweep(r.uniform(2500, 3500), r.uniform(3000, 4200), 0.08, 0.06, (1.0,)), 18)])


def amb_pool():
    def splash(r):
        return [v * math.exp(-i / 2000) * 0.1 for i, v in enumerate(noise(secs(0.15), r.randint(0, 999)))]
    return amb(110, 0.08, 0.1, [(splash, 6), (lambda r: sweep(r.uniform(500, 800), r.uniform(900, 1400), 0.05, 0.05, (1.0,)), 10)])


def amb_arcade():
    # Game machines beeping and bleeping around a busy room.
    def bleep(r):
        f = r.choice([523.3, 659.3, 784.0, 1046.5, 1318.5])
        return sweep(f, f * r.choice([1.5, 2.0, 0.75]), r.uniform(0.06, 0.14), 0.05, (1.0, 0.3))
    def jingle(r):
        out = [0.0] * secs(0.5)
        for k, f in enumerate(r.choice([(784.0, 988.0, 1174.7), (659.3, 784.0, 1046.5)])):
            place(out, tone(f, 0.12, 0.05, 20, (1.0, 0.4)), k * 0.09)
        return out
    return amb(150, 0.05, 0.09, [(bleep, 16), (jingle, 3)])


def amb_clinic():
    return amb(140, 0.02, 0.05, [(lambda r: tone(1000, 0.08, 0.04, 10, (1.0,)), 4)])



# ---------- Paw Haven's own places and things ----------

def page_turn(seed, vol=0.3):
    n = secs(0.22)
    nz = noise(n, seed)
    out = []
    y = 0.0
    for i in range(n):
        t = i / n
        y += (0.05 + 0.4 * t) * (nz[i] - y)
        out.append(y * math.sin(math.pi * t) * vol)
    return out


def task_story():
    # Pages turning and a soft music box while the story is read.
    out = [0.0] * secs(2.0)
    place(out, page_turn(201, 0.5), 0.05)
    for at, f in ((0.4, 1046.5), (0.7, 1318.5), (1.0, 1568.0), (1.3, 1318.5), (1.6, 1174.7)):
        place(out, tone(f, 0.6, 0.12, 7.0, (1.0, 0.15, 0.05)), at)
    return loopify(out)


def task_stars():
    # High twinkles, like stars, over a soft night wind.
    out = [v * 0.06 for v in lowpass(noise(secs(2.0), 202), 0.01)]
    r = random.Random(203)
    for k in range(14):
        place(out, tone(r.choice([2093.0, 2349.3, 2637.0, 3136.0, 3520.0]), 0.35, 0.07, 9.0, (1.0, 0.2)), r.uniform(0.0, 1.7))
    return loopify(out)


def scooter():
    # Little wheels rolling, with a click at each crack in the path.
    n = secs(1.0)
    out = [v * 0.25 for v in lowpass(noise(n, 210), 0.04)]
    for k in range(n):
        out[k] += 0.05 * math.sin(TAU * 95 * k / RATE)
    for at in (0.1, 0.6):
        place(out, [v * math.exp(-i / 120) * 0.35 for i, v in enumerate(noise(secs(0.02), 211))], at)
    return loopify(out, 10)


def skates():
    # A rocket roar that rises and zooms away.
    n = secs(0.9)
    nz = noise(n, 220)
    out = []
    y = 0.0
    for i in range(n):
        t = i / n
        y += (0.03 + 0.35 * t) * (nz[i] - y)
        out.append((y * 1.1 + 0.15 * math.sin(TAU * (60 + 200 * t) * i / RATE)) * math.sin(math.pi * t))
    return fade(out)


def ribbon():
    # A short fanfare, then the crowd claps.
    left, right = chord([(0.0, 523.25), (0.15, 659.25), (0.3, 783.99), (0.45, 1046.5), (0.45, 783.99), (0.45, 659.25)], 2.2, 2.2, 0.2)
    r = random.Random(230)
    for k in range(60):
        clap = [v * math.exp(-i / 180) * 0.25 for i, v in enumerate(lowpass(noise(secs(0.03), 300 + k), 0.6))]
        place(left if k % 2 else right, clap, 0.6 + r.uniform(0.0, 1.4))
    return left, right


def gear():
    # Something new to ride: a jingle and a zoom up.
    left, right = chord([(0.0, 783.99), (0.1, 987.77), (0.2, 1174.7)], 0.9, 5.0, 0.25)
    z = sweep(200, 900, 0.5, 0.25, (1.0, 0.3))
    place(left, z, 0.3)
    place(right, z, 0.35)
    return left, right


def avatar():
    # A soft swish when you change how you look.
    n = secs(0.25)
    nz = noise(n, 240)
    out = []
    y = 0.0
    for i in range(n):
        t = i / n
        y += (0.02 + 0.3 * (1 - t)) * (nz[i] - y)
        out.append(y * math.sin(math.pi * t) * 0.6)
    place(out, tone(1568.0, 0.2, 0.12, 14.0, (1.0, 0.2)), 0.08)
    return fade(out)


def amb_show():
    # A crowd talking quietly in the stands, and a few claps.
    def clap(r):
        return [v * math.exp(-i / 160) * 0.12 for i, v in enumerate(lowpass(noise(secs(0.03), r.randint(0, 999)), 0.6))]
    return amb(250, 0.06, 0.12, [(lambda r: sweep(r.uniform(200, 320), r.uniform(180, 340), 0.3, 0.03, (1.0, 0.5, 0.3)), 18), (clap, 8)])


def amb_lighthouse():
    # Slow waves on the rocks and gulls far away.
    n = secs(4.2)
    l = lowpass(noise(n, 260), 0.05)
    r = lowpass(noise(n, 261), 0.05)
    for i in range(n):
        t = i / RATE
        wl = 0.5 + 0.5 * math.sin(TAU * t / 4.2)
        wr = 0.5 + 0.5 * math.sin(TAU * t / 4.2 + 1.2)
        l[i] *= 0.08 + 0.25 * wl * wl
        r[i] *= 0.08 + 0.25 * wr * wr
    rnd = random.Random(262)
    for k in range(4):
        g = sweep(rnd.uniform(1500, 1800), rnd.uniform(1100, 1300), 0.35, 0.05, (1.0, 0.3))
        place(l if k % 2 else r, g, rnd.uniform(0.0, 3.6))
    return loopify(l, 150), loopify(r, 150)


def amb_library():
    # A quiet room: a clock ticking and pages now and then.
    return amb(270, 0.02, 0.03, [(lambda r: tone(2600, 0.02, 0.05, 90, (1.0,)), 8),
                                 (lambda r: page_turn(r.randint(0, 999), 0.12), 2)])


# ---------- Paw Haven 1.2.0: new places and things ----------

def amb_salon():
    # A calm salon: soft music box notes, water running, a dryer far away.
    def note(r):
        return tone(r.choice([659.3, 784.0, 880.0, 987.8, 1174.7]), 0.7, 0.035, 4, (1.0, 0.25))
    def water(r):
        return [v * 0.05 for v in lowpass(noise(secs(0.6), r.randint(0, 999)), 0.3)]
    return amb(300, 0.02, 0.04, [(note, 6), (water, 2)])


def amb_camp():
    # Night: crickets, and a campfire crackling close by.
    def cricket(r):
        out = [0.0] * secs(0.3)
        f = r.uniform(4200, 4800)
        for k in range(3):
            place(out, tone(f, 0.04, 0.035, 40, (1.0,)), k * 0.07)
        return out
    def crackle(r):
        return [v * math.exp(-i / 90) * 0.25 for i, v in enumerate(noise(secs(0.02), r.randint(0, 9999)))]
    return amb(310, 0.03, 0.05, [(cricket, 10), (crackle, 40)])


def amb_beach():
    # Big waves rolling in, and gulls.
    n = secs(4.2)
    l = lowpass(noise(n, 320), 0.08)
    r = lowpass(noise(n, 321), 0.08)
    for i in range(n):
        t = i / RATE
        wl = 0.5 + 0.5 * math.sin(TAU * t / 4.2)
        wr = 0.5 + 0.5 * math.sin(TAU * t / 4.2 + 0.8)
        l[i] *= 0.06 + 0.32 * wl ** 3
        r[i] *= 0.06 + 0.32 * wr ** 3
    rnd = random.Random(322)
    for k in range(3):
        g = sweep(rnd.uniform(1700, 2000), rnd.uniform(1200, 1400), 0.3, 0.05, (1.0, 0.4))
        place(l if k % 2 else r, g, rnd.uniform(0.0, 3.6))
    return loopify(l, 150), loopify(r, 150)


def amb_woods():
    # Leaves in the wind, birds, and a woodpecker.
    def bird(r):
        return sweep(r.uniform(2800, 3600), r.uniform(2200, 4200), 0.12, 0.05, (1.0,))
    def knock(r):
        out = [0.0] * secs(0.5)
        for k in range(5):
            place(out, [v * math.exp(-i / 120) * 0.12 for i, v in enumerate(lowpass(noise(secs(0.02), r.randint(0, 999)), 0.4))], k * 0.08)
        return out
    return amb(330, 0.04, 0.07, [(bird, 10), (knock, 1)])


def salon():
    # Scissors snip snip, then a little blow-dryer whoosh.
    out = [0.0] * secs(1.2)
    for k in range(3):
        snip = [v * math.exp(-i / 200) * 0.4 for i, v in enumerate(noise(secs(0.04), 340 + k))]
        place(out, snip, k * 0.15)
    dry = lowpass(noise(secs(0.6), 345), 0.2)
    dry = [v * 0.35 * math.sin(math.pi * i / len(dry)) for i, v in enumerate(dry)]
    place(out, dry, 0.55)
    return fade(out)


def stroller():
    # Wheels rolling with a soft squeak, as a loop.
    out = [0.0] * secs(1.0)
    roll = lowpass(noise(secs(1.0), 350), 0.05)
    for i, v in enumerate(roll):
        out[i] += v * 0.25
    for k in range(2):
        place(out, sweep(1400, 1700, 0.08, 0.05, (1.0, 0.3)), 0.2 + k * 0.5)
    return loopify(out, 20)


def rustle():
    out = lowpass(noise(secs(0.7), 360), 0.35)
    return fade([v * 0.4 * (0.5 + 0.5 * math.sin(TAU * 7 * i / RATE)) for i, v in enumerate(out)])


def egg_found():
    # A happy rising tune.
    l, r = chord([(0.0, 523.3), (0.1, 659.3), (0.2, 784.0), (0.3, 1046.5), (0.42, 1318.5)], 1.2, 4.0, 0.25)
    return l, r


def shell():
    # A clear little "ting", like a shell held up to the light.
    return fade(mix(tone(1760, 0.6, 0.3, 6, (1.0, 0.2)), tone(2637, 0.5, 0.15, 8, (1.0,))))


def splash():
    out = [v * math.exp(-i / 6000) * 0.5 for i, v in enumerate(lowpass(noise(secs(0.6), 370), 0.4))]
    return fade(out)


def fishing():
    # The line whizzes out, then a plop in the water.
    out = [0.0] * secs(1.0)
    place(out, sweep(2200, 900, 0.4, 0.12, (1.0, 0.2)), 0.0)
    place(out, [v * math.exp(-i / 1500) * 0.4 for i, v in enumerate(lowpass(noise(secs(0.2), 380), 0.3))], 0.5)
    return fade(out)


def cheer():
    # A crowd cheering and clapping.
    n = secs(1.6)
    l = [0.0] * n
    r = [0.0] * n
    rnd = random.Random(390)
    for k in range(60):
        c = [v * math.exp(-i / 160) * 0.15 for i, v in enumerate(lowpass(noise(secs(0.03), rnd.randint(0, 9999)), 0.6))]
        at = rnd.uniform(0.0, 1.4)
        pan = rnd.uniform(-0.8, 0.8)
        place(l, [v * (1 - pan) for v in c], at)
        place(r, [v * (1 + pan) for v in c], at)
    for k in range(6):
        v = sweep(rnd.uniform(300, 500), rnd.uniform(500, 800), 0.6, 0.05, (1.0, 0.5, 0.3))
        at = rnd.uniform(0.0, 0.8)
        place(l if k % 2 else r, v, at)
    return fade(l, 0.01, 0.3), fade(r, 0.01, 0.3)


# ---------- Pet Show Star (Paw Haven 1.4.0) ----------

def amb_mall():
    # A big hall: a far-off crowd, soft chimes and footsteps.
    def chime(r):
        return tone(r.choice([523.25, 659.25, 783.99, 1046.5]), 0.9, 0.05, 3.0, (1.0, 0.2))

    def step(r):
        return [v * math.exp(-i / 260) * 0.10 for i, v in enumerate(lowpass(noise(secs(0.05), r.randint(0, 9999)), 0.25))]
    return amb(410, 0.05, 0.5, [(chime, 5), (step, 14)])


def show_level():
    # Climbing: quick notes going up, then a bright one that stays.
    return chord([(0.0, 523.25), (0.07, 587.33), (0.14, 659.25), (0.21, 783.99), (0.28, 880.0), (0.35, 1046.5), (0.35, 1318.5)], 1.2, 4.5, 0.26)


def treat():
    # Two crunches and a happy little ding.
    out = [0.0] * secs(0.7)
    for k, at in enumerate((0.0, 0.16)):
        place(out, [v * math.exp(-i / 900) * 0.5 for i, v in enumerate(lowpass(noise(secs(0.11), 420 + k), 0.45))], at)
    place(out, tone(1318.5, 0.35, 0.25, 9.0), 0.33)
    return fade(out)


def correct():
    return chord([(0.0, 880.0), (0.08, 1318.5)], 0.4, 9.0, 0.28)


def wrong():
    # Soft and low, never harsh.
    return mix(tone(311.1, 0.3, 0.22, 9.0), [0.0] * secs(0.12) + tone(261.6, 0.3, 0.22, 8.0))


def hop():
    # A spring up, and paws landing.
    out = [0.0] * secs(0.45)
    place(out, sweep(260, 900, 0.22, 0.3, (1.0, 0.3)), 0.0)
    place(out, [v * math.exp(-i / 500) * 0.45 for i, v in enumerate(lowpass(noise(secs(0.08), 430), 0.12))], 0.3)
    return fade(out)


def pull():
    # The rope creaks and the sled slides over the ground.
    n = secs(0.8)
    slide = lowpass(noise(n, 440), 0.10)
    out = [v * 0.8 * math.sin(math.pi * i / n) for i, v in enumerate(slide)]
    place(out, sweep(170, 240, 0.25, 0.14, (1.0, 0.7, 0.5)), 0.05)
    place(out, sweep(190, 260, 0.2, 0.12, (1.0, 0.7, 0.5)), 0.35)
    return fade(out)


def race_start():
    # Three beeps and a long one.
    out = [0.0] * secs(1.7)
    for k in range(3):
        place(out, tone(660.0, 0.16, 0.3, 4.0), 0.35 * k)
    place(out, tone(1320.0, 0.6, 0.34, 3.0), 1.05)
    return fade(out)


def gallop():
    # Hoofbeats: ta-da-dum, ta-da-dum.
    out = [0.0] * secs(1.1)
    for k in range(3):
        for j, (at, vol) in enumerate(((0.0, 0.4), (0.09, 0.45), (0.18, 0.6))):
            hit = [v * math.exp(-i / 420) * vol for i, v in enumerate(lowpass(noise(secs(0.07), 450 + k * 3 + j), 0.14))]
            place(out, hit, 0.36 * k + at)
            place(out, tone(120.0 - 12 * j, 0.07, vol * 0.5, 40.0, (1.0, 0.2)), 0.36 * k + at)
    return fade(out)


def goal():
    return chord([(0.0, 659.25), (0.1, 830.6), (0.2, 987.77), (0.32, 1318.5)], 1.0, 5.0, 0.28)


def achievement():
    # A little fanfare.
    return chord([(0.0, 523.25), (0.12, 523.25), (0.2, 523.25), (0.3, 783.99), (0.3, 659.25), (0.55, 1046.5), (0.55, 1318.5)], 1.7, 3.2, 0.26)


def farewell():
    # Soft, slow and warm, like a lullaby.
    return chord([(0.0, 392.0), (0.0, 261.63), (0.7, 329.63), (1.4, 293.66), (1.4, 196.0), (2.2, 261.63), (2.2, 329.63), (2.2, 392.0)], 4.6, 1.1, 0.16)


# ---------- Menus ----------

def menu_move():
    return tone(1500, 0.04, 0.2, 60, (1.0, 0.2))


def menu_select():
    return chord([(0.0, 784.0), (0.05, 1046.5)], 0.25, 14.0)


def menu_open():
    return chord([(0.0, 523.25), (0.06, 659.25), (0.12, 783.99)], 0.35, 10.0)


def menu_close():
    return chord([(0.0, 783.99), (0.06, 523.25)], 0.3, 11.0)


def menu_edge():
    return tone(220, 0.08, 0.3, 30, (1.0, 0.5))


SOUNDS = {
    "egg_wobble.wav": egg_wobble, "hatch.wav": hatch, "need_chime.wav": need_chime,
    "task_sleep.wav": task_sleep, "task_wash.wav": task_wash, "task_play.wav": task_play,
    "task_story.wav": task_story, "task_vet.wav": task_vet, "task_stars.wav": task_stars,
    "task_bowl.wav": task_bowl, "coins.wav": coins, "grow_up.wav": grow_up, "eat.wav": eat,
    "drink.wav": drink, "buy.wav": buy, "no_money.wav": no_money, "ribbon.wav": ribbon,
    "gear.wav": gear, "avatar.wav": avatar,
    "trade.wav": trade, "gift.wav": gift, "info.wav": info, "walk.wav": walk, "scooter.wav": scooter,
    "skates.wav": skates, "amb_home.wav": amb_home, "amb_town.wav": amb_town, "amb_shop.wav": amb_shop,
    "amb_park.wav": amb_park, "amb_pool.wav": amb_pool, "amb_lighthouse.wav": amb_lighthouse,
    "amb_library.wav": amb_library, "amb_clinic.wav": amb_clinic, "amb_show.wav": amb_show, "amb_arcade.wav": amb_arcade,
    "menu_move.wav": menu_move, "menu_select.wav": menu_select, "menu_open.wav": menu_open,
    "menu_close.wav": menu_close, "menu_edge.wav": menu_edge,
    "amb_salon.wav": amb_salon, "amb_camp.wav": amb_camp, "amb_beach.wav": amb_beach, "amb_woods.wav": amb_woods,
    "salon.wav": salon, "stroller.wav": stroller, "rustle.wav": rustle, "egg_found.wav": egg_found,
    "shell.wav": shell, "splash.wav": splash, "fishing.wav": fishing, "cheer.wav": cheer,
    "amb_mall.wav": amb_mall, "show_level.wav": show_level, "treat.wav": treat, "correct.wav": correct, "wrong.wav": wrong,
    "hop.wav": hop, "pull.wav": pull, "race_start.wav": race_start, "gallop.wav": gallop, "goal.wav": goal, "achievement.wav": achievement, "farewell.wav": farewell,
}


def main():
    os.makedirs(OUT, exist_ok=True)
    names = sys.argv[1:] or list(SOUNDS)
    for k, name in enumerate(names, 1):
        result = SOUNDS[name]()
        if isinstance(result, tuple):
            write_stereo(name, result[0], result[1])
        else:
            write_mono(name, result)
        if k * 10 // len(names) != (k - 1) * 10 // len(names):
            print(f"{k * 100 // len(names)}% ({k} of {len(names)}): {name}", flush=True)


if __name__ == "__main__":
    main()
