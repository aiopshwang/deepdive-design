# -*- coding: utf-8 -*-
"""A small DOM: enough of an HTML tree to match selectors against, outline a page and cut a part out of it.

Built on html.parser. It closes the tags HTML lets authors leave open (p, li, td …), and it keeps going on
broken markup. Standard library only. Python 3.9+.
"""
import html
import re
from html.parser import HTMLParser

VOID = frozenset(("area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"))
CLOSES_P = frozenset((
    "address", "article", "aside", "blockquote", "details", "div", "dl", "fieldset", "figcaption", "figure", "footer",
    "form", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hgroup", "hr", "main", "menu", "nav", "ol", "p", "pre",
    "section", "table", "ul",
))
# An open tag on the left is closed by a new tag on the right, unless one of the boundary tags sits in between.
IMPLIED = {
    "li": (("li",), ("ul", "ol", "menu")),
    "dt": (("dt", "dd"), ("dl",)),
    "dd": (("dt", "dd"), ("dl",)),
    "tr": (("tr", "td", "th"), ("table",)),
    "td": (("td", "th"), ("tr", "table")),
    "th": (("td", "th"), ("tr", "table")),
    "thead": (("thead", "tbody", "tfoot", "tr", "td", "th"), ("table",)),
    "tbody": (("thead", "tbody", "tfoot", "tr", "td", "th"), ("table",)),
    "tfoot": (("thead", "tbody", "tfoot", "tr", "td", "th"), ("table",)),
    "option": (("option",), ("select", "datalist", "optgroup")),
    "optgroup": (("option", "optgroup"), ("select",)),
}
FOREIGN = ("svg", "math")
BLOCKS = frozenset((
    "address", "article", "aside", "blockquote", "br", "dd", "details", "dialog", "div", "dl", "dt", "fieldset", "figcaption",
    "figure", "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hgroup", "hr", "li", "main", "nav", "ol", "p",
    "pre", "section", "summary", "table", "tbody", "td", "tfoot", "th", "thead", "tr", "ul", "img", "option", "button",
))
_BREAK = object()
HEADINGS = ("h1", "h2", "h3", "h4", "h5", "h6")
_SPACES = re.compile(r"\s+")


class Text(object):
    __slots__ = ("text", "parent")

    def __init__(self, text, parent=None):
        self.text, self.parent = text, parent


class Node(object):
    __slots__ = ("tag", "attrs", "children", "parent", "index", "_classes", "_elements")

    def __init__(self, tag, attrs=None, parent=None):
        self.tag, self.attrs, self.parent = tag, attrs or {}, parent
        self.children, self.index, self._classes, self._elements = [], 0, None, None

    @property
    def classes(self):
        if self._classes is None:
            self._classes = frozenset((self.attrs.get("class") or "").split())
        return self._classes

    def elements(self):
        """The element children (no text)."""
        if self._elements is None:
            self._elements = [c for c in self.children if isinstance(c, Node)]
        return self._elements

    def walk(self):
        """This element and every element under it, in document order."""
        stack = [self]
        while stack:
            node = stack.pop()
            if node.tag != "#document":
                yield node
            stack.extend(reversed(node.elements()))

    def get(self, name, default=None):
        return self.attrs.get(name, default)

    def text(self, limit=None):
        """The text under this element as a reader sees it: inline pieces run together as written, blocks are
        separated by a space, whitespace collapsed. Scripts and styles are not text."""
        out, size = [], 0
        stack = [self]
        while stack:
            node = stack.pop()
            if node is _BREAK:
                out.append(" ")
                continue
            if isinstance(node, Text):
                out.append(node.text)
                size += len(node.text)
                if limit and size > limit * 3:
                    break
            elif node.tag not in ("script", "style", "noscript", "template"):
                block = node.tag in BLOCKS
                if block:
                    stack.append(_BREAK)
                stack.extend(reversed(node.children))
                if block:
                    out.append(" ")
        text = _SPACES.sub(" ", "".join(out)).strip()
        return text[:limit] if limit else text

    def find(self, *tags):
        for node in self.walk():
            if node.tag in tags and node is not self:
                return node
        return None

    def find_all(self, *tags):
        return [node for node in self.walk() if node.tag in tags and node is not self]

    def ancestors(self):
        p = self.parent
        while p is not None and p.tag != "#document":
            yield p
            p = p.parent

    def label(self, max_classes=4):
        """tag#id.class.class — how a person would point at this element."""
        out = self.tag
        if self.attrs.get("id"):
            out += "#" + self.attrs["id"]
        names = (self.attrs.get("class") or "").split()
        for name in names[:max_classes]:
            out += "." + name
        if len(names) > max_classes:
            out += "(+%d)" % (len(names) - max_classes)
        return out

    def heading(self, limit=60):
        """The first heading under this element, or the element's own text if it is one."""
        if self.tag in HEADINGS:
            return self.text(limit)
        h = self.find(*HEADINGS)
        return h.text(limit) if h is not None else ""


class _Builder(HTMLParser):
    def __init__(self):
        HTMLParser.__init__(self, convert_charrefs=True)
        self.root = Node("#document")
        self.stack = [self.root]

    def _in_foreign(self):
        return any(n.tag in FOREIGN for n in self.stack)

    def _close_implied(self, tag):
        if tag in CLOSES_P:
            for i in range(len(self.stack) - 1, 0, -1):
                t = self.stack[i].tag
                if t == "p":
                    del self.stack[i:]
                    break
                if t in CLOSES_P or t in ("td", "th", "li", "button", "body", "html") or t in FOREIGN:
                    break
        rule = IMPLIED.get(tag)
        if rule:
            closes, boundaries = rule
            for i in range(len(self.stack) - 1, 0, -1):
                t = self.stack[i].tag
                if t in boundaries:
                    break
                if t in closes:
                    del self.stack[i:]
                    break

    def _open(self, tag, attrs, push):
        if not self._in_foreign():
            self._close_implied(tag)
        d = {}
        for k, v in attrs:
            if k not in d:
                d[k] = "" if v is None else v
        parent = self.stack[-1]
        node = Node(tag, d, parent)
        parent.children.append(node)
        if push:
            self.stack.append(node)

    def handle_starttag(self, tag, attrs):
        self._open(tag, attrs, tag not in VOID)

    def handle_startendtag(self, tag, attrs):
        # <path/> closes itself inside svg and math; <div/> in HTML is just an opening tag.
        self._open(tag, attrs, tag not in VOID and not self._in_foreign())

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        if not data:
            return
        parent = self.stack[-1]
        if parent.children and isinstance(parent.children[-1], Text):
            parent.children[-1].text += data
        else:
            parent.children.append(Text(data, parent))


def parse(text):
    """Parse HTML into a tree. Returns the document node. Elements get `index` 1, 2, 3 … in document order."""
    builder = _Builder()
    try:
        builder.feed(text)
        builder.close()
    except Exception:  # broken markup: keep what was read
        pass
    for number, node in enumerate(builder.root.walk(), 1):
        node.index = number
    return builder.root


def by_index(root, index):
    for node in root.walk():
        if node.index == index:
            return node
    return None


def select(root, selector):
    """Every element under root that matches the selector list, in document order."""
    from . import css
    parts = [css.parse_selector(s) for s in css.split_commas(selector)]
    parts = [p for p in parts if p]
    return [node for node in root.walk() if any(css.matches(node, p) for p in parts)]


_DATA_URI = re.compile(r"^(data:[^;,]{0,40}[;,])")


def _attr_text(name, value, max_attr):
    if max_attr and len(value) > max_attr:
        m = _DATA_URI.match(value)
        if m:
            value = m.group(1) + "…"
        elif name in ("srcset", "sizes", "style", "class", "d", "points", "href", "src", "content"):
            pass  # these are the design: keep them whole
        else:
            value = value[:max_attr] + "…"
    return html.escape(value, quote=True)


def _open_tag(node, max_attr):
    parts = [node.tag]
    for k, v in node.attrs.items():
        parts.append(k if v == "" and k not in ("class", "alt", "value") else '%s="%s"' % (k, _attr_text(k, v, max_attr)))
    return "<" + " ".join(parts) + ">"


def serialize(node, indent=0, drop=("script", "noscript", "template", "style"), max_attr=600):
    """Write a subtree back as indented HTML. Elements whose content mixes text and tags stay on one line,
    so no whitespace appears where the page had none."""
    out = []
    _write(node, indent, drop, max_attr, out)
    return "\n".join(out) + "\n"


def _inline(node, drop, max_attr):
    if isinstance(node, Text):
        return html.escape(_SPACES.sub(" ", node.text), quote=False)
    if node.tag in drop:
        return ""
    if node.tag in VOID:
        return _open_tag(node, max_attr)
    return _open_tag(node, max_attr) + "".join(_inline(c, drop, max_attr) for c in node.children) + "</%s>" % node.tag


def _write(node, indent, drop, max_attr, out):
    pad = "  " * indent
    if isinstance(node, Text):
        t = _SPACES.sub(" ", node.text).strip()
        if t:
            out.append(pad + html.escape(t, quote=False))
        return
    if node.tag == "#document":
        for c in node.children:
            _write(c, indent, drop, max_attr, out)
        return
    if node.tag in drop:
        return
    if node.tag in VOID:
        out.append(pad + _open_tag(node, max_attr))
        return
    has_text = any(isinstance(c, Text) and c.text.strip() for c in node.children)
    kids = [c for c in node.children if isinstance(c, Node) and c.tag not in drop]
    if not node.children or (not has_text and not kids):
        out.append("%s%s</%s>" % (pad, _open_tag(node, max_attr), node.tag))
    elif has_text:
        line = _inline(node, drop, max_attr)
        if len(line) <= 4000 or node.tag in ("p", "span", "a", "li", "button", "label", "em", "strong", "small") + HEADINGS:
            out.append(pad + line.strip())
        else:  # a long block that happens to carry loose text: indent it anyway
            out.append(pad + _open_tag(node, max_attr))
            for c in node.children:
                _write(c, indent + 1, drop, max_attr, out)
            out.append("%s</%s>" % (pad, node.tag))
    else:
        out.append(pad + _open_tag(node, max_attr))
        for c in kids:
            _write(c, indent + 1, drop, max_attr, out)
        out.append("%s</%s>" % (pad, node.tag))


def skeleton(node, depth=6, drop=("script", "noscript", "template", "style", "svg", "br", "wbr")):
    """The shape of a subtree as a flat list of tokens: an element's tag when it opens, ')' when it closes.
    Classes and text are left out, so two parts built the same way read the same whatever they are called."""
    out = []

    def go(n, level):
        if n.tag in drop:
            return
        out.append(n.tag)
        if level < depth:
            for c in n.elements():
                go(c, level + 1)
        out.append(")")

    if node.tag == "#document":
        for c in node.elements():
            go(c, 1)
    else:
        go(node, 1)
    return out
