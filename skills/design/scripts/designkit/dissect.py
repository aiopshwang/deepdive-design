# -*- coding: utf-8 -*-
"""Take a captured reference apart: the values it is built from (tokens) and how its page is laid out (outline).

Both come from the authored code, not from a picture: every value printed here can be found, verbatim or in
canonical spelling, in the reference's all.css. Standard library only. Python 3.9+.
"""
import re
import urllib.parse
from collections import Counter

from . import css, cssval, dom

_PX = re.compile(r"^-?[\d.]+px$")
_EMPTY = frozenset(("", "inherit", "initial", "unset", "revert", "normal", "auto", "none"))
_TIME = re.compile(r"(?<![\w.])(\d*\.?\d+m?s)\b")
_EASE = re.compile(r"cubic-bezier\([^)]*\)|steps\([^)]*\)|linear\([^)]*\)|\bease(?:-in-out|-in|-out)?\b|\blinear\b")
_MEDIA_WIDTH = re.compile(r"(min|max)-width\s*:\s*([\d.]+)(px|em|rem)")
_MEDIA_RANGE = re.compile(r"width\s*(>=|<=|>|<)\s*([\d.]+)(px|em|rem)")
SKIP_TAGS = frozenset(("script", "style", "noscript", "template", "svg", "path", "br", "wbr", "link", "meta", "head", "title", "base", "source", "track", "picture", "defs"))
STRUCTURAL = frozenset(("header", "nav", "main", "section", "article", "aside", "footer", "form", "table", "ul", "ol", "dl", "figure", "details", "dialog"))
LAYOUT_PROPS = frozenset((
    "display", "grid-template-columns", "grid-template-areas", "grid-template-rows", "grid-auto-flow", "grid-auto-columns",
    "flex-direction", "flex-wrap", "flex-flow", "gap", "row-gap", "column-gap", "grid-gap", "justify-content", "align-items",
    "place-items", "position", "max-width", "width", "padding", "padding-top", "padding-bottom", "padding-left", "padding-right",
    "padding-inline", "padding-block", "columns", "column-count", "min-height", "height", "grid-column", "grid-row", "grid-area",
    "aspect-ratio", "top", "margin", "margin-inline", "flex",
))


def _role(prop):
    if prop == "color" or prop.startswith("text-decoration") or prop in ("caret-color", "-webkit-text-fill-color", "text-fill-color"):
        return "글자"
    if prop.startswith("background"):
        return "바탕"
    if prop.startswith(("border", "outline", "column-rule")):
        return "테두리"
    if "shadow" in prop:
        return "그림자"
    if prop in ("fill", "stroke", "stop-color"):
        return "아이콘"
    return "그 밖"


def _sort_px(counter):
    def key(item):
        m = re.match(r"^(-?[\d.]+)px", item[0])
        return (0, -float(m.group(1))) if m else (1, 0)
    return sorted(counter.items(), key=key)


def tokens(ref):
    """Count the design values a reference is built from. Returns a dict of Counters and lists."""
    variables = ref.variables
    root_px = ref.root_px()
    colors, roles, families, sizes, weights = Counter(), {}, Counter(), Counter(), Counter()
    line_heights, tracking, spacing, widths, radii, shadows = Counter(), Counter(), Counter(), Counter(), Counter(), Counter()
    grids, displays, durations, easings, breakpoints, var_uses = Counter(), Counter(), Counter(), Counter(), Counter(), Counter()
    transforms = Counter()

    def see(prop, raw):
        for name in cssval.var_names(raw):
            var_uses[name] += 1
        prop = cssval.unprefixed(prop)
        value = cssval.resolve(raw, variables, limit=1)[0]  # the first definition: the page as it loads
        role = _role(prop)
        if cssval.category(prop) in (cssval.COLOR, cssval.SHAPE) or "shadow" in prop or prop in ("fill", "stroke"):
            for c in cssval.colors_in(value):
                colors[c] += 1
                roles.setdefault(c, Counter())[role] += 1
        canon = cssval.norm(prop, value, root_px)
        if canon in _EMPTY or "var(" in canon:
            pass  # says nothing by itself: inherit, or a variable nobody defined
        elif prop == "font-family":
            families[canon] += 1
        elif prop == "font-size":
            sizes[canon] += 1
        elif prop == "font-weight":
            weights[canon] += 1
        elif prop == "line-height":
            line_heights[canon] += 1
        elif prop == "letter-spacing":
            tracking[canon] += 1
        elif prop == "box-shadow" and canon != "none":
            shadows[canon] += 1
        elif prop in ("grid-template-columns", "grid-template-areas", "grid-template-rows"):
            grids["%s: %s" % (prop, canon)] += 1
        elif prop == "display":
            displays[canon] += 1
        elif prop == "transform" and canon != "none":
            transforms[canon] += 1
        if prop.startswith(("transition", "animation")):
            for t in _TIME.findall(canon):
                durations[t] += 1
            for e in _EASE.findall(canon):
                easings[e] += 1
        for lp, lv in cssval.longhands(prop, value, root_px):
            if (lp.startswith(("margin-", "padding-")) or lp in ("row-gap", "column-gap")) and _PX.match(lv) and not lv.startswith("-"):
                spacing[lv] += 1
            elif lp.endswith("-radius") and lv not in ("0", "inherit"):
                radii[lv] += 1
            elif lp == "max-width" and lv not in ("none", "100%"):
                widths[lv] += 1

    for selector, rule, chain in css.walk_rules(ref.items):
        seen_here = set()
        for at in chain:
            if at.name != "media":
                continue
            for kind, n, unit in _MEDIA_WIDTH.findall(at.prelude.lower()):
                seen_here.add("%s-width %s" % (kind, cssval.norm("width", n + unit)))
            for op, n, unit in _MEDIA_RANGE.findall(at.prelude.lower()):
                seen_here.add("%s-width %s" % ("min" if ">" in op else "max", cssval.norm("width", n + unit)))
        for b in seen_here:
            breakpoints[b] += 1
        for d in rule.decls:
            if not d.prop.startswith("--"):
                see(d.prop, d.value)
    for node in ref.root.walk():
        style = node.get("style")
        if style:
            for d in css.parse_declarations(style):
                if not d.prop.startswith("--"):
                    see(d.prop, d.value)

    var_colors = {}
    for name, values in variables.items():
        for value in values[:1]:
            for reading in cssval.resolve(value, variables, limit=1):
                for c in cssval.colors_in(reading):
                    var_colors.setdefault(c, [])
                    if name not in var_colors[c]:
                        var_colors[c].append(name)

    faces = []
    for at in css.at_rules(ref.items, ("font-face",)):
        d = dict((x.prop, x.value) for x in at.decls)
        family = d.get("font-family", "").strip("\"' ")
        formats = sorted(set(re.findall(r"\.(woff2|woff|ttf|otf|eot)\b", d.get("src", ""), re.I)))
        faces.append((family, d.get("font-weight", "").strip(), d.get("font-style", "").strip(), ",".join(x.lower() for x in formats)))
    linked = []
    for node in ref.root.find_all("link"):
        href = node.get("href") or ""
        if "fonts.googleapis.com" in href or "fonts.bunny.net" in href or "use.typekit.net" in href or "rsms.me/inter" in href:
            query = urllib.parse.parse_qs(urllib.parse.urlsplit(href).query)
            names = [f.split(":")[0].replace("+", " ") for f in query.get("family", [])]
            linked.append((urllib.parse.urlsplit(href).netloc, ", ".join(names) or href))
    keyframes = []
    for at in css.at_rules(ref.items, css.KEYFRAMES):
        if at.prelude and at.prelude not in keyframes:
            keyframes.append(at.prelude)
    return {
        "root_px": root_px, "colors": colors, "roles": roles, "var_colors": var_colors, "families": families, "sizes": sizes,
        "weights": weights, "line_heights": line_heights, "tracking": tracking, "spacing": spacing, "widths": widths,
        "radii": radii, "shadows": shadows, "grids": grids, "displays": displays, "durations": durations, "easings": easings,
        "breakpoints": breakpoints, "faces": faces, "linked_fonts": linked, "keyframes": keyframes, "variables": variables,
        "var_uses": var_uses, "transforms": transforms,
    }


def _top(counter, n):
    return ", ".join("`%s` ×%d" % (k, v) for k, v in counter.most_common(n)) or "없음"


def tokens_markdown(ref, data=None):
    """tokens.md: the values of a reference, each one copied from its code. Counts are how often the code writes it."""
    t = data or tokens(ref)
    m = ref.meta
    out = ["# %s — %s" % (ref.id, m.get("title") or ref.url), ""]
    out.append("- 주소: %s" % ref.url)
    out.append("- 받은 때: %s%s" % (m.get("fetched_at", ""), " (브라우저에서 뜬 DOM 파일로)" if m.get("from_html_file") else ""))
    out.append("- 크기: HTML %s자 · 요소 %d · 스타일시트 %d개 · 규칙 %d · 선언 %d · style 속성 %d곳" % (
        format(m.get("html_chars", 0), ","), m.get("elements", 0), len(m.get("sheets", [])), m.get("rules", 0),
        m.get("declarations", 0), m.get("inline_style_attrs", 0)))
    if m.get("hints"):
        out.append("- 만든 도구(짐작): %s" % ", ".join(m["hints"]))
    if abs(t["root_px"] - 16.0) > 0.01:
        out.append("- 1rem = %spx (html 의 font-size 에서). 아래 px 값은 이 기준으로 바꾼 것이다" % cssval._num(t["root_px"]))
    for w in m.get("warnings", []):
        out.append("- 주의: %s" % w)
    out += ["", "아래 값은 모두 이 참고처의 코드(`all.css` · `page.html`)에 적힌 것이다. ×수는 코드에 적힌 횟수다. rem 은 px 로, 색은 hex 로 바꿔 적었다.", ""]

    out.append("## 색")
    out.append("")
    out.append("| 색 | 횟수 | 쓰인 자리 | 변수 |")
    out.append("|---|---|---|---|")
    for c, n in t["colors"].most_common(18):
        where = " · ".join("%s %d" % (k, v) for k, v in t["roles"].get(c, Counter()).most_common(4))
        names = ", ".join("`%s`" % x for x in t["var_colors"].get(c, [])[:4])
        out.append("| `%s` | %d | %s | %s |" % (c, n, where, names))
    if not t["colors"]:
        out.append("| (색을 찾지 못했다) | | | |")
    out += ["", "## 글꼴", ""]
    out.append("- 가족: %s" % _top(t["families"], 6))
    if t["faces"]:
        seen = []
        for family, weight, style, formats in t["faces"]:
            text = "%s%s%s%s" % (family, " " + weight if weight else "", " " + style if style and style != "normal" else "", " (%s)" % formats if formats else "")
            if text not in seen:
                seen.append(text)
        out.append("- @font-face: %s%s" % (" · ".join(seen[:14]), " …" if len(seen) > 14 else ""))
    for netloc, names in t["linked_fonts"][:4]:
        out.append("- 글꼴 서비스(%s): %s" % (netloc, names))
    out.append("- 크기(큰 것부터): %s" % (", ".join("`%s` ×%d" % (k, v) for k, v in _sort_px(Counter(dict(t["sizes"].most_common(16))))) or "없음"))
    out.append("- 굵기: %s" % _top(t["weights"], 8))
    out.append("- 줄 높이: %s" % _top(t["line_heights"], 8))
    out.append("- 자간: %s" % _top(t["tracking"], 6))
    out += ["", "## 간격 · 폭", ""]
    out.append("- 간격(padding · margin · gap, 큰 것부터): %s" % (", ".join("`%s` ×%d" % (k, v) for k, v in _sort_px(Counter(dict(t["spacing"].most_common(18))))) or "없음"))
    out.append("- 폭(max-width): %s" % _top(t["widths"], 8))
    out.append("- 중단점(@media, 안에 든 규칙 수): %s" % (", ".join("`%s` ×%d" % (k, v) for k, v in sorted(t["breakpoints"].items(), key=lambda kv: -kv[1])[:10]) or "없음"))
    out += ["", "## 배치", ""]
    out.append("- display: %s" % _top(t["displays"], 8))
    if t["grids"]:
        out.append("- 격자:")
        for k, v in t["grids"].most_common(12):
            out.append("  - `%s` ×%d" % (k if len(k) < 220 else k[:220] + "…", v))
    else:
        out.append("- 격자: grid-template 선언 없음")
    out += ["", "## 모양", ""]
    out.append("- 모서리: %s" % _top(t["radii"], 8))
    if t["shadows"]:
        out.append("- 그림자:")
        for k, v in t["shadows"].most_common(6):
            out.append("  - `%s` ×%d" % (k if len(k) < 220 else k[:220] + "…", v))
    else:
        out.append("- 그림자: 없음")
    out += ["", "## 움직임", ""]
    out.append("- 시간: %s" % _top(t["durations"], 6))
    out.append("- 가감속: %s" % _top(t["easings"], 5))
    out.append("- @keyframes: %s" % (", ".join("`%s`" % k for k in t["keyframes"][:14]) or "없음"))
    if t["transforms"]:
        out.append("- transform: %s" % _top(t["transforms"], 5))
    if t["variables"]:
        out += ["", "## 변수 (많이 쓰인 것부터)", ""]
        ranked = sorted(t["variables"], key=lambda name: -t["var_uses"].get(name, 0))
        for name in ranked[:48]:
            values = t["variables"][name]
            shown = values[0] if len(values[0]) < 120 else values[0][:120] + "…"
            more = " (다른 값 %d개)" % (len(values) - 1) if len(values) > 1 else ""
            out.append("- `%s: %s`%s · var() %d번" % (name, shown, more, t["var_uses"].get(name, 0)))
        if len(ranked) > 48:
            out.append("- … 그 밖에 %d개 (all.css 에서 `--` 로 찾는다)" % (len(ranked) - 48))
    return "\n".join(out) + "\n"


# ---------- the layout map of a page ----------

def _short(value, limit=70):
    value = re.sub(r"\s+", " ", value)
    return value if len(value) <= limit else value[:limit] + "…"


def layout_facts(ref, el, width):
    """The layout an element is given at this width, as {property: value with var() filled in}."""
    eff = ref.index.effective(el, width, props=LAYOUT_PROPS)
    out = {}
    for prop, value in eff.items():
        filled = cssval.resolve(value, ref.variables, limit=1)[0]
        out[prop] = re.sub(r"\s+", " ", filled.strip())
    if "flex-flow" in out:
        for piece in out.pop("flex-flow").split():
            out.setdefault("flex-wrap" if "wrap" in piece else "flex-direction", piece)
    if "grid-gap" in out:
        out.setdefault("gap", out.pop("grid-gap"))
    return out


def _padding(f):
    if "padding" in f:
        return f["padding"]
    sides = [f.get("padding-" + s) for s in ("top", "right", "bottom", "left")]
    if f.get("padding-block"):
        sides[0] = sides[0] or f["padding-block"].split()[0]
        sides[2] = sides[2] or f["padding-block"].split()[-1]
    if f.get("padding-inline"):
        sides[3] = sides[3] or f["padding-inline"].split()[0]
        sides[1] = sides[1] or f["padding-inline"].split()[-1]
    known = [s for s in sides if s]
    if len(known) < 2 or all(s == "0" for s in known):
        return ""
    return " ".join(s or "·" for s in sides)


def layout_summary(f):
    """One readable phrase for the layout facts of an element."""
    parts = []
    display = f.get("display", "")
    if "grid" in display:
        parts.append("grid")
        if f.get("grid-template-columns"):
            parts.append("단 `%s`" % _short(f["grid-template-columns"]))
        if f.get("grid-template-areas"):
            parts.append("areas `%s`" % _short(f["grid-template-areas"], 90))
        if f.get("grid-template-rows"):
            parts.append("줄 `%s`" % _short(f["grid-template-rows"], 40))
        if f.get("grid-auto-flow"):
            parts.append("흐름 " + f["grid-auto-flow"])
    elif "flex" in display:
        direction = f.get("flex-direction", "row")
        parts.append("flex" + (" 세로" if direction.startswith("column") else " 가로") + (" 줄바꿈" if "wrap" in f.get("flex-wrap", "") and "nowrap" not in f.get("flex-wrap", "") else ""))
    elif display == "none":
        parts.append("숨김")
    elif display and display not in ("block", "inline", "inline-block"):
        parts.append(display)
    if f.get("columns") or f.get("column-count"):
        parts.append("다단 " + (f.get("columns") or f.get("column-count")))
    gap = f.get("gap") or " ".join(x for x in (f.get("row-gap"), f.get("column-gap")) if x)
    if gap:
        parts.append("gap " + gap)
    if "grid" in display or "flex" in display:
        if f.get("justify-content"):
            parts.append("justify " + f["justify-content"])
        if f.get("align-items") or f.get("place-items"):
            parts.append("align " + (f.get("align-items") or f.get("place-items")))
    if f.get("position") in ("sticky", "fixed", "absolute"):
        parts.append(f["position"] + (" top " + f["top"] if f.get("top") else ""))
    for prop, label in (("grid-area", "자리"), ("grid-column", "열"), ("grid-row", "행")):
        if f.get(prop):
            parts.append("%s `%s`" % (label, _short(f[prop], 30)))
    if f.get("max-width") and f["max-width"] not in ("none", "100%"):
        parts.append("max-width " + f["max-width"])
    elif f.get("width") and re.search(r"\d", f["width"]) and f["width"] not in ("100%",):
        parts.append("width " + _short(f["width"], 30))
    if f.get("_child"):
        parts.append("자식 폭 " + f["_child"])
    pad = _padding(f)
    if pad and pad not in ("0", "0 0 0 0"):
        parts.append("padding " + _short(pad, 40))
    if f.get("min-height") and f["min-height"] not in ("0", "auto"):
        parts.append("min-height " + f["min-height"])
    if f.get("aspect-ratio"):
        parts.append("비율 " + f["aspect-ratio"])
    return " · ".join(parts)


def _key(f):
    return (f.get("display", ""), f.get("grid-template-columns", ""), f.get("grid-template-areas", ""), f.get("flex-direction", ""),
            f.get("position", ""), f.get("_child", ""))


def _child_width(ref, el, width):
    """How wide the children of a flex row are made (`33.333%`, `1 1 320px`), when the row itself does not say."""
    kids = _kids(el)
    if len(kids) < 2:
        return ""
    f = layout_facts(ref, kids[min(1, len(kids) - 1)], width)
    for prop in ("width", "flex", "max-width"):
        value = f.get(prop, "")
        if value and re.search(r"\d", value) and value not in ("100%", "0 0 auto", "0 1 auto", "1", "1 1 0%"):
            return _short(re.sub(r"(\.\d{2})\d+", r"\1", value), 28)
        if prop == "width" and value == "100%":
            return "100%"
    return ""


def _kids(el):
    return [c for c in el.elements() if c.tag not in SKIP_TAGS]


def _repeat(el):
    """`a.card ×6` when most children are built alike."""
    kids = _kids(el)
    if len(kids) < 3:
        return ""
    names = Counter(k.label(2) for k in kids)
    name, n = names.most_common(1)[0]
    return "%s ×%d" % (name, n) if n >= 3 else ""


def _size(el):
    return sum(1 for _ in el.walk())


def outline(ref, depth=4, at=None, limit=170, widths=(1440, 390)):
    """The layout map of a page as lines of text. Each line is one element that holds a part of the page together:
    `@index  label — its layout as authored (and how it changes on a phone) — its heading (how many elements)`.
    `at` starts the map at that element (an index) instead of <body>."""
    root = ref.root
    start = dom.by_index(root, at) if at else (root.find("body") or root)
    if start is None:
        return ["@%s 는 이 쪽에 없다" % at]
    lines, cut = [], [0]

    def shown(el):
        kids = _kids(el)
        return el.tag in STRUCTURAL or len(kids) >= 2 or el is start

    def line(el, level):
        wide = layout_facts(ref, el, widths[0])
        if "flex" in wide.get("display", "") and not wide.get("flex-direction", "").startswith("column"):
            wide["_child"] = _child_width(ref, el, widths[0])
        text = layout_summary(wide)
        if len(widths) > 1:
            narrow = layout_facts(ref, el, widths[1])
            if "flex" in narrow.get("display", "") and not narrow.get("flex-direction", "").startswith("column"):
                narrow["_child"] = _child_width(ref, el, widths[1])
            if _key(narrow) != _key(wide):
                text += " ‖ %dpx: %s" % (widths[1], layout_summary(narrow) or "block")
        head = el.heading(48)
        repeat = _repeat(el)
        bits = ["@%-4d %s%s" % (el.index, "  " * level, el.label())]
        if text:
            bits.append(text)
        if head:
            bits.append("「%s」" % head)
        tail = "요소 %d" % _size(el)
        if repeat:
            tail += " · " + repeat
        return " — ".join(bits) + " (%s)" % tail

    def go(el, level):
        if len(lines) >= limit:
            cut[0] += 1
            return
        if shown(el):
            lines.append(line(el, level))
            level += 1
        if level > depth:
            return
        for kid in _kids(el):
            if kid.tag in SKIP_TAGS:
                continue
            if _kids(kid) or kid.tag in STRUCTURAL:
                go(kid, level)

    go(start, 0)
    if cut[0]:
        lines.append("… 줄이 %d개를 넘어 끊었다. 더 보려면 한 구획을 골라 `outline <참고처> --at @번호` 로 연다" % limit)
    return lines
