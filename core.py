"""Logique de l'app (sans interface) : données, semaine, polls, résultats, nettoyage."""
import json
from pathlib import Path

import pandas as pd

import solver
from lineup_parser import fill_set, plain
from solver import CATEGORIES, CATEGORY_SLOTS, SLOT_NAMES, effective_rank, name_key, poll_status, slot_category  # noqa: F401

DATA_FILE = Path("data.json")
WEEK_FILE = Path("week.json")
POLLS_DIR = Path("polls")
DAYS = ["Saturday", "Sunday"]
OVERRIDES = ["auto", "dispo", "absent"]  # valeurs enregistrées (indépendantes de la langue)
DIFFICULTIES = ["hard", "dangerous", "nightmare", "unrivaled"]
DIFF_ORDER = {d: i for i, d in enumerate(DIFFICULTIES)}
RANK_COLS = [f"rank_{d}" for d in DIFFICULTIES]
RES_SYMBOL = {"win": "✅", "loss": "❌"}
SYMBOL_RES = {v: k for k, v in RES_SYMBOL.items()}
DEFAULT_SETTINGS = {"fill_words": [], "auto_clean": False, "keep_polls": 12, "language": "fr"}

PLAYER_DEFAULTS = {
    "name": "", "discord_id": "", "regularity": 3, "skill": 5, "preferred_accounts": "",
    "map_level": "hard", "in_discord": True, "active": True, "inactive": False, "notes": "",
}
ACCOUNT_DEFAULTS = {
    "name": "", "aliases": "", "owner": "", "other_players": "", "rank": 5, "max_difficulty": "hard",
    **{c: None for c in RANK_COLS},  # rangs optionnels par difficulté
    "active": True, "notes": "",
}


# ---------- Utilitaires ----------
def s(v):
    """Convertit une valeur de tableau en texte propre."""
    if v is None or pd.isna(v):
        return ""
    return str(v).strip()


def opt_int(v):
    if v is None or pd.isna(v):
        return None
    return int(v)


def split_list(text):
    return [x.strip() for x in s(text).split(",") if x.strip()]


def build_alias_map(accounts):
    """nom ou alias (clé sans casse) -> nom du compte."""
    m = {}
    for a in accounts:
        for label in [a["name"]] + a.get("aliases", []):
            m[name_key(label)] = a["name"]
    return m


# ---------- Données ----------
def canon_refs(players, accounts):
    """Aligne la casse des noms cités (propriétaire, accès, comptes préférés) sur les vrais noms,
    et retire le propriétaire de la liste des accès."""
    pmap = {name_key(p["name"]): p["name"] for p in players}
    amap = {name_key(a["name"]): a["name"] for a in accounts}
    for a in accounts:
        a["owner"] = pmap.get(name_key(a["owner"]), a["owner"]) if a.get("owner") else ""
        others = []
        for n in a.get("other_players", []):
            c = pmap.get(name_key(n), n)
            if c != a["owner"] and c not in others:
                others.append(c)
        a["other_players"] = others
    for p in players:
        prefs = []
        for n in p.get("preferred_accounts", []):
            c = amap.get(name_key(n), n)
            if c not in prefs:
                prefs.append(c)
        p["preferred_accounts"] = prefs


def normalize_history(history, fill_words=None):
    """« sac », « ---FILLER--- » et les mots ajoutés par l'utilisateur deviennent « fill »."""
    words = fill_set(fill_words)
    for h in history:
        h["slots"] = {k: ["fill" if plain(n) in words else n for n in v] for k, v in h["slots"].items()}


def load_data():
    if DATA_FILE.exists():
        data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    else:
        data = {"players": [], "accounts": [], "history": []}
    data.setdefault("history", [])
    settings = data.setdefault("settings", {})
    for k, v in DEFAULT_SETTINGS.items():
        settings.setdefault(k, list(v) if isinstance(v, list) else v)
    normalize_history(data["history"], settings["fill_words"])
    for p in data["players"]:
        for k, v in PLAYER_DEFAULTS.items():
            p.setdefault(k, v)
        if isinstance(p["preferred_accounts"], str):
            p["preferred_accounts"] = split_list(p["preferred_accounts"])
    for a in data["accounts"]:
        for k, v in ACCOUNT_DEFAULTS.items():
            if k in ("aliases", "other_players"):
                a.setdefault(k, [])
            else:
                a.setdefault(k, v)
    canon_refs(data["players"], data["accounts"])
    return data


def save_data(data):
    DATA_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def make_df(rows, defaults):
    df = pd.DataFrame(rows)
    for col, default in defaults.items():
        if col not in df:
            df[col] = default
        if default is None:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        else:
            df[col] = df[col].fillna(default).astype(type(default))
    return df[list(defaults)]


def players_df(players):
    rows = []
    for p in players:
        p = dict(p)
        p["preferred_accounts"] = ", ".join(p.get("preferred_accounts", []))
        rows.append(p)
    return make_df(rows, PLAYER_DEFAULTS)


def accounts_df(accounts):
    rows = []
    for a in accounts:
        a = dict(a)
        a["aliases"] = ", ".join(a.get("aliases", []))
        a["other_players"] = ", ".join(a.get("other_players", []))
        rows.append(a)
    return make_df(rows, ACCOUNT_DEFAULTS)


def clean_players(df):
    out = []
    for _, r in df.iterrows():
        name = s(r["name"])
        if not name:
            continue
        out.append({
            "name": name,
            "discord_id": s(r["discord_id"]),
            "regularity": int(r["regularity"]) if not pd.isna(r["regularity"]) else 3,
            "skill": int(r["skill"]) if not pd.isna(r["skill"]) else 5,
            "preferred_accounts": split_list(r["preferred_accounts"]),
            "map_level": s(r["map_level"]) or "hard",
            "in_discord": bool(r["in_discord"]),
            "active": bool(r["active"]),
            "inactive": bool(r["inactive"]),
            "notes": s(r["notes"]),
        })
    return out


def clean_accounts(df):
    out = []
    for _, r in df.iterrows():
        name = s(r["name"])
        if not name:
            continue
        acc = {
            "name": name,
            "aliases": split_list(r["aliases"]),
            "owner": s(r["owner"]),
            "other_players": split_list(r["other_players"]),
            "rank": int(r["rank"]) if not pd.isna(r["rank"]) else 5,
            "max_difficulty": s(r["max_difficulty"]) or "hard",
            "active": bool(r["active"]),
            "notes": s(r["notes"]),
        }
        for c in RANK_COLS:
            acc[c] = opt_int(r[c])
        out.append(acc)
    return out


def validate(players, accounts):
    """Retourne une liste de (modèle de message en français, paramètres)."""
    errors = []
    groups = {}
    for p in players:
        groups.setdefault(name_key(p["name"]), []).append(p["name"])
    for names in groups.values():
        if len(names) > 1:
            errors.append(("Joueur en double (majuscules ignorées) : {names}", {"names": ", ".join(names)}))
    pkeys = set(groups)

    ids = [p["discord_id"] for p in players if p["discord_id"]]
    for i in sorted({x for x in ids if ids.count(x) > 1}):
        who = ", ".join(p["name"] for p in players if p["discord_id"] == i)
        errors.append(("ID Discord {id} utilisé par plusieurs joueurs : {who}", {"id": i, "who": who}))

    account_keys = {name_key(a["name"]) for a in accounts}
    for p in players:
        for acc in p.get("preferred_accounts", []):
            if accounts and name_key(acc) not in account_keys:
                errors.append(("Joueur « {player} » : compte préféré inconnu « {account} »",
                               {"player": p["name"], "account": acc}))

    seen = {}
    for a in accounts:
        for label in [a["name"]] + a["aliases"]:
            key = name_key(label)
            if key in seen and seen[key] != a["name"]:
                errors.append(("Le nom « {label} » est utilisé par « {a} » et « {b} »",
                               {"label": label, "a": seen[key], "b": a["name"]}))
            seen[key] = a["name"]
        if a["owner"] and name_key(a["owner"]) not in pkeys:
            errors.append(("Compte « {account} » : propriétaire inconnu « {owner} »",
                           {"account": a["name"], "owner": a["owner"]}))
        for p in a["other_players"]:
            if name_key(p) not in pkeys:
                errors.append(("Compte « {account} » : joueur inconnu « {player} » dans les accès",
                               {"account": a["name"], "player": p}))
    return errors


# ---------- Semaine (week.json) ----------
def load_week():
    if WEEK_FILE.exists():
        return json.loads(WEEK_FILE.read_text(encoding="utf-8"))
    return {"by_poll": {}}


def save_week(week):
    WEEK_FILE.write_text(json.dumps(week, ensure_ascii=False, indent=2), encoding="utf-8")


def week_entry(week, poll_id):
    """État de la semaine (disponibilités manuelles, absences, adversaires) pour un poll."""
    e = week.setdefault("by_poll", {}).setdefault(poll_id, {})
    e.setdefault("overrides", {})
    e.setdefault("bans", [])
    e.setdefault("header", "")
    e.setdefault("forced", [])
    e.setdefault("excluded", [])
    m = e.setdefault("match", {})
    for d in DAYS:
        m.setdefault(d, {"opponent": "", "tb": ""})
    for b in e["bans"]:  # anciennes absences par épreuve -> par type d'épreuve
        if "categories" not in b:
            slots = b.pop("slots", [])
            b["categories"] = list(CATEGORIES) if "Tout le clash" in slots else [
                c for c in CATEGORIES if any(slot_category(x) == c for x in slots if x in SLOT_NAMES)
            ]
    return e


def bans_for_day(entry, day):
    """{joueur: ensemble d'épreuves interdites} pour un jour, depuis les absences par type d'épreuve."""
    bans = {}
    for b in entry["bans"]:
        if b["day"] in (day, "Both"):
            for c in b["categories"]:
                bans.setdefault(b["player"], set()).update(CATEGORY_SLOTS[c])
    return bans


def list_polls():
    """Polls enregistrés (polls/*.json et poll.json), du plus récent au plus ancien."""
    found = {}
    paths = sorted(POLLS_DIR.glob("poll_*.json")) if POLLS_DIR.exists() else []
    if Path("poll.json").exists():
        paths.append(Path("poll.json"))
    for path in paths:
        try:
            p = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if p.get("message_id") and p.get("votes") is not None:
            found.setdefault(p["message_id"], p)
    return sorted(found.values(), key=lambda p: p.get("poll_date", ""), reverse=True)


def compute_availability(data, poll, entry):
    """Disponibilités finales par jour d'après le poll et les choix manuels enregistrés.
    Retourne (dispo, à_vérifier, votes_par_joueur, votants_inconnus)."""
    by_id = {p["discord_id"]: p["name"] for p in data["players"] if p["discord_id"]}
    votes_by_player, unknown_voters = {}, []
    for uid, v in poll["votes"].items():
        if uid in by_id:
            votes_by_player[by_id[uid]] = v["options"]
        else:
            unknown_voters.append({"id": uid, "name": v.get("name", ""), "votes": "".join(v["options"])})
    final_avail = {d: {} for d in DAYS}
    to_check = {d: [] for d in DAYS}
    for p in data["players"]:
        if not p["active"]:
            continue
        stt = poll_status(votes_by_player.get(p["name"], []))
        for d in DAYS:
            ov = entry["overrides"].get(p["name"], {}).get(d, "auto")
            if ov == "dispo":
                final_avail[d][p["name"]] = True
            elif ov == "absent":
                final_avail[d][p["name"]] = False
            else:
                final_avail[d][p["name"]] = stt[d] == "yes"
                if stt[d] in ("unknown", "conflict"):
                    to_check[d].append(p["name"])
    return final_avail, to_check, votes_by_player, unknown_voters


# ---------- Messages de relance et joueurs à plusieurs épreuves ----------
def pingable_players(data):
    return [p for p in data["players"]
            if p["active"] and not p.get("inactive") and p.get("in_discord", True) and p["discord_id"]]


def mention_chunks(missing, suffix, limit=1900):
    """Découpe la liste des mentions en messages de moins de `limit` caractères."""
    chunks, cur = [], []
    for p in missing:
        m = f"<@{p['discord_id']}>"
        if cur and len(" ".join(cur + [m])) + len(suffix) + 1 > limit:
            chunks.append(cur)
            cur = []
        cur.append(m)
    if cur:
        chunks.append(cur)
    return [" ".join(c) + " " + suffix for c in chunks]


def multi_play(state, min_events=2):
    """{joueur: [(épreuve, compte), ...]} pour les joueurs qui jouent au moins `min_events` épreuves."""
    ev = {}
    for sl in SLOT_NAMES:
        for acc, pilot in state[sl]:
            ev.setdefault(pilot, []).append((sl, acc))
    return {p: v for p, v in ev.items() if len(v) >= min_events}


def format_multi_play(state, players, mention=True, min_events=2):
    """Lignes à coller dans Discord : « @joueur : Vg1 (Compte), Lt1 (Compte) »."""
    by_name = {p["name"]: p for p in players}
    lines = []
    for pilot, items in sorted(multi_play(state, min_events).items(), key=lambda kv: kv[0].casefold()):
        pid = by_name.get(pilot, {}).get("discord_id")
        who = f"<@{pid}>" if mention and pid else f"@{pilot}"
        lines.append(f"{who} : " + ", ".join(f"{sl} ({acc})" for sl, acc in items))
    return "\n".join(lines)


# ---------- Résultats des clashs ----------
def sorted_history(history):
    """Lineups du plus récent au plus ancien (ceux sans date, après ceux qui en ont une)."""
    return sorted(history, key=lambda h: (h.get("date", ""), h["id"]), reverse=True)


def results_df(history):
    rows = []
    for h in sorted_history(history):
        r = h.get("results", {})
        row = {
            "id": h["id"],
            "date": h.get("date", "")[:10],
            "day": h["day"],
            "opponent": h["opponent"],
            "team_battle": h["tb"],
            "clash": RES_SYMBOL.get(r.get("clash", ""), ""),
            "tb_result": RES_SYMBOL.get(r.get("tb", ""), ""),
            "points": r.get("points"),
        }
        for sl in SLOT_NAMES:
            row[sl] = RES_SYMBOL.get(r.get("slots", {}).get(sl, ""), "")
        rows.append(row)
    df = pd.DataFrame(rows)
    if len(df):
        df["points"] = pd.to_numeric(df["points"], errors="coerce")
    return df


def apply_results(history, df):
    """Enregistre le tableau modifié dans l'historique. Retourne le nombre de lineups modifiés."""
    by_id = {h["id"]: h for h in history}
    changed = 0
    for _, r in df.iterrows():
        h = by_id.get(int(r["id"]))
        if h is None:
            continue
        res = {}
        if SYMBOL_RES.get(s(r["clash"])):
            res["clash"] = SYMBOL_RES[s(r["clash"])]
        if SYMBOL_RES.get(s(r["tb_result"])):
            res["tb"] = SYMBOL_RES[s(r["tb_result"])]
        if not pd.isna(r["points"]):
            res["points"] = int(r["points"])
        slots = {sl: SYMBOL_RES[s(r[sl])] for sl in SLOT_NAMES if SYMBOL_RES.get(s(r[sl]))}
        if slots:
            res["slots"] = slots
        if h.get("results", {}).get("mvp"):  # MVP (import des captures) : non modifiables dans le tableau
            res["mvp"] = h["results"]["mvp"]
        if res != h.get("results", {}):
            changed += 1
        if res:
            h["results"] = res
        else:
            h.pop("results", None)
    return changed


def results_stats(history):
    """Victoires / épreuves jouées par épreuve, et par résultat de clash."""
    per_slot = {sl: [0, 0] for sl in SLOT_NAMES}
    clash = [0, 0]
    for h in history:
        r = h.get("results", {})
        if r.get("clash") in ("win", "loss"):
            clash[1] += 1
            clash[0] += r["clash"] == "win"
        for sl, v in r.get("slots", {}).items():
            per_slot[sl][1] += 1
            per_slot[sl][0] += v == "win"
    return per_slot, clash


# ---------- Nettoyage ----------
def cleanup_preview(data, week, keep):
    """Ce que le nettoyage supprimerait : anciens polls, semaines de polls supprimés, références orphelines."""
    polls = list_polls()
    kept = {p["message_id"] for p in polls[:keep]}
    old_files = []
    if POLLS_DIR.exists():
        for path in sorted(POLLS_DIR.glob("poll_*.json")):
            try:
                mid = json.loads(path.read_text(encoding="utf-8")).get("message_id")
            except (OSError, ValueError):
                mid = None
            if mid not in kept:
                old_files.append(path)
    old_weeks = [pid for pid in week.get("by_poll", {}) if pid != "manual" and pid not in kept]
    pnames = {p["name"] for p in data["players"]}
    anames = {a["name"] for a in data["accounts"]}
    orphans = 0
    for pid, e in week.get("by_poll", {}).items():
        if pid in old_weeks:
            continue
        orphans += sum(1 for n in e.get("overrides", {}) if n not in pnames)
        orphans += sum(1 for b in e.get("bans", []) if b.get("player") not in pnames)
        orphans += sum(1 for f in e.get("forced", []) if f.get("account") not in anames)
        orphans += sum(1 for x in e.get("excluded", []) if x.get("account") not in anames)
    return {"old_poll_files": old_files, "old_weeks": old_weeks, "orphans": orphans}


def cleanup_apply(data, week, keep):
    """Supprime ce que `cleanup_preview` annonce. Retourne le même résumé (ce qui a été supprimé)."""
    prev = cleanup_preview(data, week, keep)
    for path in prev["old_poll_files"]:
        path.unlink(missing_ok=True)
    for pid in prev["old_weeks"]:
        week["by_poll"].pop(pid, None)
    pnames = {p["name"] for p in data["players"]}
    anames = {a["name"] for a in data["accounts"]}
    for e in week.get("by_poll", {}).values():
        e["overrides"] = {n: v for n, v in e.get("overrides", {}).items() if n in pnames}
        e["bans"] = [b for b in e.get("bans", []) if b.get("player") in pnames]
        e["forced"] = [f for f in e.get("forced", []) if f.get("account") in anames]
        e["excluded"] = [x for x in e.get("excluded", []) if x.get("account") in anames]
    save_week(week)
    return prev
