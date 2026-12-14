"""Lit un poll de disponibilités (réactions 🇦 à 🇪) dans le channel Discord.

Exemples :
  python fetch_poll.py            -> dernier poll (par défaut)
  python fetch_poll.py --list     -> liste les polls récents
  python fetch_poll.py --index 2  -> l'avant-dernier poll
  python fetch_poll.py --id 123   -> le poll dont le message a cet ID
  python fetch_poll.py --last 5   -> les 5 derniers polls (utile pour repérer les joueurs inactifs)
Le résultat est écrit dans poll.json et dans polls/poll_<date>_<id>.json.
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime
from urllib.parse import quote

import requests
from dotenv import load_dotenv

sys.stdout.reconfigure(encoding="utf-8")  # évite les plantages avec les noms spéciaux sous Windows

load_dotenv()
TOKEN = os.environ["DISCORD_BOT_TOKEN"]
CHANNEL_ID = os.environ["POLL_CHANNEL_ID"]

API = "https://discord.com/api/v10"
HEADERS = {
    "Authorization": f"Bot {TOKEN}",
    "User-Agent": "DiscordBot (lineups-nmd-local, 1.0)",
}
OPTIONS = {"A": "🇦", "B": "🇧", "C": "🇨", "D": "🇩", "E": "🇪"}
MAX_PAGES = 5  # 5 x 100 messages relus au maximum


def get(url, params=None):
    """GET avec gestion simple du rate limit."""
    while True:
        r = requests.get(API + url, headers=HEADERS, params=params, timeout=15)
        if r.status_code == 429:
            time.sleep(r.json().get("retry_after", 1) + 0.1)
            continue
        r.raise_for_status()
        return r.json()


def is_poll(message):
    emojis = {r["emoji"]["name"] for r in message.get("reactions", [])}
    return set(OPTIONS.values()) <= emojis


def find_polls(wanted):
    """Retourne les `wanted` polls les plus récents (du plus récent au plus ancien)."""
    polls, before, total = [], None, 0
    for _ in range(MAX_PAGES):
        params = {"limit": 100}
        if before:
            params["before"] = before
        messages = get(f"/channels/{CHANNEL_ID}/messages", params)
        if not messages:
            break
        total += len(messages)
        polls += [m for m in messages if is_poll(m)]
        if len(polls) >= wanted:
            return polls[:wanted]
        before = messages[-1]["id"]
    if not polls:
        print(f"{total} message(s) lus dans le channel {CHANNEL_ID}.")
        if total == 0:
            print("Aucun message renvoyé : mauvais ID de channel, ou le bot n'a pas la permission "
                  "« Read Message History » sur ce channel.")
        raise SystemExit("Aucun message avec les 5 réactions 🇦 à 🇪 trouvé.")
    return polls


def reaction_users(message_id, emoji):
    users, after = [], None
    while True:
        params = {"limit": 100}
        if after:
            params["after"] = after
        page = get(
            f"/channels/{CHANNEL_ID}/messages/{message_id}/reactions/{quote(emoji)}",
            params,
        )
        users += page
        if len(page) < 100:
            return users
        after = page[-1]["id"]


def read_votes(poll):
    votes = {}
    for letter, emoji in OPTIONS.items():
        for u in reaction_users(poll["id"], emoji):
            if u.get("bot"):
                continue  # exclut YAGPDB
            v = votes.setdefault(
                u["id"],
                {"name": u.get("global_name") or u["username"], "username": u["username"], "options": []},
            )
            v["options"].append(letter)
    return votes


def save_poll(poll, latest=False):
    """Lit les votes d'un poll et l'enregistre dans polls/ (et dans poll.json si c'est le plus récent)."""
    votes = read_votes(poll)
    result = {
        "message_id": poll["id"],
        "poll_date": poll["timestamp"],
        "fetched_at": datetime.now().isoformat(timespec="seconds"),
        "votes": votes,
    }
    os.makedirs("polls", exist_ok=True)
    archive = os.path.join("polls", f"poll_{poll['timestamp'][:10]}_{poll['id']}.json")
    for path in (("poll.json",) if latest else ()) + (archive,):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
    return votes, archive


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true", help="liste les polls récents")
    ap.add_argument("--index", type=int, default=1, help="1 = dernier poll, 2 = le précédent, ...")
    ap.add_argument("--id", help="ID du message du poll")
    ap.add_argument("--last", type=int, default=0, metavar="N", help="lit les N derniers polls")
    args = ap.parse_args()

    if args.list:
        for i, m in enumerate(find_polls(10), 1):
            print(f"  {i}  {m['timestamp'][:16]}  message {m['id']}")
        return

    if args.last:
        polls = find_polls(args.last)
        for i, poll in enumerate(polls):
            votes, archive = save_poll(poll, latest=(i == 0))
            print(f"Poll du {poll['timestamp'][:10]} : {len(votes)} votants (enregistré dans {archive})")
        print(f"{len(polls)} poll(s) enregistré(s).")
        return

    if args.id:
        poll = get(f"/channels/{CHANNEL_ID}/messages/{args.id}")
        if not is_poll(poll):
            raise SystemExit("Ce message n'a pas les 5 réactions 🇦 à 🇪.")
    else:
        polls = find_polls(args.index)
        if len(polls) < args.index:
            raise SystemExit(f"Seulement {len(polls)} poll(s) trouvé(s).")
        poll = polls[args.index - 1]

    votes, archive = save_poll(poll, latest=True)
    print(f"Poll du {poll['timestamp'][:10]} : {len(votes)} votants (enregistré dans poll.json et {archive})")
    for uid, v in votes.items():
        print(f"  {v['name']:20} {uid}  {''.join(v['options'])}")


if __name__ == "__main__":
    main()
