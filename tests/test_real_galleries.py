# -*- coding: utf-8 -*-
"""What the first run against the real galleries (2026-12-11) found. Each page below keeps the shape of the live
page it stands for: Land-book's "made with" badges, Design Bookmark's related tools, Slides.Wiki's spec named only
in its page data, SlideStart's document links and its cards that scripts open."""
import os
import shutil
import struct
import tempfile
import unittest

import helpers  # noqa: F401  (puts the skill's scripts on the path)
from designkit import board, book, pix, scout


LANDBOOK_DETAIL = """<!doctype html><html><head><title>Coframe: AI-Powered CRO. A Faster Path to Revenue. - Landing design inspiration</title>
<meta property="og:site_name" content="Landbook">
<script type="application/ld+json">{"@context":"https://schema.org","@type":"CreativeWork","name":"Coframe: AI-Powered CRO. A Faster Path to Revenue.",
"url":"https://land-book.com/websites/103985-coframe","sameAs":"https://www.coframe.com/","genre":"Landing"}</script></head><body>
<aside><a id="framer-v11-sidebar-banner" href="https://framer.link/TrNWOeZ" rel="noopener sponsored" target="_blank" class="btn">Try AI workflows Partnership with Framer</a></aside>
<main><h1>Coframe: AI-Powered CRO. A Faster Path to Revenue.</h1>
<div class="website-item-info"><a class="website-item-info-btn" href="https://shopify.pxf.io/K04Mr9" data-bs-toggle="tooltip" title="This website is made with Shopify" rel="noopener sponsored" target="_blank"></a></div>
<div class="d-flex"><a href="https://www.coframe.com/?ref=land-book.com" rel="noopener" target="_blank" class="btn btn-secondary btn-sm" aria-label="Visit website"> Visit </a></div>
<img src="https://cdn.land-book.com/image/0x0:2880x4320/website/103985/full.jpg" width="2000">
<div class="website-item-info"><a class="website-item-info-btn" href="https://framer.link/VMtPEj2" title="This website is made with Framer" rel="noopener sponsored" target="_blank"></a></div>
<div class="website-item-info"><a class="website-item-info-btn" href="https://try.webflow.com/4778439" title="This website is made with Webflow" rel="noopener sponsored" target="_blank"></a></div>
<div class="d-flex"><a href="https://www.coframe.com/?ref=land-book.com" rel="noopener" target="_blank" class="btn btn-sm btn-dark">Visit</a></div>
</main></body></html>"""

DIRECTORY_DETAIL = """<!doctype html><html><head><title>Tailark — UI resources | Design Bookmark</title>
<script type="application/ld+json">[{"@context":"https://schema.org","@type":"Organization","name":"DesignBookmark","url":"https://designbookmark.com"},
{"@context":"https://schema.org","@type":"SoftwareApplication","name":"Tailark","url":"https://tailark.com"}]</script></head><body><main>
<a href="https://shutterstock.7eer.net/c/8031439/4033986/1305" target="_blank" rel="sponsored nofollow noopener" aria-label="Visit Shutterstock"><img src="/ad.png"></a>
<a href="https://www.affectui.com/?ref=designbookmark&amp;utm_source=designbookmark&amp;utm_medium=sponsor" target="_blank" rel="nofollow noopener"><img src="/cards/affect.png"></a>
<h1>Tailark</h1>
<a href="https://tailark.com/?ref=designbookmark.com&amp;utm_source=designbookmark&amp;utm_medium=referral" target="_blank" rel="noopener nofollow" aria-label="Visit Tailark" class="group relative block"><img src="/shots/tailark.webp" alt="Tailark"></a>
<a href="https://tailark.com/?ref=designbookmark.com&amp;utm_source=designbookmark&amp;utm_medium=referral" target="_blank" rel="noopener nofollow" class="inline-flex">Visit website</a>
<section><h2>Similar tools</h2>
<div class="card"><a aria-label="HeroUI" href="/tool/heroui"><img src="/shots/heroui.webp"></a>
<a href="https://www.heroui.com/?ref=designbookmark.com&amp;utm_medium=referral" target="_blank" rel="noopener nofollow" aria-label="Visit HeroUI" title="Visit website"></a></div>
<div class="card"><a aria-label="Tremor" href="/tool/tremor"><img src="/shots/tremor.webp"></a>
<a href="https://tremor.so/?ref=designbookmark.com&amp;utm_medium=referral" target="_blank" rel="noopener nofollow" aria-label="Visit Tremor" title="Visit website"></a></div>
</section>
<a href="https://shipixen.com?aff=gyJq9" target="_blank" rel="nofollow noopener" aria-label="Visit Shipixen">S</a>
</main></body></html>"""

SPEC_DETAIL = """<!doctype html><html><head><title>Chevron Investor Day — Slides.Wiki</title></head><body><main>
<h1>Chevron Investor Day</h1>
<a href="https://www-test.chevron.com/-/media/chevron/investors/documents/2023-Chevron-Investor-Day-Presentation-Only.pdf" target="_blank" rel="noopener noreferrer">Original Chevron deck (PDF)</a>
<button type="button">Download .md</button>
<section><h2>Recreate this look in Plus AI</h2><a href="https://plusai.com/?utm_source=slideswiki">Try Plus AI</a></section>
<img src="https://blob.example/thumbs/chevron/1.webp">
</main>
<script>self.__next_f.push([1,"{\\"cover\\":\\"https://blob.example/thumbs/chevron/1.webp\\",\\"specPath\\":\\"/specs/chevron.md\\",\\"deckUrl\\":\\"https://www-test.chevron.com/deck.pdf\\"}"])</script>
</body></html>"""

SLIDE_DETAIL = """<!doctype html><html><head><title>Virtual power agreements and interconnections | SlideStart</title></head><body><main>
<h1>Virtual power agreements and interconnections</h1>
<img src="https://cdn.example/slide-14562.png" width="2319">
<a rel="noopener" target="_blank" href="https://ecosperity.sg/content/dam/reports/bain-green-economy-2024.pdf.coredownload.pdf" class="sp26-source-link">View source deck</a>
<a href="https://forms.gle/4KwwTXe32sWPAyfv8" class="sp26-foot-link">Report a problem or request removal</a>
</main></body></html>"""

SCRIPT_OPENED_CARDS = """<!doctype html><html><head><title>Title Slide Examples | SlideStart</title></head><body><main>
<h1>Title</h1>
<div role="list" class="st26-grid w-dyn-items">
%s
</div></main></body></html>""" % "\n".join(
    '<div role="listitem" class="st26-item w-dyn-item"><a href="#" class="sp26-card w-inline-block">'
    '<img src="https://cdn.example/654e/slide-%d.avif" loading="lazy" alt="Deck %d" class="sp26-card-img">'
    '<div class="sp26-card-body"><div class="sp26-card-title">Deck %d</div><div class="sp26-card-meta">BCG</div></div></a></div>' % (n, n, n)
    for n in range(1, 5))


class SiteLinkTest(unittest.TestCase):
    def test_made_with_badges_and_sponsored_links_are_never_the_site(self):
        info = scout.read_detail(LANDBOOK_DETAIL, "https://land-book.com/websites/103985-coframe")
        urls = [o["url"] for o in info["outbound"]]
        self.assertTrue(urls and urls[0].startswith("https://www.coframe.com"), urls)
        self.assertTrue(info["outbound"][0]["sure"])
        for bad in ("framer.link", "pxf.io", "try.webflow.com"):
            self.assertFalse([u for u in urls if bad in u], urls)

    def test_a_directory_page_leads_to_its_own_tool_not_the_related_cards(self):
        info = scout.read_detail(DIRECTORY_DETAIL, "https://designbookmark.com/tools/tailark")
        urls = [o["url"] for o in info["outbound"]]
        self.assertTrue(urls[0].startswith("https://tailark.com"), urls)
        for bad in ("7eer.net", "affectui.com", "shipixen.com"):
            self.assertFalse([u for u in urls if bad in u], urls)

    def test_a_document_is_not_offered_as_the_site_and_nothing_unsure_is_called_the_site(self):
        info = scout.read_detail(SPEC_DETAIL, "https://slides.wiki/presentations/chevron")
        self.assertFalse([o for o in info["outbound"] if ".pdf" in o["url"]], info["outbound"])
        self.assertEqual([d["url"] for d in info["documents"]],
                         ["https://www-test.chevron.com/-/media/chevron/investors/documents/2023-Chevron-Investor-Day-Presentation-Only.pdf"])
        self.assertFalse([o for o in info["outbound"] if o["sure"]], info["outbound"])  # Plus AI is a promotion, not Chevron's site

        info = scout.read_detail(SLIDE_DETAIL, "https://www.slidestart.com/slides/slide-14562")
        self.assertEqual(len(info["documents"]), 1)
        self.assertFalse([o for o in info["outbound"] if o["sure"]], info["outbound"])  # a "report a problem" form

    def test_a_spec_named_only_in_the_page_data_is_found(self):
        info = scout.read_detail(SPEC_DETAIL, "https://slides.wiki/presentations/chevron")
        self.assertIn("https://slides.wiki/specs/chevron.md", [f["url"] for f in info["files"]])


class ListingTest(unittest.TestCase):
    def test_cards_that_scripts_open_are_still_cards(self):
        listing = scout.read_listing(SCRIPT_OPENED_CARDS, "https://www.slidestart.com/slide-type/title")
        cards = listing["cards"]
        self.assertEqual(len(cards), 4, listing["note"])
        self.assertEqual(cards[0].image, "https://cdn.example/654e/slide-1.avif")
        self.assertEqual(cards[0].href, "")
        self.assertIn("Deck 1", cards[0].title)

    def test_a_filter_the_next_page_drops_is_named(self):
        self.assertEqual(scout.dropped_filters("https://www.slidestart.com/slides?type=Title",
                                               "https://www.slidestart.com/slides?8a779cd9_page=2"), ["type"])
        self.assertEqual(scout.dropped_filters("https://land-book.com/design/landing-page?type=single-page",
                                               "https://land-book.com/design/landing-page?type=single-page&page=2"), [])
        self.assertEqual(scout.dropped_filters("https://www.lapa.ninja/post/?page=1", "https://www.lapa.ninja/post/page/2/"), [])


def _decoder_here():
    try:
        import PIL  # noqa: F401
        return True
    except ImportError:
        return bool(shutil.which("sips") or shutil.which("magick") or shutil.which("convert"))


class ViewableCopyTest(unittest.TestCase):
    """A gallery's CDN may send AVIF (Webflow does); the picture-viewing tools open PNG, JPEG, GIF and WebP."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="design-view-")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_a_picture_the_viewer_opens_is_left_as_it_is(self):
        path = os.path.join(self.dir, "a.png")
        pix.write_png(path, 4, 3, 3, [bytearray(b"\x10\x20\x30" * 4) for _ in range(3)])
        self.assertEqual(pix.viewable_copy(path), path)

    @unittest.skipUnless(_decoder_here(), "no Pillow, sips or ImageMagick to decode with")
    def test_a_picture_the_viewer_cannot_open_gets_a_png_copy_of_the_same_size(self):
        path = os.path.join(self.dir, "slide.bmp")  # BMP stands in for AVIF: both are files the viewer refuses
        w, h = 6, 4
        row = (b"\x30\x60\x90" * w)
        body = row * h
        header = b"BM" + struct.pack("<IHHI", 54 + len(body), 0, 0, 54) + struct.pack("<IiiHHIIiiII", 40, w, h, 1, 24, 0, len(body), 2835, 2835, 0, 0)
        with open(path, "wb") as f:
            f.write(header + body)
        got = pix.viewable_copy(path)
        self.assertTrue(got and got.endswith(".png"), got)
        self.assertEqual(pix.image_size(got), (w, h))


class AliasedPathTest(unittest.TestCase):
    """macOS reaches the same folder as /var/… and /private/var/… (and /tmp, /private/tmp)."""

    def setUp(self):
        self.real = os.path.realpath(tempfile.mkdtemp(prefix="design-alias-"))
        self.alias = self.real + "-alias"
        os.symlink(self.real, self.alias)
        os.makedirs(os.path.join(self.real, "gallery", "C02"))
        with open(os.path.join(self.real, "ledger.md"), "w", encoding="utf-8") as f:
            f.write("# 장부\n")

    def tearDown(self):
        os.unlink(self.alias)
        shutil.rmtree(self.real, ignore_errors=True)

    def test_a_path_through_another_name_of_the_ledger_folder_stays_inside_it(self):
        b = book.Book(os.path.join(self.real, "ledger.md"))
        self.assertEqual(b.rel(os.path.join(self.alias, "gallery", "C02", "a.png")), "gallery/C02/a.png")
        b = book.Book(os.path.join(self.alias, "ledger.md"))
        self.assertEqual(b.rel(os.path.join(self.real, "gallery", "C02", "a.png")), "gallery/C02/a.png")

    def test_the_board_links_a_picture_through_another_name_of_its_folder(self):
        self.assertEqual(board._rel(os.path.join(self.alias, "gallery", "C02", "a.png"), self.real), "gallery/C02/a.png")


if __name__ == "__main__":
    unittest.main()
