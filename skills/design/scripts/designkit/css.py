# -*- coding: utf-8 -*-
"""CSS as a designer's reference reads it: parse it, print it one declaration per line, and tell which
rules apply to which elements.

This is not a browser. It reads the authored CSS (minified or not, with nesting, layers and at-rules),
keeps every declaration as written, and matches selectors against the small DOM in dom.py. States such as
:hover count as "could apply"; what a rule does in a browser is not computed.
Standard library only. Python 3.9+.
"""
import re

__all__ = [
    "Decl", "Rule", "AtRule", "Comment", "parse", "dump", "walk_rules", "split_commas",
    "parse_selector", "matches", "specificity", "media_applies", "StyleIndex", "flat_selector",
]


class Decl(object):
    __slots__ = ("prop", "value", "important")

    def __init__(self, prop, value, important=False):
        self.prop, self.value, self.important = prop, value, important

    def __repr__(self):
        return "Decl(%s: %s%s)" % (self.prop, self.value, " !important" if self.important else "")


class Rule(object):
    """A style rule: a selector list and its declarations. `children` holds nested rules and at-rules."""
    __slots__ = ("selector", "decls", "children", "parent")

    def __init__(self, selector):
        self.selector, self.decls, self.children, self.parent = selector, [], [], None


class AtRule(object):
    """An at-rule. `block` is False for statements (@import …;). Declarations (as in @font-face) are in `decls`."""
    __slots__ = ("name", "prelude", "decls", "children", "parent", "block")

    def __init__(self, name, prelude, block=True):
        self.name, self.prelude, self.block = name, prelude, block
        self.decls, self.children, self.parent = [], [], None


class Comment(object):
    __slots__ = ("text",)

    def __init__(self, text):
        self.text = text


_INTEREST = re.compile(r"/\*|[{};\"'()\[\]\\]")
_WS = re.compile(r"\s*")
_COMMENT = re.compile(r"/\*.*?\*/", re.S)
_IMPORTANT = re.compile(r"!\s*important\s*$", re.I)
_SPACES = re.compile(r"\s+")


def _string_end(text, i):
    """The index just after the string that starts at i (a quote). An unterminated string ends at the line end."""
    quote, n, j = text[i], len(text), i + 1
    while j < n:
        c = text[j]
        if c == "\\":
            j += 2
            continue
        if c == quote:
            return j + 1
        if c == "\n":
            return j
        j += 1
    return n


def _scan(text, i):
    """Where the statement starting at i ends: (position, char), char being '{', ';', '}' or '' at the end of the text.
    Strings, comments, escapes and whatever sits inside () or [] are skipped, so a data: URL or :is(a, b) is safe."""
    n, depth, pos = len(text), 0, i
    while True:
        m = _INTEREST.search(text, pos)
        if not m:
            return n, ""
        c, p = m.group(), m.start()
        if c == "/*":
            e = text.find("*/", p + 2)
            pos = n if e < 0 else e + 2
        elif c in "\"'":
            pos = _string_end(text, p)
        elif c == "\\":
            pos = p + 2
        elif c in "([":
            depth += 1
            pos = p + 1
        elif c in ")]":
            depth = max(0, depth - 1)
            pos = p + 1
        elif depth == 0:
            return p, c
        elif c == "}" and depth > 0 and text.find(")", p) < 0 and text.find("]", p) < 0:
            return p, c  # a bracket that never closes: do not swallow the rest of the sheet
        else:
            pos = p + 1


def _clean(head):
    return _SPACES.sub(" ", _COMMENT.sub(" ", head)).strip()


def _decl(head):
    prop, sep, value = head.partition(":")
    prop = prop.strip()
    if not sep or not prop or " " in prop or prop[0] in "@&.#>+~[":
        return None
    value = value.strip()
    important = False
    m = _IMPORTANT.search(value)
    if m:
        important, value = True, value[:m.start()].rstrip()
    if not prop.startswith("--"):
        prop = prop.lower()
    return Decl(prop, value, important)


def _at_parts(head):
    m = re.match(r"@([-\w]+)\s*(.*)$", head, re.S)
    if not m:
        return head[1:].lower(), ""
    return m.group(1).lower(), m.group(2).strip()


def _attach(node, body):
    for item in body:
        if isinstance(item, Decl):
            node.decls.append(item)
        else:
            if not isinstance(item, Comment):
                item.parent = node
            node.children.append(item)


def _parse_items(text, i, nested):
    items, n = [], len(text)
    while i < n:
        i = _WS.match(text, i).end()
        if i >= n:
            break
        if text[i] == "}":
            if nested:
                return items, i + 1
            i += 1
            continue
        if text.startswith("/*", i):
            e = text.find("*/", i + 2)
            e = n if e < 0 else e
            items.append(Comment(text[i + 2:e].strip()))
            i = min(n, e + 2)
            continue
        if text.startswith("<!--", i):
            i += 4
            continue
        if text.startswith("-->", i):
            i += 3
            continue
        p, c = _scan(text, i)
        head = _clean(text[i:p])
        if c == "{":
            if head.startswith("@"):
                name, prelude = _at_parts(head)
                node = AtRule(name, prelude)
            else:
                node = Rule(head)
            body, i = _parse_items(text, p + 1, True)
            _attach(node, body)
            items.append(node)
            continue
        if head:
            if head.startswith("@"):
                name, prelude = _at_parts(head)
                items.append(AtRule(name, prelude, block=False))
            else:
                d = _decl(head)
                if d:
                    items.append(d)
        if c == "}":
            if nested:
                return items, p + 1
            i = p + 1
        elif c == ";":
            i = p + 1
        else:
            i = n
    return items, n


def parse(text):
    """Parse a stylesheet into a list of Rule · AtRule · Comment (and stray Decl) items. Never raises on bad CSS."""
    if text.startswith("﻿"):
        text = text[1:]
    try:
        items, _ = _parse_items(text, 0, False)
    except RecursionError:
        items = []
    return items


def parse_declarations(text):
    """The declarations of a style="" attribute."""
    return [item for item in parse(text) if isinstance(item, Decl)]


def dump(items, indent=0):
    """Print items back as CSS: one declaration per line, two spaces per level. Values are kept as written."""
    out = []
    _dump(items, indent, out)
    return "\n".join(out) + ("\n" if out else "")


def _dump(items, indent, out):
    pad = "  " * indent
    for item in items:
        if isinstance(item, Decl):
            out.append("%s%s: %s%s;" % (pad, item.prop, item.value, " !important" if item.important else ""))
        elif isinstance(item, Comment):
            out.append("%s/* %s */" % (pad, item.text))
        elif isinstance(item, Rule):
            out.append("%s%s {" % (pad, ", ".join(split_commas(item.selector)) or item.selector))
            _dump(item.decls, indent + 1, out)
            _dump(item.children, indent + 1, out)
            out.append(pad + "}")
        elif isinstance(item, AtRule):
            head = "@%s%s" % (item.name, (" " + item.prelude) if item.prelude else "")
            if not item.block:
                out.append("%s%s;" % (pad, head))
            else:
                out.append("%s%s {" % (pad, head))
                _dump(item.decls, indent + 1, out)
                _dump(item.children, indent + 1, out)
                out.append(pad + "}")


def split_commas(text):
    """Split at top-level commas (not inside (), [] or strings)."""
    parts, depth, start, i, n = [], 0, 0, 0, len(text)
    while i < n:
        c = text[i]
        if c in "\"'":
            i = _string_end(text, i)
            continue
        if c == "\\":
            i += 2
            continue
        if c in "([":
            depth += 1
        elif c in ")]":
            depth = max(0, depth - 1)
        elif c == "," and depth == 0:
            parts.append(text[start:i].strip())
            start = i + 1
        i += 1
    last = text[start:].strip()
    if last:
        parts.append(last)
    return [p for p in parts if p]


# At-rules whose block holds rules that style elements (their own conditions decide when).
CONDITIONAL = ("media", "supports", "container", "layer", "scope", "document", "-moz-document", "starting-style")
KEYFRAMES = ("keyframes", "-webkit-keyframes", "-moz-keyframes", "-o-keyframes")


def flat_selector(parent, child):
    """The selector of a nested rule written out in full (CSS nesting)."""
    if not parent:
        return child
    outs = []
    for c in split_commas(child):
        if "&" in c:
            ps = split_commas(parent)
            outs.append(c.replace("&", ps[0] if len(ps) == 1 else ":is(%s)" % parent))
        else:
            for p in split_commas(parent):
                outs.append((p + " " + c) if not c.startswith((">", "+", "~")) else (p + " " + c))
    return ", ".join(outs)


def walk_rules(items, chain=(), parent_selector=""):
    """Yield (selector written in full, Rule, chain of enclosing conditional at-rules) for every style rule.
    Keyframe steps and the blocks of @font-face and friends are not style rules and are skipped."""
    for item in items:
        if isinstance(item, Rule):
            sel = flat_selector(parent_selector, item.selector)
            yield sel, item, chain
            if item.children:
                for x in walk_rules(item.children, chain, sel):
                    yield x
        elif isinstance(item, AtRule) and item.block:
            if item.name in KEYFRAMES:
                continue
            if item.name in CONDITIONAL:
                if item.decls and parent_selector:  # declarations directly inside @media nested in a rule
                    ghost = Rule(parent_selector)
                    ghost.decls = item.decls
                    yield parent_selector, ghost, chain + (item,)
                for x in walk_rules(item.children, chain + (item,), parent_selector):
                    yield x


def at_rules(items, names):
    """Every at-rule with one of these names, at any depth."""
    for item in items:
        if isinstance(item, AtRule):
            if item.name in names:
                yield item
            for x in at_rules(item.children, names):
                yield x
        elif isinstance(item, Rule) and item.children:
            for x in at_rules(item.children, names):
                yield x


# ---------- selectors ----------

_HEXESC = re.compile(r"([0-9a-fA-F]{1,6})\s?")

# Pseudo-classes that depend on what the user does or on state. A rule carrying one "could apply" to the element.
STATE = frozenset((
    "hover", "focus", "active", "visited", "link", "any-link", "focus-visible", "focus-within", "target", "checked",
    "disabled", "enabled", "required", "optional", "valid", "invalid", "placeholder-shown", "read-only",
    "read-write", "indeterminate", "default", "open", "popover-open", "fullscreen", "autofill", "user-valid",
    "user-invalid", "current", "past", "future", "playing", "paused", "modal", "picture-in-picture", "in-range",
    "out-of-range", "target-within", "blank", "dir", "lang", "defined", "has", "state",
))
NEVER = frozenset(("host", "host-context", "scope", "slotted", "part"))
OLD_PSEUDO_ELEMENTS = frozenset(("before", "after", "first-line", "first-letter"))


class Compound(object):
    __slots__ = ("tag", "id", "classes", "attrs", "pseudos", "element")

    def __init__(self):
        self.tag, self.id, self.classes, self.attrs, self.pseudos, self.element = None, None, [], [], [], None

    def key(self):
        """What to index this compound by: the id, else a class, else the tag, else '*'."""
        if self.id:
            return "#" + self.id
        if self.classes:
            return "." + self.classes[0]
        if self.tag and self.tag != "*":
            return self.tag
        return "*"


def _ident(s, i):
    out, n = [], len(s)
    while i < n:
        c = s[i]
        if c == "\\":
            m = _HEXESC.match(s, i + 1)
            if m:
                try:
                    out.append(chr(int(m.group(1), 16)))
                except (ValueError, OverflowError):
                    out.append("�")
                i = m.end()
            elif i + 1 < n:
                out.append(s[i + 1])
                i += 2
            else:
                i += 1
        elif c.isalnum() or c in "-_" or ord(c) > 127:
            out.append(c)
            i += 1
        else:
            break
    return "".join(out), i


def _balanced(s, i):
    """s[i] is '(' or '['. Return (inner text, index after the closing bracket)."""
    opener = s[i]
    closer = ")" if opener == "(" else "]"
    depth, j, n = 0, i, len(s)
    while j < n:
        c = s[j]
        if c in "\"'":
            j = _string_end(s, j)
            continue
        if c == "\\":
            j += 2
            continue
        if c == opener:
            depth += 1
        elif c == closer:
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
        j += 1
    return s[i + 1:], n


_ATTR = re.compile(r"^\s*([-\w\\|:]+)\s*(?:([~|^$*]?=)\s*(\"[^\"]*\"|'[^']*'|[^\s\]]+)\s*([iIsS])?)?\s*$")


def _parse_compound(s, i):
    comp, n, start = Compound(), len(s), i
    while i < n:
        c = s[i]
        if c == "*":
            comp.tag = "*"
            i += 1
        elif c == "&":
            i += 1
        elif c == "#":
            comp.id, i = _ident(s, i + 1)
        elif c == ".":
            name, j = _ident(s, i + 1)
            if j == i + 1:
                return None, n
            comp.classes.append(name)
            i = j
        elif c == "[":
            inner, i = _balanced(s, i)
            m = _ATTR.match(inner)
            if m:
                value = m.group(3)
                if value and value[0] in "\"'":
                    value = value[1:-1]
                comp.attrs.append((m.group(1).lower(), m.group(2), value, (m.group(4) or "").lower()))
        elif c == ":":
            double = s.startswith("::", i)
            name, j = _ident(s, i + (2 if double else 1))
            name = name.lower()
            arg = None
            if j < n and s[j] == "(":
                arg, j = _balanced(s, j)
            if double or name in OLD_PSEUDO_ELEMENTS:
                comp.element = name
            else:
                comp.pseudos.append((name, arg))
            i = j
        elif c == "|":
            comp.tag = None  # a namespace prefix came before: the element name follows
            i += 1
        elif c.isalnum() or c in "-_\\" or ord(c) > 127:
            name, j = _ident(s, i)
            if j == i:
                return None, n
            comp.tag = name.lower()
            i = j
        else:
            break
    if i == start:
        return None, n
    return comp, i


_SELECTOR_CACHE = {}


def parse_selector(selector):
    """One complex selector (no top-level comma) as [(combinator before it, Compound), …] from left to right.
    None when it cannot be read (keyframe steps, broken selectors)."""
    hit = _SELECTOR_CACHE.get(selector)
    if hit is not None or selector in _SELECTOR_CACHE:
        return hit
    parts, i, n, comb = [], 0, len(selector), None
    ok = True
    while i < n:
        c = selector[i]
        if c.isspace():
            if parts and comb is None:
                comb = " "
            i += 1
        elif c in ">+~":
            comb = c
            i += 1
        elif c == "|" and selector.startswith("||", i):
            comb = " "
            i += 2
        else:
            comp, j = _parse_compound(selector, i)
            if comp is None:
                ok = False
                break
            parts.append((comb if parts else None, comp))
            comb = None
            i = j
    result = parts if (ok and parts) else None
    if len(_SELECTOR_CACHE) < 200000:
        _SELECTOR_CACHE[selector] = result
    return result


def _nth(arg):
    a = (arg or "").split(" of ")[0].strip().lower().replace(" ", "")
    if a == "odd":
        return 2, 1
    if a == "even":
        return 2, 0
    m = re.match(r"^([+-]?\d*)n([+-]\d+)?$", a)
    if m:
        k = m.group(1)
        return (1 if k in ("", "+") else -1 if k == "-" else int(k)), int(m.group(2) or 0)
    try:
        return 0, int(a)
    except ValueError:
        return None


def _nth_ok(index, ab):
    if ab is None:
        return True
    a, b = ab
    if a == 0:
        return index == b
    q = (index - b) / float(a)
    return q >= 0 and q == int(q)


def _siblings(el, same_type):
    p = el.parent
    if p is None:
        return [el]
    sibs = p.elements()
    return [s for s in sibs if s.tag == el.tag] if same_type else sibs


def _attr_ok(el, name, op, value, flag):
    have = el.attrs.get(name)
    if have is None:
        return False
    if op is None:
        return True
    if value is None:
        return False
    if flag == "i":
        have, value = have.lower(), value.lower()
    if op == "=":
        return have == value
    if op == "~=":
        return value in have.split()
    if op == "|=":
        return have == value or have.startswith(value + "-")
    if op == "^=":
        return bool(value) and have.startswith(value)
    if op == "$=":
        return bool(value) and have.endswith(value)
    if op == "*=":
        return bool(value) and value in have
    return False


def _pseudo_ok(el, name, arg):
    if name in STATE:
        return True
    if name in NEVER:
        return False
    if name == "root":
        return el.tag == "html"
    if name == "empty":
        return not el.children
    if name in ("first-child", "last-child", "only-child", "first-of-type", "last-of-type", "only-of-type"):
        sibs = _siblings(el, name.endswith("of-type"))
        if name.startswith("first"):
            return bool(sibs) and sibs[0] is el
        if name.startswith("last"):
            return bool(sibs) and sibs[-1] is el
        return len(sibs) == 1
    if name in ("nth-child", "nth-of-type", "nth-last-child", "nth-last-of-type"):
        sibs = _siblings(el, name.endswith("of-type"))
        try:
            at = sibs.index(el)
        except ValueError:
            return True
        index = (len(sibs) - at) if "last" in name else (at + 1)
        return _nth_ok(index, _nth(arg))
    if name in ("is", "where", "matches", "-webkit-any", "-moz-any"):
        return any(matches(el, s) for s in split_commas(arg or ""))
    if name == "not":
        return not any(matches(el, s) for s in split_commas(arg or ""))
    return True  # unknown: could apply


def _compound_ok(el, comp):
    if comp.tag and comp.tag != "*" and comp.tag != el.tag:
        return False
    if comp.id and el.attrs.get("id") != comp.id:
        return False
    if comp.classes:
        have = el.classes
        for c in comp.classes:
            if c not in have:
                return False
    for name, op, value, flag in comp.attrs:
        if not _attr_ok(el, name, op, value, flag):
            return False
    for name, arg in comp.pseudos:
        if not _pseudo_ok(el, name, arg):
            return False
    return True


def _match_from(el, parts, k):
    comb, comp = parts[k]
    if not _compound_ok(el, comp):
        return False
    if k == 0:
        return True
    if comb == ">":
        p = el.parent
        return p is not None and p.tag != "#document" and _match_from(p, parts, k - 1)
    if comb == "+":
        p = el.parent
        if p is None:
            return False
        sibs = p.elements()
        at = sibs.index(el)
        return at > 0 and _match_from(sibs[at - 1], parts, k - 1)
    if comb == "~":
        p = el.parent
        if p is None:
            return False
        sibs = p.elements()
        at = sibs.index(el)
        return any(_match_from(s, parts, k - 1) for s in sibs[:at])
    p = el.parent
    while p is not None and p.tag != "#document":
        if _match_from(p, parts, k - 1):
            return True
        p = p.parent
    return False


def matches(el, selector):
    """Does this element match this complex selector? State pseudo-classes count as matching."""
    parts = parse_selector(selector) if not isinstance(selector, list) else selector
    if not parts:
        return False
    return _match_from(el, parts, len(parts) - 1)


def specificity(parts):
    a = b = c = 0
    for comb, comp in parts or ():
        if comp.id:
            a += 1
        b += len(comp.classes) + len(comp.attrs)
        if comp.tag and comp.tag != "*":
            c += 1
        if comp.element:
            c += 1
        for name, arg in comp.pseudos:
            if name == "where":
                continue
            if name in ("is", "not", "matches", "has"):
                best = (0, 0, 0)
                for s in split_commas(arg or ""):
                    best = max(best, specificity(parse_selector(s)))
                a, b, c = a + best[0], b + best[1], c + best[2]
            else:
                b += 1
    return a, b, c


# ---------- media queries ----------

_LEN = re.compile(r"^(-?\d*\.?\d+)(px|em|rem|pt)?$")


def _px(value):
    m = _LEN.match(value.strip().lower())
    if not m:
        return None
    n = float(m.group(1))
    unit = m.group(2) or "px"
    return n * (16.0 if unit in ("em", "rem") else 1.3333 if unit == "pt" else 1.0)


def _feature_ok(text, width, height):
    f = text.strip().lower()
    m = re.match(r"^(min-|max-)?(width|height)\s*:\s*(.+)$", f)
    if m:
        v, have = _px(m.group(3)), (width if m.group(2) == "width" else height)
        if v is None:
            return True
        return have >= v if m.group(1) == "min-" else have <= v if m.group(1) == "max-" else abs(have - v) < 0.5
    m = re.match(r"^(.+?)\s*(<=|>=|<|>)\s*(width|height)\s*(?:(<=|>=|<|>)\s*(.+))?$", f)
    if m:
        have = width if m.group(3) == "width" else height
        left = _px(m.group(1))
        ok = True
        if left is not None:
            ok = {"<=": left <= have, "<": left < have, ">=": left >= have, ">": left > have}[m.group(2)]
        if ok and m.group(4):
            right = _px(m.group(5))
            if right is not None:
                ok = {"<=": have <= right, "<": have < right, ">=": have >= right, ">": have > right}[m.group(4)]
        return ok
    m = re.match(r"^(width|height)\s*(<=|>=|<|>|=)\s*(.+)$", f)
    if m:
        have, v = (width if m.group(1) == "width" else height), _px(m.group(3))
        if v is None:
            return True
        return {"<=": have <= v, "<": have < v, ">=": have >= v, ">": have > v, "=": abs(have - v) < 0.5}[m.group(2)]
    if f.startswith("orientation"):
        return ("landscape" in f) == (width >= height)
    if f.startswith("prefers-color-scheme"):
        return "dark" not in f
    if f.startswith("prefers-reduced-motion"):
        return "reduce" not in f
    if f.startswith(("prefers-contrast", "forced-colors", "inverted-colors", "prefers-reduced-transparency")):
        return "no-preference" in f or f.endswith(("none", "false"))
    if f.startswith(("min-resolution", "-webkit-min-device-pixel-ratio", "min-device-pixel-ratio")):
        return False
    if f.startswith("hover") or f.startswith("any-hover"):
        return "none" not in f
    if f.startswith("pointer") or f.startswith("any-pointer"):
        return "coarse" not in f and "none" not in f
    return True


_GROUP = re.compile(r"\(((?:[^()]|\([^()]*\))*)\)")
_MEDIA_TYPES_NOT_SCREEN = ("print", "speech", "aural", "braille", "tty", "tv", "projection", "handheld", "embossed")


def _group_ok(inner, width, height):
    """One parenthesised condition: a feature, or `not`, `or`, `and` over nested ones."""
    inner = inner.strip()
    nested = _GROUP.findall(inner)
    if nested:
        words = re.findall(r"[a-z-]+", _GROUP.sub(" ", inner))
        results = [_group_ok(n, width, height) for n in nested]
        if "not" in words and len(results) == 1:
            return not results[0]
        if "or" in words:
            return any(results)
        return all(results)
    return _feature_ok(inner, width, height)


def media_applies(prelude, width, height=900):
    """Would this @media prelude apply on a screen this wide? Unknown features count as applying.
    Minified preludes such as `(min-width:768px)and (max-width:1023px)` are read the same as spaced ones."""
    prelude = (prelude or "").strip().lower()
    if not prelude:
        return True
    for query in split_commas(prelude):
        q = query.strip()
        negate = False
        if q.startswith("not ") or q.startswith("not("):
            negate, q = True, q[3:].strip()
        if q.startswith("only "):
            q = q[5:].strip()
        groups = _GROUP.findall(q)
        words = re.findall(r"[a-z-]+", _GROUP.sub(" ", q))
        ok = not any(w in _MEDIA_TYPES_NOT_SCREEN for w in words)
        results = [_group_ok(g, width, height) for g in groups]
        if results:
            ok = ok and (any(results) if "or" in words else all(results))
        if ok != negate:
            return True
    return False


def chain_applies(chain, width, height=900):
    """Do all the enclosing conditions hold at this width? @supports, @layer and @scope always count as holding."""
    for at in chain:
        if at.name == "media" and not media_applies(at.prelude, width, height):
            return False
        if at.name == "container":
            m = re.search(r"\(.*\)", at.prelude or "")
            if m and not media_applies(m.group(0), width, height):
                return False
    return True


# ---------- which rules apply to which elements ----------

# States an element is not in while it just sits on the page.
NOT_AT_REST = frozenset((
    "hover", "focus", "active", "visited", "focus-visible", "focus-within", "target", "checked", "disabled",
    "invalid", "placeholder-shown", "open", "popover-open", "fullscreen", "user-invalid", "indeterminate",
    "playing", "paused", "modal", "target-within", "autofill", "current", "past", "future",
))


def at_rest(parts):
    """Is this the element as it sits on the page: no :hover-like state anywhere, no pseudo-element at the end?"""
    if parts[-1][1].element:
        return False
    for comb, comp in parts:
        for name, arg in comp.pseudos:
            if name in NOT_AT_REST:
                return False
    return True


class Entry(object):
    """One complex selector of one rule, ready to match."""
    __slots__ = ("order", "selector", "parts", "spec", "rule", "chain", "sheet")

    def __init__(self, order, selector, parts, rule, chain, sheet):
        self.order, self.selector, self.parts, self.rule, self.chain, self.sheet = order, selector, parts, rule, chain, sheet
        self.spec = specificity(parts)


class StyleIndex(object):
    """All style rules of a page, indexed by the last compound of each selector, as browsers do it."""

    def __init__(self, sheets):
        """sheets: a list of parsed stylesheets (each a list of items), in document order."""
        self.sheets = sheets
        self.entries = []
        self.by_key = {}
        order = 0
        for number, items in enumerate(sheets):
            for selector, rule, chain in walk_rules(items):
                for one in split_commas(selector):
                    parts = parse_selector(one)
                    if not parts:
                        continue
                    order += 1
                    entry = Entry(order, one, parts, rule, chain, number)
                    self.entries.append(entry)
                    self.by_key.setdefault(parts[-1][1].key(), []).append(entry)

    def candidates(self, el):
        out = []
        ident = el.attrs.get("id")
        if ident:
            out.extend(self.by_key.get("#" + ident, ()))
        for c in el.classes:
            out.extend(self.by_key.get("." + c, ()))
        out.extend(self.by_key.get(el.tag, ()))
        out.extend(self.by_key.get("*", ()))
        return out

    def matched(self, el, width=None):
        """The entries that apply to this element, in cascade order (weakest first).
        With a width, rules inside @media that would not apply at that width are left out."""
        seen, out = set(), []
        for entry in self.candidates(el):
            if id(entry) in seen:
                continue
            seen.add(id(entry))
            if width is not None and not chain_applies(entry.chain, width):
                continue
            if _match_from(el, entry.parts, len(entry.parts) - 1):
                out.append(entry)
        out.sort(key=lambda e: (e.spec, e.order))
        return out

    def effective(self, el, width=1440, props=None):
        """{property: value} as authored for this element at this width: the cascade without inheritance.
        The element's own style="" wins. `props` narrows the answer to those properties."""
        normal, important = {}, {}
        for entry in self.matched(el, width):
            if not at_rest(entry.parts):
                continue  # a state or a pseudo-element: not the element at rest
            for d in entry.rule.decls:
                if props is not None and d.prop not in props:
                    continue
                (important if d.important else normal)[d.prop] = d.value
        inline = el.attrs.get("style")
        if inline:
            for d in parse_declarations(inline):
                if props is None or d.prop in props:
                    (important if d.important else normal)[d.prop] = d.value
        normal.update(important)
        return normal
