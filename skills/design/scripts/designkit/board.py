# -*- coding: utf-8 -*-
"""The board: one page that shows every draft side by side (desktop and phone width), why each was made, and
the references it came from, so the requester can choose by looking. Opens from the file system, no network.
Standard library only. Python 3.9+.
"""
import html
import os
import re

from . import capture, pix

STYLE = """
:root{--ink:#16181d;--mute:#667085;--line:#e4e7ec;--bg:#f6f7f9;--card:#fff;--accent:#2f6bff}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 system-ui,-apple-system,"Apple SD Gothic Neo","Noto Sans KR",sans-serif}
header{padding:32px 40px 8px;max-width:1600px;margin:0 auto}header h1{margin:0 0 6px;font-size:26px;letter-spacing:-.01em}
header p{margin:0;color:var(--mute)}.brief{margin:14px 0 0;padding:14px 18px;background:var(--card);border:1px solid var(--line);border-radius:10px;white-space:pre-wrap;font-size:14px}
main{max-width:1600px;margin:0 auto;padding:16px 40px 64px;display:grid;gap:28px}
.draft{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:22px;display:grid;gap:16px}
.draft h2{margin:0;font-size:20px}.draft .path{color:var(--mute);font-size:13px}
.draft .path a{color:var(--accent)}
.views{display:flex;gap:22px;align-items:flex-start;overflow-x:auto}
.frame{flex:none;border:1px solid var(--line);border-radius:8px;overflow:hidden;background:#fff;position:relative}
.frame iframe{border:0;transform-origin:0 0;display:block;pointer-events:auto}
.frame.desk{width:720px;height:560px}.frame.desk iframe{width:1440px;height:1120px;transform:scale(.5)}
.frame.phone{width:195px;height:422px}.frame.phone iframe{width:390px;height:844px;transform:scale(.5)}
.frame span{position:absolute;right:8px;top:6px;font-size:11px;color:var(--mute);background:rgba(255,255,255,.85);padding:1px 6px;border-radius:4px}
.notes{font-size:14px;white-space:pre-wrap;border-left:3px solid var(--line);padding:2px 0 2px 14px;color:#344054}
.refs{max-width:1600px;margin:0 auto;padding:0 40px 64px}.refs h2{font-size:18px}
.refgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:16px}
.ref{background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden;font-size:13px}
.ref img{display:block;width:100%;height:180px;object-fit:cover;object-position:top;border-bottom:1px solid var(--line)}
.ref div{padding:10px 12px}.ref b{font-size:14px}.ref a{color:var(--accent);word-break:break-all}
footer{color:var(--mute);font-size:12px;text-align:center;padding:0 0 40px}
.missed{color:#b42318;font-size:13px;margin:0 0 14px}
"""


def _rel(path, start):
    return os.path.relpath(os.path.realpath(path), os.path.realpath(start)).replace(os.sep, "/")


def _brief_lines(book):
    path = os.path.join(book.folder, "brief.md")
    if not os.path.isfile(path):
        return ""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    m = re.search(r"## 읽은 뜻\s*\n(.*?)(?:\n## |\Z)", text, re.S)
    body = m.group(1) if m else ""
    lines = [l.strip() for l in body.splitlines() if l.strip().startswith("-") and l.split(":", 1)[-1].strip()]
    return "\n".join(lines)


def _notes(draft_path):
    folder = os.path.dirname(draft_path)
    for name in ("notes.md", "NOTES.md", "README.md"):
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as f:
                return f.read().strip()
    with open(draft_path, encoding="utf-8", errors="replace") as f:
        head = f.read(6000)
    m = re.search(r"<!--\s*(?:시안 노트|notes?)\s*:?(.*?)-->", head, re.S | re.I)
    return m.group(1).strip() if m else ""


def build(book, drafts, out_path, title):
    out_dir = os.path.dirname(os.path.abspath(out_path))
    parts = ["<!doctype html><html lang=\"ko\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">",
             "<title>%s — 시안 비교</title><style>%s</style></head><body>" % (html.escape(title), STYLE)]
    parts.append("<header><h1>%s</h1><p>시안 %d개 · 데스크톱(1440)과 휴대폰(390) 폭을 반으로 줄여 보인다. 칸 안에서 눌러 보고 내려 볼 수 있다.</p>" % (html.escape(title), len(drafts)))
    brief = _brief_lines(book)
    if brief:
        parts.append("<div class=\"brief\">%s</div>" % html.escape(brief))
    parts.append("</header><main>")
    for i, path in enumerate(drafts):
        name = os.path.basename(os.path.dirname(path)) if os.path.basename(path) == "index.html" else os.path.splitext(os.path.basename(path))[0]
        rel = _rel(path, out_dir)
        notes = _notes(path)
        parts.append("<section class=\"draft\"><div><h2>시안 %s</h2><div class=\"path\"><a href=\"%s\" target=\"_blank\">%s</a> · 새 창에서 열기</div></div>" % (
            html.escape(name.upper() if len(name) <= 2 else name), html.escape(rel), html.escape(rel)))
        parts.append("<div class=\"views\"><div class=\"frame desk\"><span>1440</span><iframe loading=\"lazy\" src=\"%s\" title=\"시안 %s 데스크톱\"></iframe></div>"
                     "<div class=\"frame phone\"><span>390</span><iframe loading=\"lazy\" src=\"%s\" title=\"시안 %s 휴대폰\"></iframe></div></div>" % (
                         html.escape(rel), html.escape(name), html.escape(rel), html.escape(name)))
        if notes:
            parts.append("<div class=\"notes\">%s</div>" % html.escape(notes))
        parts.append("</section>")
    parts.append("</main>")
    refs_dir = os.path.join(book.folder, "refs")
    cards = []
    if os.path.isdir(refs_dir):
        for ident in sorted(os.listdir(refs_dir)):
            folder = os.path.join(refs_dir, ident)
            if not capture.is_ref(folder):
                continue
            ref = capture.Ref(folder)
            shots = [p for p in pix.pictures(os.path.join(folder, "shots")) if "-390" not in p]
            img = "<img src=\"%s\" alt=\"%s 화면\" loading=\"lazy\">" % (html.escape(_rel(shots[0], out_dir)), html.escape(ref.id)) if shots else ""
            cards.append("<div class=\"ref\">%s<div><b>%s</b> %s<br><a href=\"%s\" target=\"_blank\">%s</a></div></div>" % (
                img, html.escape(ref.id), html.escape(ref.meta.get("title", "")[:60]), html.escape(ref.url), html.escape(ref.url)))
    missed = [(ident, f) for mark, ident, f in book.items() if mark == "!" and ident[:1] in ("R", "C")]
    if cards or missed:
        note = ""
        if missed:
            note = "<p class=\"missed\">열지 못한 참고처: %s</p>" % " · ".join(
                "%s %s (%s)" % (html.escape(i), html.escape(f.get("무엇", "")), html.escape(f.get("까닭", ""))) for i, f in missed)
        parts.append("<section class=\"refs\"><h2>참고처 %d곳</h2>%s<div class=\"refgrid\">%s</div></section>" % (len(cards), note, "".join(cards)))
    parts.append("<footer>design 스킬이 만든 비교판 · 장부: %s</footer></body></html>" % html.escape(_rel(book.path, out_dir)))
    os.makedirs(out_dir, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))
    return out_path
