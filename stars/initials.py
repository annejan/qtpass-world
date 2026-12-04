"""The initials of everyone who has no picture (and of a donor who has none, keyed "$" and their login): one
white-on-clear PNG each, the size of a portrait, which the sky (stars/sky.py) lays on their disc in a deep shade
of its colour. Lato, as their names are; a name Lato cannot draw (Chinese) its first character in Noto Sans CJK.
Run once; the PNGs are kept.

    python3 stars/initials.py
"""
import hashlib
import json
import os
import sys

from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, "films", "party"), ROOT]   # (shots: the party's)
import shots  # noqa: E402
from stars.people import people  # noqa: E402

OUT = os.path.join(HERE, "initials")
LATO = os.path.join(ROOT, "assets", "fonts", "Lato-Regular.ttf")
CJK = "/usr/share/fonts/truetype/NotoSansCJKsc-VF.otf"
SIZE = 256        # pixels, as the portraits
CAP = SIZE / 3.3  # a capital's height: a third of the disc (which is .91 of the picture)
WIDE = SIZE * .6  # and two capitals no wider than this


def initials(name, cmap):
    """What reads: the first letters of the first and the last word of a name (Reto Kromer: RK), or of a
    one-word name or a handle only its first (lherschi: L); a name in a script Lato cannot draw, its first
    character."""
    if any(ord(c) not in cmap for c in name if c != " "):
        return name[0]
    words = [w for w in name.split() if any(c.isalpha() for c in w)]
    first = lambda w: next(c for c in w if c.isalnum()).upper()
    return first(words[0]) + first(words[-1]) if len(words) > 1 else first(name)


def draw(text, cjk):
    """text centred on a clear square, white, drawn four times as large and scaled down."""
    big = SIZE * 4
    lato = TTFont(LATO)
    cap = lato["OS/2"].sCapHeight / lato["head"].unitsPerEm
    px = CAP * 4 / cap
    def face(size):
        font = ImageFont.truetype(CJK if cjk else LATO, int(size))
        if cjk:
            font.set_variation_by_axes([400])   # (a variable font: Regular, as Lato's)
        return font
    font = face(px * (1.1 if cjk else 1.0))
    wide = font.getlength(text)
    if wide > WIDE * 4:
        font = face(font.size * WIDE * 4 / wide)
    im = Image.new("L", (big, big), 0)
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = d.textbbox((0, 0), text, font=font, anchor="ls")   # (from the baseline)
    if cjk:   # its glyph's own middle
        y = big / 2 - (y0 + y1) / 2
    else:     # a capital's middle, whatever hangs over or under it (an accent, a tail)
        y = big / 2 + cap * font.size / 2
    d.text((big / 2 - (x0 + x1) / 2, y), text, font=font, fill=255, anchor="ls")
    alpha = im.resize((SIZE, SIZE), Image.LANCZOS)
    out = Image.new("RGBA", (SIZE, SIZE), (255, 255, 255, 0))
    out.putalpha(alpha)
    return out


def main():
    cmap = TTFont(LATO).getBestCmap()
    os.makedirs(OUT, exist_ok=True)
    index = {}
    for p in people():
        if p["face"]:
            continue
        text = initials(p["name"], cmap)
        png = hashlib.sha1(p["name"].encode()).hexdigest()[:12] + ".png"
        draw(text, any(ord(c) not in cmap for c in text)).save(os.path.join(OUT, png))
        index[p["name"]] = png
        print(text, p["name"], png)
    for d in shots.DONORS:   # a donor without a picture: the name they show (meneerhenk: M)
        if d["face"]:
            continue
        text = initials(d["name"], cmap)
        png = hashlib.sha1(d["key"].encode()).hexdigest()[:12] + ".png"
        draw(text, any(ord(c) not in cmap for c in text)).save(os.path.join(OUT, png))
        index[d["key"]] = png
        print(text, d["key"], png)
    json.dump(index, open(os.path.join(OUT, "index.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
