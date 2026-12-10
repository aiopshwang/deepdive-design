# -*- coding: utf-8 -*-
"""The browser driver, against a fake browser that speaks the DevTools pipe (fd 3 in, fd 4 out, NUL-separated JSON).
A real Chrome is not needed (and could not run where these tests were written)."""
import os
import shutil
import stat
import sys
import tempfile
import unittest

from helpers import run_cli
from designkit import pix, shoot

FAKE = r'''#!%(python)s
import base64, json, os, struct, sys, zlib
if "--remote-debugging-pipe" not in sys.argv:
    sys.exit(3)
def png(w, h):
    raw = b"".join(b"\x00" + b"\x10\x20\x30" * w for _ in range(h))
    def chunk(k, b):
        return struct.pack(">I", len(b)) + k + b + struct.pack(">I", zlib.crc32(k + b) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
state, buf = {"w": 0}, b""
def send(o):
    os.write(4, json.dumps(o).encode() + b"\0")
while True:
    data = os.read(3, 65536)
    if not data:
        break
    buf += data
    while b"\0" in buf:
        raw, buf = buf.split(b"\0", 1)
        m = json.loads(raw)
        meth, i = m["method"], m["id"]
        if meth == "Target.createTarget":
            send({"id": i, "result": {"targetId": "T1"}})
        elif meth == "Target.attachToTarget":
            send({"id": i, "result": {"sessionId": "S1"}})
        elif meth == "Emulation.setDeviceMetricsOverride":
            state["w"] = m["params"]["width"]
            send({"id": i, "result": {}})
        elif meth == "Page.navigate":
            state["url"] = m["params"]["url"]
            send({"method": "Page.frameStartedLoading", "params": {}, "sessionId": "S1"})
            send({"id": i, "result": {"frameId": "F1"}})
            send({"method": "Page.loadEventFired", "params": {"timestamp": 1}, "sessionId": "S1"})
        elif meth == "Runtime.evaluate":
            e = m["params"]["expression"]
            if "outerHTML" in e:
                v = "<!doctype html>\n<html><body><p>drawn by script for " + state["url"] + "</p></body></html>"
            elif "__deckCheck" in e:
                v = json.dumps({"deck": 1, "slides": 1, "minFont": 24, "perSlide": [{"n": 1, "overflow": 1, "overflowAt": ["h1.title"], "smallText": 1, "smallest": 18, "brokenImages": 0}]})
            elif e == "document.title":
                v = "ok"
            else:
                v = 2400
            send({"id": i, "result": {"result": {"type": "string", "value": v}}})
        elif meth == "Page.getLayoutMetrics":
            send({"id": i, "result": {"cssContentSize": {"width": state["w"], "height": 1800}}})
        elif meth == "Page.captureScreenshot":
            clip = m["params"].get("clip") or {"width": state["w"], "height": 900}
            send({"id": i, "result": {"data": base64.b64encode(png(int(clip["width"]), int(clip["height"]))).decode()}})
        elif meth == "Page.printToPDF":
            send({"id": i, "result": {"data": base64.b64encode(b"%%PDF-1.4 fake").decode()}})
        elif meth == "Browser.close":
            send({"id": i, "result": {}})
            sys.exit(0)
        else:
            send({"id": i, "result": {}})
'''


@unittest.skipIf(os.name == "nt", "the pipe is POSIX only")
class FakeBrowserTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="design-shoot-")
        path = os.path.join(self.dir, "fake-chrome")
        with open(path, "w", encoding="utf-8") as f:
            f.write(FAKE % {"python": sys.executable})
        os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
        self.old = os.environ.get("DESIGN_BROWSER")
        os.environ["DESIGN_BROWSER"] = path

    def tearDown(self):
        if self.old is None:
            os.environ.pop("DESIGN_BROWSER", None)
        else:
            os.environ["DESIGN_BROWSER"] = self.old
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_full_page_screenshots_at_each_width_and_the_rendered_dom(self):
        out = os.path.join(self.dir, "shots")
        done = shoot.shoot("https://example.test/", out, widths=(1440, 390), dom=True)
        kinds = [k for k, p, n in done]
        self.assertEqual(kinds, ["png", "dom", "png"])
        self.assertEqual(pix.image_size(os.path.join(out, "shot-1440.png")), (1440, 1800))
        self.assertEqual(pix.image_size(os.path.join(out, "shot-390.png")), (390, 1800))
        with open(os.path.join(out, "shot-dom.html"), encoding="utf-8") as f:
            self.assertIn("drawn by script for https://example.test/", f.read())

    def test_the_command_tiles_a_long_screenshot(self):
        code, text = run_cli(["shoot", "https://example.test/", "--out", os.path.join(self.dir, "s"), "--widths", "1440"], self.dir)
        self.assertEqual(code, 0, text)
        self.assertIn("1440x1800", text)
        self.assertIn("한 화면씩 2장", text)

    def test_probe_run_js_and_pdf(self):
        ok, line = shoot.probe()
        self.assertTrue(ok, line)
        target = os.path.join(self.dir, "deck.pdf")
        self.assertGreater(shoot.pdf("https://example.test/deck.html?print", target), 0)

    def test_deck_check_measure_reads_the_engine_result(self):
        path = os.path.join(self.dir, "deck.html")
        run_cli(["deck", "new", path, "--title", "t", "--slides", "1"], self.dir)
        code, text = run_cli(["deck", "check", path, "--measure"], self.dir)
        self.assertIn("넘침 1 · 작은 글자 1", text)
        self.assertIn("1번 슬라이드에서 화면 밖으로 넘치는 것 1개(h1.title)", text)

    def test_no_browser_says_so(self):
        os.environ["DESIGN_BROWSER"] = os.path.join(self.dir, "nothing-here")
        ok, line = shoot.probe()
        self.assertFalse(ok)
        self.assertIn("브라우저 없음", line)


if __name__ == "__main__":
    unittest.main()
