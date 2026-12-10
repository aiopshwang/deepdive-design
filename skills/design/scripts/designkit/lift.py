# -*- coding: utf-8 -*-
"""Lift a part out of a captured reference: the markup of one section or component, and exactly the CSS
that styles it — its rules in cascade order inside their @media blocks, the custom properties those rules
use, what the part inherits from its ancestors, and the @font-face and @keyframes it needs.

The point is to take the layout and the component as code, not to copy values off a picture.
Standard library only. Python 3.9+.
"""
import html
import os
import re

from . import css, cssval, dom

INHERITED = frozenset((
    "color", "font", "font-family", "font-size", "font-weight", "font-style", "font-variant", "font-variant-numeric",
    "font-variant-ligatures", "font-feature-settings", "font-variation-settings", "font-stretch", "font-kerning",
    "font-optical-sizing", "font-synthesis", "line-height", "letter-spacing", "word-spacing", "text-align",
    "text-transform", "text-indent", "text-rendering", "text-shadow", "text-wrap", "white-space", "word-break",
    "overflow-wrap", "hyphens", "direction", "writing-mode", "list-style", "list-style-type", "list-style-position",
    "visibility", "quotes", "tab-size", "-webkit-font-smoothing", "-moz-osx-font-smoothing", "-webkit-text-size-adjust",
    "text-size-adjust", "color-scheme", "accent-color", "caret-color", "font-smooth",
))
CANVAS = frozenset(("background", "background-color", "background-image"))
_ANIMATION_WORDS = frozenset((
    "none", "infinite", "linear", "ease", "ease-in", "ease-out", "ease-in-out", "normal", "reverse", "alternate",
    "alternate-reverse", "forwards", "backwards", "both", "running", "paused", "step-start", "step-end",
))


class Lifted(object):
    """The result of a lift: the fragment, its CSS, and counts for the report."""

    def __init__(self):
        self.element = None
        self.html = self.css = self.preview = ""
        self.elements = self.rules = self.declarations = self.context_rules = 0
        self.variables, self.fonts, self.keyframes, self.media, self.images, self.notes = [], [], [], [], [], []


def find_target(ref, target, nth=1):
    """`@12` is the element with that index in the outline; anything else is a CSS selector (the nth match)."""
    target = target.strip()
    m = re.match(r"^@(\d+)$", target)
    if m:
        return dom.by_index(ref.root, int(m.group(1))), 1
    found = dom.select(ref.root, target)
    if not found:
        return None, 0
    return found[min(max(nth, 1), len(found)) - 1], len(found)


def slug(target):
    m = re.match(r"^@(\d+)$", target.strip())
    if m:
        return "part%s" % m.group(1)
    words = re.findall(r"[A-Za-z0-9가-힣]+", target)
    name = ("-".join(words)[:40].strip("-") or "part").lower()
    return "part-" + name if re.match(r"^[rc]\d+$", name) else name  # never a name that reads as a reference id


def _font_names(value):
    names = []
    for part in css.split_commas(value):
        bits = cssval.split_spaces(part)
        name = " ".join(bits).strip("\"' ")
        if name:
            names.append(name.lower())
    return names


def _emit(blocks):
    """blocks: [(chain of at-rules, selector text, [Decl])] in order → CSS text with the at-rules reopened as needed."""
    out, open_chain = [], ()
    for chain, selector, decls in blocks:
        common = 0
        while common < len(open_chain) and common < len(chain) and open_chain[common] is chain[common]:
            common += 1
        for level in range(len(open_chain) - 1, common - 1, -1):
            out.append("  " * level + "}")
        for level in range(common, len(chain)):
            at = chain[level]
            out.append("%s@%s%s {" % ("  " * level, at.name, (" " + at.prelude) if at.prelude else ""))
        open_chain = chain
        pad = "  " * len(chain)
        out.append("%s%s {" % (pad, selector))
        for d in decls:
            out.append("%s  %s: %s%s;" % (pad, d.prop, d.value, " !important" if d.important else ""))
        out.append(pad + "}")
    for level in range(len(open_chain) - 1, -1, -1):
        out.append("  " * level + "}")
    return "\n".join(out)


def _merge(entries, keep=None):
    """Entries in cascade order → blocks, the selectors of one rule joined again. `keep` filters declarations."""
    blocks, last_rule = [], None
    for entry in sorted(entries, key=lambda e: e.order):
        decls = entry.rule.decls if keep is None else [d for d in entry.rule.decls if keep(d)]
        if not decls:
            continue
        if blocks and last_rule is entry.rule and blocks[-1][0] is entry.chain:
            if entry.selector not in blocks[-1][1]:
                blocks[-1][1].append(entry.selector)
        else:
            blocks.append([entry.chain, [entry.selector], decls])
            last_rule = entry.rule
    return [(chain, ", ".join(selectors), decls) for chain, selectors, decls in blocks]


def lift(ref, target, nth=1):
    """Cut the target out of the reference. Returns a Lifted, or None when the target is not on the page."""
    element, count = find_target(ref, target, nth)
    if element is None:
        return None
    result = Lifted()
    result.element = element
    if count > 1:
        result.notes.append("선택자에 맞는 요소가 %d개다. %d번째를 뜯었다(다른 것은 --nth 로)" % (count, min(max(nth, 1), count)))
    index = ref.index
    nodes = list(element.walk())
    result.elements = len(nodes)

    own = {}
    for node in nodes:
        for entry in index.matched(node):
            own[id(entry)] = entry
    context = {}
    ancestors = list(element.ancestors())
    for anc in ancestors:
        for entry in index.matched(anc):
            if id(entry) not in own and css.at_rest(entry.parts):
                context[id(entry)] = entry

    # which custom properties does the part use? follow them through their own values
    needed, queue = set(), []

    def want(value):
        for name in cssval.var_names(value):
            if name not in needed:
                needed.add(name)
                queue.append(name)

    for entry in own.values():
        for d in entry.rule.decls:
            want(d.value)
    for node in nodes:
        if node.get("style"):
            want(node.get("style"))
    for entry in context.values():
        for d in entry.rule.decls:
            if d.prop in INHERITED:
                want(d.value)
    definitions = {}
    for entry in list(own.values()) + list(context.values()):
        for d in entry.rule.decls:
            if d.prop.startswith("--"):
                definitions.setdefault(d.prop, []).append(d.value)
    while queue:
        name = queue.pop()
        for value in definitions.get(name, ()):
            want(value)
    result.variables = sorted(n for n in needed if n in definitions)
    missing = sorted(n for n in needed if n not in definitions)
    if missing:
        result.notes.append("정의를 찾지 못한 변수 %d개: %s%s (스크립트가 넣거나, 이 쪽에 걸리지 않는 선택자에 있다)" % (
            len(missing), ", ".join(missing[:6]), " …" if len(missing) > 6 else ""))

    canvas_tags = ("html", "body")

    def keep_context(entry):
        last = entry.parts[-1][1]
        is_canvas = last.tag in canvas_tags or any(name == "root" for name, arg in last.pseudos)

        def keep(d):
            if d.prop.startswith("--"):
                return d.prop in needed
            return d.prop in INHERITED or (is_canvas and d.prop in CANVAS)
        return keep

    context_blocks = []
    for entry in sorted(context.values(), key=lambda e: e.order):
        context_blocks.extend(_merge([entry], keep_context(entry)))
    own_blocks = _merge(own.values())
    result.context_rules = len(context_blocks)
    result.rules = len(own_blocks)
    result.declarations = sum(len(b[2]) for b in own_blocks)

    medias = []
    for chain, selector, decls in own_blocks:
        for at in chain:
            text = "@%s %s" % (at.name, at.prelude)
            if at.name in ("media", "container") and text not in medias:
                medias.append(text)
    result.media = medias

    # fonts and keyframes the part needs
    families, animations = [], []
    for chain, selector, decls in own_blocks + context_blocks:
        for d in decls:
            for value in cssval.resolve(d.value, ref.variables, limit=2):
                if d.prop == "font-family" or (d.prop.startswith("--") and "font" in d.prop):
                    families.extend(_font_names(value))
                elif d.prop == "font":
                    families.extend(_font_names(value.split("/")[-1].split(" ", 1)[-1] if " " in value else value))
                elif d.prop in ("animation", "animation-name", "-webkit-animation", "-webkit-animation-name"):
                    for word in re.findall(r"[-\w]+", value):
                        if word.lower() not in _ANIMATION_WORDS and not re.match(r"^-?[\d.]", word):
                            animations.append(word)
    extra = []
    faces_seen = set()
    for at in css.at_rules(ref.items, ("font-face",)):
        family = dict((d.prop, d.value) for d in at.decls).get("font-family", "").strip("\"' ").lower()
        if family and family in families:
            extra.append(at)
            faces_seen.add(family)
    result.fonts = sorted(faces_seen)
    frames_seen = []
    for at in css.at_rules(ref.items, css.KEYFRAMES):
        if at.prelude in animations and at.prelude not in frames_seen:
            extra.append(at)
            frames_seen.append(at.prelude)
    result.keyframes = frames_seen
    for at in css.at_rules(ref.items, ("property",)):
        if at.prelude in needed:
            extra.append(at)

    head = [
        "/* %s 에서 뜯은 부분: %s" % (ref.id, element.label()),
        "   주소: %s" % ref.url,
        "   요소 %d · 규칙 %d · 선언 %d. 이 파일의 선언은 모두 참고처의 코드에 적힌 그대로다. */" % (result.elements, result.rules, result.declarations),
    ]
    sections = ["\n".join(head)]
    if context_blocks:
        sections.append("/* --- 물려받는 것: 조상(%s)이 주는 글꼴 · 색 · 변수 --- */\n%s" % (
            " > ".join(a.label(1) for a in reversed(ancestors[:6])), _emit(context_blocks)))
    if extra:
        sections.append("/* --- 글꼴 · 움직임 정의 --- */\n" + css.dump(extra).rstrip())
    sections.append("/* --- 이 부분의 규칙 (캐스케이드 순서) --- */\n" + _emit(own_blocks))
    result.css = "\n\n".join(sections) + "\n"
    result.html = dom.serialize(element)

    for node in nodes:
        for attr in ("src", "data-src", "poster"):
            v = node.get(attr)
            if v and not v.startswith("data:") and v not in result.images:
                result.images.append(v)
    styled = sum(1 for node in nodes if node.get("style"))
    if styled:
        result.notes.append("style 속성이 든 요소 %d개: 그 값은 조각의 HTML 에 그대로 있다" % styled)
    for tag, label in (("canvas", "canvas"), ("video", "video"), ("iframe", "iframe")):
        n = sum(1 for node in nodes if node.tag == tag)
        if n:
            result.notes.append("%s %d개: 그 안의 그림은 코드로 오지 않는다" % (label, n))

    # a page of its own to look at the part: the same chain of ancestors, empty, around the fragment
    opening, closing = [], []
    for anc in reversed(ancestors):
        if anc.tag in ("html", "body"):
            continue
        opening.append(dom._open_tag(anc, 300))
        closing.append("</%s>" % anc.tag)
    html_el = ref.root.find("html")
    body_el = ref.root.find("body")
    html_attrs = dom._open_tag(html_el, 300) if html_el is not None else "<html>"
    body_attrs = dom._open_tag(body_el, 300) if body_el is not None else "<body>"
    result.preview = "\n".join([
        "<!doctype html>", html_attrs, "<head>", '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>%s — %s</title>" % (html.escape(ref.id), html.escape(element.label())),
        '<base href="%s">' % html.escape(ref.url, quote=True),
        "<style>\n%s</style>" % result.css, "</head>", body_attrs,
        "".join(opening), result.html.rstrip(), "".join(reversed(closing)), "</body>", "</html>", "",
    ])
    return result


def save(ref, name, result):
    folder = os.path.join(ref.folder, "lift")
    os.makedirs(folder, exist_ok=True)
    paths = {}
    for ext, text in (("html", result.html), ("css", result.css), ("preview.html", result.preview)):
        path = os.path.join(folder, "%s.%s" % (name, ext))
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        paths[ext] = path
    return paths
