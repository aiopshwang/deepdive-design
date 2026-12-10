#!/usr/bin/env python3
"""Build the deepdive-design test bench into a servable tree.

    python3 bench/make_site.py <out_dir> [--port 8765]

1. copies bench/src/ into <out_dir> (gallery-host/ and live-host/),
2. replaces {{GALLERY}} -> http://127.0.0.1:<port> and {{LIVE}} -> http://127.0.0.1:<port+1>
   in every text file,
3. paints every PNG (screenshots, thumbnails, slides, small site images) in pure Python.

Deterministic, standard library only, Python 3.9+. Importable: make_site.build(out_dir, port).
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "src")
MARKER = ".design-bench-build.json"
BUILDER = "deepdive-design/bench/make_site.py"
TEXT_EXT = {".html", ".css", ".js", ".md", ".json", ".svg", ".txt", ".xml"}


# --------------------------------------------------------------------------- PNG kit

_FONT_HEX = {
    "A": "0E11111F111111", "B": "1E11111E11111E", "C": "0E11101010110E", "D": "1E11111111111E",
    "E": "1F10101E10101F", "F": "1F10101E101010", "G": "0E11101711110F", "H": "1111111F111111",
    "I": "0E04040404040E", "J": "0702020202120C", "K": "11121418141211", "L": "1010101010101F",
    "M": "111B1515111111", "N": "11191513111111", "O": "0E11111111110E", "P": "1E11111E101010",
    "Q": "0E11111115120D", "R": "1E11111E141211", "S": "0F10100E01011E", "T": "1F040404040404",
    "U": "1111111111110E", "V": "11111111110A04", "W": "11111115151B11", "X": "11110A040A1111",
    "Y": "11110A04040404", "Z": "1F01020408101F",
    "0": "0E11131519110E", "1": "040C040404040E", "2": "0E11010204081F", "3": "1E01010E01011E",
    "4": "02060A121F0202", "5": "1F101E0101110E", "6": "0608101E11110E", "7": "1F010204080808",
    "8": "0E11110E11110E", "9": "0E11110F01020C",
    " ": "00000000000000", "-": "0000001F000000", ".": "00000000000C0C", ",": "000000000C0408",
    ":": "000C0C000C0C00", "/": "01010204081010", "%": "18190204081303", "+": "0004041F040400",
    "&": "0C12140815120D", "#": "0A0A1F0A1F0A0A", "!": "04040404040004", "?": "0E110102040004",
    "'": "04040800000000", "(": "02040808080402", ")": "08040202020408", "$": "040F140E051E04",
    "=": "00001F001F0000", "_": "0000000000001F", ">": "08040201020408", "<": "02040810080402",
}
# 5x7 bitmap font: glyph -> 7 rows, 5 bits each, most significant of the 5 bits = left pixel.
FONT = {ch: tuple(int(h[i:i + 2], 16) for i in range(0, 14, 2)) for ch, h in _FONT_HEX.items()}
assert all(len(h) == 14 for h in _FONT_HEX.values()) and all(r < 32 for g in FONT.values() for r in g)


def rgb(color):
    """'#rrggbb' -> 3 bytes."""
    h = color.lstrip("#")
    return bytes((int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)))


def text_width(s, size):
    """Width of `s` drawn by Canvas.text at `size` px per font pixel."""
    return (6 * len(s) - 1) * size if s else 0


class Canvas:
    """A small RGB raster.

    Drawing calls take coordinates in a virtual space multiplied by `scale`, so the same
    routine paints a full-size image (scale 1, exact pixels) and its thumbnails.
    """

    def __init__(self, width, height, bg, scale=1.0):
        self.w, self.h, self.scale = width, height, scale
        row = rgb(bg) * width
        self.rows = [bytearray(row) for _ in range(height)]

    def _px(self, v):
        return int(v * self.scale + 0.5)

    def rect(self, x, y, w, h, color):
        x0, x1 = max(0, self._px(x)), min(self.w, self._px(x + w))
        y0, y1 = max(0, self._px(y)), min(self.h, self._px(y + h))
        if x1 <= x0 or y1 <= y0:
            return
        fill = rgb(color) * (x1 - x0)
        a, b = x0 * 3, x1 * 3
        for row in self.rows[y0:y1]:
            row[a:b] = fill

    def frame(self, x, y, w, h, color, t=2):
        """Outline of a rectangle, `t` px thick, drawn inside the box."""
        self.rect(x, y, w, t, color)
        self.rect(x, y + h - t, w, t, color)
        self.rect(x, y, t, h, color)
        self.rect(x + w - t, y, t, h, color)

    def text(self, x, y, s, size, color):
        """Draw `s` (upper-cased) with the 5x7 font; `size` = px per font pixel. Returns width."""
        cx = x
        for ch in s.upper():
            for gy, bits in enumerate(FONT.get(ch, FONT["?"])):
                gx = 0
                while gx < 5:
                    if not bits & (0x10 >> gx):
                        gx += 1
                        continue
                    run = 1
                    while gx + run < 5 and bits & (0x10 >> (gx + run)):
                        run += 1
                    self.rect(cx + gx * size, y + gy * size, run * size, size, color)
                    gx += run
            cx += 6 * size
        return text_width(s, size)

    def png(self):
        """Encode as an 8-bit truecolour PNG (filter 0 on every scanline, no ancillary chunks)."""
        def chunk(tag, data):
            crc = zlib.crc32(tag + data) & 0xFFFFFFFF
            return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

        comp = zlib.compressobj(6)
        parts = []
        for i in range(0, self.h, 256):
            parts.append(comp.compress(b"".join(b"\x00" + r for r in self.rows[i:i + 256])))
        parts.append(comp.flush())
        ihdr = struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", b"".join(parts)) + chunk(b"IEND", b""))


def save_png(canvas, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(canvas.png())


# --------------------------------------------------------------------------- site screenshots
# One painter per section archetype. Every painter gets (canvas, top y, height, palette, opts)
# and draws on a 1440 px wide page whose content column is 1200 px wide.

PW, X0, CW = 1440, 120, 1200


def _lines(c, x, y, widths, h, gap, color):
    for i, w in enumerate(widths):
        c.rect(x, y + i * (h + gap), w, h, color)


def _head(c, y, p, center=False):
    x = (PW - 520) // 2 if center else X0
    c.rect(x, y + 64, 520, 44, p["ink"])
    c.rect(x + (80 if center else 0), y + 128, 360, 14, p["mute"])


def _p_nav(c, y, h, p, o):
    m = y + h // 2
    c.rect(X0, m - 14, 132, 28, p["ink"])
    for i in range(4):
        c.rect(640 + i * 116, m - 6, 76, 12, p["mute"])
    c.rect(1180, m - 20, 140, 40, p["accent"])


def _p_hero_center(c, y, h, p, o):
    c.rect(300, y + 120, 840, 68, p["ink"])
    c.rect(400, y + 208, 640, 68, p["ink"])
    c.rect(450, y + 308, 540, 16, p["mute"])
    c.rect(500, y + 336, 440, 16, p["mute"])
    c.rect(548, y + 396, 164, 52, p["accent"])
    c.rect(728, y + 396, 164, 52, p["card"])
    c.rect(200, y + 512, 1040, h - 512, p["card"])            # product shot rising from the fold
    c.rect(232, y + 544, 240, h - 544, p["alt"])
    c.rect(504, y + 544, 704, 150, p["alt"])
    c.rect(504, y + 726, 704, 4, p["accent2"])


def _p_hero_split(c, y, h, p, o):
    c.rect(X0, y + 130, 150, 26, p["accent2"])
    _lines(c, X0, y + 184, [520, 440], 60, 20, p["ink"])
    _lines(c, X0, y + 372, [480, 420, 300], 14, 14, p["mute"])
    c.rect(X0, y + 484, 170, 54, p["accent"])
    c.rect(X0 + 190, y + 484, 170, 54, p["card"])
    c.rect(740, y + 100, 580, h - 200, p["card"])
    if o.get("overlap"):                                       # cards overlapping the picture
        c.rect(690, y + h - 290, 230, 190, p["accent2"])
        c.rect(1130, y + 60, 230, 170, p["accent"])
    else:                                                      # app window with rows
        c.rect(772, y + 132, 516, 44, p["alt"])
        for i in range(4):
            c.rect(772, y + 200 + i * 62, 516, 46, p["alt"])


def _p_hero_type(c, y, h, p, o):
    big, rows = o.get("big", 120), o.get("rows", 3)
    _lines(c, X0, y + 90, [CW, 900, 1060][:rows], big, 28, p["ink"])
    yy = y + 90 + rows * (big + 28) + 20
    _lines(c, X0, yy, [360, 280], 16, 14, p["mute"])
    c.rect(1040, yy - 6, 280, 60, p["accent"])


def _p_hero_image(c, y, h, p, o):
    c.rect(620, y + 40, PW - 620, h - 160, p["card"])          # photo bleeding off the right edge
    c.rect(700, y + 120, 420, h - 320, p["accent2"])
    _lines(c, X0, y + 200, [680, 560, 420], 84, 24, p["ink"])  # headline overlapping the photo
    _lines(c, X0, y + 560, [380, 340, 240], 14, 14, p["mute"])
    c.rect(X0, y + 680, 190, 54, p["accent"])


def _p_logos(c, y, h, p, o):
    for i in range(6):
        c.rect(X0 + 20 + i * 200, y + h // 2 - 14, 130, 28, p["mute"])


def _p_bento(c, y, h, p, o):
    _head(c, y, p, True)
    cw, gap = 285, 20
    rh = (h - 280 - 2 * gap) // 3
    cells = [(0, 0, 2, 2), (2, 0, 1, 1), (3, 0, 1, 2), (2, 1, 1, 1), (0, 2, 1, 1), (1, 2, 2, 1), (3, 2, 1, 1)]
    for i, (cx, cy, sx, sy) in enumerate(cells):
        x, yy = X0 + cx * (cw + gap), y + 200 + cy * (rh + gap)
        w, hh = sx * cw + (sx - 1) * gap, sy * rh + (sy - 1) * gap
        c.rect(x, yy, w, hh, p["card"])
        c.rect(x + 20, yy + 20, 36, 36, p["accent"] if i % 3 == 0 else p["accent2"])
        c.rect(x + 20, yy + hh - 40, min(w - 40, 180), 14, p["mute"])


def _p_cards(c, y, h, p, o):
    _head(c, y, p, o.get("center", False))
    cols, rows, gap = o.get("cols", 3), o.get("rows", 1), 24
    cw = (CW - (cols - 1) * gap) // cols
    ch = (h - 280 - (rows - 1) * gap) // rows
    for r in range(rows):
        for k in range(cols):
            x, yy = X0 + k * (cw + gap), y + 200 + r * (ch + gap)
            hot = o.get("hot") == r * cols + k
            c.rect(x, yy, cw, ch, p["accent"] if hot else p["card"])
            c.rect(x + 24, yy + 24, 44, 44, p["ink"] if hot else p["accent"])
            _lines(c, x + 24, yy + 92, [cw - 96, cw - 140], 14, 12, p["ink"] if hot else p["mute"])


def _p_asym(c, y, h, p, o):
    _head(c, y, p)
    items = [(0, 5, 200, 410), (6, 6, 200, 270), (6, 3, 520, 310), (9, 3, 560, 270), (1, 4, 670, 200)]
    for i, (col, span, top, hh) in enumerate(items):           # 12 columns of 78 px, 24 px gutters
        x, w = X0 + col * 102, span * 78 + (span - 1) * 24
        c.rect(x, y + top, w, hh, p["card"] if i % 2 == 0 else p["accent2"])
        c.rect(x, y + top + hh + 14, 150, 12, p["ink"])
        c.rect(x, y + top + hh + 34, 70, 12, p["mute"])


def _p_split(c, y, h, p, o):
    tx, ix = (780, X0) if o.get("flip") else (X0, 760)
    c.rect(ix, y + 70, 560, h - 140, p["card"])
    _lines(c, tx, y + 90, [500, 380], 44, 16, p["ink"])
    _lines(c, tx, y + 230, [520, 480, 300], 14, 14, p["mute"])
    c.rect(tx, y + 326, 180, 14, p["accent"])


def _p_stats(c, y, h, p, o):
    vals = o["vals"]
    for i, val in enumerate(vals):
        x = X0 + i * (CW // len(vals))
        c.text(x, y + 70, val, 8, p["accent"] if i == 0 else p["ink"])
        c.rect(x, y + 150, 170, 14, p["mute"])


def _p_quote(c, y, h, p, o):
    c.rect(X0, y + 70, 56, 44, p["accent"])
    _lines(c, X0 + 100, y + 70, [980, 900, 620], 36, 22, p["ink"])
    c.rect(X0 + 100, y + 264, 56, 56, p["card"])
    c.rect(X0 + 176, y + 285, 220, 14, p["mute"])


def _p_table(c, y, h, p, o):
    _head(c, y, p)
    for r in range((h - 190) // 44):
        yy = y + 176 + r * 44
        c.rect(X0, yy, CW, 2, p["mute"])
        c.rect(X0, yy + 16, 110, 14, p["accent"])
        c.rect(X0 + 220, yy + 16, 420 - (r % 3) * 60, 14, p["ink"])
        c.rect(X0 + 900, yy + 16, 200, 14, p["mute"])


def _p_faq(c, y, h, p, o):
    _head(c, y, p)
    for r in range((h - 190) // 44):
        yy = y + 176 + r * 44
        c.rect(X0, yy, CW, 2, p["mute"])
        c.rect(X0, yy + 16, 520 - (r % 2) * 90, 14, p["ink"])
        c.rect(X0 + CW - 16, yy + 14, 16, 16, p["accent"])


def _p_masonry(c, y, h, p, o):
    _head(c, y, p)
    g = 24
    u = (h - 280 - 3 * g) // 4                                 # 6 columns of 180 px, 4 row tracks
    tones = [p["card"], p["accent"], p["ink"], p["accent2"], p["card"], p["mute"]]
    cells = [(0, 0, 4, 2), (4, 0, 2, 1), (4, 1, 2, 2), (0, 2, 2, 2), (2, 2, 2, 1), (2, 3, 4, 1)]
    for i, (cx, cy, sx, sy) in enumerate(cells):
        c.rect(X0 + cx * 204, y + 200 + cy * (u + g), sx * 180 + (sx - 1) * g, sy * u + (sy - 1) * g, tones[i])


def _p_overlap(c, y, h, p, o):
    _head(c, y, p, True)
    for i, tone in enumerate([p["accent2"], p["accent"], p["card"]]):
        x, yy, hh = X0 + 40 + i * 360, y + 210 + (i % 2) * 50, h - 330
        c.rect(x, yy, 420, hh, tone)                           # each card overlaps the previous one
        c.rect(x + 28, yy + 28, 200, 30, p["ink"])
        c.rect(x + 28, yy + hh - 70, 130, 42, p["ink"])


def _p_sticky(c, y, h, p, o):
    c.rect(X0, y + 70, 360, 380, p["accent"])                  # sticky side column
    _lines(c, X0 + 28, y + 100, [260, 200], 30, 14, p["ink"])
    c.rect(X0 + 28, y + 380, 150, 42, p["ink"])
    for r in range((h - 140) // 124):
        yy = y + 70 + r * 124
        c.rect(520, yy, 800, 104, p["card"])
        c.rect(540, yy + 20, 64, 64, p["accent2"])
        _lines(c, 628, yy + 28, [320, 220], 14, 14, p["mute"])
        c.rect(1200, yy + 36, 90, 32, p["ink"])


def _p_marquee(c, y, h, p, o):
    c.rect(0, y, PW, h, p["accent"])
    x = 180
    while x < PW:
        x += c.text(x, y + (h - 49) // 2, o["text"], 7, p["bg"]) + 70


def _p_cta(c, y, h, p, o):
    c.rect(X0, y + 40, CW, h - 80, p["accent"])
    c.rect(360, y + h // 2 - 50, 720, 40, p["bg"])
    c.rect(630, y + h // 2 + 14, 180, 44, p["ink"])


def _p_footer(c, y, h, p, o):
    c.rect(X0, y + 56, 132, 28, p["ink"])
    n = max(1, min(4, (h - 110) // 26))
    for k in range(4):
        _lines(c, 520 + k * 210, y + 56, [110, 90, 130, 80][:n], 12, 14, p["mute"])
    c.rect(X0, y + h - 30, CW, 2, p["mute"])


PAINTERS = {
    "nav": _p_nav, "hero_center": _p_hero_center, "hero_split": _p_hero_split,
    "hero_type": _p_hero_type, "hero_image": _p_hero_image, "logos": _p_logos, "bento": _p_bento,
    "cards": _p_cards, "asym": _p_asym, "split": _p_split, "stats": _p_stats, "quote": _p_quote,
    "table": _p_table, "faq": _p_faq, "masonry": _p_masonry, "overlap": _p_overlap,
    "sticky": _p_sticky, "marquee": _p_marquee, "cta": _p_cta, "footer": _p_footer,
}

# Per reference site: full-page height, the palette its CSS really uses, and its sections top to
# bottom as (LABEL, height, painter, background, options). `background` is a palette key;
# options["pal"] overrides palette entries for that one section (e.g. light bars on a dark band).
SITES = {
    "aurora": {
        "h": 3600,
        "pal": {"bg": "#07080d", "alt": "#0b0d14", "card": "#151824", "ink": "#eceefb",
                "mute": "#8b90a8", "accent": "#7c5cff", "accent2": "#2ee6c5"},
        "sections": [
            ("NAV", 88, "nav", "bg", {}),
            ("HERO", 900, "hero_center", "bg", {}),
            ("LOGOS", 160, "logos", "alt", {}),
            ("FEATURES", 820, "bento", "bg", {}),
            ("TESTIMONIAL", 340, "quote", "alt", {}),
            ("PRICING", 620, "cards", "bg", {"cols": 3, "hot": 1, "center": True}),
            ("FAQ", 300, "faq", "bg", {}),
            ("CTA", 200, "cta", "bg", {}),
            ("FOOTER", 172, "footer", "alt", {}),
        ],
    },
    "kiln": {
        "h": 4080,
        "pal": {"bg": "#f4efe6", "alt": "#eae2d3", "card": "#d9ccb6", "ink": "#1f1a17",
                "mute": "#8a7f72", "accent": "#b5532a", "accent2": "#7d8a6a"},
        "sections": [
            ("NAV", 96, "nav", "bg", {}),
            ("HERO", 880, "hero_image", "bg", {}),
            ("COLLECTION", 980, "asym", "bg", {}),
            ("STORY", 620, "split", "alt", {"flip": True}),
            ("PROCESS", 440, "cards", "bg", {"cols": 3}),
            ("WORKSHOPS", 420, "table", "ink", {"pal": {"ink": "#f4efe6"}}),
            ("NEWSLETTER", 300, "cta", "bg", {}),
            ("FOOTER", 344, "footer", "alt", {}),
        ],
    },
    "ledgerly": {
        "h": 3300,
        "pal": {"bg": "#ffffff", "alt": "#f8fafc", "card": "#e2e8f0", "ink": "#0f172a",
                "mute": "#64748b", "accent": "#4f46e5", "accent2": "#10b981"},
        "sections": [
            ("NAV", 80, "nav", "bg", {}),
            ("HERO", 720, "hero_split", "bg", {}),
            ("LOGOS", 140, "logos", "alt", {}),
            ("FEATURES", 640, "cards", "bg", {"cols": 3, "rows": 2}),
            ("STATS", 220, "stats", "ink", {"vals": ["$4.2B", "38%", "11 MIN", "4.9/5"],
                                            "pal": {"ink": "#ffffff", "accent": "#818cf8"}}),
            ("PRICING", 640, "cards", "alt", {"cols": 3, "hot": 1, "center": True,
                                              "pal": {"card": "#ffffff"}}),
            ("FAQ", 380, "faq", "bg", {}),
            ("CTA", 260, "cta", "bg", {}),
            ("FOOTER", 220, "footer", "alt", {}),
        ],
    },
    "folio": {
        "h": 2700,
        "pal": {"bg": "#f6f5f1", "alt": "#ecebe5", "card": "#dcdad2", "ink": "#111111",
                "mute": "#6f6f6a", "accent": "#ff4d00", "accent2": "#b8b5a8"},
        "sections": [
            ("NAV", 80, "nav", "bg", {}),
            ("HERO", 560, "hero_type", "bg", {"big": 96}),
            ("WORKS", 1000, "masonry", "bg", {}),
            ("ABOUT", 380, "split", "alt", {}),
            ("SERVICES", 340, "table", "bg", {}),
            ("CONTACT", 240, "cta", "bg", {}),
            ("FOOTER", 100, "footer", "bg", {}),
        ],
    },
    "harvest": {
        "h": 3900,
        "pal": {"bg": "#fff8ec", "alt": "#d9f2e1", "card": "#ffffff", "ink": "#1d2b24",
                "mute": "#6c7a70", "accent": "#ff5a3c", "accent2": "#ffc93c", "leaf": "#1f7a4d"},
        "sections": [
            ("NAV", 88, "nav", "bg", {}),
            ("HERO", 760, "hero_split", "bg", {"overlap": True, "pal": {"card": "#1f7a4d"}}),
            ("HOW IT WORKS", 420, "cards", "alt", {"cols": 3, "center": True}),
            ("BOXES", 700, "overlap", "bg", {"pal": {"card": "#1f7a4d"}}),
            ("THIS WEEK", 760, "sticky", "alt", {"pal": {"accent": "#ffc93c", "accent2": "#ff5a3c"}}),
            ("REVIEWS", 420, "cards", "bg", {"cols": 3}),
            ("FAQ", 340, "faq", "bg", {}),
            ("CTA", 232, "cta", "bg", {"pal": {"accent": "#1f7a4d", "ink": "#ffc93c"}}),
            ("FOOTER", 180, "footer", "leaf", {"pal": {"ink": "#fff8ec", "mute": "#a9d6bd"}}),
        ],
    },
    "pulse": {
        "h": 3000,
        "pal": {"bg": "#0a0a0a", "alt": "#151515", "card": "#1f1f1f", "ink": "#f5f2ea",
                "mute": "#8a8a85", "accent": "#d7ff3e", "accent2": "#ff3d7f"},
        "sections": [
            ("NAV", 72, "nav", "bg", {}),
            ("HERO", 760, "hero_type", "bg", {"big": 150}),
            ("MARQUEE", 96, "marquee", "accent", {"text": "PULSE 2027 - LISBON - 14-15 MAY"}),
            ("ABOUT", 320, "stats", "bg", {"vals": ["2 DAYS", "24", "900", "LISBON"]}),
            ("SPEAKERS", 640, "cards", "alt", {"cols": 4, "rows": 2}),
            ("SCHEDULE", 440, "table", "bg", {}),
            ("TICKETS", 440, "cards", "ink", {"cols": 3, "hot": 1, "pal": {
                "ink": "#0a0a0a", "card": "#e4e0d4", "mute": "#55554f", "accent": "#ff3d7f"}}),
            ("FOOTER", 232, "footer", "bg", {}),
        ],
    },
}


def paint_site(c, slug):
    """Paint the stacked, labelled section blocks of one reference site (virtual 1440 px wide)."""
    site = SITES[slug]
    y = 0
    for label, h, kind, bg, opts in site["sections"]:
        fill = site["pal"][bg]
        p = dict(site["pal"])
        p.update(opts.get("pal", {}))
        c.rect(0, y, PW, h, fill)
        PAINTERS[kind](c, y, h, p, opts)
        c.rect(16, y + 10, text_width(label, 3) + 16, 33, p["ink"])    # section label tag
        c.text(24, y + 16, label, 3, fill)
        y += h
    if y != site["h"]:
        raise ValueError("%s: sections add up to %d, expected %d" % (slug, y, site["h"]))


# --------------------------------------------------------------------------- deck slides
# Each deck follows its design.md exactly: canvas 1920x1080, margins in px, a column grid, a palette.

DW, DH = 1920, 1080
DECKS = {
    "seedpitch": {
        "title": "Seedpitch — seed round deck", "category": "Pitch deck", "industry": "Marketplace",
        "pal": {"bg": "#0e0f13", "ink": "#f2f1ec", "mute": "#8b8d98", "accent": "#ff5a36", "panel": "#1a1c23"},
        "m": (144, 144, 120, 96), "cols": 12, "gutter": 24,
        "slides": ["cover", "statement", "bignumber", "twocol", "chart", "team", "quote", "closing"],
    },
    "annual": {
        "title": "Northwind annual results 2026", "category": "Report", "industry": "Logistics",
        "pal": {"bg": "#ffffff", "ink": "#1b1f2a", "mute": "#6b7280", "accent": "#d6342c", "panel": "#12264f"},
        "m": (120, 120, 96, 96), "cols": 12, "gutter": 32, "band": 140,
        "slides": ["cover", "agenda", "section", "bignumber", "chart", "twocol", "quote", "closing"],
    },
    "workshop": {
        "title": "Make it click — a design workshop", "category": "Workshop", "industry": "Education",
        "pal": {"bg": "#fff6e9", "ink": "#2b2118", "mute": "#8a7765", "accent": "#ff7a45", "panel": "#2bb3a3", "sun": "#ffd23f"},
        "m": (160, 160, 128, 112), "cols": 6, "gutter": 40,
        "slides": ["cover", "agenda", "section", "twocol", "statement", "chart", "quote", "closing"],
    },
}


def _col(d, i, span=1):
    """x and width of column i (0-based) spanning `span` columns, in canvas px."""
    l, r, t, b = d["m"]
    cw = (DW - l - r - d["gutter"] * (d["cols"] - 1)) / float(d["cols"])
    x = l + i * (cw + d["gutter"])
    return x, cw * span + d["gutter"] * (span - 1)


def paint_slide(c, slug, n, kind):
    d, p = DECKS[slug], DECKS[slug]["pal"]
    l, r, t, b = d["m"]
    c.rect(0, 0, DW, DH, p["bg"])
    top = t
    if d.get("band"):
        c.rect(0, 0, DW, d["band"], p["panel"])
        c.rect(l, d["band"] // 2 - 6, 220, 12, p["bg"])
        top = d["band"] + 64
    full_x, full_w = _col(d, 0, d["cols"])
    half = d["cols"] // 2
    if kind == "cover":
        c.rect(full_x, top + 260, full_w * 0.72, 96, p["ink"])
        c.rect(full_x, top + 376, full_w * 0.48, 96, p["ink"])
        c.rect(full_x, top + 520, full_w * 0.30, 22, p["mute"])
        c.rect(full_x, DH - b - 12, 160, 12, p["accent"])
    elif kind == "statement":
        c.rect(full_x, top + 220, full_w * 0.86, 84, p["ink"])
        c.rect(full_x, top + 324, full_w * 0.64, 84, p["ink"])
        c.rect(full_x, top + 428, full_w * 0.40, 84, p["accent"])
    elif kind == "bignumber":
        c.rect(full_x, top + 120, full_w * 0.20, 18, p["mute"])
        c.rect(full_x, top + 180, full_w * 0.46, 300, p["accent"])
        x, w = _col(d, half, half)
        _lines(c, x, top + 260, [w * 0.9, w * 0.8, w * 0.6], 26, 22, p["mute"])
    elif kind == "agenda":
        c.rect(full_x, top + 40, full_w * 0.32, 60, p["ink"])
        for i in range(5):
            y = top + 180 + i * 124
            c.rect(full_x, y, 72, 48, p["accent"])
            c.rect(full_x + 112, y + 8, full_w * 0.42, 32, p["ink"])
    elif kind == "section":
        c.rect(0, 0, DW, DH, p["panel"])
        c.rect(full_x, DH // 2 - 140, 180, 140, p["accent"])
        c.rect(full_x, DH // 2 + 40, full_w * 0.55, 80, p["bg"])
    elif kind == "twocol":
        c.rect(full_x, top + 30, full_w * 0.5, 60, p["ink"])
        for side in (0, half):
            x, w = _col(d, side, half)
            c.rect(x, top + 170, w, 4, p["accent"])
            _lines(c, x, top + 220, [w * 0.9, w * 0.95, w * 0.7, w * 0.85], 24, 26, p["mute"])
            c.rect(x, top + 460, w, DH - b - top - 460, p.get("panel", p["mute"]) if slug != "annual" else "#eef1f6")
    elif kind == "chart":
        c.rect(full_x, top + 30, full_w * 0.44, 60, p["ink"])
        base = DH - b - 60
        x0, w = _col(d, 0, d["cols"])
        bars = 8
        bw = (w - (bars - 1) * 28) / float(bars)
        for i in range(bars):
            h = 120 + i * 62
            c.rect(x0 + i * (bw + 28), base - h, bw, h, p["accent"] if i == bars - 1 else p["mute"])
        c.rect(x0, base, w, 3, p["ink"])
    elif kind == "team":
        c.rect(full_x, top + 30, full_w * 0.3, 60, p["ink"])
        for i in range(4):
            x, w = _col(d, i * 3, 3)
            c.rect(x, top + 170, w, w * 0.9, p["panel"])
            c.rect(x, top + 190 + w * 0.9, w * 0.7, 26, p["ink"])
            c.rect(x, top + 232 + w * 0.9, w * 0.5, 18, p["mute"])
    elif kind == "quote":
        c.rect(full_x, top + 140, 120, 120, p["accent"])
        _lines(c, full_x, top + 320, [full_w * 0.8, full_w * 0.74, full_w * 0.5], 56, 30, p["ink"])
        c.rect(full_x, top + 620, full_w * 0.2, 20, p["mute"])
    elif kind == "closing":
        c.rect(full_x, top + 300, full_w * 0.36, 110, p["ink"])
        c.rect(full_x, top + 450, full_w * 0.26, 26, p["accent"])
    label = "%02d %s" % (n, kind.upper())
    c.text(l, DH - b + 40 if DH - b + 40 < DH - 30 else DH - 40, label, 3, p["mute"])


# --------------------------------------------------------------------------- the gallery pages

CARDS = [
    ("aurora", "Aurora", "Observability for small teams: traces, logs and alerts in one quiet dashboard.", ["SaaS", "Dark", "Technology"], 1),
    ("kiln", "Kiln & Co.", "A ceramics studio in Porto selling small-batch tableware and running wheel workshops.", ["Ecommerce", "Minimal", "Typography", "Light"], 1),
    ("ledgerly", "Ledgerly", "Finance operations for B2B companies: close the books in days, not weeks.", ["SaaS", "Finance", "Light"], 1),
    ("folio", "Mira Okafor", "Portfolio of an independent designer working on identities and editorial systems.", ["Portfolio", "Typography", "Minimal"], 1),
    ("harvest", "Harvest Box", "Seasonal produce from nearby farms, delivered every Thursday.", ["Ecommerce", "Food", "Colorful"], 2),
    ("pulse", "Pulse 2027", "A two-day design conference in Lisbon with 24 speakers and one stage.", ["Event", "Dark", "Typography"], 2),
]
TAGS = sorted(set(t for c in CARDS for t in c[3]))


def _slug(tag):
    return tag.lower().replace(" ", "-")


def _page(title, body, extra_head=""):
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%s — Benchgallery</title>
<link rel="stylesheet" href="/gallery.css">
%s</head>
<body>
<header class="g-head"><a class="g-logo" href="/"><img src="/logo.svg" alt="Benchgallery" width="28" height="28"> Benchgallery</a>
<nav><a href="/web/">Websites</a> <a href="/decks/">Decks</a> <a href="/next/">New (app)</a> <a href="/pricing/">Pro</a></nav></header>
<main class="g-main">
%s
</main>
<footer class="g-foot"><a href="/about/">About</a> <a href="/submit/">Submit a site</a> <a href="https://twitter.com/benchgallery">Twitter</a>
<form class="g-news" action="/subscribe" method="post"><label>Weekly picks <input type="email" name="email" placeholder="you@studio.com"></label> <button>Subscribe</button></form></footer>
</body>
</html>
""" % (title, extra_head, body)


def _card(slug, title, blurb, tags, lazy=False):
    img = ('<img class="card__img" data-src="/shots/%s-thumb.png" src="data:image/gif;base64,R0lGODlhAQABAAAAACw=" alt="%s — %s" width="480" height="300">' % (slug, title, blurb[:40])
           if lazy else
           '<img class="card__img" loading="lazy" src="/shots/%s-thumb.png" srcset="/shots/%s-thumb.png 480w, /shots/%s-thumb@2x.png 960w" alt="%s — %s" width="480" height="300">' % (slug, slug, slug, title, blurb[:40]))
    tag_links = " ".join('<a href="/web/category/%s/">%s</a>' % (_slug(t), t) for t in tags)
    return """<article class="card">
  <a class="card__link" href="/web/site/%s/">
    %s
  </a>
  <h3 class="card__title"><a href="/web/site/%s/">%s</a></h3>
  <p class="card__tags">%s</p>
</article>""" % (slug, img, slug, title, tag_links)


AD = """<article class="card card--ad"><a class="card__link" href="https://ads.example.net/click?c=42"><img class="card__img" src="/ad.svg" alt="Sponsored" width="480" height="300"></a>
  <h3 class="card__title"><a href="https://ads.example.net/click?c=42">Sponsored: Fonts for teams</a></h3><p class="card__tags">Ad</p></article>"""


def gallery_pages():
    """{relative path: text} for every page of the gallery host."""
    pages = {}
    one = [c for c in CARDS if c[4] == 1]
    two = [c for c in CARDS if c[4] == 2]
    pages["index.html"] = _page("Home", '<h1>Website and deck inspiration</h1><p><a href="/web/">Browse websites</a> · <a href="/decks/">Browse decks</a></p>')
    grid = "\n".join(_card(*c[:4]) for c in one[:2]) + "\n" + AD + "\n" + "\n".join(_card(*c[:4]) for c in one[2:])
    filters = " ".join('<a class="chip" href="/web/category/%s/">%s</a>' % (_slug(t), t) for t in TAGS)
    pages["web/index.html"] = _page("Websites", '<h1>Websites</h1><p class="filters">%s</p>\n<section class="grid">\n%s\n</section>\n<nav class="pager"><a rel="next" class="next" href="/web/page/2/">Next</a></nav>' % (filters, grid),
                                   '<link rel="next" href="/web/page/2/">\n')
    grid2 = _card(*two[0][:4]) + "\n" + _card(*two[1][:4], lazy=True) + "\n" + "\n".join(_card(*c[:4]) for c in two[2:])
    pages["web/page/2/index.html"] = _page("Websites — page 2", '<h1>Websites</h1>\n<section class="grid">\n%s\n</section>\n<nav class="pager"><a rel="prev" href="/web/">Previous</a></nav>' % grid2,
                                          '<link rel="prev" href="/web/">\n')
    for tag in TAGS:
        cards = [c for c in CARDS if tag in c[3]]
        body = '<h1>%s websites</h1>\n<section class="grid">\n%s\n</section>' % (tag, "\n".join(_card(*c[:4]) for c in cards))
        pages["web/category/%s/index.html" % _slug(tag)] = _page(tag, body)
    for i, (slug, title, blurb, tags, page) in enumerate(CARDS):
        h = SITES[slug]["h"]
        similar = [c for c in CARDS if c[0] != slug][:3]
        body = """<article class="detail">
<h1>%s</h1>
<p class="lead">%s</p>
<p class="tags">%s</p>
<p><a class="visit" href="{{LIVE}}/%s/?ref=benchgallery&amp;utm_source=benchgallery" rel="nofollow noopener" target="_blank">Visit website</a></p>
<figure><a href="/shots/%s-full.png"><img class="shot" src="/shots/%s-full.png" width="1440" height="%d" alt="Full page screenshot of %s"></a>
<figcaption>Full page, 1440 px wide</figcaption></figure>
<p class="share">Share: <a href="https://twitter.com/intent/tweet?url={{GALLERY}}/web/site/%s/">Twitter</a> · <a href="https://pinterest.com/pin/create/button/?url={{GALLERY}}/web/site/%s/">Pinterest</a></p>
</article>
<section class="similar"><h2>Similar sites</h2><div class="grid">%s</div></section>""" % (
            title, blurb, " ".join('<a href="/web/category/%s/">%s</a>' % (_slug(t), t) for t in tags), slug, slug, slug, h, title, slug, slug,
            "\n".join(_card(*c[:4]) for c in similar))
        pages["web/site/%s/index.html" % slug] = _page(title, body, '<meta property="og:image" content="{{GALLERY}}/shots/%s-full.png">\n<meta name="description" content="%s">\n' % (slug, blurb))
    items = [{"slug": s, "title": t, "summary": b, "thumbnail": "/shots/%s-thumb.png" % s, "screenshot": "/shots/%s-full.png" % s,
              "url": "/web/site/%s/" % s, "website": "{{LIVE}}/%s/" % s, "tags": tags} for s, t, b, tags, p in CARDS]
    data = json.dumps({"props": {"pageProps": {"items": items, "total": len(items)}}, "page": "/next", "buildId": "bench"}, indent=None)
    pages["next/index.html"] = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>New — Benchgallery</title><script src="/_next/static/chunks/main.js" defer></script></head>
<body><div id="__next"></div>
<script id="__NEXT_DATA__" type="application/json">%s</script>
</body></html>
""" % data
    deck_cards = []
    for slug, d in DECKS.items():
        deck_cards.append("""<article class="card">
  <a class="card__link" href="/decks/%s/"><img class="card__img" src="/decks/%s/slide-01-thumb.png" alt="%s" width="480" height="270"></a>
  <h3 class="card__title"><a href="/decks/%s/">%s</a></h3>
  <p class="card__tags"><a href="/decks/category/%s/">%s</a></p>
</article>""" % (slug, slug, d["title"], slug, d["title"], _slug(d["category"]), d["category"]))
        slides = "\n".join('<a href="/decks/%s/slide-%02d.png"><img src="/decks/%s/slide-%02d-thumb.png" width="480" height="270" alt="Slide %d: %s"></a>' % (
            slug, n, slug, n, n, kind) for n, kind in enumerate(d["slides"], 1))
        pages["decks/%s/index.html" % slug] = _page(d["title"], """<article class="detail">
<h1>%s</h1>
<p class="meta">Category: %s · Industry: %s · %d slides</p>
<p><a class="spec" href="/decks/%s/design.md">Design spec (Markdown)</a></p>
<div class="slides">%s</div>
</article>""" % (d["title"], d["category"], d["industry"], len(d["slides"]), slug, slides))
    pages["decks/index.html"] = _page("Decks", "<h1>Decks</h1>\n<section class=\"grid\">\n%s\n</section>" % "\n".join(deck_cards))
    pages["robots.txt"] = "User-agent: *\nAllow: /\n"
    return pages


# --------------------------------------------------------------------------- build steps for the live sites

def minify_css(text):
    """What a build tool emits: comments and needless whitespace gone, one line."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\s*([{}:;,>])\s*", r"\1", text)
    text = text.replace(";}", "}")
    return text.strip()


def styled_name(name):
    h = hashlib.sha1(("bench-" + name).encode()).hexdigest()
    letters = "".join(chr(ord("a") + int(h[i:i + 2], 16) % 26) for i in range(0, 12, 2))
    return letters[0].upper() + letters[1:3] + letters[3:].upper()[:1] + letters[4:]


def build_pulse(out):
    """CSS-in-JS as server-rendered: readable sources in, hashed class names and <style data-styled> out."""
    folder = os.path.join(out, "live-host", "pulse")
    with open(os.path.join(folder, "index.src.html"), encoding="utf-8") as f:
        page = f.read()
    with open(os.path.join(folder, "styles.src.css"), encoding="utf-8") as f:
        sheet = f.read()
    names = sorted(set(re.findall(r"\$([A-Z][A-Za-z0-9]+)", page + sheet)), key=len, reverse=True)
    for name in names:
        hashed = styled_name(name)
        sheet = sheet.replace("$" + name, hashed)
        page = page.replace("$" + name, "sc-%s %s" % (hashlib.sha1(name.encode()).hexdigest()[:6], hashed))
    page = page.replace("<!--STYLED-->", '<style data-styled="active" data-styled-version="6.1.8">%s</style>' % minify_css(sheet))
    with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)
    os.remove(os.path.join(folder, "index.src.html"))
    os.remove(os.path.join(folder, "styles.src.css"))


def build_kiln(out):
    folder = os.path.join(out, "live-host", "kiln", "css")
    with open(os.path.join(folder, "site.css"), encoding="utf-8") as f:
        text = f.read()
    with open(os.path.join(folder, "site.min.css"), "w", encoding="utf-8") as f:
        f.write(minify_css(text) + "\n")
    os.remove(os.path.join(folder, "site.css"))


def thumb(slug):
    site = SITES[slug]
    for name, w, scale in (("thumb", 480, 1 / 3.0), ("thumb@2x", 960, 2 / 3.0)):
        c = Canvas(w, int(w * 300 / 480), site["pal"]["bg"], scale)
        paint_site(c, slug)
        yield name, c


def build(out_dir, port=8765):
    """Build the whole bench into out_dir. Returns (gallery url, live url)."""
    out_dir = os.path.abspath(out_dir)
    if os.path.isdir(out_dir) and os.listdir(out_dir):
        if not os.path.isfile(os.path.join(out_dir, MARKER)):
            raise SystemExit("not empty and not built by this script, refusing to touch it: %s" % out_dir)
        shutil.rmtree(out_dir)
    shutil.copytree(SRC, out_dir)
    gallery, live = "http://127.0.0.1:%d" % port, "http://127.0.0.1:%d" % (port + 1)
    gh = os.path.join(out_dir, "gallery-host")
    for rel, text in gallery_pages().items():
        path = os.path.join(gh, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
    build_pulse(out_dir)
    build_kiln(out_dir)
    for base, dirs, files in os.walk(out_dir):
        for name in files:
            if os.path.splitext(name)[1] in TEXT_EXT:
                path = os.path.join(base, name)
                with open(path, encoding="utf-8") as f:
                    text = f.read()
                new = text.replace("{{GALLERY}}", gallery).replace("{{LIVE}}", live)
                if new != text:
                    with open(path, "w", encoding="utf-8") as f:
                        f.write(new)
    for slug, site in SITES.items():
        c = Canvas(PW, site["h"], site["pal"]["bg"])
        paint_site(c, slug)
        save_png(c, os.path.join(gh, "shots", "%s-full.png" % slug))
        for name, t in thumb(slug):
            save_png(t, os.path.join(gh, "shots", "%s-%s.png" % (slug, name)))
    for slug, d in DECKS.items():
        for n, kind in enumerate(d["slides"], 1):
            c = Canvas(DW, DH, d["pal"]["bg"])
            paint_slide(c, slug, n, kind)
            save_png(c, os.path.join(gh, "decks", slug, "slide-%02d.png" % n))
            t = Canvas(480, 270, d["pal"]["bg"], 0.25)
            paint_slide(t, slug, n, kind)
            save_png(t, os.path.join(gh, "decks", slug, "slide-%02d-thumb.png" % n))
    with open(os.path.join(out_dir, MARKER), "w", encoding="utf-8") as f:
        json.dump({"builder": BUILDER, "port": port}, f)
    return gallery, live


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the deepdive-design test bench.")
    parser.add_argument("out_dir")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)
    gallery, live = build(args.out_dir, args.port)
    print("built %s — gallery %s · live %s" % (args.out_dir, gallery, live))
    return 0


if __name__ == "__main__":
    sys.exit(main())

