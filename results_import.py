"""Import des résultats de clashs depuis les captures d'écran (onglet Résultats).

Un thread peut contenir plusieurs clashs : ils sont découpés automatiquement, du plus récent au plus ancien,
puis associés chacun au bon lineup (nom du clan adverse lu sur la capture + date). Rien n'est enregistré
sans vérification : les clashs douteux restent décochés."""
import difflib
import os
from datetime import datetime, timedelta

import pandas as pd
import streamlit as st

import core
import solver
from battle_reader import (classify_screen, download_attachment, list_attachments, ocr_available,
                           read_battle_screen, read_header, read_tb_banner, read_team_battle, split_battles)

DEFAULT_THREAD = os.environ.get("DISCORD_THREAD_ID", "")
OUR_CLAN = os.environ.get("OUR_CLAN_NAME", "")
BACK = {"✅": "win", "❌": "loss", "": ""}
SHAPE = {s[0]: s[3] for s in solver.SLOTS}  # 3 = 3v3, 1 = 1v1
MATCH_OK = 0.75       # nom du clan adverse : correspondance sûre
MATCH_MAYBE = 0.5     # correspondance probable, à confirmer
MAX_DAYS = 5          # capture postée au plus 5 jours après le lineup
HARD_CAP = 30


@st.cache_data(show_spinner=False)
def _team(images):
    """Parmi les captures Team Battle d'un clash : premiers scores lisibles + noms des clans (vote)."""
    sums, names, banners = {"blue": None, "red": None}, [], []
    for data in images:
        b = read_tb_banner(data)
        if b:
            banners.append(b)
        if not (sums["blue"] and sums["red"]):
            res = read_team_battle(data)
            if res["blue"] and res["red"]:
                sums = res
        us, opp = read_header(data)
        if opp:
            names.append((us, opp))
    us = max({n[0] for n in names}, key=[n[0] for n in names].count, default="")
    opp = max({n[1] for n in names}, key=[n[1] for n in names].count, default="")
    banner = max(set(banners), key=banners.count) if banners else None  # « win » / « loss » (VICTORY / DEFEAT)
    return sums, us, opp, banner


@st.cache_data(show_spinner=False)
def _screen(data):
    return read_battle_screen(data)


def _ratio(a, b):
    return difflib.SequenceMatcher(None, a.casefold(), b.casefold()).ratio() if a and b else 0.0


def _snap(name, accounts):
    """Rapproche un pseudo lu par OCR d'un compte connu (noms et alias) ; sinon renvoie le texte lu."""
    if not name:
        return name
    best, score = None, 0.0
    for a in accounts:
        for label in [a["name"]] + list(a.get("aliases", [])):
            r = _ratio(name, label)
            if r > score:
                best, score = a["name"], r
    return best if best and score >= 0.7 else name


def _decide(g):
    """Gagnant d'un combat : un côté sans aucun joueur perd par forfait (0v1) ; sinon la meilleure progression."""
    if g["blue_n"] == 0 and g["red_n"] > 0:
        return "❌"
    if g["red_n"] == 0 and g["blue_n"] > 0:
        return "✅"
    bp, rp = g["blue_progress"] or 0.0, g["red_progress"] or 0.0
    return "✅" if bp > rp else "❌" if rp > bp else ""


def _parse(ts):
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except Exception:
        return None


def _label(h):
    return f"#{h['id']} · {h.get('date', '')[:10]} · {h['day']} · vs {h['opponent']}" + (" ✅" if h.get("results") else "")


def match_lineup(history, opponent, ts, used, aliases=None):
    """(lineup, ratio, alerte_date) : meilleur lineup non utilisé pour ce clan adverse."""
    best, best_key = None, (-1.0, 0.0)
    when = _parse(ts) if ts else None
    for h in history:
        if h["id"] in used:
            continue
        names = [opponent] + list((aliases or {}).get((opponent or "").casefold(), []))  # ex. « ZAPE » = « UM »
        r = max(_ratio(n, h["opponent"]) for n in names)
        hd = _parse(h.get("date", "")) if h.get("date") else None
        gap = (when - hd).total_seconds() / 86400 if when and hd else None
        # à égalité de nom, on préfère le lineup le plus proche avant la capture
        closeness = -abs(gap) if gap is not None else 0.0
        if (r, closeness) > best_key:
            best, best_key = (h, r, gap), (r, closeness)
    if best is None:
        return None, 0.0, None
    return best


def render(data, history, save_data, t):
    """t : traducteur sûr (str -> str). Écrit dans history[...]['results'] puis save_data(data)."""
    with st.expander(t("📷 Importer des clashs depuis les captures d'écran"), expanded=False):
        if not ocr_available():
            st.warning(t("OCR indisponible : installez Tesseract OCR (Windows) et `pytesseract` "
                         "(pip install -r requirements.txt). Le tableau ci-dessous reste utilisable à la main."))
            return
        settings = data["settings"]
        c1, c2 = st.columns([2, 1])
        try:
            secret_token = st.secrets.get("DISCORD_BOT_TOKEN", "")
        except FileNotFoundError:
            secret_token = ""
        token = os.environ.get("DISCORD_BOT_TOKEN") or secret_token
        thread = c1.text_input(t("ID du thread des captures"),
                               value=settings.get("results_thread_id", DEFAULT_THREAD), key="ri_thread")
        c3, c4, c5 = st.columns([1, 1, 1])
        far = c3.checkbox(t("Le plus loin possible"), value=False, key="ri_far",
                          help=t("Remonte dans le thread jusqu'à un clash déjà enregistré (maximum 30 clashs)."))
        count = c4.number_input(t("Nombre de clashs"), 1, HARD_CAP, 1, disabled=far, key="ri_count")
        overwrite = c5.checkbox(t("Remplacer les résultats existants"), value=False, key="ri_over")
        n_wanted = HARD_CAP if far else int(count)

        if st.button(t("Récupérer les captures"), disabled=not token, key="ri_fetch"):
            try:
                with st.spinner(t("Lecture du thread…")):
                    atts = list_attachments(token, thread.strip())
                window, bar = [], st.progress(0.0)
                target_fights = n_wanted * 11
                fight_count = 0
                team_after_target = False
                for k, att in enumerate(reversed(atts)):
                    if len(window) >= n_wanted * 20:
                        break
                    img = download_attachment(att)
                    kind = classify_screen(img["bytes"])
                    if kind == "F" and team_after_target:
                        break
                    window.insert(0, img)
                    if kind == "F":
                        fight_count += 1
                    elif fight_count >= target_fights:
                        team_after_target = True
                    bar.progress((k + 1) / max(1, len(atts)))
                bar.empty()
                st.session_state["ri_images"] = window
                if thread.strip() != settings.get("results_thread_id"):
                    settings["results_thread_id"] = thread.strip()
                    save_data(data)
            except Exception as exc:
                st.error(f"{t('Impossible de récupérer les images')} : {exc}")
        ups = st.file_uploader(t("Ou importer depuis l'ordinateur (ordre chronologique)"),
                               type=["png", "jpg", "jpeg", "webp"], accept_multiple_files=True, key="ri_up")
        if ups:
            st.session_state["ri_images"] = [{"name": f.name, "bytes": f.getvalue(), "timestamp": ""} for f in ups]

        images = st.session_state.get("ri_images", [])
        if not images:
            return
        if not history:
            st.info(t("Aucun lineup dans l'historique."))
            return

        limit = None if ups else n_wanted
        battles = split_battles(images)[::-1][:limit]
        if not far and not ups:
            # Secours : si le classement automatique ne trouve pas assez de clashs complets, on force
            # les 11 × n dernières captures en « combats » (les contrôles de forme 3v3/1v1 restent actifs).
            forced = split_battles(images, latest_fights=n_wanted * 11)[::-1][:limit]
            done = lambda bs: sum(b["fights"] is not None for b in bs)
            if done(forced) > done(battles):
                battles = forced
        sig = f"{len(images)}|{images[0]['name']}|{images[-1]['name']}"
        st.caption(t("{n} capture(s) lues, {b} clash(s) détecté(s).").format(n=len(images), b=len(battles)))

        used, rows, details = set(), [], []
        stop_msg, progress = "", st.progress(0.0)
        for bi, b in enumerate(battles):
            progress.progress((bi + 1) / max(1, len(battles)))
            alerts = []
            fights = b["fights"]
            ts = (b["images"][-1].get("timestamp") or "") if b["images"] else ""
            sums, us, opp, banner = ({"blue": None, "red": None}, "", "", None)
            if b["tb"]:
                sums, us, opp, banner = _team(tuple(i["bytes"] for i in b["tb"]))
            else:
                alerts.append(t("aucune capture Team Battle"))
            h, ratio, gap = match_lineup(history, opp, ts, used, data["settings"].get("opponent_aliases", {}))
            if h is not None and ratio >= MATCH_MAYBE:
                used.add(h["id"])  # un lineup ne sert qu'à un clash
            already = h is not None and bool(h.get("results")) and ratio >= MATCH_OK

            if already and not overwrite:
                if far:
                    stop_msg = t("Arrêt au clash du {d} (vs {o}) : déjà enregistré.").format(
                        d=(h.get("date") or "")[:10], o=h["opponent"])
                    break
                alerts.append(t("déjà enregistré"))
            if fights is None:
                alerts.append(t("incomplet : {n} capture(s) de combat au lieu de 11 (capture oubliée ?)").format(n=b["partial"]))
            # --- sécurité : bon clan ?
            if us and _ratio(us, OUR_CLAN) < 0.6:
                alerts.append(t("l'équipe bleue lue est « {u} », pas {c}").format(u=us, c=OUR_CLAN))
            if not opp:
                alerts.append(t("clan adverse illisible"))
            elif h is None:
                alerts.append(t("aucun lineup disponible"))
            elif ratio < MATCH_MAYBE:
                alerts.append(t("clan lu « {o} » ≠ lineup « {l} »").format(o=opp, l=h["opponent"]))
            elif ratio < MATCH_OK:
                alerts.append(t("clan lu « {o} » proche de « {l} » : à confirmer").format(o=opp, l=h["opponent"]))
            if gap is not None and not (-0.5 <= gap <= MAX_DAYS):
                alerts.append(t("date incohérente ({g:.0f} j entre le lineup et les captures)").format(g=gap))
            # --- sécurité : forme des captures (3v3 / 1v1) dans l'ordre attendu
            guesses, edited = None, None
            if fights is not None:
                guesses = [_screen(i["bytes"]) for i in fights]
                for slot, g in zip(solver.SLOT_NAMES, guesses):
                    biggest = max(g["blue_n"], g["red_n"])
                    if g["blue_n"] + g["red_n"] == 0:
                        alerts.append(t("{s} : aucun joueur lu sur la capture").format(s=slot))
                        break
                    if biggest > SHAPE[slot]:
                        alerts.append(t("{s} : {nb}v{nr} impossible pour cette épreuve (ordre ou capture manquante ?)")
                                      .format(s=slot, nb=g["blue_n"], nr=g["red_n"]))
                        break
            sums_missing = not (sums["blue"] and sums["red"])
            digits_win = None if sums_missing else ("win" if sums["blue"] > sums["red"] else "loss")
            if banner and digits_win and banner != digits_win:
                alerts.append(t("Team Battle : la bannière dit {b} mais les scores lus disent le contraire (chiffres à vérifier)")
                              .format(b="VICTORY" if banner == "win" else "DEFEAT"))
            elif b["tb"] and not banner and not sums_missing and abs(sums["blue"] - sums["red"]) / max(sums["blue"], sums["red"]) < 0.03:
                alerts.append(t("Team Battle serré : vérifier les chiffres (1 lu 4)"))
            if b["tb"] and not banner and sums_missing:
                alerts.append(t("résultat Team Battle illisible"))

            ok = (not alerts) and h is not None and fights is not None
            detail_rows = []
            if fights is not None:
                bb, rr = float(sums["blue"] or 0), float(sums["red"] or 0)
                tb_win = {"win": "✅", "loss": "❌"}.get(banner) or ("✅" if bb > rr else "❌" if rr > bb else "")
                detail_rows.append({"Épreuve": "TB", "Nous": bb, "Eux": rr,
                                    "Gagnant": tb_win, "MVP": "", "Perf. MVP": None})
                for slot, g in zip(solver.SLOT_NAMES, guesses):
                    bp, rp = g["blue_progress"] or 0.0, g["red_progress"] or 0.0
                    is3 = SHAPE[slot] == 3
                    detail_rows.append({"Épreuve": slot, "Nous": bp, "Eux": rp, "Gagnant": _decide(g),
                                        "MVP": _snap(g["mvp"], data.get("accounts", [])) if is3 else "", "Perf. MVP": g["mvp_perf"] if is3 else None})
            details.append((b, detail_rows))
            rows.append({"alerts": alerts, "lineup": h, "ratio": ratio, "opp": opp, "ts": ts, "ok": ok,
                         "has_fights": fights is not None})
        progress.empty()

        # ---- Détail de chaque clash (éditable), puis résumé
        summary_box = st.container()
        edited_details = []
        pts = {s[0]: s[2] for s in solver.SLOTS}
        pts["TB"] = solver.TB_POINTS
        for bi, ((b, detail_rows), row) in enumerate(zip(details, rows)):
            title = f"{(row['ts'] or '')[:10]} · {row['opp'] or '?'}"
            with st.expander(f"{'✅' if row['ok'] else '⚠️'} {title}", expanded=False):
                if not detail_rows:
                    st.error(t("Clash incomplet : impossible d'attribuer les captures aux épreuves. "
                               "Complétez le thread ou saisissez ce clash à la main."))
                    edited_details.append(None)
                    continue
                for a in row["alerts"]:
                    st.warning(a)
                ed = st.data_editor(
                    pd.DataFrame(detail_rows), hide_index=True, key=f"ri_t_{sig}_{bi}", disabled=["Épreuve"],
                    column_config={
                        "Nous": st.column_config.NumberColumn(t("Nous (progress % / score TB)"), format="%.1f"),
                        "Eux": st.column_config.NumberColumn(t("Eux"), format="%.1f"),
                        "Gagnant": st.column_config.SelectboxColumn(t("Gagnant"), options=["", "✅", "❌"]),
                        "MVP": st.column_config.TextColumn(t("MVP (3v3)")),
                        "Perf. MVP": st.column_config.NumberColumn(t("Perf. MVP"), format="%.1f"),
                    })
                if (ed["Gagnant"] == "").any():
                    st.warning(t("Égalité ou valeur non lue : choisissez le gagnant des lignes vides."))
                edited_details.append(ed)
                shown = (b["tb"][:1] if b["tb"] else []) + (b["fights"] or [])
                if st.checkbox(t("Voir les captures"), key=f"ri_img_{sig}_{bi}"):
                    for im in shown:
                        st.image(im["bytes"], caption=im["name"])

        # ---- Résumé : choix du lineup et case « Enregistrer »
        options = [_label(h) for h in core.sorted_history(history)]
        by_label = {_label(h): h for h in history}
        table = []
        for row, ed in zip(rows, edited_details):
            total = None
            if ed is not None:
                total = int(sum(pts[e] for e, w in zip(ed["Épreuve"], ed["Gagnant"]) if w == "✅"))
            table.append({
                "Enregistrer": bool(row["ok"]) and ed is not None and not (ed["Gagnant"] == "").any(),
                "Statut": "✅ " + t("vérifié") if row["ok"] else "⚠️ " + t("à vérifier"),
                "Date": (row["ts"] or "")[:10], "Clan lu": row["opp"],
                "Lineup": _label(row["lineup"]) if row["lineup"] else None,
                "Points": total,
                "Alertes": " ; ".join(row["alerts"]),
            })
        with summary_box:
            if stop_msg:
                st.info(stop_msg)
            if not table:
                st.info(t("Aucun clash à enregistrer."))
                return
            st.caption(t("Seuls les clashs vérifiés (✅) sont cochés. Vérifiez les autres avant de les cocher."))
            summary = st.data_editor(
                pd.DataFrame(table), hide_index=True, key=f"ri_sum_{sig}",
                disabled=["Statut", "Date", "Clan lu", "Points", "Alertes"],
                column_config={
                    "Enregistrer": st.column_config.CheckboxColumn(t("Enregistrer")),
                    "Lineup": st.column_config.SelectboxColumn(t("Lineup"), options=options, width="large"),
                    "Alertes": st.column_config.TextColumn(t("Alertes"), width="large"),
                })
            if st.button(t("Enregistrer les clashs cochés"), type="primary", key="ri_save"):
                chosen, errors, todo = set(), [], []
                for (_i, srow), ed, row0 in zip(summary.iterrows(), edited_details, rows):
                    if not srow["Enregistrer"] or ed is None:
                        continue
                    h = by_label.get(srow["Lineup"])
                    if h is None:
                        errors.append(t("Choisissez un lineup pour le clash du {d}.").format(d=srow["Date"]))
                    elif h["id"] in chosen:
                        errors.append(t("Le lineup « {l} » est choisi pour deux clashs.").format(l=srow["Lineup"]))
                    elif (ed["Gagnant"] == "").any():
                        errors.append(t("Clash du {d} : gagnant manquant.").format(d=srow["Date"]))
                    elif h.get("results") and not overwrite:
                        errors.append(t("Le lineup « {l} » a déjà des résultats (cochez « Remplacer les résultats existants »).").format(l=srow["Lineup"]))
                    else:
                        chosen.add(h["id"])
                        todo.append((h, ed, row0))
                if errors:
                    for e in errors:
                        st.error(e)
                elif not todo:
                    st.warning(t("Aucun clash coché."))
                else:
                    aliases = data["settings"].setdefault("opponent_aliases", {})
                    for h, ed, row0 in todo:
                        read_name = (row0["opp"] or "").strip()
                        if read_name and _ratio(read_name, h["opponent"]) < MATCH_OK:  # « ZAPE » = « UM » : retenu pour la suite
                            known = aliases.setdefault(read_name.casefold(), [])
                            if h["opponent"] not in known:
                                known.append(h["opponent"])
                        by = dict(zip(ed["Épreuve"], ed["Gagnant"]))
                        total = sum(pts[e] for e, w in by.items() if w == "✅")
                        res = {"clash": "win" if total >= solver.WIN_TARGET else "loss", "points": int(total)}
                        if BACK[by["TB"]]:
                            res["tb"] = BACK[by["TB"]]
                        res["slots"] = {s: BACK[by[s]] for s in solver.SLOT_NAMES if BACK[by[s]]}
                        mvp = {r["Épreuve"]: str(r["MVP"]).strip() for _i, r in ed.iterrows()
                               if r["Épreuve"] != "TB" and str(r["MVP"]).strip()}
                        if mvp:
                            res["mvp"] = mvp
                        h["results"] = res
                    save_data(data)
                    st.session_state.pop("ri_images", None)
                    st.session_state["flash"] = t("{n} clash(s) enregistré(s) ✅").format(n=len(todo))
                    st.rerun()
