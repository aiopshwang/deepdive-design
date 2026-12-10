# -*- coding: utf-8 -*-
"""The whole road on the local bench: gallery → detail → capture → lift → drafts → trace → board → check."""
import json
import os
import re
import shutil
import tempfile
import unittest

from helpers import Bench, run_cli, SCRIPTS
from designkit import book as books, pix


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()

GOOD_DRAFT = """<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>A</title><style>
/* @ref R01 */
:root{--paper:#f4efe6;--ink:#1f1a17;--serif:"Iowan Old Style","Palatino Linotype",Palatino,Georgia,serif;--gutter:24px;--edge:clamp(20px,5vw,72px)}
.k-hero{position:relative;display:grid;grid-template-columns:repeat(12,1fr);column-gap:var(--gutter);padding:0 var(--edge) 72px}
.k-hero__media{grid-column:4/-1;grid-row:1;min-height:78vh}
.k-hero__copy{grid-column:1/span 7;grid-row:1;align-self:end;padding:48px 48px 8px 0;background:var(--paper);margin-bottom:-1px}
.k-display{margin:0 0 28px;font-family:var(--serif);font-weight:400;font-size:clamp(48px,6.4vw,104px);line-height:.98;letter-spacing:-.025em}
.k-grid{display:grid;grid-template-columns:repeat(12,1fr);grid-auto-rows:120px;gap:40px var(--gutter)}
.k-item--a{grid-column:1/span 7;grid-row:span 5}
.k-item--b{grid-column:9/span 4;grid-row:span 3}
/* @ref mine */
.note{color:#555}
</style></head><body>
<section class="k-hero" data-ref="R01 hero"><div class="k-hero__media" role="img" aria-label="찻사발"></div><div class="k-hero__copy"><h1 class="k-display">천천히 빚은 그릇</h1></div></section>
<section class="k-grid" data-ref="R01"><a class="k-item--a" href="#a">사발</a><a class="k-item--b" href="#b">접시</a></section>
<p class="note" data-ref="mine">흙과불</p>
</body></html>"""

VALUES_ONLY = """<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>C</title><style>
/* @ref R01 */
body{margin:0;font-family:Georgia,serif;color:#1f1a17;background:#f4efe6}
.split{display:grid;grid-template-columns:5fr 7fr;gap:72px;padding:140px 88px;align-items:end}
.split h1{font-size:92px;line-height:.95;letter-spacing:-.04em;margin:0}
.rail{display:grid;grid-template-columns:repeat(4,1fr);gap:2px;background:#eae2d3}
.rail figure{margin:0;aspect-ratio:3/4;background:#d9ccb6;display:grid;place-items:end start;padding:18px}
.cta{display:flex;justify-content:space-between;align-items:center;padding:56px 88px;background:#b5532a;color:#fff}
</style></head><body>
<section class="split" data-ref="R01"><h1>흙과불</h1></section>
<section class="rail" data-ref="R01"><figure>봄</figure><figure>여름</figure><figure>가을</figure></section>
<section class="cta"><strong>예약</strong></section>
</body></html>"""


class FlowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bench = Bench()
        cls.work = tempfile.mkdtemp(prefix="design-work-")
        g, l = cls.bench.gallery, cls.bench.live
        cls.out = {}
        steps = [
            ("start", ["start", "흙과불", "--kind", "web"]),
            ("scout", ["scout", ".", g + "/web/", "--pages", "2"]),
            ("scout_json", ["scout", ".", g + "/next/"]),
            ("scout_decks", ["scout", ".", g + "/decks/"]),
            ("detail", ["detail", ".", "C02"]),
            ("detail_deck", ["detail", ".", g + "/decks/seedpitch/"]),
            ("capture", ["capture", ".", l + "/kiln/?ref=benchgallery&utm_source=x", "--card", "C02"]),
            ("capture_more", ["capture", ".", l + "/folio/", l + "/pulse/", l + "/ledgerly/", l + "/aurora/"]),
            ("capture_gone", ["capture", ".", l + "/harvest/"]),
            ("lift", ["lift", ".", "R01", "section.k-hero", "--name", "hero"]),
            ("lift_at", ["lift", ".", "R02", "section.f-works", "--name", "works"]),
            ("outline_at", ["outline", ".", "R01", "--at", "@32", "--depth", "2"]),
        ]
        for name, args in steps:
            cls.out[name] = run_cli(args, cls.work)
        cls.ledger = books.locate(cls.work)
        cls.folder = os.path.dirname(cls.ledger)

    @classmethod
    def tearDownClass(cls):
        cls.bench.stop()
        shutil.rmtree(cls.work, ignore_errors=True)

    def text(self, name):
        return self.out[name][1]

    def gone_id(self):
        return [l for l in read(self.ledger).splitlines() if "/harvest/" in l][0].split("]", 1)[1].split("|")[0].strip()

    # ---- gallery ----
    def test_scout_reads_cards_follows_next_and_skips_the_ad(self):
        code, text = self.out["scout"]
        self.assertEqual(code, 0, text)
        self.assertIn("광고로 보이는 카드 1개는 뺐다", text)
        self.assertNotIn("Sponsored", text)
        self.assertIn("C04  Mira Okafor", text)
        self.assertIn("C06  Pulse 2027", text)  # page 2, one card lazy-loaded
        with open(os.path.join(self.folder, "gallery", "cards.tsv"), encoding="utf-8") as f:
            rows = f.read().splitlines()
        self.assertIn("/shots/pulse-thumb.png", "\n".join(rows))  # data-src, not the placeholder gif

    def test_a_category_page_with_few_cards_is_read_with_the_shapes_seen_before(self):
        code, text = run_cli(["scout", ".", self.bench.gallery + "/web/category/food/"], self.work)
        self.assertIn("카드 1 · 새 카드 0 — 모두 앞서 모은 카드", text)

    def test_detail_text_is_the_detail_not_the_share_links(self):
        text = read(os.path.join(self.folder, "gallery", "C02", "detail.txt"))
        self.assertIn("A ceramics studio in Porto", text)
        self.assertNotIn("Twitter", text)
        self.assertNotIn("Similar sites", text)

    def test_doctor_takes_addresses(self):
        code, text = run_cli(["doctor", "--no-browser", self.bench.gallery + "/web/"], self.work)
        self.assertIn("✓", text)
        self.assertIn("갤러리 1 가운데 열림 1", text)

    def test_scout_reads_data_embedded_for_scripts(self):
        code, text = self.out["scout_json"]
        self.assertIn("쪽에 실린 데이터(JSON)에서 읽음", text)

    def test_detail_takes_the_full_picture_and_the_live_link_not_the_neighbours(self):
        code, text = self.out["detail"]
        self.assertEqual(code, 0, text)
        self.assertIn("1440x4080 · 원래 크기", text)
        self.assertIn("/kiln/", text.split("사이트:")[1].split("\n")[0])
        self.assertNotIn("twitter", text.lower())
        card = json.loads(read(os.path.join(self.folder, "gallery", "C02", "card.json")))
        self.assertEqual(len(card["images"]), 1, card["images"])
        self.assertGreaterEqual(len(card["tiles"]), 4)
        self.assertTrue(all(pix.image_size(os.path.join(self.folder, t))[0] == 1440 for t in card["tiles"]))

    def test_detail_of_a_deck_gets_every_slide_and_the_spec(self):
        code, text = self.out["detail_deck"]
        self.assertEqual(text.count("1920x1080 · 원래 크기"), 8)
        self.assertIn("design.md", text)
        lines = [l for l in read(self.ledger).splitlines() if "/decks/seedpitch/" in l]
        self.assertTrue(lines and "design.md" in lines[0], lines)

    # ---- capture ----
    def test_capture_reads_minified_css_and_cleans_the_address(self):
        code, text = self.out["capture"]
        self.assertEqual(code, 0, text)
        self.assertIn("R01  받음", text)
        self.assertNotIn("utm_source", read(self.ledger))
        tokens = read(os.path.join(self.folder, "refs", "R01", "tokens.md"))
        self.assertIn("`#b5532a`", tokens)
        self.assertIn("repeat(12,1fr)", tokens)
        self.assertIn("max-width 900px", tokens)
        all_css = read(os.path.join(self.folder, "refs", "R01", "all.css"))
        self.assertIn("grid-column: 1/span 7;", all_css)
        shots = pix.pictures(os.path.join(self.folder, "refs", "R01", "shots"))
        self.assertTrue(shots and pix.is_full_size(shots[0]))  # --card attached the full-size picture

    def test_capture_follows_imports_inline_styles_and_utilities(self):
        code, text = self.out["capture_more"]
        self.assertEqual(code, 0, text)
        folio = json.loads(read(os.path.join(self.folder, "refs", "R02", "meta.json")))
        self.assertEqual([s["file"].split("-", 1)[1] for s in folio["sheets"]], ["typography.css", "grid.css", "main.css"])
        self.assertIn("styled-components", text)
        self.assertIn("Tailwind CSS", text)
        outline = read(os.path.join(self.folder, "refs", "R04", "outline.txt"))
        self.assertIn("390px:", outline)  # md: utilities only apply on wide screens

    def test_a_site_that_is_gone_is_reported(self):
        code, text = self.out["capture_gone"]
        self.assertEqual(code, 1)
        self.assertIn("HTTP 404", text)
        line = [l for l in read(self.ledger).splitlines() if "/harvest/" in l][0]
        self.assertTrue(line.startswith("- [!]"), line)
        self.assertIn("까닭: HTTP 404", line)

    def test_a_slide_with_a_piece_from_another_reference_keeps_both_roots(self):
        deck_card = [l for l in read(self.ledger).splitlines() if "/decks/seedpitch/" in l][0].split("]", 1)[1].split("|")[0].strip()
        path = os.path.join(self.work, "design", "흙과불", "deck", "deck.html")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write('<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>d</title><style>\n/* @ref %s */\n'
                    '.slide{background:#0e0f13;color:#f2f1ec;padding:120px 144px 96px 144px}\n</style></head><body>'
                    '<section class="slide" data-ref="%s"><h2>t</h2><div class="k-grid" data-ref="R01">x</div>'
                    '<aside class="notes"><p>말</p></aside></section></body></html>' % (deck_card, deck_card))
        code, text = run_cli(["trace", ".", path], self.work)
        self.assertIn("그림만 있는 참고처의 사양 · 잰 값에 있는 선언", text)
        self.assertRegex(read(self.ledger), r"deck\.1 \| 부분: [^|]* \| 뿌리: %s, R01" % deck_card)

    # ---- lift · outline ----
    def test_lift_brings_rules_media_variables_and_inheritance(self):
        code, text = self.out["lift"]
        self.assertEqual(code, 0, text)
        lifted = read(os.path.join(self.folder, "refs", "R01", "lift", "hero.css"))
        self.assertIn(".k-hero__copy {", lifted)
        self.assertIn("@media (max-width:900px)", lifted)
        self.assertIn("--terracotta: #b5532a;", lifted)
        self.assertIn("물려받는 것", lifted)
        preview = read(os.path.join(self.folder, "refs", "R01", "lift", "hero.preview.html"))
        self.assertIn('<section class="k-hero">', preview)

    def test_lift_finds_the_container_query_and_fonts(self):
        code, text = self.out["lift_at"]
        self.assertIn("@container works", text)
        self.assertIn("folio grotesk", text)

    def test_outline_at_shows_the_spans(self):
        code, text = self.out["outline_at"]
        self.assertIn("열 `1/span 7`", text)
        self.assertIn("행 `span 5`", text)

    # ---- drafts ----
    def test_trace_passes_a_lifted_draft_and_flags_a_values_only_draft_and_a_recolour(self):
        drafts = os.path.join(self.work, "design", "흙과불", "drafts")
        for name, html in (("a", GOOD_DRAFT), ("b", GOOD_DRAFT.replace("#f4efe6", "#e8f0f4").replace("<title>A", "<title>B")), ("c", VALUES_ONLY)):
            os.makedirs(os.path.join(drafts, name), exist_ok=True)
            with open(os.path.join(drafts, name, "index.html"), "w", encoding="utf-8") as f:
                f.write(html)
        code, text = run_cli(["trace", ".", drafts], self.work)
        self.assertEqual(code, 1)
        summary = text.splitlines()[0]
        self.assertIn("시안 3", summary)
        a_line = [l for l in text.splitlines() if l.strip().startswith("a —")][0]
        self.assertIn("(100%)", a_line)
        self.assertIn("c: 배치를 코드에서 가져오지 않았다", text)
        self.assertIn("c: 뿌리 표시가 없는 큰 부분: section.cta", text)
        self.assertIn("a · b: 배치가 거의 같다", text)
        # --card attached a full-size picture, but nobody has looked at it yet: that is not "seen"
        self.assertIn("R01: 원래 크기 그림은 받아 뒀는데 본 기록이 없다", text)
        self.assertIn("원래 크기 그림이 있는 것 1 · 원래 크기로 본 기록이 있는 것 0", summary)
        tile = os.path.join(self.folder, "gallery", "C02", "tiles", "image-1-01.png")
        code, said = run_cli(["seen", ".", tile, "--what", "봤다"], self.work)
        self.assertEqual(code, 2, said)  # a record must say what was seen
        code, said = run_cli(["seen", ".", tile, "--what", "첫 화면: 왼쪽 7단 세리프 제목, 오른쪽 9단 사진, 미색 바탕"], self.work)
        self.assertEqual(code, 0, said)
        self.assertIn("본 기록: C02", said)
        code, text = run_cli(["trace", ".", drafts], self.work)
        self.assertNotIn("R01: 원래 크기 그림은 받아 뒀는데 본 기록이 없다", text)
        self.assertIn("원래 크기로 본 기록이 있는 것 1", text.splitlines()[0])
        code, text = run_cli(["check", "."], self.work)
        self.assertIn("본 그림: 원래 크기 1장(C02)", text)
        roots = read(self.ledger)
        self.assertIn("| 뿌리: R01", roots)
        self.assertIn("| 뿌리: 내가 지음", roots)
        tool = books.ledger()
        import contextlib, io
        gone = os.path.join(self.work, "gone.txt")
        with open(gone, "w", encoding="utf-8") as f:
            f.write("%s | 못 봄 | HTTP 404, 사이트가 없어졌다\n" % self.gone_id())
        with contextlib.redirect_stdout(io.StringIO()):
            tool.main(["fill", self.ledger, gone])
        code, text = run_cli(["board", ".", "--title", "흙과불"], self.work)
        self.assertEqual(code, 0, text)
        self.assertIn("열지 못한 참고처: %s" % self.gone_id(), read(os.path.join(self.work, "design", "흙과불", "board.html")))
        board = read(os.path.join(self.work, "design", "흙과불", "board.html"))
        self.assertEqual(board.count('class="draft"'), 3)
        self.assertIn("drafts/a/index.html", board)

    def test_the_ledger_counts_a_filled_line(self):
        all_css = read(os.path.join(self.folder, "refs", "R01", "all.css"))
        back = [l.strip() for l in all_css.splitlines()[len(all_css.splitlines()) * 2 // 3:] if len(l.strip()) > 20][0]
        front = [l.strip() for l in all_css.splitlines() if "grid-template-columns: 1fr auto 1fr" in l][0]
        notes = "R01 | 뜯어봄 | 「%s」 · 「%s」 | 편집 디자인 격자\n" % (front, back)
        tool = books.ledger()
        path = os.path.join(self.work, "notes.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(notes)
        import contextlib, io
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            tool.main(["fill", self.ledger, path])
        self.assertIn("뜯어봄 1", buffer.getvalue())
        self.assertNotIn("R01: 따온 문장이 원문에 없다", buffer.getvalue())


class DeckAndAuditTest(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.mkdtemp(prefix="design-deck-")

    def tearDown(self):
        shutil.rmtree(self.work, ignore_errors=True)

    def test_deck_new_script_check(self):
        path = os.path.join(self.work, "deck.html")
        code, text = run_cli(["deck", "new", path, "--title", "모아", "--minutes", "1", "--slides", "2"], self.work)
        self.assertEqual(code, 0, text)
        html = read(path)
        self.assertIn('id="deck-engine-js"', html)
        self.assertNotIn("http://", html.split('<script id="deck-engine-js">')[0].split("</style>")[-1])
        code, text = run_cli(["deck", "script", path, "--write-times"], self.work)
        self.assertIn("슬라이드 2장", text)
        self.assertIn('data-seconds="', read(path))
        script = read(os.path.join(self.work, "script.md"))
        self.assertIn("## 1. 모아", script)
        code, text = run_cli(["deck", "check", path], self.work)
        self.assertIn("발표 자료: 슬라이드 2 · 발표 스크립트 2 / 2", text)
        self.assertIn("목표 1분에서 10% 넘게 벗어난다", text)
        self.assertIn("보탤 만한 짧은 장: ", text)
        html = read(path).replace("<p>여기에 이 장에서 말할 것을", "여기에 이 장에서 말할 것을", 1)
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)
        code, text = run_cli(["deck", "check", path], self.work)
        self.assertIn("<p> 여는 태그", text)

    def test_audit_catches_what_a_person_would(self):
        site = os.path.join(self.work, "site")
        os.makedirs(site)
        with open(os.path.join(site, "index.html"), "w", encoding="utf-8") as f:
            f.write('<!doctype html><html><head><title></title><style>.x{color:#999;background:#aaa}</style>'
                    '<link rel="stylesheet" href="https://fonts.kiln.example/a.css"></head><body><h1>a</h1><h3>b</h3>'
                    '<img src="missing.png"><a href="#"></a><input type="email"><p>Lorem ipsum dolor sit amet</p></body></html>')
        code, text = run_cli(["audit", site, "--foreign", "kiln.example"], self.work)
        self.assertEqual(code, 1)
        for words in ("<html lang>", "viewport", "<title>", "제목 단계를 건너뛴다", "alt 가 없는 그림", "없는 파일", "이름이 없는 링크",
                      "이름표(label)가 없는 입력 칸", "참고처의 서버", "대비가 4.5 보다 낮은", "초안의 흔적"):
            self.assertIn(words, text, words)


class MeasureTest(unittest.TestCase):
    def test_measure_finds_background_margins_and_bands(self):
        work = tempfile.mkdtemp(prefix="design-measure-")
        try:
            w, h = 960, 540
            rows = []
            for y in range(h):
                row = bytearray(w * 3)
                for x in range(w):
                    c = (11, 13, 18)
                    if 60 <= y < 130 and 72 <= x < 650:
                        c = (245, 245, 240)
                    row[x * 3:x * 3 + 3] = bytes(c)
                rows.append(row)
            path = os.path.join(work, "slide.png")
            pix.write_png(path, w, h, 3, rows)
            m = pix.measure(path)
            self.assertEqual(m["background"], "#0b0d12")
            self.assertEqual(m["box"]["left"], 72)
            self.assertEqual(m["box"]["top"], 60)
            text = pix.measure_markdown(path, m)
            self.assertIn("1920 캔버스로 옮기면: 왼쪽 144px", text)
        finally:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
