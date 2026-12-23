#!/usr/bin/env python3
"""Make each pet's own sound (sounds/pet_*.wav) from real animal recordings.

Every pet sounds like its animal: puppies bark, kittens meow, pigs oink.
The recordings are free to share (Creative Commons or public domain) and come
from Wikimedia Commons. tools/pet_sounds.json lists, for each pet, the
recording, its license and who made it, and which part of it is used.
CREDITS.txt names everyone, as their licenses ask.

Magical pets get a little extra on top of a real animal: the Unicorn's neigh
sparkles, the Dragon's roar is deeper with a puff of fire, and so on.

Output: 24-bit, 48,000 Hz, uncompressed WAV, the same on both sides (like
Paw Haven's other sounds, so NVGT can place them).

Needs: python3 with numpy, and ffmpeg. Downloads go to tools/.sound-cache.
Run:        python3 tools/make_pet_sounds.py
Only some:  python3 tools/make_pet_sounds.py puppy kitten
"""

import json
import os
import subprocess
import sys
import time
import urllib.request
import wave

import numpy as np

RATE = 48000
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CACHE = os.path.join(HERE, ".sound-cache")
OUT = os.path.join(ROOT, "sounds")
UA = {"User-Agent": "Mozilla/5.0 PawHavenPetSounds/1.0 (makes game sounds from free recordings)"}


def download(url):
    os.makedirs(CACHE, exist_ok=True)
    url = url.split("?")[0]
    path = os.path.join(CACHE, url.rsplit("/", 1)[-1])
    if not os.path.exists(path):
        for attempt in range(5):
            try:
                data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()
                break
            except Exception:
                time.sleep(20 * (attempt + 1))
        else:
            raise RuntimeError("Could not download " + url)
        with open(path + ".part", "wb") as f:
            f.write(data)
        os.replace(path + ".part", path)
    return path


def decode(path, start, length, af=None):
    """The part of a recording from start, length seconds long, as mono floats.
    af: an ffmpeg filter for cleaning it, like "afftdn" to take away hiss."""
    cmd = ["ffmpeg", "-loglevel", "error", "-ss", str(start), "-t", str(length), "-i", path]
    if af:
        cmd += ["-af", af]
    cmd += ["-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def highpass(x, cutoff=60.0):
    # Takes away rumble from wind and handling noise.
    a = np.exp(-2 * np.pi * cutoff / RATE)
    y = np.zeros_like(x)
    prev_x = prev_y = 0.0
    for i, v in enumerate(x):
        prev_y = a * (prev_y + v - prev_x)
        prev_x = v
        y[i] = prev_y
    return y


def trim_quiet(x, level=0.04):
    """Cuts quiet bits off both ends (level is part of the loudest point)."""
    env = np.abs(x)
    win = int(RATE * 0.02)
    env = np.convolve(env, np.ones(win) / win, mode="same")
    loud = np.where(env > env.max() * level)[0]
    if len(loud) == 0:
        return x
    a = max(0, loud[0] - int(RATE * 0.03))
    b = min(len(x), loud[-1] + int(RATE * 0.06))
    return x[a:b]


def fade(x, fin=0.01, fout=0.08):
    n_in = min(len(x) // 4, int(RATE * fin))
    n_out = min(len(x) // 3, int(RATE * fout))
    x = x.copy()
    if n_in:
        x[:n_in] *= np.linspace(0, 1, n_in)
    if n_out:
        x[-n_out:] *= np.linspace(1, 0, n_out) ** 2
    return x


def pitch(x, factor):
    """Higher (factor above 1) or lower and slower, like a faster or slower tape."""
    n = int(len(x) / factor)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x)


def echo(x, delays=(0.07, 0.13, 0.21, 0.33), gain=0.35):
    """A soft echo, as if in a big open space (for magical pets)."""
    tail = int(RATE * (max(delays) + 0.4))
    y = np.concatenate([x, np.zeros(tail)])
    for k, d in enumerate(delays):
        s = int(RATE * d)
        y[s:s + len(x)] += x * gain * (0.75 ** k)
    return y


def tone(freq, dur, vol, decay):
    t = np.arange(int(RATE * dur)) / RATE
    return vol * np.exp(-decay * t) * (np.sin(2 * np.pi * freq * t) + 0.25 * np.sin(4 * np.pi * freq * t))


def sparkle(length, seed=1, notes=(1568.0, 1975.5, 2349.3, 2637.0, 3136.0), vol=0.05):
    """Little bells all through a sound, for magic."""
    rnd = np.random.default_rng(seed)
    y = np.zeros(length + int(RATE * 0.5))
    for k in range(max(4, int(length / RATE * 7))):
        at = int(rnd.uniform(0, max(1, length - RATE * 0.1)))
        b = tone(rnd.choice(notes), 0.45, vol, 9.0)
        y[at:at + len(b)] += b
    return y


def bells(length, vol=0.14):
    """Sleigh bells jingling."""
    rnd = np.random.default_rng(7)
    y = np.zeros(length + int(RATE * 0.3))
    for k in range(int(length / RATE * 14)):
        at = int(rnd.uniform(0, max(1, length - RATE * 0.1)))
        b = tone(rnd.uniform(3800, 5200), 0.12, vol, 30.0) + tone(rnd.uniform(2600, 3200), 0.12, vol * 0.6, 35.0)
        y[at:at + len(b)] += b
    return y


def whoosh(length, vol=0.25):
    """A puff of fire: rushing noise that swells and fades."""
    rnd = np.random.default_rng(3)
    n = rnd.standard_normal(length)
    out = np.zeros(length)
    y = 0.0
    for i in range(length):
        y += 0.08 * (n[i] - y)
        out[i] = y
    env = np.sin(np.linspace(0, np.pi, length)) ** 1.5
    return out / (np.abs(out).max() + 1e-9) * env * vol


def mix(a, b):
    n = max(len(a), len(b))
    return np.pad(a, (0, n - len(a))) + np.pad(b, (0, n - len(b)))


def loudest_start(path, length):
    """Where the loudest part of a recording begins (for "start": "auto")."""
    x = decode(path, 0.0, 180.0, None)
    hop = int(RATE * 0.05)
    frames = np.sqrt(np.add.reduceat(x * x, np.arange(0, len(x), hop)) / hop)
    win = max(1, int(length / 0.05))
    if len(frames) <= win:
        return 0.0
    sums = np.convolve(frames, np.ones(win), mode="valid")
    return max(0.0, float(np.argmax(sums)) * 0.05)


def make(spec):
    path = download(spec["url"])
    start = spec["start"]
    if start == "auto":
        start = loudest_start(path, spec["length"])
    x = decode(path, start, spec["length"], spec.get("af"))
    x = highpass(x)
    x = trim_quiet(x, spec.get("trim", 0.04))
    if spec.get("pitch"):
        x = pitch(x, spec["pitch"])
    x = x / (np.abs(x).max() + 1e-9) * 0.85
    for fx in spec.get("magic", []):
        if fx == "echo":
            x = echo(x)
        elif fx == "sparkle":
            x = mix(x, sparkle(len(x)))
        elif fx == "bells":
            x = mix(x, bells(len(x)))
        elif fx == "fire":
            x = mix(x, np.concatenate([np.zeros(int(len(x) * 0.55)), whoosh(int(RATE * 0.9))]))
    x = fade(x)
    peak = np.abs(x).max()
    if peak > 0:
        x = x / peak * 0.89  # about -1 dB, leaving room
    return x


def write(name, x):
    v = np.clip(np.round(x * 8388607.0), -8388608, 8388607).astype("<i4")
    three = v.view(np.uint8).reshape(-1, 4)[:, :3]   # 24-bit samples
    stereo = np.repeat(three, 2, axis=0)              # the same on both sides
    with wave.open(os.path.join(OUT, name), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(3)
        w.setframerate(RATE)
        w.writeframes(stereo.tobytes())


def write_credits(pets):
    lines = ["Paw Haven: who made the pets' sounds",
             "=====================================",
             "",
             "Each pet's sound is made from a real animal recording, shared freely by the",
             "people below on Wikimedia Commons. Paw Haven uses a short part of each,",
             "cleaned up and made louder or softer (and, for magical pets, with a little",
             "magic added). The changed sounds are shared under the same licenses.",
             "Licenses: https://creativecommons.org/licenses/",
             ""]
    for name, spec in pets.items():
        page = spec.get("page") or "https://commons.wikimedia.org/wiki/File:" + spec["title"].replace(" ", "_")
        lines.append(f"pet_{name}.wav ({spec['pet']}): \"{spec['title']}\" by {spec['artist']}, {spec['license']}.")
        if spec.get("note"):
            lines.append(f"  {spec['note']}")
        lines.append(f"  {page}")
    lines += ["", "All other sounds in Paw Haven were made for it from scratch (tools/generate_sounds.py).", ""]
    # The pets' pictures: real photos (tools/make_pet_pictures.py).
    pics_path = os.path.join(HERE, "pet_pictures.json")
    if os.path.exists(pics_path):
        with open(pics_path, encoding="utf-8") as f:
            pics = json.load(f)
        lines += ["Paw Haven: who took the pets' photos",
                  "====================================",
                  "",
                  "Each pet's picture is a real photo of the animal, shared freely by the",
                  "people below on Wikimedia Commons. Paw Haven uses a square part of each,",
                  "made smaller. Magical pets have their magic drawn on top by the game.",
                  "The changed pictures are shared under the same licenses.",
                  ""]
        for name, spec in pics.items():
            if "license" not in spec:
                continue
            lines.append(f"pictures/pet_{name}.png ({spec['pet']}): \"{spec['file'].replace('_', ' ')}\" by {spec['artist']}, {spec['license']}.")
            lines.append(f"  {spec['url']}")
        lines.append("")
    with open(os.path.join(ROOT, "CREDITS.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def main():
    with open(os.path.join(HERE, "pet_sounds.json"), encoding="utf-8") as f:
        pets = json.load(f)
    write_credits(pets)
    names = sys.argv[1:] or list(pets)
    for k, name in enumerate(names, 1):
        write(f"pet_{name}.wav", make(pets[name]))
        if k * 10 // len(names) != (k - 1) * 10 // len(names):
            print(f"{k * 100 // len(names)}% ({k} of {len(names)}): pet_{name}.wav", flush=True)


if __name__ == "__main__":
    main()
