#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""deepdive ledger: create it, save originals, fill it, count it.

    ledger.py init <name> [--dir DIR] [--lang en|ko]   create a ledger file
    ledger.py fetch <ledger> [url ...] [--list FILE]   save originals into sources/ and add lines under Sources
    ledger.py fill <ledger> [FILE]                     fill many Sources lines at once, then count (stdin if no FILE)
    ledger.py count <ledger>                           print the one-line count and anything flagged

A ledger is written in English or in Korean (장부). The tool reads both vocabularies and answers
in the language of the ledger it is given. The format is described in references/ledger.md.
Standard library only. Python 3.9+.
"""
import argparse
import datetime
import html.parser
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

LANGS = ("en", "ko")

# The Korean words are the canonical values inside this file. English is accepted on input
# and used on output when the ledger is in English.
DEPTHS = ["훑음", "읽음", "뜯어봄"]  # shallow -> deep: skim, read, dissect
DEEP = ("읽음", "뜯어봄")
DEPTH_EN = {"skim": "훑음", "read": "읽음", "dissect": "뜯어봄"}
DEPTH_OUT = {"en": {v: k for k, v in DEPTH_EN.items()}, "ko": {d: d for d in DEPTHS}}
MISSED = ("못봄", "missed")

KEY_EN = {
    "what": "무엇", "plan": "계획", "original": "원문", "done": "한것", "evidence": "증거", "got": "얻은것",
    "why": "까닭", "condition": "조건", "from": "출처", "where": "어디", "part": "부분", "root": "뿌리", "side": "따른쪽",
}
KEY_OUT = {
    "ko": {"무엇": "무엇", "계획": "계획", "원문": "원문", "한것": "한 것", "증거": "증거", "얻은것": "얻은 것", "까닭": "까닭"},
    "en": {"무엇": "what", "계획": "plan", "원문": "original", "한것": "done", "증거": "evidence", "얻은것": "got", "까닭": "why"},
}
SECTION = {
    "sources": ("볼 것", "Sources"),
    "conditions": ("진짜의 조건", "Conditions"),
    "conflicts": ("어긋난 곳", "Conflicts"),
    "roots": ("결과물의 뿌리", "Roots"),
    "deferred": ("미룬 것", "Deferred"),
}
NONE_WORDS = ("없음", "없다", "none", "n/a")
KO_HEAD = re.compile(r"^## (볼 것|진짜의 조건|어긋난 곳|결과물의 뿌리|미룬 것)", re.M)
EN_HEAD = re.compile(r"^## (Sources|Conditions|Conflicts|Roots|Deferred)\b", re.M)
HANGUL = re.compile(r"[가-힣]")
MINE = re.compile(r"^\s*(mine|my own)\b", re.I)

# Evidence must give a reader somewhere to re-open: a copied sentence (in quotes) or a number (line, page, value).
# "I checked the page" is not evidence.
QUOTED = re.compile(r"「[^」]{2,}」|『[^』]{2,}』|\"[^\"]{2,}\"|“[^”]{2,}”|'[^']{2,}'|‘[^’]{2,}’|`[^`]{2,}`")

# Quotes that are checked against the original. Single quotes are left out: they collide with apostrophes (don't).
CHECKED = re.compile(r"「([^」]{2,})」|『([^』]{2,})』|\"([^\"]{2,})\"|“([^”]{2,})”|`([^`]{2,})`")
GAP = re.compile(r"…|\.{3,}|\(중략\)|\[\.{3}\]|\[…\]")  # a skipped stretch inside a quote
MIN_QUOTE = 6  # shorter quoted strings are names, not sentences; they are not checked
MIN_ORIGINAL = 100  # characters without whitespace; shorter originals are not asked for a back-half quote, and are counted apart

COMMENT = re.compile(r"<!--.*?-->", re.S)
ITEM = re.compile(r"^\s*[-*]\s+\[([ xX!])\]\s+([^\s|]+)\s*(?:\|(.*))?$")
ROW = re.compile(r"^\s*[-*]\s+([^\s|\[]+)\s*\|(.*)$")
BULLET = re.compile(r"^\s*[-*]\s+(.*\S)\s*$")
WEB = re.compile(r"^https?://", re.I)

MAX_BYTES = 5 * 1024 * 1024  # the most `fetch` downloads
MAX_TEXT = 64 * 1024 * 1024  # an original is read whole up to this size; a bigger one is not checked
AGENT = "Mozilla/5.0 (compatible; deepdive-ledger)"

TEMPLATE = {
    "ko": """# 장부 — {name}

<!-- 꼴은 이 스킬의 references/ledger.md 에 있다.
     기계가 세는 마디는 「볼 것」 · 「진짜의 조건」 · 「어긋난 곳」 · 「결과물의 뿌리」 · 「미룬 것 · 뺀 것」이다. -->

## 요청 원문

>

## 센 뜻과 싼 뜻

- 센 뜻:
- 싼 뜻:
- 고른 것:

## 끝의 잣대

## 보기 전의 생각

## 볼 것

<!-- 주소는 `ledger.py fetch <이 장부> <주소 …>` 가 받아서 sources/ 에 두고 줄을 만들어 준다.
     - [ ] S01 | 무엇: <주소나 경로> | 계획: 훑음 · 읽음 · 뜯어봄 가운데 하나
     - [x] S01 | 무엇: … | 계획: 읽음 | 원문: sources/S01.txt | 한 것: 읽음 | 증거: 「원문의 문장을 글자 그대로」 | 얻은 것: …
     - [!] S01 | 무엇: … | 계획: 읽음 | 까닭: <못 본 까닭>
     원문이 있는 줄은 도구가 따온 문장을 원문과 맞댄다. 무엇이 이 컴퓨터의 파일이면 그 파일이 원문이다.
     읽음 · 뜯어봄이면 원문의 뒤쪽 절반에서도 하나 옮긴다.
     여러 줄은 `ledger.py fill <이 장부>` 에 `S01 | 읽음 | 「따온 문장」 | 얻은 것` 꼴로 한꺼번에 넘겨 채운다. -->

## 진짜의 조건

<!-- 개념 · 방법을 들일 때만 쓴다.
     - [x] C1 | 조건: … | 출처: S02 | 어디: <결과물의 어디가 채우는가> -->

## 어긋난 곳

<!-- 자료끼리 말이 다른 곳. 없으면 `- 없음`.
     - <무엇이 다른가> | 따른 쪽: S07 | 까닭: <왜 그쪽이 지금 맞는가> -->

- 없음

## 보고 달라진 것

## 결과물의 뿌리

<!-- - R1 | 부분: <결과물의 큰 부분> | 뿌리: S02, S05
     자료에서 오지 않은 부분은 뿌리: 내가 지음 -->

## 미룬 것 · 뺀 것

- 없음

## 확인

- 누가:
- 다시 연 줄:
- 찾은 것:
""",
    "en": """# Ledger — {name}

<!-- The format is in references/ledger.md of this skill.
     Machine-read sections: Sources · Conditions · Conflicts · Roots · Deferred. -->

## Request

>

## Strong reading vs cheap reading

- Strong:
- Cheap:
- Chosen:

## Done when

## Before looking

## Sources

<!-- `ledger.py fetch <this ledger> <url …>` saves originals into sources/ and adds the lines for you.
     - [ ] S01 | what: <url or path> | plan: skim · read · dissect (pick one)
     - [x] S01 | what: … | plan: read | original: sources/S01.txt | done: read | evidence: "a sentence copied verbatim from the original" | got: …
     - [!] S01 | what: … | plan: read | why: <why it could not be seen>
     Lines with an original are checked by the tool: every quote must exist in it. A file on this machine named in `what` is its own original.
     For read · dissect, one quote must come from the back half.
     Fill many lines at once: pipe `S01 | read | "verbatim quote" | what you got` lines into `ledger.py fill <this ledger>`. -->

## Conditions

<!-- Only when adopting a concept or a method.
     - [x] C1 | condition: … | from: S02 | where: <which part of the result satisfies it> -->

## Conflicts

<!-- Places where sources disagree. If there are none, keep `- none`.
     - <what differs> | side: S07 | why: <why that side is right now> -->

- none

## What changed after looking

## Roots

<!-- - R1 | part: <a major part of the result> | root: S02, S05
     For a part that did not come from any source: root: mine -->

## Deferred

- none

## Verification

- Who:
- Lines re-opened:
- Found:
""",
}

MSG = {
    "ko": {
        "dup": "{id}: 같은 번호가 두 번 나온다",
        "no_what": "{id}: 무엇을 보는지(무엇)가 없다",
        "no_plan": "{id}: 계획한 깊이(훑음 · 읽음 · 뜯어봄)가 없다",
        "pending": "{id}: 아직 안 봤다. 보든지, [!] 로 바꾸고 까닭을 적는다",
        "no_why": "{id}: 못 본 까닭이 없다",
        "no_done": "{id}: 실제로 본 깊이(한 것)가 없다",
        "weak_evidence": "{id}: 증거에 다시 열 자리가 없다. 옮겨 적은 문장(따옴표)이나 줄 · 쪽 · 값(숫자)을 적는다",
        "no_lines": "「볼 것」에 줄이 하나도 없다",
        "cond_no_text": "{id}: 조건의 글이 없다",
        "cond_no_from": "{id}: 출처(읽은 「볼 것」의 번호)가 없다",
        "cond_bad_from": "{id}: 출처 {ref} 은(는) 본 줄이 아니다",
        "cond_no_where": "{id}: 결과물의 어디가 이 조건을 채우는지(어디)가 없다",
        "clash_no_side": "어긋난 곳 {n}: 어느 쪽을 따랐는지(따른 쪽)가 없다. 가리지 못했으면 `따른 쪽: 못 가림` 이라고 적고 보고에 올린다",
        "root_none": "{id}: 뿌리가 없다",
        "root_bad": "{id}: 뿌리 {ref} 은(는) 본 줄이 아니다",
        "root_skim": "{id}: 뿌리가 모두 훑음이다. 겉만 보고 지은 부분이다. 더 깊이 보든지, 보고에 그렇게 적는다",
        "roots_missing": "「결과물의 뿌리」에 줄이 없다. 결과물의 큰 부분마다 어느 줄에서 왔는지 적는다",
        "orig_missing": "{id}: 원문 {path} 을(를) 열 수 없다",
        "url_no_orig": "{id}: 주소를 {done}(으)로 적었는데 받아 둔 원문이 없다. `ledger.py fetch` 로 받아 두거나, 받을 수 없는 것이면 `원문: 없음(까닭)` 을 적는다",
        "quote_missing": "{id}: 따온 문장이 원문에 없다: 「{q}」. 글자 그대로 옮긴다. 다른 자료의 말이면 그 자료의 줄에 적는다",
        "need_quote": "{id}: 원문을 받아 둔 줄이다. 증거에 원문의 문장을 글자 그대로 하나 이상 옮긴다(따옴표)",
        "need_quote_file": "{id}: 「무엇」이 이 컴퓨터의 파일이라 그 파일이 원문이다. 증거에 그 파일의 문장을 글자 그대로 하나 이상 옮긴다(따옴표)",
        "file_missing": "{id}: 「무엇」이 파일 경로로 보이는데 그런 파일이 없다: {path}. 옮겼으면 경로를 고친다. 이 컴퓨터의 파일이 아니면 주소를 적거나, 무엇인지 말로 적는다",
        "front_only": "{id}: 따온 곳이 모두 원문의 앞쪽에 있다(가장 뒤가 {pct}% 자리). 끝까지 읽었으면 뒤쪽 절반에서도 하나 옮기고, 아니면 「한 것」을 훑음으로 고친다",
        "s_label": "장부의 수: ",
        "s_head": "볼 것 {total} — 뜯어봄 {dissect} · 읽음 {read} · 훑음 {skim} · 못 봄 {missed} · 아직 {pending}",
        "s_shallow": "계획보다 얕게 {n}",
        "s_orig": "원문과 맞댄 줄 {lines} — 따온 곳 {total} 가운데 {ok} 맞음",
        "s_tail": " · 뒤쪽까지 따온 줄 {ok} / {need}",
        "s_short": " · 짧아서 뒤쪽을 묻지 않은 줄 {n}",
        "s_noorig": "원문 없이 읽음 {n}",
        "s_cond": "조건 {total} 가운데 {met} 채움",
        "s_clash": "어긋난 곳 {n}",
        "s_mine": "내가 지은 부분 {mine} / {total}",
        "s_skim": "훑기만 한 자료로 지은 부분 {n}",
        "s_deferred": "미룬 것 {n}",
        "flags": "걸리는 것 {n}:",
        "cant_read_ledger": "장부를 읽지 못했다: {e}",
        "cant_read": "읽지 못했다: {e}",
        "cant_read_list": "목록을 읽지 못했다: {e}",
        "no_sources_section": "장부에 「## 볼 것」 마디가 없다",
        "fill_unknown": "{id}: 장부의 「볼 것」에 없는 번호다",
        "fill_depth": "{id}: 둘째 칸에는 훑음 · 읽음 · 뜯어봄 · 못 봄 가운데 하나를 적는다",
        "fill_third": "{id}: 셋째 칸(증거, 못 봤으면 까닭)이 없다",
        "filled": "채운 줄 {n}",
        "not_filled": "채우지 못했다 — ",
        "nothing_to_fetch": "받을 주소가 없다. 주소를 주거나, 「볼 것」에 `- [ ] S01 | 무엇: <주소> | 계획: 읽음` 줄을 적는다",
        "not_http": "--   받지 않았다: http(s) 주소가 아니다 — {url}",
        "already": "{id}  이미 받았다  {origin}",
        "got_binary": "{id}  받음  {n}바이트  {origin}  — 글이 아니다. 따온 문장을 맞대려면 글로 바꾼 파일을 원문에 적는다",
        "got_text": "{id}  받음  {n}자  {origin}  — {title}",
        "failed": "{id}  받지 못했다: {why} — {url}",
        "totals": "받은 것 {got} · 못 받은 것 {failed} · 이미 있던 것 {already}",
        "links_head": "받은 쪽에 걸려 있고 아직 장부에 없는 같은 곳의 주소 {n}개 (목록: {path}):",
        "links_more": "  … 그 밖에 {n}개",
        "links_next": "모두 이어서 받으려면: ledger.py fetch {ledger} --list {path}",
        "links_none": "받은 쪽에 걸린 같은 곳의 주소는 모두 장부에 있다.",
        "read_hint": "읽을 때는 {dir} 의 .txt 를 연다(.html 은 받은 그대로다).",
        "exists": "이미 있다: {path}",
        "too_big": "너무 크다({n}MB 를 넘는다)",
    },
    "en": {
        "dup": "{id}: the same id appears twice",
        "no_what": "{id}: missing `what` (what to look at)",
        "no_plan": "{id}: missing `plan` (skim · read · dissect)",
        "pending": "{id}: not looked at yet. Look at it, or change it to [!] and say why",
        "no_why": "{id}: missing `why` (why it could not be seen)",
        "no_done": "{id}: missing `done` (the depth actually reached)",
        "weak_evidence": "{id}: the evidence gives nothing to re-open. Add a verbatim quote (in quotes) or a line · page · value (a number)",
        "no_lines": "No lines under Sources",
        "cond_no_text": "{id}: missing `condition`",
        "cond_no_from": "{id}: missing `from` (the Sources ids it was read in)",
        "cond_bad_from": "{id}: `from` {ref} is not a line that was seen",
        "cond_no_where": "{id}: missing `where` (which part of the result satisfies it)",
        "clash_no_side": "Conflict {n}: missing `side` (which one you followed). If you could not tell, write `side: undecided` and put it in the report",
        "root_none": "{id}: missing `root`",
        "root_bad": "{id}: root {ref} is not a line that was seen",
        "root_skim": "{id}: every root is a skim. This part was built on the surface only. Look deeper, or say so in the report",
        "roots_missing": "No lines under Roots. For each major part of the result, say which lines it came from",
        "orig_missing": "{id}: cannot open the original {path}",
        "url_no_orig": "{id}: marked `{done}` for a URL, but no original was saved. Save it with `ledger.py fetch`, or if it cannot be saved write `original: none(reason)`",
        "quote_missing": "{id}: quote not found in the original: \"{q}\". Copy it verbatim. If it comes from another source, put it on that source's line",
        "need_quote": "{id}: this line has a saved original. Put at least one sentence copied verbatim from it in the evidence (in quotes)",
        "need_quote_file": "{id}: `what` is a file on this machine, so that file is the original. Put at least one sentence copied verbatim from it in the evidence (in quotes)",
        "file_missing": "{id}: `what` looks like a file path, but there is no such file: {path}. If it moved, fix the path. If it is not a file on this machine, write its web address, or say in words what it is",
        "front_only": "{id}: every quote is from the front of the original (the furthest ends at {pct}%). If you read to the end, add one from the back half; if not, change `done` to skim",
        "s_label": "Ledger: ",
        "s_head": "{total} {sources} — {dissect} dissected · {read} read · {skim} skimmed · {missed} missed · {pending} pending",
        "s_shallow": "shallower than planned {n}",
        "s_orig": "checked against originals: {lines} {lines_word} — {ok} of {total} quotes found",
        "s_tail": " · quoted from the back half {ok} / {need}",
        "s_short": " · too short to ask {n}",
        "s_noorig": "read without an original {n}",
        "s_cond": "conditions {met} of {total} met",
        "s_clash": "conflicts {n}",
        "s_mine": "my own parts {mine} / {total}",
        "s_skim": "built on skims only {n}",
        "s_deferred": "deferred {n}",
        "flags": "Flagged {n}:",
        "cant_read_ledger": "Could not read the ledger: {e}",
        "cant_read": "Could not read: {e}",
        "cant_read_list": "Could not read the list: {e}",
        "no_sources_section": "The ledger has no `## Sources` section",
        "fill_unknown": "{id}: no such id under Sources",
        "fill_depth": "{id}: the second column must be one of skim · read · dissect · missed",
        "fill_third": "{id}: missing the third column (evidence; or the reason, if missed)",
        "filled": "Filled {n} {lines_word}",
        "not_filled": "Not filled — ",
        "nothing_to_fetch": "Nothing to fetch. Pass URLs, or add `- [ ] S01 | what: <url> | plan: read` lines under Sources",
        "not_http": "--   skipped: not an http(s) URL — {url}",
        "already": "{id}  already saved  {origin}",
        "got_binary": "{id}  saved  {n} bytes  {origin}  — not text. To have quotes checked, point `original` at a text version",
        "got_text": "{id}  saved  {n} chars  {origin}  — {title}",
        "failed": "{id}  failed: {why} — {url}",
        "totals": "saved {got} · failed {failed} · already there {already}",
        "links_head": "{n} same-site {links_word} on the saved pages {are} not in the ledger yet (list: {path}):",
        "links_more": "  … and {n} more",
        "links_next": "To fetch them all: ledger.py fetch {ledger} --list {path}",
        "links_none": "Every same-site link on the saved pages is already in the ledger.",
        "read_hint": "Read the .txt files in {dir} (.html is the page as received).",
        "exists": "Already exists: {path}",
        "too_big": "too large (over {n} MB)",
    },
}


def default_lang():
    lang = os.environ.get("DEEPDIVE_LANG", "").strip().lower()
    return lang if lang in LANGS else "en"


def lang_of(text):
    """The language of a ledger: decided by its section headings, then by whether it has Korean in it."""
    if KO_HEAD.search(text):
        return "ko"
    if EN_HEAD.search(text):
        return "en"
    return "ko" if HANGUL.search(text) else "en"


def say(lang, key, **kw):
    return MSG[lang][key].format(**kw)


def nouns(lines=None, sources=None, links=None):
    """English singular or plural for the counts that appear in sentences. Korean ignores these fields."""
    out = {}
    if lines is not None:
        out["lines_word"] = "line" if lines == 1 else "lines"
    if sources is not None:
        out["sources"] = "source" if sources == 1 else "sources"
    if links is not None:
        out["links_word"], out["are"] = ("link", "is") if links == 1 else ("links", "are")
    return out


def split_sections(text):
    """Collect the lines under each `## ` heading. Comments (<!-- -->) are dropped."""
    sections = {}
    current = None
    for line in COMMENT.sub("", text).splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            sections.setdefault(current, [])
        elif line.startswith("# "):
            current = None
        elif current is not None:
            sections[current].append(line)
    return sections


def find(sections, which):
    """The lines of a machine-read section, under either its Korean or its English heading."""
    prefixes = SECTION.get(which, (which,))
    for name, lines in sections.items():
        if any(name.lower().startswith(p.lower()) for p in prefixes):
            return lines
    return None


def canon_key(key):
    key = "".join(key.split())
    return KEY_EN.get(key.lower(), key)


def fields(rest):
    """Read `what: a | plan: read` (or `무엇: a | 계획: 읽음`) into {"무엇": "a", "계획": "읽음"-or-"read"}."""
    out = {}
    for part in (rest or "").split("|"):
        key, sep, value = part.partition(":")
        if sep:
            out[canon_key(key)] = value.strip()
    return out


def depth_value(value):
    """`read` -> 읽음. Unknown values come back unchanged (and are then flagged)."""
    v = "".join(value.split())
    return DEPTH_EN.get(v.lower(), v)


def is_none(value):
    return value.strip(" .").lower() in NONE_WORDS


def ids(value):
    return [t for t in re.split(r"[,\s·]+", value.strip()) if t]


def is_evidence(value):
    v = value.strip()
    if len(v) < 6:
        return False
    return bool(QUOTED.search(v)) or any(ch.isdigit() for ch in v)


# ---------- checking quotes against the original ----------

def squash(s):
    """The form used for matching: no whitespace, no emphasis marks, curly quotes straightened."""
    s = unicodedata.normalize("NFC", s)
    s = s.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    return re.sub(r"[\s*`]+", "", s)


def quotes_in(value):
    """The quotes in an evidence field that will be checked. A quote with a gap (…) is checked piece by piece."""
    out = []
    for m in CHECKED.finditer(value):
        inner = next(g for g in m.groups() if g is not None)
        for piece in GAP.split(inner):
            if len(squash(piece)) >= MIN_QUOTE:
                out.append(piece.strip())
    return out


def load_text(path):
    """Read a text file whole: ("ok", text) · ("missing", None) · ("binary", None) · ("big", None)."""
    try:
        with open(path, "rb") as f:
            data = f.read(MAX_TEXT + 1)
    except OSError:
        return "missing", None
    if len(data) > MAX_TEXT:
        return "big", None
    if b"\x00" in data[:4096]:
        return "binary", None
    return "ok", data.decode("utf-8", "replace")


def bare(what):
    """`what` without surrounding space, and without a pair of backticks around it (`src/app.py` is a path written as code)."""
    w = what.strip()
    if len(w) > 2 and w[0] == w[-1] == "`":
        w = w[1:-1].strip()
    return w


def local_candidates(what, base):
    """Where `what` may be on this machine: as written (from the current folder), from the ledger's folder, and from
    the folder that holds .deepdive/ (two up from the ledger's folder)."""
    what = os.path.expanduser(bare(what))
    if not what or "://" in what or len(what) > 300:
        return []
    return [what] if os.path.isabs(what) else [what, os.path.join(base, what), os.path.join(base, "..", "..", what)]


def local_file(what, base):
    """If `what` names a file on this machine, return its path: that file is the line's own original."""
    for c in local_candidates(what, base):
        if os.path.isfile(c):
            return c
    return None


# What a path to a file has: a folder separator and a file extension. What it does not have: spaces, patterns, quotes,
# or a line reference at the end (file.py:40, :40–88, :40~88, :L40, :40,88, #L40-L88), which names a part of a file.
NOT_A_PATH = re.compile(r"[*?\[\]{}<>|\"'`「」『』]")
LINE_REF = re.compile(r"(?::L?\d|#L?\d)[^/\\]*$")
EXTENSION = re.compile(r"\.[A-Za-z][A-Za-z0-9]{0,7}$")


def looks_like_path(what):
    """Is `what` nothing but a path to a file? Then a missing file is flagged. Names such as Node.js, net/http, TCP/IP
    or README.md alone are not taken for paths: they could be anything."""
    w = bare(what)
    if not w or "://" in w or any(ch.isspace() for ch in w) or NOT_A_PATH.search(w) or LINE_REF.search(w):
        return False
    return ("/" in w or "\\" in w) and bool(EXTENSION.search(w))


def check_line(ident, f, done, base, stats, problems, lang):
    """Check the evidence of one seen line against that line's original: the saved one named in `original`, or the
    file on this machine named in `what`. Both are held to the same rules."""
    what = f.get("무엇", "")
    origin = f.get("원문", "").strip()
    if origin.lower().startswith(("없음", "none")):
        if done in DEEP:
            stats["no_origin"] += 1
        return
    if origin:
        need = "need_quote"
        if base is None:
            return
        texts = []
        for p in [p for p in re.split(r"\s*[,·]\s*", origin) if p]:
            status, t = load_text(p if os.path.isabs(p) else os.path.join(base, p))
            if status == "missing":
                problems.append(say(lang, "orig_missing", id=ident, path=p))
            elif status == "ok":
                texts.append(t)
        if not texts:
            return
        text = "\n".join(texts)
    else:
        if done in DEEP and WEB.match(what):
            problems.append(say(lang, "url_no_orig", id=ident, done=DEPTH_OUT[lang][done]))
        if base is None:
            return
        path = local_file(what, base)
        if not path:
            if looks_like_path(what) and not any(os.path.exists(c) for c in local_candidates(what, base)):
                problems.append(say(lang, "file_missing", id=ident, path=bare(what)))
            return
        status, text = load_text(path)
        if status != "ok":
            return
        need = "need_quote_file"

    hay = squash(text)
    quotes = quotes_in(f.get("증거", ""))
    stats["orig_lines"] += 1
    stats["quote_total"] += len(quotes)
    furthest = 0.0
    missing = 0
    for q in quotes:
        needle = squash(q)
        at = hay.find(needle)
        if at < 0:
            missing += 1
            problems.append(say(lang, "quote_missing", id=ident, q=q if len(q) <= 40 else q[:40] + "…"))
        else:
            stats["quote_ok"] += 1
            furthest = max(furthest, (at + len(needle)) / float(max(1, len(hay))))
    if done not in DEEP:
        return
    if not quotes:
        problems.append(say(lang, need, id=ident))
        return
    if len(hay) < MIN_ORIGINAL:
        stats["tail_short"] += 1
        return
    stats["tail_need"] += 1
    if missing:
        return
    if furthest >= 0.5:
        stats["tail_ok"] += 1
    else:
        problems.append(say(lang, "front_only", id=ident, pct=int(furthest * 100)))


def analyze(text, base=None):
    """Read a ledger and return its counts and what is flagged. `base` is the ledger's folder (where originals are looked up)."""
    lang = lang_of(text)
    sections = split_sections(text)
    problems = []
    seen = {}  # id -> "x" (seen) · " " (pending) · "!" (missed)
    depth_of = {}  # id of a seen line -> depth actually reached
    by_depth = {d: 0 for d in DEPTHS}
    missed = pending = shallower = 0
    stats = {"orig_lines": 0, "quote_total": 0, "quote_ok": 0, "tail_need": 0, "tail_ok": 0, "tail_short": 0, "no_origin": 0}

    for line in find(sections, "sources") or []:
        m = ITEM.match(line)
        if not m:
            continue
        mark, ident, f = m.group(1).lower(), m.group(2), fields(m.group(3))
        if ident in seen:
            problems.append(say(lang, "dup", id=ident))
        seen[ident] = mark
        if not f.get("무엇"):
            problems.append(say(lang, "no_what", id=ident))
        plan = depth_value(f.get("계획", ""))
        if plan not in DEPTHS:
            problems.append(say(lang, "no_plan", id=ident))
        if mark == " ":
            pending += 1
            problems.append(say(lang, "pending", id=ident))
        elif mark == "!":
            missed += 1
            if not f.get("까닭"):
                problems.append(say(lang, "no_why", id=ident))
        else:
            done = depth_value(f.get("한것", ""))
            if done not in DEPTHS:
                problems.append(say(lang, "no_done", id=ident))
            else:
                by_depth[done] += 1
                depth_of[ident] = done
                if plan in DEPTHS and DEPTHS.index(done) < DEPTHS.index(plan):
                    shallower += 1
            if not is_evidence(f.get("증거", "")):
                problems.append(say(lang, "weak_evidence", id=ident))
            check_line(ident, f, done, base, stats, problems, lang)

    if not seen:
        problems.append(say(lang, "no_lines"))

    cond_total = cond_met = 0
    for line in find(sections, "conditions") or []:
        m = ITEM.match(line)
        if not m:
            continue
        mark, ident, f = m.group(1).lower(), m.group(2), fields(m.group(3))
        cond_total += 1
        if not f.get("조건"):
            problems.append(say(lang, "cond_no_text", id=ident))
        refs = ids(f.get("출처", ""))
        if not refs:
            problems.append(say(lang, "cond_no_from", id=ident))
        for r in refs:
            if seen.get(r) != "x":
                problems.append(say(lang, "cond_bad_from", id=ident, ref=r))
        if mark == "x":
            cond_met += 1
            if not f.get("어디"):
                problems.append(say(lang, "cond_no_where", id=ident))

    clash = None
    lines = find(sections, "conflicts")
    if lines is not None:
        clash = 0
        for line in lines:
            m = BULLET.match(line)
            if not m or is_none(m.group(1)):
                continue
            clash += 1
            f = fields(m.group(1))
            if not f.get("따른쪽"):
                problems.append(say(lang, "clash_no_side", n=clash))

    root_total = root_mine = root_skim = 0
    for line in find(sections, "roots") or []:
        m = ROW.match(line)
        if not m:
            continue
        ident, f = m.group(1), fields(m.group(2))
        root_total += 1
        src = f.get("뿌리", "")
        if not src:
            problems.append(say(lang, "root_none", id=ident))
        elif "지음" in src or MINE.match(src):
            root_mine += 1
        else:
            refs = ids(src)
            unseen = [r for r in refs if seen.get(r) != "x"]
            for r in unseen:
                problems.append(say(lang, "root_bad", id=ident, ref=r))
            if refs and not unseen and all(depth_of.get(r) == "훑음" for r in refs):
                root_skim += 1
                problems.append(say(lang, "root_skim", id=ident))
    if depth_of and not root_total:
        problems.append(say(lang, "roots_missing"))

    deferred = None
    lines = find(sections, "deferred")
    if lines is not None:
        deferred = 0
        for line in lines:
            m = BULLET.match(line)
            if m and not is_none(m.group(1)):
                deferred += 1

    result = {
        "lang": lang,
        "total": len(seen),
        "by_depth": by_depth,
        "missed": missed,
        "pending": pending,
        "shallower": shallower,
        "cond_total": cond_total,
        "cond_met": cond_met,
        "clash": clash,
        "root_total": root_total,
        "root_mine": root_mine,
        "root_skim": root_skim,
        "deferred": deferred,
        "problems": problems,
    }
    result.update(stats)
    return result


def summary(r):
    """The one line that goes into the report, as is."""
    lang = r.get("lang", "ko")
    parts = [say(lang, "s_head", total=r["total"], dissect=r["by_depth"]["뜯어봄"], read=r["by_depth"]["읽음"],
                 skim=r["by_depth"]["훑음"], missed=r["missed"], pending=r["pending"], **nouns(sources=r["total"]))]
    if r["shallower"]:
        parts.append(say(lang, "s_shallow", n=r["shallower"]))
    if r.get("orig_lines"):
        part = say(lang, "s_orig", lines=r["orig_lines"], total=r["quote_total"], ok=r["quote_ok"], **nouns(lines=r["orig_lines"]))
        if r.get("tail_need"):
            part += say(lang, "s_tail", ok=r["tail_ok"], need=r["tail_need"])
        if r.get("tail_short"):
            part += say(lang, "s_short", n=r["tail_short"])
        parts.append(part)
    if r.get("no_origin"):
        parts.append(say(lang, "s_noorig", n=r["no_origin"]))
    if r["cond_total"]:
        parts.append(say(lang, "s_cond", total=r["cond_total"], met=r["cond_met"]))
    if r.get("clash"):
        parts.append(say(lang, "s_clash", n=r["clash"]))
    if r["root_total"]:
        parts.append(say(lang, "s_mine", mine=r["root_mine"], total=r["root_total"]))
    if r["root_skim"]:
        parts.append(say(lang, "s_skim", n=r["root_skim"]))
    if r["deferred"] is not None:
        parts.append(say(lang, "s_deferred", n=r["deferred"]))
    return say(lang, "s_label") + " | ".join(parts)


def report(text, ledger):
    """Print the count line and what is flagged. Returns 1 if anything is flagged."""
    r = analyze(text, os.path.dirname(os.path.abspath(ledger)))
    print(summary(r))
    if r["problems"]:
        print(say(r["lang"], "flags", n=len(r["problems"])))
        for p in r["problems"]:
            print("- " + p)
        return 1
    return 0


def cmd_count(args):
    try:
        with open(args.ledger, encoding="utf-8-sig") as f:
            text = f.read()
    except OSError as e:
        print(say(default_lang(), "cant_read_ledger", e=e), file=sys.stderr)
        return 2
    return report(text, args.ledger)


FILLED = ("한것", "증거", "얻은것", "까닭")  # the fields `fill` writes; if a line already has them, they are replaced


def cmd_fill(args):
    """Take `id | depth | evidence | got` lines, fill those Sources lines in one go, then count."""
    try:
        with open(args.ledger, encoding="utf-8-sig") as f:
            lines = f.read().split("\n")
        if args.notes:
            with open(args.notes, encoding="utf-8-sig") as f:
                notes = f.read()
        else:
            notes = sys.stdin.read()
    except OSError as e:
        print(say(default_lang(), "cant_read", e=e), file=sys.stderr)
        return 2
    lang = lang_of("\n".join(lines))
    key = KEY_OUT[lang]
    start, end, items = watch_section(lines)
    if start is None:
        print(say(lang, "no_sources_section"), file=sys.stderr)
        return 2
    where = {ident: index for index, mark, ident, f in items}
    filled, wrong = 0, []
    for note in notes.splitlines():
        note = note.strip()
        if not note or note.startswith("#"):
            continue
        parts = [p.strip() for p in note.split("|")]
        ident = parts[0].lstrip("-* ").strip()
        raw = "".join(parts[1].split()) if len(parts) > 1 else ""
        depth = depth_value(raw)
        missed = raw.lower() in MISSED
        if ident not in where:
            wrong.append(say(lang, "fill_unknown", id=ident or note[:20]))
            continue
        if depth not in DEPTHS and not missed:
            wrong.append(say(lang, "fill_depth", id=ident))
            continue
        if len(parts) < 3 or not parts[2]:
            wrong.append(say(lang, "fill_third", id=ident))
            continue
        index = where[ident]
        m = re.match(r"^(\s*[-*]\s+)\[[ xX!]\]\s+", lines[index])
        kept = [c.strip() for c in lines[index].split("|")[1:] if canon_key(c.partition(":")[0]) not in FILLED]
        if missed:
            new = ["%s: %s" % (key["까닭"], parts[2])]
            mark = "!"
        else:
            new = ["%s: %s" % (key["한것"], DEPTH_OUT[lang][depth]), "%s: %s" % (key["증거"], parts[2])]
            if len(parts) > 3 and parts[3]:
                new.append("%s: %s" % (key["얻은것"], " / ".join(c for c in parts[3:] if c)))
            mark = "x"
        lines[index] = "%s[%s] %s | %s" % (m.group(1), mark, ident, " | ".join(kept + new))
        filled += 1
    text = "\n".join(lines)
    tmp = os.path.abspath(args.ledger) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, os.path.abspath(args.ledger))
    print(say(lang, "filled", n=filled, **nouns(lines=filled)))
    for w in wrong:
        print(say(lang, "not_filled") + w)
    code = report(text, args.ledger)
    return 1 if wrong else code


# ---------- saving originals ----------

SKIP_TAGS = {"script", "style", "noscript", "template", "svg"}
BLOCK_TAGS = {
    "p", "div", "section", "article", "main", "header", "footer", "nav", "aside", "ul", "ol", "table",
    "h1", "h2", "h3", "h4", "h5", "h6", "pre", "blockquote", "dl", "figure", "figcaption", "form",
    "hr", "details", "summary",
}
LINE_TAGS = {"li", "tr", "dt", "dd", "br", "option"}  # a new line only: list items and table rows stay close together


class PageReader(html.parser.HTMLParser):
    """Pull the reading text, the title and the links out of HTML. If there is a <main> or an <article>, only its text is the reading text."""

    def __init__(self):
        html.parser.HTMLParser.__init__(self, convert_charrefs=True)
        self.title = []
        self.links = []
        self.whole = []
        self.core = []
        self._skip = self._core = self._pre = 0
        self._in_title = False

    def _put(self, s):
        self.whole.append(s)
        if self._core:
            self.core.append(s)

    def handle_starttag(self, tag, attrs):
        if tag in SKIP_TAGS:
            self._skip += 1
            return
        if self._skip:
            return
        if tag == "title":
            self._in_title = True
            return
        if tag in ("main", "article"):
            self._core += 1
        if tag == "pre":
            self._pre += 1
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href.strip())
        if tag in ("td", "th"):
            self._put("\t")
        elif tag in LINE_TAGS:
            self._put("\n")
        elif tag in BLOCK_TAGS:
            self._put("\n\n")

    def handle_endtag(self, tag):
        if tag in SKIP_TAGS:
            self._skip = max(0, self._skip - 1)
            return
        if self._skip:
            return
        if tag == "title":
            self._in_title = False
            return
        if tag in BLOCK_TAGS:
            self._put("\n\n")
        if tag == "pre":
            self._pre = max(0, self._pre - 1)
        if tag in ("main", "article"):
            self._core = max(0, self._core - 1)

    def handle_data(self, data):
        if self._skip:
            return
        if self._in_title:
            self.title.append(data)
            return
        if not self._pre:
            data = re.sub(r"\s+", " ", data)
            if not self.whole or self.whole[-1].endswith(("\n", "\t")):
                data = data.lstrip(" ")
            if not data:
                return
        self._put(data)


def tidy(parts):
    lines = [ln.rstrip(" \t") for ln in "".join(parts).split("\n")]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip("\n")
    return text + "\n" if text else ""


def decode(data, content_type):
    names = []
    m = re.search(r"charset=([\w.-]+)", content_type or "", re.I)
    if m:
        names.append(m.group(1))
    m = re.search(br"<meta[^>]+charset=[\"']?([\w.-]+)", data[:4096], re.I)
    if m:
        names.append(m.group(1).decode("ascii", "replace"))
    for name in names + ["utf-8"]:
        try:
            return data.decode(name)
        except (LookupError, UnicodeDecodeError):
            continue
    return data.decode("utf-8", "replace")


def read_page(data, content_type):
    """Turn received bytes into (kind, reading text, title, links). kind is html · text · binary."""
    if b"\x00" in data[:4096]:
        return "binary", "", "", []
    text = decode(data, content_type)
    head = text[:1024].lstrip().lower()
    if "html" in (content_type or "").lower() or head.startswith("<!doctype html") or head.startswith("<html"):
        reader = PageReader()
        try:
            reader.feed(text)
            reader.close()
        except Exception:  # broken HTML: use what was read so far
            pass
        body = tidy(reader.core) or tidy(reader.whole)
        return "html", body, " ".join("".join(reader.title).split()), reader.links
    return "text", text.replace("\r\n", "\n"), "", []


def download(url, timeout=20):
    """Fetch a URL. Returns (final url, content type, bytes)."""
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "text/html,text/plain,*/*;q=0.8"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("too large")
        return resp.geturl(), resp.headers.get("Content-Type", ""), data


def why_failed(e, lang):
    if isinstance(e, urllib.error.HTTPError):
        return "HTTP %d" % e.code
    if isinstance(e, urllib.error.URLError):
        return str(e.reason)
    if isinstance(e, ValueError) and str(e) == "too large":
        return say(lang, "too_big", n=MAX_BYTES // (1024 * 1024))
    return str(e) or e.__class__.__name__


def url_key(url):
    return urllib.parse.urldefrag(url.strip())[0].rstrip("/")


def comment_mask(lines):
    """For each line: is it inside a comment (<!-- -->)?"""
    mask, inside = [], False
    for line in lines:
        if inside:
            mask.append(True)
            if "-->" in line:
                inside = False
        elif "<!--" in line:
            mask.append(True)
            inside = "-->" not in line.split("<!--", 1)[1]
        else:
            mask.append(False)
    return mask


def watch_section(lines):
    """The Sources section: (heading line, end line, [(line number, mark, id, fields)])."""
    start = end = None
    for i, line in enumerate(lines):
        if start is None:
            if line.startswith("## ") and any(line[3:].strip().lower().startswith(p.lower()) for p in SECTION["sources"]):
                start = i
        elif line.startswith("## ") or line.startswith("# "):
            end = i
            break
    if start is None:
        return None, None, []
    if end is None:
        end = len(lines)
    mask = comment_mask(lines)
    items = []
    for i in range(start + 1, end):
        m = None if mask[i] else ITEM.match(lines[i])
        if m:
            items.append((i, m.group(1).lower(), m.group(2), fields(m.group(3))))
    return start, end, items


def next_id(used):
    numbers = [int(m.group(1)) for m in (re.match(r"^S(\d+)$", u) for u in used) if m]
    widths = [len(m.group(1)) for m in (re.match(r"^S(\d+)$", u) for u in used) if m]
    n = max(numbers) + 1 if numbers else 1
    return "S%0*d" % (max(widths + [2]), n)


def cmd_fetch(args):
    ledger = os.path.abspath(args.ledger)
    try:
        with open(ledger, encoding="utf-8-sig") as f:
            lines = f.read().split("\n")
    except OSError as e:
        print(say(default_lang(), "cant_read_ledger", e=e), file=sys.stderr)
        return 2
    lang = lang_of("\n".join(lines))
    key = KEY_OUT[lang]
    start, end, items = watch_section(lines)
    if start is None:
        print(say(lang, "no_sources_section"), file=sys.stderr)
        return 2
    plan = depth_value(args.plan) if args.plan else "읽음"
    if plan not in DEPTHS:
        plan = "읽음"

    urls = list(args.urls)
    if args.list:
        try:
            with open(args.list, encoding="utf-8-sig") as f:
                urls += [ln.strip() for ln in f if ln.strip() and not ln.lstrip().startswith("#")]
        except OSError as e:
            print(say(lang, "cant_read_list", e=e), file=sys.stderr)
            return 2
    by_url = {}
    for index, mark, ident, f in items:
        if WEB.match(f.get("무엇", "")):
            by_url.setdefault(url_key(f["무엇"]), (index, mark, ident, f))
    if not urls:  # no URLs given: fetch the ones that have a line but no original yet
        urls = [f["무엇"] for index, mark, ident, f in items if mark == " " and WEB.match(f.get("무엇", "")) and not f.get("원문")]
        if not urls:
            print(say(lang, "nothing_to_fetch"), file=sys.stderr)
            return 1

    folder = os.path.dirname(ledger)
    sources = os.path.join(folder, "sources")
    os.makedirs(sources, exist_ok=True)
    used = [ident for index, mark, ident, f in items]
    new_lines = []
    found_links = []
    got = failed = already = 0
    done_keys = set()
    last_host = None

    for url in urls:
        url = url.strip().replace("|", "%7C")
        k = url_key(url)
        if k in done_keys:
            continue
        done_keys.add(k)
        if not WEB.match(url):
            failed += 1
            print(say(lang, "not_http", url=url))
            continue
        existing = by_url.get(k)
        if existing and existing[3].get("원문"):
            already += 1
            print(say(lang, "already", id=existing[2], origin=existing[3]["원문"]))
            continue
        ident = existing[2] if existing else next_id(used)
        if not existing:
            used.append(ident)
        name = re.sub(r"[^\w.-]", "_", ident)
        host = urllib.parse.urlsplit(url).hostname or ""
        if host == last_host and host not in ("127.0.0.1", "localhost", "::1"):
            time.sleep(0.3)  # do not hammer the same site
        last_host = host
        origin = None
        try:
            final, ctype, data = download(url)
            kind, body, title, links = read_page(data, ctype)
            if kind == "binary":
                ext = re.sub(r"[^a-z0-9]", "", os.path.splitext(urllib.parse.urlsplit(final).path)[1].lower())[:5] or "bin"
                origin = "sources/%s.%s" % (name, ext)
                with open(os.path.join(folder, origin), "wb") as f:
                    f.write(data)
                print(say(lang, "got_binary", id=ident, n=format(len(data), ","), origin=origin))
            else:
                if kind == "html":
                    with open(os.path.join(sources, name + ".html"), "wb") as f:
                        f.write(data)
                origin = "sources/%s.txt" % name
                with open(os.path.join(folder, origin), "w", encoding="utf-8") as f:
                    f.write(body)
                print(say(lang, "got_text", id=ident, n=format(len(body), ","), origin=origin, title=title or url))
                for href in links:
                    full = urllib.parse.urldefrag(urllib.parse.urljoin(final, href))[0]
                    if WEB.match(full) and urllib.parse.urlsplit(full).netloc == urllib.parse.urlsplit(final).netloc:
                        found_links.append(full)
            got += 1
        except Exception as e:  # a failed fetch only leaves the line; what to do next is the worker's call
            failed += 1
            print(say(lang, "failed", id=ident, why=why_failed(e, lang), url=url))
        if existing:
            if origin:
                lines[existing[0]] = lines[existing[0]].rstrip() + " | %s: %s" % (key["원문"], origin)
        else:
            line = "- [ ] %s | %s: %s | %s: %s" % (ident, key["무엇"], url, key["계획"], DEPTH_OUT[lang][plan])
            new_lines.append(line + (" | %s: %s" % (key["원문"], origin) if origin else ""))
            by_url[k] = (None, " ", ident, {"무엇": url, "원문": origin or ""})

    if new_lines:
        real = [index for index, mark, ident, f in items]
        if real:
            at = max(real) + 1
            lines[at:at] = new_lines
        else:
            at = end
            while at > start + 1 and not lines[at - 1].strip():
                at -= 1
            lines[at:at] = [""] + new_lines
    tmp = ledger + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    os.replace(tmp, ledger)

    print(say(lang, "totals", got=got, failed=failed, already=already))
    rest, seen_keys = [], set(by_url)
    for full in found_links:
        k = url_key(full)
        if k not in seen_keys:
            seen_keys.add(k)
            rest.append(full)
    links_path = os.path.join(sources, "links.txt")
    with open(links_path, "w", encoding="utf-8") as f:
        f.write("".join(u + "\n" for u in rest))
    if rest:
        print(say(lang, "links_head", n=len(rest), path=links_path, **nouns(links=len(rest))))
        for u in rest[:100]:
            print("  " + u)
        if len(rest) > 100:
            print(say(lang, "links_more", n=len(rest) - 100))
        print(say(lang, "links_next", ledger=args.ledger, path=links_path))
    elif got:
        print(say(lang, "links_none"))
    if got:
        print(say(lang, "read_hint", dir=sources))
    return 1 if failed else 0


def cmd_init(args):
    lang = args.lang or default_lang()
    name = re.sub(r"[\s/\\]+", "-", args.name.strip()).strip("-") or "work"
    folder = os.path.join(args.dir, "%s-%s" % (datetime.date.today().strftime("%Y%m%d"), name))
    path = os.path.join(folder, "ledger.md")
    if os.path.exists(path):
        print(say(lang, "exists", path=path), file=sys.stderr)
        return 1
    os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(TEMPLATE[lang].replace("{name}", args.name.strip()))
    print(path)
    return 0


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="deepdive ledger: create it, save originals, fill it, count it.")
    sub = parser.add_subparsers(dest="command")
    p_init = sub.add_parser("init", help="create a ledger file")
    p_init.add_argument("name", help="a short name for the task")
    p_init.add_argument("--dir", default=".deepdive", help="where to put the ledger (default: .deepdive)")
    p_init.add_argument("--lang", choices=LANGS, help="language of the ledger: en or ko (default: $DEEPDIVE_LANG, else en)")
    p_init.set_defaults(func=cmd_init)
    p_fetch = sub.add_parser("fetch", help="save originals into sources/ and add lines under Sources")
    p_fetch.add_argument("ledger", help="path to the ledger file")
    p_fetch.add_argument("urls", nargs="*", help="URLs to fetch; with none, fetches the lines that have no original yet")
    p_fetch.add_argument("--list", help="a file with one URL per line")
    p_fetch.add_argument("--plan", choices=DEPTHS + sorted(DEPTH_EN), help="planned depth for new lines (default: read)")
    p_fetch.set_defaults(func=cmd_fetch)
    p_fill = sub.add_parser("fill", help="fill many Sources lines at once, then count")
    p_fill.add_argument("ledger", help="path to the ledger file")
    p_fill.add_argument("notes", nargs="?", help="a file of `id | depth | evidence | got` lines; stdin if omitted")
    p_fill.set_defaults(func=cmd_fill)
    p_count = sub.add_parser("count", help="print the one-line count and anything flagged")
    p_count.add_argument("ledger", help="path to the ledger file")
    p_count.set_defaults(func=cmd_count)
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 2
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
