# -*- coding: utf-8 -*-
"""Pictures of real screens through the browser already on this machine (Chrome, Chromium, Edge, Brave).

The browser runs headless and is driven over its DevTools pipe (no port is opened, nothing is installed):
a full-page screenshot at a given width, the DOM after scripts ran (for galleries and sites drawn by
JavaScript), and the result of a script on the page (the deck engine's ?check). Where the pipe cannot be
used (Windows), the browser's own --screenshot and --dump-dom flags are used instead.
Standard library only. Python 3.9+.
"""
import base64
import glob
import json
import os
import select
import shutil
import subprocess
import sys
import tempfile
import time

SCROLL_JS = """(async () => {
  const h = () => Math.max(document.body ? document.body.scrollHeight : 0, document.documentElement.scrollHeight);
  let y = 0;
  for (let i = 0; i < 80 && y < h(); i++) { y += innerHeight * 0.8; scrollTo(0, y); await new Promise(r => setTimeout(r, 120)); }
  scrollTo(0, 0);
  await new Promise(r => setTimeout(r, 250));
  if (document.fonts && document.fonts.ready) { await document.fonts.ready; }
  return h();
})()"""
DOM_JS = "'<!doctype html>\\n' + document.documentElement.outerHTML"


class BrowserError(Exception):
    pass


def find_browser():
    """The path of a Chromium-family browser, or None. DESIGN_BROWSER chooses one by hand."""
    chosen = os.environ.get("DESIGN_BROWSER")
    if chosen:
        return chosen if (os.path.isfile(chosen) or shutil.which(chosen)) else None
    home = os.path.expanduser("~")
    apps = ("Google Chrome.app/Contents/MacOS/Google Chrome", "Chromium.app/Contents/MacOS/Chromium",
            "Microsoft Edge.app/Contents/MacOS/Microsoft Edge", "Brave Browser.app/Contents/MacOS/Brave Browser",
            "Google Chrome Canary.app/Contents/MacOS/Google Chrome Canary")
    for base in ("/Applications", os.path.join(home, "Applications")):
        for app in apps:
            path = os.path.join(base, app)
            if os.path.isfile(path):
                return path
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "microsoft-edge-stable", "brave-browser", "chrome"):
        path = shutil.which(name)
        if path:
            return path
    for env in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        root = os.environ.get(env)
        if root:
            for rel in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe", "Chromium/Application/chrome.exe"):
                path = os.path.join(root, rel)
                if os.path.isfile(path):
                    return path
    for pattern in ("Library/Caches/ms-playwright/chromium-*/chrome-mac*/Chromium.app/Contents/MacOS/Chromium",
                    "Library/Caches/ms-playwright/chromium-*/chrome-mac*/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
                    ".cache/ms-playwright/chromium-*/chrome-linux*/chrome"):
        found = sorted(glob.glob(os.path.join(home, pattern)))
        if found:
            return found[-1]
    return None


def as_url(target):
    """A file path becomes a file:// URL; addresses are left as they are."""
    if "://" in target or target.startswith(("data:", "about:")):
        return target
    path = os.path.abspath(os.path.expanduser(target))
    if os.name == "nt":
        return "file:///" + path.replace("\\", "/")
    return "file://" + path


BASE_FLAGS = ("--headless=new", "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-sync",
              "--disable-background-networking", "--disable-component-update", "--disable-default-apps", "--hide-scrollbars",
              "--mute-audio", "--disable-crash-reporter", "--disable-breakpad", "--force-color-profile=srgb", "--disable-gpu")


class Browser(object):
    """One headless browser, driven over --remote-debugging-pipe (fd 3 in, fd 4 out, messages end with NUL)."""

    def __init__(self, path=None, timeout=45):
        self.path = path or find_browser()
        if not self.path:
            raise BrowserError("이 컴퓨터에서 Chrome · Chromium · Edge · Brave 를 찾지 못했다 (DESIGN_BROWSER 로 경로를 줄 수 있다)")
        if os.name == "nt":
            raise BrowserError("pipe")
        self.timeout = timeout
        self.tmp = tempfile.mkdtemp(prefix="design-browser-")
        self.log = open(os.path.join(self.tmp, "browser.log"), "wb")
        to_child_r, self.to_child = os.pipe()
        self.from_child, from_child_w = os.pipe()

        def wire():
            import fcntl
            a = fcntl.fcntl(to_child_r, fcntl.F_DUPFD, 10)
            b = fcntl.fcntl(from_child_w, fcntl.F_DUPFD, 10)
            os.dup2(a, 3)
            os.dup2(b, 4)

        env = dict(os.environ)
        env.setdefault("MAC_CHROMIUM_TMPDIR", self.tmp)
        args = [self.path] + list(BASE_FLAGS) + ["--remote-debugging-pipe", "--user-data-dir=" + os.path.join(self.tmp, "profile"), "about:blank"]
        try:
            self.proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=self.log, stderr=self.log, close_fds=False, preexec_fn=wire, env=env)
        except OSError as e:
            raise BrowserError("브라우저를 띄우지 못했다: %s" % e)
        finally:
            os.close(to_child_r)
            os.close(from_child_w)
        self.buffer, self.events, self.next_id = b"", [], 0

    # ---- the protocol ----
    def _read(self, deadline):
        while True:
            if b"\0" in self.buffer:
                raw, self.buffer = self.buffer.split(b"\0", 1)
                try:
                    return json.loads(raw.decode("utf-8", "replace"))
                except ValueError:
                    continue
            left = deadline - time.time()
            if left <= 0:
                raise BrowserError("브라우저가 %d초 안에 답하지 않았다" % self.timeout)
            ready, _, _ = select.select([self.from_child], [], [], min(left, 1.0))
            if not ready:
                if self.proc.poll() is not None:
                    raise BrowserError("브라우저가 끝나 버렸다(코드 %s). 기록: %s" % (self.proc.returncode, self.tail_log()))
                continue
            chunk = os.read(self.from_child, 1 << 20)
            if not chunk:
                raise BrowserError("브라우저와의 연결이 끊겼다. 기록: %s" % self.tail_log())
            self.buffer += chunk

    def call(self, method, params=None, session=None, timeout=None):
        self.next_id += 1
        ident = self.next_id
        message = {"id": ident, "method": method, "params": params or {}}
        if session:
            message["sessionId"] = session
        data = json.dumps(message).encode("utf-8") + b"\0"
        try:
            while data:
                data = data[os.write(self.to_child, data):]
        except OSError as e:
            raise BrowserError("브라우저에 명령을 보내지 못했다: %s. 기록: %s" % (e, self.tail_log()))
        deadline = time.time() + (timeout or self.timeout)
        while True:
            reply = self._read(deadline)
            if reply.get("id") == ident:
                if "error" in reply:
                    raise BrowserError("%s: %s" % (method, reply["error"].get("message", reply["error"])))
                return reply.get("result", {})
            if "method" in reply:
                self.events.append(reply)

    def wait_event(self, method, session=None, timeout=None):
        for i, event in enumerate(self.events):
            if event.get("method") == method and (session is None or event.get("sessionId") == session):
                return self.events.pop(i)
        deadline = time.time() + (timeout or self.timeout)
        while True:
            event = self._read(deadline)
            if event.get("method") == method and (session is None or event.get("sessionId") == session):
                return event
            if "method" in event:
                self.events.append(event)

    def tail_log(self, n=400):
        try:
            self.log.flush()
            with open(os.path.join(self.tmp, "browser.log"), "rb") as f:
                text = f.read().decode("utf-8", "replace")
            lines = [l for l in text.splitlines() if l.strip() and "crashpad" not in l and "xattr" not in l]
            return " / ".join(lines[-3:])[-n:] or "(없음)"
        except OSError:
            return "(없음)"

    # ---- pages ----
    def open(self, url, width=1440, height=900, wait_ms=700, scroll=True, mobile=None):
        target = self.call("Target.createTarget", {"url": "about:blank"})["targetId"]
        session = self.call("Target.attachToTarget", {"targetId": target, "flatten": True})["sessionId"]
        page = Page(self, target, session)
        self.call("Page.enable", session=session)
        self.call("Emulation.setDeviceMetricsOverride", {"width": int(width), "height": int(height), "deviceScaleFactor": 1,
                                                         "mobile": bool(width < 600 if mobile is None else mobile)}, session=session)
        result = self.call("Page.navigate", {"url": url}, session=session)
        if result.get("errorText"):
            raise BrowserError("쪽을 열지 못했다: %s" % result["errorText"])
        try:
            self.wait_event("Page.loadEventFired", session=session, timeout=self.timeout)
        except BrowserError:
            page.note = "쪽이 다 뜨기 전에 %d초가 지나 그때까지의 모습을 찍었다" % self.timeout
        if scroll:
            try:
                page.evaluate(SCROLL_JS, timeout=40)
            except BrowserError:
                pass
        time.sleep(wait_ms / 1000.0)
        return page

    def close(self):
        try:
            if self.proc.poll() is None:
                try:
                    self.call("Browser.close", timeout=5)
                except BrowserError:
                    pass
                try:
                    self.proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
        finally:
            for fd in (self.to_child, self.from_child):
                try:
                    os.close(fd)
                except OSError:
                    pass
            self.log.close()
            shutil.rmtree(self.tmp, ignore_errors=True)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


class Page(object):
    def __init__(self, browser, target, session):
        self.browser, self.target, self.session, self.note = browser, target, session, ""

    def evaluate(self, expression, timeout=None):
        result = self.browser.call("Runtime.evaluate", {"expression": expression, "returnByValue": True, "awaitPromise": True},
                                   session=self.session, timeout=timeout)
        if result.get("exceptionDetails"):
            raise BrowserError("스크립트 오류: %s" % result["exceptionDetails"].get("text", "?"))
        return result.get("result", {}).get("value")

    def content_size(self):
        metrics = self.browser.call("Page.getLayoutMetrics", session=self.session)
        size = metrics.get("cssContentSize") or metrics.get("contentSize") or {}
        return int(size.get("width", 0)), int(size.get("height", 0))

    def screenshot(self, path, width, full=True, max_height=16000):
        """Write a PNG. Returns (width, height, cut?)."""
        params = {"format": "png"}
        cut = False
        height = None
        if full:
            w, h = self.content_size()
            height = max(1, min(h, max_height))
            cut = h > max_height
            params.update({"captureBeyondViewport": True, "clip": {"x": 0, "y": 0, "width": int(width), "height": height, "scale": 1}})
        data = self.browser.call("Page.captureScreenshot", params, session=self.session, timeout=90)["data"]
        with open(path, "wb") as f:
            f.write(base64.b64decode(data))
        return int(width), height, cut

    def dom(self, path):
        html = self.evaluate(DOM_JS) or ""
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)
        return len(html)

    def close(self):
        try:
            self.browser.call("Target.closeTarget", {"targetId": self.target}, timeout=10)
        except BrowserError:
            pass


def flags_only(target, out_png=None, dom_out=None, width=1440, height=900):
    """Without the pipe: the browser's own flags. The screenshot is one window high."""
    path = find_browser()
    if not path:
        raise BrowserError("브라우저를 찾지 못했다")
    tmp = tempfile.mkdtemp(prefix="design-browser-")
    env = dict(os.environ)
    env.setdefault("MAC_CHROMIUM_TMPDIR", tmp)
    base = [path] + list(BASE_FLAGS) + ["--user-data-dir=" + os.path.join(tmp, "profile"), "--window-size=%d,%d" % (width, height), "--virtual-time-budget=8000"]
    try:
        if out_png:
            r = subprocess.run(base + ["--screenshot=" + os.path.abspath(out_png), as_url(target)], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, env=env, timeout=120)
            if not os.path.isfile(out_png):
                raise BrowserError("화면을 찍지 못했다: %s" % r.stderr.decode("utf-8", "replace")[-300:])
        if dom_out:
            r = subprocess.run(base + ["--dump-dom", as_url(target)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=120)
            if not r.stdout:
                raise BrowserError("DOM 을 뜨지 못했다: %s" % r.stderr.decode("utf-8", "replace")[-300:])
            with open(dom_out, "wb") as f:
                f.write(r.stdout)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def shoot(target, out_dir, widths=(1440, 390), full=True, dom=False, name="shot", log=None):
    """Screenshots of one page at each width (and its rendered DOM once). Returns [(kind, path, note)]."""
    say = log or (lambda *a: None)
    os.makedirs(out_dir, exist_ok=True)
    url = as_url(target)
    done = []
    try:
        with Browser() as browser:
            for i, width in enumerate(widths):
                page = browser.open(url, width=width, height=900 if width >= 600 else 844)
                png = os.path.join(out_dir, "%s-%d.png" % (name, width))
                w, h, cut = page.screenshot(png, width, full=full)
                note = "%dx%s%s" % (w, h if h else "?", " (아래가 잘렸다)" if cut else "")
                if page.note:
                    note += " · " + page.note
                done.append(("png", png, note))
                if dom and i == 0:
                    html_path = os.path.join(out_dir, "%s-dom.html" % name)
                    size = page.dom(html_path)
                    done.append(("dom", html_path, "%s자" % format(size, ",")))
                page.close()
    except BrowserError as e:
        if str(e) != "pipe":
            raise
        for width in widths:
            png = os.path.join(out_dir, "%s-%d.png" % (name, width))
            flags_only(target, out_png=png, width=width, height=900)
            done.append(("png", png, "%d 폭 · 창 한 개 높이(파이프를 못 써서 쪽 전체가 아니다)" % width))
        if dom:
            html_path = os.path.join(out_dir, "%s-dom.html" % name)
            flags_only(target, dom_out=html_path)
            done.append(("dom", html_path, ""))
    return done


def run_js(target, expression, width=1920, height=1080, wait_ms=300, timeout=60):
    """Open a page and return the value of a script on it (a promise is awaited)."""
    with Browser(timeout=timeout) as browser:
        page = browser.open(as_url(target), width=width, height=height, wait_ms=wait_ms, scroll=False, mobile=False)
        value = page.evaluate(expression, timeout=timeout)
        page.close()
        return value


def pdf(target, out_pdf, timeout=90):
    """Print a page to PDF with its own @page size and backgrounds (the deck engine's ?print view)."""
    with Browser(timeout=timeout) as browser:
        page = browser.open(as_url(target), width=1920, height=1080, wait_ms=500, scroll=False, mobile=False)
        result = browser.call("Page.printToPDF", {"printBackground": True, "preferCSSPageSize": True}, session=page.session, timeout=timeout)
        with open(out_pdf, "wb") as f:
            f.write(base64.b64decode(result["data"]))
        page.close()
    return os.path.getsize(out_pdf)


def probe():
    """(works?, one line) — can a headless browser be driven here?"""
    path = find_browser()
    if not path:
        return False, "브라우저 없음 (Chrome · Chromium · Edge · Brave 를 찾지 못했다)"
    try:
        value = run_js("data:text/html,<title>ok</title><p>ok</p>", "document.title", width=320, height=200, timeout=30)
        return value == "ok", "%s — 창 없이 돈다" % os.path.basename(path) if value == "ok" else "%s — 답이 이상하다(%r)" % (os.path.basename(path), value)
    except BrowserError as e:
        return False, "%s — 띄우지 못했다: %s" % (os.path.basename(path), str(e)[:240])


if __name__ == "__main__":  # python3 shoot.py <url-or-file> <out-dir>
    for kind, path, note in shoot(sys.argv[1], sys.argv[2], dom=True):
        print(kind, path, note)
