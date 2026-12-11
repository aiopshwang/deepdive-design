# -*- coding: utf-8 -*-
"""Read a gallery: the cards on a listing page, the way to its next page, and what a detail page leads to
(the full-size picture, the live site, files such as a design spec).

No gallery is hard-coded. Cards are found as the repeated block that holds a link and a picture, and when a
gallery draws its cards with scripts, the data it embeds in the page (JSON) is read instead. A card is a
thumbnail: looking at cards is a skim. The detail page and the live site are where the design is.
Standard library only. Python 3.9+.
"""
import json
import re
import urllib.parse

from . import capture, dom, net

SOCIAL = (
    "twitter.com", "x.com", "facebook.com", "pinterest.com", "linkedin.com", "instagram.com", "youtube.com", "youtu.be",
    "t.me", "threads.net", "reddit.com", "wa.me", "api.whatsapp.com", "tiktok.com", "medium.com", "bsky.app",
    "producthunt.com", "discord.gg", "discord.com", "apps.apple.com", "play.google.com", "chrome.google.com",
    "addtoany.com", "sharethis.com", "buffer.com", "getpocket.com", "news.ycombinator.com", "mastodon.social",
)
VISIT = re.compile(r"visit|view (?:the )?(?:live|site|website)|live site|open (?:site|website)|launch|go to (?:site|website)|website|사이트|바로가기|방문", re.I)
VISIT_CLASS = re.compile(r"visit|website|external|launch|outbound|site-link|live", re.I)
NEXT_TEXT = re.compile(r"^\s*(next|next page|older|older posts|more|load more|show more|다음|다음 페이지|더 보기|›|»|→|>)\s*$", re.I)
IMAGE_FILE = re.compile(r"\.(png|jpe?g|webp|avif|gif)(?:$|[?#])", re.I)
SPEC_FILE = re.compile(r"\.(md|markdown|pdf|pptx|key|fig|sketch|zip|json|txt)(?:$|[?#])", re.I)
_BG = re.compile(r"background(?:-image)?\s*:[^;]*url\(\s*[\"']?([^\"')]+)", re.I)
_SIZE_IN_URL = re.compile(r"(?:[?&](?:w|width)=(\d{2,5}))|(?:[-_/](\d{3,4})x\d{2,5}\b)|(?:[-_@](\d)x\b)")
LINK_KEYS = ("url", "href", "link", "permalink", "path", "detailUrl", "detail_url", "pageUrl", "page_url")
SITE_KEYS = ("website", "websiteUrl", "website_url", "siteUrl", "site_url", "site", "domain", "liveUrl", "live_url", "externalUrl", "external_url", "source_url")
IMAGE_KEYS = ("screenshot", "fullImage", "full_image", "image", "img", "cover", "preview", "poster", "thumbnail", "thumb", "imageUrl", "image_url", "src", "picture")
TITLE_KEYS = ("title", "name", "headline", "label")
TAG_KEYS = ("tags", "categories", "category", "styles", "types", "industry", "industries", "colors", "topics")
SLUG_KEYS = ("slug", "id", "uid", "handle")


class Card(object):
    """One candidate found on a gallery page."""

    def __init__(self):
        self.title = self.href = self.image = self.outbound = self.text = ""
        self.tags, self.source, self.group = [], "html", ""

    def key(self):
        return net.url_key(self.href or self.outbound or self.image)


def _image_of(node, base):
    """The best picture a node carries: the largest srcset candidate, a lazy attribute, src, or a background."""
    for el in node.walk():
        if el.tag in ("img", "source"):
            for attr in ("srcset", "data-srcset", "data-lazy-srcset"):
                best = capture.best_from_srcset(el.get(attr))
                if best and not best.startswith("data:"):
                    return net.absolutize(base, best)
            for attr in ("data-src", "data-lazy-src", "data-original", "data-lazy", "src"):
                v = el.get(attr)
                if v and not v.startswith("data:"):
                    return net.absolutize(base, v)
        elif el.tag == "video" and el.get("poster"):
            return net.absolutize(base, el.get("poster"))
        style = el.get("style")
        if style:
            m = _BG.search(style)
            if m and not m.group(1).startswith("data:"):
                return net.absolutize(base, m.group(1))
        for attr in ("data-bg", "data-background", "data-background-image"):
            if el.get(attr):
                return net.absolutize(base, el.get(attr))
    return None


def _has_image(node):
    for el in node.walk():
        if el.tag in ("img", "picture", "video"):
            return True
        style = el.get("style")
        if (style and "url(" in style) or el.get("data-bg") or el.get("data-background"):
            return True
    return False


def _links(node, base):
    out = []
    for el in node.walk():
        if el.tag == "a" and el.get("href"):
            full = net.absolutize(base, el.get("href"))
            if full:
                out.append((el, full))
    return out


def _child_signature(el):
    classes = sorted(el.classes)
    return el.tag + ("." + classes[0] if classes else "")


def _is_social(url):
    d = net.domain(url)
    h = net.site(url)
    return any(d == s or h == s or h.endswith("." + s) for s in SOCIAL)


def _is_external(url, page_url):
    """Does this link leave the gallery for a site of its own? Social and share links do not count. On a local test
    bench the same machine on another port is another site."""
    a, b = urllib.parse.urlsplit(url), urllib.parse.urlsplit(page_url)
    if not a.hostname:
        return False
    if net.domain(url) == net.domain(page_url):
        return a.hostname in net.LOCAL_HOSTS and a.port != b.port
    return not _is_social(url)


AD_CLASS = re.compile(r"(^|[-_])(ad|ads|advert|advertisement|sponsor|sponsored|promo|promoted)($|[-_])", re.I)
AD_TEXT = re.compile(r"\b(sponsored|advertisement|promoted|ad)\b|광고|스폰서", re.I)
RELATED = re.compile(r"similar|related|more like|you may also|recommended|also like|other sites|비슷한|관련|추천", re.I)


def is_ad(node):
    """A sponsored block that sits in the grid like a card."""
    for el in [node] + node.elements():
        if any(AD_CLASS.search(c) for c in el.classes):
            return True
    small = [el.text(40) for el in node.walk() if el.tag in ("span", "small", "p", "em", "b", "strong", "h3", "h4", "div") and el.text(40)]
    return any(AD_TEXT.search(t) and len(t) <= 40 for t in small[:6])


def in_related(node):
    """Is this inside a "similar sites" / "related" block (by its class or the heading it starts with)?"""
    for a in node.ancestors():
        if any(RELATED.search(c) for c in a.classes) or RELATED.search(a.get("id") or ""):
            return True
        if a.tag in ("section", "aside", "div") :
            for child in a.elements()[:2]:
                if child.tag in dom.HEADINGS and RELATED.search(child.text(60)):
                    return True
    return False


def _opened_by_scripts(node, base, group):
    """A card whose link a script handles (<a href="#">, javascript:, data-href): it still has a picture and a name.
    Its detail cannot be opened by address, so its picture is what `detail` takes."""
    clickable = None
    for el in node.walk():
        href = (el.get("href") or "").strip()
        if el.tag == "a" and (not href or href.startswith(("#", "javascript:"))):
            clickable = el
        elif el.get("data-href") or el.get("data-url"):
            clickable = el
        if clickable is not None:
            break
    image = _image_of(node, base)
    if clickable is None or not image:
        return None
    card = Card()
    card.group, card.source, card.image = group, "script-link", image
    target = net.absolutize(base, clickable.get("data-href") or clickable.get("data-url") or "")
    card.href = target or ""
    alt = next((el.get("alt").strip() for el in node.walk() if el.tag == "img" and (el.get("alt") or "").strip()), "")
    card.title = node.heading(120) or alt or node.text(80)
    if not card.title:
        return None
    text = node.text(260)
    if text and text != card.title:
        card.text = text
    return card


def _card_from(node, base, page_url, group):
    links = _links(node, base)
    if not _has_image(node) or is_ad(node):
        return None
    if not links:
        return _opened_by_scripts(node, base, group)
    card = Card()
    card.group = group
    card.image = _image_of(node, base) or ""
    inside, heading, first_internal = None, None, None
    for el, full in links:
        external = _is_external(full, page_url)
        if external and not card.outbound and not is_promotion(el, full):
            card.outbound = net.clean_url(full)
            continue
        if external or _is_social(full):
            continue
        if inside is None and _has_image(el):
            inside = full
        if heading is None and any(a.tag in dom.HEADINGS for a in el.ancestors()):
            heading = full
        if first_internal is None:
            first_internal = full
    card.href = inside or heading or first_internal or ""
    if not card.href and not card.outbound:
        return None
    head = node.heading(120)
    alt = ""
    for el in node.walk():
        if el.tag == "img" and (el.get("alt") or "").strip():
            alt = el.get("alt").strip()
            break
    label = ""
    for el, full in links:
        if full == card.href:
            label = (el.get("title") or el.get("aria-label") or "").strip() or label
    card.title = head or alt or label or node.text(80)
    seen = set()
    for el, full in links:
        if full in (card.href, card.outbound):
            continue
        text = el.text(40)
        if text and len(text) <= 32 and text.lower() not in seen and not _is_external(full, page_url):
            seen.add(text.lower())
            card.tags.append(text)
    text = node.text(260)
    if text and text != card.title:
        card.text = text
    return card


def cards_from_html(root, page_url, hints=()):
    """The cards of a listing page: every repeated block (three or more alike under one parent, or one or more when
    the block is built like the cards of an earlier page: `hints`) that holds a link and a picture.
    Returns (cards, [(group label, count)])."""
    base = page_url
    base_el = root.find("base")
    if base_el is not None and base_el.get("href"):
        base = urllib.parse.urljoin(page_url, base_el.get("href"))
    groups = []
    for parent in root.walk():
        if parent.tag in ("head", "script", "style", "svg", "select", "nav", "footer"):
            continue
        if any(a.tag in ("nav", "footer") for a in parent.ancestors()):
            continue
        kids = [k for k in parent.elements() if k.tag not in ("script", "style", "template", "br")]
        if len(kids) < (1 if hints else 3):
            continue
        by_sig = {}
        for k in kids:
            by_sig.setdefault(_child_signature(k), []).append(k)
        depth = sum(1 for _ in parent.ancestors())
        for sig, members in by_sig.items():
            need = 1 if sig in hints else 3
            if len(members) < need:
                continue
            found = []
            for m in members:
                card = _card_from(m, base, page_url, "%s > %s" % (parent.label(2), sig))
                if card:
                    found.append((m, card))
            if len(found) >= need:
                groups.append((depth, "%s > %s" % (parent.label(2), sig), found))
    # The deepest repeated blocks are the cards; a block that holds cards (a row, a column, a section) is not one.
    groups.sort(key=lambda g: (-g[0], -len(g[2])))
    cards, seen, summary, taken, holders, parents = [], set(), [], set(), set(), []
    for depth, label, found in groups:
        fresh = []
        for node, card in found:
            if id(node) in taken or id(node) in holders:
                continue
            k = card.key()
            if k in seen:
                continue
            fresh.append((node, card))
        if len(fresh) < (1 if label.split(" > ")[-1] in hints else 3):
            continue
        for node, card in fresh:
            for inner in node.walk():
                taken.add(id(inner))
            for a in node.ancestors():
                holders.add(id(a))
            seen.add(card.key())
            cards.append(card)
            if node.parent is not None and all(node.parent is not p for p in parents):
                parents.append(node.parent)
        summary.append((label, len(fresh)))
    summary.sort(key=lambda g: -g[1])
    cards_from_html.ads = sum(1 for p in parents for k in p.elements() if _has_image(k) and _links(k, base) and is_ad(k))
    return cards, summary


def _first(d, keys):
    for k in keys:
        v = d.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
        if isinstance(v, dict):
            for inner in ("url", "src", "href", "original", "large", "full"):
                if isinstance(v.get(inner), str) and v[inner].strip():
                    return v[inner].strip()
    return ""


def _tag_words(d):
    out = []
    for k in TAG_KEYS:
        v = d.get(k)
        items = v if isinstance(v, list) else [v] if isinstance(v, (str, dict)) else []
        for item in items:
            word = item if isinstance(item, str) else _first(item, TITLE_KEYS + ("slug",)) if isinstance(item, dict) else ""
            if word and len(word) <= 40 and word not in out:
                out.append(word)
    return out[:12]


def _looks_like_item(d):
    return isinstance(d, dict) and bool(_first(d, TITLE_KEYS)) and bool(_first(d, IMAGE_KEYS) or _first(d, LINK_KEYS + SITE_KEYS))


def cards_from_json(data, page_url):
    """Cards from data a page embeds for its scripts: every list of three or more objects that carry a title and a
    picture or a link. Returns (cards, [(where, count)])."""
    cards, summary, seen = [], [], set()

    def walk(node, path):
        if isinstance(node, list):
            items = [x for x in node if _looks_like_item(x)]
            if len(items) >= 3 and len(items) >= len(node) * 0.6:
                fresh = 0
                for d in items:
                    card = Card()
                    card.source, card.group = "json", path or "(top)"
                    card.title = _first(d, TITLE_KEYS)
                    link, sitelink, image = _first(d, LINK_KEYS), _first(d, SITE_KEYS), _first(d, IMAGE_KEYS)
                    if link and (link.startswith(("/", "http")) or "/" in link):
                        card.href = net.absolutize(page_url, link) or ""
                    if sitelink:
                        full = sitelink if net.WEB.match(sitelink) else ("https://" + sitelink if re.match(r"^[\w.-]+\.[a-z]{2,}(/|$)", sitelink) else "")
                        if full:
                            card.outbound = net.clean_url(full)
                    if image:
                        card.image = net.absolutize(page_url, image) or ""
                    card.tags = _tag_words(d)
                    slug = _first(d, SLUG_KEYS)
                    if not card.href and not card.outbound:
                        card.text = "slug: %s" % slug if slug else ""
                    k = card.key() or card.title
                    if k in seen:
                        continue
                    seen.add(k)
                    cards.append(card)
                    fresh += 1
                if fresh:
                    summary.append((path or "(top)", fresh))
                return
            for i, x in enumerate(node[:400]):
                walk(x, path)
        elif isinstance(node, dict):
            for k, v in node.items():
                if isinstance(v, (list, dict)):
                    walk(v, (path + "." + str(k)) if path else str(k))

    walk(data, "")
    return cards, summary


def embedded_json(root):
    """The JSON blobs a page carries for its scripts: [(label, parsed data)]."""
    out = []
    for node in root.find_all("script"):
        kind = (node.get("type") or "").lower()
        ident = node.get("id") or ""
        text = capture._own_text(node).strip()
        if not text:
            continue
        if kind in ("application/json", "application/ld+json") or ident in ("__NEXT_DATA__", "__NUXT_DATA__"):
            try:
                out.append((ident or kind, json.loads(text)))
            except ValueError:
                continue
        else:
            m = re.match(r"^(?:window\.)?(__NUXT__|__INITIAL_STATE__|__APOLLO_STATE__|__PRELOADED_STATE__|__DATA__)\s*=\s*(\{.*\})\s*;?\s*$", text, re.S)
            if m:
                try:
                    out.append((m.group(1), json.loads(m.group(2))))
                except ValueError:
                    continue
    return out


def drawn_by_scripts(root, text):
    """A short reason when the page looks like an empty shell that scripts fill in, else ''."""
    body = root.find("body")
    words = len(body.text()) if body is not None else 0
    if "self.__next_f.push" in text and words < 600:
        return "Next.js(app router)가 스크립트로 그리는 쪽이다"
    if words < 200 and root.find("script") is not None:
        return "본문이 거의 비어 있다. 스크립트가 그리는 쪽이다"
    return ""


def find_next(root, page_url):
    """The address of the next listing page, if the page names one."""
    for node in root.find_all("link", "a"):
        rel = (node.get("rel") or "").lower().split()
        if "next" in rel and node.get("href"):
            return net.absolutize(page_url, node.get("href"))
    for node in root.find_all("a"):
        if not node.get("href"):
            continue
        label = node.text(30) or node.get("aria-label") or node.get("title") or ""
        classes = " ".join(node.classes).lower()
        if NEXT_TEXT.match(label) or re.search(r"(^|[\s_-])next([\s_-]|$)", classes):
            full = net.absolutize(page_url, node.get("href"))
            if full and net.url_key(full) != net.url_key(page_url):
                return full
    # no "next" link: a numbered page link one above the page we are on
    here = urllib.parse.urlsplit(page_url)
    m = re.search(r"(?:[?&]page=|/page/)(\d+)", here.path + "?" + here.query)
    current = int(m.group(1)) if m else 1
    for node in root.find_all("a"):
        full = net.absolutize(page_url, node.get("href"))
        if not full or net.site(full) != net.site(page_url):
            continue
        p = urllib.parse.urlsplit(full)
        m = re.search(r"(?:[?&]page=|/page/)(\d+)", p.path + "?" + p.query)
        if m and int(m.group(1)) == current + 1:
            return full
    return None


def read_listing(text, page_url, hints=()):
    """Read one gallery page. Returns a dict: cards, groups, next, note, title, signatures (for the next page)."""
    root = dom.parse(text)
    cards, groups = cards_from_html(root, page_url, hints)
    source = "html"
    json_cards, json_groups = [], []
    for label, data in embedded_json(root):
        got, where = cards_from_json(data, page_url)
        json_cards.extend(got)
        json_groups.extend(("%s: %s" % (label, w), n) for w, n in where)
    note = ""
    if len(json_cards) > len(cards):  # the data the page embeds knows more cards than its markup shows
        cards, groups, source = json_cards, json_groups, "json"
    if not cards:
        note = drawn_by_scripts(root, text) or "되풀이되는 카드(링크와 그림이 든 묶음 셋 이상)를 찾지 못했다"
    title = root.find("title")
    ads = getattr(cards_from_html, "ads", 0) if source == "html" else 0
    return {
        "cards": cards, "groups": groups, "next": find_next(root, page_url), "note": note, "source": source,
        "title": title.text(160) if title is not None else "", "signatures": [g.split(" > ")[-1] for g, n in groups], "ads": ads,
    }


# ---------- a detail page ----------

def _declared_width(el, url):
    """How wide a picture says it is: its width attribute, its srcset descriptor, or a size written in its address."""
    try:
        w = int(float(el.get("width") or 0)) if el is not None else 0
    except ValueError:
        w = 0
    if el is not None:
        for attr in ("srcset", "data-srcset"):
            for part in (el.get(attr) or "").split(","):
                bits = part.strip().split()
                if len(bits) > 1 and bits[-1].endswith("w"):
                    try:
                        w = max(w, int(float(bits[-1][:-1])))
                    except ValueError:
                        pass
    m = _SIZE_IN_URL.search(url)
    if m:
        w = max(w, int(m.group(1) or m.group(2) or 0))
    return w


DOC_FILE = re.compile(r"\.(pdf|pptx?|key|docx?|xlsx?|zip)(?:$|[?#])", re.I)
AFFILIATE_HOST = re.compile(r"(?:^|\.)(?:framer\.link|try\.webflow\.com|pxf\.io|7eer\.net|sjv\.io|evyy\.net|partnerlinks\.io|awin1\.com|"
                            r"shareasale\.com|linksynergy\.com|amzn\.to|skimresources\.com)$", re.I)
AFFILIATE_QUERY = re.compile(r"(?:^|&)(?:aff|affiliate|aff_id|affid|irclickid)=|(?:^|&)utm_medium=(?:sponsor|sponsored|affiliate|paid|cpc|ads?)(?:&|$)", re.I)
MADE_WITH = re.compile(r"\bmade (?:with|in|on)\b|\bbuilt (?:with|on)\b|\bpowered by\b|\bpartnership\b|\bsponsored\b|"
                       r"\btry (?:framer|webflow|shopify|wix|squarespace)\b", re.I)
SPEC_IN_DATA = re.compile(r"""\\?["']((?:https?://[^"'\\\s<>]+)?/[^"'\\\s<>]*?\.(?:md|markdown))\\?["']""", re.I)
NAME_NOISE = frozenset("website websites site design designs landing page pages inspiration examples example template templates "
                       "presentation presentations slide slides deck decks home best free ideas with your from this that tool tools "
                       "resource resources gallery".split())
_LD_SKIP = ("Organization", "WebSite", "BreadcrumbList", "ListItem", "SearchAction", "ImageObject")


def is_promotion(el, url):
    """A paid or partner link, never the reference's site: rel=sponsored, an ad class, an affiliate host or parameter,
    or a "made with Framer" kind of badge."""
    if "sponsored" in (el.get("rel") or "").lower().split():
        return True
    if any(AD_CLASS.search(c) for c in el.classes):
        return True
    parts = urllib.parse.urlsplit(url)
    if AFFILIATE_HOST.search(parts.hostname or "") or AFFILIATE_QUERY.search(parts.query):
        return True
    said = " ".join(x for x in (el.text(80), el.get("title") or "", el.get("aria-label") or "") if x)
    return bool(MADE_WITH.search(said))


def _ld_links(root, page_url):
    """The addresses a page's structured data gives for its subject (sameAs · url), the gallery's own left out."""
    found = set()

    def walk(node):
        if isinstance(node, list):
            for x in node:
                walk(x)
        elif isinstance(node, dict):
            kinds = node.get("@type")
            kinds = kinds if isinstance(kinds, list) else [kinds]
            if not any(k in _LD_SKIP for k in kinds):
                for key in ("sameAs", "url"):
                    for v in (node.get(key) if isinstance(node.get(key), list) else [node.get(key)]):
                        if isinstance(v, str) and net.WEB.match(v) and _is_external(v, page_url):
                            found.add(net.url_key(net.clean_url(v)))
            for v in node.values():
                if isinstance(v, (list, dict)):
                    walk(v)

    for label, data in embedded_json(root):
        if label == "application/ld+json":
            walk(data)
    return found


def _named_by_page(url, names):
    """Does the page's own name (its h1 and title) name this site? coframe.com ↔ "Coframe: AI-Powered CRO"."""
    label = net.domain(url).split(".")[0].lower()
    squeezed = re.sub(r"[^a-z0-9]", "", names.lower())
    if len(label) >= 4 and label in squeezed:
        return True
    words = [w for w in re.findall(r"[a-z0-9]+", names.lower()) if len(w) >= 4 and w not in NAME_NOISE]
    return any(w in label for w in words)


def dropped_filters(start, next_url):
    """The filters of the address a scout started from that its next-page link no longer carries (page counters and
    tracking left out). A gallery that filters with scripts links its next page without them."""
    a = urllib.parse.parse_qs(urllib.parse.urlsplit(start).query, keep_blank_values=True)
    b = urllib.parse.parse_qs(urllib.parse.urlsplit(next_url).query, keep_blank_values=True)
    return [k for k in a if k not in b and not re.search(r"(?:^|_)(?:page|p|pg|paged|offset|start|cursor|after|before)$", k, re.I)
            and not net._TRACKING.match(k)]


def picture_key(url):
    """The same picture at another size: host, folder and file name without the size the gallery put in it
    (`-480`, `-960w`, `@2x`, `_1200x800`) or the query."""
    parts = urllib.parse.urlsplit(url or "")
    folder, _, name = parts.path.rpartition("/")
    stem = re.sub(r"\.[a-z0-9]{2,5}$", "", name, flags=re.I)
    stem = re.sub(r"[-_@](?:\d{2,4}w?|\d+x\d*|[1-4]x)$", "", stem, flags=re.I)
    return (parts.netloc.lower(), folder, stem.lower()) if stem else None


def read_detail(text, page_url, card_image=""):
    """Read a gallery's detail page. Returns a dict: title, description, tags, images (best first), outbound (best
    first; each says whether it is surely the reference's own site), documents (decks and reports it links to, which
    are not pages), files, and the page's own text facts. When the listing's picture of this card is on the page,
    that picture leads: the slides or sites around it belong to other cards."""
    root = dom.parse(text)
    base = page_url
    images, seen = [], set()

    def add_image(url, weight, where, el=None):
        if not url or url.startswith("data:"):
            return
        full = net.absolutize(base, url)
        if not full or full in seen:
            return
        seen.add(full)
        images.append({"url": full, "weight": weight + _declared_width(el, full), "where": where})

    main = root.find("main") or root.find("article") or root.find("body") or root
    for node in root.find_all("a"):
        href = node.get("href") or ""
        if IMAGE_FILE.search(href) and not in_related(node):
            add_image(href, 6000, "그림 파일로 가는 링크", node.find("img"))
    for node in main.walk():
        if node.tag in ("img", "source") and in_related(node):
            continue
        if node.tag in ("img", "source"):
            in_chrome = any(a.tag in ("nav", "header", "footer", "aside") for a in node.ancestors())
            best = capture.best_from_srcset(node.get("srcset") or node.get("data-srcset"))
            for url in (best, node.get("data-src"), node.get("data-original"), node.get("src")):
                if url:
                    add_image(url, 0 if in_chrome else 2000, "img", node)
                    break
        elif node.tag == "video" and node.get("poster"):
            add_image(node.get("poster"), 1500, "video poster", node)
    for node in root.find_all("meta"):
        if (node.get("property") or node.get("name") or "").lower() in ("og:image", "twitter:image", "og:image:secure_url"):
            add_image(node.get("content"), 1000, "og:image")
    own = picture_key(card_image)
    images.sort(key=lambda i: (not (own and picture_key(i["url"]) == own), -i["weight"]))

    title = root.find("h1") or root.find("title")
    names = " ".join(n.text(160) for n in (root.find("h1"), root.find("title")) if n is not None)
    described_by_data = _ld_links(root, page_url)
    outbound, documents, files, seen_out, counts = [], [], [], set(), {}
    links = _links(root, base)
    for el, full in links:
        if _is_external(full, page_url) and not is_promotion(el, full):
            key = net.url_key(net.clean_url(full))
            counts[key] = counts.get(key, 0) + 1
    for el, full in links:
        if SPEC_FILE.search(full) and net.site(full) == net.site(page_url):
            if full not in [f["url"] for f in files]:
                files.append({"url": full, "label": el.text(60) or el.get("download") or ""})
            continue
        if not _is_external(full, page_url) or is_promotion(el, full):
            continue
        clean = net.clean_url(full)
        key = net.url_key(clean)
        if key in seen_out:
            continue
        seen_out.add(key)
        label = el.text(60) or el.get("aria-label") or el.get("title") or ""
        if DOC_FILE.search(urllib.parse.urlsplit(full).path):
            documents.append({"url": full, "label": label})
            continue
        rel = (el.get("rel") or "").lower()
        visit = bool(VISIT.search(label) or VISIT.search(el.get("title") or ""))
        by_data, by_name = key in described_by_data, _named_by_page(clean, names)
        score = 0
        if visit:
            score += 5
        if VISIT_CLASS.search(" ".join(el.classes)):
            score += 3
        if "nofollow" in rel or "external" in rel:
            score += 2
        if (el.get("target") or "") == "_blank":
            score += 1
        if any(a.tag in ("footer", "nav") for a in el.ancestors()):
            score -= 4
        if in_related(el):
            score -= 4
        if net.site(clean) and net.site(clean).split(".")[0] in label.lower().replace(" ", ""):
            score += 2
        if urllib.parse.urlsplit(clean).path.strip("/") == "":
            score += 1
        score += (8 if by_data else 0) + (4 if by_name else 0) + min(counts.get(key, 1) - 1, 3)
        outbound.append({"url": clean, "label": label, "score": score,
                         "sure": bool(by_data or by_name or visit or VISIT_CLASS.search(" ".join(el.classes)))})
    outbound.sort(key=lambda o: (-o["sure"], -o["score"]))
    for m in SPEC_IN_DATA.finditer(text):  # a spec named only in the data scripts read (a download button, not a link)
        full = net.absolutize(page_url, m.group(1).replace("\\/", "/"))
        if full and net.site(full) == net.site(page_url) and full not in [f["url"] for f in files]:
            files.append({"url": full, "label": "쪽의 데이터에 적힌 사양"})

    described = [n.get("content") for n in root.find_all("meta") if (n.get("name") or n.get("property") or "").lower() in ("description", "og:description")]
    tags = []
    for el, full in _links(main, base):
        if in_related(el):
            continue
        text_ = el.text(40)
        if text_ and len(text_) <= 28 and net.site(full) == net.site(page_url) and re.search(r"/(tag|tags|category|categories|style|styles|type|types|industry|color|colors|topic|collection|collections|design)/", full):
            if text_ not in tags:
                tags.append(text_)
    return {
        "title": title.text(160) if title is not None else "",
        "description": (described[0] or "")[:400] if described else "",
        "tags": tags[:16], "images": images, "outbound": outbound, "documents": documents, "files": files,
        "note": drawn_by_scripts(root, text),
    }


def detail_text(text):
    """The reading text of a detail page: the block that holds its h1, without navigation, share links and
    "similar sites". One block per line, so a ledger can quote its back half meaningfully."""
    root = dom.parse(text)
    h1 = root.find("h1")
    box = None
    if h1 is not None:
        for a in h1.ancestors():
            if a.tag in ("article", "main", "section"):
                box = a
                break
    box = box or root.find("main") or root.find("article") or root.find("body") or root
    lines = []

    def skip(n):
        if n.tag in ("nav", "header", "footer", "form", "script", "style", "noscript", "template", "aside", "button"):
            return True
        if in_related(n) or any(RELATED.search(c) for c in n.classes):
            return True
        links = n.find_all("a") if n.tag != "a" else [n]
        if links and all(_is_social(net.absolutize("http://x.invalid/", l.get("href")) or "") for l in links if l.get("href")) and n.tag in ("p", "div", "ul", "li"):
            return any(l.get("href") for l in links)
        return False

    def walk(n):
        for c in n.elements():
            if skip(c):
                continue
            if c.tag in ("h1", "h2", "h3", "h4", "p", "li", "figcaption", "dt", "dd", "td", "blockquote"):
                t = c.text()
                if t:
                    lines.append(t)
            elif c.tag == "img" and (c.get("alt") or "").strip():
                lines.append("[그림] " + c.get("alt").strip())
            else:
                walk(c)

    walk(box)
    seen, out = set(), []
    for line in lines:
        if line not in seen:
            seen.add(line)
            out.append(line)
    return "\n".join(out) + ("\n" if out else "")
