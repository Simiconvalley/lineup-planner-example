"""Textes de l'interface : français (langue d'origine des chaînes) et anglais."""

LANGS = {"fr": "Français", "en": "English"}


def make_translator(lang):
    """Retourne _(texte, **valeurs) : traduit le texte français si lang == « en », puis remplit les {valeurs}."""
    table = EN if lang == "en" else {}

    def _(text, **kw):
        out = table.get(text, text)
        return out.format(**kw) if kw else out

    return _


EN = {
    # jours, statuts, choix
    "Samedi": "Saturday", "Dimanche": "Sunday", "Les deux": "Both",
    "✅ dispo": "✅ available", "❌ absent": "❌ absent", "❓ inconnu": "❓ unknown", "⚠️ contradiction": "⚠️ conflict",
    "auto": "auto", "dispo": "available", "absent": "absent",
    "Mot de passe": "Password", "Mot de passe incorrect.": "Wrong password.",
    # onglets
    "👤 Joueurs": "👤 Players", "🎮 Comptes": "🎮 Accounts", "🔎 Vue d'ensemble": "🔎 Overview",
    "📅 Disponibilités": "📅 Availability", "📣 Relance poll": "📣 Poll reminder", "🏆 Lineups": "🏆 Lineups",
    "📊 Résultats": "📊 Results", "📜 Historique": "📜 History", "🧹 Nettoyage": "🧹 Cleanup",
    "💾 Sauvegarde": "💾 Backup", "📖 Comment ça marche": "📖 How it works",
    # joueurs
    "Ajoutez une ligne avec le « + » en bas du tableau. Décochez « Sur le Discord » pour les remplaçants hors Discord. Enregistrez les joueurs avant de créer leurs comptes.":
        "Add a row with the \"+\" at the bottom of the table. Untick \"On Discord\" for substitutes who are not on Discord. Save the players before creating their accounts.",
    "Enregistrer les joueurs": "Save players", "Joueurs enregistrés ✅": "Players saved ✅",
    "Nom du joueur": "Player name", "ID Discord": "Discord ID",
    "Sert à relier les votes du poll au joueur (jamais le pseudo).": "Used to link poll votes to the player (never the username).",
    "Régularité (1-5)": "Reliability (1-5)",
    "Fiabilité : présence, ponctualité. Ne mesure pas la force du joueur.": "Dependability: attendance, punctuality. Does not measure how strong the player is.",
    "Niveau du joueur (1-10)": "Player skill (1-10)",
    "Force du joueur lui-même, indépendante de la régularité. 5 = moyen. Un joueur fort mais pas régulier : niveau haut, régularité basse.":
        "Strength of the player himself, independent of reliability. 5 = average. A strong but unreliable player: high skill, low reliability.",
    "Comptes préférés (par ordre)": "Preferred accounts (in order)",
    "Noms de comptes séparés par des virgules, le préféré en premier. Le solveur le fait jouer ces comptes plutôt que d'autres.":
        "Account names separated by commas, favourite first. The solver prefers to give him these accounts.",
    "Maps connues jusqu'à": "Maps known up to",
    "Plus haute difficulté dont le joueur connaît les maps": "Highest difficulty whose maps the player knows",
    "Sur le Discord": "On Discord", "Dans le clan": "In the clan",
    "Inactif (pas de relance)": "Inactive (no reminder)",
    "Dans le clan mais ne répond plus aux polls : il n'est plus relancé par le message de l'onglet Relance poll.":
        "In the clan but no longer answers polls: he is no longer pinged by the Poll reminder message.",
    "Notes": "Notes",
    # comptes
    "Un compte = une ligne. Alias séparés par des virgules (ex : « misa, ❀misa✿ »). Rang général de 1 à 10. Les 4 colonnes « Rang … » sont optionnelles : si elles sont remplies, elles remplacent le rang général pour cette difficulté. Décochez « Dans le clan » pour les comptes partis : ils restent connus pour lire l'historique.":
        "One account per row. Aliases separated by commas (e.g. \"misa, ❀misa✿\"). General rank from 1 to 10. The 4 \"Rank …\" columns are optional: when filled, they replace the general rank for that difficulty. Untick \"In the clan\" for accounts that left: they stay known so the history can be read.",
    "Enregistrer les comptes": "Save accounts", "Comptes enregistrés ✅": "Accounts saved ✅",
    "Nom du compte": "Account name", "Alias": "Aliases", "Propriétaire": "Owner",
    "Autres joueurs ayant accès": "Other players with access", "Noms de joueurs séparés par des virgules": "Player names separated by commas",
    "Rang général (1-10)": "General rank (1-10)", "Difficulté max du compte": "Account max difficulty",
    "Plus haute difficulté que la puissance du compte permet de jouer": "Highest difficulty the account's power allows it to play",
    "Rang {d}": "Rank {d}", "Optionnel": "Optional",
    # vue d'ensemble
    "Comptes utilisables par joueur": "Usable accounts per player",
    "Rang effectif de chaque compte par difficulté": "Effective rank of each account per difficulty",
    "« – » = le compte ne peut pas jouer cette difficulté.": "\"–\" = the account cannot play this difficulty.",
    "Qui peut jouer chaque difficulté ?": "Who can play each difficulty?",
    "Un compte est jouable s'il a un rang pour cette difficulté ET si un joueur actif ayant accès connaît les maps de cette difficulté (« Maps connues jusqu'à »).":
        "An account is playable if it has a rank for this difficulty AND an active player with access knows the maps of this difficulty (\"Maps known up to\").",
    "⚠️ aucun": "⚠️ none", "Points à vérifier": "Things to check",
    "Comptes actifs sans propriétaire : {names}": "Active accounts without an owner: {names}",
    "Aucun problème détecté.": "No problem found.", "Comptes actifs": "Active accounts",
    # disponibilités
    "{date} · {n} votants": "{date} · {n} voters", "Poll": "Poll",
    "Aucun poll enregistré : récupérez-le avec le bouton, ou saisissez tout à la main.": "No poll saved: fetch it with the button, or enter everything by hand.",
    "Récupérer le dernier poll depuis Discord": "Fetch the latest poll from Discord",
    "Résultat de fetch_poll.py": "Output of fetch_poll.py",
    "Les votes sont reliés aux joueurs par leur ID Discord, jamais par le pseudo. « ❓ » et « ⚠️ » comptent comme non disponibles tant que vous ne tranchez pas dans les colonnes Samedi / Dimanche : « dispo » ou « absent » l'emporte sur le poll. Joueurs hors Discord (« Sur le Discord » décoché) : mettez « dispo » quand ils sont là. Ils ne sont placés que sur des Vanguards.":
        "Votes are linked to players by their Discord ID, never by username. \"❓\" and \"⚠️\" count as unavailable until you decide in the Saturday / Sunday columns: \"available\" or \"absent\" overrides the poll. Players not on Discord (\"On Discord\" unticked): set \"available\" when they are there. They are only placed on Vanguards.",
    "Joueur": "Player", "Votes": "Votes", "Samedi (poll)": "Saturday (poll)", "Dimanche (poll)": "Sunday (poll)",
    "Samedi (choix)": "Saturday (choice)", "Dimanche (choix)": "Sunday (choice)",
    "Enregistrer les disponibilités": "Save availability", "Disponibilités enregistrées ✅": "Availability saved ✅",
    "Votants dont l'ID Discord ne correspond à aucun joueur : ajoutez-les dans l'onglet Joueurs avec cet ID (colonne « ID Discord »).":
        "Voters whose Discord ID matches no player: add them in the Players tab with this ID (\"Discord ID\" column).",
    "Résumé": "Summary", "{day} : joueurs disponibles": "{day}: available players",
    "❓/⚠️ à vérifier ({n}) : {names}": "❓/⚠️ to check ({n}): {names}",
    # relance
    "Message à coller dans Discord pour relancer ceux qui n'ont pas voté au poll choisi dans l'onglet Disponibilités. Sont relancés : les joueurs « Dans le clan », non inactifs, « Sur le Discord » et avec un ID Discord.":
        "Message to paste into Discord to remind those who have not voted in the poll chosen in the Availability tab. Pinged: players who are \"In the clan\", not inactive, \"On Discord\" and with a Discord ID.",
    "Texte du message": "Message text",
    "Aucun poll enregistré : récupérez-le dans l'onglet Disponibilités.": "No poll saved: fetch it in the Availability tab.",
    "Tout le monde a voté.": "Everybody has voted.",
    "**{n}** joueur(s) n'ont pas voté : {names}": "**{n}** player(s) have not voted: {names}",
    "Message {i} sur {n}": "Message {i} of {n}",
    "Joueurs peut-être inactifs": "Possibly inactive players",
    "Récupérer les {n} derniers polls depuis Discord": "Fetch the last {n} polls from Discord",
    "Il faut {n} polls enregistrés pour proposer des joueurs inactifs ({have} pour l'instant). Utilisez le bouton pour les récupérer.":
        "{n} saved polls are needed to suggest inactive players ({have} so far). Use the button to fetch them.",
    "Tous les joueurs relançables ont voté au moins une fois sur les {n} derniers polls.": "All pingable players voted at least once in the last {n} polls.",
    "Aucun vote sur les {n} derniers polls enregistrés :": "No vote in the last {n} saved polls:",
    "Marquer comme inactifs": "Mark as inactive", "{n} joueur(s) marqué(s) inactifs ✅": "{n} player(s) marked inactive ✅",
    # lineups
    "Pour chaque jour, deux lineups : « TB gagné » (il reste 14 points à trouver) et « TB perdu » (20 points à trouver sur les autres épreuves). Les disponibilités viennent de l'onglet Disponibilités.":
        "For each day, two lineups: \"TB won\" (14 points left to find) and \"TB lost\" (20 points to find on the other events). Availability comes from the Availability tab.",
    "Adversaire": "Opponent", "Team Battle": "Team Battle",
    "Ligne d'en-tête (optionnelle)": "Header line (optional)",
    "**Absences ponctuelles** (un joueur absent d'un type d'épreuve ne peut pas y jouer du tout)":
        "**One-off absences** (a player absent from an event type cannot play in it at all)",
    "Jour": "Day", "Jour ": "Day ", "Types d'épreuves interdits": "Forbidden event types", "Ajouter": "Add", "Supprimer": "Delete",
    "**Tests : imposer ou exclure un compte** (pour essayer une autre idée, par exemple un autre Final)":
        "**Tests: force or exclude an account** (to try another idea, e.g. another Final)",
    "Compte": "Account", "Épreuve": "Event", "Exclure ce compte": "Exclude this account",
    "• {account} imposé en {slot} ({day})": "• {account} forced in {slot} ({day})", "• {account} exclu ({day})": "• {account} excluded ({day})",
    "Réglages du solveur": "Solver settings",
    "Force moyenne de l'adversaire (échelle des rangs)": "Average opponent strength (rank scale)",
    "Plus c'est haut, plus l'adversaire est fort. 6 = adversaire moyen (50/50 contre un compte de rang 6).":
        "The higher, the stronger the opponent. 6 = average opponent (50/50 against a rank 6 account).",
    "Pénalité par épreuve supplémentaire d'un joueur": "Penalty per extra event for a player",
    "Un joueur ne joue une 2e épreuve que si cela augmente la chance de victoire d'au moins ce nombre de points de %.":
        "A player only plays a 2nd event if it raises the win chance by at least this many percentage points.",
    "Faire jouer tous les présents (pénalité)": "Make every present player play (penalty)",
    "Pénalité pour chaque joueur disponible (sur le Discord) qui ne joue aucune épreuve. 0 = pas d'obligation. Plus c'est haut, plus tout le monde est placé, même au prix de la chance de victoire.":
        "Penalty for each available player (on Discord) who plays no event. 0 = no obligation. The higher, the more everyone is placed, even at the cost of win chance.",
    "Poids des préférences d'alt": "Weight of alt preferences",
    "Un joueur est placé sur ses comptes préférés (colonne « Comptes préférés » de l'onglet Joueurs, puis ordre d'accès aux comptes). 0 = ignorer.":
        "A player is placed on his preferred accounts (\"Preferred accounts\" column of the Players tab, then the order of access to accounts). 0 = ignore.",
    "Poids de l'historique": "Weight of the history",
    "0 = ignorer l'historique. Plus c'est haut, plus le solveur reproduit les habitudes passées (un compte placé souvent en Ace reste en Ace). Les lineups récents comptent plus.":
        "0 = ignore the history. The higher, the more the solver repeats past habits (an account often placed in Ace stays in Ace). Recent lineups count more.",
    "Options d'export": "Export options",
    "Ajouter à la fin du lineup la liste des joueurs qui jouent plusieurs épreuves": "Append at the end of the lineup the list of players who play several events",
    "Noms dans cette liste": "Names in this list",
    "Mention Discord (<@id>)": "Discord mention (<@id>)", "Nom simple (@Nom)": "Plain name (@Name)",
    "Inclure aussi les joueurs qui ne jouent qu'une épreuve": "Also include players who play only one event",
    "Générer les lineups": "Generate lineups", "Calcul en cours (quelques secondes)…": "Computing (a few seconds)…",
    "Régénérez les lineups après toute modification des disponibilités, des absences ou des réglages.":
        "Regenerate the lineups after any change to availability, absences or settings.",
    "Aucun joueur disponible ce jour-là.": "No player available that day.",
    "TB gagné (14 points à trouver)": "TB won (14 points to find)", "TB perdu (20 points à trouver)": "TB lost (20 points to find)",
    "Chance d'atteindre 20 pts": "Chance of reaching 20 pts", "Points attendus (hors TB)": "Expected points (excl. TB)",
    "Épreuves en plus d'un joueur": "Extra events for a player",
    "Joueurs qui jouent plusieurs épreuves (à coller après le lineup) :": "Players who play several events (to paste after the lineup):",
    "Comptes": "Accounts", "Joueurs": "Players", "Victoire": "Win chance",
    "fill (à compléter à la main) : {slots}": "fill (to complete by hand): {slots}",
    "Présents qui ne jouent pas : {names}": "Present players who do not play: {names}",
    "Placement imposé impossible (compte indisponible, sans pilote ou exclu) : {items}": "Forced placement impossible (account unavailable, no pilot, or excluded): {items}",
    # résultats
    "Notez, si vous le souhaitez, le résultat de chaque clash : tout est facultatif. Les lineups sont classés du plus récent au plus ancien. Cliquez sur « Enregistrer les résultats » : ils sont écrits dans data.json et ne se perdent pas quand vous fermez l'app.":
        "Record the result of each clash if you wish: everything is optional. Lineups are sorted from newest to oldest. Click \"Save results\": they are written to data.json and are not lost when you close the app.",
    "Aucun lineup dans l'historique. Importez-les depuis l'onglet Historique (bouton d'import).": "No lineup in the history. Import them from the History tab (import button).",
    "Lit le channel LINEUP_CHANNEL_ID du fichier .env. Sans doublon : les lineups déjà importés sont relus et mis à jour.":
        "Reads the LINEUP_CHANNEL_ID channel from the .env file. No duplicates: lineups already imported are re-read and updated.",
    "Importer les anciens lineups depuis Discord": "Import old lineups from Discord",
    "Voir des lineups non reconnus (texte brut)": "Show unrecognised lineups (raw text)",
    "Résultat de fetch_lineups.py": "Output of fetch_lineups.py",
    "Seulement les lineups sans résultat": "Only lineups without a result",
    "Date": "Date", "Clash": "Clash", "Résultat TB": "TB result", "Points": "Points",
    "✅ victoire (20 points ou plus), ❌ défaite": "✅ win (20 points or more), ❌ loss",
    "Enregistrer les résultats": "Save results", "Résultats enregistrés ✅ ({n} lineup(s) modifié(s))": "Results saved ✅ ({n} lineup(s) changed)",
    "Bilan": "Summary", "Clashs gagnés": "Clashes won", "Victoires": "Wins", "Notés": "Recorded", "Taux": "Rate",
    "Ces résultats ne sont pas encore utilisés par le solveur : ils servent de mémoire et de bilan.": "These results are not used by the solver yet: they serve as memory and summary.",
    "Aucun résultat noté pour l'instant.": "No result recorded yet.",
    # historique
    "Utilisation des comptes ({n} lineups)": "Account usage ({n} lineups)",
    "Nombre de placements par type d'épreuve. « fill » n'est pas compté.": "Number of placements per event type. \"fill\" is not counted.",
    "Total": "Total",
    "Noms de l'historique absents des comptes et alias : {names}": "Names in the history missing from accounts and aliases: {names}",
    "Ignorer ces noms (les traiter comme fill)": "Ignore these names (treat them as fill)", "Ignorer (fill)": "Ignore (fill)",
    "{n} nom(s) ignoré(s) ✅": "{n} name(s) ignored ✅",
    "Mots ignorés (traités comme fill)": "Ignored words (treated as fill)",
    "Ces mots, quand ils remplacent un nom dans un lineup, veulent dire « fill » : les mots d'origine, plus ceux que vous ajoutez ci-dessous (un par ligne, ex : ---?---). Les tirets, étoiles et crochets autour sont ignorés.":
        "These words, when they replace a name in a lineup, mean \"fill\": the built-in words, plus those you add below (one per line, e.g. ---?---). Dashes, stars and brackets around them are ignored.",
    "Mots ajoutés": "Added words", "Enregistrer les mots ignorés": "Save ignored words", "Mots ignorés enregistrés ✅": "Ignored words saved ✅",
    "Cohérence avec vos comptes": "Consistency with your accounts",
    "Compare la plus haute difficulté où chaque compte actif a été placé dans l'historique avec ce que l'app lui permet de jouer.":
        "Compares the highest difficulty at which each active account was placed in the history with what the app lets it play.",
    "Comptes placés dans l'historique plus haut que ce que l'app leur permet :": "Accounts placed in the history higher than what the app allows:",
    "Historique : placé jusqu'en": "History: placed up to", "App : peut jouer jusqu'en": "App: can play up to",
    "Aucun écart : tous les comptes actifs de l'historique sont autorisés à leur niveau d'alors.": "No gap: all active accounts in the history are allowed at the level they played.",
    "Comptes actifs jamais vus dans l'historique : {names}": "Active accounts never seen in the history: {names}",
    "Joueurs notés comme pilotes d'un compte dans l'historique, mais absents de ses accès :": "Players noted as pilots of an account in the history but missing from its access list:",
    "Joueur noté dans l'historique": "Player noted in history", "Fois": "Times",
    "Lineups": "Lineups", "Afficher les {n} lineups (15 plus récents par défaut)": "Show all {n} lineups (15 most recent by default)",
    # nettoyage / sauvegarde
    "Supprime ce qui ne sert plus pour garder l'app légère : anciens polls enregistrés, semaines de ces polls, et réglages qui citent des joueurs ou comptes supprimés. Les joueurs, comptes, lineups et résultats ne sont jamais touchés.":
        "Removes what is no longer needed to keep the app light: old saved polls, the weeks of those polls, and settings that mention deleted players or accounts. Players, accounts, lineups and results are never touched.",
    "Nombre de polls à garder": "Number of polls to keep", "Anciens polls à supprimer": "Old polls to delete",
    "Semaines à supprimer": "Weeks to delete", "Réglages orphelins": "Orphan settings",
    "Nettoyer maintenant": "Clean now", "Nettoyage terminé ✅": "Cleanup done ✅",
    "Nettoyer automatiquement au lancement de l'app": "Clean automatically when the app starts",
    "Télécharger data.json": "Download data.json", "Restaurer depuis un data.json": "Restore from a data.json",
    "Remplacer mes données par ce fichier": "Replace my data with this file", "Données restaurées ✅": "Data restored ✅",
    "Fichier invalide : il faut les clés « players » et « accounts ».": "Invalid file: the \"players\" and \"accounts\" keys are required.",
    # colonnes des tableaux (clés françaises)
    "Niveau": "Skill", "Maps jusqu'à": "Maps up to", "Nb comptes": "Accounts", "Comptes (rang)": "Accounts (rank)",
    "Rang": "Rank", "Pilotes possibles": "Possible pilots", "Pseudo": "Username",
    # messages de validation (core.validate)
    "Joueur en double (majuscules ignorées) : {names}": "Duplicate player (case ignored): {names}",
    "ID Discord {id} utilisé par plusieurs joueurs : {who}": "Discord ID {id} used by several players: {who}",
    "Joueur « {player} » : compte préféré inconnu « {account} »": "Player \"{player}\": unknown preferred account \"{account}\"",
    "Le nom « {label} » est utilisé par « {a} » et « {b} »": "The name \"{label}\" is used by \"{a}\" and \"{b}\"",
    "Compte « {account} » : propriétaire inconnu « {owner} »": "Account \"{account}\": unknown owner \"{owner}\"",
    "Compte « {account} » : joueur inconnu « {player} » dans les accès": "Account \"{account}\": unknown player \"{player}\" in the access list",
}

HOWTO = {
    "fr": r"""
## 1. En bref

L'app prépare les lineups du Clan Clash en 4 étapes : **données** (joueurs et comptes) → **disponibilités** (poll Discord) → **calcul** (onglet Lineups) → **export** (texte à coller dans Discord). Les résultats et l'historique servent de mémoire.

**Routine de chaque semaine** : onglet *Disponibilités* → récupérer le poll → trancher les ❓/⚠️ → onglet *Lineups* → adversaire et Team Battle → absences éventuelles → *Générer* → copier le lineup.

## 2. Les données

- **Joueur** : une personne, avec son **ID Discord** (c'est lui qui relie les votes du poll, jamais le pseudo), son **niveau de maps** (plus haute difficulté dont il connaît les maps), sa **régularité** (1-5, fiabilité), son **niveau** (1-10, force), ses **comptes préférés** et les cases *Dans le clan*, *Sur le Discord*, *Inactif*.
- **Compte** : un compte de jeu, avec un **propriétaire**, d'autres joueurs **ayant accès**, un **rang général** (1-10), une **difficulté max** et des **rangs par difficulté** facultatifs. Un compte peut avoir des **alias** (ancien pseudo, abréviation) pour que les anciens lineups soient bien lus.
- **Rang effectif** d'un compte pour une difficulté : le rang de cette difficulté s'il est rempli (même au-dessus de la difficulté max), sinon le rang général si la difficulté est inférieure ou égale à la difficulté max, sinon le compte ne peut pas la jouer.
- Les noms (joueurs, comptes, alias) ne tiennent pas compte des majuscules ni d'un point final : « DreD » = « DreD. ».
- *Dans le clan* décoché : la personne ou le compte n'est jamais placé. *Sur le Discord* décoché (remplaçant) : placé seulement sur des Vanguards, et seulement si vous le mettez « dispo ». *Inactif* : seulement plus relancé par le message de relance.

## 3. Le poll et les disponibilités

Réactions du poll : **A** = présent samedi, **B** = présent dimanche, **C** = pas là samedi, **D** = pas là dimanche, **E** = pas là du tout.

- Samedi : A seul → ✅ ; C ou E → ❌ ; A avec C ou E → ⚠️ contradiction ; aucun vote qui concerne le samedi → ❓.
- Dimanche : même règle avec B (présent) et D ou E (absent).
- ❓ et ⚠️ comptent comme **non disponible** tant que vous ne tranchez pas : dans le tableau, « dispo » ou « absent » l'emporte sur le poll.
- Les choix manuels sont enregistrés par poll (fichier `week.json`).

## 4. Les règles du clash

Barème : Team Battle 6 points, Vanguard 2 points chacun (×5), Lieutenant 3 (×2), General 4, Ace 3 (×2), Final 7. Total 39. Pour gagner il faut **20 points**. Si le Team Battle est gagné, il reste **14 points** à trouver sur les autres épreuves ; s'il est perdu, **20**. L'app sort un lineup pour chaque cas.

Règles strictes que le solveur ne casse jamais :
1. Un compte joue **une seule épreuve** par clash (hors Team Battle).
2. Un joueur ne joue **qu'un seul compte par type d'épreuve** (tous les Vanguards ensemble, tous les Lieutenants ensemble, etc.). Il peut jouer d'autres types : par exemple un Vanguard, un Lieutenant et le Final.
3. Le compte doit pouvoir jouer la difficulté (rang effectif), et son pilote doit être dans le clan, disponible, avec un niveau de maps suffisant et sans absence déclarée pour ce type d'épreuve.
4. Une équipe de 3 est **complète (3 comptes) ou vide** (`fill`) : jamais 1 ou 2 comptes.
5. Les joueurs hors Discord ne sont placés que sur des Vanguards.

## 5. Comment le solveur calcule

Pour chaque jour, il cherche le lineup qui **maximise un score**. Voici chaque étape.

**a. Force d'un compte pour une épreuve** = rang effectif + 0,2 × (régularité du pilote − 3) + 0,3 × (niveau du pilote − 5). Pour une équipe de 3, c'est la moyenne des 3 forces.

**b. Chance de gagner une épreuve** = 1 / (1 + e^(−(force − force de l'adversaire) / 1,5)). Avec l'adversaire moyen à 6 : une force de 6 donne 50 %, de 8 environ 79 %, de 3 environ 12 %. Une épreuve vide (`fill`) compte pour 0 : on ne compte pas sur les remplaçants. La force de l'adversaire se règle dans *Réglages du solveur*.

**c. Chance d'atteindre le but** : les 11 épreuves sont supposées indépendantes ; l'app calcule exactement la probabilité que le total de points soit au moins 14 (TB gagné) ou 20 (TB perdu).

**d. Score optimisé** = 100 × chance d'atteindre le but + 0,5 × points attendus − pénalité × (épreuves en plus pour un joueur) − pénalité × (joueurs présents qui ne jouent pas) + poids de l'historique × bonus d'habitude + bonus de préférence d'alt − 1000 × (placement imposé non respecté). Les pénalités et poids sont dans *Réglages du solveur* (défauts : 2, 15, 2 et 3).

**e. Historique** : pour chaque compte, l'app regarde la part de ses placements passés dans chaque type d'épreuve (lissée), les lineups récents comptant plus (un lineup perd la moitié de son poids tous les 120 jours). Un compte souvent placé en Ace reçoit un petit bonus en Ace.

**f. Préférences d'alt** : un compte reçoit un bonus s'il est joué par un joueur qui le met dans ses *Comptes préférés* (le premier plus que le deuxième, etc.), et un petit bonus selon l'ordre d'accès au compte (propriétaire d'abord, puis les autres dans l'ordre).

**g. Recherche** : le nombre de lineups possibles est énorme, donc le solveur utilise un **recuit simulé** : il part d'un lineup glouton puis tente 20 000 petites modifications (remplacer un compte, changer de pilote, échanger deux placements, vider ou remplir une épreuve), 4 fois depuis des départs différents. Il garde les meilleures. Le résultat est reproductible : mêmes données, mêmes réglages, même lineup.

**h. Limites** : ce sont des estimations. Le modèle ne connaît pas les cartes, les effets de maps, ni les stratégies de l'adversaire, et suppose les épreuves indépendantes. Les résultats que vous notez ne sont pas encore utilisés par le solveur.

## 6. Les lineups générés

- Le texte suit le format du clan. Une épreuve vide s'écrit `fill`.
- Sous le lineup, la liste des joueurs qui jouent plusieurs épreuves (`@joueur : Vg1 (Compte), Lt1 (Compte)`) se copie directement ; vous pouvez l'ajouter à la fin du lineup dans *Options d'export*, avec une mention Discord ou un simple nom.
- *Absences ponctuelles* : par type d'épreuve (Vanguard, Lieutenant, General, Ace, Final). Un joueur absent d'un type n'y joue pas du tout.
- *Imposer ou exclure un compte* sert à tester une autre idée.

## 7. Historique, import et résultats

- Le bouton « Importer les anciens lineups » (onglet Historique) ou `fetch_lineups.py` lit les anciens lineups du channel Discord et les range dans l'historique. `fill`, `filler`, `sac`, `---FLEX---`, `?`… veulent tous dire « fill » ; vous pouvez ajouter d'autres mots dans *Historique → Mots ignorés*.
- Les noms inconnus de l'historique se règlent en ajoutant un compte ou un alias, ou en les ignorant.
- Onglet *Résultats* : notez facultativement la victoire ou défaite du clash, du Team Battle et de chaque épreuve, du plus récent au plus ancien. C'est enregistré dans `data.json`.

## 8. Relance du poll et nettoyage

- *Relance poll* génère un message `<@id> <@id> … please don't forget to vote on the poll` pour ceux qui n'ont pas voté (dans le clan, non inactifs, sur le Discord). Le bouton « Récupérer les 5 derniers polls » permet de repérer les joueurs sans aucun vote sur 5 polls, à marquer inactifs.
- *Nettoyage* supprime les polls anciens (au-delà du nombre gardé), leurs semaines et les réglages qui citent des joueurs ou comptes supprimés. Il peut se faire automatiquement au lancement.

## 9. Les fichiers

`data.json` (joueurs, comptes, historique, résultats, réglages), `week.json` (choix de la semaine), `poll.json` et dossier `polls/` (polls récupérés), `.env` (token du bot et IDs de channels : à ne jamais partager).

## 10. Rendre l'app utilisable par tout le monde

- **Chacun chez soi** (le plus simple) : donnez le dossier du projet (sans `.env`) ; sous Windows, `start.bat` crée l'environnement et lance l'app. Partagez `data.json` par un dossier commun (Drive, Dropbox) ou en le téléchargeant dans l'onglet *Sauvegarde*.
- **Un seul exemplaire pour tous** : lancez l'app sur un PC toujours allumé ou un petit serveur (avec le `Dockerfile` fourni), mettez `APP_PASSWORD=...` dans le `.env` pour demander un mot de passe, et laissez les officiers s'y connecter par navigateur. Un seul `.env` (donc un seul token) existe alors, sur le serveur.
- À éviter : un hébergement gratuit où les fichiers disparaissent au redémarrage, ou un accès sans mot de passe depuis Internet.
""",
    "en": r"""
## 1. In short

The app prepares the Clan Clash lineups in 4 steps: **data** (players and accounts) → **availability** (Discord poll) → **calculation** (Lineups tab) → **export** (text to paste into Discord). Results and history serve as memory.

**Weekly routine**: *Availability* tab → fetch the poll → settle the ❓/⚠️ → *Lineups* tab → opponent and Team Battle → any absences → *Generate* → copy the lineup.

## 2. The data

- **Player**: a person, with his **Discord ID** (this is what links poll votes, never the username), his **map level** (highest difficulty whose maps he knows), his **reliability** (1-5), his **skill** (1-10, strength), his **preferred accounts**, and the *In the clan*, *On Discord* and *Inactive* boxes.
- **Account**: a game account, with an **owner**, other players **with access**, a **general rank** (1-10), a **max difficulty** and optional **ranks per difficulty**. An account can have **aliases** (old name, short name) so that old lineups are read correctly.
- **Effective rank** of an account for a difficulty: the rank of that difficulty if filled (even above the max difficulty), otherwise the general rank if the difficulty is lower than or equal to the max difficulty, otherwise the account cannot play it.
- Names (players, accounts, aliases) ignore capitals and a trailing dot: "DreD" = "DreD.".
- *In the clan* unticked: the person or account is never placed. *On Discord* unticked (substitute): placed only on Vanguards, and only if you set him "available". *Inactive*: only no longer pinged by the reminder message.

## 3. The poll and availability

Poll reactions: **A** = present Saturday, **B** = present Sunday, **C** = not Saturday, **D** = not Sunday, **E** = not at all.

- Saturday: A alone → ✅; C or E → ❌; A with C or E → ⚠️ conflict; no vote about Saturday → ❓.
- Sunday: same rule with B (present) and D or E (absent).
- ❓ and ⚠️ count as **unavailable** until you decide: in the table, "available" or "absent" overrides the poll.
- Manual choices are saved per poll (file `week.json`).

## 4. The clash rules

Scoring: Team Battle 6 points, Vanguard 2 points each (×5), Lieutenant 3 (×2), General 4, Ace 3 (×2), Final 7. Total 39. You need **20 points** to win. If the Team Battle is won, **14 points** are left to find on the other events; if it is lost, **20**. The app outputs a lineup for each case.

Hard rules the solver never breaks:
1. An account plays **one event only** per clash (Team Battle excluded).
2. A player plays **only one account per event type** (all Vanguards together, all Lieutenants together, etc.). He may play other types: for example one Vanguard, one Lieutenant and the Final.
3. The account must be able to play the difficulty (effective rank), and its pilot must be in the clan, available, with a high enough map level and no declared absence for that event type.
4. A team of 3 is **complete (3 accounts) or empty** (`fill`): never 1 or 2 accounts.
5. Players not on Discord are only placed on Vanguards.

## 5. How the solver calculates

For each day it looks for the lineup that **maximises a score**. Step by step:

**a. Strength of an account for an event** = effective rank + 0.2 × (pilot reliability − 3) + 0.3 × (pilot skill − 5). For a team of 3, it is the average of the 3 strengths.

**b. Chance to win an event** = 1 / (1 + e^(−(strength − opponent strength) / 1.5)). With an average opponent at 6: a strength of 6 gives 50%, 8 about 79%, 3 about 12%. An empty event (`fill`) counts as 0: substitutes are not counted on. The opponent strength is set in *Solver settings*.

**c. Chance of reaching the goal**: the 11 events are assumed independent; the app computes exactly the probability that the point total is at least 14 (TB won) or 20 (TB lost).

**d. Optimised score** = 100 × chance of reaching the goal + 0.5 × expected points − penalty × (extra events for a player) − penalty × (present players who do not play) + history weight × habit bonus + alt preference bonus − 1000 × (forced placement not respected). Penalties and weights are in *Solver settings* (defaults: 2, 15, 2 and 3).

**e. History**: for each account, the app looks at the share of its past placements in each event type (smoothed), recent lineups counting more (a lineup loses half its weight every 120 days). An account often placed in Ace gets a small bonus in Ace.

**f. Alt preferences**: an account gets a bonus if it is played by a player who lists it in his *Preferred accounts* (the first more than the second, etc.), plus a small bonus depending on the access order of the account (owner first, then the others in order).

**g. Search**: the number of possible lineups is huge, so the solver uses **simulated annealing**: it starts from a greedy lineup, then tries 20,000 small changes (replace an account, change pilot, swap two placements, empty or fill an event), 4 times from different starts. It keeps the best. The result is reproducible: same data, same settings, same lineup.

**h. Limits**: these are estimates. The model does not know the cards, map effects or the opponent's strategies, and assumes independent events. The results you record are not used by the solver yet.

## 6. The generated lineups

- The text follows the clan's format. An empty event is written `fill`.
- Under the lineup, the list of players who play several events (`@player : Vg1 (Account), Lt1 (Account)`) can be copied directly; you can append it to the lineup in *Export options*, with a Discord mention or a plain name.
- *One-off absences*: per event type (Vanguard, Lieutenant, General, Ace, Final). A player absent from a type does not play in it at all.
- *Force or exclude an account* lets you test another idea.

## 7. History, import and results

- The "Import old lineups" button (History tab) or `fetch_lineups.py` reads the old lineups from the Discord channel and stores them in the history. `fill`, `filler`, `sac`, `---FLEX---`, `?`… all mean "fill"; you can add other words in *History → Ignored words*.
- Unknown names in the history are fixed by adding an account or an alias, or by ignoring them.
- *Results* tab: optionally record the win or loss of the clash, the Team Battle and each event, from newest to oldest. It is saved in `data.json`.

## 8. Poll reminder and cleanup

- *Poll reminder* generates a message `<@id> <@id> … please don't forget to vote on the poll` for those who have not voted (in the clan, not inactive, on Discord). The "Fetch the last 5 polls" button lets you spot players with no vote in 5 polls, to mark inactive.
- *Cleanup* deletes old polls (beyond the number kept), their weeks and settings that mention deleted players or accounts. It can run automatically at start-up.

## 9. The files

`data.json` (players, accounts, history, results, settings), `week.json` (the week's choices), `poll.json` and the `polls/` folder (fetched polls), `.env` (bot token and channel IDs: never share it).

## 10. Making the app usable by everyone

- **Everyone on his own computer** (simplest): give out the project folder (without `.env`); on Windows, `start.bat` creates the environment and starts the app. Share `data.json` through a common folder (Drive, Dropbox) or by downloading it from the *Backup* tab.
- **One copy for everybody**: run the app on an always-on PC or a small server (with the provided `Dockerfile`), put `APP_PASSWORD=...` in `.env` to ask for a password, and let the officers connect with a browser. There is then a single `.env` (so a single token), on the server.
- Avoid: free hosting where files disappear at restart, or access from the Internet without a password.
""",
}
