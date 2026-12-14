"""Lecture des captures Clan Clash : Team Battle (Sum of Results) et 1v1/3v3 (progress + perf)."""
from __future__ import annotations
import re
from io import BytesIO
from PIL import Image, ImageOps, ImageFilter
try:
    import pytesseract
except ImportError:
    pytesseract = None


def _ocr(img, whitelist, psm=7):
    img = ImageOps.autocontrast(ImageOps.grayscale(img))
    img = img.resize((img.width * 3, img.height * 3), Image.LANCZOS)
    cfg = f"--psm {psm} -c tessedit_char_whitelist={whitelist}"
    return pytesseract.image_to_string(img, config=cfg).strip()


def _classify(p):
    r, g, b = p
    if b > r + 25 and b > 40:
        return "blue"
    if r > b + 25 and r > 40:
        return "red"
    return None


def find_rows(img):
    """Lignes joueurs : (côté, y0, y1), détectées par la couleur du fond (marge gauche)."""
    W, H = img.size
    xs = [int(W * f) for f in (0.012, 0.016, 0.02)]
    runs, cur = [], None
    for y in range(H):
        cls = [_classify(img.getpixel((x, y))) for x in xs]
        c = max(set(cls), key=cls.count)
        # l'en-tête du tableau est bleu clair : on l'ignore (trop lumineux)
        if c == "blue" and sum(img.getpixel((xs[1], y))) > 300:
            c = None
        if cur and cur[0] == c:
            cur[2] = y
        else:
            if cur and cur[0]:
                runs.append(cur)
            cur = [c, y, y]
    if cur and cur[0]:
        runs.append(cur)
    row_h = 0.0713 * W
    rows = []
    for side, y0, y1 in runs:
        h = y1 - y0 + 1
        if h < row_h * 0.6:
            continue
        n = max(1, round(h / row_h))
        step = h / n
        for k in range(n):
            rows.append((side, int(y0 + k * step), int(y0 + (k + 1) * step)))
    return rows


def _num(text, kind):
    t = text.replace(",", ".").replace(" ", "")
    if kind == "pct":
        m = re.search(r"(\d{1,3}(?:\.\d)?)", t.replace("%", ""))
        if not m:
            return None
        s = m.group(1)
        v = float(s)
        if "." not in s and len(s) >= 4:  # 1000 -> 100.0
            v = float(s[:-1] + "." + s[-1:])
        if "." not in s and 2 <= len(s) <= 3 and v > 100:
            v = v / 10
        return v if 0 <= v <= 100 else None
    m = re.search(r"(\d{1,2}(?:\.\d)?)", t)
    if not m:
        return None
    s = m.group(1)
    v = float(s)
    if "." not in s and len(s) >= 2:  # 217 -> 21.7
        v = float(s[:-1] + "." + s[-1:])
    return v if 0 <= v <= 40 else None


def _name(crop):
    g = ImageOps.grayscale(crop)
    m = g.point(lambda v: 0 if v > 130 else 255)
    m = m.resize((m.width * 3, m.height * 3), Image.LANCZOS)
    m = ImageOps.expand(m, border=15, fill=255)
    raw = pytesseract.image_to_string(m, config="--psm 7").strip()
    tokens = re.findall(r"[A-Za-z0-9_]{3,}", raw)
    return max(tokens, key=len) if tokens else ""


def read_battle_screen(data: bytes):
    """Retourne les lignes lues + vainqueur + MVP bleu."""
    img = Image.open(BytesIO(data)).convert("RGB")
    W, H = img.size
    out = []
    for side, y0, y1 in find_rows(img):
        pad = int((y1 - y0) * 0.12)
        a, b = y0 + pad, y1 - pad
        perf = _num(_ocr(img.crop((int(W * .335), a, int(W * .425), b)), "0123456789."), "perf")
        prog = _num(_ocr(img.crop((int(W * .43), a, int(W * .525), b)), "0123456789.%"), "pct")
        name = _name(img.crop((int(W * .085), y0 + 8, int(W * .28), y0 + (y1 - y0) // 2 + 8)))
        out.append({"side": side, "name": name, "perf": perf, "progress": prog})
    blue = [r for r in out if r["side"] == "blue"]
    red = [r for r in out if r["side"] == "red"]
    bp = max((r["progress"] for r in blue if r["progress"] is not None), default=None)
    rp = max((r["progress"] for r in red if r["progress"] is not None), default=None)
    mvp = blue[0] if blue else None  # le jeu classe par Performance Score : la 1re ligne bleue
    return {"rows": out, "blue_progress": bp, "red_progress": rp,
            "mvp": mvp["name"] if mvp else "", "mvp_perf": mvp["perf"] if mvp else None}


def _digits_vote(crop):
    g = ImageOps.grayscale(crop)
    votes = {}
    for thr in (70, 90, 110):
        b = g.point(lambda v, t=thr: 0 if v < t else 255)
        b = b.resize((b.width * 2, b.height * 2), Image.LANCZOS)
        b = ImageOps.expand(b, border=20, fill=255)
        t = pytesseract.image_to_string(
            b, config="--psm 7 -c tessedit_char_whitelist=0123456789").strip()
        if t.isdigit() and len(t) >= 3:
            votes[int(t)] = votes.get(int(t), 0) + 1
    return max(votes, key=votes.get) if votes else None


def read_team_battle(data: bytes):
    """Sum of Results des deux clans (grands chiffres sous l'en-tête)."""
    img = Image.open(BytesIO(data)).convert("RGB")
    W, H = img.size
    res = {}
    for side, (x0, x1) in {"blue": (.15, .25), "red": (.68, .78)}.items():
        res[side] = _digits_vote(img.crop((int(W * x0), int(H * .27), int(W * x1), int(H * .35))))
    return res


if __name__ == "__main__":
    import sys
    for f in sys.argv[1:]:
        d = open(f, "rb").read()
        print(f, read_team_battle(d))
        r = read_battle_screen(d)
        for row in r["rows"]:
            print("  ", row)
        print("  ->", r["blue_progress"], r["red_progress"], r["mvp"], r["mvp_perf"])
