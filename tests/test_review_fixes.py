# -*- coding: utf-8 -*-
"""Fixes from the read-only review after the first release candidate (F1–F13)."""
import json
import os
import shutil
import stat
import sys
import tempfile
import unittest

from helpers import run_cli, SKILL
from designkit import audit, cli, css, deck, lift, net, pix, trace


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def big_png(path, w=1440, h=2400):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    rows = [bytearray(b"\x80\x60\x40" * w) for _ in range(h)]
    pix.write_png(path, w, h, 3, rows)


def fake_ref(folder, url, css_text, html="<html><body><section class='x'><p>t</p></section></body></html>", meta_extra=None):
    """A captured reference without the network: what capture would have written."""
    write(os.path.join(folder, "page.html"), html)
    write(os.path.join(folder, "all.css"), css_text)
    meta = {"url": url, "final_url": url, "title": "t", "sheets": []}
    meta.update(meta_extra or {})
    write(os.path.join(folder, "meta.json"), json.dumps(meta))


class NamesAndRootsTest(unittest.TestCase):
    def test_f1_a_part_name_is_never_read_as_a_reference(self):
        self.assertEqual(lift.slug("@45"), "part45")
        self.assertEqual(trace.parse_tag("R02 part45"), (["R02"], "part45", False))
        self.assertEqual(trace.parse_tag("R02 nav1"), (["R02"], "nav1", False))
        self.assertEqual(trace.parse_tag("C05"), (["C05"], "", False))
        self.assertEqual(lift.slug("c3"), "part-c3")

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="design-review-")
        self.refs = os.path.join(self.dir, "refs")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_f2_rem_in_a_draft_follows_the_drafts_own_root_size(self):
        fake_ref(os.path.join(self.refs, "R09"), "https://ref.example/", "html {\n  font-size: 62.5%;\n}\n.x {\n  padding: 1.6rem 2.4rem;\n  gap: 3.2rem;\n  display: grid;\n}\n")
        draft = os.path.join(self.dir, "drafts", "a", "index.html")
        write(draft, "<!doctype html><html><head><style>/* @ref R09 */ html{font-size:62.5%} .x{padding:1.6rem 2.4rem;gap:3.2rem;display:grid}</style></head>"
                     "<body><section class='x' data-ref='R09'><p>t</p></section></body></html>")
        report = trace.trace([draft], self.refs)
        self.assertIn("선언 4 가운데 참고처의 코드에 있는 것 4 (100%)", report.summary)  # 1.6rem is 16px on both sides

    def test_f3_a_seen_record_without_an_owner_counts_for_no_reference(self):
        fake_ref(os.path.join(self.refs, "R09"), "https://ref.example/", ".x {\n  display: grid;\n  gap: 8px;\n  padding: 16px;\n}\n")
        big_png(os.path.join(self.refs, "R09", "shots", "live-1440.png"))
        big_png(os.path.join(self.dir, "shots", "other.png"))
        write(os.path.join(self.dir, "seen.tsv"), "owner\tpath\twidth\theight\tnote\n\tshots/other.png\t1440\t2400\t다른 그림을 본 기록\n")
        draft = os.path.join(self.dir, "drafts", "a", "index.html")
        write(draft, "<html><head><style>/* @ref R09 */ .x{display:grid;gap:8px;padding:16px}</style></head><body><section class='x' data-ref='R09'><p>t</p></section></body></html>")
        report = trace.trace([draft], self.refs)
        self.assertIn("원래 크기로 본 기록이 있는 것 0", report.summary)
        self.assertTrue(any(f.startswith("R09: 원래 크기 그림은 받아 뒀는데 본 기록이 없다") for f in report.flags), report.flags)

    def test_f4_a_part_marked_mine_stays_mine_with_a_piece_inside(self):
        fake_ref(os.path.join(self.refs, "R09"), "https://ref.example/", ".card {\n  display: grid;\n  gap: 8px;\n  padding: 16px;\n}\n")
        draft = os.path.join(self.dir, "drafts", "a", "index.html")
        write(draft, "<html><head><style>/* @ref R09 */ .card{display:grid;gap:8px;padding:16px} /* @ref mine */ .wrap{padding:40px}</style></head><body>"
                     "<section class='wrap' data-ref='mine'><h2>우리 이야기</h2><div class='card' data-ref='R09'>카드</div></section>"
                     "<section data-ref='R09'><div class='card'>a</div><div class='card'>b</div></section></body></html>")
        report = trace.trace([draft], self.refs)
        self.assertIn("참고처에서 1 · 내가 지음 1", report.summary)
        mine_rows = [r for r in report.roots if r[2] is None]
        self.assertEqual(len(mine_rows), 1)
        self.assertIn("안쪽에 R09 의 부품", mine_rows[0][1])


class AuditTest(unittest.TestCase):
    def test_f5_srcset_style_urls_and_the_references_own_files(self):
        work = tempfile.mkdtemp(prefix="design-audit-")
        try:
            page = os.path.join(work, "site", "index.html")
            write(page, '<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
                        '<title>t</title><meta name="description" content="d"></head><body><h1>t</h1>'
                        '<img alt="a" width="10" height="10" src="local.png" srcset="local.png 1x, https://cdn.refsite-assets.net/hero@2x.jpg 2x">'
                        '<div style="background-image:url(\'https://images.shared-cms.io/ref/photo.jpg\')">x</div></body></html>')
            pix.write_png(os.path.join(work, "site", "local.png"), 2, 2, 3, [bytearray(6), bytearray(6)])
            line, flags, pages = audit.audit([page], {"refsite-assets.net"}, {net.url_key("https://images.shared-cms.io/ref/photo.jpg")})
            text = "\n".join(t for l, t in flags)
            self.assertIn("참고처의 파일을 그대로 건다: https://images.shared-cms.io/ref/photo.jpg", text)
            self.assertIn("참고처의 서버에서 불러오는 것이 있다: cdn.refsite-assets.net", text)
            self.assertIn("참고처 서버 2", line)
        finally:
            shutil.rmtree(work, ignore_errors=True)


class ShotsTest(unittest.TestCase):
    def test_f6_tiles_of_an_earlier_picture_are_cleared(self):
        work = tempfile.mkdtemp(prefix="design-tiles-")
        try:
            long_one, short_one = os.path.join(work, "a", "shot.png"), os.path.join(work, "b", "shot.png")
            big_png(long_one, 400, 4000)
            big_png(short_one, 400, 2000)
            out = os.path.join(work, "tiles")
            first, how = pix.tiles(long_one, out, tile=1000)
            second, how = pix.tiles(short_one, out, tile=1000)
            left = sorted(n for n in os.listdir(out) if n.startswith("shot-"))
            self.assertEqual(len(left), len(second))
            self.assertLess(len(second), len(first))
        finally:
            shutil.rmtree(work, ignore_errors=True)

    @unittest.skipIf(os.name == "nt", "the pipe is POSIX only")
    def test_f6_drafts_are_shot_next_to_themselves_under_their_own_names(self):
        import test_shoot
        work = tempfile.mkdtemp(prefix="design-shots-")
        fake = os.path.join(work, "fake-chrome")
        with open(fake, "w", encoding="utf-8") as f:
            f.write(test_shoot.FAKE % {"python": sys.executable})
        os.chmod(fake, os.stat(fake).st_mode | stat.S_IEXEC)
        old = os.environ.get("DESIGN_BROWSER")
        os.environ["DESIGN_BROWSER"] = fake
        try:
            for name in ("a", "b"):
                write(os.path.join(work, "drafts", name, "index.html"), "<p>%s</p>" % name)
                code, text = run_cli(["shoot", os.path.join(work, "drafts", name, "index.html"), "--widths", "1440"], work)
                self.assertEqual(code, 0, text)
            self.assertTrue(os.path.isfile(os.path.join(work, "drafts", "a", "shots", "a-1440.png")))
            self.assertTrue(os.path.isfile(os.path.join(work, "drafts", "b", "shots", "b-1440.png")))
            self.assertFalse(os.path.exists(os.path.join(work, "shots")))
        finally:
            if old is None:
                os.environ.pop("DESIGN_BROWSER", None)
            else:
                os.environ["DESIGN_BROWSER"] = old
            shutil.rmtree(work, ignore_errors=True)


class DeckTimesTest(unittest.TestCase):
    def test_f7_only_real_slides_get_times(self):
        work = tempfile.mkdtemp(prefix="design-times-")
        try:
            path = os.path.join(work, "deck.html")
            write(path, '<html><body data-minutes="1"><main class="deck-stage">\n'
                        '<!-- 보기: <section class="slide"> 는 주석이다 -->\n'
                        '<section class="slide" data-ref="mine"><div class="slide-inner"><h2>하나</h2></div>'
                        '<aside class="notes"><p>첫 장에서 할 말을 조금 길게 적어 둡니다. 여러 문장이 있습니다.</p></aside></section>\n'
                        '<section class="slide"><h2>둘</h2><aside class="notes"><p>짧게.</p></aside></section>\n</main></body></html>')
            n, total = deck.write_times(path)
            self.assertEqual(n, 2)
            with open(path, encoding="utf-8") as f:
                text = f.read()
            self.assertEqual(text.count("data-seconds="), 2)
            self.assertIn('<div class="slide-inner">', text)
            self.assertIn('<!-- 보기: <section class="slide"> 는 주석이다 -->', text)
            first = text.index('data-seconds="')
            self.assertLess(first, text.index("<h2>하나</h2>"))
        finally:
            shutil.rmtree(work, ignore_errors=True)

    def test_f8_the_presenter_clock_counts_the_first_slide(self):
        with open(os.path.join(SKILL, "assets", "deck", "deck.js"), encoding="utf-8") as f:
            js = f.read()
        self.assertNotIn("if (!startedAt && (i !== index || s !== step))", js)
        self.assertIn("startedAt = Date.now();\n    root.classList.add(\"deck-presenter\");", js)


class PathsAndAddressesTest(unittest.TestCase):
    def test_f11_seen_takes_a_path_from_the_ledger_folder(self):
        work = tempfile.mkdtemp(prefix="design-seen-")
        try:
            run_cli(["start", "t", "--kind", "web"], work)
            from designkit import book as books
            folder = os.path.dirname(books.locate(work))
            big_png(os.path.join(folder, "gallery", "C01", "tiles", "image-1-01.png"), 1440, 1000)
            code, text = run_cli(["seen", ".", "gallery/C01/tiles/image-1-01.png", "--what", "첫 화면의 큰 제목과 두 단 사진"], work)
            self.assertEqual(code, 0, text)
            self.assertIn("본 기록: C01", text)
        finally:
            shutil.rmtree(work, ignore_errors=True)

    def test_f12_hangul_and_spaces_in_an_address(self):
        self.assertEqual(net.to_uri("http://x.test/그림 파일.png?q=가 나"), "http://x.test/%EA%B7%B8%EB%A6%BC%20%ED%8C%8C%EC%9D%BC.png?q=%EA%B0%80%20%EB%82%98")
        self.assertEqual(net.to_uri("http://x.test/a%20b.css"), "http://x.test/a%20b.css")

    def test_f13_media_queries_without_spaces(self):
        self.assertFalse(css.media_applies("(min-width:768px)and (max-width:1023px)", 1440))
        self.assertTrue(css.media_applies("(min-width:768px)and (max-width:1023px)", 900))
        self.assertFalse(css.media_applies("screen and(max-width:600px)", 1440))
        self.assertTrue(css.media_applies("not all and (max-width:600px)", 1440))
        self.assertTrue(css.media_applies("(max-width:600px), (min-width:1200px)", 1440))


if __name__ == "__main__":
    unittest.main()
