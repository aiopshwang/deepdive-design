# -*- coding: utf-8 -*-
"""Check a draft against the references it says it came from.

A draft says where its parts come from in two places:

    HTML   data-ref="R03"  or  data-ref="R03 hero"   on a part (the second word names a lifted fragment),
           data-ref="mine" on a part that came from no reference
    CSS    /* @ref R03 */   before the rules taken from R03,   /* @ref mine */   before the worker's own rules

This tool opens the saved code of those references and counts what is really there:

    - how many of the draft's declarations exist in the reference's code, by kind (layout, type, colour …)
    - how many of its rules sit together on one element of the reference (a layout or component that was taken
      as a whole, not values picked one by one)
    - how alike the markup of a part and of the reference is
    - whether two drafts are the same layout in different colours
    - whether each reference used was opened as code and seen at full size

Nothing here judges taste. It only makes "taken from the reference's code" a number someone can check.
Standard library only. Python 3.9+.
"""
import difflib
import os
import re

from . import book as books
from . import capture, css, cssval, dissect, dom, pix

REF_ATTR = "data-ref"
MARK = re.compile(r"^@ref\b[\s:]*(.*)$", re.S | re.I)
REF_ID = re.compile(r"^[RC]\d{1,4}$", re.I)  # the ids the tools hand out: R (code captured) and C (gallery card)
SKIP = frozenset(("script", "style", "link", "meta", "noscript", "template", "title", "base", "head"))
CATS = (cssval.LAYOUT, cssval.TYPE, cssval.COLOR, cssval.SHAPE, cssval.MOTION, cssval.VARS)
CAT_KO = {cssval.LAYOUT: "배치", cssval.TYPE: "글자", cssval.COLOR: "색", cssval.SHAPE: "모양", cssval.MOTION: "움직임", cssval.VARS: "변수", cssval.OTHER: "그 밖"}
ANCHOR_MIN_DECLS = 3
ANCHOR_SHARE = 0.7
LAYOUT_MIN_DECLS = 8
SIGNATURE_PROPS = frozenset(("display", "grid-template-columns", "grid-template-areas", "flex-direction", "flex-flow", "position", "columns", "column-count"))


def parse_tag(text):
    """`R03 hero` → (["R03"], "hero", False) · `R03, R05` → (["R03","R05"], "", False) · `mine` → ([], "", True)."""
    ids, name, mine = [], "", False
    for word in re.split(r"[\s,;·]+", (text or "").strip()):
        if not word:
            continue
        if REF_ID.match(word):
            if word.upper() not in ids:
                ids.append(word.upper())
        elif books.is_mine(word):
            mine = True
        elif not name:
            name = word
    if "내가" in (text or "") or "지음" in (text or ""):
        mine, name = True, ""
    return ids, name, mine and not ids


def _readings(prop, value, variables, root_px, limit=4):
    """Every canonical reading of a declaration: a list of frozensets of (property, value)."""
    out = []
    for reading in cssval.resolve(value, variables, limit=limit):
        pairs = frozenset(cssval.longhands(prop, reading, root_px))
        if pairs not in out:
            out.append(pairs)
    raw = frozenset(cssval.longhands(prop, value, root_px))
    if raw not in out:
        out.append(raw)
    return out


def _all_decl_rules(items):
    """Style rules, plus the steps of @keyframes (their declarations are design too)."""
    for selector, rule, chain in css.walk_rules(items):
        yield selector, rule
    for at in css.at_rules(items, css.KEYFRAMES):
        for step in at.children:
            if isinstance(step, css.Rule):
                yield "@keyframes " + at.prelude, step


class RefFacts(object):
    """What a captured reference's code contains, in canonical spelling."""

    def __init__(self, ref):
        self.ref = ref
        self.id = ref.id.upper()
        self.root_px = ref.root_px()
        self.variables = ref.variables
        self.pairs, self.values = set(), set()
        self._rule_pairs = {}
        for selector, rule in _all_decl_rules(ref.items):
            self._take(rule)
        self.inline = {}
        for node in ref.root.walk():
            style = node.get("style")
            if style:
                got = set()
                for d in css.parse_declarations(style):
                    for reading in _readings(d.prop, d.value, self.variables, self.root_px):
                        got |= reading
                    self.values.add(cssval.norm(d.prop, d.value, self.root_px))
                self.inline[node.index] = got
                self.pairs |= got
        for name, values in self.variables.items():
            for value in values:
                self.values.add(cssval.norm(name, value, self.root_px))
                for reading in cssval.resolve(value, self.variables, limit=3):
                    self.values.add(cssval.norm(name, reading, self.root_px))
        self._element_sets = self._inverted = None

    def _take(self, rule):
        got = self._rule_pairs.get(id(rule))
        if got is None:
            got = set()
            for d in rule.decls:
                if d.prop.startswith("--"):
                    continue
                for reading in _readings(d.prop, d.value, self.variables, self.root_px):
                    got |= reading
                    for prop, value in reading:
                        self.values.add(value)
            self._rule_pairs[id(rule)] = got
            self.pairs |= got
        return got

    def elements(self):
        """For each element of the reference page, every (property, value) its rules give it, at any width and in
        any state. Built once, on first use."""
        if self._element_sets is None:
            sets, inverted = [], {}
            index = self.ref.index
            for node in self.ref.root.walk():
                got = set(self.inline.get(node.index, ()))
                for entry in index.matched(node):
                    got |= self._take(entry.rule)
                if got:
                    number = len(sets)
                    sets.append((node, got))
                    for pair in got:
                        inverted.setdefault(pair, set()).add(number)
            self._element_sets, self._inverted = sets, inverted
        return self._element_sets, self._inverted

    def has(self, pairs):
        return all(p in self.pairs for p in pairs)

    def has_value(self, prop, value):
        return cssval.norm(prop, value, self.root_px) in self.values

    def together(self, decl_pairs):
        """The largest share of these declarations that one element of the reference carries, and that element."""
        sets, inverted = self.elements()
        hits = {}
        for pairs in decl_pairs:
            where = None
            for p in pairs:
                found = inverted.get(p)
                if not found:
                    where = None
                    break
                where = set(found) if where is None else (where & found)
                if not where:
                    break
            for number in where or ():
                hits[number] = hits.get(number, 0) + 1
        if not hits:
            return 0.0, None
        number = max(hits, key=lambda k: hits[k])
        return hits[number] / float(len(decl_pairs)), sets[number][0]


class SpecFacts(object):
    """An image-only reference (a gallery card): what its saved text says — a design spec it links to, the measured
    values of its pictures (measure.md), its detail page. A declaration counts as found when every colour, every px
    number and every font name in it is written there."""

    def __init__(self, ident, folder):
        self.id, self.folder = ident, folder
        texts = []
        for base, dirs, files in os.walk(folder):
            dirs[:] = [d for d in dirs if d != "tiles"]
            for name in sorted(files):
                if name.lower().endswith((".md", ".markdown", ".txt")) and not name.startswith("detail."):
                    with open(os.path.join(base, name), encoding="utf-8", errors="replace") as f:
                        texts.append(f.read())
        self.text = "\n".join(texts).lower()
        self.colors = set(cssval.colors_in(self.text))
        self.numbers = set(n.rstrip("0").rstrip(".") if "." in n else n for n in re.findall(r"(\d+(?:\.\d+)?)\s*px", self.text))

    def usable(self):
        return bool(self.colors or self.numbers)

    def has(self, prop, value):
        """True · False, or None when the declaration has nothing a spec could state (no colour, no px, no font)."""
        v = cssval.norm(prop, value)
        colors = cssval.colors_in(v)
        numbers = [n.rstrip("0").rstrip(".") if "." in n else n for n in re.findall(r"(?<![\w.])-?(\d+(?:\.\d+)?)px", v)]
        numbers = [n for n in numbers if n not in ("0", "1")]
        fonts = []
        if prop in ("font-family",):
            fonts = [f.strip("\"' ") for f in v.split(",") if f.strip("\"' ") not in ("sans-serif", "serif", "monospace", "system-ui", "ui-sans-serif", "-apple-system", "cursive")]
        if not colors and not numbers and not fonts:
            return None
        return all(c in self.colors for c in colors) and all(n in self.numbers for n in numbers) and all(f in self.text for f in fonts)


class DraftRule(object):
    __slots__ = ("selector", "decls", "ids", "mine", "tagged", "found", "anchored", "anchor", "share")

    def __init__(self, selector, decls, ids, mine, tagged):
        self.selector, self.decls, self.ids, self.mine, self.tagged = selector, decls, ids, mine, tagged
        self.found, self.anchored, self.anchor, self.share = 0, False, None, 0.0


class Draft(object):
    """One draft file: its tree, its CSS with the @ref marks read, its parts."""

    def __init__(self, path, name=None):
        self.path = os.path.abspath(path)
        self.name = name or draft_name(self.path)
        with open(self.path, "rb") as f:
            self.html = f.read().decode("utf-8", "replace")
        self.root = dom.parse(self.html)
        self.sheets, self.rules, self.missing_css = [], [], []
        base = os.path.dirname(self.path)
        for node in self.root.walk():
            if node.tag == "style" and node.get("id") != "deck-engine":  # the deck engine is mechanics, not design
                self.sheets.append(css.parse(capture._own_text(node)))
            elif node.tag == "link" and "stylesheet" in (node.get("rel") or "").lower():
                href = node.get("href") or ""
                if re.match(r"^(https?:)?//", href):
                    continue
                local = os.path.join(base, href.split("?")[0].split("#")[0])
                if os.path.isfile(local):
                    with open(local, encoding="utf-8", errors="replace") as f:
                        self.sheets.append(css.parse(f.read()))
                else:
                    self.missing_css.append(href)
        self.index = css.StyleIndex(self.sheets)
        self.variables = {}
        for items in self.sheets:
            for name_, values in capture.collect_variables(items).items():
                self.variables.setdefault(name_, [])
                self.variables[name_] += [v for v in values if v not in self.variables[name_]]
        current = {"ids": [], "mine": False, "tagged": False}

        def walk(items, parent_selector=""):
            for item in items:
                if isinstance(item, css.Comment):
                    m = MARK.match(item.text.strip())
                    if m:
                        ids, _name, mine = parse_tag(m.group(1))
                        current.update(ids=ids, mine=mine, tagged=bool(ids) or mine)
                elif isinstance(item, css.Rule):
                    selector = css.flat_selector(parent_selector, item.selector)
                    if item.decls:
                        self.rules.append(DraftRule(selector, item.decls, list(current["ids"]), current["mine"], current["tagged"]))
                    walk(item.children, selector)
                elif isinstance(item, css.AtRule) and item.block:
                    if item.name in css.KEYFRAMES:
                        for step in item.children:
                            if isinstance(step, css.Rule) and step.decls:
                                self.rules.append(DraftRule("@keyframes %s %s" % (item.prelude, step.selector), step.decls,
                                                            list(current["ids"]), current["mine"], current["tagged"]))
                            elif isinstance(step, css.Comment):
                                walk([step])
                    elif item.name in css.CONDITIONAL:
                        if item.decls and parent_selector:
                            self.rules.append(DraftRule(parent_selector, item.decls, list(current["ids"]), current["mine"], current["tagged"]))
                        walk(item.children, parent_selector)

        for items in self.sheets:
            walk(items)
        self.parts = parts_of(self.root)
        self.root_px = root_px_of(self.sheets)

    def part_tag(self, element):
        """The data-ref that covers an element: its own, or the nearest one above it."""
        node = element
        while node is not None and node.tag != "#document":
            value = node.get(REF_ATTR)
            if value is not None:
                return parse_tag(value)
            node = node.parent
        return None


SEEN = "seen.tsv"


def root_px_of(sheets):
    """The px size of 1rem in a page: what its html or :root font-size says (in % or px), else 16."""
    for items in sheets:
        for selector, rule, chain in css.walk_rules(items):
            if chain or not re.search(r"(^|,)\s*(html|:root)\s*(,|$)", selector):
                continue
            for d in rule.decls:
                if d.prop == "font-size":
                    m = re.match(r"^([\d.]+)(%|px)$", d.value.strip())
                    if m:
                        n = float(m.group(1))
                        return n * 0.16 if m.group(2) == "%" else n
    return 16.0


def owner_of(rel):
    """gallery/C07/… → C07 · refs/R02/… → R02 · anything else → ''."""
    m = re.match(r"^(?:gallery|refs)/([RCrc]\d{1,4})/", rel.replace(os.sep, "/"))
    return m.group(1).upper() if m else ""


def seen_records(folder):
    """The pictures the worker says it opened, with what it saw: [{owner, path, size, full, note}]."""
    out = []
    try:
        with open(os.path.join(folder, SEEN), encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return out
    for line in lines[1:]:
        bits = line.split("\t")
        if len(bits) >= 5:
            w = int(bits[2]) if bits[2].isdigit() else 0
            out.append({"owner": bits[0], "path": bits[1], "width": w, "full": w >= pix.FULL_WIDTH, "note": bits[4]})
    return out


def draft_name(path):
    """drafts/a/index.html → a · drafts/b.html → b."""
    stem = os.path.splitext(os.path.basename(path))[0]
    if stem.lower() in ("index", "draft", "deck", "page"):
        stem = os.path.basename(os.path.dirname(path)) or stem
    return re.sub(r"[^\w가-힣-]", "-", stem)[:24] or "draft"


def parts_of(root):
    """The big parts of a draft: its slides if it is a deck, else the blocks its page is stacked from."""
    body = root.find("body") or root
    slides = [n for n in body.walk() if n.tag == "section" and "slide" in n.classes]
    if slides:
        return slides
    level = [c for c in body.elements() if c.tag not in SKIP]
    for _ in range(4):
        nxt, opened = [], False
        for el in level:
            kids = [c for c in el.elements() if c.tag not in SKIP]
            wrapper = el.tag == "main" or (el.tag == "div" and len(level) <= 2 and len(kids) >= 2 and not el.get(REF_ATTR))
            if wrapper and kids and el.get(REF_ATTR) is None:
                nxt.extend(kids)
                opened = True
            else:
                nxt.append(el)
        level = nxt
        if not opened:
            break
    return [el for el in level if el.elements() or el.text(20)]


def signature(draft):
    """The layout of a draft as a list of tokens: for every container, how it arranges its children.
    Names, colours and text are left out, so a recolour of the same layout reads the same."""
    out = []

    def facts(el):
        f = draft.index.effective(el, 1440, props=SIGNATURE_PROPS)
        display = f.get("display", "")
        kind = "grid" if "grid" in display else "flex" if "flex" in display else "cols" if (f.get("columns") or f.get("column-count")) else "flow"
        shape = ""
        if kind == "grid":
            cols = cssval.norm("grid-template-columns", cssval.resolve(f.get("grid-template-columns", ""), draft.variables, 1)[0])
            m = re.match(r"^repeat\((\d+),", cols)
            shape = m.group(1) if m else str(len(cssval.split_spaces(cols))) + ("u" if len(set(cssval.split_spaces(cols))) > 1 else "")
            if f.get("grid-template-areas"):
                shape += "a"
        elif kind == "flex":
            direction = f.get("flex-direction") or f.get("flex-flow", "")
            shape = "col" if "column" in direction else "row"
        return kind, shape

    def go(el, level):
        kids = [c for c in el.elements() if c.tag not in dissect.SKIP_TAGS]
        if len(kids) >= 2 or level == 0:
            kind, shape = facts(el)
            out.append("%d:%s:%s:%d" % (level, kind, shape, min(len(kids), 8)))
            level += 1
        if level <= 3:
            for kid in kids:
                if [c for c in kid.elements() if c.tag not in dissect.SKIP_TAGS]:
                    go(kid, level)

    for part in draft.parts:
        go(part, 0)
    return out


def _ratio(a, b):
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def skeleton_match(part, ref, lift_name):
    """How alike the markup of a draft part and of the reference is (0 … 1), and what it was compared with."""
    mine = dom.skeleton(part)
    if lift_name:
        path = os.path.join(ref.folder, "lift", lift_name + ".html")
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as f:
                other = dom.skeleton(dom.parse(f.read()))
            return _ratio(mine, other), "lift/%s.html" % lift_name
    size = len(mine) // 2
    candidates = []
    for node in ref.root.walk():
        if node.tag in dissect.SKIP_TAGS or len(node.elements()) < 1:
            continue
        n = sum(1 for _ in node.walk())
        if size * 0.4 <= n <= size * 2.5 + 2:
            candidates.append((abs(n - size), node))
    candidates.sort(key=lambda c: c[0])
    best, where = 0.0, ""
    for _d, node in candidates[:240]:
        other = dom.skeleton(node)
        matcher = difflib.SequenceMatcher(None, mine, other, autojunk=False)
        if matcher.quick_ratio() <= best:
            continue
        r = matcher.ratio()
        if r > best:
            best, where = r, "@%d %s" % (node.index, node.label(2))
    return best, where


def _label(el):
    head = el.heading(28)
    return el.label(2) + (" 「%s」" % head if head else "")


class Report(object):
    def __init__(self):
        self.lines, self.flags = [], []
        self.summary = ""
        self.roots = []      # (id, part text, [root ids] or None)
        self.drafts = []     # per-draft dicts


def trace(draft_paths, refs_dir, book=None, layout_min=0.5, same=0.85, names=None):
    """Trace drafts against the captured references under refs_dir. Returns a Report."""
    report = Report()
    facts_cache = {}

    def facts(ident):
        if ident not in facts_cache:
            folder = None
            if os.path.isdir(refs_dir):
                for name in os.listdir(refs_dir):
                    if name.upper() == ident and capture.is_ref(os.path.join(refs_dir, name)):
                        folder = os.path.join(refs_dir, name)
                        break
            facts_cache[ident] = RefFacts(capture.Ref(folder)) if folder else None
        return facts_cache[ident]

    spec_cache = {}
    gallery_dir = os.path.join(os.path.dirname(os.path.abspath(refs_dir)), "gallery")

    def spec(ident):
        if ident not in spec_cache:
            folder = os.path.join(gallery_dir, ident)
            spec_cache[ident] = SpecFacts(ident, folder) if os.path.isdir(folder) else None
            if spec_cache[ident] is not None and not spec_cache[ident].usable():
                spec_cache[ident] = None
        return spec_cache[ident]

    drafts = [Draft(p, (names or {}).get(p)) for p in draft_paths]
    seen_names = {}
    for d in drafts:  # two files with the same name would write the same root ids
        seen_names[d.name] = seen_names.get(d.name, 0) + 1
        if seen_names[d.name] > 1:
            d.name = "%s%d" % (d.name, seen_names[d.name])
    total = {"parts": 0, "from_refs": 0, "mine": 0, "untagged": 0, "decls": 0, "found": 0, "rules": 0, "anchored": 0, "spec_decls": 0, "spec_found": 0}
    cats = dict((c, [0, 0]) for c in CATS + (cssval.OTHER,))
    used_refs, picture_only, skeletons = set(), set(), []

    for draft in drafts:
        dstat = {"name": draft.name, "path": draft.path, "parts": len(draft.parts), "decls": 0, "found": 0, "refs": set(), "spec_decls": 0, "spec_found": 0,
                 "cats": dict((c, [0, 0]) for c in CATS + (cssval.OTHER,)), "rules": 0, "anchored": 0, "mine_decls": 0, "untagged_rules": 0}
        for href in draft.missing_css:
            report.flags.append("%s: 스타일시트 %s 를 찾지 못했다. 그 안의 규칙은 세지 못했다" % (draft.name, href))
        if not draft.rules:
            report.flags.append("%s: 스타일 규칙이 하나도 없다. 시안의 CSS 가 이 파일이나 그 옆의 파일에 있어야 맞댈 수 있다" % draft.name)

        # the parts and their roots
        number = 0
        for part in draft.parts:
            number += 1
            total["parts"] += 1
            tag = draft.part_tag(part)
            inner = []
            for node in part.walk():  # a slide or a section often carries a piece from another reference inside it
                if node is not part and node.get(REF_ATTR) is not None:
                    ids_in, _n, _m = parse_tag(node.get(REF_ATTR))
                    inner.extend(i for i in ids_in if i not in inner)
            own_mine = tag is not None and tag[2]
            if tag is not None and inner and not own_mine:
                ids_own = [i for i in tag[0] if i not in inner]
                tag = (ids_own + inner, tag[1], False)
            ident = "%s.%d" % (draft.name, number)
            text = "시안 %s · %s" % (draft.name, _label(part).replace("|", "/"))
            if own_mine and inner:
                text += " (안쪽에 %s 의 부품)" % ", ".join(inner)
                for rid in inner:
                    dstat["refs"].add(rid)
                    (used_refs if facts(rid) is not None else picture_only).add(rid)
            if tag is None:
                total["untagged"] += 1
                report.flags.append("%s: 뿌리 표시가 없는 큰 부분: %s — 어느 참고처에서 왔는지 data-ref 로 적는다(자료에서 오지 않았으면 data-ref=\"mine\")" % (draft.name, _label(part)))
                continue
            ids, lift_name, mine = tag
            if mine or not ids:
                total["mine"] += 1
                report.roots.append((ident, text, None))
                continue
            total["from_refs"] += 1
            report.roots.append((ident, text, ids))
            for rid in ids:
                dstat["refs"].add(rid)
                f = facts(rid)
                if f is None:
                    picture_only.add(rid)
                    continue
                used_refs.add(rid)
            f = facts(ids[0])
            if f is not None:
                ratio, where = skeleton_match(part, f.ref, lift_name)
                skeletons.append(ratio)
                if lift_name and not where.startswith("lift/"):
                    report.flags.append("%s: %s 는 %s 의 `%s` 조각에서 왔다고 적었는데 refs/%s/lift/%s.html 이 없다" % (
                        draft.name, _label(part), ids[0], lift_name, ids[0], lift_name))

        # the rules and their declarations
        bare_rules, empty_rules = [], {}
        for rule in draft.rules:
            if not rule.tagged:
                dstat["untagged_rules"] += 1
                if len(bare_rules) < 3:
                    bare_rules.append(rule.selector)
                continue
            if rule.mine:
                dstat["mine_decls"] += len(rule.decls)
                continue
            refs = [facts(rid) for rid in rule.ids]
            for rid in rule.ids:
                dstat["refs"].add(rid)
                (used_refs if facts(rid) is not None else picture_only).add(rid)
            refs = [r for r in refs if r is not None]
            if not refs:
                specs = [spec(rid) for rid in rule.ids]
                specs = [x for x in specs if x is not None]
                for d in rule.decls:  # an image-only reference: check against its spec and measured values
                    if not specs or d.prop.startswith("--") and not cssval.colors_in(d.value):
                        continue
                    readings = cssval.resolve(d.value, draft.variables, limit=2)
                    verdicts = [x.has(d.prop, r) for x in specs for r in readings]
                    if all(v is None for v in verdicts):
                        continue
                    dstat["spec_decls"] += 1
                    if any(v for v in verdicts):
                        dstat["spec_found"] += 1
                continue
            chosen = []
            for d in rule.decls:
                cat = cssval.category(d.prop)
                bucket = cat if cat in dstat["cats"] else cssval.OTHER
                dstat["cats"][bucket][1] += 1
                dstat["decls"] += 1
                ok, used_pairs = False, None
                if d.prop.startswith("--"):
                    readings = cssval.resolve(d.value, draft.variables, limit=3) + [d.value]
                    ok = any(r.has_value(d.prop, v) for r in refs for v in readings)
                else:
                    for reading in _readings(d.prop, d.value, draft.variables, draft.root_px):
                        if any(r.has(reading) for r in refs):
                            ok, used_pairs = True, reading
                            break
                    if used_pairs is None:
                        used_pairs = _readings(d.prop, d.value, draft.variables, draft.root_px)[0]
                    chosen.append(used_pairs)
                if ok:
                    rule.found += 1
                    dstat["found"] += 1
                    dstat["cats"][bucket][0] += 1
            if len(chosen) >= ANCHOR_MIN_DECLS:
                dstat["rules"] += 1
                best, node = 0.0, None
                for r in refs:
                    share, where = r.together(chosen)
                    if share > best:
                        best, node = share, (r.id, where)
                rule.share = best
                if best >= ANCHOR_SHARE:
                    rule.anchored, rule.anchor = True, node
                    dstat["anchored"] += 1
            if len(rule.decls) >= 2 and rule.found == 0:
                empty_rules.setdefault(",".join(rule.ids), []).append(rule.selector)

        if dstat["untagged_rules"]:
            report.flags.append("%s: @ref 표시가 없는 규칙 %d개(처음: %s) — 그 앞에 /* @ref R01 */ 처럼 어느 참고처에서 왔는지, 내가 지었으면 /* @ref mine */ 을 적는다" % (
                draft.name, dstat["untagged_rules"], " · ".join("`%s`" % s for s in bare_rules)))
        for rid, selectors in sorted(empty_rules.items()):
            report.flags.append("%s: %s 에서 왔다고 적었는데 그 코드에 선언이 하나도 없는 규칙 %d개: %s%s — 내가 지은 것이면 @ref mine 아래로 옮긴다" % (
                draft.name, rid, len(selectors), " · ".join("`%s`" % s for s in selectors[:4]), " …" if len(selectors) > 4 else ""))
        lay = dstat["cats"][cssval.LAYOUT]
        if lay[1] >= LAYOUT_MIN_DECLS and lay[0] < lay[1] * layout_min:
            report.flags.append("%s: 배치를 코드에서 가져오지 않았다 — 배치 선언 %d 가운데 참고처의 코드에 있는 것 %d. 값(색 · 글꼴)만 가져온 시안이다. `lift` 로 구획을 뜯어 그 배치와 부품을 쓴다" % (
                draft.name, lay[1], lay[0]))
        if dstat["rules"] >= 4 and dstat["anchored"] < dstat["rules"] * 0.25:
            report.flags.append("%s: 참고처의 한 요소에 함께 있는 규칙이 %d 가운데 %d뿐이다. 값을 하나씩 골라 쓴 것이고, 부품을 통째로 가져온 것이 아니다" % (
                draft.name, dstat["rules"], dstat["anchored"]))
        for key in ("decls", "found", "rules", "anchored", "spec_decls", "spec_found"):
            total[key] += dstat[key]
        for c in dstat["cats"]:
            cats[c][0] += dstat["cats"][c][0]
            cats[c][1] += dstat["cats"][c][1]
        report.drafts.append(dstat)

    # drafts against each other
    alike = 0
    signatures = [(d, signature(d)) for d in drafts]
    for i in range(len(signatures)):
        for j in range(i + 1, len(signatures)):
            a, b = signatures[i], signatures[j]
            if len(a[1]) >= 3 and len(b[1]) >= 3:
                r = _ratio(a[1], b[1])
            else:  # too few containers to compare arrangements: compare the markup itself
                r = _ratio(dom.skeleton(a[0].root.find("body") or a[0].root), dom.skeleton(b[0].root.find("body") or b[0].root))
            if r >= same:
                alike += 1
                report.flags.append("%s · %s: 배치가 거의 같다(닮음 %.2f). 색과 글꼴만 다른 것은 다른 시안이 아니다. 한쪽의 배치를 다른 참고처에서 가져온다" % (a[0].name, b[0].name, r))

    # the references that were used: is there a full-size picture, and a record of looking at it?
    seen = seen_records(os.path.dirname(os.path.abspath(refs_dir)))
    seen_code, have_full, looked = 0, 0, 0
    for rid in sorted(used_refs):
        f = facts(rid)
        seen_code += 1
        card = (f.ref.meta.get("card") or "").upper()
        owners = set([rid] + ([card] if card else []))
        mine = [r for r in seen if r["owner"] and r["owner"] in owners and r["full"]]
        has_picture = any(pix.is_full_size(p) for p in pix.pictures(os.path.join(f.ref.folder, "shots")))
        if card:
            has_picture = has_picture or any(pix.is_full_size(p) for p in pix.pictures(os.path.join(os.path.dirname(os.path.abspath(refs_dir)), "gallery", card)))
        have_full += 1 if has_picture else 0
        if mine:
            looked += 1
        elif has_picture:
            report.flags.append("%s: 원래 크기 그림은 받아 뒀는데 본 기록이 없다. 그림을 열어 본 뒤 `design.py seen <장부> <그림> --what \"본 것\"` 으로 적는다. 열 수 없었으면 보고의 「못 본 것」에 적는다" % rid)
        else:
            report.flags.append("%s: 원래 크기 그림이 없다(폭 %dpx 이상). `detail` · `shoot` 으로 받아 열어 보고, 볼 길이 없었으면 보고의 「못 본 것」에 적는다" % (rid, pix.FULL_WIDTH))
        if book is not None:
            depth = book.depth(f.ref.id)
            if depth == "훑음":
                report.flags.append("%s: 장부에는 훑음으로 적혀 있다. 훑기만 한 참고처에서 지은 부분은 겉만 보고 지은 것이다" % rid)
    for rid in sorted(picture_only):
        if any(r["owner"] == rid and r["full"] for r in seen):
            looked += 1
        elif book is not None and book.mark(rid) == "x":
            report.flags.append("%s: 그림만 있는 참고처인데 원래 크기 그림을 본 기록이 없다(`design.py seen`)" % rid)
        mark = book.mark(rid) if book is not None else None
        depth = book.depth(rid) if book is not None else None
        if mark is None:
            report.flags.append("%s: 받아 둔 참고처(refs/%s)도 아니고 장부에 그런 줄도 없다. 번호를 고치거나 그 참고처를 연다" % (rid, rid))
        elif mark == " ":
            report.flags.append("%s: 장부의 줄이 아직 채워지지 않았다([ ]). 원래 크기 그림 · 사양을 본 뒤 `ledger.py fill` 로 따온 것과 함께 채운다" % rid)
        elif mark == "!":
            report.flags.append("%s: 장부에 못 봤다([!])고 적힌 참고처를 뿌리로 적었다" % rid)
        elif depth == "훑음":
            report.flags.append("%s: 장부에 훑음으로만 적힌 줄이다. 그림만 있는 참고처라도 원래 크기로 열어 봐야 뿌리가 된다" % rid)

    pct = (100.0 * total["found"] / total["decls"]) if total["decls"] else 0.0
    parts = [
        "시안 %d · 큰 부분 %d — 참고처에서 %d · 내가 지음 %d · 표시 없음 %d" % (len(drafts), total["parts"], total["from_refs"], total["mine"], total["untagged"]),
        "선언 %d 가운데 참고처의 코드에 있는 것 %d (%d%%) — %s" % (
            total["decls"], total["found"], round(pct),
            " · ".join("%s %d/%d" % (CAT_KO[c], cats[c][0], cats[c][1]) for c in CATS if cats[c][1])),
        "참고처의 한 요소에 함께 있는 규칙 %d / %d" % (total["anchored"], total["rules"]),
    ]
    if total["spec_decls"]:
        parts.append("그림만 있는 참고처의 사양 · 잰 값에 있는 선언 %d / %d" % (total["spec_found"], total["spec_decls"]))
    if skeletons:
        parts.append("뼈대 닮음 평균 %.2f" % (sum(skeletons) / len(skeletons)))
    parts.append("쓴 참고처 %d — 코드를 연 것 %d · 원래 크기 그림이 있는 것 %d · 원래 크기로 본 기록이 있는 것 %d%s" % (
        len(used_refs) + len(picture_only), seen_code, have_full, looked, " · 그림만 있는 것 %d" % len(picture_only) if picture_only else ""))
    if len(drafts) > 1:
        parts.append("서로 닮은 시안 %d쌍" % alike)
    report.summary = "시안의 뿌리: " + " | ".join(parts)
    for d in report.drafts:
        p = (100.0 * d["found"] / d["decls"]) if d["decls"] else 0.0
        report.lines.append("  %s — 큰 부분 %d · 선언 %d 가운데 %d (%d%%): %s · 함께 있는 규칙 %d/%d%s · 내가 지음으로 적은 선언 %d · 참고처 %s" % (
            d["name"], d["parts"], d["decls"], d["found"], round(p),
            " · ".join("%s %d/%d" % (CAT_KO[c], d["cats"][c][0], d["cats"][c][1]) for c in CATS if d["cats"][c][1]) or "없음",
            d["anchored"], d["rules"], " · 사양에 있는 선언 %d/%d" % (d["spec_found"], d["spec_decls"]) if d["spec_decls"] else "",
            d["mine_decls"], " ".join(sorted(d["refs"])) or "없음"))
    return report


def unfound(draft_path, refs_dir, limit=40):
    """The declarations of a draft that are marked as coming from a reference and are not in its code, for a
    worker who wants to see them: [(selector, declaration, ref ids)]."""
    draft = Draft(draft_path)
    cache, out = {}, []
    for rule in draft.rules:
        if not rule.tagged or rule.mine:
            continue
        refs = []
        for rid in rule.ids:
            if rid not in cache:
                folder = os.path.join(refs_dir, rid)
                cache[rid] = RefFacts(capture.Ref(folder)) if capture.is_ref(folder) else None
            if cache[rid] is not None:
                refs.append(cache[rid])
        if not refs:
            continue
        for d in rule.decls:
            if d.prop.startswith("--"):
                ok = any(r.has_value(d.prop, v) for r in refs for v in cssval.resolve(d.value, draft.variables, limit=3) + [d.value])
            else:
                ok = any(r.has(reading) for r in refs for reading in _readings(d.prop, d.value, draft.variables, draft.root_px))
            if not ok:
                out.append((rule.selector, "%s: %s" % (d.prop, d.value), ",".join(rule.ids)))
                if len(out) >= limit:
                    return out
    return out
