"""Solveur de lineups Clan Clash (sans dépendance externe)."""
import math
import random
import re
from datetime import date

DIFFICULTIES = ["hard", "dangerous", "nightmare", "unrivaled"]
DIFF_ORDER = {d: i for i, d in enumerate(DIFFICULTIES)}

# (nom, difficulté, points, taille)
SLOTS = (
    [(f"Vg{i}", "hard", 2, 3) for i in range(1, 6)]
    + [("Lt1", "dangerous", 3, 3), ("Lt2", "dangerous", 3, 3)]
    + [("Gen", "dangerous", 4, 3)]
    + [("Ace1", "nightmare", 3, 1), ("Ace2", "nightmare", 3, 1)]
    + [("Final", "unrivaled", 7, 1)]
)
SLOT_INFO = {s[0]: s for s in SLOTS}
SLOT_NAMES = [s[0] for s in SLOTS]
TB_POINTS = 6
TOTAL_POINTS = TB_POINTS + sum(s[2] for s in SLOTS)  # 39
WIN_TARGET = 20

CATEGORIES = ["Vanguard", "Lieutenant", "General", "Ace", "Final"]
_CAT_BY_PREFIX = {"Vg": "Vanguard", "Lt": "Lieutenant", "Ge": "General", "Ac": "Ace", "Fi": "Final"}
PLACEHOLDERS = {"sac", "fill", "+1"}
CATEGORY_SLOTS = {c: [s for s in SLOT_NAMES if _CAT_BY_PREFIX[s[:2]] == c] for c in CATEGORIES}


def slot_category(slot):
    return _CAT_BY_PREFIX[slot[:2]]


def name_key(s):
    """Clé de comparaison des noms : sans majuscules ni points/espaces finaux (« DreD. » = « DreD »)."""
    return re.sub(r"[\s.]+$", "", s.strip().casefold())


def effective_rank(account, difficulty):
    """Rang du compte pour une difficulté, ou None s'il ne peut pas la jouer."""
    override = account.get(f"rank_{difficulty}")
    if override:
        return override
    max_diff = account.get("max_difficulty") or "hard"
    if DIFF_ORDER[difficulty] <= DIFF_ORDER.get(max_diff, 0):
        return account.get("rank", 5)
    return None


def poll_status(options):
    """Disponibilité déduite des votes. Retourne {'Saturday': s, 'Sunday': s}
    avec s dans yes / no / unknown / conflict."""
    v = set(options)

    def day(yes, no):
        y = bool(v & yes)
        n = bool(v & no)
        if y and n:
            return "conflict"
        if y:
            return "yes"
        if n:
            return "no"
        return "unknown"

    return {"Saturday": day({"A"}, {"C", "E"}), "Sunday": day({"B"}, {"D", "E"})}


class Problem:
    def __init__(self, players, accounts, available, bans=None, params=None,
                 history=None, forced=None, excluded=None):
        """
        players   : liste de dicts joueurs
        accounts  : liste de dicts comptes
        available : {nom_joueur: True} pour les joueurs disponibles ce jour-là
        bans      : {nom_joueur: set(noms de slots interdits)}
        history   : anciens lineups (liste de dicts avec "slots" et éventuellement "date")
        forced    : {slot: [comptes qui doivent y jouer]}
        excluded  : ensemble de comptes à ne pas utiliser
        """
        self.params = {
            "opp": 6.0,              # force moyenne de l'adversaire (échelle des rangs)
            "temp": 1.5,             # pente de la courbe de victoire
            "reg_bonus": 0.2,        # bonus de force par point de régularité au-dessus de 3
            "skill_weight": 0.3,     # bonus de force par point de niveau du joueur au-dessus de 5
            "extra_penalty": 2.0,    # pénalité (en %) par épreuve supplémentaire d'un joueur
            "presence_penalty": 15.0,  # pénalité par joueur présent qui ne joue pas du tout
            "pref_weight": 3.0,      # poids des préférences d'alt
            "hist_weight": 2.0,      # poids de l'historique (0 = ignorer)
            "hist_halflife": 120,    # jours : un lineup perd la moitié de son poids
            "iterations": 12000,
            "restarts": 3,
            "seed": 1,
        }
        if params:
            self.params.update(params)
        bans = bans or {}
        excluded = set(excluded or ())
        self.forced = {s: list(v) for s, v in (forced or {}).items() if v}
        self.players = {p["name"]: p for p in players}
        self.accounts = {
            a["name"]: a for a in accounts if a.get("active") and a["name"] not in excluded
        }
        self.affinity = self._build_affinity(accounts, history)
        pr = self.params

        # eligible[slot] = [(compte, pilote, force)]
        self.eligible = {s: [] for s in SLOT_NAMES}
        for slot, diff, _pts, _n in SLOTS:
            for a in self.accounts.values():
                rank = effective_rank(a, diff)
                if rank is None:
                    continue
                for pn in self._pilots(a):
                    p = self.players.get(pn)
                    if not p or not p.get("active") or not available.get(pn):
                        continue
                    if DIFF_ORDER.get(p.get("map_level", "hard"), 0) < DIFF_ORDER[diff]:
                        continue
                    if slot in bans.get(pn, ()):
                        continue
                    # joueur hors Discord : incertain, seulement en Vanguard
                    if not p.get("in_discord", True) and diff != "hard":
                        continue
                    strength = (
                        rank
                        + (p.get("regularity", 3) - 3) * pr["reg_bonus"]
                        + (p.get("skill", 5) - 5) * pr["skill_weight"]
                    )
                    self.eligible[slot].append((a["name"], pn, strength))
        self.elig_map = {
            s: {(a, p): st for a, p, st in lst} for s, lst in self.eligible.items()
        }

        # préférences d'alt : liste « comptes préférés » du joueur + ordre d'accès au compte
        self.pref = {}
        for a in self.accounts.values():
            for i, pn in enumerate(self._pilots(a)):
                p = self.players.get(pn)
                if not p:
                    continue
                keys = [name_key(x) for x in p.get("preferred_accounts", [])]
                explicit = 0.7 ** keys.index(name_key(a["name"])) if name_key(a["name"]) in keys else 0.0
                order = 0.3 * 0.5 ** i
                self.pref[(a["name"], pn)] = pr["pref_weight"] * (explicit + order)

        # joueurs présents (sur le Discord) qui doivent jouer au moins une épreuve
        playable = {pn for lst in self.eligible.values() for _a, pn, _s in lst}
        self.must_play = {
            pn for pn in playable
            if self.players[pn].get("in_discord", True)
        }

    @staticmethod
    def _pilots(account):
        out = []
        for pn in [account.get("owner")] + list(account.get("other_players", [])):
            if pn and pn not in out:
                out.append(pn)
        return out

    def _build_affinity(self, accounts, history):
        """Part (lissée) des placements passés d'un compte dans chaque type d'épreuve."""
        alias = {}
        for a in accounts:
            for label in [a["name"]] + list(a.get("aliases", [])):
                alias[name_key(label)] = a["name"]
        counts, today = {}, date.today()
        half = max(float(self.params["hist_halflife"]), 1.0)
        for h in history or []:
            w = 1.0
            if h.get("date"):
                try:
                    age = (today - date.fromisoformat(h["date"][:10])).days
                    w = max(0.15, 0.5 ** (max(age, 0) / half))
                except ValueError:
                    pass
            for slot, names in h["slots"].items():
                cat = slot_category(slot)
                for n in names:
                    acc = alias.get(name_key(n))
                    if acc is not None:
                        counts.setdefault(acc, dict.fromkeys(CATEGORIES, 0.0))[cat] += w
        aff = {}
        for acc, c in counts.items():
            total = sum(c.values())
            for cat in CATEGORIES:
                aff[(acc, cat)] = (c[cat] + 1.0) / (total + len(CATEGORIES))
        return aff

    def _affinity(self, account, slot):
        return self.affinity.get((account, slot_category(slot)), 1.0 / len(CATEGORIES))

    # ---------- évaluation ----------
    def win_prob(self, slot, team):
        """Une épreuve sans équipe complète n'est pas comptée comme gagnée (fill)."""
        _name, _diff, _pts, size = SLOT_INFO[slot]
        if len(team) != size:
            return 0.0
        pr = self.params
        strength = sum(self.elig_map[slot][m] for m in team) / size
        return 1.0 / (1.0 + math.exp(-(strength - pr["opp"]) / pr["temp"]))

    def evaluate(self, state, need):
        probs = {s: self.win_prob(s, state[s]) for s in SLOT_NAMES}
        dist = [0.0] * (TOTAL_POINTS + 1)
        dist[0] = 1.0
        for s in SLOT_NAMES:
            pts = SLOT_INFO[s][2]
            p = probs[s]
            if p <= 0:
                continue
            new = [0.0] * len(dist)
            for k, v in enumerate(dist):
                if v == 0.0:
                    continue
                new[k] += v * (1 - p)
                new[k + pts] += v * p
            dist = new
        p_success = sum(dist[need:]) if need < len(dist) else 0.0
        exp_pts = sum(probs[s] * SLOT_INFO[s][2] for s in SLOT_NAMES)
        events = {}
        for s in SLOT_NAMES:
            for _a, pn in state[s]:
                events[pn] = events.get(pn, 0) + 1
        extra = sum(max(0, c - 1) for c in events.values())
        unplayed = sum(1 for pn in self.must_play if pn not in events)
        base = 1.0 / len(CATEGORIES)
        hist = sum(self._affinity(a, s) - base for s in SLOT_NAMES for a, _p in state[s])
        pref = sum(self.pref.get((a, pn), 0.0) for s in SLOT_NAMES for a, pn in state[s])
        missing = sum(
            1 for s, accs in self.forced.items() for a in accs
            if a not in {x for x, _p in state[s]}
        )
        pr = self.params
        score = (
            100 * p_success + 0.5 * exp_pts
            - pr["extra_penalty"] * extra
            - pr["presence_penalty"] * unplayed
            + pr["hist_weight"] * hist + pref
            - 1000.0 * missing
        )
        return score, p_success, exp_pts, extra, probs

    # ---------- recherche ----------
    def _random_team(self, slot, used, rng, length, blocked=frozenset()):
        team, pilots = [], set(blocked)
        for _ in range(length * 8):
            a, pn, _st = rng.choice(self.eligible[slot])
            if a in used or pn in pilots or any(a == x for x, _ in team):
                continue
            team.append((a, pn))
            pilots.add(pn)
            if len(team) == length:
                return team
        return None

    def check_state(self, state):
        """Vérifie les contraintes dures. Retourne la liste des problèmes."""
        problems, seen = [], {}
        for s in SLOT_NAMES:
            team = state[s]
            size = SLOT_INFO[s][3]
            if team and len(team) != size:
                problems.append(f"{s}: équipe incomplète")
            if len({p for _a, p in team}) != len(team):
                problems.append(f"{s}: même joueur deux fois")
            for a, p in team:
                if (a, p) not in self.elig_map[s]:
                    problems.append(f"{s}: {a} piloté par {p} non autorisé")
                if a in seen:
                    problems.append(f"{a}: placé en {seen[a]} et {s}")
                seen[a] = s
        for cat, slots in CATEGORY_SLOTS.items():
            pilots = [p for s in slots for _a, p in state[s]]
            for p in sorted({x for x in pilots if pilots.count(x) > 1}):
                problems.append(f"{p}: plusieurs comptes en {cat}")
        return problems

    def _used_accounts(self, state):
        return {a for s in SLOT_NAMES for a, _p in state[s]}

    @staticmethod
    def _cat_pilots(state, slot, skip=None):
        """Pilotes déjà placés dans le même type d'épreuve (tous les Vanguards, tous les Lieutenants…).
        `skip` = (épreuve, position) d'un membre qu'on est en train de remplacer."""
        out = set()
        for s in CATEGORY_SLOTS[slot_category(slot)]:
            for i, (_a, p) in enumerate(state[s]):
                if skip != (s, i):
                    out.add(p)
        return out

    @staticmethod
    def _pilots_ok(state):
        """Un joueur ne peut jouer qu'un seul compte par type d'épreuve."""
        for slots in CATEGORY_SLOTS.values():
            pilots = [p for s in slots for _a, p in state[s]]
            if len(pilots) != len(set(pilots)):
                return False
        return True

    def _greedy(self, rng):
        state = {s: [] for s in SLOT_NAMES}
        used = set()
        locked = {x for v in self.forced.values() for x in v}
        for s, accs in self.forced.items():
            for a in accs:
                if a in used or len(state[s]) >= SLOT_INFO[s][3]:
                    continue
                blocked = self._cat_pilots(state, s)
                opts = sorted((c for c in self.eligible[s] if c[0] == a and c[1] not in blocked), key=lambda c: -c[2])
                if opts:
                    state[s].append((a, opts[0][1]))
                    used.add(a)
        order = sorted(SLOT_NAMES, key=lambda s: -SLOT_INFO[s][2] + rng.random() * 0.5)
        for s in order:
            size = SLOT_INFO[s][3]
            cands = sorted(self.eligible[s], key=lambda c: -c[2] + rng.random() * 0.5)
            team = list(state[s])
            blocked = self._cat_pilots(state, s) | {p for _a, p in team}
            for a, pn, _st in cands:
                if len(team) == size:
                    break
                if a in used or pn in blocked or any(a == x for x, _ in team):
                    continue
                team.append((a, pn))
                blocked.add(pn)
            if len(team) == size:
                state[s] = team
                used |= {a for a, _ in team}
            else:  # équipe incomplète : on la laisse vide (fill), sauf placements imposés
                state[s] = [m for m in state[s] if m[0] in locked]
                used |= {a for a, _ in state[s]}
        return state

    def _neighbor(self, state, rng):
        new = {s: list(state[s]) for s in SLOT_NAMES}
        used = self._used_accounts(new)
        s = rng.choice(SLOT_NAMES)
        size = SLOT_INFO[s][3]
        team = new[s]
        move = rng.random()

        playing = {p for sl in SLOT_NAMES for _a, p in new[sl]}
        unplayed = [p for p in self.must_play if p not in playing]

        if move < 0.35:
            # remplacer un membre, ou composer une équipe complète
            if not self.eligible[s]:
                return None
            if not team:
                t = self._random_team(s, used, rng, size, blocked=self._cat_pilots(new, s))
                if t is None:
                    return None
                new[s] = t
                return new
            cands = self.eligible[s]
            if unplayed and rng.random() < 0.5:
                u = rng.choice(unplayed)
                cands = [c for c in cands if c[1] == u]
                if not cands:
                    return None
            a, pn, _st = rng.choice(cands)
            if a in used:
                return None
            i = rng.randrange(len(team))
            if pn in self._cat_pilots(new, s, skip=(s, i)):
                return None
            team[i] = (a, pn)
            return new
        if move < 0.52:
            # changer de pilote
            if not team:
                return None
            i = rng.randrange(len(team))
            a = team[i][0]
            blocked = self._cat_pilots(new, s, skip=(s, i))
            opts = [p for (a2, p, _st) in self.eligible[s] if a2 == a and p not in blocked]
            if not opts:
                return None
            fresh = [p for p in opts if p in unplayed]
            team[i] = (a, rng.choice(fresh) if fresh and rng.random() < 0.6 else rng.choice(opts))
            return new
        if move < 0.80:
            # échanger deux placements entre deux épreuves
            s2 = rng.choice(SLOT_NAMES)
            if s2 == s or not new[s] or not new[s2]:
                return None
            i = rng.randrange(len(new[s]))
            j = rng.randrange(len(new[s2]))
            a1, p1 = new[s][i]
            a2, p2 = new[s2][j]

            def pick_pilot(slot, acct, preferred, blocked):
                if (acct, preferred) in self.elig_map[slot] and preferred not in blocked:
                    return preferred
                opts = [p for (a_, p, _st) in self.eligible[slot] if a_ == acct and p not in blocked]
                return rng.choice(opts) if opts else None

            np1 = pick_pilot(s, a2, p2, self._cat_pilots(new, s, skip=(s, i)))
            if np1 is None:
                return None
            new[s][i] = (a2, np1)
            np2 = pick_pilot(s2, a1, p1, self._cat_pilots(new, s2, skip=(s2, j)))
            if np2 is None:
                return None
            new[s2][j] = (a1, np2)
            return new if self._pilots_ok(new) else None
        if move < 0.90:
            # vider une épreuve (elle devient fill)
            if not team:
                return None
            new[s] = []
            return new
        # remplir une épreuve vide avec les meilleurs comptes libres
        if team or not self.eligible[s]:
            return None
        cands = sorted(self.eligible[s], key=lambda c: -c[2] + rng.random() * 2)
        t = []
        blocked = set(self._cat_pilots(new, s))
        for a, pn, _st in cands:
            if a in used or pn in blocked or any(a == x for x, _ in t):
                continue
            t.append((a, pn))
            blocked.add(pn)
            if len(t) == size:
                break
        if len(t) < size:
            return None
        new[s] = t
        return new

    def solve(self, need):
        pr = self.params
        best_state, best_eval = None, None
        for r in range(pr["restarts"]):
            rng = random.Random(pr["seed"] + 1000 * r)
            state = self._greedy(rng)
            cur = self.evaluate(state, need)
            if best_eval is None or cur[0] > best_eval[0]:
                best_state, best_eval = state, cur
            iters = pr["iterations"]
            for it in range(iters):
                temp = 3.0 * (1 - it / iters) + 0.05
                cand = self._neighbor(state, rng)
                if cand is None:
                    continue
                ev = self.evaluate(cand, need)
                if ev[0] >= cur[0] or rng.random() < math.exp((ev[0] - cur[0]) / temp):
                    state, cur = cand, ev
                    if cur[0] > best_eval[0]:
                        best_state, best_eval = {s: list(v) for s, v in state.items()}, cur
        score, p_success, exp_pts, extra, probs = best_eval
        playing = {p for s in SLOT_NAMES for _a, p in best_state[s]}
        return {
            "state": best_state,
            "need": need,
            "p_success": p_success,
            "expected_points": exp_pts,
            "extra_events": extra,
            "probs": probs,
            "unplayed": sorted(p for p in self.must_play if p not in playing),
            "unmet_forced": [
                f"{a} en {s}" for s, accs in self.forced.items() for a in accs
                if a not in {x for x, _p in best_state[s]}
            ],
        }


def slot_text(slot, team):
    """Texte d'une épreuve : noms des comptes, ou « fill » si l'épreuve est vide."""
    names = [a for a, _p in team]
    return " // ".join(names) if names else "fill"


def format_slots(slots, day, opponent, tb, header=""):
    """Lineup au format Discord. `slots` : {épreuve: [noms de comptes]}."""
    sep = "-" * 40

    def t(s):
        names = list(slots.get(s, []))
        if not names or all(n == "fill" for n in names):
            return "fill"
        return " // ".join(names + ["fill"] * (SLOT_INFO[s][3] - len(names)))

    vg = "\n\n".join(f"Vg{i}: {t(f'Vg{i}')}" for i in range(1, 6))
    lt = "\n\n".join(f"Lt{i}: {t(f'Lt{i}')}" for i in (1, 2))
    text = "\n".join([
        f"Lineup for {day} OurTeam vs {opponent}", sep,
        f"TB: {tb}", sep,
        "VANGUARD (hard)", vg, sep,
        "LIEUTENANT (dangerous)", lt, sep,
        "GENERAL (dangerous)", t("Gen"), sep,
        "ACE (nightmare)", f"{t('Ace1')} // {t('Ace2')}", sep,
        "FINAL (unrivaled)", t("Final"),
    ])
    return (header + "\n\n" + text) if header else text


def format_lineup(state, day, opponent, tb, header=""):
    return format_slots({s: [a for a, _p in state[s]] for s in SLOT_NAMES}, day, opponent, tb, header)
