#!/bin/bash
# Prepare le Mac pour travailler sur Replai. A lancer une seule fois, dans le Terminal :
#   bash ~/ai-assistant-backend-clean/outils_mac/installer_mac.sh
set -e
cd "$(dirname "$0")/.."
export PATH="$HOME/.homebrew/bin:/opt/homebrew/bin:$PATH"

echo "== 1/3 Python (serveur Replai)"
if ! command -v python3 >/dev/null; then
  echo "Python 3 manquant : lance 'brew install python', puis relance ce script."; exit 1
fi
python3 -m venv venv
./venv/bin/pip install -q --upgrade pip
./venv/bin/pip install -q -r requirements.txt
echo "   ok ($(./venv/bin/python --version))"

echo "== 2/3 Site aireply.fr (Next.js)"
if command -v npm >/dev/null; then
  (cd replai-landing && npm install --no-audit --no-fund --silent)
  echo "   ok (node $(node --version))"
else
  echo "   Node manquant : lance 'brew install node', puis relance ce script."
fi

echo "== 3/3 Git"
git config pull.ff only
git fetch -q && git status -sb | head -1
[ -f .env ] || echo "   (Pas de fichier .env : seulement utile pour les tests en local avec la vraie IA.)"

echo
echo "Mac pret. Pour mettre en ligne apres une modification : cd ~/ai-assistant-backend-clean && git push"
