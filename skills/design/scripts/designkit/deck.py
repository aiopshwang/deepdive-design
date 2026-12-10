# -*- coding: utf-8 -*-
"""The HTML presentation: scaffold a deck with the engine inside, check it, and turn its speaker notes into
a script with times.

A deck is one HTML file. Each slide is a <section class="slide">; what the presenter says on it is in its
<aside class="notes">. The engine (assets/deck) is copied into the file, so the deck opens by double click and
runs with no network. Standard library only. Python 3.9+.
"""
import html as htmllib
import os
import re

from . import capture, css, dom

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ASSETS = os.path.join(HERE, "assets", "deck")
DEFAULT_CPM = 300          # spoken units per minute; a default this tool picked, change it with --cpm
SLIDE_CHANGE = 2.0         # seconds lost between slides
PAUSE = 1.5                # seconds for a bare [쉼] / [pause]
TEXT_HEAVY = 220           # visible characters on one slide beyond which the room reads instead of listening
MANY_BULLETS = 6
ENGINE_CSS = re.compile(r"(<style\b[^>]*\bid=[\"']deck-engine[\"'][^>]*>)(.*?)(</style>)", re.S | re.I)
ENGINE_JS = re.compile(r"(<script\b[^>]*\bid=[\"']deck-engine-js[\"'][^>]*>)(.*?)(</script>)", re.S | re.I)
_BRACKET = re.compile(r"\[([^\[\]]{0,40})\]")
_HANGUL = re.compile(r"[가-힣]")
_CJK = re.compile(r"[぀-ヿ一-鿿]")
_WORD = re.compile(r"[A-Za-z][A-Za-z'’-]*")
_DIGIT = re.compile(r"\d")
_EXTERNAL = re.compile(r"^(https?:)?//", re.I)


def _asset(name):
    with open(os.path.join(ASSETS, name), encoding="utf-8") as f:
        return f.read()


def _sample_slide(number, title=None):
    if number == 1:
        return (
            '<section class="slide" data-ref="mine">\n'
            "  <h1>%s</h1>\n"
            "  <p>이 발표가 지키려는 약속 한 줄</p>\n"
            '  <aside class="notes">\n'
            "    <p>여기에 이 장에서 말할 것을 말하듯이 적습니다. [쉼]</p>\n"
            "    <p>다음 장으로 넘어가는 말로 끝냅니다.</p>\n"
            "  </aside>\n"
            "</section>\n" % htmllib.escape(title or "제목")
        )
    return (
        '<section class="slide" data-ref="mine">\n'
        "  <h2>%d번째 장의 한 줄 주장</h2>\n"
        "  <p>주장을 받치는 것 하나</p>\n"
        '  <aside class="notes">\n'
        "    <p>이 장에서 말할 것.</p>\n"
        "  </aside>\n"
        "</section>\n" % number
    )


def scaffold(title, minutes=10, slides=3):
    """A new deck as text: the engine inside, a bare placeholder look, and a few empty slides to replace."""
    body = "\n".join(_sample_slide(i, title) for i in range(1, max(1, slides) + 1))
    text = _asset("template.html")
    text = text.replace("{{DECK_CSS}}", _asset("deck.css").rstrip()).replace("{{DECK_JS}}", _asset("deck.js").rstrip())
    return text.replace("{{TITLE}}", htmllib.escape(title)).replace("{{MINUTES}}", str(minutes)).replace("{{SLIDES}}", body)


def install_engine(text):
    """Put the current engine into a deck's HTML: replace the engine blocks it has, or add them. Returns (text, what was done)."""
    engine_css, engine_js = _asset("deck.css").rstrip(), _asset("deck.js").rstrip()
    did = []
    if ENGINE_CSS.search(text):
        text = ENGINE_CSS.sub(lambda m: m.group(1) + "\n" + engine_css + "\n" + m.group(3), text, count=1)
        did.append("엔진 CSS 를 새것으로 바꿨다")
    else:
        block = '<style id="deck-engine">\n%s\n</style>\n' % engine_css
        m = re.search(r"<style\b", text, re.I) or re.search(r"</head>", text, re.I)
        at = m.start() if m else 0
        text = text[:at] + block + text[at:]
        did.append("엔진 CSS 를 넣었다")
    if ENGINE_JS.search(text):
        text = ENGINE_JS.sub(lambda m: m.group(1) + "\n" + engine_js + "\n" + m.group(3), text, count=1)
        did.append("엔진 JS 를 새것으로 바꿨다")
    else:
        block = '<script id="deck-engine-js">\n%s\n</script>\n' % engine_js
        m = re.search(r"</body>", text, re.I)
        at = m.start() if m else len(text)
        text = text[:at] + block + text[at:]
        did.append("엔진 JS 를 넣었다")
    return text, did


def has_engine(text):
    return bool(ENGINE_JS.search(text))


# ---------- reading a deck ----------

def speak_units(text):
    """How much there is to say: Hangul syllables count one each, a Latin word two, a digit one."""
    spoken = _BRACKET.sub(" ", text)
    return len(_HANGUL.findall(spoken)) + len(_CJK.findall(spoken)) + 2 * len(_WORD.findall(spoken)) + len(_DIGIT.findall(spoken))


def pauses(text):
    """Seconds asked for in brackets: [쉼] · [pause] are 1.5 s, [쉼 3] is 3 s. Other brackets are stage directions."""
    total = 0.0
    for m in _BRACKET.finditer(text):
        inner = m.group(1).strip().lower()
        k = re.match(r"^(쉼|멈춤|pause|beat)\s*(\d+(?:\.\d+)?)?\s*(초|s|sec)?$", inner)
        if k:
            total += float(k.group(2)) if k.group(2) else PAUSE
    return total


def speak_seconds(text, cpm=DEFAULT_CPM):
    if not text.strip():
        return 0.0
    return speak_units(text) / float(cpm) * 60.0 + pauses(text)


class Slide(object):
    def __init__(self, number, node):
        self.number, self.node = number, node
        notes = [n for n in node.walk() if "notes" in n.classes and n is not node]
        self.notes_node = notes[0] if notes else None
        self.notes = self._notes_text()
        self.title = (node.get("data-title") or "").strip() or self._title()
        try:
            self.seconds = float(node.get("data-seconds") or 0)
        except ValueError:
            self.seconds = 0.0
        self.ref = node.get("data-ref")
        self.visible = self._visible_text()
        self.bullets = sum(1 for n in node.walk() if n.tag == "li" and not self._in_notes(n))
        self.steps = sum(1 for n in node.walk() if "step" in n.classes)

    def _in_notes(self, n):
        return self.notes_node is not None and (n is self.notes_node or any(a is self.notes_node for a in n.ancestors()))

    def _title(self):
        for n in self.node.walk():
            if self._in_notes(n):
                continue
            if n.tag in ("h1", "h2", "h3") or "title" in n.classes:
                return n.text(120)
        return ""

    def _notes_text(self):
        if self.notes_node is None:
            return ""
        paragraphs = []
        blocks = [n for n in self.notes_node.walk() if n.tag in ("p", "li", "blockquote", "h4", "h5") and n is not self.notes_node]
        if blocks:
            for b in blocks:
                if not any(a in blocks for a in b.ancestors()):
                    t = b.text()
                    if t:
                        paragraphs.append(("- " if b.tag == "li" else "") + t)
        else:
            t = self.notes_node.text()
            if t:
                paragraphs.append(t)
        return "\n\n".join(paragraphs)

    def _visible_text(self):
        out = []
        stack = [self.node]
        while stack:
            n = stack.pop()
            if isinstance(n, dom.Text):
                if n.text.strip():
                    out.append(n.text.strip())
            elif n is self.notes_node or n.tag in ("script", "style", "template", "svg"):
                continue
            else:
                stack.extend(reversed(n.children))
        return re.sub(r"\s+", " ", " ".join(out))


class Deck(object):
    def __init__(self, path):
        self.path = os.path.abspath(path)
        with open(self.path, "rb") as f:
            self.text = f.read().decode("utf-8", "replace")
        self.root = dom.parse(self.text)
        self.slides = [Slide(i, n) for i, n in enumerate((n for n in self.root.walk() if "slide" in n.classes and n.tag in ("section", "div", "article")), 1)]
        body = self.root.find("body")
        self.minutes = None
        self.cpm = None
        if body is not None:
            try:
                self.minutes = float(body.get("data-minutes")) if body.get("data-minutes") else None
            except ValueError:
                self.minutes = None
            try:
                self.cpm = float(body.get("data-cpm")) if body.get("data-cpm") else None
            except ValueError:
                self.cpm = None
        title = self.root.find("title")
        self.title = title.text(160) if title is not None else ""

    def externals(self):
        """Addresses the deck loads from the network: [(what, url)]. With no network at the venue these break."""
        out = []
        for n in self.root.walk():
            if n.tag in ("img", "script", "video", "audio", "iframe", "source", "embed") and _EXTERNAL.match(n.get("src") or ""):
                out.append((n.tag, n.get("src")))
            elif n.tag == "link" and _EXTERNAL.match(n.get("href") or "") and any(r in (n.get("rel") or "").lower() for r in ("stylesheet", "preload", "icon", "preconnect")):
                if "preconnect" not in (n.get("rel") or "").lower():
                    out.append(("link", n.get("href")))
            elif n.tag == "style":
                sheet = capture._own_text(n)
                for m in capture._URL_IN_CSS.finditer(sheet):
                    url = m.group(1).strip("\"'")
                    if _EXTERNAL.match(url):
                        out.append(("css url()", url))
                for item in css.parse(sheet) if "@import" in sheet else ():
                    if isinstance(item, css.AtRule) and item.name == "import":
                        target, _media = capture.import_target(item.prelude)
                        if target and _EXTERNAL.match(target):
                            out.append(("@import", target))
        return out

    def missing_files(self):
        """Local files the deck points at that are not there."""
        base, out = os.path.dirname(self.path), []
        for n in self.root.walk():
            for attr in ("src", "href", "poster"):
                v = n.get(attr)
                if not v or n.tag == "a" or _EXTERNAL.match(v) or v.startswith(("data:", "#", "mailto:", "javascript:", "blob:")):
                    continue
                if n.tag == "link" and "stylesheet" not in (n.get("rel") or "").lower() and "icon" not in (n.get("rel") or "").lower():
                    continue
                local = os.path.join(base, v.split("?")[0].split("#")[0])
                if not os.path.exists(local) and v not in out:
                    out.append(v)
        return out


CHECKED_TAGS = ("section", "aside", "div", "ul", "ol", "h1", "h2", "h3", "figure", "table", "main", "header", "footer", "span", "blockquote")


def unbalanced(text):
    """Tags whose openings and closings do not add up: [(tag, opened, closed)]. A stray </p> counts as well."""
    body = re.sub(r"<!--.*?-->|<script\b.*?</script>|<style\b.*?</style>", "", text, flags=re.S | re.I)
    out = []
    for tag in CHECKED_TAGS + ("p",):
        opened = len(re.findall(r"<%s(?=[\s>/])" % tag, body, re.I))
        closed = len(re.findall(r"</%s\s*>" % tag, body, re.I))
        if (tag != "p" and opened != closed) or (tag == "p" and closed > opened):
            out.append((tag, opened, closed))
    return out


def _clock(seconds):
    seconds = int(round(max(0, seconds)))
    return "%d:%02d" % (seconds // 60, seconds % 60)


def _korean_time(seconds):
    seconds = int(round(max(0, seconds)))
    m, s = seconds // 60, seconds % 60
    return ("%d분 %d초" % (m, s)) if m and s else ("%d분" % m) if m else ("%d초" % s)


def timings(deck, cpm=None):
    """[(slide, seconds to say its notes)] and the total, slide changes included."""
    rate = cpm or deck.cpm or DEFAULT_CPM
    rows = [(s, speak_seconds(s.notes, rate)) for s in deck.slides]
    total = sum(t for s, t in rows) + SLIDE_CHANGE * max(0, len(rows) - 1)
    return rows, total, rate


def check(path, cpm=None, minutes=None, measured=None):
    """Check a deck without a browser. `measured` is the result of the engine's ?check when a browser ran it.
    Returns (the line for the report, [what is flagged], the Deck)."""
    deck = Deck(path)
    flags = []
    name = os.path.basename(path)
    if not deck.slides:
        return "발표 자료: %s 에 슬라이드(<section class=\"slide\">)가 없다" % name, ["%s: 슬라이드가 하나도 없다" % name], deck
    rows, total, rate = timings(deck, cpm)
    target = minutes or deck.minutes
    with_notes = [s for s in deck.slides if s.notes.strip()]
    silent = [s.number for s in deck.slides if not s.notes.strip()]
    if silent:
        flags.append("%s: 발표 스크립트가 없는 슬라이드 %s — 그 장에서 할 말을 <aside class=\"notes\"> 에 적는다" % (name, ", ".join(str(n) for n in silent)))
    untitled = [s.number for s in deck.slides if not s.title]
    if untitled:
        flags.append("%s: 제목이 없는 슬라이드 %s — 제목(h1 · h2 · h3)이나 data-title 을 준다(한눈 보기와 스크립트가 제목으로 찾는다)" % (name, ", ".join(str(n) for n in untitled)))
    heavy = [s for s in deck.slides if len(s.visible) > TEXT_HEAVY or s.bullets > MANY_BULLETS]
    for s in heavy:
        flags.append("%s: %d번 슬라이드에 글이 많다(글자 %d · 항목 %d). 화면에는 주장만 두고 풀이는 스크립트로 옮긴다" % (name, s.number, len(s.visible), s.bullets))
    if target and with_notes:
        low, high = target * 60 * 0.9, target * 60 * 1.1
        if total < low or total > high:
            flags.append("%s: 말하는 시간이 %s이다. 목표 %s분에서 10%% 넘게 벗어난다(분당 %d자로 셈)" % (name, _korean_time(total), _fmt(target), rate))
    for tag, opened, closed in unbalanced(deck.text):
        flags.append("%s: <%s> 여는 태그 %d · 닫는 태그 %d — 고치다 태그가 잘렸는지 본다" % (name, tag, opened, closed))
    if target and with_notes and (total < target * 60 * 0.9 or total > target * 60 * 1.1):
        ranked = sorted(rows, key=lambda r: -r[1])
        pick = ranked[:3] if total > target * 60 else ranked[::-1][:3]
        flags.append("%s: %s 장: %s" % (name, "줄일 만한 긴" if total > target * 60 else "보탤 만한 짧은",
                                        " · ".join("%d번 %s" % (sl.number, _clock(t)) for sl, t in pick)))
    externals = deck.externals()
    if externals:
        hosts = sorted(set(re.sub(r"^(https?:)?//([^/]+).*$", r"\2", u) for kind, u in externals))
        flags.append("%s: 바깥 주소에 기대는 것 %d개(%s). 발표장에 인터넷이 없으면 깨진다. 파일로 싣거나 없어도 되게 한다" % (name, len(externals), ", ".join(hosts[:5])))
    missing = deck.missing_files()
    if missing:
        flags.append("%s: 가리키는 파일이 없다: %s" % (name, ", ".join(missing[:6])))
    if not has_engine(deck.text):
        flags.append("%s: 엔진이 들어 있지 않다. `design.py deck engine %s` 로 넣는다(넘기기 · 발표자 화면 · 인쇄)" % (name, name))
    seen = "브라우저로 재지 않음"
    if measured:
        over = [r for r in measured.get("perSlide", []) if r.get("overflow")]
        small = [r for r in measured.get("perSlide", []) if r.get("smallText")]
        broken = [r for r in measured.get("perSlide", []) if r.get("brokenImages")]
        for r in over:
            flags.append("%s: %d번 슬라이드에서 화면 밖으로 넘치는 것 %d개(%s)" % (name, r["n"], r["overflow"], ", ".join(r.get("overflowAt", [])[:4])))
        for r in small:
            flags.append("%s: %d번 슬라이드에 %dpx 보다 작은 글자가 있다(가장 작은 것 %spx). 뒷자리에서 읽히지 않는다" % (name, r["n"], measured.get("minFont", 24), r.get("smallest")))
        for r in broken:
            flags.append("%s: %d번 슬라이드에 깨진 그림 %d개" % (name, r["n"], r["brokenImages"]))
        seen = "넘침 %d · 작은 글자 %d · 깨진 그림 %d (브라우저로 잼)" % (len(over), len(small), len(broken))
    line = "발표 자료: 슬라이드 %d · 발표 스크립트 %d / %d · 말하는 시간 %s%s · 글이 많은 슬라이드 %d · 바깥 주소 %d · 화면: %s" % (
        len(deck.slides), len(with_notes), len(deck.slides), _korean_time(total),
        "(목표 %s분 · 분당 %d자)" % (_fmt(target), rate) if target else "(분당 %d자)" % rate, len(heavy), len(externals), seen)
    return line, flags, deck


def _fmt(x):
    return ("%g" % x) if x is not None else ""


def check_line(path):
    line, flags, _deck = check(path)
    return line, flags


def script_markdown(path, cpm=None):
    """The talk as Markdown: for each slide its title, its time and running total, and what to say."""
    deck = Deck(path)
    rows, total, rate = timings(deck, cpm)
    out = ["# %s — 발표 스크립트" % (deck.title or os.path.basename(path)), ""]
    out.append("- 슬라이드 %d장 · 말하는 시간 약 %s%s" % (len(deck.slides), _korean_time(total), " (목표 %s분)" % _fmt(deck.minutes) if deck.minutes else ""))
    out.append("- 시간은 분당 %d자로 셈한 것이다(한글 한 음절 1 · 영어 낱말 2 · 숫자 한 자리 1, 장 넘김 %g초, [쉼] %g초). 실제 빠르기는 소리 내어 읽어 맞춘다." % (rate, SLIDE_CHANGE, PAUSE))
    out.append("- 대괄호는 말하지 않는 표시다: [쉼] · [쉼 3] · [화면을 가리키며] · [다음]")
    out += ["", "| 장 | 제목 | 시간 | 누적 |", "|---|---|---|---|"]
    running = 0.0
    for s, t in rows:
        running += t + (SLIDE_CHANGE if s.number > 1 else 0)
        out.append("| %d | %s | %s | %s |" % (s.number, (s.title or "(제목 없음)").replace("|", "/"), _clock(t), _clock(running)))
    out.append("")
    running = 0.0
    for s, t in rows:
        running += t + (SLIDE_CHANGE if s.number > 1 else 0)
        out.append("## %d. %s" % (s.number, s.title or "(제목 없음)"))
        out.append("")
        out.append("`%s` · 누적 `%s`%s" % (_clock(t), _clock(running), " · 걸음 %d" % s.steps if s.steps else ""))
        out.append("")
        out.append(s.notes if s.notes.strip() else "_(발표 스크립트 없음)_")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


_OPEN_TAG = re.compile(r"<(section|div|article)\b([^>]*)>", re.I)
_CLASS_ATTR = re.compile(r"\bclass\s*=\s*(\"([^\"]*)\"|'([^']*)'|([^\s>]+))", re.I)


def slide_tags(text):
    """The opening tags of the slides in the source, in order: (start, end, tag, attributes). A slide is an element whose
    class list holds the word `slide` itself (`slide-inner` is not one); tags inside comments and scripts do not count."""
    masked = re.sub(r"<!--.*?-->|<script\b.*?</script>|<style\b.*?</style>|<template\b.*?</template>",
                    lambda m: " " * len(m.group(0)), text, flags=re.S | re.I)
    out = []
    for m in _OPEN_TAG.finditer(masked):
        c = _CLASS_ATTR.search(m.group(2))
        classes = (c.group(2) or c.group(3) or c.group(4) or "").split() if c else []
        if "slide" in classes:
            out.append((m.start(), m.end(), m.group(1), text[m.start() + 1 + len(m.group(1)):m.end() - 1]))
    return out


def write_times(path, cpm=None):
    """Write data-seconds on every slide from the length of its notes. Returns (slides touched, total seconds).
    Raises ValueError when the source and the parsed deck do not agree on how many slides there are."""
    deck = Deck(path)
    rows, total, rate = timings(deck, cpm)
    seconds = [max(5, int(round(t + SLIDE_CHANGE))) for s_, t in rows]
    tags = slide_tags(deck.text)
    if len(tags) != len(seconds):
        raise ValueError("슬라이드를 %d장으로 읽었는데 여는 태그는 %d개다. 슬라이드 안에 class 에 slide 가 든 요소가 또 있는지, 태그가 깨졌는지 본다" % (len(seconds), len(tags)))
    parts, last = [], 0
    for (start, end, tag, attrs), sec in zip(tags, seconds):
        attrs = re.sub(r"\s+data-seconds\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", "", attrs)
        parts.append(deck.text[last:start])
        parts.append("<%s%s data-seconds=\"%d\">" % (tag, attrs.rstrip(), sec))
        last = end
    parts.append(deck.text[last:])
    with open(path, "w", encoding="utf-8") as f:
        f.write("".join(parts))
    return len(seconds), total
