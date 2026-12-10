# -*- coding: utf-8 -*-
"""Is a page ready to publish? Static checks a person would otherwise make by hand: the document head,
headings, images, links and buttons without names, form fields without labels, files that are not there,
what is loaded from other servers (and above all from the reference sites), text contrast of declared
colour pairs, responsiveness, and words left in from drafting.

No browser is needed; nothing is executed. Standard library only. Python 3.9+.
"""
import os
import re

from . import capture, css, cssval, dom, net

PLACEHOLDER = re.compile(r"lorem ipsum|dolor sit amet|\bTODO\b|\bTBD\b|\bFIXME\b|\{\{[^}]*\}\}|example\.(?:com|org)|placeholder text|여기에 (?:제목|내용|텍스트)|텍스트를 입력|내용을 입력", re.I)
REF_MARK = re.compile(r"/\*\s*@ref\b[^*]*\*/\s*", re.I)
DATA_REF = re.compile(r"\s+data-ref\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", re.I)
BIG_IMAGE = 600 * 1024
EXTERNAL = re.compile(r"^(https?:)?//", re.I)


def _luminance(hexcolor):
    h = hexcolor.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a, b):
    la, lb = _luminance(a), _luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def _solid(value, variables):
    for reading in cssval.resolve(value, variables, limit=1):
        found = cssval.colors_in(reading)
        if len(found) == 1 and found[0].startswith("#"):
            return found[0]
    return None


def pages_in(paths):
    out = []
    for p in paths:
        p = os.path.abspath(os.path.expanduser(p))
        if os.path.isdir(p):
            for base, dirs, files in os.walk(p):
                dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("node_modules", "refs", "lift")]
                out.extend(os.path.join(base, f) for f in sorted(files) if f.lower().endswith((".html", ".htm")))
        elif os.path.isfile(p):
            out.append(p)
    return out


_STYLE_URL = re.compile(r"url\(\s*([\"']?)([^\"')]+)\1\s*\)", re.I)


def _srcset_urls(value):
    return [part.strip().split()[0] for part in (value or "").split(",") if part.strip()]


def audit_page(path, foreign_hosts=(), foreign_urls=()):
    """[(level, text)] for one HTML file. level: 'error' must be fixed before publishing, 'warn' should be looked at."""
    with open(path, "rb") as f:
        text = f.read().decode("utf-8", "replace")
    root = dom.parse(text)
    base = os.path.dirname(path)
    name = os.path.basename(path)
    found = []

    def add(level, message):
        found.append((level, "%s: %s" % (name, message)))

    html_el = root.find("html")
    if html_el is None or not (html_el.get("lang") or "").strip():
        add("error", "<html lang> 이 없다(읽어 주는 프로그램 · 번역 · 검색이 말을 모른다)")
    metas = root.find_all("meta")
    if not any(m.get("charset") or "charset" in (m.get("content") or "").lower() for m in metas):
        add("error", "<meta charset> 이 없다")
    if not any((m.get("name") or "").lower() == "viewport" for m in metas):
        add("error", "<meta name=\"viewport\"> 가 없다(휴대폰에서 줄어든 데스크톱 화면으로 뜬다)")
    title = root.find("title")
    if title is None or not title.text():
        add("error", "<title> 이 비었다")
    if not any((m.get("name") or "").lower() == "description" and (m.get("content") or "").strip() for m in metas):
        add("warn", "<meta name=\"description\"> 이 없다(검색 결과와 공유 미리보기의 설명)")
    h1 = root.find_all("h1")
    if len(h1) != 1:
        add("warn", "h1 이 %d개다(한 쪽에 하나가 보통이다)" % len(h1))
    last = 0
    for node in root.walk():
        if node.tag in dom.HEADINGS:
            level = int(node.tag[1])
            if last and level > last + 1:
                add("warn", "제목 단계를 건너뛴다: h%d 다음에 h%d (「%s」)" % (last, level, node.text(30)))
                break
            last = level
    no_alt = [n for n in root.find_all("img") if n.get("alt") is None]
    if no_alt:
        add("error", "alt 가 없는 그림 %d개(처음: %s). 꾸밈 그림이면 alt=\"\"" % (len(no_alt), no_alt[0].get("src", "?")[:60]))
    no_size = [n for n in root.find_all("img") if not (n.get("width") and n.get("height")) and "aspect-ratio" not in (n.get("style") or "")]
    if no_size:
        add("warn", "width · height 가 없는 그림 %d개(뜨는 동안 화면이 밀린다)" % len(no_size))
    dead = [n for n in root.find_all("a") if (n.get("href") or "").strip() in ("", "#", "javascript:void(0)", "javascript:;")]
    if dead:
        add("warn", "갈 곳이 없는 링크 %d개(href 가 비었거나 #)" % len(dead))

    def named(node):
        if (node.get("aria-label") or node.get("aria-labelledby") or node.get("title") or "").strip():
            return True
        if node.text():
            return True
        return any(n.tag == "img" and (n.get("alt") or "").strip() for n in node.walk()) or any(
            n.tag == "svg" and (n.get("aria-label") or n.find("title") is not None) for n in node.walk())

    nameless = [n for n in root.walk() if n.tag in ("a", "button") and not named(n)]
    if nameless:
        add("error", "이름이 없는 링크 · 버튼 %d개(아이콘만 있으면 aria-label 을 준다)" % len(nameless))
    labels_for = set(n.get("for") for n in root.find_all("label") if n.get("for"))
    unlabeled = []
    for n in root.find_all("input", "select", "textarea"):
        if (n.get("type") or "").lower() in ("hidden", "submit", "button", "reset", "image"):
            continue
        if n.get("id") in labels_for or (n.get("aria-label") or n.get("aria-labelledby") or n.get("title") or "").strip():
            continue
        if any(a.tag == "label" for a in n.ancestors()):
            continue
        unlabeled.append(n)
    if unlabeled:
        add("error", "이름표(label)가 없는 입력 칸 %d개" % len(unlabeled))

    externals, missing, big = [], [], []
    sheets = []
    for node in root.walk():
        values = [(attr, (node.get(attr) or "").strip()) for attr in ("src", "href", "poster", "data-src")]
        for attr in ("srcset", "data-srcset", "imagesrcset"):
            values += [(attr, u) for u in _srcset_urls(node.get(attr))]
        values += [("style", m.group(2).strip()) for m in _STYLE_URL.finditer(node.get("style") or "")]
        for attr, v in values:
            if not v or (node.tag == "a" and attr == "href") or v.startswith(("data:", "#", "mailto:", "tel:", "javascript:", "blob:")):
                continue
            if node.tag == "link" and not any(r in (node.get("rel") or "").lower() for r in ("stylesheet", "icon", "preload", "manifest", "apple-touch-icon")):
                continue
            if EXTERNAL.match(v):
                externals.append(v if not v.startswith("//") else "https:" + v)
                continue
            local = os.path.normpath(os.path.join(base, v.split("?")[0].split("#")[0]))
            if not os.path.exists(local):
                missing.append(v)
            elif node.tag in ("img", "source", "video") and os.path.getsize(local) > BIG_IMAGE:
                big.append("%s (%d KB)" % (v, os.path.getsize(local) // 1024))
            elif node.tag == "link" and "stylesheet" in (node.get("rel") or "").lower():
                with open(local, encoding="utf-8", errors="replace") as f:
                    sheets.append((v, f.read()))
        if node.tag == "style":
            sheets.append(("<style>", capture._own_text(node)))
    for label, sheet in sheets:
        for m in capture._URL_IN_CSS.finditer(sheet):
            url = m.group(1).strip("\"'")
            if EXTERNAL.match(url):
                externals.append(url)
            elif not url.startswith("data:") and label != "<style>":
                local = os.path.normpath(os.path.join(base, os.path.dirname(label), url.split("?")[0].split("#")[0]))
                if not os.path.exists(local):
                    missing.append(url)
    if missing:
        add("error", "없는 파일을 가리킨다: %s" % ", ".join(sorted(set(missing))[:6]))
    if big:
        add("warn", "큰 그림 %d개: %s — 줄이거나 webp · avif 로" % (len(big), ", ".join(big[:4])))
    hosts = sorted(set(net.host(u) for u in externals if net.host(u)))
    from_refs = sorted(h for h in hosts if any(h == f or h.endswith("." + f) or net.domain("https://" + h) == net.domain("https://" + f) for f in foreign_hosts))
    same_files = sorted(set(u for u in externals if net.url_key(u) in foreign_urls))
    if same_files:
        add("error", "참고처의 파일을 그대로 건다: %s%s — 사용자의 것으로 바꾸거나, 쓸 수 있는 것이면 직접 싣는다" % (
            ", ".join(same_files[:3]), " …" if len(same_files) > 3 else ""))
    if from_refs:
        add("error", "참고처의 서버에서 불러오는 것이 있다: %s — 그쪽 파일을 그대로 걸면 안 된다. 사용자의 것으로 바꾸거나 직접 싣는다" % ", ".join(from_refs))

    items = []
    for label, sheet in sheets:
        items.extend(css.parse(sheet))
    variables = capture.collect_variables(items)
    media = list(css.at_rules(items, ("media", "container")))
    fluid = any(re.search(r"clamp\(|min\(|max\(|vw\b|auto-fit|auto-fill|%", d.value) for s, r, c in css.walk_rules(items) for d in r.decls
                if d.prop in ("width", "max-width", "font-size", "grid-template-columns", "padding", "padding-inline", "flex-basis"))
    if sheets and not media and not fluid:
        add("warn", "@media 도 유동 값(clamp · % · vw · auto-fit)도 없다. 휴대폰 폭에서 어떻게 되는지 본다")
    important = sum(1 for s, r, c in css.walk_rules(items) for d in r.decls if d.important)
    if important > 10:
        add("warn", "!important 가 %d번 쓰였다" % important)
    for at in css.at_rules(items, ("font-face",)):
        if not any(d.prop == "font-display" for d in at.decls):
            add("warn", "@font-face 에 font-display 가 없다(글꼴을 받는 동안 글자가 안 보일 수 있다)")
            break
    low = []
    for selector, rule, chain in css.walk_rules(items):
        fg = bg = None
        for d in rule.decls:
            if d.prop == "color":
                fg = _solid(d.value, variables)
            elif d.prop in ("background-color", "background"):
                bg = _solid(d.value, variables)
        if fg and bg:
            ratio = contrast(fg, bg)
            if ratio < 4.5:
                low.append("%s (%s / %s = %.1f)" % (selector[:40], fg, bg, ratio))
    if low:
        add("warn", "글자와 바탕의 대비가 4.5 보다 낮은 규칙 %d개: %s%s (큰 글자는 3 이상이면 된다)" % (len(low), "; ".join(low[:3]), " …" if len(low) > 3 else ""))
    body = root.find("body")
    words = body.text() if body is not None else ""
    left = sorted(set(m.group(0) for m in PLACEHOLDER.finditer(words + " " + " ".join(n.get("alt") or "" for n in root.find_all("img")))))
    if left:
        add("warn", "초안의 흔적: %s" % ", ".join(left[:5]))
    marks = len(REF_MARK.findall(text)) + len(DATA_REF.findall(text))
    return found, {"externals": hosts, "from_refs": sorted(set(from_refs) | set(net.host(u) for u in same_files)), "marks": marks}


def audit(paths, foreign_hosts=(), foreign_urls=()):
    pages = pages_in(paths)
    flags, hosts, from_refs, marks = [], set(), set(), 0
    for page in pages:
        found, info = audit_page(page, foreign_hosts, foreign_urls)
        flags.extend(found)
        hosts.update(info["externals"])
        from_refs.update(info["from_refs"])
        marks += info["marks"]
    errors = sum(1 for level, t in flags if level == "error")
    warns = len(flags) - errors
    line = "퍼블리싱 점검: 쪽 %d · 오류 %d · 경고 %d · 바깥 서버 %d곳%s · 참고처 서버 %d · 뿌리 표시 %d" % (
        len(pages), errors, warns, len(hosts), "(%s)" % ", ".join(sorted(hosts)[:4]) if hosts else "", len(from_refs), marks)
    return line, flags, pages


def audit_line(path, foreign_hosts=(), foreign_urls=()):
    line, flags, pages = audit([path], foreign_hosts, foreign_urls)
    return line, ["[%s] %s" % ("오류" if level == "error" else "경고", text) for level, text in flags]


def strip_marks(paths):
    """Take the draft marks (data-ref="…" and /* @ref … */) out of published files. Returns the number of files changed."""
    changed = 0
    for page in pages_in(paths):
        folder = os.path.dirname(page)
        targets = [page] + [os.path.join(base, f) for base, dirs, files in os.walk(folder) for f in files if f.endswith(".css")]
        for path in targets:
            with open(path, encoding="utf-8", errors="replace") as f:
                text = f.read()
            new = REF_MARK.sub("", DATA_REF.sub("", text)) if path.endswith((".html", ".htm")) else REF_MARK.sub("", text)
            if new != text:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(new)
                changed += 1
    return changed
