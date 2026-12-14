# Lineup Planner

Exemple local d'une application Streamlit pour gérer des disponibilités,
construire des lineups et analyser des résultats. Le dépôt ne contient aucun
fichier de données réelles, historique de polls, sauvegarde, identifiant Discord
ou secret. Les fichiers de données sont créés localement au premier usage.

## Lancer en local

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
```

Les scripts d'import Discord sont facultatifs. Configurez vos propres variables
d'environnement (`DISCORD_BOT_TOKEN`, `POLL_CHANNEL_ID`, `LINEUP_CHANNEL_ID`,
`DISCORD_THREAD_ID`, `OUR_CLAN_NAME`) localement; ne les ajoutez jamais au dépôt.
L'intégration de bot Discord et les fichiers de déploiement ne sont pas inclus.
L'OCR nécessite Tesseract installé séparément; l'application reste utilisable
sans lui pour les saisies manuelles.
