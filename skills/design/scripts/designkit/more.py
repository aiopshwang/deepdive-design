# -*- coding: utf-8 -*-
"""The rest of the command line: doctor, scout, detail, shoot, tiles, measure, board, deck, audit."""
import json
import os
import re
import shutil
import sys

from . import book as books
from . import capture as cap
from . import net, pix, scout as scouting

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def out(text=""):
    sys.stdout.write(text + "\n")


def err(text):
    sys.stderr.write(text + "\n")


def _cli():
    from . import cli
    return cli


# ---------- doctor ----------

def gallery_list(path=None):
    """[(name, url, kind)] from a Markdown/text file of links (the owner's read.md), else the shipped list."""
    if path:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
        found, seen = [], set()
        for m in re.finditer(r"(?:^|\n)\s*(?:\d+\.\s*)?([^\n\[]*?)\s*[—:-]*\s*\[?(https?://[^\s\])>]+)", text):
            url = net.clean_url(m.group(2))
            if net.url_key(url) in seen:
                continue
            seen.add(net.url_key(url))
            name = re.sub(r"[*#`]", "", m.group(1)).strip(" —-:") or net.site(url)
            found.append((name, url, ""))
        return found
    with open(os.path.join(HERE, "assets", "galleries.json"), encoding="utf-8") as f:
        data = json.load(f)
    return [(g["name"], g["url"], g["kind"]) for g in data["galleries"]]


def cmd_doctor(args):
    out("python: %s" % sys.version.split()[0])
    galleries = [(net.site(u), u, "") for u in args.urls] if args.urls else gallery_list(args.galleries)
    opened = 0
    out("갤러리 %d곳에 닿는지(쪽 하나를 받아 본다):" % len(galleries))
    for name, url, kind in galleries:
        try:
            page = net.fetch(url, timeout=args.timeout, max_bytes=2 * 1024 * 1024)
            opened += 1
            note = scouting.drawn_by_scripts(*_root_and_text(page))
            out("  ✓ %-14s %s — %s자%s" % (name, url, format(len(page.data), ","), " · " + note if note else ""))
        except net.FetchError as e:
            out("  ✕ %-14s %s — %s" % (name, url, e))
    from . import shoot
    ok, line = (False, "확인하지 않음(--no-browser)") if args.no_browser else shoot.probe()
    out("브라우저: %s %s" % ("✓" if ok else "✕", line))
    tools = []
    try:
        import PIL  # noqa
        tools.append("Pillow")
    except ImportError:
        pass
    for name in ("sips", "magick", "convert"):
        if shutil.which(name):
            tools.append(name)
    out("그림 자르기 · 재기: %s" % (", ".join(tools) + " (그리고 PNG 는 파이썬만으로)" if tools else "PNG 만 파이썬으로(다른 꼴은 못 푼다)"))
    places = []
    home = os.path.expanduser("~")
    for label, path in (("Claude Code", os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(home, ".claude"), "skills", "deepdive", "SKILL.md")),
                        ("Codex", os.path.join(os.environ.get("CODEX_HOME") or os.path.join(home, ".codex"), "skills", "deepdive", "SKILL.md")),
                        ("이 프로젝트", os.path.join(".claude", "skills", "deepdive", "SKILL.md")),
                        ("이 프로젝트(Codex)", os.path.join(".agents", "skills", "deepdive", "SKILL.md"))):
        try:
            if os.path.isfile(path):
                places.append(label)
        except OSError:
            pass
    out("deepdive 스킬: %s" % (("깔려 있음 — " + ", ".join(places)) if places else "스킬 폴더에서 찾지 못함(플러그인으로 깔았으면 여기서는 안 보인다). 이 스킬만으로도 장부와 확인이 돈다"))
    out("길: 갤러리 %d 가운데 열림 %d · 브라우저 %s · 그림 도구 %s" % (len(galleries), opened, "✓" if ok else "✕", "✓" if tools else "PNG 만"))
    if opened < len(galleries):
        out("막힌 갤러리는 이 세션에서 열 수 없다. 보고의 맨 앞에 「갤러리 %d 가운데 열린 곳 %d」을 적고, 사용자에게 길을 여쭙는다(네트워크를 연 터미널에서 돌리기 · 허용 목록에 넣기 · 화면이나 HTML 을 직접 받기)." % (len(galleries), opened))
    if not ok:
        out("브라우저가 없으면: 갤러리의 원본 그림(detail)으로 원래 크기를 보고, 스크립트가 그리는 쪽은 브라우저 도구(Claude in Chrome 등)로 DOM 을 떠서 --html-file 로 넘긴다.")
    return 0 if opened == len(galleries) else 1


def _root_and_text(page):
    from . import dom
    text = page.text()
    return dom.parse(text), text


# ---------- scout ----------

CARD_FIELDS = ("id", "title", "href", "outbound", "image", "tags", "page", "source")


def read_cards(book):
    path = os.path.join(book.folder, "gallery", "cards.tsv")
    cards = []
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            for line in f.read().splitlines()[1:]:
                bits = line.split("\t")
                if len(bits) >= len(CARD_FIELDS):
                    cards.append(dict(zip(CARD_FIELDS, bits)))
    return cards


def write_cards(book, cards):
    folder = os.path.join(book.folder, "gallery")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "cards.tsv"), "w", encoding="utf-8") as f:
        f.write("\t".join(CARD_FIELDS) + "\n")
        for c in cards:
            f.write("\t".join(str(c.get(k, "")).replace("\t", " ").replace("\n", " ") for k in CARD_FIELDS) + "\n")


def _next_number(book, prefix):
    used = [ident for mark, ident, f in book.items()]
    folder = os.path.join(book.folder, "gallery")
    if os.path.isdir(folder):
        used += [n for n in os.listdir(folder)]
    used += [c["id"] for c in read_cards(book)]
    numbers = [int(m.group(1)) for m in (re.match(r"^%s(\d+)$" % prefix, u) for u in used) if m]
    return (max(numbers) + 1) if numbers else 1


def cmd_scout(args):
    cli = _cli()
    book = cli.open_book(args.ledger)
    if not book:
        return 2
    tool = books.ledger()
    pages_dir = os.path.join(book.folder, "gallery", "pages")
    os.makedirs(pages_dir, exist_ok=True)
    cards = read_cards(book)
    known = set(net.url_key(c["href"] or c["outbound"] or c["image"]) for c in cards)
    number = _next_number(book, "C")
    page_number = _next_number(book, "P")
    failed = 0
    sig_path = os.path.join(book.folder, "gallery", "signatures.txt")
    try:
        with open(sig_path, encoding="utf-8") as f:
            remembered = set(l.strip() for l in f if l.strip())
    except OSError:
        remembered = set()
    for start in args.urls:
        url, visited, hints = start, 0, set(remembered)
        while url and visited < args.pages:
            visited += 1
            pid = "P%02d" % page_number
            page_number += 1
            try:
                if args.html_file:
                    with open(args.html_file, "rb") as f:
                        data, final, ctype = f.read(), url, "text/html"
                else:
                    page = net.fetch(url)
                    data, final, ctype = page.data, page.final, page.ctype
            except net.FetchError as e:
                failed += 1
                out("%s  받지 못했다: %s — %s" % (pid, e, url))
                if str(e) in ("HTTP 404", "HTTP 410"):
                    book.miss(pid, url, "%s, 그 쪽이 없다" % e, plan="훑음")
                    out("     장부에 [!] 로 적었다(쪽이 없다)")
                else:
                    book.add(pid, url, plan="훑음")
                break
            with open(os.path.join(pages_dir, pid + ".html"), "wb") as f:
                f.write(data)
            kind, body, title, links = tool.read_page(data, ctype)
            with open(os.path.join(pages_dir, pid + ".txt"), "w", encoding="utf-8") as f:
                f.write(body)
            listing = scouting.read_listing(net.decode(data, ctype), final, hints)
            hints = set(hints) | set(listing["signatures"])
            remembered |= set(listing["signatures"])
            book.add(pid, url, plan="훑음", original=book.rel(os.path.join(pages_dir, pid + ".txt")), note="갤러리 목록 쪽")
            fresh = []
            for card in listing["cards"]:
                k = card.key()
                if not k or k in known:
                    continue
                known.add(k)
                cid = "C%02d" % number
                number += 1
                row = {"id": cid, "title": card.title[:120], "href": card.href, "outbound": card.outbound, "image": card.image,
                       "tags": ", ".join(card.tags[:8]), "page": pid, "source": card.source}
                cards.append(row)
                fresh.append(row)
            out("%s  %s — %s (카드 %d · 새 카드 %d%s%s%s)" % (pid, final, listing["title"][:70] or "(제목 없음)", len(listing["cards"]), len(fresh),
                                                        " — 모두 앞서 모은 카드" if listing["cards"] and not fresh else "",
                                                        " · 쪽에 실린 데이터(JSON)에서 읽음" if listing["source"] == "json" else "",
                                                        " · 광고로 보이는 카드 %d개는 뺐다" % listing["ads"] if listing.get("ads") else ""))
            if listing["note"]:
                out("     ! %s — 브라우저로 그린 DOM 을 떠서(`design.py shoot <주소> --dom`, 또는 브라우저 도구) `scout … --html-file <파일>` 로 다시 읽는다" % listing["note"])
            for row in fresh[:args.limit]:
                bits = [row["id"], row["title"][:60] or "(제목 없음)"]
                if row["tags"]:
                    bits.append("[%s]" % row["tags"][:60])
                if row["href"]:
                    bits.append("→ " + row["href"])
                if row["outbound"]:
                    bits.append("사이트: " + row["outbound"])
                if not row["href"] and not row["outbound"]:
                    bits.append("(스크립트가 여는 카드라 상세 쪽 주소가 없다. detail 은 카드의 그림을 받는다)")
                out("     " + "  ".join(bits))
            if len(fresh) > args.limit:
                out("     … 새 카드 %d개 가운데 %d개를 보였다. 모두: %s" % (len(fresh), args.limit, book.rel(os.path.join(book.folder, "gallery", "cards.tsv"))))
            url = listing["next"] if not args.html_file else None
            if url and visited < args.pages:
                out("     다음 쪽: %s" % url)
                lost = scouting.dropped_filters(start, url)
                if lost:
                    out("     ! 다음 쪽 주소에 거르개(%s)가 없다. 이 갤러리는 거르개를 스크립트로 거는 것일 수 있다: 첫 쪽의 카드가 정말 걸러졌는지 "
                        "보고, 아니면 브라우저로 그린 DOM 을 떠서 `scout … --html-file` 로 읽는다" % ", ".join(lost))
    write_cards(book, cards)
    with open(sig_path, "w", encoding="utf-8") as f:
        f.write("".join(x + "\n" for x in sorted(remembered)))
    out("후보 카드는 썸네일이다(훑음). 브리프의 기준으로 4~8개를 골라 `design.py detail <장부> C03 C07 …` 로 상세 쪽과 원래 크기 그림을 연다.")
    return 1 if failed else 0


# ---------- detail ----------

def _download(url, path, referer=None, max_bytes=20 * 1024 * 1024):
    page = net.fetch(url, accept="image/avif,image/webp,image/png,image/*,*/*;q=0.8", referer=referer, max_bytes=max_bytes)
    with open(path, "wb") as f:
        f.write(page.data)
    return page


def _ext(url, ctype, data):
    size = pix.size_of_bytes(data[:64 * 1024])
    for sig, ext in ((b"\x89PNG", ".png"), (b"\xff\xd8", ".jpg"), (b"GIF8", ".gif"), (b"RIFF", ".webp")):
        if data.startswith(sig):
            return ext
    if b"ftyp" in data[:16]:
        return ".avif"
    if b"<svg" in data[:4096]:
        return ".svg"
    m = re.search(r"\.(png|jpe?g|webp|avif|gif|svg)(?:$|[?#])", url, re.I)
    return "." + m.group(1).lower() if m else (".img" if size else ".bin")


def cmd_detail(args):
    cli = _cli()
    book = cli.open_book(args.ledger)
    if not book:
        return 2
    tool = books.ledger()
    cards = read_cards(book)
    by_id = dict((c["id"].upper(), c) for c in cards)
    failed = 0
    for item in args.items:
        card = by_id.get(item.upper())
        if card:
            cid, url = card["id"], card["href"]
        elif net.WEB.match(item):
            cid, url, card = "C%02d" % _next_number(book, "C"), item, {"id": "", "outbound": "", "image": "", "title": ""}
            card["id"] = cid
            cards.append({"id": cid, "title": "", "href": item, "outbound": "", "image": "", "tags": "", "page": "", "source": "direct"})
        else:
            err("%s: 카드 번호도 주소도 아니다(scout 가 만든 cards.tsv 에서 찾지 못했다)" % item)
            failed += 1
            continue
        folder = os.path.join(book.folder, "gallery", cid)
        os.makedirs(folder, exist_ok=True)
        info = {"title": card.get("title", ""), "images": [], "outbound": [], "documents": [], "files": [], "tags": [], "description": "", "note": ""}
        originals = []
        if url:
            try:
                page = net.fetch(url)
                with open(os.path.join(folder, "detail.html"), "wb") as f:
                    f.write(page.data)
                with open(os.path.join(folder, "detail.txt"), "w", encoding="utf-8") as f:
                    f.write(scouting.detail_text(page.text()) or tool.read_page(page.data, page.ctype)[1])
                originals.append(book.rel(os.path.join(folder, "detail.txt")))
                info = scouting.read_detail(page.text(), page.final, card_image=card.get("image") or "")
            except net.FetchError as e:
                failed += 1
                out("%s  상세 쪽을 받지 못했다: %s — %s" % (cid, e, url))
                if str(e) in ("HTTP 404", "HTTP 410"):
                    book.miss(cid, url, "%s, 그 쪽이 없다" % e)
                    out("     장부에 [!] 로 적었다(쪽이 없다)")
                else:
                    book.add(cid, url, plan="읽음")
                continue
        if not info["images"] and card.get("image"):
            info["images"] = [{"url": card["image"], "weight": 0, "where": "카드 그림"}]
        listed = card.get("outbound") or ""
        if listed and not scouting.AFFILIATE_HOST.search(net.host(listed)):
            # The listing linked this card to a site. When the detail page links the same site, that is the one.
            same = [o for o in info["outbound"] if net.url_key(o["url"]) == net.url_key(listed)]
            if same:
                same[0]["sure"] = True
                info["outbound"] = same + [o for o in info["outbound"] if o is not same[0]]
            elif not any(o.get("sure") for o in info["outbound"]):
                info["outbound"].insert(0, {"url": listed, "label": "카드의 링크", "score": 0, "sure": True})
        saved = []
        linked = [i for i in info["images"] if i["where"] == "그림 파일로 가는 링크"]
        limit = max(args.max_images, 12) if len(linked) >= 4 else args.max_images  # a deck: every slide matters
        chosen = info["images"][:1] + [i for i in info["images"][1:] if i["weight"] >= 6000 or i["weight"] % 6000 >= 3000]
        for n, image in enumerate(chosen[:limit], 1):
            try:
                got = net.fetch(image["url"], accept="image/avif,image/webp,image/png,image/*,*/*;q=0.8", referer=url or None, max_bytes=25 * 1024 * 1024)
            except net.FetchError as e:
                out("     ! 그림을 받지 못했다: %s — %s" % (e, image["url"]))
                continue
            path = os.path.join(folder, "image-%d%s" % (n, _ext(image["url"], got.ctype, got.data)))
            with open(path, "wb") as f:
                f.write(got.data)
            if not path.lower().endswith((".svg",) + pix.VIEWABLE_EXT):
                view = pix.viewable_copy(path)  # AVIF and the like: the viewing tools open only the PNG beside it
                if view:
                    path = view
                else:
                    out("     ! %s 은 그림 보기 도구가 열지 못하는 꼴인데 PNG 로 바꿀 도구(Pillow · sips · ImageMagick)가 없다" % book.rel(path))
            size = pix.image_size(path)
            saved.append((path, size, image["where"]))
        for spec in info["files"][:6]:
            try:
                got = net.fetch(spec["url"], accept="*/*", referer=url)
                name = net.safe_name(spec["url"], "spec")
                path = os.path.join(folder, name)
                with open(path, "wb") as f:
                    f.write(got.data)
                if name.lower().endswith((".md", ".markdown", ".txt", ".json")):
                    originals.append(book.rel(path))
                spec["file"] = book.rel(path)
            except net.FetchError as e:
                spec["error"] = str(e)
        tiles_made = []
        for path, size, where in saved:
            if size and size[1] > size[0] * 1.6 and not args.no_tiles:
                tiles, how = pix.tiles(path, os.path.join(folder, "tiles"), tile=1000 if size[0] < 1600 else int(size[0] * 0.66))
                tiles_made.extend(t for t in tiles if t != path)
        with open(os.path.join(folder, "card.json"), "w", encoding="utf-8") as f:
            json.dump({"id": cid, "url": url, "card": card, "detail": info, "images": [(book.rel(p), s, w) for p, s, w in saved],
                       "tiles": [book.rel(t) for t in tiles_made]}, f, ensure_ascii=False, indent=2)
        what = url or (card.get("outbound") or card.get("image"))
        book.add(cid, what, plan="읽음", original=originals[0] if originals else None)
        for o in originals[1:]:
            book.add_original(cid, o)
        out("%s  %s%s" % (cid, info.get("title") or card.get("title") or "(제목 없음)", "  [%s]" % ", ".join(info["tags"][:8]) if info.get("tags") else ""))
        if info.get("description"):
            out("     %s" % info["description"][:200])
        for path, size, where in saved:
            full = size and size[0] >= pix.FULL_WIDTH
            out("     그림 %s — %s%s (%s)" % (book.rel(path), "%dx%d" % size if size else "크기 모름", " · 원래 크기" if full else " · 작다(썸네일일 수 있다)", where))
        if tiles_made:
            out("     한 화면씩 자른 것 %d장: %s … (이것을 그림을 보는 도구로 하나씩 연다)" % (len(tiles_made), book.rel(tiles_made[0])))
        elif saved and not args.no_tiles:
            sizes = [s for p, s, w in saved if s and s[1] > s[0] * 1.6]
            if sizes:
                out("     ! 긴 그림을 자를 도구가 없었다(PNG 가 아니고 Pillow · sips · ImageMagick 도 없다). 그림을 통째로 연다")
        for spec in info["files"][:6]:
            out("     파일 %s%s" % (spec.get("file") or spec["url"], " — 받지 못했다: " + spec["error"] if spec.get("error") else " (안쪽 사양이다. 읽고 장부에 따온다)"))
        if info["outbound"] and info["outbound"][0].get("sure", True):
            best = info["outbound"][0]
            out("     사이트: %s  ← `design.py capture <장부> %s --card %s`" % (best["url"], best["url"], cid))
            for other in info["outbound"][1:3]:
                out("       (다른 바깥 링크: %s)" % other["url"])
        else:
            out("     사이트 링크를 찾지 못했다(그림만 있는 참고처다. 원래 크기 그림을 보고 `design.py measure` 로 잰다)")
            if info["outbound"]:
                out("       (이 참고처의 사이트로 보이지 않는 바깥 링크: %s)" % " · ".join(o["url"] for o in info["outbound"][:3]))
        for doc in info.get("documents", [])[:3]:
            out("     원본 문서: %s — 쪽이 아니라 문서라 capture 로 받지 않는다(필요하면 열어 보고 장부에 적는다)" % doc["url"])
        if info.get("note"):
            out("     ! %s" % info["note"])
    write_cards(book, cards)
    out("장부에 상세 쪽 줄을 넣었다(계획: 읽음). 그림은 열어 본 뒤에만 「원래 크기로 봤다」고 적는다.")
    return 1 if failed else 0


# ---------- shoot · tiles · measure ----------

def cmd_shoot(args):
    from . import shoot
    target, folder, book = args.target, args.out, None
    name = args.name
    if re.match(r"^[Rr]\d{1,4}$", target) and args.ledger:
        cli = _cli()
        book = cli.open_book(args.ledger)
        if not book:
            return 2
        ref = cli.load_ref(book, target)
        if not ref:
            return 2
        target, folder = ref.url, folder or os.path.join(ref.folder, "shots")
        name = name or "live"
    elif os.path.isfile(target):  # a draft: its pictures go next to it, named after it, so a, b, c never overwrite each other
        from . import trace as tracing
        folder = folder or os.path.join(os.path.dirname(os.path.abspath(target)), "shots")
        name = name or tracing.draft_name(os.path.abspath(target))
    else:
        folder = folder or "shots"
        name = name or (net.safe_name(target.rstrip("/"), "page") if net.WEB.match(target) else "shot")
    name = re.sub(r"[^\w.-]", "_", name)
    widths = [int(w) for w in re.split(r"[,\s]+", args.widths) if w.strip()]
    try:
        done = shoot.shoot(target, folder, widths=widths, full=not args.viewport, dom=args.dom, name=name)
    except shoot.BrowserError as e:
        out("찍지 못했다: %s" % e)
        out("길: (1) 브라우저 도구(Claude in Chrome · 내장 브라우저)로 그 쪽을 열어 원래 크기로 본다 (2) 갤러리의 원본 그림을 detail 로 받는다 (3) 못 봤으면 보고의 「못 본 것」에 적는다.")
        return 1
    for kind, path, note in done:
        out("%s  %s  %s" % ("화면" if kind == "png" else "DOM", path, note))
        if kind == "png":
            size = pix.image_size(path)
            if size and size[1] > 1400:
                tiles, how = pix.tiles(path, os.path.join(folder, "tiles"), tile=1000 if size[0] >= 1000 else 900)
                if tiles and tiles[0] != path:
                    out("     한 화면씩 %d장: %s …" % (len(tiles), tiles[0]))
        if kind == "dom":
            out("     이 DOM 으로 읽으려면: `design.py capture <장부> <주소> --html-file %s` (갤러리 목록이면 `scout … --html-file`)" % path)
    return 0


def cmd_tiles(args):
    code = 0
    for path in args.images:
        folder = args.out or os.path.join(os.path.dirname(os.path.abspath(path)), "tiles")
        tiles, how = pix.tiles(path, folder, tile=args.tile)
        if not tiles:
            out("%s: 자르지 못했다(이 그림을 풀 도구가 없다)" % path)
            code = 1
        elif tiles == [path]:
            out("%s: 한 화면에 들어간다(자르지 않음)" % path)
        else:
            out("%s → %d장 (%s): %s …" % (path, len(tiles), how, tiles[0]))
    return code


def cmd_measure(args):
    cli = _cli()
    book = cli.open_book(args.ledger) if args.ledger else None
    for given in args.images:
        path = resolve_picture(given, book)
        if not path:
            err("그림이 없다: %s" % given)
            continue
        m = pix.measure(path, work_width=args.work_width)
        text = pix.measure_markdown(path, m)
        target = os.path.splitext(path)[0] + ".measure.md"
        with open(target, "w", encoding="utf-8") as f:
            f.write(text)
        out(text.rstrip())
        out("→ %s" % target)
        if book and args.as_id:
            if book.add_original(args.as_id.upper(), book.rel(target)):
                out("   장부의 %s 줄 원문에 붙였다. 잰 값을 증거로 따올 수 있다." % args.as_id.upper())
            else:
                out("   장부에 %s 줄이 없다" % args.as_id.upper())
    return 0


# ---------- seen ----------

def resolve_picture(path, book=None):
    """A picture path as given from here, or else from the ledger's folder (the paths the tools print)."""
    for candidate in (path, os.path.join(book.folder, path) if book is not None else None):
        if candidate and os.path.isfile(candidate):
            return os.path.abspath(candidate)
    return None


def cmd_seen(args):
    """Record that a picture was opened at its own size, and what was seen in it."""
    from . import trace as tracing
    cli = _cli()
    book = cli.open_book(args.ledger)
    if not book:
        return 2
    note = " ".join(args.what.split())
    if len(note) < 8:
        err("--what 에 그 그림에서 본 것을 적는다(배치 · 글자 · 색 · 부품, 여덟 자 이상). 「봤다」만으로는 기록이 아니다")
        return 2
    path_file = os.path.join(book.folder, tracing.SEEN)
    new_file = not os.path.isfile(path_file)
    code = 0
    with open(path_file, "a", encoding="utf-8") as f:
        if new_file:
            f.write("owner\tpath\twidth\theight\tnote\n")
        for image in args.images:
            full = resolve_picture(image, book)
            if not full:
                err("그림이 없다: %s (지금 폴더에서도, 장부 폴더 %s 에서도)" % (image, book.folder))
                code = 1
                continue
            size = pix.image_size(full) or (0, 0)
            rel = book.rel(full)
            owner = (args.owner or tracing.owner_of(rel)).upper()
            f.write("%s\t%s\t%d\t%d\t%s\n" % (owner, rel, size[0], size[1], note.replace("\t", " ")))
            small = size[0] < pix.FULL_WIDTH
            out("본 기록: %s %s %dx%d%s — %s" % (owner or "(누구의 것인지 모름)", rel, size[0], size[1],
                                           " · 작은 그림이라 원래 크기로 본 것으로 세지 않는다" if small else "", note))
            if not owner:
                out("   이 그림이 gallery/C번호 · refs/R번호 아래에 없다. 어느 참고처의 것인지 --owner R02 로 준다")
    return code


# ---------- board ----------

def cmd_board(args):
    from . import board
    cli = _cli()
    book = cli.open_book(args.ledger)
    if not book:
        return 2
    job = cli.read_job(book)
    files = cli._draft_files(args.drafts) if args.drafts else [p for p in job.get("drafts", []) if os.path.isfile(p)]
    if not files:
        err("비교할 시안이 없다. 시안 파일을 주거나 먼저 trace 를 돌린다")
        return 2
    target = args.out or os.path.join(job.get("out") or os.path.dirname(os.path.dirname(files[0])), "board.html")
    board.build(book, files, target, args.title or job.get("name") or "시안")
    out("비교판: %s — 시안 %d개. 사용자에게 이 파일을 열어 보시라고 알린다." % (target, len(files)))
    return 0


# ---------- deck ----------

def cmd_deck(args):
    from . import deck as decks
    action = args.action
    path = args.file
    if action == "new":
        if os.path.exists(path) and not args.force:
            err("이미 있다: %s (덮으려면 --force)" % path)
            return 1
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(decks.scaffold(args.title or "발표", minutes=args.minutes or 10, slides=args.slides))
        _remember(args, "decks", path)
        out("발표 자료의 뼈대: %s (엔진 · 맨 모습 · 빈 슬라이드 %d장)" % (path, args.slides))
        out("다음: <style id=\"deck-theme\"> 을 참고처에서 온 모습으로 바꾸고, 줄거리대로 슬라이드와 <aside class=\"notes\"> 를 채운다.")
        out("열기: 브라우저로 파일을 연다 · → 넘김 · S 발표자 화면 · O 한눈 보기 · ?print 인쇄(PDF)")
        return 0
    if not os.path.isfile(path):
        err("파일이 없다: %s" % path)
        return 2
    if action == "engine":
        with open(path, encoding="utf-8") as f:
            text = f.read()
        text, did = decks.install_engine(text)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        out("%s: %s" % (path, " · ".join(did)))
        return 0
    if action == "script":
        if args.write_times:
            try:
                n, total = decks.write_times(path, args.cpm)
            except ValueError as e:
                err("시간을 적지 않았다: %s" % e)
                return 1
            out("슬라이드 %d장에 data-seconds 를 적었다(합 %s)." % (n, decks._korean_time(total)))
        text = decks.script_markdown(path, args.cpm)
        target = args.out or os.path.join(os.path.dirname(os.path.abspath(path)), "script.md")
        with open(target, "w", encoding="utf-8") as f:
            f.write(text)
        head = [l for l in text.splitlines() if l.startswith("- 슬라이드")]
        out("발표 스크립트: %s%s" % (target, " — " + head[0][2:] if head else ""))
        return 0
    if action == "pdf":
        from . import shoot
        target = args.out or os.path.splitext(os.path.abspath(path))[0] + ".pdf"
        try:
            size = shoot.pdf(shoot.as_url(path) + "?print", target)
        except shoot.BrowserError as e:
            out("PDF 를 만들지 못했다: %s" % e)
            out("손으로: 브라우저로 %s?print 를 열고 인쇄 → PDF 로 저장(배경 그래픽 켜기)." % path)
            return 1
        out("PDF: %s (%d KB) — 슬라이드마다 한 쪽" % (target, size // 1024))
        return 0
    measured = None
    if args.measure:
        from . import shoot
        try:
            expr = "new Promise(r => { const t = Date.now(); (function w() { if (window.__deckCheck) r(JSON.stringify(window.__deckCheck)); else if (Date.now() - t > 15000) r('null'); else setTimeout(w, 100); })(); })"
            raw = shoot.run_js(shoot.as_url(path) + "?check", expr, width=1920, height=1080, timeout=60)
            measured = json.loads(raw) if raw and raw != "null" else None
            if measured is None:
                out("! 브라우저로 쟀지만 엔진이 답하지 않았다(엔진이 들어 있는지 본다)")
        except shoot.BrowserError as e:
            out("! 브라우저로 재지 못했다: %s — 넘침 · 작은 글자는 화면으로 직접 본다" % e)
    line, flags, deck = decks.check(path, cpm=args.cpm, minutes=args.minutes, measured=measured)
    _remember(args, "decks", path)
    out(line)
    if flags:
        out("걸리는 것 %d:" % len(flags))
        for flag in flags:
            out("- " + flag)
    return 1 if flags else 0


def _remember(args, key, path):
    ledger = getattr(args, "ledger", None)
    if not ledger:
        return
    cli = _cli()
    book = cli.open_book(ledger)
    if book:
        job = cli.read_job(book)
        values = job.setdefault(key, [])
        full = os.path.abspath(path)
        if full not in values:
            values.append(full)
        cli.write_job(book, job)


# ---------- audit ----------

def cmd_audit(args):
    from . import audit
    hosts, urls = set(args.foreign or []), set()
    if args.ledger:
        cli = _cli()
        book = cli.open_book(args.ledger)
        if book:
            ref_hosts, ref_urls = cli._foreign_hosts(book)
            hosts |= ref_hosts
            urls |= ref_urls
            for p in args.paths:
                _remember(args, "pages", p)
    if args.strip_marks:
        n = audit.strip_marks(args.paths)
        out("뿌리 표시(data-ref · @ref)를 걷어 낸 파일 %d개" % n)
    line, flags, pages = audit.audit(args.paths, hosts, urls)
    out(line)
    for level, text in flags:
        out("- [%s] %s" % ("오류" if level == "error" else "경고", text))
    return 1 if any(level == "error" for level, t in flags) else 0


def add_commands(sub):
    p = sub.add_parser("doctor", help="갤러리에 닿는지 · 브라우저 · 그림 도구 · deepdive 가 있는지 본다")
    p.add_argument("urls", nargs="*", help="이 주소들에 닿는지 본다(주지 않으면 스킬에 실린 갤러리 11곳)")
    p.add_argument("--galleries", help="갤러리 주소가 적힌 파일(read.md 같은 것). 주지 않으면 스킬에 실린 11곳")
    p.add_argument("--timeout", type=int, default=12)
    p.add_argument("--no-browser", action="store_true", help="브라우저 시험을 건너뛴다")
    p.set_defaults(func=cmd_doctor)

    p = sub.add_parser("scout", help="갤러리 목록 쪽을 받아 후보 카드를 뽑는다")
    p.add_argument("ledger")
    p.add_argument("urls", nargs="+", help="갤러리의 목록 쪽 주소(갈래 · 거르개가 걸린 주소가 좋다)")
    p.add_argument("--pages", type=int, default=2, help="다음 쪽을 몇 쪽까지 따라갈지 (기본 2)")
    p.add_argument("--limit", type=int, default=40, help="보일 카드 수 (기본 40)")
    p.add_argument("--html-file", help="브라우저에서 뜬 DOM 파일을 목록 쪽으로 쓴다")
    p.set_defaults(func=cmd_scout)

    p = sub.add_parser("detail", help="후보의 상세 쪽을 열어 원래 크기 그림 · 사이트 주소 · 사양 파일을 받는다")
    p.add_argument("ledger")
    p.add_argument("items", nargs="+", help="카드 번호(C03)나 상세 쪽 주소")
    p.add_argument("--max-images", type=int, default=3)
    p.add_argument("--no-tiles", action="store_true")
    p.set_defaults(func=cmd_detail)

    p = sub.add_parser("shoot", help="화면을 원래 크기로 찍는다(이 컴퓨터의 브라우저, 창 없이)")
    p.add_argument("target", help="주소 · 파일 · 참고처 번호(R01, --ledger 와 함께)")
    p.add_argument("--ledger")
    p.add_argument("--widths", default="1440,390", help="폭들 (기본 1440,390)")
    p.add_argument("--viewport", action="store_true", help="쪽 전체가 아니라 첫 화면만")
    p.add_argument("--dom", action="store_true", help="스크립트가 돈 뒤의 DOM 도 뜬다")
    p.add_argument("--out", help="둘 곳 (기본: 참고처면 refs/R01/shots, 파일이면 그 옆의 shots/, 주소면 ./shots)")
    p.add_argument("--name", help="그림 이름의 앞(기본: 시안이면 시안 이름, 참고처면 live, 주소면 주소에서)")
    p.set_defaults(func=cmd_shoot)

    p = sub.add_parser("tiles", help="긴 그림을 한 화면씩 자른다")
    p.add_argument("images", nargs="+")
    p.add_argument("--out")
    p.add_argument("--tile", type=int, default=1000)
    p.set_defaults(func=cmd_tiles)

    p = sub.add_parser("measure", help="그림만 있는 참고처의 바탕 · 여백 · 색 · 띠를 잰다")
    p.add_argument("images", nargs="+")
    p.add_argument("--ledger")
    p.add_argument("--as", dest="as_id", help="잰 값을 이 장부 줄(C05)의 원문에 붙인다")
    p.add_argument("--work-width", type=int, default=480, help="잴 때 줄일 폭 (기본 480)")
    p.set_defaults(func=cmd_measure)

    p = sub.add_parser("seen", help="그림을 원래 크기로 열어 봤다는 기록과 본 것을 남긴다(이 기록만 「봤다」로 센다)")
    p.add_argument("ledger")
    p.add_argument("images", nargs="+", help="열어 본 그림(자른 화면이면 그 화면)")
    p.add_argument("--what", required=True, help="그 그림에서 본 것: 배치 · 글자 · 색 · 부품")
    p.add_argument("--owner", help="어느 참고처의 그림인지(C07 · R02). 보통은 경로에서 안다")
    p.set_defaults(func=cmd_seen)

    p = sub.add_parser("board", help="시안을 나란히 보이는 비교판(board.html)을 만든다")
    p.add_argument("ledger")
    p.add_argument("drafts", nargs="*")
    p.add_argument("--out")
    p.add_argument("--title")
    p.set_defaults(func=cmd_board)

    p = sub.add_parser("deck", help="HTML 발표 자료: new(뼈대) · engine(엔진 넣기) · check(점검) · script(발표 스크립트) · pdf")
    p.add_argument("action", choices=("new", "engine", "check", "script", "pdf"))
    p.add_argument("file")
    p.add_argument("--ledger")
    p.add_argument("--title")
    p.add_argument("--minutes", type=float, help="발표 시간(분)")
    p.add_argument("--slides", type=int, default=3, help="new: 빈 슬라이드 수")
    p.add_argument("--force", action="store_true")
    p.add_argument("--cpm", type=float, help="분당 말하는 양(한글 음절 기준, 기본 300)")
    p.add_argument("--measure", action="store_true", help="check: 브라우저로 넘침 · 작은 글자를 잰다")
    p.add_argument("--write-times", action="store_true", help="script: 슬라이드마다 data-seconds 를 적는다")
    p.add_argument("--out")
    p.set_defaults(func=cmd_deck)

    p = sub.add_parser("audit", help="퍼블리싱 전에 쪽을 점검한다")
    p.add_argument("paths", nargs="+", help="HTML 파일이나 폴더")
    p.add_argument("--ledger", help="장부: 참고처의 서버에서 불러오는 것을 잡는다")
    p.add_argument("--foreign", action="append", help="불러오면 안 되는 서버 (여러 번)")
    p.add_argument("--strip-marks", action="store_true", help="data-ref · @ref 표시를 걷어 낸다(맨 마지막에)")
    p.set_defaults(func=cmd_audit)
