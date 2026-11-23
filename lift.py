#!/usr/bin/env python3
"""The shadow lift for finish.sh, as a 3D LUT: lift.py OUT.cube

The film's skies sit near black, where the chapters' colours (shots.MOODS) are hard to tell apart on a lit
screen. This lifts the shadows and leaves the rest: one gain for all three channels of a pixel, from a curve on
its luma (BT.709), so the hue and the ratio of the channels stay as they were. The curve is monotone (PCHIP, as
scipy's) through the points below, and the gain is exactly 1 from a luma of .55 up: the app's screen, the faces,
the names and the party's pink sky do not move. 65 points a side, red changing fastest (.cube)."""
import bisect
import sys

N = 65
CURVE = ((0, 0), (.07, .125), (.118, .19), (.2, .275), (.3, .35), (.42, .44), (.55, .55), (1, 1))
KNEE = .55   # from here up, the picture is left alone


def pchip(points):
    """The monotone cubic through points, with scipy's PchipInterpolator's slopes (its ends too)."""
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    n = len(xs)
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]
    d = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
    m = [0.0] * n
    for i in range(1, n - 1):
        if d[i - 1] * d[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])

    def end(h0, h1, d0, d1):
        s = ((2 * h0 + h1) * d0 - h0 * d1) / (h0 + h1)
        if s * d0 <= 0:
            return 0.0
        if d0 * d1 < 0 and abs(s) > 3 * abs(d0):
            return 3 * d0
        return s
    m[0], m[-1] = end(h[0], h[1], d[0], d[1]), end(h[-1], h[-2], d[-1], d[-2])

    def f(x):
        i = min(max(bisect.bisect_right(xs, x) - 1, 0), n - 2)
        u = (x - xs[i]) / h[i]
        return ((2 * u ** 3 - 3 * u ** 2 + 1) * ys[i] + (u ** 3 - 2 * u ** 2 + u) * h[i] * m[i] +
                (-2 * u ** 3 + 3 * u ** 2) * ys[i + 1] + (u ** 3 - u ** 2) * h[i] * m[i + 1])
    return f


def gain(y, f=pchip(CURVE)):
    if y >= KNEE:
        return 1.0
    if y < 1e-4:   # black stays black
        return CURVE[1][1] / CURVE[1][0]
    return f(y) / y


def main():
    g = [k / (N - 1) for k in range(N)]
    rows = [f"LUT_3D_SIZE {N}"]
    for b in g:
        for gr in g:
            for r in g:
                k = gain(.2126 * r + .7152 * gr + .0722 * b)
                rgb = (r * k, gr * k, b * k)
                top = max(rgb)
                if top > 1:   # (a saturated colour lifted past white keeps its hue)
                    rgb = tuple(c / top for c in rgb)
                rows.append("%.6f %.6f %.6f" % rgb)
    open(sys.argv[1], "w").write("\n".join(rows) + "\n")


if __name__ == "__main__":
    main()
