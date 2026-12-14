import hmac
import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

import core
import results_import
import solver
from core import (CATEGORIES, DAYS, DIFF_ORDER, DIFFICULTIES, OVERRIDES, RANK_COLS, build_alias_map,
                  canon_refs, effective_rank, name_key, poll_status, save_data, save_week, slot_category)
from i18n import HOWTO, LANGS, make_translator

load_dotenv()
try:  # Streamlit Cloud : pas de .env ; les secrets de l'app (clés à la racine) sont repris comme variables d'environnement
    for _k, _v in st.secrets.items():
        if isinstance(_v, (str, int, float)):
            os.environ.setdefault(_k, str(_v))
except Exception:
    pass
st.set_page_config(page_title="Lineup Planner", layout="wide")


@st.cache_resource
def _start_discord_bot():
    """Bot Discord (« @bot lineup saturday vs X ») : lancé une seule fois, tant que l'app tourne. RUN_BOT=1."""
    import discord_bot
    return discord_bot.start_in_thread()


if os.environ.get("RUN_BOT") == "1":
    try:
        _bot_thread = _start_discord_bot()
        st.sidebar.caption("🤖 Discord bot: " + ("running" if _bot_thread.is_alive() else "stopped (see the app logs)"))
    except (Exception, SystemExit) as exc:
        st.sidebar.error(f"Discord bot: {exc}")
else:
    st.sidebar.caption("🤖 Discord bot: off (set RUN_BOT=\"1\" in the secrets / .env)")

data = core.load_data()
settings = data["settings"]

# ---------- Langue ----------
with st.sidebar:
    lang = st.selectbox(
        "Langue / Language", list(LANGS), format_func=LANGS.get, key="lang",
        index=list(LANGS).index(settings.get("language", "fr")) if settings.get("language", "fr") in LANGS else 0,
    )
if lang != settings.get("language"):
    settings["language"] = lang
    save_data(data)
_ = make_translator(lang)

# ---------- Mot de passe (optionnel : variable APP_PASSWORD dans .env) ----------
password = os.environ.get("APP_PASSWORD", "")
if password and not st.session_state.get("authenticated"):
    st.title("Lineup Planner")
    typed = st.text_input(_("Mot de passe"), type="password")
    if typed and hmac.compare_digest(typed.encode(), password.encode()):
        st.session_state["authenticated"] = True
        st.rerun()
    elif typed:
        st.error(_("Mot de passe incorrect."))
    st.stop()

# ---------- Aides d'affichage ----------
DAY_LABEL = {"Saturday": _("Samedi"), "Sunday": _("Dimanche"), "Both": _("Les deux")}
STATUS_LABEL = {
    "yes": _("✅ dispo"), "no": _("❌ absent"), "unknown": _("❓ inconnu"), "conflict": _("⚠️ contradiction"),
}
OV_LABEL = {"auto": _("auto"), "dispo": _("dispo"), "absent": _("absent")}
OV_BACK = {v: k for k, v in OV_LABEL.items()}
CAT_LABEL = {c: _(c) for c in CATEGORIES}


def show_table(rows, **kw):
    """Affiche un tableau dont les colonnes (clés françaises) sont traduites."""
    df = rows if isinstance(rows, pd.DataFrame) else pd.DataFrame(rows)
    cfg = {c: st.column_config.Column(_(c)) for c in df.columns}
    st.dataframe(df, hide_index=True, column_config=cfg, **kw)


def format_lineup(h):
    """Texte au format Discord du clan (sans la ligne @Member / CC in ...)."""
    return solver.format_slots(h["slots"], h["day"], h["opponent"], h["tb"])


def show_errors(errors):
    for tmpl, params in errors:
        st.error(_(tmpl, **params))


APP_DIR = Path(__file__).resolve().parent


def fetch_script(script, *args):
    """Lance fetch_poll.py (situé à côté de app.py) dans le dossier de données courant."""
    res = subprocess.run(
        [sys.executable, str(APP_DIR / script), *args], capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    return (res.stdout + res.stderr).strip()


st.title(_("Lineup Planner"))
if "flash" in st.session_state:
    st.success(st.session_state.pop("flash"))

player_names = [p["name"] for p in data["players"]]
week = core.load_week()
if settings.get("auto_clean") and not st.session_state.get("autoclean_done"):
    core.cleanup_apply(data, week, int(settings.get("keep_polls", 12)))
    st.session_state["autoclean_done"] = True
week_before = json.dumps(week, sort_keys=True)

(tab_p, tab_a, tab_o, tab_v, tab_r, tab_l, tab_res, tab_h, tab_c, tab_f, tab_how) = st.tabs([
    _("👤 Joueurs"), _("🎮 Comptes"), _("🔎 Vue d'ensemble"), _("📅 Disponibilités"), _("📣 Relance poll"),
    _("🏆 Lineups"), _("📊 Résultats"), _("📜 Historique"), _("🧹 Nettoyage"), _("💾 Sauvegarde"),
    _("📖 Comment ça marche"),
])

# =====================================================================================
# Joueurs
# =====================================================================================
with tab_p:
    st.caption(_(
        "Ajoutez une ligne avec le « + » en bas du tableau. "
        "Décochez « Sur le Discord » pour les remplaçants hors Discord. "
        "Enregistrez les joueurs avant de créer leurs comptes."
    ))
    edited_p = st.data_editor(
        core.players_df(data["players"]), num_rows="dynamic", hide_index=True, key="players_editor",
        column_config={
            "name": st.column_config.TextColumn(_("Nom du joueur"), required=True),
            "discord_id": st.column_config.TextColumn(
                _("ID Discord"), help=_("Sert à relier les votes du poll au joueur (jamais le pseudo).")),
            "regularity": st.column_config.NumberColumn(_("Régularité (1-5)"), min_value=1, max_value=5, step=1,
                help=_("Fiabilité : présence, ponctualité. Ne mesure pas la force du joueur.")),
            "skill": st.column_config.NumberColumn(
                _("Niveau du joueur (1-10)"), min_value=1, max_value=10, step=1,
                help=_("Force du joueur lui-même, indépendante de la régularité. 5 = moyen. "
                       "Un joueur fort mais pas régulier : niveau haut, régularité basse.")),
            "preferred_accounts": st.column_config.TextColumn(
                _("Comptes préférés (par ordre)"),
                help=_("Noms de comptes séparés par des virgules, le préféré en premier. "
                       "Le solveur le fait jouer ces comptes plutôt que d'autres.")),
            "map_level": st.column_config.SelectboxColumn(
                _("Maps connues jusqu'à"), options=DIFFICULTIES,
                help=_("Plus haute difficulté dont le joueur connaît les maps")),
            "in_discord": st.column_config.CheckboxColumn(_("Sur le Discord")),
            "active": st.column_config.CheckboxColumn(_("Dans le clan")),
            "inactive": st.column_config.CheckboxColumn(
                _("Inactif (pas de relance)"),
                help=_("Dans le clan mais ne répond plus aux polls : il n'est plus relancé par le message de l'onglet Relance poll.")),
            "notes": st.column_config.TextColumn(_("Notes")),
        },
    )
    if st.button(_("Enregistrer les joueurs")):
        new_players = core.clean_players(edited_p)
        canon_refs(new_players, data["accounts"])
        errors = core.validate(new_players, data["accounts"])
        if errors:
            show_errors(errors)
        else:
            data["players"] = new_players
            save_data(data)
            st.session_state["flash"] = _("Joueurs enregistrés ✅")
            st.rerun()

# =====================================================================================
# Comptes
# =====================================================================================
with tab_a:
    st.caption(_(
        "Un compte = une ligne. Alias séparés par des virgules (ex : « misa, ❀misa✿ »). "
        "Rang général de 1 à 10. Les 4 colonnes « Rang … » sont optionnelles : "
        "si elles sont remplies, elles remplacent le rang général pour cette difficulté. "
        "Décochez « Dans le clan » pour les comptes partis : ils restent connus pour lire l'historique."
    ))
    edited_a = st.data_editor(
        core.accounts_df(data["accounts"]), num_rows="dynamic", hide_index=True, key="accounts_editor",
        column_config={
            "name": st.column_config.TextColumn(_("Nom du compte"), required=True),
            "aliases": st.column_config.TextColumn(_("Alias")),
            "owner": st.column_config.SelectboxColumn(_("Propriétaire"), options=[""] + player_names),
            "other_players": st.column_config.TextColumn(
                _("Autres joueurs ayant accès"), help=_("Noms de joueurs séparés par des virgules")),
            "rank": st.column_config.NumberColumn(_("Rang général (1-10)"), min_value=1, max_value=10, step=1),
            "max_difficulty": st.column_config.SelectboxColumn(
                _("Difficulté max du compte"), options=DIFFICULTIES,
                help=_("Plus haute difficulté que la puissance du compte permet de jouer")),
            **{f"rank_{d}": st.column_config.NumberColumn(
                _("Rang {d}", d=d), min_value=1, max_value=10, step=1, help=_("Optionnel")) for d in DIFFICULTIES},
            "active": st.column_config.CheckboxColumn(_("Dans le clan")),
            "notes": st.column_config.TextColumn(_("Notes")),
        },
    )
    if st.button(_("Enregistrer les comptes")):
        new_accounts = core.clean_accounts(edited_a)
        canon_refs(data["players"], new_accounts)
        errors = core.validate(data["players"], new_accounts)
        if errors:
            show_errors(errors)
        else:
            data["accounts"] = new_accounts
            save_data(data)
            st.session_state["flash"] = _("Comptes enregistrés ✅")
            st.rerun()

# =====================================================================================
# Vue d'ensemble
# =====================================================================================
with tab_o:
    st.subheader(_("Comptes utilisables par joueur"))
    rows = []
    for p in data["players"]:
        if not p["active"]:
            continue
        usable = [f"{a['name']} ({a['rank']})" for a in data["accounts"]
                  if a["active"] and (a["owner"] == p["name"] or p["name"] in a["other_players"])]
        rows.append({"Joueur": p["name"], "Niveau": p["skill"], "Maps jusqu'à": p["map_level"],
                     "Nb comptes": len(usable), "Comptes (rang)": ", ".join(usable)})
    show_table(rows)

    st.subheader(_("Rang effectif de chaque compte par difficulté"))
    st.caption(_("« – » = le compte ne peut pas jouer cette difficulté."))
    rank_rows = []
    for a in data["accounts"]:
        if not a["active"]:
            continue
        row = {"Compte": a["name"], "Propriétaire": a["owner"]}
        for d in DIFFICULTIES:
            r = effective_rank(a, d)
            row[d] = str(r) if r else "–"
        rank_rows.append(row)
    show_table(rank_rows)

    st.subheader(_("Qui peut jouer chaque difficulté ?"))
    st.caption(_(
        "Un compte est jouable s'il a un rang pour cette difficulté ET si un joueur actif ayant accès "
        "connaît les maps de cette difficulté (« Maps connues jusqu'à »)."
    ))
    players_by_name = {p["name"]: p for p in data["players"]}
    for dtab, dname in zip(st.tabs(DIFFICULTIES), DIFFICULTIES):
        with dtab:
            rows_d = []
            for a in data["accounts"]:
                if not a["active"]:
                    continue
                r = effective_rank(a, dname)
                if not r:
                    continue
                pilots = [n for n in dict.fromkeys([a["owner"]] + a["other_players"])
                          if n in players_by_name and players_by_name[n]["active"]
                          and DIFF_ORDER[players_by_name[n]["map_level"]] >= DIFF_ORDER[dname]]
                rows_d.append({"Compte": a["name"], "Rang": r, "Pilotes possibles": ", ".join(pilots) or _("⚠️ aucun")})
            rows_d.sort(key=lambda x: -x["Rang"])
            show_table(rows_d)

    st.subheader(_("Points à vérifier"))
    no_owner = [a["name"] for a in data["accounts"] if a["active"] and not a["owner"]]
    if no_owner:
        st.warning(_("Comptes actifs sans propriétaire : {names}", names=", ".join(no_owner)))
    else:
        st.info(_("Aucun problème détecté."))
    st.metric(_("Comptes actifs"), len([a for a in data["accounts"] if a["active"]]))

# =====================================================================================
# Disponibilités
# =====================================================================================
with tab_v:
    polls = core.list_polls()
    c_sel, c_btn = st.columns([3, 2])
    with c_sel:
        if polls:
            labels = {p["message_id"]: _("{date} · {n} votants", date=p.get("poll_date", "")[:10], n=len(p["votes"]))
                      for p in polls}
            poll_id = st.selectbox(_("Poll"), options=list(labels), format_func=lambda k: labels[k], key="poll_select")
            poll = next(p for p in polls if p["message_id"] == poll_id)
        else:
            st.info(_("Aucun poll enregistré : récupérez-le avec le bouton, ou saisissez tout à la main."))
            poll_id, poll = "manual", {"votes": {}}
    with c_btn:
        st.write("")
        if st.button(_("Récupérer le dernier poll depuis Discord")):
            st.session_state["fetch_out"] = fetch_script("fetch_poll.py")
            st.session_state.pop("poll_select", None)
            st.rerun()
    if "fetch_out" in st.session_state:
        with st.expander(_("Résultat de fetch_poll.py"), expanded=False):
            st.code(st.session_state["fetch_out"], language=None)

    entry = core.week_entry(week, poll_id)
    final_avail, to_check, votes_by_player, unknown_voters = core.compute_availability(data, poll, entry)

    st.caption(_(
        "Les votes sont reliés aux joueurs par leur ID Discord, jamais par le pseudo. "
        "« ❓ » et « ⚠️ » comptent comme non disponibles tant que vous ne tranchez pas "
        "dans les colonnes Samedi / Dimanche : « dispo » ou « absent » l'emporte sur le poll. "
        "Joueurs hors Discord (« Sur le Discord » décoché) : mettez « dispo » quand ils sont là. "
        "Ils ne sont placés que sur des Vanguards."
    ))
    rows = []
    for p in data["players"]:
        if not p["active"]:
            continue
        opts = votes_by_player.get(p["name"], [])
        stt = poll_status(opts)
        ov = entry["overrides"].get(p["name"], {})
        rows.append({
            "Joueur": p["name"], "ID Discord": p["discord_id"], "Votes": "".join(opts) or "–",
            "Samedi (poll)": STATUS_LABEL[stt["Saturday"]], "Dimanche (poll)": STATUS_LABEL[stt["Sunday"]],
            "Samedi": OV_LABEL[ov.get("Saturday", "auto")], "Dimanche": OV_LABEL[ov.get("Sunday", "auto")],
        })
    rows.sort(key=lambda r: (r["Votes"] == "–", r["Joueur"].casefold()))
    edited_v = st.data_editor(
        pd.DataFrame(rows), hide_index=True, key=f"avail_editor_{poll_id}_{lang}",
        disabled=["Joueur", "ID Discord", "Votes", "Samedi (poll)", "Dimanche (poll)"],
        column_config={
            "Joueur": st.column_config.Column(_("Joueur")), "ID Discord": st.column_config.Column(_("ID Discord")),
            "Votes": st.column_config.Column(_("Votes")),
            "Samedi (poll)": st.column_config.Column(_("Samedi (poll)")),
            "Dimanche (poll)": st.column_config.Column(_("Dimanche (poll)")),
            "Samedi": st.column_config.SelectboxColumn(_("Samedi (choix)"), options=list(OV_LABEL.values())),
            "Dimanche": st.column_config.SelectboxColumn(_("Dimanche (choix)"), options=list(OV_LABEL.values())),
        },
    )
    if st.button(_("Enregistrer les disponibilités")):
        for _ix, r in edited_v.iterrows():
            sat, sun = OV_BACK[r["Samedi"]], OV_BACK[r["Dimanche"]]
            if sat == "auto" and sun == "auto":
                entry["overrides"].pop(r["Joueur"], None)
            else:
                entry["overrides"][r["Joueur"]] = {"Saturday": sat, "Sunday": sun}
        save_week(week)
        st.session_state["flash"] = _("Disponibilités enregistrées ✅")
        st.rerun()

    if unknown_voters:
        st.warning(_("Votants dont l'ID Discord ne correspond à aucun joueur : ajoutez-les dans l'onglet "
                     "Joueurs avec cet ID (colonne « ID Discord »)."))
        show_table([{"ID Discord": u["id"], "Pseudo": u["name"], "Votes": u["votes"]} for u in unknown_voters])

    st.subheader(_("Résumé"))
    c_sat, c_sun = st.columns(2)
    for col, d in zip((c_sat, c_sun), DAYS):
        with col:
            names = [n for n, ok in final_avail[d].items() if ok]
            st.metric(_("{day} : joueurs disponibles", day=DAY_LABEL[d]), len(names))
            st.write(", ".join(sorted(names, key=str.casefold)) or "–")
            if to_check[d]:
                st.caption(_("❓/⚠️ à vérifier ({n}) : {names}", n=len(to_check[d]),
                             names=", ".join(sorted(to_check[d], key=str.casefold))))

# =====================================================================================
# Relance poll
# =====================================================================================
with tab_r:
    st.caption(_(
        "Message à coller dans Discord pour relancer ceux qui n'ont pas voté au poll choisi dans l'onglet "
        "Disponibilités. Sont relancés : les joueurs « Dans le clan », non inactifs, « Sur le Discord » et avec un ID Discord."
    ))
    suffix = st.text_input(_("Texte du message"), "please don't forget to vote on the poll", key="relance_text")
    pingable = core.pingable_players(data)
    missing_voters = [p for p in pingable if p["discord_id"] not in set(poll["votes"])]
    if poll_id == "manual":
        st.info(_("Aucun poll enregistré : récupérez-le dans l'onglet Disponibilités."))
    elif not missing_voters:
        st.success(_("Tout le monde a voté."))
    else:
        st.write(_("**{n}** joueur(s) n'ont pas voté : {names}", n=len(missing_voters),
                   names=", ".join(p["name"] for p in missing_voters)))
        messages = core.mention_chunks(missing_voters, suffix)
        for i, msg in enumerate(messages, 1):
            if len(messages) > 1:
                st.caption(_("Message {i} sur {n}", i=i, n=len(messages)))
            st.code(msg, language=None)

    st.subheader(_("Joueurs peut-être inactifs"))
    WINDOW = 5
    recent = polls[:WINDOW]
    c1, c2 = st.columns([3, 2])
    with c2:
        if st.button(_("Récupérer les {n} derniers polls depuis Discord", n=WINDOW)):
            st.session_state["fetch_out"] = fetch_script("fetch_poll.py", "--last", str(WINDOW))
            st.session_state.pop("poll_select", None)
            st.rerun()
    with c1:
        if len(recent) < WINDOW:
            st.caption(_("Il faut {n} polls enregistrés pour proposer des joueurs inactifs ({have} pour l'instant). "
                         "Utilisez le bouton pour les récupérer.", n=WINDOW, have=len(recent)))
    if len(recent) >= WINDOW:
        suggestion = [p["name"] for p in pingable if all(p["discord_id"] not in pl["votes"] for pl in recent)]
        if not suggestion:
            st.caption(_("Tous les joueurs relançables ont voté au moins une fois sur les {n} derniers polls.", n=WINDOW))
        else:
            st.caption(_("Aucun vote sur les {n} derniers polls enregistrés :", n=WINDOW))
            to_mark = st.multiselect(_("Marquer comme inactifs"), suggestion, default=suggestion, key="to_mark_inactive")
            if st.button(_("Marquer comme inactifs")) and to_mark:
                for p in data["players"]:
                    if p["name"] in to_mark:
                        p["inactive"] = True
                save_data(data)
                st.session_state["flash"] = _("{n} joueur(s) marqué(s) inactifs ✅", n=len(to_mark))
                st.rerun()

# =====================================================================================
# Lineups
# =====================================================================================
with tab_l:
    st.caption(_(
        "Pour chaque jour, deux lineups : « TB gagné » (il reste 14 points à trouver) et "
        "« TB perdu » (20 points à trouver sur les autres épreuves). "
        "Les disponibilités viennent de l'onglet Disponibilités."
    ))
    cols = st.columns(2)
    for col, d in zip(cols, DAYS):
        with col:
            st.subheader(DAY_LABEL[d])
            m = entry["match"][d]
            m["opponent"] = st.text_input(_("Adversaire"), m["opponent"], key=f"opp_{poll_id}_{d}")
            m["tb"] = st.text_input(_("Team Battle"), m["tb"], key=f"tb_{poll_id}_{d}")
    entry["header"] = st.text_input(_("Ligne d'en-tête (optionnelle)"), entry["header"],
                                    placeholder="@Member CC in 10min", key=f"header_{poll_id}")

    st.markdown(_("**Absences ponctuelles** (un joueur absent d'un type d'épreuve ne peut pas y jouer du tout)"))
    active_names = sorted((p["name"] for p in data["players"] if p["active"]), key=str.casefold)
    with st.form("ban_form", clear_on_submit=True):
        cb = st.columns([2, 1, 3])
        b_player = cb[0].selectbox(_("Joueur"), [""] + active_names)
        b_day = cb[1].selectbox(_("Jour"), ["Both", "Saturday", "Sunday"], format_func=lambda k: DAY_LABEL[k])
        b_cats = cb[2].multiselect(_("Types d'épreuves interdits"), CATEGORIES, format_func=lambda c: CAT_LABEL[c])
        if st.form_submit_button(_("Ajouter")) and b_player and b_cats:
            entry["bans"].append({"player": b_player, "day": b_day, "categories": b_cats})
            save_week(week)
            st.rerun()
    for i, b in enumerate(entry["bans"]):
        cr = st.columns([6, 1])
        cr[0].write(f"• {b['player']} : {', '.join(CAT_LABEL[c] for c in b['categories'])} ({DAY_LABEL[b['day']].lower()})")
        if cr[1].button(_("Supprimer"), key=f"del_ban_{poll_id}_{i}"):
            entry["bans"].pop(i)
            save_week(week)
            st.rerun()

    st.markdown(_("**Tests : imposer ou exclure un compte** (pour essayer une autre idée, par exemple un autre Final)"))
    account_names = sorted((a["name"] for a in data["accounts"] if a["active"]), key=str.casefold)
    with st.form("force_form", clear_on_submit=True):
        cf = st.columns([2, 1, 2])
        f_acc = cf[0].selectbox(_("Compte"), [""] + account_names)
        f_day = cf[1].selectbox(_("Jour "), ["Both", "Saturday", "Sunday"], format_func=lambda k: DAY_LABEL[k])
        f_slot = cf[2].selectbox(_("Épreuve"), ["exclude"] + solver.SLOT_NAMES,
                                 format_func=lambda k: _("Exclure ce compte") if k == "exclude" else k)
        if st.form_submit_button(_("Ajouter")) and f_acc:
            if f_slot == "exclude":
                entry["excluded"].append({"account": f_acc, "day": f_day})
            else:
                entry["forced"].append({"account": f_acc, "day": f_day, "slot": f_slot})
            save_week(week)
            st.rerun()
    for i, f in enumerate(entry["forced"]):
        cr = st.columns([6, 1])
        cr[0].write(_("• {account} imposé en {slot} ({day})", account=f["account"], slot=f["slot"], day=DAY_LABEL[f["day"]].lower()))
        if cr[1].button(_("Supprimer"), key=f"del_forced_{poll_id}_{i}"):
            entry["forced"].pop(i)
            save_week(week)
            st.rerun()
    for i, x in enumerate(entry["excluded"]):
        cr = st.columns([6, 1])
        cr[0].write(_("• {account} exclu ({day})", account=x["account"], day=DAY_LABEL[x["day"]].lower()))
        if cr[1].button(_("Supprimer"), key=f"del_excl_{poll_id}_{i}"):
            entry["excluded"].pop(i)
            save_week(week)
            st.rerun()

    with st.expander(_("Réglages du solveur")):
        p_opp = st.slider(_("Force moyenne de l'adversaire (échelle des rangs)"), 3.0, 9.0, 6.0, 0.5,
                          help=_("Plus c'est haut, plus l'adversaire est fort. 6 = adversaire moyen (50/50 contre un compte de rang 6)."))
        p_extra = st.slider(_("Pénalité par épreuve supplémentaire d'un joueur"), 0.0, 10.0, 2.0, 0.5,
                            help=_("Un joueur ne joue une 2e épreuve que si cela augmente la chance de victoire d'au moins ce nombre de points de %."))
        p_presence = st.slider(_("Faire jouer tous les présents (pénalité)"), 0.0, 40.0, 15.0, 1.0,
                               help=_("Pénalité pour chaque joueur disponible (sur le Discord) qui ne joue aucune épreuve. "
                                      "0 = pas d'obligation. Plus c'est haut, plus tout le monde est placé, même au prix de la chance de victoire."))
        p_pref = st.slider(_("Poids des préférences d'alt"), 0.0, 10.0, 3.0, 0.5,
                           help=_("Un joueur est placé sur ses comptes préférés (colonne « Comptes préférés » de l'onglet Joueurs, "
                                  "puis ordre d'accès aux comptes). 0 = ignorer."))
        p_hist = st.slider(_("Poids de l'historique"), 0.0, 6.0, 2.0, 0.5,
                           help=_("0 = ignorer l'historique. Plus c'est haut, plus le solveur reproduit les habitudes passées "
                                  "(un compte placé souvent en Ace reste en Ace). Les lineups récents comptent plus."))
    with st.expander(_("Options d'export")):
        append_multi = st.checkbox(_("Ajouter à la fin du lineup la liste des joueurs qui jouent plusieurs épreuves"), key="append_multi")
        multi_mode = st.radio(_("Noms dans cette liste"), ["mention", "name"], horizontal=True, key="multi_mode",
                              format_func=lambda k: _("Mention Discord (<@id>)") if k == "mention" else _("Nom simple (@Nom)"))
        multi_single = st.checkbox(_("Inclure aussi les joueurs qui ne jouent qu'une épreuve"), key="multi_single")

    if st.button(_("Générer les lineups"), type="primary"):
        results = {}
        params = {"opp": p_opp, "extra_penalty": p_extra, "presence_penalty": p_presence, "pref_weight": p_pref,
                  "hist_weight": p_hist, "iterations": 20000, "restarts": 4}
        with st.spinner(_("Calcul en cours (quelques secondes)…")):
            for d in DAYS:
                forced, excluded = {}, set()
                for f in entry["forced"]:
                    if f["day"] in (d, "Both"):
                        forced.setdefault(f["slot"], []).append(f["account"])
                for x in entry["excluded"]:
                    if x["day"] in (d, "Both"):
                        excluded.add(x["account"])
                prob = solver.Problem(data["players"], data["accounts"], final_avail[d], core.bans_for_day(entry, d),
                                      params, history=data["history"], forced=forced, excluded=excluded)
                results[d] = {
                    "won": prob.solve(solver.WIN_TARGET - solver.TB_POINTS),
                    "lost": prob.solve(solver.WIN_TARGET),
                    "n_avail": sum(final_avail[d].values()),
                }
        st.session_state["results"] = results

    results = st.session_state.get("results")
    if results:
        st.divider()
        st.caption(_("Régénérez les lineups après toute modification des disponibilités, des absences ou des réglages."))
        for d in DAYS:
            r = results[d]
            st.subheader(DAY_LABEL[d])
            if r["n_avail"] == 0:
                st.warning(_("Aucun joueur disponible ce jour-là."))
                continue
            tab_won, tab_lost = st.tabs([_("TB gagné (14 points à trouver)"), _("TB perdu (20 points à trouver)")])
            for tab, key in ((tab_won, "won"), (tab_lost, "lost")):
                res = r[key]
                state = res["state"]
                with tab:
                    c1, c2, c3 = st.columns(3)
                    c1.metric(_("Chance d'atteindre 20 pts"), f"{res['p_success']:.0%}")
                    c2.metric(_("Points attendus (hors TB)"), f"{res['expected_points']:.1f}")
                    c3.metric(_("Épreuves en plus d'un joueur"), res["extra_events"])
                    m = entry["match"][d]
                    text = solver.format_lineup(state, d, m["opponent"] or "?", m["tb"] or "?", entry["header"])
                    multi_text = core.format_multi_play(state, data["players"], mention=(multi_mode == "mention"),
                                                        min_events=1 if multi_single else 2)
                    if append_multi and multi_text:
                        text += "\n\n" + multi_text
                    st.code(text, language=None)
                    if multi_text and not append_multi:
                        st.caption(_("Joueurs qui jouent plusieurs épreuves (à coller après le lineup) :"))
                        st.code(multi_text, language=None)
                    table = [{"Épreuve": sl, "Comptes": solver.slot_text(sl, state[sl]),
                              "Joueurs": " // ".join(p for _a, p in state[sl]) or "–",
                              "Victoire": f"{res['probs'][sl]:.0%}"} for sl in solver.SLOT_NAMES]
                    show_table(table)
                    to_fill = [sl for sl in solver.SLOT_NAMES if len(state[sl]) < solver.SLOT_INFO[sl][3]]
                    if to_fill:
                        st.caption(_("fill (à compléter à la main) : {slots}", slots=", ".join(to_fill)))
                    if res.get("unplayed"):
                        st.caption(_("Présents qui ne jouent pas : {names}", names=", ".join(res["unplayed"])))
                    if res.get("unmet_forced"):
                        st.warning(_("Placement imposé impossible (compte indisponible, sans pilote ou exclu) : {items}",
                                     items=", ".join(res["unmet_forced"])))

# =====================================================================================
# Résultats
# =====================================================================================
with tab_res:
    st.caption(_(
        "Notez, si vous le souhaitez, le résultat de chaque clash : tout est facultatif. "
        "Les lineups sont classés du plus récent au plus ancien. Cliquez sur « Enregistrer les résultats » : "
        "ils sont écrits dans data.json et ne se perdent pas quand vous fermez l'app."
    ))
    history = data["history"]
    if not history:
        st.info(_("Aucun lineup dans l'historique. Importez-les depuis l'onglet Historique (bouton d'import)."))
    else:
        def _t(text):
            try:
                return _(text)
            except Exception:
                return text

        results_import.render(data, history, save_data, _t)
        only_missing = st.checkbox(_("Seulement les lineups sans résultat"), key="only_missing")
        df_res = core.results_df(history)
        if only_missing:
            df_res = df_res[(df_res["clash"] == "") & (df_res["tb_result"] == "") & df_res["points"].isna()
                            & (df_res[solver.SLOT_NAMES] == "").all(axis=1)]
        df_show = df_res.copy()
        df_show["day"] = df_show["day"].map(lambda d: DAY_LABEL.get(d, d))
        sym_opts = ["", "✅", "❌"]
        cfg = {
            "id": None,
            "date": st.column_config.Column(_("Date")),
            "day": st.column_config.Column(_("Jour")),
            "opponent": st.column_config.Column(_("Adversaire")),
            "team_battle": st.column_config.Column(_("Team Battle")),
            "clash": st.column_config.SelectboxColumn(_("Clash"), options=sym_opts, help=_("✅ victoire (20 points ou plus), ❌ défaite")),
            "tb_result": st.column_config.SelectboxColumn(_("Résultat TB"), options=sym_opts),
            "points": st.column_config.NumberColumn(_("Points"), min_value=0, max_value=39, step=1),
            **{sl: st.column_config.SelectboxColumn(sl, options=sym_opts) for sl in solver.SLOT_NAMES},
        }
        edited_res = st.data_editor(
            df_show, hide_index=True, column_config=cfg, key=f"results_editor_{only_missing}_{lang}",
            disabled=["id", "date", "day", "opponent", "team_battle"],
        )
        if st.button(_("Enregistrer les résultats"), type="primary"):
            edited_res = edited_res.copy()
            n = core.apply_results(history, edited_res)
            save_data(data)
            st.session_state["flash"] = _("Résultats enregistrés ✅ ({n} lineup(s) modifié(s))", n=n)
            st.rerun()

        per_slot, clash = core.results_stats(history)
        st.subheader(_("Bilan"))
        if clash[1] or any(v[1] for v in per_slot.values()):
            if clash[1]:
                st.metric(_("Clashs gagnés"), f"{clash[0]} / {clash[1]}")
            show_table([{"Épreuve": sl, "Victoires": v[0], "Notés": v[1],
                         "Taux": f"{v[0] / v[1]:.0%}" if v[1] else "–"} for sl, v in per_slot.items()])
            mvps = [(h.get("date", "")[:10], h["opponent"], sl, n) for h in core.sorted_history(history)
                    for sl, n in h.get("results", {}).get("mvp", {}).items()]
            if mvps:
                st.subheader("MVP")
                show_table([{"Date": d, "Adversaire": o, "Épreuve": sl, "MVP": n} for d, o, sl, n in mvps])
            st.caption(_("Ces résultats ne sont pas encore utilisés par le solveur : ils servent de mémoire et de bilan."))
        else:
            st.caption(_("Aucun résultat noté pour l'instant."))

# =====================================================================================
# Historique
# =====================================================================================
with tab_h:
    history = data["history"]
    fill_extra = settings.get("fill_words", [])
    alias_map = build_alias_map(data["accounts"])
    counts, unknown = {}, set()
    for h in history:
        for slot, names in h["slots"].items():
            cat = slot_category(slot)
            for n in names:
                if n == "fill":
                    continue
                acc = alias_map.get(name_key(n))
                if acc is None:
                    unknown.add(n)
                    continue
                counts.setdefault(acc, {c: 0 for c in CATEGORIES})[cat] += 1

    st.caption(_("Lit le channel LINEUP_CHANNEL_ID du fichier .env. Sans doublon : les lineups déjà importés sont relus et mis à jour."))
    c_imp1, c_imp2 = st.columns(2)
    with c_imp1:
        if st.button(_("Importer les anciens lineups depuis Discord")):
            st.session_state["fetch_lineups_out"] = fetch_script("fetch_lineups.py")
            st.rerun()
    with c_imp2:
        if st.button(_("Voir des lineups non reconnus (texte brut)")):
            st.session_state["fetch_lineups_out"] = fetch_script("fetch_lineups.py", "--show-rejected", "3")
            st.rerun()
    if "fetch_lineups_out" in st.session_state:
        with st.expander(_("Résultat de fetch_lineups.py"), expanded=True):
            st.code(st.session_state["fetch_lineups_out"], language=None)

    st.subheader(_("Utilisation des comptes ({n} lineups)", n=len(history)))
    st.caption(_("Nombre de placements par type d'épreuve. « fill » n'est pas compté."))
    if counts:
        show_table(pd.DataFrame([{"Compte": acc, **c, "Total": sum(c.values())} for acc, c in counts.items()])
                   .sort_values("Total", ascending=False))
    if unknown:
        st.warning(_("Noms de l'historique absents des comptes et alias : {names}", names=", ".join(sorted(unknown))))
        pick = st.multiselect(_("Ignorer ces noms (les traiter comme fill)"), sorted(unknown), key="ignore_pick")
        if st.button(_("Ignorer (fill)")) and pick:
            settings["fill_words"] = sorted(set(fill_extra) | set(pick), key=str.casefold)
            core.normalize_history(history, settings["fill_words"])
            save_data(data)
            st.session_state["flash"] = _("{n} nom(s) ignoré(s) ✅", n=len(pick))
            st.rerun()

    with st.expander(_("Mots ignorés (traités comme fill)")):
        from lineup_parser import DEFAULT_FILL_WORDS
        st.caption(_("Ces mots, quand ils remplacent un nom dans un lineup, veulent dire « fill » : "
                     "les mots d'origine, plus ceux que vous ajoutez ci-dessous (un par ligne, ex : ---?---). "
                     "Les tirets, étoiles et crochets autour sont ignorés."))
        st.code(", ".join(DEFAULT_FILL_WORDS), language=None)
        extra_text = st.text_area(_("Mots ajoutés"), "\n".join(fill_extra), key=f"fill_words_{len(fill_extra)}")
        if st.button(_("Enregistrer les mots ignorés")):
            settings["fill_words"] = [w.strip() for w in extra_text.splitlines() if w.strip()]
            core.normalize_history(history, settings["fill_words"])
            save_data(data)
            st.session_state["flash"] = _("Mots ignorés enregistrés ✅")
            st.rerun()

    st.subheader(_("Cohérence avec vos comptes"))
    st.caption(_("Compare la plus haute difficulté où chaque compte actif a été placé dans l'historique "
                 "avec ce que l'app lui permet de jouer."))
    cat_diff = {"Vanguard": "hard", "Lieutenant": "dangerous", "General": "dangerous", "Ace": "nightmare", "Final": "unrivaled"}
    acc_by_name = {a["name"]: a for a in data["accounts"]}
    gaps = []
    for acc, c in counts.items():
        a = acc_by_name[acc]
        if not a["active"]:
            continue
        top = max((cat_diff[k] for k, v in c.items() if v), key=lambda x: DIFF_ORDER[x])
        if effective_rank(a, top) is None:
            playable = [x for x in DIFFICULTIES if effective_rank(a, x)]
            gaps.append({"Compte": acc, "Historique : placé jusqu'en": top,
                         "App : peut jouer jusqu'en": playable[-1] if playable else "–"})
    if gaps:
        st.warning(_("Comptes placés dans l'historique plus haut que ce que l'app leur permet :"))
        show_table(gaps)
    else:
        st.success(_("Aucun écart : tous les comptes actifs de l'historique sont autorisés à leur niveau d'alors."))
    never = [a["name"] for a in data["accounts"] if a["active"] and a["name"] not in counts]
    if never:
        st.caption(_("Comptes actifs jamais vus dans l'historique : {names}", names=", ".join(never)))

    pkey = {name_key(p["name"]): p["name"] for p in data["players"]}
    seen_pilots = {}
    for h in history:
        for slot, plist in (h.get("pilots") or {}).items():
            for acc_name, pil in zip(h["slots"].get(slot, []), plist):
                acc = alias_map.get(name_key(acc_name))
                pn = pkey.get(name_key(pil)) if pil else None
                if acc and pn:
                    seen_pilots[(acc, pn)] = seen_pilots.get((acc, pn), 0) + 1
    missing_access = [{"Compte": acc, "Joueur noté dans l'historique": pn, "Fois": c}
                      for (acc, pn), c in sorted(seen_pilots.items())
                      if pn != acc_by_name[acc]["owner"] and pn not in acc_by_name[acc]["other_players"]]
    if missing_access:
        st.warning(_("Joueurs notés comme pilotes d'un compte dans l'historique, mais absents de ses accès :"))
        show_table(missing_access)

    st.subheader(_("Lineups"))
    ordered = core.sorted_history(history)
    show_all = len(ordered) <= 15 or st.checkbox(_("Afficher les {n} lineups (15 plus récents par défaut)", n=len(ordered)))
    for h in ordered if show_all else ordered[:15]:
        label = f"#{h['id']} · " + (h["date"][:10] + " · " if h.get("date") else "")
        label += f"{DAY_LABEL.get(h['day'], h['day'])} vs {h['opponent']} · TB {h['tb']}"
        if h.get("note"):
            label += f" · {h['note']}"
        with st.expander(label):
            st.code(format_lineup(h), language=None)

# =====================================================================================
# Nettoyage
# =====================================================================================
with tab_c:
    st.caption(_("Supprime ce qui ne sert plus pour garder l'app légère : anciens polls enregistrés, "
                 "semaines de ces polls, et réglages qui citent des joueurs ou comptes supprimés. "
                 "Les joueurs, comptes, lineups et résultats ne sont jamais touchés."))
    keep = st.number_input(_("Nombre de polls à garder"), min_value=5, max_value=100,
                           value=int(settings.get("keep_polls", 12)), step=1, key="keep_polls_input")
    prev = core.cleanup_preview(data, week, int(keep))
    c1, c2, c3 = st.columns(3)
    c1.metric(_("Anciens polls à supprimer"), len(prev["old_poll_files"]))
    c2.metric(_("Semaines à supprimer"), len(prev["old_weeks"]))
    c3.metric(_("Réglages orphelins"), prev["orphans"])
    if st.button(_("Nettoyer maintenant")):
        core.cleanup_apply(data, week, int(keep))
        st.session_state["flash"] = _("Nettoyage terminé ✅")
        st.rerun()
    auto = st.checkbox(_("Nettoyer automatiquement au lancement de l'app"), value=bool(settings.get("auto_clean")),
                       key="auto_clean_box")
    if auto != bool(settings.get("auto_clean")) or int(keep) != int(settings.get("keep_polls", 12)):
        settings["auto_clean"] = auto
        settings["keep_polls"] = int(keep)
        save_data(data)

# =====================================================================================
# Sauvegarde
# =====================================================================================
with tab_f:
    st.download_button(_("Télécharger data.json"), data=json.dumps(data, ensure_ascii=False, indent=2),
                       file_name="data.json", mime="application/json")
    up = st.file_uploader(_("Restaurer depuis un data.json"), type="json")
    if up is not None and st.button(_("Remplacer mes données par ce fichier")):
        new = json.load(up)
        if "players" in new and "accounts" in new:
            new.setdefault("history", data.get("history", []))
            new.setdefault("settings", data.get("settings", {}))
            save_data(new)
            st.session_state["flash"] = _("Données restaurées ✅")
            st.rerun()
        else:
            st.error(_("Fichier invalide : il faut les clés « players » et « accounts »."))

# =====================================================================================
# Comment ça marche
# =====================================================================================
with tab_how:
    st.markdown(HOWTO[lang])

if json.dumps(week, sort_keys=True) != week_before:
    save_week(week)
