#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Draw the images used in the READMEs. Standard library only, plus Chrome (or Chromium · Edge · Brave) and macOS sips.

    python3 assets/make_assets.py

Every screen in the pictures is a real output of the skill, kept in examples/murmur/: the three landing-page drafts
for Murmur and its seed-pitch deck, from one run against the real galleries. The script shoots them with a headless
browser and lays them out.

Writes into assets/: banner.svg · banner.ko.svg · how-it-works.svg · how-it-works.ko.svg · drafts.jpg · slides.jpg ·
presenter.jpg · social-preview.png
"""
import base64
import glob
import os
import shutil
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
EXAMPLES = os.path.join(ROOT, "examples")
SANS = "ui-sans-serif, system-ui, -apple-system, 'Segoe UI', 'Apple SD Gothic Neo', 'Malgun Gothic', 'Noto Sans KR', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Apple SD Gothic Neo', 'Malgun Gothic', monospace"
NAVY_A, NAVY_B, AMBER = "#0b1220", "#13203b", "#f59e0b"

TEXT = {
    "en": {
        "aria": "deepdive-design: real references, seen at full size. Drafts built from their actual code.",
        "kicker": "WEB &amp; PRESENTATION DESIGN SKILL · CLAUDE CODE &amp; CODEX",
        "line1": "Real references, seen at full size.",
        "line2": "Drafts built from their actual code.",
        "chip": "924 / 1,047 declarations from the references' code",
        "how_aria": "How deepdive-design works: brief, scout, full size, capture, lift, drafts, trace, finish",
        "steps": [("1", "Brief", "reads what you mean;", "criteria before looking"), ("2", "Scout", "3+ galleries, 2+ pages,", "12+ candidates"),
                  ("3", "Full size", "opens the real screens,", "logs what it saw"), ("4", "Capture", "HTML + every stylesheet,", "tokens and a layout map"),
                  ("5", "Lift", "whole sections, with", "the CSS that styles them"), ("6", "Drafts", "three, each on a", "different reference layout"),
                  ("7", "Trace", "counts the drafts' CSS", "against the references"), ("8", "Finish", "a web page, or an HTML", "deck + timed talk script")],
        "tool": "recorded or counted by the tool",
        "agent": "done by the agent, guided by the skill",
    },
    "ko": {
        "aria": "deepdive-design: 레퍼런스를 원래 크기로 보고, 그 사이트의 실제 코드로 시안을 짓습니다.",
        "kicker": "웹 · 발표 디자인 스킬 · CLAUDE CODE &amp; CODEX",
        "line1": "레퍼런스를 원래 크기로 보고,",
        "line2": "그 사이트의 실제 코드로 시안을 짓습니다.",
        "chip": "시안의 CSS 선언 1,047개 중 924개가 레퍼런스 코드에서",
        "how_aria": "deepdive-design 이 도는 차례: 브리프, 훑기, 크게 보기, 코드 받기, 뜯기, 시안, 맞대기, 마무리",
        "steps": [("1", "브리프", "요청의 뜻을 읽고", "보기 전에 기준을"), ("2", "훑기", "갤러리 3곳 · 2쪽 이상", "후보 12개 이상"),
                  ("3", "크게 보기", "실제 화면을 원래 크기로,", "본 것을 기록"), ("4", "코드 받기", "HTML 과 모든 스타일시트,", "값과 배치 지도"),
                  ("5", "뜯기", "구획을 그 구획을", "꾸미는 CSS 째로"), ("6", "시안 셋", "시안마다 다른", "레퍼런스의 배치로"),
                  ("7", "맞대기", "시안의 CSS 를", "레퍼런스 코드와 대조"), ("8", "마무리", "웹 퍼블리싱, 또는", "HTML 발표 자료 + 대본")],
        "tool": "도구가 기록하거나 세는 걸음",
        "agent": "스킬을 따라 에이전트가 하는 걸음",
    },
}
TOOL_STEPS = (2, 3, 6)  # full size (seen log) · capture (saved originals) · trace (counted)


# ---------- the browser ----------

def chrome():
    for path in (os.environ.get("CHROME"), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                 "/Applications/Chromium.app/Contents/MacOS/Chromium", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                 "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
                 shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chromium-browser")):
        if path and os.path.exists(path):
            return path
    raise SystemExit("no Chrome-like browser found (set CHROME=<path>)")


def shoot(url, out, width, height, profile):
    subprocess.run([chrome(), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--user-data-dir=" + profile,
                    "--window-size=%d,%d" % (width, height), "--virtual-time-budget=4000", "--screenshot=" + out, url],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    if not os.path.isfile(out):
        raise SystemExit("the browser did not write %s" % out)


def to_jpeg(png, jpg, width=None, quality=86):
    args = ["sips", "-s", "format", "jpeg", "-s", "formatOptions", str(quality)] + (["--resampleWidth", str(width)] if width else []) + [png, "--out", jpg]
    subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)


def data_uri(path):
    with open(path, "rb") as f:
        return "data:image/jpeg;base64," + base64.b64encode(f.read()).decode("ascii")


# ---------- the shots: real outputs from examples/ ----------

def capture(work):
    profile = os.path.join(work, "profile")
    shots = {}
    for d in ("a", "b", "c"):
        out = os.path.join(work, "draft-%s.png" % d)
        shoot("file://" + os.path.join(EXAMPLES, "murmur", d, "index.html"), out, 1440, 900, profile)
        shots[d] = out
    with open(os.path.join(EXAMPLES, "murmur", "deck", "deck.html"), encoding="utf-8") as f:
        deck = f.read()
    still = os.path.join(work, "deck-still.html")  # the same deck with its fades turned off, so a shot is never mid-fade
    with open(still, "w", encoding="utf-8") as f:
        f.write(deck.replace("</head>", "<style>*,*::before,*::after{transition:none!important;animation:none!important}</style></head>", 1))
    for n in range(1, 10):
        out = os.path.join(work, "slide-%d.png" % n)
        shoot("file://%s#%d.9" % (still, n), out, 1920, 1080, profile)
        shots["slide-%d" % n] = out
    out = os.path.join(work, "presenter.png")
    shoot("file://%s?presenter#4.9" % still, out, 1600, 1000, profile)
    shots["presenter"] = out
    return shots


# ---------- SVG: banner and how it works ----------

def banner(t, thumbs, width=1280, height=400):
    cards = []
    for i, (d, angle, x, y) in enumerate((("a", -7, 724, 92), ("b", 0, 840, 58), ("c", 7, 956, 96))):
        cards.append("""<g transform="translate(%d %d) rotate(%d 150 100)">
<rect x="-2" y="-2" width="304" height="214" rx="12" fill="#000" opacity=".28" transform="translate(6 10)"/>
<rect width="300" height="210" rx="10" fill="#f8fafc"/>
<circle cx="14" cy="11" r="3.5" fill="#f87171"/><circle cx="26" cy="11" r="3.5" fill="#fbbf24"/><circle cx="38" cy="11" r="3.5" fill="#34d399"/>
<clipPath id="clip%d"><rect x="4" y="22" width="292" height="184" rx="6"/></clipPath>
<image href="%s" x="4" y="22" width="292" height="183" preserveAspectRatio="xMidYMin slice" clip-path="url(#clip%d)"/>
<text x="282" y="15" font-size="11" font-weight="800" text-anchor="end" fill="#0f172a" font-family="%s">%s</text>
</g>""" % (x, y, angle, i, data_uri(thumbs[d]), i, MONO, d.upper()))
    return """<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 %(w)d %(h)d" width="%(w)d" height="%(h)d" role="img" aria-label="%(aria)s">
<title>%(aria)s</title>
<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="%(na)s"/><stop offset="1" stop-color="%(nb)s"/></linearGradient></defs>
<rect width="%(w)d" height="%(h)d" rx="24" fill="url(#bg)"/>
<g font-family="%(sans)s">
<text x="72" y="%(ky)d" font-size="15" font-weight="700" fill="%(amber)s" letter-spacing="1.8">%(kicker)s</text>
<text x="66" y="%(ty)d" font-size="84" font-weight="800" fill="#ffffff" letter-spacing="-2">deepdive<tspan fill="%(amber)s">-</tspan>design</text>
<text x="72" y="%(l1)d" font-size="27" fill="#cbd5e1">%(line1)s</text>
<text x="72" y="%(l2)d" font-size="27" font-weight="700" fill="#ffffff">%(line2)s</text>
</g>
<g transform="translate(0 %(dy)d)">%(cards)s</g>
<g transform="translate(744 %(cy)d)" font-family="%(mono)s">
<rect width="456" height="38" rx="19" fill="#f8fafc"/>
<polyline points="18,19 24,25 34,13" fill="none" stroke="#ea580c" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
<text x="44" y="24" font-size="13" font-weight="700" fill="#0f172a">%(chip)s</text>
</g>
</svg>
""" % {"w": width, "h": height, "aria": t["aria"], "na": NAVY_A, "nb": NAVY_B, "sans": SANS, "mono": MONO, "amber": AMBER,
       "kicker": t["kicker"], "line1": t["line1"], "line2": t["line2"], "chip": t["chip"], "cards": "\n".join(cards),
       "ky": 112 + (height - 400) // 2, "ty": 208 + (height - 400) // 2, "l1": 262 + (height - 400) // 2, "l2": 302 + (height - 400) // 2,
       "dy": (height - 400) // 2 - 22, "cy": 330 + (height - 400) // 2}


def how(t):
    boxes = []
    for i, (num, name, a, b) in enumerate(t["steps"]):
        row, col = divmod(i, 4)
        x, y = 30 + col * 308, 28 + row * 150
        tool = i in TOOL_STEPS
        fill, stroke, ink = ("#fff7ed", "#ea580c", "#9a3412") if tool else ("#f8fafc", "#94a3b8", "#0f172a")
        boxes.append('<rect x="%d" y="%d" width="282" height="118" rx="14" fill="%s" stroke="%s" stroke-width="2"/>' % (x, y, fill, stroke))
        boxes.append('<text x="%d" y="%d" font-size="15" font-weight="700" fill="%s">%s</text>' % (x + 20, y + 32, "#ea580c" if tool else "#64748b", num))
        boxes.append('<text x="%d" y="%d" font-size="23" font-weight="800" fill="%s">%s</text>' % (x + 46, y + 34, ink, name))
        boxes.append('<text x="%d" y="%d" font-size="15" fill="#334155">%s</text>' % (x + 20, y + 72, a))
        boxes.append('<text x="%d" y="%d" font-size="15" fill="#334155">%s</text>' % (x + 20, y + 96, b))
        if col < 3:
            boxes.append('<path d="M%d %d h14 m-6 -6 l6 6 -6 6" fill="none" stroke="#64748b" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>' % (x + 287, y + 59))
    # from the end of the first row down to the start of the second
    boxes.append('<path d="M1171 147 v6 q0 8 -8 8 H179 q-8 0 -8 8 v4 m-6 -6 l6 6 6 -6" fill="none" stroke="#64748b" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>')
    return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 350" width="1280" height="350" role="img" aria-label="%(aria)s">
<title>%(aria)s</title>
<rect width="1280" height="350" rx="20" fill="#ffffff"/>
<g font-family="%(sans)s">
%(boxes)s
<rect x="30" y="316" width="16" height="16" rx="4" fill="#fff7ed" stroke="#ea580c" stroke-width="2"/>
<text x="54" y="329" font-size="14" fill="#334155">%(tool)s</text>
<rect x="400" y="316" width="16" height="16" rx="4" fill="#f8fafc" stroke="#94a3b8" stroke-width="2"/>
<text x="424" y="329" font-size="14" fill="#334155">%(agent)s</text>
</g>
</svg>
""" % {"aria": t["how_aria"], "sans": SANS, "boxes": "\n".join(boxes), "tool": t["tool"], "agent": t["agent"]}


# ---------- pictures laid out in a page, then shot ----------

PAGE = """<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0}body{background:linear-gradient(135deg,%s,%s);font-family:%s;padding:%dpx;box-sizing:border-box;width:%dpx;height:%dpx}
.win{background:#f8fafc;border-radius:14px;overflow:hidden;box-shadow:0 18px 50px rgba(0,0,0,.45)}
.bar{height:30px;display:flex;align-items:center;gap:7px;padding:0 14px;background:#e2e8f0}
.bar i{width:11px;height:11px;border-radius:50%%;display:block}.bar i:nth-child(1){background:#f87171}.bar i:nth-child(2){background:#fbbf24}.bar i:nth-child(3){background:#34d399}
.bar b{margin-left:auto;font:800 14px/1 %s;color:#0f172a}
img{display:block;width:100%%}.slide{border-radius:12px;overflow:hidden;box-shadow:0 14px 40px rgba(0,0,0,.45)}
</style></head><body>%s</body></html>"""


def layout(body, width, height, pad, profile, out):
    path = out + ".html"
    with open(path, "w", encoding="utf-8") as f:
        f.write(PAGE % (NAVY_A, NAVY_B, SANS, pad, width, height, MONO, body))
    shoot("file://" + path, out, width, height, profile)


def window(src, label, style=""):
    return '<div class="win" style="%s"><div class="bar"><i></i><i></i><i></i><b>%s</b></div><img src="file://%s"></div>' % (style, label, src)


def main():
    work = tempfile.mkdtemp(prefix="design-assets-")
    try:
        shots = capture(work)
        profile = os.path.join(work, "profile")
        thumbs = {}
        for d in ("a", "b", "c"):
            thumbs[d] = os.path.join(work, "thumb-%s.jpg" % d)
            to_jpeg(shots[d], thumbs[d], width=600, quality=78)
        for lang, suffix in (("en", ""), ("ko", ".ko")):
            with open(os.path.join(HERE, "banner%s.svg" % suffix), "w", encoding="utf-8") as f:
                f.write(banner(TEXT[lang], thumbs))
            with open(os.path.join(HERE, "how-it-works%s.svg" % suffix), "w", encoding="utf-8") as f:
                f.write(how(TEXT[lang]))

        # three drafts, side by side
        body = '<div style="display:flex;gap:44px;align-items:flex-start">%s</div>' % "".join(
            window(shots[d], "DRAFT " + d.upper(), "flex:1") for d in ("a", "b", "c"))
        png = os.path.join(work, "drafts.png")
        layout(body, 2400, 600, 56, profile, png)
        to_jpeg(png, os.path.join(HERE, "drafts.jpg"), quality=88)

        # six slides of the deck
        picks = (1, 2, 4, 5, 6, 9)
        body = '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:36px">%s</div>' % "".join(
            '<div class="slide"><img src="file://%s"></div>' % shots["slide-%d" % n] for n in picks)
        png = os.path.join(work, "slides.png")
        layout(body, 2400, 1028, 56, profile, png)
        to_jpeg(png, os.path.join(HERE, "slides.jpg"), quality=88)

        # the presenter view
        png = os.path.join(work, "presenter.png.out.png")
        layout(window(shots["presenter"], "PRESENTER · S"), 1760, 1116, 56, profile, png)
        to_jpeg(png, os.path.join(HERE, "presenter.jpg"), quality=88)

        # the picture a link to the repository shows (GitHub: Settings → Social preview)
        svg = os.path.join(work, "social.svg")
        with open(svg, "w", encoding="utf-8") as f:
            f.write(banner(TEXT["en"], thumbs, height=640).replace('rx="24"', 'rx="0"', 1).replace(
                "</svg>", '<text x="72" y="590" font-size="20" fill="#94a3b8" font-family="%s">github.com/aiopshwang/deepdive-design'
                          '  ·  open source, MIT</text>\n</svg>' % SANS))
        page = os.path.join(work, "social.html")
        with open(page, "w", encoding="utf-8") as f:
            f.write('<!doctype html><html><body style="margin:0"><img src="file://%s" width="1280" height="640" style="display:block"></body></html>' % svg)
        shoot("file://" + page, os.path.join(HERE, "social-preview.png"), 1280, 640, profile)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    names = sorted(os.path.basename(p) for p in glob.glob(os.path.join(HERE, "*")) if not p.endswith(".py"))
    print("wrote " + " · ".join(names))


if __name__ == "__main__":
    main()
