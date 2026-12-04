#!/usr/bin/env python3
"""Draw the title and chapter cards as transparent PNGs for finish.sh.

cards.py WIDTH HEIGHT OUTDIR  -> OUTDIR/card_NN.png + OUTDIR/cards.txt
(cards.txt: one "file start duration fade-out-at fade-in fade-out black" line per card, in seconds; a fade of 0
is none, and black 1 is a card finish.sh lays on after the picture has faded)
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))   # films/party: the film's own files
ROOT = os.path.dirname(os.path.dirname(HERE))       # the repository: the shared assets
LATO = os.path.join(ROOT, "assets", "fonts")  # Lato 2.015, SIL OFL 1.1
BIG_FACE = f"{LATO}/Lato-Light.ttf"
SMALL_FACE = f"{LATO}/Lato-Regular.ttf"
LOGO = os.path.join(ROOT, "assets", "qtpass-logo.png")
INK = (232, 240, 248, 255)

sys.path[:0] = [HERE, ROOT]
import shots  # noqa: E402

# (start, end, layout, big line, small line, fade in, fade out), in film seconds (shots.cards())
CARDS = shots.cards()


ALERT = (255, 62, 86, 255)   # the CVE's red
ALERT_FACE = f"{LATO}/Lato-Bold.ttf"


def tracked(draw, xy, text, font, tracking, ink=INK):
    """Draw text with extra letter spacing; return its width."""
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=font, fill=ink)
        x += draw.textlength(ch, font=font) + tracking
    return x - xy[0] - tracking


def width_of(draw, text, font, tracking):
    return sum(draw.textlength(c, font=font) for c in text) + tracking * (len(text) - 1)


def lines_of(text):
    return [line for line in text.split("\n") if line] if text else []


def card(w, h, layout, big, small):
    """One card. Layouts: "foot" (a chapter, bottom left: the year big, under it a line or two), "lower" (the
    same, top left, a little smaller: the app's, on the world left of the screen), "low" (the name and a line,
    in the lower third), "end" (the name, the site on a line of its own, the counts), "alert" (the CVE, red, top
    right, split like a glitch) and "aside" (its lines, under it), "centre" (logo and name mid-frame). A newline
    starts another line."""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if layout in ("alert", "aside"):   # right-aligned at 94 % of the width, from 19 % down: zx2c4's face stays clear
        bsize, ssize = int(h * .085), int(h * .045)
        right, by = w * .94, int(h * .19)
        if layout == "alert":   # a cyan ghost beside the red
            bf, bt = ImageFont.truetype(ALERT_FACE, bsize), bsize * .04
            bx = right - width_of(d, big, bf, bt)
            tracked(d, (bx - w * .004, by), big, bf, bt, (60, 230, 255, 150))
            tracked(d, (bx, by), big, bf, bt, ALERT)
        else:
            sf, st = ImageFont.truetype(SMALL_FACE, ssize), ssize * .1
            for i, line in enumerate(lines_of(small)):
                tracked(d, (right - width_of(d, line, sf, st), by + int(bsize * 1.3) + i * int(ssize * 1.45)),
                        line, sf, st, (255, 190, 196, 255))
    elif layout in ("foot", "lower"):   # one design for the film and the phone: the small line at 5.5 % of the height
        foot = layout == "foot"
        bsize, ssize = int(h * (.08 if foot else .065)), int(h * .055)
        bf, sf = ImageFont.truetype(BIG_FACE, bsize), ImageFont.truetype(SMALL_FACE, ssize)
        btrack, strack = bsize * .02, ssize * .1
        bx, y = int(w * .06), int(h * (.74 if foot else .1))   # (the foot's top as it was: it grows down, off the logos)
        for line in lines_of(big):
            tracked(d, (bx, y), line, bf, btrack)
            y += int(bsize * 1.08)
        for line in lines_of(small):
            tracked(d, (bx + int(bsize * .04), y), line, sf, strack)
            y += int(ssize * 1.25)
    elif layout == "end":   # the name, the site, the counts: three sizes, centred, from 70 % of the height down
        y = int(h * .70)
        rest = lines_of(small)
        for line, face, size, gap in ([(big, BIG_FACE, .10, 1.32)] + [(rest[0], SMALL_FACE, .05, 1.55)] +
                                      [(r, SMALL_FACE, .038, 1.6) for r in rest[1:]]):
            font, track = ImageFont.truetype(face, int(h * size)), h * size * (.03 if face == BIG_FACE else .1)
            tracked(d, ((w - width_of(d, line, font, track)) / 2, y), line, font, track)
            y += int(h * size * gap)
    else:   # "low" and "centre"
        low = layout == "low"
        bsize, ssize = int(h * (0.10 if low else 0.12)), int(h * 0.038)
        bf, sf = ImageFont.truetype(BIG_FACE, bsize), ImageFont.truetype(SMALL_FACE, ssize)
        btrack, strack = bsize * 0.03, ssize * 0.1
        if low:   # the lock in the sky is the logo: only the name, under it
            by = int(h * 0.715)
        else:
            lh = int(h * 0.2)
            top = int(h * 0.15)
            logo = Image.open(LOGO).convert("RGBA").resize((lh, lh), Image.LANCZOS)
            img.alpha_composite(logo, ((w - lh) // 2, top))
            by = top + lh + int(h * 0.02)
        tracked(d, ((w - width_of(d, big, bf, btrack)) / 2, by), big, bf, btrack)
        sy = by + int(bsize * 1.35)
        for i, line in enumerate(lines_of(small)):
            tracked(d, ((w - width_of(d, line, sf, strack)) / 2, sy + i * int(ssize * 1.6)), line, sf, strack)
    # under the type: a wide soft shade, so it reads over bright picture
    # too, and a tight shadow for the edge
    alpha = img.getchannel("A")
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    for radius, strength in ((h * 0.035, 1.6), (h * 0.006, 0.5)):
        shade = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        shade.putalpha(alpha.filter(ImageFilter.GaussianBlur(radius))
                       .point(lambda v, k=strength: min(int(v * k), 150)))
        out = Image.alpha_composite(out, shade)
    return Image.alpha_composite(out, img)


def translated(cards):
    """The cards in CARDS_LANG (cards/<lang>.json), when it is set: same
    times, layout and fades, other words (a newline breaks a line). The counts are filled in."""
    lang = os.environ.get("CARDS_LANG")
    if not lang:
        return cards
    import json
    path = os.path.join(HERE, "cards", f"{lang}.json")
    if not os.path.exists(path):   # (no translation is in the repository yet: one is written per showing)
        sys.exit(f"CARDS_LANG={lang}: no {path}; unset CARDS_LANG for the English cards")
    words = json.load(open(path))["cards"]
    if len(words) != len(cards):
        sys.exit(f"cards/{lang}.json has {len(words)} cards, the film {len(cards)}")
    # thousands with a no-break space, as most of Europe writes them
    fill = {k: f"{v:,}".replace(",", "\u00a0") if isinstance(v, int) else v
            for k, v in shots.stats().items()}
    return [(t0, t1, layout, big.format(**fill), small.format(**fill), fin, fout)
            for (t0, t1, layout, _, _, fin, fout), (big, small) in zip(cards, words)]


def main():
    w, h, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    lines = []
    for i, (t0, t1, layout, big, small, fin, fout) in enumerate(translated(CARDS)):
        path = f"{out}/card_{i:02d}.png"
        card(w, h, layout, big, small).save(path)
        black = int(layout == "end")   # laid on after the picture's fade: it stands on black to the end
        lines.append(f"{path} {t0!r} {t1 - t0!r} {t1 - t0 - fout!r} {fin:g} {fout:g} {black}")
    open(f"{out}/cards.txt", "w").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
