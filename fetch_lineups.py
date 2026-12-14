"""Importe les anciens lineups postés dans un channel Discord vers data.json (historique).

Exemples :
  python fetch_lineups.py              -> lit le channel LINEUP_CHANNEL_ID du fichier .env
  python fetch_lineups.py --channel 123 --max 5000
Le script peut être relancé sans risque : les lineups déjà importés ne sont pas dupliqués.
Une copie de sécurité est faite dans data.backup.json avant toute modification.
"""
import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

from lineup_parser import normalize_token, parse_message
from solver import name_key

sys.stdout.reconfigure(encoding="utf-8")  # évite les plantages avec les noms spéciaux sous Windows

load_dotenv()
TOKEN = os.environ["DISCORD_BOT_TOKEN"]
API = "https://discord.com/api/v10"
HEADERS = {
    "Authorization": f"Bot {TOKEN}",
    "User-Agent": "DiscordBot (lineups-nmd-local, 1.0)",
}
DATA_FILE = Path("data.json")


def get(url, params=None):
    """GET avec gestion simple du rate limit."""
    while True:
        r = requests.get(API + url, headers=HEADERS, params=params, timeout=15)
        if r.status_code == 429:
            time.sleep(r.json().get("retry_after", 1) + 0.1)
            continue
        r.raise_for_status()
        return r.json()


def read_channel(channel_id, max_messages):
    """Tous les messages (du plus récent au plus ancien), jusqu'à max_messages."""
    messages, before = [], None
    while len(messages) < max_messages:
        params = {"limit": 100}
        if before:
            params["before"] = before
        page = get(f"/channels/{channel_id}/messages", params)
        if not page:
            break
        messages += page
        before = page[-1]["id"]
    return messages[:max_messages]


def normalize_history(history, known=None, fill_words=None):
    """Remet à plat les noms déjà enregistrés : « sac », « +1 », « ---FILLER--- » deviennent « fill »."""
    for h in history:
        for slot, names in h["slots"].items():
            h["slots"][slot] = [normalize_token(n, known, fill_words) for n in names]


def content_key(h):
    return (
        h["day"],
        h["opponent"].casefold(),
        h["tb"].casefold(),
        json.dumps(h["slots"], sort_keys=True, ensure_ascii=False),
    )


def known_names(accounts):
    return {name_key(x) for a in accounts for x in [a["name"]] + a.get("aliases", [])}


def merge(history, messages, known=None, fill_words=None):
    """Ajoute à `history` les lineups trouvés dans `messages` et met à jour ceux déjà importés.
    Retourne (nouveaux, nombre mis à jour, rejetés, vus)."""
    by_source = {h["source"]: h for h in history if h.get("source")}
    by_content = {content_key(h): h for h in history}
    next_id = max([h["id"] for h in history] + [0]) + 1
    added, rejected, seen, updated = [], [], 0, 0
    for m in sorted(messages, key=lambda m: m["timestamp"]):
        found, rej = parse_message(m.get("content", ""), known, fill_words)
        for res, missing, raw in rej:
            rejected.append((m["id"], m["timestamp"][:10], res["day"], res["opponent"], missing, raw))
        for k, res in enumerate(found):
            seen += 1
            source = f"{m['id']}:{k}"
            entry = {
                "day": res["day"], "opponent": res["opponent"], "tb": res["tb"],
                "note": res["note"], "slots": res["slots"],
            }
            if res.get("pilots"):
                entry["pilots"] = res["pilots"]
            if source in by_source:  # déjà importé : on relit avec la lecture la plus récente
                target = by_source[source]
                if any(target.get(f) != entry.get(f) for f in ("day", "opponent", "tb", "note", "slots", "pilots")):
                    updated += 1
                target.pop("pilots", None)
                target.update(entry)
                continue
            existing = by_content.get(content_key(entry))
            if existing is not None:  # déjà saisi à la main : on complète avec la date et la source
                existing.setdefault("source", source)
                existing.setdefault("date", m["timestamp"])
                if entry.get("pilots"):
                    existing.setdefault("pilots", entry["pilots"])
                by_source[source] = existing
                continue
            entry.update({"id": next_id, "date": m["timestamp"], "source": source})
            next_id += 1
            history.append(entry)
            by_source[source] = entry
            by_content[content_key(entry)] = entry
            added.append(entry)
    return added, updated, rejected, seen


def unknown_names(data):
    alias = {}
    for a in data["accounts"]:
        for label in [a["name"]] + a.get("aliases", []):
            alias[name_key(label)] = a["name"]
    unknown = {}
    for h in data["history"]:
        for names in h["slots"].values():
            for n in names:
                if n.casefold() not in ("sac", "fill", "+1") and name_key(n) not in alias:
                    unknown[n] = unknown.get(n, 0) + 1
    return unknown


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--channel", help="ID du channel des lineups (sinon LINEUP_CHANNEL_ID du .env)")
    ap.add_argument("--max", type=int, default=3000, help="nombre maximum de messages relus")
    ap.add_argument("--show-rejected", type=int, default=0, metavar="N",
                    help="affiche le texte brut de N lineups non reconnus (pour corriger la lecture)")
    ap.add_argument("--verbose", action="store_true", help="liste tous les lineups ignorés")
    args = ap.parse_args()
    channel = args.channel or os.environ.get("LINEUP_CHANNEL_ID")
    if not channel:
        raise SystemExit("Ajoutez LINEUP_CHANNEL_ID=... dans le fichier .env (ou utilisez --channel).")
    if not DATA_FILE.exists():
        raise SystemExit("data.json introuvable : lancez le script dans le dossier de l'app.")

    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    data.setdefault("history", [])
    known = known_names(data["accounts"])
    fill_words = data.get("settings", {}).get("fill_words", [])  # mots ajoutés dans l'app (onglet Historique)

    messages = read_channel(channel, args.max)
    print(f"{len(messages)} message(s) lus dans le channel {channel}.")
    if not messages:
        raise SystemExit("Aucun message renvoyé : mauvais ID de channel, ou le bot n'a pas les permissions "
                         "« Voir le salon » et « Lire l'historique des messages » sur ce channel.")
    human = [m for m in messages if not m["author"].get("bot")]
    if human and sum(1 for m in human if not m.get("content")) / len(human) > 0.9:
        raise SystemExit(
            "Presque tous les messages ont un contenu vide. Activez « Message Content Intent » dans le "
            "Discord Developer Portal (onglet Bot de votre application), puis relancez."
        )

    normalize_history(data["history"], known, fill_words)
    added, updated, rejected, seen = merge(data["history"], messages, known, fill_words)
    print(f"{seen} lineup(s) complet(s) reconnu(s) : {len(added)} nouveau(x), {updated} relu(s) et mis à jour "
          f"({len(data['history'])} au total).")
    if rejected:
        print(f"{len(rejected)} lineup(s) ignoré(s) : format non reconnu.")
        for mid, date, day, opp, missing, _raw in rejected if args.verbose else rejected[:5]:
            print(f"  ignoré : message {mid} ({date}, {day} vs {opp}) : épreuves non lues {', '.join(missing)}")
        if not args.verbose and len(rejected) > 5:
            print("  ... (--verbose pour tout afficher)")
        if not args.show_rejected:
            print("Pour corriger la lecture, relancez avec --show-rejected 3 et envoyez-moi le résultat.")
    for mid, date, day, opp, missing, raw in rejected[: args.show_rejected]:
        print(f"\n----- message {mid} ({date}) : texte brut -----")
        print(raw[:1500])
        print("----- repr (caractères cachés) -----")
        print(repr(raw[:600]))
    # sauvegarde, puis écriture (l'historique déjà enregistré est aussi normalisé)
    shutil.copyfile(DATA_FILE, "data.backup.json")
    DATA_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    unk = unknown_names(data)
    if unk:
        print("Noms de l'historique absents des comptes et alias (à ajouter comme compte ou alias dans l'app) :")
        for n, c in sorted(unk.items(), key=lambda x: -x[1]):
            print(f"  {n}  ({c}x)")


if __name__ == "__main__":
    main()
