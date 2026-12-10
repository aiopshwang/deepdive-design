# -*- coding: utf-8 -*-
"""CSS values made comparable: one spelling for a colour, a length or a shorthand, so that a draft's
`padding: 96px 24px` can be found in a reference that wrote `padding-top: 6rem` and `padding-left: 1.5rem`.

Nothing here computes layout. It only rewrites what was authored into a canonical form.
Standard library only. Python 3.9+.
"""
import colorsys
import re

_NAMED = (
    "aliceblue f0f8ff antiquewhite faebd7 aqua 00ffff aquamarine 7fffd4 azure f0ffff beige f5f5dc bisque ffe4c4 "
    "black 000000 blanchedalmond ffebcd blue 0000ff blueviolet 8a2be2 brown a52a2a burlywood deb887 cadetblue 5f9ea0 "
    "chartreuse 7fff00 chocolate d2691e coral ff7f50 cornflowerblue 6495ed cornsilk fff8dc crimson dc143c cyan 00ffff "
    "darkblue 00008b darkcyan 008b8b darkgoldenrod b8860b darkgray a9a9a9 darkgreen 006400 darkgrey a9a9a9 "
    "darkkhaki bdb76b darkmagenta 8b008b darkolivegreen 556b2f darkorange ff8c00 darkorchid 9932cc darkred 8b0000 "
    "darksalmon e9967a darkseagreen 8fbc8f darkslateblue 483d8b darkslategray 2f4f4f darkslategrey 2f4f4f "
    "darkturquoise 00ced1 darkviolet 9400d3 deeppink ff1493 deepskyblue 00bfff dimgray 696969 dimgrey 696969 "
    "dodgerblue 1e90ff firebrick b22222 floralwhite fffaf0 forestgreen 228b22 fuchsia ff00ff gainsboro dcdcdc "
    "ghostwhite f8f8ff gold ffd700 goldenrod daa520 gray 808080 green 008000 greenyellow adff2f grey 808080 "
    "honeydew f0fff0 hotpink ff69b4 indianred cd5c5c indigo 4b0082 ivory fffff0 khaki f0e68c lavender e6e6fa "
    "lavenderblush fff0f5 lawngreen 7cfc00 lemonchiffon fffacd lightblue add8e6 lightcoral f08080 lightcyan e0ffff "
    "lightgoldenrodyellow fafad2 lightgray d3d3d3 lightgreen 90ee90 lightgrey d3d3d3 lightpink ffb6c1 "
    "lightsalmon ffa07a lightseagreen 20b2aa lightskyblue 87cefa lightslategray 778899 lightslategrey 778899 "
    "lightsteelblue b0c4de lightyellow ffffe0 lime 00ff00 limegreen 32cd32 linen faf0e6 magenta ff00ff maroon 800000 "
    "mediumaquamarine 66cdaa mediumblue 0000cd mediumorchid ba55d3 mediumpurple 9370db mediumseagreen 3cb371 "
    "mediumslateblue 7b68ee mediumspringgreen 00fa9a mediumturquoise 48d1cc mediumvioletred c71585 "
    "midnightblue 191970 mintcream f5fffa mistyrose ffe4e1 moccasin ffe4b5 navajowhite ffdead navy 000080 "
    "oldlace fdf5e6 olive 808000 olivedrab 6b8e23 orange ffa500 orangered ff4500 orchid da70d6 palegoldenrod eee8aa "
    "palegreen 98fb98 paleturquoise afeeee palevioletred db7093 papayawhip ffefd5 peachpuff ffdab9 peru cd853f "
    "pink ffc0cb plum dda0dd powderblue b0e0e6 purple 800080 rebeccapurple 663399 red ff0000 rosybrown bc8f8f "
    "royalblue 4169e1 saddlebrown 8b4513 salmon fa8072 sandybrown f4a460 seagreen 2e8b57 seashell fff5ee "
    "sienna a0522d silver c0c0c0 skyblue 87ceeb slateblue 6a5acd slategray 708090 slategrey 708090 snow fffafa "
    "springgreen 00ff7f steelblue 4682b4 tan d2b48c teal 008080 thistle d8bfd8 tomato ff6347 turquoise 40e0d0 "
    "violet ee82ee wheat f5deb3 white ffffff whitesmoke f5f5f5 yellow ffff00 yellowgreen 9acd32"
).split()
NAMED = dict(zip(_NAMED[0::2], ("#" + h for h in _NAMED[1::2])))
NAMED["transparent"] = "rgba(0,0,0,0)"

LAYOUT, TYPE, COLOR, SHAPE, MOTION, VARS, OTHER = "layout", "type", "color", "shape", "motion", "vars", "other"
CATEGORIES = (LAYOUT, TYPE, COLOR, SHAPE, MOTION)

_LAYOUT_EXACT = frozenset((
    "display", "position", "top", "right", "bottom", "left", "z-index", "float", "clear", "box-sizing", "gap", "row-gap",
    "column-gap", "order", "width", "height", "min-width", "max-width", "min-height", "max-height", "aspect-ratio",
    "columns", "column-count", "column-width", "vertical-align", "object-fit", "object-position", "table-layout",
    "visibility", "isolation", "contain", "content-visibility", "resize", "flex", "inline-size", "block-size",
))
_LAYOUT_PREFIX = ("flex-", "grid", "align-", "justify-", "place-", "margin", "padding", "inset", "overflow", "container",
                  "scroll-margin", "scroll-padding", "scroll-snap", "overscroll")
_TYPE_PREFIX = ("font", "line-height", "letter-spacing", "text-", "word-", "white-space", "hyphens", "tab-size", "quotes",
                "list-style", "writing-mode", "direction", "line-clamp", "overflow-wrap", "hanging-punctuation", "unicode-bidi")
_COLOR_EXACT = frozenset((
    "color", "background", "background-color", "background-image", "border-color", "fill", "stroke", "accent-color",
    "caret-color", "opacity", "mix-blend-mode", "background-blend-mode", "filter", "backdrop-filter", "color-scheme",
    "outline-color", "text-decoration-color", "column-rule-color", "stop-color", "flood-color", "scrollbar-color",
))
_SHAPE_PREFIX = ("border", "outline", "box-shadow", "clip-path", "mask", "background-size", "background-position",
                 "background-repeat", "background-clip", "background-origin", "background-attachment", "stroke-", "shape-")
_MOTION_PREFIX = ("transition", "animation", "transform", "will-change", "scroll-behavior", "scroll-timeline", "view-timeline",
                  "translate", "rotate", "scale", "perspective", "backface-visibility", "offset", "view-transition")


def unprefixed(prop):
    """-webkit-backdrop-filter → backdrop-filter. Vendor prefixes say the same thing twice."""
    if prop.startswith("--"):
        return prop
    m = re.match(r"^-(?:webkit|moz|ms|o)-(.+)$", prop)
    return m.group(1) if m else prop


def category(prop):
    """Which kind of design decision a property is: layout, type, color, shape, motion — or vars / other."""
    if prop.startswith("--"):
        return VARS
    p = unprefixed(prop)
    if p in _COLOR_EXACT or p.endswith("-color"):
        return COLOR
    if p in ("overflow-wrap", "word-wrap", "text-overflow"):
        return TYPE
    if p in _LAYOUT_EXACT or p.startswith(_LAYOUT_PREFIX):
        return LAYOUT
    if p.startswith(_MOTION_PREFIX):
        return MOTION
    if p.startswith(_TYPE_PREFIX):
        return TYPE
    if p.startswith(_SHAPE_PREFIX):
        return SHAPE
    return OTHER


# ---------- colours ----------

def _hex(r, g, b, a=1.0):
    r, g, b = (max(0, min(255, int(round(x)))) for x in (r, g, b))
    if a >= 0.999:
        return "#%02x%02x%02x" % (r, g, b)
    return "rgba(%d,%d,%d,%s)" % (r, g, b, _num(round(a, 3)))


def _num(x):
    s = ("%.4f" % x).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _channel(token, scale=255.0):
    token = token.strip()
    if token.endswith("%"):
        return float(token[:-1]) / 100.0 * scale
    return float(token)


def _alpha(token):
    token = token.strip()
    return float(token[:-1]) / 100.0 if token.endswith("%") else float(token)


_FUNC_COLOR = re.compile(r"\b(rgba?|hsla?)\(([^()]*)\)", re.I)
_HEX_COLOR = re.compile(r"#([0-9a-fA-F]{3,8})\b")


def _func_color(m):
    name, inner = m.group(1).lower(), m.group(2)
    try:
        body, slash, alpha = inner.partition("/")
        parts = [p for p in re.split(r"[\s,]+", body.strip()) if p]
        a = _alpha(alpha) if slash else (_alpha(parts[3]) if len(parts) > 3 else 1.0)
        if len(parts) < 3 or any(p.startswith(("var", "calc")) or p in ("none", "from") for p in parts[:3]):
            return m.group(0)
        if name.startswith("rgb"):
            return _hex(_channel(parts[0]), _channel(parts[1]), _channel(parts[2]), a)
        h = float(re.sub(r"(deg|turn|rad|grad)$", "", parts[0]))
        if parts[0].endswith("turn"):
            h *= 360.0
        s, l = float(parts[1].rstrip("%")) / 100.0, float(parts[2].rstrip("%")) / 100.0
        r, g, b = colorsys.hls_to_rgb((h % 360.0) / 360.0, l, s)
        return _hex(r * 255, g * 255, b * 255, a)
    except (ValueError, IndexError):
        return m.group(0)


def _hex_color(m):
    h = m.group(1).lower()
    if len(h) == 3:
        return "#" + "".join(c * 2 for c in h)
    if len(h) == 4:
        r, g, b, a = (int(c * 2, 16) for c in h)
        return _hex(r, g, b, a / 255.0)
    if len(h) == 6:
        return "#" + h
    if len(h) == 8:
        return _hex(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(h[6:8], 16) / 255.0)
    return m.group(0)


_WORD = re.compile(r"(?<![-\w#.])([a-z]+)(?![-\w(])")


def canon_colors(text, named=False):
    """Every colour in a value in one spelling: #rrggbb, or rgba(r,g,b,a) when it is see-through."""
    text = _FUNC_COLOR.sub(_func_color, text)
    text = _HEX_COLOR.sub(_hex_color, text)
    if named:
        text = _WORD.sub(lambda m: NAMED.get(m.group(1), m.group(1)), text)
    return text


def colors_in(value, named=True):
    """The colours written in a value, canonical. `transparent` and `currentcolor` are not colours here."""
    v = canon_colors(value.lower(), named=named)
    return re.findall(r"#[0-9a-f]{6}\b|rgba\(\d+,\d+,\d+,[\d.]+\)", v)


# ---------- values ----------

_PROTECT = re.compile(r"(\"[^\"]*\"|'[^']*'|url\([^)]*\))")
_NUMBER = re.compile(r"(?<![\w.#-])(-?)(\d+\.?\d*|\.\d+)(%|[a-z]+)?", re.I)
_ZERO_UNITS = frozenset(("px", "em", "rem", "pt", "pc", "in", "cm", "mm", "vh", "vw", "vmin", "vmax", "ch", "ex",
                         "svh", "dvh", "lvh", "svw", "dvw", "lvw", "cqw", "cqh", "q"))
_TAKES_NAMED_COLOR = ("color", "background", "border", "outline", "fill", "stroke", "shadow", "text-decoration", "column-rule")


def _number(m, root_px):
    sign, digits, unit = m.group(1), m.group(2), (m.group(3) or "").lower()
    try:
        x = float(digits)
    except ValueError:
        return m.group(0)
    if unit == "rem":
        x, unit = x * root_px, "px"
    if x == 0 and (unit in _ZERO_UNITS or not unit):
        return "0"
    return ("-" if sign else "") + _num(x) + unit


_CALC = re.compile(r"calc\(((?:[^()]|\((?:[^()]|\([^()]*\))*\))*)\)")
_CALC_FLAT = re.compile(r"calc\(([^()]*)\)")
_CALC_TOKEN = re.compile(r"\s*(?:(\d*\.?\d+)([a-z%]*)|([-+*/()]))")


def _calc_value(expr):
    """`24px * 0.5` → (12.0, "px"). None when units mix or something other than arithmetic is inside."""
    tokens, at = [], 0
    expr = expr.strip()
    while at < len(expr):
        m = _CALC_TOKEN.match(expr, at)
        if not m or m.end() == at:
            return None
        tokens.append((float(m.group(1)), m.group(2)) if m.group(1) is not None else m.group(3))
        at = m.end()
    pos = [0]

    def peek():
        return tokens[pos[0]] if pos[0] < len(tokens) else None

    def factor():
        t = peek()
        pos[0] += 1
        if t == "-":
            v = factor()
            return None if v is None else (-v[0], v[1])
        if t == "+":
            return factor()
        if t == "(":
            v = expression()
            if peek() != ")":
                return None
            pos[0] += 1
            return v
        return t if isinstance(t, tuple) else None

    def term():
        v = factor()
        while v is not None and peek() in ("*", "/"):
            op = peek()
            pos[0] += 1
            w = factor()
            if w is None:
                return None
            if op == "*":
                if v[1] and w[1]:
                    return None
                v = (v[0] * w[0], v[1] or w[1])
            else:
                if w[1] or w[0] == 0:
                    return None
                v = (v[0] / w[0], v[1])
        return v

    def expression():
        v = term()
        while v is not None and peek() in ("+", "-"):
            op = peek()
            pos[0] += 1
            w = term()
            if w is None or (v[1] != w[1] and v[0] != 0 and w[0] != 0):
                return None
            v = (v[0] + w[0] if op == "+" else v[0] - w[0], v[1] or w[1])
        return v

    v = expression()
    return v if v is not None and pos[0] == len(tokens) else None


def _calc(m):
    v = _calc_value(m.group(1))
    if v is None:
        return m.group(0)
    if v[0] == 0 and (v[1] in _ZERO_UNITS or not v[1]):
        return "0"
    return _num(v[0]) + v[1]


def norm(prop, value, root_px=16.0):
    """One canonical spelling of a value: lower case, single spaces, rem as px, colours as hex. Strings and
    url(...) are left as they are (only the quotes of a url are dropped)."""
    out = []
    for i, piece in enumerate(_PROTECT.split(value.strip())):
        if i % 2:
            if piece.lower().startswith("url("):
                piece = "url(" + piece[4:-1].strip().strip("\"'") + ")"
            elif prop in ("font-family", "font") or prop.startswith("--"):
                piece = piece[1:-1].lower()  # "Inter" and Inter are the same family
            out.append(piece)
            continue
        p = re.sub(r"\s+", " ", piece.lower())
        p = _NUMBER.sub(lambda m: _number(m, root_px), p)
        p = canon_colors(p, named=prop.startswith("--") or any(k in prop for k in _TAKES_NAMED_COLOR))
        out.append(p)
    v = "".join(out)
    if "calc(" in v:  # calc(24px * 0.5) is 12px; the innermost calc() first, so nested ones fold too
        for _ in range(4):
            folded = _CALC.sub(_calc, _CALC_FLAT.sub(_calc, v))
            if folded == v:
                break
            v = folded
    v = re.sub(r"\s*([,/])\s*", r"\1", v)
    v = re.sub(r"\(\s+", "(", v)
    v = re.sub(r"\s+\)", ")", v)
    return re.sub(r"\s+", " ", v).strip()


def split_spaces(value):
    """Split a value at top-level spaces: `1px solid rgba(0, 0, 0, .1)` → three pieces."""
    parts, depth, cur = [], 0, []
    quote = None
    for c in value.strip():
        if quote:
            cur.append(c)
            if c == quote:
                quote = None
        elif c in "\"'":
            quote = c
            cur.append(c)
        elif c == "(":
            depth += 1
            cur.append(c)
        elif c == ")":
            depth = max(0, depth - 1)
            cur.append(c)
        elif c.isspace() and depth == 0:
            if cur:
                parts.append("".join(cur))
                cur = []
        else:
            cur.append(c)
    if cur:
        parts.append("".join(cur))
    return parts


def _four(parts):
    if len(parts) == 1:
        return parts * 4
    if len(parts) == 2:
        return [parts[0], parts[1], parts[0], parts[1]]
    if len(parts) == 3:
        return [parts[0], parts[1], parts[2], parts[1]]
    return parts[:4]


_SIDES = ("top", "right", "bottom", "left")
_CORNERS = ("top-left", "top-right", "bottom-right", "bottom-left")
_BORDER_STYLES = frozenset(("none", "hidden", "solid", "dashed", "dotted", "double", "groove", "ridge", "inset", "outset"))
_LOGICAL = {
    "margin-inline-start": "margin-left", "margin-inline-end": "margin-right", "margin-block-start": "margin-top",
    "margin-block-end": "margin-bottom", "padding-inline-start": "padding-left", "padding-inline-end": "padding-right",
    "padding-block-start": "padding-top", "padding-block-end": "padding-bottom", "inset-inline-start": "left",
    "inset-inline-end": "right", "inset-block-start": "top", "inset-block-end": "bottom", "inline-size": "width",
    "block-size": "height", "min-inline-size": "min-width", "max-inline-size": "max-width", "min-block-size": "min-height",
    "max-block-size": "max-height", "grid-gap": "gap", "grid-row-gap": "row-gap", "grid-column-gap": "column-gap",
    "word-wrap": "overflow-wrap", "border-start-start-radius": "border-top-left-radius",
    "border-start-end-radius": "border-top-right-radius", "border-end-start-radius": "border-bottom-left-radius",
    "border-end-end-radius": "border-bottom-right-radius",
}
_PAIRS = {
    "margin-inline": ("margin-left", "margin-right"), "margin-block": ("margin-top", "margin-bottom"),
    "padding-inline": ("padding-left", "padding-right"), "padding-block": ("padding-top", "padding-bottom"),
    "inset-inline": ("left", "right"), "inset-block": ("top", "bottom"), "gap": ("row-gap", "column-gap"),
    "overflow": ("overflow-x", "overflow-y"), "place-items": ("align-items", "justify-items"),
    "place-content": ("align-content", "justify-content"), "place-self": ("align-self", "justify-self"),
    "overscroll-behavior": ("overscroll-behavior-x", "overscroll-behavior-y"),
}


def _border(prefix, parts):
    width = style = None
    color = []
    for p in parts:
        if p in _BORDER_STYLES and style is None:
            style = p
        elif width is None and (re.match(r"^-?[\d.]", p) or p in ("thin", "medium", "thick") or p.startswith(("calc(", "var(", "clamp(", "min(", "max("))) and not color:
            width = p
        else:
            color.append(p)
    out = []
    if width is not None:
        out.append((prefix + "-width", width))
    if style is not None:
        out.append((prefix + "-style", style))
    if color:
        out.append((prefix + "-color", " ".join(color)))
    return out


def longhands(prop, value, root_px=16.0):
    """A declaration as canonical (property, value) pairs, shorthands opened up into the properties they set.
    A value that cannot be opened safely (var(), unusual syntax) comes back as one pair."""
    prop = unprefixed(prop)
    v = norm(prop, value, root_px)
    prop = _LOGICAL.get(prop, prop)
    if prop.startswith("--") or not v:
        return [(prop, v)]
    parts = split_spaces(v)
    whole = [(prop, v)]
    if any(p in ("inherit", "initial", "unset", "revert", "revert-layer") for p in parts):
        return whole
    if prop in ("margin", "padding", "inset", "scroll-margin", "scroll-padding", "border-width", "border-style", "border-color"):
        if not 1 <= len(parts) <= 4:
            return whole
        four = _four(parts)
        if prop == "inset":
            return list(zip(_SIDES, four))
        if prop.startswith("border-"):
            kind = prop.split("-", 1)[1]
            return [("border-%s-%s" % (side, kind), x) for side, x in zip(_SIDES, four)]
        return [("%s-%s" % (prop, side), x) for side, x in zip(_SIDES, four)]
    if prop == "border-radius":
        if "/" in v or not 1 <= len(parts) <= 4:
            return whole
        return [("border-%s-radius" % corner, x) for corner, x in zip(_CORNERS, _four(parts))]
    if prop in _PAIRS:
        if not 1 <= len(parts) <= 2:
            return whole
        a, b = _PAIRS[prop]
        return [(a, parts[0]), (b, parts[-1])]
    if prop in ("border", "outline"):
        got = _border(prop, parts)
        if prop == "outline" or not got:
            return got or whole
        out = []
        for name, x in got:
            kind = name.split("-", 1)[1]
            out.extend(("border-%s-%s" % (side, kind), x) for side in _SIDES)
        return out
    if prop in ("border-top", "border-right", "border-bottom", "border-left"):
        return _border(prop, parts) or whole
    if prop == "flex":
        if v == "none":
            return [("flex-grow", "0"), ("flex-shrink", "0"), ("flex-basis", "auto")]
        if v == "auto":
            return [("flex-grow", "1"), ("flex-shrink", "1"), ("flex-basis", "auto")]
        nums = [p for p in parts if re.match(r"^[\d.]+$", p)]
        rest = [p for p in parts if not re.match(r"^[\d.]+$", p)]
        if len(parts) > 3 or len(rest) > 1 or not nums and not rest:
            return whole
        grow = nums[0] if nums else "1"
        shrink = nums[1] if len(nums) > 1 else "1"
        basis = rest[0] if rest else (nums[2] if len(nums) > 2 else "0%")
        return [("flex-grow", grow), ("flex-shrink", shrink), ("flex-basis", "0%" if basis == "0" else basis)]
    if prop == "flex-flow":
        out = []
        for p in parts:
            out.append(("flex-wrap" if "wrap" in p else "flex-direction", p))
        return out or whole
    if prop in ("grid-column", "grid-row"):
        a, slash, b = v.partition("/")
        return [(prop + "-start", a.strip()), (prop + "-end", b.strip())] if slash else [(prop + "-start", a.strip())]
    if prop == "background":
        if len(parts) == 1 and (re.match(r"^(#[0-9a-f]{6}|rgba\(.*\)|transparent|currentcolor)$", parts[0])):
            return [("background-color", parts[0])]
        return whole
    return whole


_VAR = re.compile(r"var\(\s*(--[-\w]+)\s*(?:,([^()]*(?:\([^()]*\)[^()]*)*))?\)")


def var_names(value):
    return [m.group(1) for m in _VAR.finditer(value)]


def resolve(value, variables, limit=6, depth=0):
    """Every reading of a value once its var() are filled in from `variables` ({name: [values]}).
    A value without var() reads as itself. At most `limit` readings come back."""
    m = _VAR.search(value)
    if not m or depth > 8:
        return [value]
    name, fallback = m.group(1), m.group(2)
    options = list(variables.get(name, ()))[:limit]
    if not options and fallback is not None:
        options = [fallback.strip()]
    if not options:
        return [value]
    out = []
    for opt in options:
        for filled in resolve(value[:m.start()] + opt + value[m.end():], variables, limit, depth + 1):
            if filled not in out:
                out.append(filled)
            if len(out) >= limit:
                return out
    return out
