# -*- coding: utf-8 -*-
"""Fetching pages and files. One polite request at a time; no cookies, no scripts run.

The tool fetches whatever URL it is given, like curl. Standard library only. Python 3.9+.
"""
import gzip
import os
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

AGENT = os.environ.get("DESIGN_AGENT") or "Mozilla/5.0 (compatible; deepdive-design)"
MAX_BYTES = 8 * 1024 * 1024
LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1")
WEB = re.compile(r"^https?://", re.I)
_TRACKING = re.compile(r"^(utm_[a-z_]+|ref|ref_src|ref_url|referrer|source|via|fbclid|gclid|mc_cid|mc_eid|igshid)$", re.I)
_last_hit = {}


class FetchError(Exception):
    """A fetch that did not bring the file back. str() is a short reason a person can read."""


class Page(object):
    """What came back: the final URL after redirects, the content type and the bytes."""

    def __init__(self, url, final, status, ctype, data):
        self.url, self.final, self.status, self.ctype, self.data = url, final, status, ctype, data

    def text(self):
        return decode(self.data, self.ctype)


def decode(data, content_type=""):
    names = []
    m = re.search(r"charset=([\w.-]+)", content_type or "", re.I)
    if m:
        names.append(m.group(1))
    if data[:3] == b"\xef\xbb\xbf":
        names.insert(0, "utf-8-sig")
    m = re.search(br"<meta[^>]+charset=[\"']?([\w.-]+)", data[:4096], re.I) or re.search(br"@charset\s+[\"']([\w.-]+)[\"']", data[:200], re.I)
    if m:
        names.append(m.group(1).decode("ascii", "replace"))
    for name in names + ["utf-8"]:
        try:
            return data.decode(name)
        except (LookupError, UnicodeDecodeError):
            continue
    return data.decode("utf-8", "replace")


def host(url):
    return (urllib.parse.urlsplit(url).hostname or "").lower()


def site(url):
    """The host without a leading www., for telling one site from another."""
    h = host(url)
    return h[4:] if h.startswith("www.") else h


_SECOND_LEVEL = frozenset(("co", "com", "org", "net", "ac", "or", "go", "ne", "edu", "gov"))


def domain(url):
    """The part of a host that names its owner: blog.example.com → example.com, shop.example.co.kr → example.co.kr."""
    h = host(url)
    labels = h.split(".")
    if len(labels) <= 2 or re.match(r"^[\d.:]+$", h):
        return h
    if len(labels[-1]) == 2 and labels[-2] in _SECOND_LEVEL:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def origin(url):
    p = urllib.parse.urlsplit(url)
    return "%s://%s" % (p.scheme, p.netloc)


def absolutize(base, href):
    """An absolute http(s) URL for a link found on a page, or None for anchors, scripts, mail and data links."""
    href = (href or "").strip()
    if not href or href.startswith(("#", "javascript:", "mailto:", "tel:", "data:", "blob:", "about:")):
        return None
    full = urllib.parse.urldefrag(urllib.parse.urljoin(base, href))[0]
    return full if WEB.match(full) else None


def clean_url(url):
    """Drop the tracking parameters a gallery adds to its outbound links (utm_*, ref, via …)."""
    p = urllib.parse.urlsplit(url)
    query = [(k, v) for k, v in urllib.parse.parse_qsl(p.query, keep_blank_values=True) if not _TRACKING.match(k)]
    return urllib.parse.urlunsplit((p.scheme, p.netloc, p.path or "/", urllib.parse.urlencode(query), ""))


def url_key(url):
    return urllib.parse.urldefrag(url.strip())[0].rstrip("/")


def safe_name(url, fallback="file", limit=48):
    """A short file-system-safe name taken from the last part of a URL's path."""
    path = urllib.parse.urlsplit(url).path
    name = os.path.basename(path.rstrip("/")) or host(url) or fallback
    name = re.sub(r"[^\w.-]", "_", urllib.parse.unquote(name)).strip("._") or fallback
    if len(name) > limit:
        stem, ext = os.path.splitext(name)
        name = stem[:limit - len(ext)] + ext
    return name


def why(e):
    if isinstance(e, FetchError):
        return str(e)
    if isinstance(e, urllib.error.HTTPError):
        return "HTTP %d" % e.code
    if isinstance(e, urllib.error.URLError):
        return str(e.reason)
    if isinstance(e, socket.timeout):
        return "timed out"
    return str(e) or e.__class__.__name__


def to_uri(url):
    """An address as the wire wants it: Hangul and spaces in the path or query percent-encoded, a non-ASCII host in
    IDNA. Escapes already there are kept."""
    p = urllib.parse.urlsplit(url)
    netloc = p.netloc
    if p.hostname and any(ord(c) > 127 for c in p.hostname):
        try:
            netloc = netloc.replace(p.hostname, p.hostname.encode("idna").decode("ascii"))
        except UnicodeError:
            pass
    path = urllib.parse.quote(p.path, safe="/%:@!$&'()*+,;=~-._")
    query = urllib.parse.quote(p.query, safe="=&?/:%+,;@!$'()*~-._")
    fragment = urllib.parse.quote(p.fragment, safe="=&?/:%+,;@!$'()*~-._#")
    return urllib.parse.urlunsplit((p.scheme, netloc, path, query, fragment))


def fetch(url, timeout=25, max_bytes=MAX_BYTES, accept=None, referer=None):
    """Fetch one URL. Raises FetchError with a short reason."""
    if not WEB.match(url):
        raise FetchError("not an http(s) URL")
    h = host(url)
    if h not in LOCAL_HOSTS:  # do not hammer one site
        wait = 0.3 - (time.time() - _last_hit.get(h, 0))
        if wait > 0:
            time.sleep(wait)
    headers = {
        "User-Agent": AGENT,
        "Accept": accept or "text/html,application/xhtml+xml,text/css,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9,ko;q=0.8",
        "Accept-Encoding": "gzip, deflate",
    }
    if referer:
        headers["Referer"] = to_uri(referer)
    try:
        req = urllib.request.Request(to_uri(url), headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read(max_bytes + 1)
            if len(data) > max_bytes:
                raise FetchError("too large (over %d MB)" % (max_bytes // (1024 * 1024)))
            encoding = (resp.headers.get("Content-Encoding") or "").lower()
            if encoding == "gzip" or data[:2] == b"\x1f\x8b":
                try:
                    data = gzip.decompress(data)
                except (OSError, EOFError, zlib.error):
                    pass
            elif encoding == "deflate":
                try:
                    data = zlib.decompress(data)
                except zlib.error:
                    try:
                        data = zlib.decompress(data, -zlib.MAX_WBITS)
                    except zlib.error:
                        pass
            return Page(url, resp.geturl(), getattr(resp, "status", 200), resp.headers.get("Content-Type", ""), data)
    except FetchError:
        raise
    except Exception as e:  # every failure becomes one short reason
        raise FetchError(why(e))
    finally:
        _last_hit[h] = time.time()
