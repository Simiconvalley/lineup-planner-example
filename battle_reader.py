"""Lecture des captures de Clan Clash (OCR Tesseract) : scores, gagnants, MVP, adversaire."""
from __future__ import annotations

import re
import time
from io import BytesIO
from pathlib import Path

import requests
from PIL import Image, ImageOps

try:
    import pytesseract
    _exe = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    if _exe.exists():
        pytesseract.pytesseract.tesseract_cmd = str(_exe)
except ImportError:  # l'app reste utilisable sans OCR (saisie manuelle)
    pytesseract = None


def ocr_available():
    if pytesseract is None:
        return False
    try:
        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


def _ocr(img, whitelist, psm=7):
    img = ImageOps.autocontrast(ImageOps.grayscale(img))
    img = img.resize((img.width * 3, img.height * 3), Image.LANCZOS)
    cfg = f"--psm {psm} -c tessedit_char_whitelist={whitelist}"
    return pytesseract.image_to_string(img, config=cfg).strip()


def _dark(p):
    """Fond de ligne joueur : « blue » (bleu sombre) ou « red » (rouge sombre) ; sinon None."""
    r, g, b = p
    if b > r + 25 and sum(p) < 330:
        return "blue"
    if r > b + 25 and sum(p) < 360:
        return "red"
    return None


def _is_header(p):
    r, g, b = p
    return b > r + 45 and sum(p) > 330 and b > 150


def find_layout(img):
    """Mesure la mise en page (elle change selon l'écran) : bord gauche des lignes et hauteur d'une ligne.
    Retourne (edge, row_h) ou None si ce n'est pas un écran de combat (barre d'en-tête absente)."""
    W, H = img.size
    # barre d'en-tête : bande bleu clair sur presque toute la largeur
    xs = [int(W * f) for f in (.02, .05, .08, .12, .16, .2)]  # zone de l'en-tête sans texte (avant « Region »)
    flags = [sum(_is_header(img.getpixel((x, y))) for x in xs) >= 5
             for y in range(int(H * .05), int(H * .6))]
    base = int(H * .05)
    runs, start, gap = [], None, 0
    for k, f in enumerate(flags + [False] * 12):
        if f:
            if start is None:
                start = k
            gap = 0
        elif start is not None:
            gap += 1
            if gap > 10:
                runs.append(list(range(base + start, base + k - gap + 1)))
                start, gap = None, 0
    best = max(runs, key=len, default=None)
    if not best or len(best) < H * .03:
        return None
    header_h = len(best)
    row_h = 2 * header_h
    y0 = best[-1] + 3
    ys = list(range(y0, min(H - 1, y0 + int(row_h * 6.5)), 3))
    edge = None
    for x in range(0, int(W * .2)):
        hit = sum(1 for y in ys if _dark(img.getpixel((x, y))))
        if hit >= max(6, len(ys) * .08):
            edge = x
            break
    if edge is None:
        return None
    return edge, row_h, y0


def find_rows(img):
    """Lignes joueurs : (côté, y0, y1)."""
    lay = find_layout(img)
    if not lay:
        return []
    edge, row_h, y_start = lay
    W, H = img.size
    x = edge + 6
    runs, cur = [], None
    for y in range(y_start, H):
        c = _dark(img.getpixel((x, y)))
        if cur and cur[0] == c:
            cur[2] = y
        else:
            if cur and cur[0]:
                runs.append(cur)
            cur = [c, y, y]
    if cur and cur[0]:
        runs.append(cur)
    rows = []
    for side, y0, y1 in runs:
        h = y1 - y0 + 1
        if h < row_h * 0.6:
            continue
        n = max(1, min(3, round(h / row_h)))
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


def _read_pct(img, box):
    """Progression « 48.4% » : vote entre plusieurs modes de lecture."""
    votes = {}
    g = ImageOps.autocontrast(ImageOps.grayscale(img.crop(box)))
    g = g.resize((g.width * 3, g.height * 3), Image.LANCZOS)
    for psm in (7, 8, 13):
        txt = pytesseract.image_to_string(g, config=f"--psm {psm} -c tessedit_char_whitelist=0123456789.%").strip()
        v = _num(txt, "pct")
        if v is not None:
            votes[v] = votes.get(v, 0) + (2 if re.fullmatch(r"\d{1,3}\.\d%?", txt) else 1)
    return max(votes, key=votes.get) if votes else None


def read_battle_screen(data: bytes):
    """Retourne les lignes lues, le nombre de joueurs de chaque côté, les progressions et le MVP bleu."""
    img = Image.open(BytesIO(data)).convert("RGB")
    lay = find_layout(img)
    out, rows = [], []
    if lay:
        edge, header_row_h, _ = lay
        rows = find_rows(img)
        row_h = sorted(r[2] - r[1] for r in rows)[len(rows) // 2] if rows else header_row_h  # hauteur réelle
        c = lambda k: int(edge + k * row_h)  # colonnes mesurées en « hauteurs de ligne » depuis le bord gauche
        for side, y0, y1 in rows:
            pad = int((y1 - y0) * 0.12)
            a, b = y0 + pad, y1 - pad
            perf = _num(_ocr(img.crop((c(4.75), a, c(5.85), b)), "0123456789."), "perf")
            prog = _read_pct(img, (c(5.85), a, c(7.35), b))
            name = _name(img.crop((c(1.15), y0 + int(row_h * .06), c(3.7), y0 + int(row_h * .5))))
            out.append({"side": side, "name": name, "perf": perf, "progress": prog})
    blue = [r for r in out if r["side"] == "blue"]
    red = [r for r in out if r["side"] == "red"]
    bp = max((r["progress"] for r in blue if r["progress"] is not None), default=None)
    rp = max((r["progress"] for r in red if r["progress"] is not None), default=None)
    mvp = blue[0] if blue else None  # le jeu classe par Performance Score : la 1re ligne bleue
    return {"rows": out, "blue_n": len(blue), "red_n": len(red), "blue_progress": bp, "red_progress": rp,
            "mvp": mvp["name"] if mvp else "", "mvp_perf": mvp["perf"] if mvp else None}


def _find_anchors(img):
    """Positions (x, y, w, h) des mots « Results » et « Participants: » (gauche puis droite) du Team Battle."""
    W, H = img.size
    y0, y1 = int(H * .05), int(H * .6)
    c = ImageOps.autocontrast(ImageOps.grayscale(img.crop((0, y0, W, y1))))
    c = c.resize((c.width * 2, c.height * 2))
    d = pytesseract.image_to_data(c, config="--psm 11", output_type=pytesseract.Output.DICT)
    res, par = [], []
    for k, t in enumerate(d["text"]):
        box = (d["left"][k] / 2, d["top"][k] / 2 + y0, d["width"][k] / 2, d["height"][k] / 2)
        low = t.strip().lower()
        if low.startswith("results"):
            res.append(box)
        elif low.startswith("participant"):
            par.append(box)
    return sorted(res), sorted(par)


def _digits_vote(crop):
    g = ImageOps.grayscale(crop)
    votes = {}
    for thr in (70, 90, 110):
        b = g.point(lambda v, t=thr: 0 if v < t else 255)
        for sc in (2, 3):
            m = b.resize((b.width * sc, b.height * sc), Image.LANCZOS)
            m = ImageOps.expand(m, border=20, fill=255)
            for psm in (7, 13):
                t = pytesseract.image_to_string(
                    m, config=f"--psm {psm} -c tessedit_char_whitelist=0123456789").strip()
                if t.isdigit() and len(t) >= 3:
                    votes[int(t)] = votes.get(int(t), 0) + 1
    return max(votes, key=votes.get) if votes else None


def read_team_battle(data: bytes):
    """Sum of Results des deux clans : chiffres situés entre « Results » et « Participants: » (mise en page variable)."""
    img = Image.open(BytesIO(data)).convert("RGB")
    res, par = _find_anchors(img)
    out = {"blue": None, "red": None}
    for side, k in (("blue", 0), ("red", 1)):
        if len(res) > k and len(par) > k:
            rx, ry, rw, rh = res[k]
            px, py, pw, ph = par[k]
            box = (int(rx + rw + rw * .25), int(ry - rh * .9), int(px - pw * .05), int(ry + rh * 2.6))
            if box[2] > box[0]:
                out[side] = _digits_vote(img.crop(box))
    return out


def _banner_votes(g, votes):
    for psm in (7, 11):
        t = re.sub(r"[^A-Z]", "", pytesseract.image_to_string(g, config=f"--psm {psm}").upper())
        if re.search(r"VICT|ICTOR|CTORY|VCTOR", t):
            votes["win"] += 1
        if re.search(r"DEFE|EFEAT|FEAT|DEFEA", t):
            votes["loss"] += 1


def read_tb_banner(data: bytes):
    """Résultat du Team Battle lu sur la bannière « VICTORY » / « DEFEAT » : « win », « loss » ou None.
    Cherche dans toute la moitié haute de l'image : la position change selon l'écran et le recadrage."""
    img = Image.open(BytesIO(data)).convert("RGB")
    W, H = img.size
    for box in ((.3, .1, .7, .3), (0, 0, 1, .55)):  # zone habituelle d'abord, puis toute la moitié haute
        c = img.crop((int(W * box[0]), int(H * box[1]), int(W * box[2]), int(H * box[3])))
        votes = {"win": 0, "loss": 0}
        base = ImageOps.autocontrast(ImageOps.grayscale(c))
        for g in (base, ImageOps.invert(base)):
            g = g.resize((max(1, g.width * 2 if c.width < 2000 else g.width), max(1, g.height * 2 if c.width < 2000 else g.height)))
            _banner_votes(g, votes)
        if votes["win"] != votes["loss"]:
            return "win" if votes["win"] > votes["loss"] else "loss"
    return None


def _fixed_header(img):
    W, H = img.size
    g = ImageOps.grayscale(img.crop((int(W * .26), 0, int(W * .78), int(H * .1))))
    for thr in (110, 90, 130):
        m = g.point(lambda v, t=thr: 0 if v > t else 255).resize((g.width * 3, g.height * 3), Image.LANCZOS)
        m = ImageOps.expand(m, border=15, fill=255)
        tokens = re.findall(r"[A-Za-z0-9_]{2,}", pytesseract.image_to_string(m, config="--psm 7"))
        if len(tokens) >= 2:
            return tokens[0], tokens[-1]
    return "", ""


def read_header(data: bytes):
    """Noms des deux équipes lus dans l'en-tête de la capture Team Battle (« OurTeam VS Opponent »).
    Si le nom lu est incohérent (capture recadrée), le résultat reste vide ou faux : l'import le signale."""
    img = Image.open(BytesIO(data)).convert("RGB")
    us, opp = _fixed_header(img)
    if opp.lower() in ("the", "sum", "participants", "results", "winner", "points", "will"):
        return us, ""
    return us, opp


def read_opponent(data: bytes):
    return read_header(data)[1]


def screen_shape(data: bytes):
    """(lignes bleues, lignes rouges) d'une capture de combat ; (0, 0) pour une capture Team Battle."""
    rows = find_rows(Image.open(BytesIO(data)).convert("RGB"))
    return sum(r[0] == "blue" for r in rows), sum(r[0] == "red" for r in rows)


def _is_team_battle(img):
    """Capture Team Battle : grands panneaux clairs, bleu à gauche et rose à droite."""
    W, H = img.size
    def frac(x0, x1, test):
        pts = [img.getpixel((int(W * (x0 + (x1 - x0) * i / 11)), int(H * (.42 + .4 * j / 11)))) for i in range(12) for j in range(12)]
        return sum(1 for p in pts if test(p)) / len(pts)
    left = frac(.1, .45, lambda p: sum(p) > 420 and p[2] > p[0] + 25)
    right = frac(.55, .9, lambda p: sum(p) > 420 and p[0] > p[2] + 5 and p[0] > p[1] + 10)
    return left > .3 and right > .3


def classify_screen(data: bytes):
    """« F » = combat (au moins un joueur d'un côté), « T » = Team Battle, « X » = autre écran à ignorer."""
    img = Image.open(BytesIO(data)).convert("RGB")
    if find_rows(img):
        return "F"
    return "T" if _is_team_battle(img) else "X"


def list_attachments(token: str, channel_id: str):
    """Toutes les images du thread, de la plus ancienne à la plus récente (sans les télécharger)."""
    out = []
    for message in discord_messages(token, channel_id):
        for index, att in enumerate(message.get("attachments", []), start=1):
            name = att.get("filename", "").lower()
            if att.get("content_type", "").startswith("image/") or name.endswith((".png", ".jpg", ".jpeg", ".webp")):
                out.append({"name": att.get("filename", f"image-{index}"), "url": att["url"],
                            "message_id": message["id"], "timestamp": message.get("timestamp", "")})
    return out


def download_attachment(att):
    response = requests.get(att["url"], timeout=30)
    if response.status_code == 429:
        time.sleep(float(response.json().get("retry_after", 1)) + 0.2)
        response = requests.get(att["url"], timeout=30)
    response.raise_for_status()
    return {**att, "bytes": response.content}


def split_battles(images, per_battle=11, latest_fights=0):
    """Découpe une suite d'images (ordre chronologique) en clashs.

    Règle : un clash = quelques captures Team Battle (nombre variable) puis exactement 11 captures de combat
    (V1-V5, L1-L2, Gen, A1-A2, Final). Les combats se comptent depuis la fin de chaque série.
    latest_fights : si > 0, les N dernières images sont forcées en « combat » sans les classer (secours).
    Retourne une liste de {"tb": [...], "fights": [...] | None, "partial": nb, "images": [...]}, du plus ancien au plus récent."""
    runs = []
    forced_start = max(0, len(images) - latest_fights) if latest_fights else len(images)
    for index, img in enumerate(images):
        kind = "F" if index >= forced_start else classify_screen(img["bytes"])
        if kind == "X":
            continue  # écran sans rapport (récompenses MVP, menu…)
        if runs and runs[-1][0] == kind:
            runs[-1][1].append(img)
        else:
            runs.append([kind, [img]])
    battles, pending = [], []
    for kind, items in runs:
        if kind == "T":
            pending = items
            continue
        k, rem = divmod(len(items), per_battle)
        if rem:  # série de combats incomplète : une capture manque (ou en trop)
            battles.append({"tb": pending, "fights": None, "partial": rem, "images": pending + items[:rem]})
            pending = []
        for c in range(k):
            chunk = items[rem + c * per_battle: rem + (c + 1) * per_battle]
            battles.append({"tb": pending, "fights": chunk, "partial": 0, "images": pending + chunk})
            pending = []
    if pending:  # Team Battle sans aucun combat derrière
        battles.append({"tb": pending, "fights": None, "partial": 0, "images": pending})
    return battles


def discord_messages(token: str, channel_id: str):
    headers = {"Authorization": f"Bot {token}", "User-Agent": "ClanClashResults/1.0"}
    url = f"https://discord.com/api/v10/channels/{channel_id}/messages"
    messages, before = [], None
    while True:
        params = {"limit": 100}
        if before:
            params["before"] = before
        response = requests.get(url, headers=headers, params=params, timeout=30)
        if response.status_code == 429:
            retry_after = response.json().get("retry_after", 1)
            time.sleep(float(retry_after) + 0.2)
            continue
        response.raise_for_status()
        page = response.json()
        if not page:
            break
        messages.extend(page)
        before = page[-1]["id"]
        if len(page) < 100:
            break
    return sorted(messages, key=lambda item: (item.get("timestamp", ""), item["id"]))


def fetch_images(token: str, channel_id: str):
    images = []
    messages = discord_messages(token, channel_id)
    with_images = [message for message in messages if any(
        item.get("content_type", "").startswith("image/")
        or item.get("filename", "").lower().endswith((".png", ".jpg", ".jpeg", ".webp"))
        for item in message.get("attachments", [])
    )]
    # A battle is normally split across the two most recent image posts in the thread.
    for message in with_images[-2:]:
        for index, attachment in enumerate(message.get("attachments", []), start=1):
            filename = attachment.get("filename", "").lower()
            content_type = attachment.get("content_type", "")
            if not content_type.startswith("image/") and not filename.endswith((".png", ".jpg", ".jpeg", ".webp")):
                continue
            response = requests.get(attachment["url"], timeout=30)
            if response.status_code == 429:
                time.sleep(float(response.json().get("retry_after", 1)) + 0.2)
                response = requests.get(attachment["url"], timeout=30)
            response.raise_for_status()
            images.append({
                "name": attachment.get("filename", f"image-{index}"),
                "message_id": message["id"],
                "timestamp": message.get("timestamp", ""),
                "bytes": response.content,
            })
    return images


