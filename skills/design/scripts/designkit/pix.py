# -*- coding: utf-8 -*-
"""Pictures without an imaging library: how big a picture file is, and cutting a long one into screens.

Sizes are read from the file headers (PNG, JPEG, GIF, WebP, AVIF, BMP, SVG). Cutting needs a tool that can
decode the picture: Pillow if it is installed, `sips` on macOS, ImageMagick elsewhere. PNG files are cut in
pure Python when nothing else is there.
Standard library only. Python 3.9+.
"""
import os
import re
import shutil
import struct
import subprocess
import zlib

FULL_WIDTH = 1000  # a screen narrower than this is a thumbnail, not the design at its own size
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif", ".bmp", ".svg")


def image_size(path):
    """(width, height) of a picture file, or None when it cannot be told."""
    try:
        with open(path, "rb") as f:
            head = f.read(64 * 1024)
    except OSError:
        return None
    return size_of_bytes(head, path)


def size_of_bytes(head, path=""):
    try:
        if head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR":
            return struct.unpack(">II", head[16:24])
        if head[:6] in (b"GIF87a", b"GIF89a"):
            return struct.unpack("<HH", head[6:10])
        if head[:2] == b"BM":
            w, h = struct.unpack("<ii", head[18:26])
            return w, abs(h)
        if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
            kind = head[12:16]
            if kind == b"VP8X":
                return 1 + int.from_bytes(head[24:27], "little"), 1 + int.from_bytes(head[27:30], "little")
            if kind == b"VP8 ":
                w, h = struct.unpack("<HH", head[26:30])
                return w & 0x3FFF, h & 0x3FFF
            if kind == b"VP8L":
                bits = int.from_bytes(head[21:25], "little")
                return 1 + (bits & 0x3FFF), 1 + ((bits >> 14) & 0x3FFF)
        if head[:2] == b"\xff\xd8":
            i, n = 2, len(head)
            while i + 9 < n:
                if head[i] != 0xFF:
                    i += 1
                    continue
                marker = head[i + 1]
                if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                    i += 2
                    continue
                size = struct.unpack(">H", head[i + 2:i + 4])[0]
                if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                    h, w = struct.unpack(">HH", head[i + 5:i + 9])
                    return w, h
                i += 2 + size
            return None
        if head[4:8] == b"ftyp":
            at = head.find(b"ispe")
            if at > 0:
                return struct.unpack(">II", head[at + 8:at + 16])
        text = head[:4096].decode("utf-8", "replace")
        if "<svg" in text:
            m = re.search(r"<svg[^>]*>", text, re.S)
            tag = m.group(0) if m else text
            w = re.search(r"\bwidth=[\"']([\d.]+)", tag)
            h = re.search(r"\bheight=[\"']([\d.]+)", tag)
            if w and h:
                return int(float(w.group(1))), int(float(h.group(1)))
            box = re.search(r"viewBox=[\"'][\d.\s,-]*?([\d.]+)[\s,]+([\d.]+)[\"']", tag)
            if box:
                return int(float(box.group(1))), int(float(box.group(2)))
    except (struct.error, ValueError, IndexError):
        return None
    return None


VIEWABLE_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp")  # what the picture-viewing tools (Read and the like) open


def viewable_copy(path):
    """The picture as a file the viewing tools open: itself when it already is one, else a PNG beside it (same name,
    .png) made by Pillow, sips or ImageMagick. None when nothing here can decode it."""
    if path.lower().endswith(VIEWABLE_EXT):
        return path
    out = os.path.splitext(path)[0] + ".png"
    try:
        from PIL import Image  # noqa: used only when it happens to be installed
        with Image.open(path) as im:
            im.convert("RGBA" if "A" in im.getbands() else "RGB").save(out)
        return out
    except Exception:
        pass
    if shutil.which("sips"):
        if subprocess.run(["sips", "-s", "format", "png", path, "--out", out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0 \
                and image_size(out):
            return out
    magick = shutil.which("magick") or shutil.which("convert")
    if magick:
        if subprocess.run([magick, path, out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0 and image_size(out):
            return out
    return None


def is_full_size(path, min_width=FULL_WIDTH):
    size = image_size(path)
    return bool(size) and size[0] >= min_width


def pictures(folder):
    """The picture files in a folder (not below it), sorted by name."""
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return []
    return [os.path.join(folder, n) for n in names if n.lower().endswith(IMAGE_EXT)]


# ---------- PNG in pure Python (8-bit, not interlaced): enough to cut screenshots ----------

def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def read_png(path):
    """(width, height, channels, [rows as bytearray]) of an 8-bit non-interlaced PNG. Raises ValueError otherwise."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    pos, idat, palette, header = 8, [], None, None
    while pos + 8 <= len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        if kind == b"IHDR":
            header = struct.unpack(">IIBBBBB", body)
        elif kind == b"PLTE":
            palette = body
        elif kind == b"IDAT":
            idat.append(body)
        elif kind == b"IEND":
            break
        pos += 12 + length
    if not header:
        raise ValueError("no IHDR")
    width, height, depth, ctype, _c, _f, interlace = header
    if depth != 8 or interlace:
        raise ValueError("only 8-bit non-interlaced PNG is read here")
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(ctype)
    if not channels:
        raise ValueError("unknown colour type")
    raw = zlib.decompress(b"".join(idat))
    stride = width * channels
    rows, prev, at = [], bytearray(stride), 0
    for _y in range(height):
        kind = raw[at]
        line = bytearray(raw[at + 1:at + 1 + stride])
        at += 1 + stride
        if kind == 1:
            for i in range(channels, stride):
                line[i] = (line[i] + line[i - channels]) & 255
        elif kind == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif kind == 3:
            for i in range(stride):
                left = line[i - channels] if i >= channels else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 255
        elif kind == 4:
            for i in range(stride):
                left = line[i - channels] if i >= channels else 0
                up_left = prev[i - channels] if i >= channels else 0
                line[i] = (line[i] + _paeth(left, prev[i], up_left)) & 255
        rows.append(line)
        prev = line
    if ctype == 3 and palette:
        rgb = []
        for line in rows:
            out = bytearray(width * 3)
            for x, index in enumerate(line):
                out[x * 3:x * 3 + 3] = palette[index * 3:index * 3 + 3]
            rgb.append(out)
        rows, channels = rgb, 3
    return width, height, channels, rows


def write_png(path, width, height, channels, rows):
    ctype = {1: 0, 2: 4, 3: 2, 4: 6}[channels]

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + bytes(row) for row in rows)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, ctype, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def _tile_boxes(height, tile, overlap):
    boxes, y = [], 0
    step = max(1, tile - overlap)
    while y < height:
        bottom = min(height, y + tile)
        boxes.append((y, bottom))
        if bottom >= height:
            break
        y += step
    return boxes


def tiles(path, out_dir, tile=1000, overlap=60, prefix=None):
    """Cut a tall picture into screens of `tile` px, top to bottom, so each can be looked at in its own size.
    Returns (list of files written, the tool that did it). An empty list means nothing here can decode the picture."""
    size = image_size(path)
    if not size:
        return [], "none"
    width, height = size
    os.makedirs(out_dir, exist_ok=True)
    stem = prefix or os.path.splitext(os.path.basename(path))[0]
    if height <= tile * 1.25:
        return [path], "whole"
    for old in os.listdir(out_dir):  # tiles left from an earlier picture of the same name would mix in
        if re.match(r"^%s-\d{2}\.png$" % re.escape(stem), old):
            os.remove(os.path.join(out_dir, old))
    boxes = _tile_boxes(height, tile, overlap)
    names = [os.path.join(out_dir, "%s-%02d.png" % (stem, i)) for i in range(1, len(boxes) + 1)]
    try:
        from PIL import Image  # noqa: used only when it happens to be installed
        with Image.open(path) as im:
            for (top, bottom), name in zip(boxes, names):
                im.crop((0, top, width, bottom)).save(name)
        return names, "Pillow"
    except Exception:
        pass
    if path.lower().endswith(".png"):
        try:
            w, h, channels, rows = read_png(path)
            for (top, bottom), name in zip(boxes, names):
                write_png(name, w, bottom - top, channels, rows[top:bottom])
            return names, "python"
        except (ValueError, zlib.error, OSError, IndexError):
            pass
    if shutil.which("sips"):
        done = []
        for (top, bottom), name in zip(boxes, names):
            r = subprocess.run(["sips", "-s", "format", "png", "-c", str(bottom - top), str(width), "--cropOffset", str(top), "0", path, "--out", name],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if r.returncode == 0 and os.path.isfile(name):
                done.append(name)
        if len(done) == len(names):
            return done, "sips"
    magick = shutil.which("magick") or shutil.which("convert")
    if magick:
        done = []
        for (top, bottom), name in zip(boxes, names):
            r = subprocess.run([magick, path, "-crop", "%dx%d+0+%d" % (width, bottom - top, top), "+repage", name],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if r.returncode == 0 and os.path.isfile(name):
                done.append(name)
        if len(done) == len(names):
            return done, "ImageMagick"
    return [], "none"


# ---------- measuring a picture: the values an image-only reference is made of ----------

def _resampled_png(path, width):
    """A PNG copy of the picture, `width` px wide when a tool can shrink it. Returns (png path, factor, temp?)."""
    import tempfile
    size = image_size(path)
    if not size:
        return None, 1.0, False
    w, h = size
    target = min(w, width)
    if path.lower().endswith(".png") and target == w:
        return path, 1.0, False
    out = os.path.join(tempfile.mkdtemp(prefix="design-measure-"), "m.png")
    try:
        from PIL import Image  # noqa
        with Image.open(path) as im:
            im = im.convert("RGB")
            if target != w:
                im = im.resize((target, max(1, int(round(h * target / float(w))))))
            im.save(out)
        return out, w / float(target), True
    except Exception:
        pass
    if shutil.which("sips"):
        args = ["sips", "-s", "format", "png"] + (["--resampleWidth", str(target)] if target != w else []) + [path, "--out", out]
        if subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0 and os.path.isfile(out):
            got = image_size(out)
            return out, (w / float(got[0])) if got else 1.0, True
    magick = shutil.which("magick") or shutil.which("convert")
    if magick:
        if subprocess.run([magick, path, "-resize", "%dx" % target, out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0 and os.path.isfile(out):
            got = image_size(out)
            return out, (w / float(got[0])) if got else 1.0, True
    if path.lower().endswith(".png"):
        return path, 1.0, False
    return None, 1.0, False


def _hex(rgb):
    return "#%02x%02x%02x" % tuple(int(round(c)) for c in rgb[:3])


def measure(path, work_width=480, max_rows=6000):
    """Measure a picture: its background, the box its content fills (margins), its main colours and its
    horizontal bands (where the background changes, top to bottom). Values are in the picture's own pixels."""
    import collections
    size = image_size(path)
    if not size:
        return None
    work, factor, temp = _resampled_png(path, work_width)
    if not work:
        return {"error": "이 그림을 풀 도구가 없다(PNG 가 아니고 Pillow · sips · ImageMagick 도 없다)", "size": size}
    try:
        w, h, channels, rows = read_png_rows(work, max_rows)
    except (ValueError, zlib.error, OSError) as e:
        return {"error": "그림을 읽지 못했다: %s" % e, "size": size}
    finally:
        if temp:
            shutil.rmtree(os.path.dirname(work), ignore_errors=True)
    step = 1 if w <= 640 else 2

    def px(row, x):
        i = x * channels
        if channels >= 3:
            return row[i], row[i + 1], row[i + 2]
        return row[i], row[i], row[i]

    def key(c):
        return (c[0] >> 4, c[1] >> 4, c[2] >> 4)

    border = collections.Counter()
    for y in (0, 1, h - 2, h - 1):
        if 0 <= y < h:
            for x in range(0, w, step):
                border[key(px(rows[y], x))] += 1
    for y in range(0, h, max(1, h // 200)):
        for x in (0, 1, w - 2, w - 1):
            border[key(px(rows[y], x))] += 1
    bg_key = border.most_common(1)[0][0]
    sums = collections.defaultdict(lambda: [0, 0, 0, 0])
    left, right, top, bottom = w, -1, h, -1
    row_main = []
    for y in range(h):
        row = rows[y]
        local = collections.Counter()
        for x in range(0, w, step):
            c = px(row, x)
            k = key(c)
            s = sums[k]
            s[0] += c[0]
            s[1] += c[1]
            s[2] += c[2]
            s[3] += 1
            local[k] += 1
            if k != bg_key and (abs(k[0] - bg_key[0]) + abs(k[1] - bg_key[1]) + abs(k[2] - bg_key[2])) > 1:
                if x < left:
                    left = x
                if x > right:
                    right = x
                if y < top:
                    top = y
                bottom = y
        row_main.append(local.most_common(1)[0][0])
    total = float(sum(s[3] for s in sums.values())) or 1.0
    palette = sorted(sums.items(), key=lambda kv: -kv[1][3])

    def mean(k):
        s = sums[k]
        return _hex((s[0] / float(s[3]), s[1] / float(s[3]), s[2] / float(s[3])))

    colors = [(mean(k), round(100.0 * s[3] / total, 1)) for k, s in palette[:10] if s[3] / total >= 0.003]
    bands, start = [], 0
    for y in range(1, h + 1):
        if y == h or row_main[y] != row_main[start]:
            if (y - start) >= max(3, h * 0.012):
                if bands and bands[-1][2] == row_main[start]:
                    bands[-1][1] = y
                else:
                    bands.append([start, y, row_main[start]])
            start = y
    real_w, real_h = size

    def back(v):
        return int(round(v * factor))

    box = None
    if right >= 0:
        box = {"left": back(left), "right": max(0, real_w - back(right + 1)), "top": back(top), "bottom": max(0, real_h - back(bottom + 1))}
    return {
        "size": size, "work_width": w, "factor": factor, "background": mean(bg_key), "box": box, "colors": colors,
        "bands": [(back(a), back(b), mean(k)) for a, b, k in bands], "rows_read": h, "cut": h >= max_rows,
    }


def read_png_rows(path, max_rows=None):
    """read_png that stops after max_rows rows (the rest of a very tall picture is not needed to measure its top)."""
    if not max_rows:
        return read_png(path)
    size = image_size(path)
    if size and size[1] <= max_rows:
        return read_png(path)
    with open(path, "rb") as f:
        data = f.read()
    pos, idat, palette, header = 8, [], None, None
    while pos + 8 <= len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        if kind == b"IHDR":
            header = struct.unpack(">IIBBBBB", body)
        elif kind == b"PLTE":
            palette = body
        elif kind == b"IDAT":
            idat.append(body)
        elif kind == b"IEND":
            break
        pos += 12 + length
    width, height, depth, ctype, _c, _f, interlace = header
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(ctype)
    if depth != 8 or interlace or not channels:
        raise ValueError("only 8-bit non-interlaced PNG is read here")
    stride = width * channels
    need = (stride + 1) * max_rows
    d = zlib.decompressobj()
    raw = b""
    for chunk in idat:
        raw += d.decompress(chunk, max(0, need - len(raw)) or 1)
        if len(raw) >= need:
            break
    rows, prev = [], bytearray(stride)
    at = 0
    for _y in range(min(max_rows, len(raw) // (stride + 1))):
        kind = raw[at]
        line = bytearray(raw[at + 1:at + 1 + stride])
        at += 1 + stride
        if kind == 1:
            for i in range(channels, stride):
                line[i] = (line[i] + line[i - channels]) & 255
        elif kind == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif kind == 3:
            for i in range(stride):
                left = line[i - channels] if i >= channels else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 255
        elif kind == 4:
            for i in range(stride):
                left = line[i - channels] if i >= channels else 0
                up_left = prev[i - channels] if i >= channels else 0
                line[i] = (line[i] + _paeth(left, prev[i], up_left)) & 255
        rows.append(line)
        prev = line
    if ctype == 3 and palette:
        rgb = []
        for line in rows:
            out = bytearray(width * 3)
            for x, index in enumerate(line):
                out[x * 3:x * 3 + 3] = palette[index * 3:index * 3 + 3]
            rgb.append(out)
        rows, channels = rgb, 3
    return width, len(rows), channels, rows


def measure_markdown(path, m, label=None):
    """measure.md: what was measured, in words a ledger line can quote."""
    name = label or os.path.basename(path)
    if not m or m.get("error"):
        return "# 잰 값 — %s\n\n- 재지 못했다: %s\n" % (name, (m or {}).get("error", "그림이 아니다"))
    w, h = m["size"]
    out = ["# 잰 값 — %s" % name, ""]
    out.append("- 그림: %dx%d%s" % (w, h, " (폭 %dpx 로 줄여 재고 원래 크기로 되돌렸다. 1~%dpx 어긋날 수 있다)" % (m["work_width"], int(round(m["factor"]))) if m["factor"] > 1.01 else ""))
    out.append("- 바탕: %s" % m["background"])
    if m["box"]:
        b = m["box"]
        out.append("- 내용이 차지한 상자: 왼쪽 %dpx · 오른쪽 %dpx · 위 %dpx · 아래 %dpx (폭의 %.1f%% · %.1f%%)" % (
            b["left"], b["right"], b["top"], b["bottom"], 100.0 * b["left"] / w, 100.0 * b["right"] / w))
        if abs(w - 1920) > 2 and abs(w / float(h) - 16 / 9.0) < 0.02:
            k = 1920.0 / w
            out.append("- 1920 캔버스로 옮기면: 왼쪽 %dpx · 오른쪽 %dpx · 위 %dpx · 아래 %dpx" % (
                round(b["left"] * k), round(b["right"] * k), round(b["top"] * k), round(b["bottom"] * k)))
    out.append("- 많이 쓰인 색: %s" % " · ".join("%s %s%%" % (c, p) for c, p in m["colors"]))
    if len(m["bands"]) > 1:
        out.append("- 띠(위에서 아래로, 바탕이 바뀌는 곳): %s" % " · ".join("%d–%d %s" % band for band in m["bands"][:24]))
    if m.get("cut"):
        out.append("- 위쪽 %d줄만 쟀다(그림이 길다)" % m["rows_read"])
    return "\n".join(out) + "\n"
