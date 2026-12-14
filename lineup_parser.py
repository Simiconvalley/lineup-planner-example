"""Lecture des lineups texte postés sur Discord."""
import re

SLOT_ORDER = ["Vg1", "Vg2", "Vg3", "Vg4", "Vg5", "Lt1", "Lt2", "Gen", "Ace1", "Ace2", "Final"]

LINEUP_RE = re.compile(r"Lineup\s+for\s+(Saturday|Sunday)\b(?P<rest>.*)$", re.I)
VS_RE = re.compile(r"^\s*(?P<club>.+?)\s+vs\.?\s+(?P<opp>.+?)\s*$", re.I)
SEP_LINE_RE = re.compile(r"^[-–—=_*~\s]{3,}$")
TB_RE = re.compile(r"^\s*TB\s*:\s*(.*)$", re.I)
SEP = r"(?P<sep>[:：=\-–—)]?)"
VG_RE = re.compile(r"\b(?:vg|van|vang|vanguard)\s*\.?\s*(?P<n>[1-5])\b\s*" + SEP + r"\s*(?P<rest>.*)$", re.I)
LT_RE = re.compile(r"\b(?:lt|lieut|lieutenant)\s*\.?\s*(?P<n>[12])\b\s*" + SEP + r"\s*(?P<rest>.*)$", re.I)
ACE_N_RE = re.compile(r"^\s*(?:ACES?\s*\.?\s*|A\s*)(?P<n>[12])\s*[:：=\-–—)]\s*(?P<rest>.*)$", re.I)
FINAL_LABEL_RE = re.compile(r"^\s*F\s*[:：=\-–—]\s*(?P<rest>.*)$", re.I)
SECTION_RE = re.compile(
    r"^\s*(?P<sec>VANGUARDS?|LIEUTENANTS?|GEN(?:ERAL)?|ACES?|FINAL)\b\s*(?:\([^)]*\))?\s*:?\s*(?P<rest>.*)$",
    re.I,
)
NUMBERED_RE = re.compile(r"^\s*(?:[-•*]\s*)?(?P<n>[1-5])\s*[:：.)\-–—]\s*(?P<rest>.*)$")
PLACEHOLDER_RE = re.compile(r"^[-–—=*_~\s]*(sac|fill|filler|flex|\+1)[-–—=*_~\s]*$", re.I)
FREE_FILL_RE = re.compile(r"^(?:\?+|\.{2,}|…|help|\[help\]|tbd)$", re.I)
COUNT_FILL_RE = re.compile(r"^\+\s*(\d+)\s*(?:fill(?:er)?s?)?$", re.I)
ASTRAL_RE = re.compile(r"[\U0001F000-\U0001FFFF\uFE0F\u200d]+")  # emojis (pas les symboles comme ❀ ✿)
DEFAULT_FILL_WORDS = ["fill", "fillers", "filler", "sac", "flex", "help", "tbd", "+1", "?", "..."]
MENTION_RE = re.compile(r"<@[&!]?\d+>")
SECTION_NAME = {"van": "vanguard", "lie": "lieutenant", "gen": "general", "ace": "ace", "fin": "final"}


def clean(line):
    line = line.replace("\r", "")
    line = re.sub(r"[*_~`]{2,}|`", "", line)  # gras, souligné, barré, code
    return line.strip()


def _name_key(s):
    return re.sub(r"[\s.]+$", "", s.strip().casefold())


def plain(s):
    """Forme comparable d'un mot : sans tirets, étoiles ni crochets autour, en minuscules."""
    return re.sub(r"^[-–—=*_~\s\[\]]+|[-–—=*_~\s\[\]]+$", "", s).casefold()


def fill_set(extra=None):
    """Ensemble des mots qui veulent dire « fill » (mots d'origine + mots ajoutés)."""
    return {plain(w) for w in list(DEFAULT_FILL_WORDS) + list(extra or []) if plain(w)}


def parse_names(text, known=None, fill_words=None):
    """Noms d'une épreuve : liste de (compte, pilote).

    « sac », « fill », « ---FILLER--- », « +2 FILLERS », « ? », « ... » : fill.
    « A or B », « A/B » : A. « Compte (Joueur) » : compte + pilote. « (Compte) » : compte.
    Un texte libre de plusieurs mots (« Simm can have it ») : fill, sauf si c'est un nom connu.
    """
    if "//" in text:
        parts = text.split("//")
    elif " / " in text:
        parts = text.split(" / ")
    elif " | " in text:
        parts = text.split(" | ")
    else:
        parts = [text]
    out = []
    words = fill_set(fill_words)
    for part in parts:
        p = ASTRAL_RE.sub("", part).strip()
        if not p:
            continue
        if known and _name_key(p) in known:
            out.append((p, ""))
            continue
        if plain(p) in words:
            out.append(("fill", ""))
            continue
        mc = COUNT_FILL_RE.match(p)
        if mc:
            out += [("fill", "")] * max(1, int(mc.group(1)))
            continue
        if PLACEHOLDER_RE.match(p) or FREE_FILL_RE.match(p):
            out.append(("fill", ""))
            continue
        p = re.split(r"\s+or\s+|/", p, maxsplit=1)[0].strip()
        pilot = ""
        mp = re.match(r"^\(([^()]*)\)$", p)
        if mp:
            inner = mp.group(1).strip()
            p = inner if inner and " " not in inner else ""
        else:
            mp = re.match(r"^(.*?)\s*\(([^()]*)\)\s*$", p)
            if mp:
                p, pilot = mp.group(1).strip(), mp.group(2).strip()
        if not p or re.search(r"\s", p) and not (known and _name_key(p) in known):
            out.append(("fill", ""))
        else:
            out.append((p, pilot))
    return out


def parse_chunk(lines, known=None, fill_words=None):
    first = clean(lines[0])
    m = LINEUP_RE.search(first)
    day = m.group(1).capitalize()
    rest = m.group("rest").strip()
    club, opponent, start = "", "?", 1
    mv = VS_RE.match(rest) if rest else None
    if mv:
        club, opponent = mv.group("club").strip(), mv.group("opp").strip()
    else:  # « Lineup for Sunday » puis « OurTeam vs X » sur la ligne suivante
        for j in range(1, min(len(lines), 6)):
            l = clean(lines[j])
            if not l or SEP_LINE_RE.match(l):
                continue
            mv = VS_RE.match(l)
            if mv:
                club, opponent, start = mv.group("club").strip(), mv.group("opp").strip(), j + 1
            break
    if opponent.count("(") < opponent.count(")"):
        opponent = opponent.rstrip(") ").strip()

    tb, slots, pilots, section = "", {}, {}, None

    def pn(text):
        return parse_names(text, known, fill_words)

    def put(slot, pairs, limit=None):
        pairs = pairs[:limit] if limit else pairs
        slots[slot] = [a for a, _p in pairs] or ["fill"]
        if any(p for _a, p in pairs):
            pilots[slot] = [p for _a, p in pairs]

    def put_section(sec, text):
        pairs = pn(text)
        if sec == "general":
            put("Gen", pairs)
        elif sec == "final":
            put("Final", pairs, 1)
        elif sec == "ace":
            if len(pairs) == 1 and pairs[0][0] == "fill":
                pairs = pairs * 2
            while len(pairs) < 2:
                pairs.append(("fill", ""))
            put("Ace1", pairs[:1])
            put("Ace2", pairs[1:2])

    def assigned(sec):
        return {"general": "Gen" in slots, "final": "Final" in slots, "ace": "Ace1" in slots}.get(sec, True)

    for raw in lines[start:]:
        line = clean(raw)
        if not line or SEP_LINE_RE.match(line):
            continue
        mt = TB_RE.match(line)
        if mt and not tb:
            tb = mt.group(1).strip()
            continue
        ma = ACE_N_RE.match(line)
        if ma:
            section = "ace"
            put(f"Ace{ma.group('n')}", pn(ma.group("rest")), 1)
            continue
        mf = FINAL_LABEL_RE.match(line)
        if mf:
            section = "final"
            put("Final", pn(mf.group("rest")), 1)
            continue
        mv = VG_RE.search(line)
        if mv and (mv.group("sep") or "//" in mv.group("rest") or PLACEHOLDER_RE.match(mv.group("rest").strip())):
            section = "vanguard"
            put(f"Vg{mv.group('n')}", pn(mv.group("rest")))
            continue
        ml = LT_RE.search(line)
        if ml and (ml.group("sep") or "//" in ml.group("rest") or PLACEHOLDER_RE.match(ml.group("rest").strip())):
            section = "lieutenant"
            put(f"Lt{ml.group('n')}", pn(ml.group("rest")))
            continue
        ms = SECTION_RE.match(line)
        if ms:
            section = SECTION_NAME[ms.group("sec").lower()[:3]]
            if ms.group("rest").strip() and section in ("general", "ace", "final") and not assigned(section):
                put_section(section, ms.group("rest"))
            continue
        mn = NUMBERED_RE.match(line)
        if mn and section in ("vanguard", "lieutenant"):
            n = int(mn.group("n"))
            if section == "vanguard":
                put(f"Vg{n}", pn(mn.group("rest")))
            elif n <= 2:
                put(f"Lt{n}", pn(mn.group("rest")))
            continue
        if section in ("general", "ace", "final") and not assigned(section):
            if line.startswith("(") and " " in line:
                continue  # commentaire
            put_section(section, line)

    res = {"club": club, "day": day, "opponent": opponent, "tb": tb or "?", "slots": slots}
    if pilots:
        res["pilots"] = pilots
    return res


def parse_message(content, known=None, fill_words=None):
    """Retourne (lineups complets, rejets) trouvés dans un message.

    known : ensemble de noms connus (comptes et alias, clés en minuscules sans point final).
    Un rejet est (lineup partiel, épreuves manquantes, texte brut)."""
    lines = content.replace("\r", "").split("\n")
    starts = [i for i, l in enumerate(lines) if LINEUP_RE.search(clean(l))]
    found, rejected = [], []
    for k, s in enumerate(starts):
        end = starts[k + 1] if k + 1 < len(starts) else len(lines)
        res = parse_chunk(lines[s:end], known, fill_words)
        missing = [x for x in SLOT_ORDER if x not in res["slots"]]
        # texte avant l'en-tête (ex : « CLAN LEAGUE TOP 3 BATTLE »), sans mentions
        prev = lines[max(0, s - 3):s] if k == 0 else []
        pre = " / ".join(
            p for p in (MENTION_RE.sub("", clean(x)).strip() for x in prev)
            if p and not p.lower().startswith("@") and not re.search(r"\bCC\b|clash in", p, re.I)
        )
        res["note"] = pre[:120]
        if missing:
            rejected.append((res, missing, "\n".join(lines[s:end])))
        else:
            found.append(res)
    return found, rejected


def normalize_token(token, known=None, fill_words=None):
    """Remet à plat un nom déjà enregistré (« ---FILLER--- », « (Joker) », « Pipe (Neku) »…)."""
    pairs = parse_names(token, known, fill_words)
    return pairs[0][0] if pairs else "fill"
