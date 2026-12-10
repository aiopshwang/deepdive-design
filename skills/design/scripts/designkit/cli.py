# -*- coding: utf-8 -*-
"""The command line of the design skill.

    design.py start <이름> [--kind web|deck]          일의 자리(장부 · 참고처 폴더 · 결과물 폴더)를 만든다
    design.py scout <장부> <갤러리 주소 …>            갤러리 쪽을 받아 카드(후보)를 뽑는다
    design.py detail <장부> <후보 번호나 주소 …>      후보의 상세 쪽을 열어 원본 그림과 실제 사이트 주소를 얻는다
    design.py capture <장부> <주소 …>                 참고 사이트의 HTML · CSS 를 받아 값과 배치 지도를 뽑는다
    design.py outline <장부> <R번호> [--at @n]        참고처의 배치 지도를 본다
    design.py lift <장부> <R번호> <@n|선택자>         구획 하나를 그 구획의 CSS 와 함께 뜯는다
    design.py shoot <주소|파일> …                     화면을 원래 크기로 찍는다(이 컴퓨터의 크롬)
    design.py tiles <그림> …                          긴 그림을 한 화면씩 자른다
    design.py trace <장부> <시안 …>                   시안이 참고처의 코드에서 왔는지 맞댄다
    design.py deck new|check|script …                 HTML 발표 자료: 뼈대 · 점검 · 발표 스크립트
    design.py audit <쪽 …>                            퍼블리싱 전에 쪽을 점검한다
    design.py check <장부>                            보고 전에 모두 세어 영수증 줄을 낸다

Every command prints what it did in a few lines an agent can act on. Standard library only. Python 3.9+.
"""
import argparse
import json
import os
import re
import sys

from . import book as books
from . import capture as cap
from . import dissect, lift as lifting, net, pix, trace as tracing

JOB = "job.json"

BRIEF = """# 브리프 — {name}

<!-- 일을 시작하기 전에 채운다. 길게 쓰지 않는다. 모르는 칸은 「모름 — 이렇게 읽고 간다: …」로 적는다. -->

## 요청 원문

>

## 읽은 뜻

- 무엇을(종류 · 쓰임):
- 누구에게(볼 사람 · 자리):
- 담을 것(실제 내용이 있는 곳):
- 느낌(사용자의 낱말 그대로 → 내가 읽은 뜻):
- 지킬 것(이미 있는 브랜드 · 기술 · 기한):
- 취향 기록에서 온 것(.design/taste.md):

## 고르는 기준 — 참고처를 보기 전에 적는다

1.
2.
3.

## 낼 것

- 시안:
- 그다음:

## 보기 전의 생각

## 보고 달라진 것
"""


def out(text=""):
    sys.stdout.write(text + "\n")


def err(text):
    sys.stderr.write(text + "\n")


def open_book(path):
    found = books.locate(path)
    if not found:
        err("장부를 찾지 못했다: %s — `design.py start <이름>` 으로 만들거나, ledger.md 의 경로를 준다" % path)
        return None
    return books.Book(found)


def read_job(book):
    try:
        with open(os.path.join(book.folder, JOB), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def write_job(book, job):
    with open(os.path.join(book.folder, JOB), "w", encoding="utf-8") as f:
        json.dump(job, f, ensure_ascii=False, indent=2)
        f.write("\n")


def ref_folder(book, ident):
    refs = os.path.join(book.folder, "refs")
    if os.path.isdir(refs):
        for name in os.listdir(refs):
            if name.upper() == ident.upper():
                return os.path.join(refs, name)
    return os.path.join(refs, ident.upper())


def load_ref(book, ident):
    folder = ref_folder(book, ident)
    if not cap.is_ref(folder):
        err("%s 는 받아 둔 참고처가 아니다(%s 에 없다). `design.py capture <장부> <주소>` 로 먼저 받는다" % (ident, book.rel(folder)))
        return None
    return cap.Ref(folder)


# ---------- start ----------

def cmd_start(args):
    path, created = books.create(args.name, args.dir, args.lang)
    book = books.Book(path)
    for sub in ("refs", "gallery"):
        os.makedirs(os.path.join(book.folder, sub), exist_ok=True)
    brief = os.path.join(book.folder, "brief.md")
    if not os.path.exists(brief):
        with open(brief, "w", encoding="utf-8") as f:
            f.write(BRIEF.replace("{name}", args.name.strip()))
    clean = re.sub(r"[\s/\\]+", "-", args.name.strip()).strip("-") or "design"
    target = os.path.abspath(args.out or os.path.join("design", clean))
    os.makedirs(os.path.join(target, "drafts"), exist_ok=True)
    job = read_job(book)
    job.update({"name": args.name.strip(), "kind": args.kind, "out": target})
    job.setdefault("drafts", [])
    write_job(book, job)
    out("%s: %s" % ("장부를 만들었다" if created else "장부가 이미 있다", path))
    out("브리프: %s" % brief)
    out("참고처가 쌓일 곳: %s" % os.path.join(book.folder, "refs"))
    out("결과물을 둘 곳: %s (시안은 drafts/ 아래)" % target)
    out("다음: 브리프를 채우고 → scout 로 갤러리를 훑고 → capture 로 고른 참고처의 코드를 받는다.")
    return 0


# ---------- capture · outline · lift ----------

def _brief_tokens(data, limit=6):
    families = []
    for k, v in data["families"].most_common(2):
        names = k.split(",")
        families.append(", ".join(names[:3]) + (" …" if len(names) > 3 else ""))
    colors = [k for k, v in data["colors"].most_common(limit)]
    breaks = ["%s ×%d" % (k, v) for k, v in sorted(data["breakpoints"].items(), key=lambda kv: -kv[1])[:4]]
    return families, colors, breaks


def cmd_capture(args):
    book = open_book(args.ledger)
    if not book:
        return 2
    if args.html_file and len(args.urls) != 1:
        err("--html-file 은 주소 하나와 함께 쓴다")
        return 2
    failed = 0
    for url in args.urls:
        url = url.strip()
        if not net.WEB.match(url):
            out("--   받지 않았다: http(s) 주소가 아니다 — %s" % url)
            failed += 1
            continue
        url = net.clean_url(url) if not args.keep_query else url
        ident = (args.as_id or "").upper() if len(args.urls) == 1 and args.as_id else None
        ident = ident or book.find(url) or book.next_id("R")
        if not re.match(r"^R\d{1,4}$", ident):  # only R ids: trace reads R and C as references
            ident = book.next_id("R")
        folder = ref_folder(book, ident)
        try:
            meta = cap.capture(url, folder, html_file=args.html_file, with_js=args.js, log=out)
        except net.FetchError as e:
            failed += 1
            out("%s  받지 못했다: %s — %s" % (ident, e, url))
            if str(e) in ("HTTP 404", "HTTP 410"):
                book.miss(ident, url, "%s, 사이트가 없다" % e, plan="뜯어봄")
                out("     장부에 [!] 로 적었다(사이트가 없다). 다른 참고처로 바꾼다.")
            else:
                out("     길이 막혔으면: 브라우저 도구로 그 쪽을 열어 DOM 을 파일로 뜬 뒤 `capture <장부> <주소> --html-file <파일>` 로 넘긴다. 그것도 안 되면 장부에 [!] 로 적는다.")
                book.add(ident, url, plan="뜯어봄")
            continue
        ref = cap.Ref(folder)
        data = dissect.tokens(ref)
        with open(os.path.join(folder, "tokens.md"), "w", encoding="utf-8") as f:
            f.write(dissect.tokens_markdown(ref, data))
        lines = dissect.outline(ref, depth=args.depth)
        with open(os.path.join(folder, "outline.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        original = "%s, %s" % (book.rel(os.path.join(folder, "page.html")), book.rel(os.path.join(folder, "all.css")))
        book.add(ident, url, plan="뜯어봄", original=original)
        if args.card:
            _attach_card(book, folder, args.card)
            meta_path = os.path.join(folder, "meta.json")
            with open(meta_path, encoding="utf-8") as f:
                meta_json = json.load(f)
            meta_json["card"] = args.card.upper()
            with open(meta_path, "w", encoding="utf-8") as f:
                json.dump(meta_json, f, ensure_ascii=False, indent=2)
                f.write("\n")
        families, colors, breaks = _brief_tokens(data)
        out("%s  받음  %s — %s" % (ident, meta["final_url"], meta["title"] or "(제목 없음)"))
        out("     HTML %s자 · 요소 %d · 스타일시트 %d개(규칙 %s · 선언 %s)%s" % (
            format(meta["html_chars"], ","), meta["elements"], len(meta["sheets"]), format(meta["rules"], ","),
            format(meta["declarations"], ","), " · 만든 도구(짐작): " + ", ".join(meta["hints"]) if meta["hints"] else ""))
        out("     글꼴: %s" % (" / ".join(families) or "찾지 못함"))
        out("     색(코드에 많이 적힌 순): %s" % (" ".join(colors) or "찾지 못함"))
        if breaks:
            out("     중단점: %s" % " · ".join(breaks))
        out("     값: %s · 코드: %s · 배치 지도: %s" % (book.rel(os.path.join(folder, "tokens.md")), book.rel(os.path.join(folder, "all.css")), book.rel(os.path.join(folder, "outline.txt"))))
        for line in lines[:args.show]:
            out("     " + line)
        if len(lines) > args.show:
            out("     … 배치 지도 %d줄 가운데 %d줄을 보였다. 나머지는 outline.txt 에 있다" % (len(lines), args.show))
        for w in meta["warnings"]:
            out("     ! " + _warning_ko(w))
    out("장부 「볼 것」에 줄을 넣었다(계획: 뜯어봄 · 원문: page.html, all.css). 읽은 뒤 `ledger.py fill` 로 코드의 문장을 글자 그대로 옮겨 채운다.")
    return 1 if failed else 0


_WARNINGS = (
    ("the page body is almost empty", "쪽의 본문이 거의 비어 있다. 스크립트가 그리는 쪽이다. 브라우저 도구로 그려진 DOM 을 파일로 떠서 --html-file 로 넘긴다"),
    ("no stylesheet was found", "스타일시트를 찾지도 받지도 못했다"),
    ("stylesheet not fetched", "받지 못한 스타일시트가 있다"),
    ("stylesheet address returned a web page", "스타일시트 주소가 CSS 가 아니라 웹 쪽을 돌려줬다"),
    ("more than", "스타일시트가 너무 많아 일부만 받았다"),
)


def _warning_ko(text):
    for key, ko in _WARNINGS:
        if text.startswith(key):
            tail = text.split(": ", 1)[1] if ": " in text and key != _WARNINGS[0][0] else ""
            return ko + (" — " + tail if tail else "")
    return text


def _attach_card(book, folder, card):
    """Copy the full-size pictures that `detail` saved for a gallery card into the reference's shots/."""
    import shutil
    source = os.path.join(book.folder, "gallery", card.upper())
    if not os.path.isdir(source):
        return
    shots = os.path.join(folder, "shots")
    os.makedirs(shots, exist_ok=True)
    for path in pix.pictures(source):
        shutil.copy2(path, os.path.join(shots, "gallery-" + os.path.basename(path)))


def cmd_outline(args):
    book = open_book(args.ledger)
    if not book:
        return 2
    ref = load_ref(book, args.ref)
    if not ref:
        return 2
    at = None
    if args.at:
        m = re.match(r"^@?(\d+)$", args.at)
        if not m:
            err("--at 에는 @12 처럼 배치 지도의 번호를 준다")
            return 2
        at = int(m.group(1))
    for line in dissect.outline(ref, depth=args.depth, at=at, limit=args.limit):
        out(line)
    return 0


def cmd_lift(args):
    book = open_book(args.ledger)
    if not book:
        return 2
    ref = load_ref(book, args.ref)
    if not ref:
        return 2
    if args.name and re.match(r"^[RCrc]\d{1,4}$", args.name):
        err("조각 이름 %s 는 참고처 번호처럼 읽힌다(R01 · C01 꼴). 다른 이름을 준다(보기: hero · works · part45)" % args.name)
        return 2
    result = lifting.lift(ref, args.target, nth=args.nth)
    if result is None:
        err("%s 에 `%s` 에 맞는 요소가 없다. `design.py outline` 으로 번호(@n)를 확인한다" % (ref.id, args.target))
        return 1
    name = args.name or lifting.slug(args.target)
    paths = lifting.save(ref, name, result)
    out("%s 에서 뜯었다: %s" % (ref.id, result.element.label()))
    out("  조각: %s (요소 %d)" % (book.rel(paths["html"]), result.elements))
    out("  CSS : %s (규칙 %d · 선언 %d · 조상에게서 물려받는 규칙 %d)" % (book.rel(paths["css"]), result.rules, result.declarations, result.context_rules))
    out("  따로 볼 쪽: %s" % book.rel(paths["preview.html"]))
    if result.variables:
        out("  변수 %d개: %s%s" % (len(result.variables), ", ".join(result.variables[:8]), " …" if len(result.variables) > 8 else ""))
    if result.media:
        out("  조건: %s%s" % (" · ".join(result.media[:6]), " …" if len(result.media) > 6 else ""))
    if result.fonts or result.keyframes:
        out("  글꼴 정의: %s · 움직임 정의: %s" % (", ".join(result.fonts) or "없음", ", ".join(result.keyframes) or "없음"))
    if result.images:
        out("  그림 %d개(참고처의 것이다. 시안에는 싣지 않는다): %s%s" % (len(result.images), ", ".join(result.images[:4]), " …" if len(result.images) > 4 else ""))
    for note in result.notes:
        out("  · " + note)
    out("시안에 쓸 때: 그 부분에 data-ref=\"%s %s\" 를 달고, 가져온 규칙 앞에 /* @ref %s */ 를 적는다. 글과 그림은 사용자의 것으로 바꾼다." % (ref.id, name, ref.id))
    return 0


# ---------- trace · check ----------

def _draft_files(paths):
    """Draft arguments may be files or folders; a folder stands for every index.html / *.html directly in it or one level down."""
    files = []
    for p in paths:
        p = os.path.abspath(os.path.expanduser(p))
        if os.path.isdir(p):
            direct = sorted(os.path.join(p, n) for n in os.listdir(p) if n.lower().endswith(".html"))
            if direct:
                files.extend(direct)
            else:
                for sub in sorted(os.listdir(p)):
                    index = os.path.join(p, sub, "index.html")
                    if os.path.isfile(index):
                        files.append(index)
        elif os.path.isfile(p):
            files.append(p)
        else:
            err("시안 파일이 없다: %s" % p)
    return files


def run_trace(book, files, write_roots=True, layout_min=0.5, same=0.85):
    report = tracing.trace(files, os.path.join(book.folder, "refs"), book=book, layout_min=layout_min, same=same)
    if write_roots and report.roots:
        book.set_roots(report.roots, [d["name"] + "." for d in report.drafts])
    return report


def print_trace(report):
    out(report.summary)
    for line in report.lines:
        out(line)
    if report.flags:
        out("걸리는 것 %d:" % len(report.flags))
        for flag in report.flags:
            out("- " + flag)


def cmd_trace(args):
    book = open_book(args.ledger)
    if not book:
        return 2
    files = _draft_files(args.drafts)
    if not files:
        err("맞댈 시안이 없다. 시안 HTML 파일이나 그 폴더를 준다")
        return 2
    report = run_trace(book, files, write_roots=not args.no_roots, layout_min=args.layout_min, same=args.same)
    if not args.no_roots:  # --no-roots touches no file: a read-only reviewer can run it
        job = read_job(book)
        job["drafts"] = files
        write_job(book, job)
    print_trace(report)
    if args.unfound:
        for path in files:
            rows = tracing.unfound(path, os.path.join(book.folder, "refs"), limit=args.unfound)
            if rows:
                out("%s — 참고처에서 왔다고 적었지만 그 코드에 없는 선언(처음 %d개):" % (tracing.draft_name(path), len(rows)))
                for selector, decl, ids in rows:
                    out("    [%s] %s { %s }" % (ids, selector, decl))
    if not args.no_roots and report.roots:
        out("장부의 「결과물의 뿌리」에 %d줄을 적었다." % len(report.roots))
    return 1 if report.flags else 0


def cmd_check(args):
    book = open_book(args.ledger)
    if not book:
        return 2
    job = read_job(book)
    files = _draft_files(args.drafts) if args.drafts else [p for p in job.get("drafts", []) if os.path.isfile(p)]
    code = 0
    if files:
        report = run_trace(book, files)
        print_trace(report)
        code = 1 if report.flags else 0
    else:
        out("시안의 뿌리: 맞댈 시안이 없다(먼저 `design.py trace <장부> <시안 …>` 을 돌린다)")
        code = 1
    from . import trace as tracing_
    records = tracing_.seen_records(book.folder)
    full = [r for r in records if r["full"]]
    owners = sorted(set(r["owner"] for r in full if r["owner"]))
    out("본 그림: 원래 크기 %d장(%s) · 작은 그림 %d장 — 본 기록(seen.tsv)에서 셈" % (len(full), ", ".join(owners) or "없음", len(records) - len(full)))
    summary, problems = book.count()
    out(summary)
    if problems:
        out("걸리는 것 %d:" % len(problems))
        for p in problems:
            out("- " + p)
        code = 1
    from . import deck as decks
    from . import audit as audits
    for path in job.get("decks", []):
        if os.path.isfile(path):
            line, flags = decks.check_line(path)
            out(line)
            for flag in flags:
                out("- " + flag)
            code = 1 if flags else code
    for path in job.get("pages", []):
        if os.path.exists(path):
            ref_hosts, ref_urls = _foreign_hosts(book)
            line, flags = audits.audit_line(path, ref_hosts, ref_urls)
            out(line)
            for flag in flags:
                out("- " + flag)
            code = 1 if flags else code
    out("위의 줄들을 보고의 영수증 자리에 그대로 옮긴다. 걸리는 것은 고치거나, 못 고치면 보고의 「못 본 것」에 그대로 올린다.")
    return code


PUBLIC_HOSTS = frozenset((
    "fonts.googleapis.com", "fonts.gstatic.com", "use.typekit.net", "p.typekit.net", "fonts.bunny.net", "rsms.me",
    "cdn.jsdelivr.net", "unpkg.com", "cdnjs.cloudflare.com", "ajax.googleapis.com", "code.jquery.com", "cdn.tailwindcss.com",
    "www.googletagmanager.com", "www.google-analytics.com",
))


def _foreign_hosts(book):
    """What a published page must not load: (hosts, urls). The hosts are the references' own sites and the servers
    their files came from (their CDNs), leaving out public font and library services; the urls are the references'
    own files (pictures, fonts, stylesheets), whatever server they sit on."""
    hosts, urls = set(), set()
    refs = os.path.join(book.folder, "refs")
    if not os.path.isdir(refs):
        return hosts, urls
    for name in os.listdir(refs):
        folder = os.path.join(refs, name)
        if not cap.is_ref(folder):
            continue
        ref = cap.Ref(folder)
        if net.host(ref.url) and net.host(ref.url) not in net.LOCAL_HOSTS:
            hosts.add(net.site(ref.url))
        found = [s.get("label", "") for s in ref.meta.get("sheets", [])]
        try:
            with open(os.path.join(folder, "assets.tsv"), encoding="utf-8") as f:
                found += [line.split("\t")[1] for line in f if line.count("\t") >= 2]
        except OSError:
            pass
        for url in found:
            if not net.WEB.match(url):
                continue
            urls.add(net.url_key(url))
            h = net.host(url)
            if h and h not in net.LOCAL_HOSTS and h not in PUBLIC_HOSTS:
                hosts.add(h[4:] if h.startswith("www.") else h)
    return hosts, urls


# ---------- the parser ----------

def build_parser():
    parser = argparse.ArgumentParser(prog="design.py", description="design 스킬의 도구: 참고처를 받고, 뜯고, 시안을 맞댄다.")
    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("start", help="일의 자리(장부 · 참고처 폴더 · 결과물 폴더)를 만든다")
    p.add_argument("name", help="일의 짧은 이름")
    p.add_argument("--kind", choices=("web", "deck"), default="web", help="web: 웹 시안과 퍼블리싱 · deck: 발표 자료")
    p.add_argument("--out", help="결과물을 둘 폴더 (기본: design/<이름>)")
    p.add_argument("--dir", default=".deepdive", help="장부를 둘 곳 (기본: .deepdive)")
    p.add_argument("--lang", choices=("ko", "en"), default="ko", help="장부의 말 (기본: ko)")
    p.set_defaults(func=cmd_start)

    p = sub.add_parser("capture", help="참고 사이트의 HTML · CSS 를 받아 값과 배치 지도를 뽑는다")
    p.add_argument("ledger", help="장부(ledger.md)나 그 폴더")
    p.add_argument("urls", nargs="+", help="참고 사이트의 주소")
    p.add_argument("--as", dest="as_id", help="줄 번호를 정해 준다(R03). 주소가 하나일 때만")
    p.add_argument("--html-file", help="브라우저에서 뜬 DOM 파일을 쪽으로 쓴다(스크립트가 그리는 쪽 · 막힌 쪽)")
    p.add_argument("--js", action="store_true", help="스크립트 파일도 받아 둔다(움직임을 뜯어볼 때)")
    p.add_argument("--card", help="갤러리 후보 번호(C012): detail 이 받아 둔 원본 그림을 이 참고처의 shots/ 에 붙인다")
    p.add_argument("--keep-query", action="store_true", help="주소의 ?utm_… 같은 꼬리를 떼지 않는다")
    p.add_argument("--depth", type=int, default=4, help="배치 지도의 깊이 (기본 4)")
    p.add_argument("--show", type=int, default=14, help="배치 지도를 몇 줄 보일지 (기본 14)")
    p.set_defaults(func=cmd_capture)

    p = sub.add_parser("outline", help="참고처의 배치 지도를 본다")
    p.add_argument("ledger")
    p.add_argument("ref", help="참고처 번호 (R01)")
    p.add_argument("--at", help="이 요소부터 본다 (@12)")
    p.add_argument("--depth", type=int, default=4)
    p.add_argument("--limit", type=int, default=170)
    p.set_defaults(func=cmd_outline)

    p = sub.add_parser("lift", help="구획 하나를 그 구획의 CSS 와 함께 뜯는다")
    p.add_argument("ledger")
    p.add_argument("ref", help="참고처 번호 (R01)")
    p.add_argument("target", help="배치 지도의 번호(@12)나 CSS 선택자")
    p.add_argument("--name", help="조각의 이름 (기본: 번호나 선택자에서 만든다)")
    p.add_argument("--nth", type=int, default=1, help="선택자에 맞는 것 가운데 몇 번째")
    p.set_defaults(func=cmd_lift)

    p = sub.add_parser("trace", help="시안이 참고처의 코드에서 왔는지 맞댄다")
    p.add_argument("ledger")
    p.add_argument("drafts", nargs="+", help="시안 HTML 파일이나 폴더")
    p.add_argument("--no-roots", action="store_true", help="아무 파일도 고치지 않는다(장부의 뿌리 · job.json). 확인하는 눈이 쓴다")
    p.add_argument("--unfound", type=int, nargs="?", const=30, default=0, help="참고처의 코드에 없는 선언을 보인다 (기본 30개)")
    p.add_argument("--layout-min", type=float, default=0.5, help="배치 선언 가운데 이만큼은 참고처의 코드에 있어야 한다 (기본 0.5)")
    p.add_argument("--same", type=float, default=0.85, help="두 시안의 배치가 이만큼 닮으면 건다 (기본 0.85)")
    p.set_defaults(func=cmd_trace)

    p = sub.add_parser("check", help="보고 전에 모두 세어 영수증 줄을 낸다")
    p.add_argument("ledger")
    p.add_argument("drafts", nargs="*", help="시안 (주지 않으면 지난 trace 의 것)")
    p.set_defaults(func=cmd_check)

    from . import more
    more.add_commands(sub)
    return parser


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 2
    return args.func(args)
