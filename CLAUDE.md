# Replai : carte du projet pour Claude

Lis ce fichier en premier, puis `NAPKIN.md` (les erreurs déjà faites, à ne pas refaire). Il évite de relire tout le dépôt à chaque session.
Mets-le à jour quand tu changes la structure du projet (nouveau fichier, nouvelle route, nouvelle table).

## Le produit
Replai (aireply.fr, prononcé « Replaï ») : un assistant IA en widget pour les petites boutiques françaises.
Il répond aux visiteurs 24 h/24, propose des produits (cartes avec ajout au panier), conseille les tailles,
transmet les demandes de rappel par email et mesure les ventes qu'il a générées.
Fondateur et seul développeur : Gianluca. Il parle français ; commentaires et messages de commit en français.

## Où tourne quoi
| Partie | Dossier | Hébergement |
|---|---|---|
| API FastAPI (le vrai backend) | `chatbot.py` + `models.py` + `database.py` | Render, `api.aireply.fr` |
| Base de données | PostgreSQL `replai-db` (Render, payante) ; SQLite `chatbot.db` en local | Render |
| Widget chargé chez les clients | `static/ai-widget.js` (servi en `/static/ai-widget.js`, sans cache) | Render |
| Dashboard client | `templates/admin.html` (servi en `/admin`) | Render |
| Outil interne (clients, démos) | `templates/superadmin.html` (servi en `/superadmin`) | Render |
| Site vitrine | `replai-landing/` (Next.js 14, Tailwind, framer-motion, FR/EN via `app/context/LangContext.tsx`, textes dans `app/content.ts`) | Vercel, aireply.fr |

**Code mort ou ancien, ne pas modifier :** `main.py` (première version, ancien schéma), `schemas.py`,
`frontend/` et `frontend_old/` (ancien front React), `ai-widget/` et `ai-widget.js` à la racine (anciennes copies du widget),
`landing page/`, `script-interactif.txt`, `Ouvrir_PowerShell_Core_Chatbot.bat`, `desktop.ini`.
Le widget à modifier est **uniquement** `static/ai-widget.js`.

## chatbot.py (≈ 2 700 lignes), par zones
- **1–100** : config (variables d'environnement), CORS ouvert (`*`, normal pour un widget), migrations maison (`MIGRATIONS` : ajouter une ligne `ALTER TABLE` pour chaque nouvelle colonne, il n'y a pas d'Alembic).
- **100–440** : langue du visiteur et traduction, classification oui/non, détection de coordonnées, machine à états de la conversation (`normal → proposed → asking → done`, colonne `conversations.state`), email de demande de rappel (`send_human_email`, via Resend).
- **440–1010** : catalogue boutique. Shopify (`/products.json`) et WooCommerce (Store API) normalisés au même format, cache mémoire + secours en base (`replai_catalogs`), stock, guide des tailles selon la taille du visiteur, cartes produits.
- **1010–1290** : lecture du site du client (page À propos, guide des tailles, pied de page) et détection automatique des couleurs du widget.
- **1290–1590** : routes `/superadmin/*` (créer ou modifier un client, démo en un clic, aperçu catalogue, code pixel, envoi des rapports).
- **1590–1890** : routes `/admin/*` du dashboard client (login, conversations, marquer traité, vue d'ensemble, sujets des questions).
- **1890–2130** : `/demo-request` (formulaire du site), `/track` et `/track-order` (pixel de suivi des ventes), `/teaser` (bulle d'accroche sur la page produit).
- **2130–2400** : stats de valeur, rapport mensuel par email (boucle en tâche de fond au démarrage), purge des données après 12 mois (`RETENTION_DAYS`).
- **2382–2650** : `/contact-human` et **`/chat`**, le cœur : un message visiteur → état → réponse du modèle.
- **2650–fin** : `build_reply_rules` (les consignes données au modèle), montage de `/static`.

## Tables (models.py)
`clients` (token = clé, mot de passe admin, prompt système, `shop_url`, `widget_config` en JSON),
`conversations` (état, traité ou non), `messages`, `replai_events` (clic produit, ajout au panier, commande),
`replai_reports` (rapports déjà envoyés), `replai_catalogs` (dernier catalogue connu).

## Variables d'environnement (Render)
`DATABASE_URL`, `OPENAI_API_KEY`, `REPLAI_CHAT_MODEL` / `REPLAI_UTIL_MODEL` (défaut `gpt-6-luna`),
`RESEND_API_KEY`, `MAIL_FROM`, `MAIL_REPLY_TO`, `SUPERADMIN_PASSWORD`, `PUBLIC_BASE_URL`, `DEMO_PAGE_URL`,
`DEMO_ALERT_EMAIL`, `DEMO_LEADS_TOKEN`, `RETENTION_DAYS`, `REPORTS_AUTO`.
Le `.env` local n'est pas synchronisé entre le PC Windows et le Mac : seul le code passe par GitHub.

## Sécurité
- `SUPERADMIN_PASSWORD` est **obligatoire** : sans elle (ou avec l'ancienne valeur `superadmin123`), le serveur refuse de démarrer. En local, mets-en une dans le `.env`.
- Les routes GET `/superadmin/*` lisent le mot de passe dans l'en-tête `X-Superadmin-Password`, jamais dans l'URL ; les POST le lisent dans le corps JSON.
- Les mots de passe des dashboards clients sont stockés hachés (PBKDF2-SHA256, `hash_password` / `verify_password`). Ne jamais les stocker ni les afficher en clair. Le dashboard envoie le sien dans l'en-tête `X-Admin-Password`.

## Règles de travail
- Gianluca travaille sur un PC Windows (PowerShell) et un MacBook (`outils_mac/installer_mac.sh`). Donne les commandes pour le bon système.
- Avant de modifier `/chat` ou `build_reply_rules`, relis la zone concernée : les réponses du bot sont le produit.
- Tester en local : `uvicorn chatbot:app --reload` (pas `main:app`).
- Le dépôt GitHub est **public** : jamais de clé, mot de passe ou `.env` dans un commit.
- Après une correction, note la leçon dans `NAPKIN.md` si l'erreur pourrait revenir.
- Un message de commit = une phrase en français qui dit ce qui change pour l'utilisateur.
