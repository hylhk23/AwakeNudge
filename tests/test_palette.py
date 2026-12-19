"""Colour checks: WCAG contrast, CIEDE2000 under deutan then protan.

CVD simulation: Machado, Oliveira and Fernandes (2009), severity 1.0, applied in linear sRGB.
"""

import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app"))

COLORS = {  # mirror of awakenudge.gui.widgets.COLORS, checked below when Tk is present
    "bg": "#F0F0F0", "white": "#FFFFFF", "text": "#000000", "note": "#595959",
    "disabled": "#6D6D6D", "warn": "#A4262C", "outline": "#005FB8", "border": "#7A7A7A",
}
MACHADO = {
    "deutan": ((0.367322, 0.860646, -0.227968), (0.280085, 0.672501, 0.047413), (-0.011820, 0.042940, 0.968881)),
    "protan": ((0.152286, 1.052583, -0.204868), (0.114503, 0.786281, 0.099216), (-0.003882, -0.048116, 1.051998)),
}


def rgb(h):
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]


def to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def to_srgb(c):
    c = min(max(c, 0.0), 1.0)
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def luminance(h):
    r, g, b = (to_lin(c) for c in rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def simulate(h, kind):
    lin = [to_lin(c) for c in rgb(h)]
    m = MACHADO[kind]
    out = [sum(m[i][j] * lin[j] for j in range(3)) for i in range(3)]
    return "#" + "".join("%02X" % int(round(to_srgb(c) * 255)) for c in out)


def lab(h):
    r, g, b = (to_lin(c) for c in rgb(h))
    x = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047
    y = (0.2126729 * r + 0.7151522 * g + 0.0721750 * b)
    z = (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883

    def f(t):
        return t ** (1 / 3.0) if t > (6 / 29.0) ** 3 else t / (3 * (6 / 29.0) ** 2) + 4 / 29.0
    return 116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z))


def ciede2000(c1, c2):
    L1, a1, b1 = lab(c1)
    L2, a2, b2 = lab(c2)
    Cb = (math.hypot(a1, b1) + math.hypot(a2, b2)) / 2
    G = 0.5 * (1 - math.sqrt(Cb ** 7 / (Cb ** 7 + 25 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360
    h2p = math.degrees(math.atan2(b2, a2p)) % 360
    dLp, dCp = L2 - L1, C2p - C1p
    dh = h2p - h1p
    if C1p * C2p == 0:
        dh = 0
    elif dh > 180:
        dh -= 360
    elif dh < -180:
        dh += 360
    dHp = 2 * math.sqrt(C1p * C2p) * math.sin(math.radians(dh / 2))
    Lbp, Cbp = (L1 + L2) / 2, (C1p + C2p) / 2
    if C1p * C2p == 0:
        hbp = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        hbp = (h1p + h2p) / 2
    elif h1p + h2p < 360:
        hbp = (h1p + h2p + 360) / 2
    else:
        hbp = (h1p + h2p - 360) / 2
    T = (1 - 0.17 * math.cos(math.radians(hbp - 30)) + 0.24 * math.cos(math.radians(2 * hbp))
         + 0.32 * math.cos(math.radians(3 * hbp + 6)) - 0.20 * math.cos(math.radians(4 * hbp - 63)))
    Rc = 2 * math.sqrt(Cbp ** 7 / (Cbp ** 7 + 25 ** 7))
    Sl = 1 + 0.015 * (Lbp - 50) ** 2 / math.sqrt(20 + (Lbp - 50) ** 2)
    Sc, Sh = 1 + 0.045 * Cbp, 1 + 0.015 * Cbp * T
    Rt = -math.sin(math.radians(60 * math.exp(-(((hbp - 275) / 25) ** 2)))) * Rc
    return math.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2 + Rt * (dCp / Sc) * (dHp / Sh))


class PaletteTests(unittest.TestCase):
    def test_contrast(self):
        for name in ("text", "note", "warn"):
            for bg in ("bg", "white"):
                self.assertGreaterEqual(contrast(COLORS[name], COLORS[bg]), 4.5, (name, bg))
        self.assertGreaterEqual(contrast(COLORS["disabled"], COLORS["bg"]), 4.5)
        self.assertGreaterEqual(contrast(COLORS["outline"], COLORS["bg"]), 3.0)
        self.assertGreaterEqual(contrast(COLORS["outline"], COLORS["white"]), 3.0)
        self.assertGreaterEqual(contrast(COLORS["border"], COLORS["bg"]), 3.0)
        self.assertGreaterEqual(contrast("#FFFFFF", "#005FB8"), 4.5)      # icon
        self.assertGreaterEqual(contrast("#CCCCCC", "#0C0C0C"), 4.5)      # console text

    def test_measured_values(self):
        self.assertAlmostEqual(contrast("#595959", "#F0F0F0"), 6.15, places=2)
        self.assertAlmostEqual(contrast("#A4262C", "#F0F0F0"), 6.37, places=2)
        self.assertAlmostEqual(contrast("#005FB8", "#F0F0F0"), 5.54, places=2)
        self.assertAlmostEqual(contrast("#6D6D6D", "#F0F0F0"), 4.54, places=2)
        self.assertAlmostEqual(ciede2000("#005FB8", "#A4262C"), 42.0, delta=0.1)

    def test_cvd_pairs(self):
        pair = (COLORS["outline"], COLORS["warn"])
        self.assertGreaterEqual(ciede2000(*pair), 40)
        for kind in ("deutan", "protan"):          # deutan first (priority 1), then protan
            d = ciede2000(simulate(pair[0], kind), simulate(pair[1], kind))
            self.assertGreaterEqual(d, 40, (kind, d))

    def test_mirror_matches_app(self):
        try:
            from awakenudge.gui.widgets import COLORS as app_colors
        except ImportError:
            self.skipTest("Tk not available")
        self.assertEqual(app_colors, COLORS)


if __name__ == "__main__":
    unittest.main()
