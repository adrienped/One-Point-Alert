# onepoint-job-alert

Assistant de repérage d'offres d'emploi : recherche les offres Onepoint sur LinkedIn
et envoie les nouvelles sur Telegram, chaque jour via GitHub Actions.

## Configuration
Secrets du dépôt (Settings > Secrets and variables > Actions) :
- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`

## Fonctionnement
- Les mots-clés se modifient dans `KEYWORDS` (`main.py`).
- Les offres déjà envoyées sont gardées dans `seen.json` (créé automatiquement).
