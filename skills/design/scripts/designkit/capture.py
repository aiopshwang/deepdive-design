# -*- coding: utf-8 -*-
"""Capture a reference page: its HTML as received, every stylesheet it loads (linked, inline, imported),
optionally its scripts, and a list of the images and fonts it points at.

What lands on disk (one folder per reference):

    page.html      the page as received
    css/NN-*.css   each stylesheet as received, numbered in cascade order
    all.css        all of them in cascade order, one declaration per line (this is what gets read and quoted)
    js/NN-*.js     scripts, only with with_js
    assets.tsv     kind · url · where it was found
    meta.json      address, time, counts, what could not be fetched

Standard library only. Python 3.9+.
"""
import datetime
import json
import os
import re
import urllib.parse

from . import css, dom, net

MAX_SHEETS = 60
MAX_SCRIPTS = 40
IMPORT_DEPTH = 4
_URL_IN_CSS = re.compile(r"url\(\s*(\"[^\"]*\"|'[^']*'|[^)\s]+)\s*\)", re.I)
_IMPORT = re.compile(r"^(?:url\(\s*)?[\"']?([^\"')\s]+)[\"']?\s*\)?\s*(.*)$", re.S)
_FONT_EXT = (".woff2", ".woff", ".ttf", ".otf", ".eot")
_IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif", ".svg", ".ico")
SHEET_HEAD = re.compile(r"^===== \[(\d+)\] (.*?) =====$")

HINTS = (
    ("Tailwind CSS", re.compile(r"--tw-[a-z-]+\s*:|\.(?:sm|md|lg|xl|2xl)\\:[a-z]")),
    ("Bootstrap", re.compile(r"--bs-[a-z-]+\s*:")),
    ("Framer", re.compile(r"\.framer-[A-Za-z0-9]+|data-framer-", re.I)),
    ("Webflow", re.compile(r"data-wf-(?:site|page)|\.w-layout-|w-webflow", re.I)),
    ("Next.js", re.compile(r"/_next/static/|__NEXT_DATA__|self\.__next_f")),
    ("Nuxt", re.compile(r"/_nuxt/|__NUXT__")),
    ("Astro", re.compile(r"astro-island|data-astro-")),
    ("Gatsby", re.compile(r"___gatsby")),
    ("WordPress", re.compile(r"/wp-content/|/wp-includes/")),
    ("Shopify", re.compile(r"cdn\.shopify\.com")),
    ("Squarespace", re.compile(r"squarespace(?:-cdn)?\.com|sqs-block")),
    ("Wix", re.compile(r"wixstatic\.com|wix-")),
    ("styled-components", re.compile(r"data-styled(?:-version)?=")),
    ("Emotion", re.compile(r"data-emotion=")),
    ("CSS Modules", re.compile(r"class=\"[^\"]*\b[A-Za-z]+_[A-Za-z]+__[A-Za-z0-9_-]{5}\b")),
)


def _own_text(node):
    return "".join(c.text for c in node.children if isinstance(c, dom.Text))


def _hidden(node):
    return any(a.tag in ("noscript", "template") for a in node.ancestors())


def _kind_of(url):
    path = urllib.parse.urlsplit(url).path.lower()
    if path.endswith(_FONT_EXT):
        return "font"
    if path.endswith(_IMAGE_EXT):
        return "image"
    return "file"


def best_from_srcset(srcset):
    """The largest candidate in a srcset (by its w or x descriptor), or the last one listed."""
    best, best_size = None, -1.0
    for part in (srcset or "").split(","):
        bits = part.strip().split()
        if not bits:
            continue
        size = 0.0
        if len(bits) > 1:
            m = re.match(r"^([\d.]+)([wx])$", bits[-1])
            if m:
                size = float(m.group(1)) * (1000.0 if m.group(2) == "x" else 1.0)
        if size >= best_size:
            best, best_size = bits[0], size
    return best


def import_target(prelude):
    """The address and the media of an @import prelude: `url("a.css") screen` → ("a.css", "screen")."""
    m = _IMPORT.match(prelude.strip())
    if not m:
        return None, ""
    rest = re.sub(r"\b(layer(\([^)]*\))?|supports\([^)]*\))", "", m.group(2)).strip()
    return m.group(1), rest


def capture(url, folder, html_file=None, with_js=False, log=None):
    """Capture `url` into `folder`. With html_file, that file is used as the page (a DOM saved from a browser)
    and only the stylesheets are fetched. Returns the meta dict. Raises net.FetchError if the page cannot be had."""
    say = log or (lambda *a: None)
    os.makedirs(os.path.join(folder, "css"), exist_ok=True)
    warnings = []
    if html_file:
        with open(html_file, "rb") as f:
            data = f.read()
        final, ctype = url, "text/html"
    else:
        page = net.fetch(url)
        data, final, ctype = page.data, page.final, page.ctype
    with open(os.path.join(folder, "page.html"), "wb") as f:
        f.write(data)
    text = net.decode(data, ctype)
    root = dom.parse(text)
    base = final
    base_el = root.find("base")
    if base_el is not None and base_el.get("href"):
        base = urllib.parse.urljoin(final, base_el.get("href"))

    sheets, seen, assets = [], set(), []

    def note_urls(sheet_text, sheet_url, where):
        for m in _URL_IN_CSS.finditer(sheet_text):
            raw = m.group(1).strip("\"'")
            full = net.absolutize(sheet_url, raw)
            if full:
                assets.append((_kind_of(full), full, where))

    def add(label, sheet_text, media, via, sheet_url):
        number = len(sheets) + 1
        name = "%02d-%s" % (number, net.safe_name(sheet_url, "inline") if sheet_url else "inline")
        if not name.endswith(".css"):
            name += ".css"
        with open(os.path.join(folder, "css", name), "w", encoding="utf-8") as f:
            f.write(sheet_text)
        sheets.append({"n": number, "label": label, "file": "css/" + name, "chars": len(sheet_text), "media": media or "", "via": via or ""})
        note_urls(sheet_text, sheet_url or base, "css/" + name)

    def imports_of(sheet_text, sheet_url, media, depth):
        if "@import" not in sheet_text:
            return
        for item in css.parse(sheet_text):
            if isinstance(item, css.AtRule) and item.name == "import" and not item.block:
                target, import_media = import_target(item.prelude)
                full = net.absolutize(sheet_url, target) if target else None
                if full:
                    pull(full, import_media or media, sheet_url, depth + 1)
            elif isinstance(item, (css.Rule,)):
                break  # imports only count before the first rule

    def pull(sheet_url, media, via, depth=0):
        key = net.url_key(sheet_url)
        if key in seen:
            return
        seen.add(key)
        if len(sheets) >= MAX_SHEETS:
            warnings.append("more than %d stylesheets: the rest were not fetched (%s)" % (MAX_SHEETS, sheet_url))
            return
        try:
            got = net.fetch(sheet_url, accept="text/css,*/*;q=0.1", referer=final)
            sheet_text = got.text()
        except net.FetchError as e:
            warnings.append("stylesheet not fetched (%s): %s" % (e, sheet_url))
            say("   ! %s — %s" % (e, sheet_url))
            return
        if sheet_text.lstrip()[:15].lower().startswith(("<!doctype", "<html")):
            warnings.append("stylesheet address returned a web page, not CSS: %s" % sheet_url)
            return
        if depth < IMPORT_DEPTH:
            imports_of(sheet_text, got.final, media, depth)
        add(sheet_url, sheet_text, media, via, got.final)

    scripts, inline_scripts, inline_number = [], 0, 0
    for node in root.walk():
        if _hidden(node):
            continue
        if node.tag == "link":
            rel = (node.get("rel") or "").lower().split()
            href = net.absolutize(base, node.get("href"))
            if not href:
                continue
            if "stylesheet" in rel and "alternate" not in rel and node.get("disabled") is None:
                media = node.get("media") or ""
                if node.get("onload") and media.lower() in ("print", "none"):
                    media = ""  # the load-then-switch trick for non-blocking CSS
                pull(href, media, "")
            elif "preload" in rel and (node.get("as") or "").lower() == "style":
                pull(href, "", "preload")
            elif "icon" in rel or "apple-touch-icon" in rel:
                assets.append(("icon", href, "link"))
            elif "preload" in rel and (node.get("as") or "").lower() == "font":
                assets.append(("font", href, "link preload"))
        elif node.tag == "style":
            sheet_text = _own_text(node)
            if not sheet_text.strip():
                continue
            inline_number += 1
            imports_of(sheet_text, base, node.get("media") or "", 0)
            add("inline <style> #%d" % inline_number, sheet_text, node.get("media") or "", "", None)
        elif node.tag == "script":
            src = net.absolutize(base, node.get("src"))
            if src:
                scripts.append({"src": src})
            elif _own_text(node).strip():
                inline_scripts += 1
        elif node.tag == "img":
            for attr in ("src", "data-src", "data-lazy-src", "data-original"):
                full = net.absolutize(base, node.get(attr))
                if full:
                    assets.append(("image", full, "img"))
            best = best_from_srcset(node.get("srcset") or node.get("data-srcset"))
            full = net.absolutize(base, best)
            if full:
                assets.append(("image", full, "img srcset"))
        elif node.tag == "source":
            full = net.absolutize(base, best_from_srcset(node.get("srcset")) or node.get("src"))
            if full:
                assets.append((_kind_of(full) if _kind_of(full) != "file" else "media", full, "source"))
        elif node.tag == "video":
            for attr in ("poster", "src"):
                full = net.absolutize(base, node.get(attr))
                if full:
                    assets.append(("image" if attr == "poster" else "media", full, "video " + attr))
        elif node.tag == "meta" and (node.get("property") or node.get("name") or "").lower() in ("og:image", "twitter:image"):
            full = net.absolutize(base, node.get("content"))
            if full:
                assets.append(("image", full, "og:image"))

    if with_js:
        os.makedirs(os.path.join(folder, "js"), exist_ok=True)
        for number, script in enumerate(scripts[:MAX_SCRIPTS], 1):
            try:
                got = net.fetch(script["src"], accept="*/*", referer=final, max_bytes=3 * 1024 * 1024)
                name = "js/%02d-%s" % (number, net.safe_name(script["src"], "script"))
                with open(os.path.join(folder, name), "wb") as f:
                    f.write(got.data)
                script["file"], script["bytes"] = name, len(got.data)
            except net.FetchError as e:
                script["error"] = str(e)

    parts, rules, decls = [], 0, 0
    for sheet in sheets:
        with open(os.path.join(folder, sheet["file"]), encoding="utf-8") as f:
            items = css.parse(f.read())
        for selector, rule, chain in css.walk_rules(items):
            rules += 1
            decls += len(rule.decls)
        media = sheet["media"].strip()
        if media and media.lower() not in ("all", "screen"):
            wrapper = css.AtRule("media", media)
            wrapper.children = items
            items = [wrapper]
        label = sheet["label"] + (" (imported by %s)" % sheet["via"] if sheet["via"] and sheet["via"] != "preload" else "")
        parts.append("/* ===== [%02d] %s ===== */\n%s" % (sheet["n"], label.replace("*/", "* /"), css.dump(items)))
    with open(os.path.join(folder, "all.css"), "w", encoding="utf-8") as f:
        f.write("\n".join(parts))

    seen_assets, lines = set(), []
    for kind, full, where in assets:
        if (kind, full) not in seen_assets:
            seen_assets.add((kind, full))
            lines.append("%s\t%s\t%s" % (kind, full, where))
    with open(os.path.join(folder, "assets.tsv"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + ("\n" if lines else ""))

    body = root.find("body")
    body_text = body.text() if body is not None else ""
    elements = sum(1 for _ in root.walk())
    if len(body_text) < 200 and (scripts or inline_scripts) and elements < 80:
        warnings.append("the page body is almost empty: it is drawn by scripts. Save the rendered DOM from a browser and pass it with --html-file")
    if not sheets:
        warnings.append("no stylesheet was found or fetched")
    title = root.find("title")
    described = [n.get("content") for n in root.find_all("meta") if (n.get("name") or "").lower() == "description"]
    generator = [n.get("content") for n in root.find_all("meta") if (n.get("name") or "").lower() == "generator"]
    html_el = root.find("html")
    hay = text + "\n" + "\n".join(parts)
    meta = {
        "url": url,
        "final_url": final,
        "fetched_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "from_html_file": bool(html_file),
        "title": title.text(200) if title is not None else "",
        "description": (described[0] or "")[:300] if described else "",
        "lang": html_el.get("lang", "") if html_el is not None else "",
        "generator": generator[0] if generator else "",
        "html_chars": len(text),
        "elements": elements,
        "body_text_chars": len(body_text),
        "sheets": sheets,
        "rules": rules,
        "declarations": decls,
        "scripts": scripts,
        "inline_scripts": inline_scripts,
        "inline_style_attrs": sum(1 for n in root.walk() if n.get("style")),
        "assets": {k: sum(1 for kind, u in seen_assets if kind == k) for k in sorted(set(kind for kind, u in seen_assets))},
        "hints": [name for name, pattern in HINTS if pattern.search(hay)],
        "warnings": warnings,
    }
    with open(os.path.join(folder, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return meta


class Ref(object):
    """A captured reference, read back from its folder."""

    def __init__(self, folder):
        self.folder = os.path.abspath(folder)
        self.id = os.path.basename(self.folder.rstrip(os.sep))
        with open(os.path.join(self.folder, "meta.json"), encoding="utf-8") as f:
            self.meta = json.load(f)
        self.url = self.meta.get("final_url") or self.meta.get("url") or ""
        self._root = self._items = self._index = self._vars = self._text = None

    @property
    def html(self):
        if self._text is None:
            with open(os.path.join(self.folder, "page.html"), "rb") as f:
                self._text = net.decode(f.read(), "")
        return self._text

    @property
    def root(self):
        if self._root is None:
            self._root = dom.parse(self.html)
        return self._root

    @property
    def css_text(self):
        try:
            with open(os.path.join(self.folder, "all.css"), encoding="utf-8") as f:
                return f.read()
        except OSError:
            return ""

    @property
    def items(self):
        """The whole cascade as one parsed sheet (all.css)."""
        if self._items is None:
            self._items = css.parse(self.css_text)
        return self._items

    @property
    def index(self):
        if self._index is None:
            self._index = css.StyleIndex([self.items])
        return self._index

    @property
    def variables(self):
        """{--name: [every value it is given, most frequent selector context first]}."""
        if self._vars is None:
            self._vars = collect_variables(self.items)
        return self._vars

    def root_px(self):
        """The px size of 1rem on this page: 16 unless html sets a font-size in % or px."""
        for selector, rule, chain in css.walk_rules(self.items):
            if chain or not re.search(r"(^|,)\s*(html|:root)\s*(,|$)", selector):
                continue
            for d in rule.decls:
                if d.prop == "font-size":
                    m = re.match(r"^([\d.]+)(%|px)$", d.value.strip())
                    if m:
                        n = float(m.group(1))
                        return n * 0.16 if m.group(2) == "%" else n
        return 16.0


def collect_variables(items):
    """Every custom property definition in a sheet: {--name: [values]}. Definitions on :root, html and body come first."""
    first, rest = {}, {}
    for selector, rule, chain in css.walk_rules(items):
        top = bool(re.search(r"(^|,)\s*(:root|html|body|\*)\s*(,|$)", selector)) and not chain
        for d in rule.decls:
            if d.prop.startswith("--"):
                bucket = first if top else rest
                values = bucket.setdefault(d.prop, [])
                if d.value not in values:
                    values.append(d.value)
    out = {}
    for name in list(first) + [n for n in rest if n not in first]:
        out[name] = first.get(name, []) + [v for v in rest.get(name, []) if v not in first.get(name, [])]
    return out


def is_ref(folder):
    return os.path.isfile(os.path.join(folder, "meta.json")) and os.path.isfile(os.path.join(folder, "page.html"))
