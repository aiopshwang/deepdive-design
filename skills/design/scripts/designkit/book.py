# -*- coding: utf-8 -*-
"""The deepdive ledger this design work is recorded in.

The design tools do not keep a record of their own. Everything they fetch becomes a line under 「볼 것」 of a
deepdive ledger, with the saved original next to it, so that `ledger.py count` checks the quotes and counts the
depth exactly as it does for any other deepdive job. The ledger tool is the copy shipped beside this package
(scripts/ledger.py), identical to deepdive's.
Standard library only. Python 3.9+.
"""
import datetime
import importlib.util
import os
import re

_LEDGER = None
ROOT_WORDS = {"ko": ("부분", "뿌리", "내가 지음"), "en": ("part", "root", "mine")}
ROOT_HEADS = ("결과물의 뿌리", "Roots")
MINE_WORDS = ("mine", "own", "내가지음", "내가", "지음", "me")


def ledger():
    """The ledger tool as a module."""
    global _LEDGER
    if _LEDGER is None:
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ledger.py")
        spec = importlib.util.spec_from_file_location("deepdive_ledger", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _LEDGER = module
    return _LEDGER


def is_mine(word):
    return "".join(word.split()).lower() in MINE_WORDS or "지음" in word


def locate(path):
    """A ledger given as the file, its folder, or the project folder that holds .deepdive/ (the newest job is taken)."""
    path = os.path.abspath(os.path.expanduser(path))
    if os.path.isfile(path):
        return path
    direct = os.path.join(path, "ledger.md")
    if os.path.isfile(direct):
        return direct
    for base in (os.path.join(path, ".deepdive"), path):
        if os.path.isdir(base):
            found = sorted(
                (os.path.join(base, name, "ledger.md") for name in os.listdir(base) if os.path.isfile(os.path.join(base, name, "ledger.md"))),
                key=os.path.getmtime)
            if found:
                return found[-1]
    return None


def create(name, base=".deepdive", lang="ko"):
    """Create .deepdive/<date>-<name>/ledger.md from deepdive's template. Returns (path, created?)."""
    tool = ledger()
    clean = re.sub(r"[\s/\\]+", "-", name.strip()).strip("-") or "design"
    folder = os.path.join(base, "%s-%s" % (datetime.date.today().strftime("%Y%m%d"), clean))
    path = os.path.join(folder, "ledger.md")
    if os.path.exists(path):
        return path, False
    os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(tool.TEMPLATE[lang].replace("{name}", name.strip()))
    return path, True


class Book(object):
    """One ledger file and the folder of saved material around it."""

    def __init__(self, path):
        self.path = os.path.abspath(path)
        self.folder = os.path.dirname(self.path)
        self.tool = ledger()

    def _read(self):
        with open(self.path, encoding="utf-8-sig") as f:
            return f.read().split("\n")

    def _write(self, lines):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        os.replace(tmp, self.path)

    @property
    def lang(self):
        return self.tool.lang_of("\n".join(self._read()))

    def rel(self, path):
        """A path as the ledger writes it: relative to the ledger's folder, with forward slashes. Both sides are
        resolved first: one folder can be reached by two names (macOS: /var and /private/var, /tmp and /private/tmp)."""
        return os.path.relpath(os.path.realpath(path), os.path.realpath(self.folder)).replace(os.sep, "/")

    def items(self):
        """[(mark, id, fields)] of 「볼 것」. mark: ' ' pending · 'x' seen · '!' missed."""
        start, end, items = self.tool.watch_section(self._read())
        return [(mark, ident, f) for index, mark, ident, f in items]

    def next_id(self, prefix):
        used = [ident for mark, ident, f in self.items()]
        numbers = [int(m.group(1)) for m in (re.match(r"^%s(\d+)$" % re.escape(prefix), u) for u in used) if m]
        return "%s%02d" % (prefix, (max(numbers) + 1) if numbers else 1)

    def find(self, what):
        """The id of the line whose 「무엇」 is this address or path, if there is one."""
        key = what.strip().rstrip("/")
        for mark, ident, f in self.items():
            if f.get("무엇", "").strip().rstrip("/") == key:
                return ident
        return None

    def add(self, ident, what, plan="훑음", original=None, note=None):
        """Add a pending line under 「볼 것」, or give an existing line its original. Returns the id."""
        lines = self._read()
        lang = self.tool.lang_of("\n".join(lines))
        key = self.tool.KEY_OUT[lang]
        start, end, items = self.tool.watch_section(lines)
        if start is None:
            raise ValueError("no 「볼 것」 / Sources section in %s" % self.path)
        what = what.replace("|", "%7C").strip()
        for index, mark, have, f in items:
            if have == ident:
                if original and not f.get("원문"):
                    lines[index] = lines[index].rstrip() + " | %s: %s" % (key["원문"], original)
                    self._write(lines)
                return ident
        line = "- [ ] %s | %s: %s | %s: %s" % (ident, key["무엇"], what, key["계획"], self.tool.DEPTH_OUT[lang][plan])
        if original:
            line += " | %s: %s" % (key["원문"], original)
        if note:
            line += " | %s: %s" % ("메모" if lang == "ko" else "note", note.replace("|", "/"))
        real = [index for index, mark, have, f in items]
        if real:
            at = max(real) + 1
            lines[at:at] = [line]
        else:
            at = end
            while at > start + 1 and not lines[at - 1].strip():
                at -= 1
            lines[at:at] = ["", line] if lines[at - 1].strip() else [line]
        self._write(lines)
        return ident

    def add_original(self, ident, path):
        """Add one more saved original to a line's 「원문」 (comma separated). Returns False when there is no such line."""
        lines = self._read()
        lang = self.tool.lang_of("\n".join(lines))
        key = self.tool.KEY_OUT[lang]
        start, end, items = self.tool.watch_section(lines)
        for index, mark, have, f in items:
            if have != ident:
                continue
            current = [p.strip() for p in re.split(r"\s*,\s*", f.get("원문", "")) if p.strip()]
            if path in current:
                return True
            if current:
                lines[index] = re.sub(r"(\|\s*%s\s*:\s*)([^|]*)" % re.escape(key["원문"]), lambda m: m.group(1) + ", ".join(current + [path]) + " ", lines[index], count=1).rstrip()
            else:
                lines[index] = lines[index].rstrip() + " | %s: %s" % (key["원문"], path)
            self._write(lines)
            return True
        return False

    def miss(self, ident, what, reason, plan="읽음"):
        """Write the line as missed ([!]) with its reason: a page that answered 404 or 410 is not there to see."""
        self.add(ident, what, plan=plan)
        lines = self._read()
        lang = self.tool.lang_of("\n".join(lines))
        key = self.tool.KEY_OUT[lang]
        start, end, items = self.tool.watch_section(lines)
        for index, mark, have, f in items:
            if have == ident:
                body = re.sub(r"^(\s*[-*]\s+)\[[ xX!]\]", r"\1[!]", lines[index])
                if "%s:" % key["까닭"] not in body:
                    body = body.rstrip() + " | %s: %s" % (key["까닭"], reason.replace("|", "/"))
                lines[index] = body
                self._write(lines)
                return True
        return False

    def mark(self, ident):
        """' ' pending · 'x' seen · '!' missed · None when there is no such line."""
        for mark, have, f in self.items():
            if have == ident:
                return mark
        return None

    def depth(self, ident):
        """How deep a line was actually seen: 훑음 · 읽음 · 뜯어봄, or None when it is pending, missed or absent."""
        for mark, have, f in self.items():
            if have == ident:
                if mark != "x":
                    return None
                d = self.tool.depth_value(f.get("한것", ""))
                return d if d in self.tool.DEPTHS else None
        return None

    def set_roots(self, rows, prefixes):
        """Write the rows [(id, part, [root ids] or None for mine)] under 「결과물의 뿌리」, replacing the rows this tool
        wrote before for the same drafts (ids starting with one of `prefixes`). Rows written by hand stay."""
        lines = self._read()
        lang = self.tool.lang_of("\n".join(lines))
        part_word, root_word, mine_word = ROOT_WORDS[lang]
        start = end = None
        for i, line in enumerate(lines):
            if start is None:
                if line.startswith("## ") and any(line[3:].strip().lower().startswith(h.lower()) for h in ROOT_HEADS):
                    start = i
            elif line.startswith("## ") or line.startswith("# "):
                end = i
                break
        if start is None:
            lines += ["", "## %s" % ROOT_HEADS[0 if lang == "ko" else 1], ""]
            start, end = len(lines) - 2, len(lines)
        if end is None:
            end = len(lines)
        mask = self.tool.comment_mask(lines)
        kept = []
        for i in range(start + 1, end):
            m = None if mask[i] else self.tool.ROW.match(lines[i])
            if m and any(m.group(1).startswith(p) for p in prefixes):
                continue
            kept.append(lines[i])
        while kept and not kept[-1].strip():
            kept.pop()
        new = ["- %s | %s: %s | %s: %s" % (ident, part_word, part.replace("|", "/"), root_word, ", ".join(roots) if roots else mine_word)
               for ident, part, roots in rows]
        body = kept + ([""] if kept and kept[-1].strip() and not kept[-1].lstrip().startswith(("-", "*")) else []) + new + [""]
        lines[start + 1:end] = body
        self._write(lines)

    def count(self):
        """(the count line, [what is flagged]) as `ledger.py count` gives them."""
        text = "\n".join(self._read())
        r = self.tool.analyze(text, self.folder)
        return self.tool.summary(r), r["problems"]
