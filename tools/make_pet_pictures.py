#!/usr/bin/env python3
"""Make each pet's own picture (pictures/pet_*.png) from a real photo.

Every pet looks like its real animal. The photos are free to share (Creative
Commons or public domain) and come from Wikimedia Commons. tools/pet_pictures.json
lists, for each pet, the photo and, if needed, which part of it to keep
("crop": left, top, right, bottom, as parts of 1). Without "crop" the middle
square is kept. CREDITS.txt names every photographer, as the licenses ask.

Magical pets use a real animal photo too; the game draws the magic on top
(a horn, wings, a glow), so the photo itself stays real.

Output: 360 by 360 pixel PNG (no quality lost to compression).

Needs: python3 with Pillow. Downloads go to tools/.picture-cache.
Run:        nix-shell -p 'python3.withPackages(p:[p.pillow])' --run 'python3 tools/make_pet_pictures.py'
Only some:  ... python3 tools/make_pet_pictures.py puppy kitten
Look first: ... python3 tools/make_pet_pictures.py --sheet sheet.png   (all pictures side by side)
"""

import json
import os
import sys
import time
import urllib.parse
import urllib.request

from PIL import Image, ImageDraw, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CACHE = os.path.join(HERE, ".picture-cache")
OUT = os.path.join(ROOT, "pictures")
SIZE = 360
UA = {"User-Agent": "PawHavenPetPictures/1.0 (makes game pictures from free photos)"}
FREE = ("CC0", "Public domain", "CC BY", "CC-BY", "CC BY-SA", "CC-BY-SA", "PD")


def get(url, tries=6):
    for attempt in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90).read()
        except Exception as e:
            print("  waiting, Wikimedia said:", e)
            time.sleep(20 * (attempt + 1))
    raise RuntimeError("Could not download " + url)


def info(files):
    """Picture address and license for each Commons file name."""
    res = {}
    for i in range(0, len(files), 40):
        titles = "|".join("File:" + f for f in files[i:i + 40])
        q = urllib.parse.urlencode({
            "action": "query", "titles": titles, "prop": "imageinfo", "format": "json",
            "iiprop": "url|extmetadata", "iiurlwidth": 900,
            "iiextmetadatafilter": "LicenseShortName|Artist|LicenseUrl"})
        data = json.loads(get("https://commons.wikimedia.org/w/api.php?" + q))
        norm = {n["to"]: n["from"] for n in data["query"].get("normalized", [])}
        for p in data["query"]["pages"].values():
            if "imageinfo" not in p:
                print("Not found:", p.get("title"))
                continue
            ii = p["imageinfo"][0]
            meta = ii.get("extmetadata", {})
            name = norm.get(p["title"], p["title"])[5:]
            artist = meta.get("Artist", {}).get("value", "unknown")
            # The artist is sometimes a web link: keep only the words.
            import re
            import html
            artist = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", artist))).strip() or "unknown"
            res[name.replace(" ", "_")] = {
                "thumb": ii["thumburl"], "page": ii["descriptionurl"],
                "license": meta.get("LicenseShortName", {}).get("value", "?"), "artist": artist}
        time.sleep(3)
    return res


def cached(url):
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, urllib.parse.unquote(url.split("?")[0].rsplit("/", 1)[-1]))
    if not os.path.exists(path):
        data = get(url)
        with open(path + ".part", "wb") as f:
            f.write(data)
        os.replace(path + ".part", path)
        time.sleep(3)
    return path


def make(spec, src):
    im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    w, h = im.size
    if "crop" in spec:
        l, t, r, b = spec["crop"]
        box = (int(l * w), int(t * h), int(r * w), int(b * h))
    else:
        s = min(w, h)
        box = ((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s)
    im = im.crop(box)
    return im.resize((SIZE, SIZE), Image.LANCZOS)


def main():
    args = sys.argv[1:]
    sheet = None
    if args[:1] == ["--sheet"]:
        sheet = args[1]
        args = args[2:]
    pets = json.load(open(os.path.join(HERE, "pet_pictures.json")))
    keys = args or list(pets)
    meta = info([pets[k]["file"].replace(" ", "_") for k in keys])
    os.makedirs(OUT, exist_ok=True)
    made = []
    for k in keys:
        spec = pets[k]
        m = meta.get(spec["file"].replace(" ", "_"))
        if m is None:
            print("Skipped", k)
            continue
        if not m["license"].startswith(FREE):
            print("Not free to share, skipped:", k, m["license"])
            continue
        spec.update({"license": m["license"], "artist": m["artist"], "url": m["page"]})
        im = make(spec, cached(m["thumb"]))
        im.save(os.path.join(OUT, "pet_" + k + ".png"), optimize=True)
        made.append((k, im))
        print("Made", k, "-", m["license"], "-", m["artist"][:50])
    with open(os.path.join(HERE, "pet_pictures.json"), "w") as f:
        json.dump(pets, f, indent=1, ensure_ascii=False)
    if sheet and made:
        cols = 8
        rows = (len(made) + cols - 1) // cols
        cell = 180
        page = Image.new("RGB", (cols * cell, rows * (cell + 20)), "white")
        d = ImageDraw.Draw(page)
        for i, (k, im) in enumerate(made):
            x, y = (i % cols) * cell, (i // cols) * (cell + 20)
            page.paste(im.resize((cell - 4, cell - 4)), (x + 2, y + 2))
            d.text((x + 4, y + cell), k, fill="black")
        page.save(sheet)


if __name__ == "__main__":
    main()
