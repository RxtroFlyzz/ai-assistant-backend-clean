# NAPKIN : erreurs déjà faites sur Replai

Claude relit ce fichier avant de coder. Une ligne par leçon : ce qui s'est passé → la règle.
On ajoute une ligne quand une erreur pourrait se reproduire. On supprime celles qui ne servent plus.

## Déploiement et environnement
- Le `.env` et les variables Render ne se synchronisent pas entre le PC et le Mac → après un changement de variable, vérifier les trois endroits (PC, Mac, Render).
- La base Render gratuite a expiré au bout de 90 jours et a été supprimée → rester sur la base payante `replai-db` ; jamais de données de client sur une offre gratuite.
- Le code était bien sur GitHub mais Render servait l'ancien dashboard → vérifier la commande de démarrage (`uvicorn chatbot:app`, pas `main:app`) et le dernier commit déployé dans les logs Render avant de chercher ailleurs.
- Render donne parfois `postgres://` → `database.py` le convertit en `postgresql+psycopg2://` ; ne pas retirer ce code.

## Base de données
- Sous Postgres, un `ALTER TABLE` qui échoue annule toute la transaction → une connexion par migration (déjà en place dans `run_migrations`).
- Pas d'Alembic : chaque nouvelle colonne = une ligne dans `MIGRATIONS`, sinon elle n'existe pas en production.

## Modèle IA
- Après le passage à GPT-6 Luna, une détection de langue sur six échouait → garder une marge de tokens sur les petites tâches (langue, oui/non).
- GPT-4.1 mini est retiré le 14/01/2027 → les noms de modèle passent par `REPLAI_CHAT_MODEL` / `REPLAI_UTIL_MODEL`, jamais en dur ailleurs.

## Emails
- L'envoi SMTP ne marchait pas → Resend avec la bibliothèque officielle (pas `urllib`).
