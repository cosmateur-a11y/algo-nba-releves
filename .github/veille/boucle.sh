#!/bin/bash
# Veille (29/12, rythme changé le 30/12 6h31, SA RÈGLE) : un contrôle toutes les 5 minutes, de 1 h avant un match jusqu'à son début (attendre.py) ; en dehors, elle dort. Le départ programmé de GitHub ne vient pas : elle se relance elle-même au bout de 5 h (CLE_VEILLE).
# Arrêt : créer le fichier .github/veille/STOP dans le dépôt public. bash boucle.sh [PAUSE] [DUREE]
PAUSE=${1:-300}; DUREE=${2:-18000}; API=https://api.github.com/repos/cosmateur-a11y
git config user.name "veille"; git config user.email "veille@users.noreply.github.com"
appel() { curl -sS -H "Authorization: Bearer $CLE" -H "Accept: application/vnd.github+json" "$@"; }
while [ $SECONDS -lt "$DUREE" ] && [ ! -f .github/veille/STOP ]; do
  git fetch -q origin main && git reset -q --hard origin/main      # programme du jour à jour, même quand elle dort
  w=$(python3 .github/veille/attendre.py 27/betclic.json || echo 300)
  if [ "$w" -gt 0 ]; then
    [ "$w" -gt 1200 ] && w=1200; echo "$(date -u +%H:%M) pas de match dans l'heure : pause $w s"; sleep "$w"; continue
  fi
  debut=$SECONDS; echo "=== contrôle à $(date -u +%H:%M:%S)"
  for i in 1 2 3; do
    git fetch -q origin main && git reset -q --hard origin/main
    python3 .github/veille/json_ok.py . >/dev/null || { git fetch -q --deepen=30 origin main; python3 .github/veille/json_ok.py . --reparer; }
    timeout 240 python3 .github/veille/veille.py . || echo "veille en échec"
    git add 27; git diff --cached --quiet && { echo "rien à publier"; break; }
    m="Veille : effectifs"; [ "$(git diff --cached --name-only)" = "27/veille_etat.json" ] && m="Veille : contrôle, rien de neuf"; git commit -q -m "$m $(date -u +%H:%M)"; git push -q && break
  done
  if python3 .github/veille/demander.py 27/betclic.json; then
    if [ -z "$CLE" ]; then echo "pas de clé CLE_VEILLE : recalcul fait avant le match"
    # déjà en cours, ou en échec depuis moins de 5 min (31/12, avant : 1 h) : pas redemandé
    elif appel "$API/algo-nba-app/actions/workflows/recalcul.yml/runs?per_page=1" | python3 .github/veille/demander.py --libre; then
      appel -f -X POST "$API/algo-nba-app/actions/workflows/recalcul.yml/dispatches" -d '{"ref":"main"}' && echo "recalcul demandé"
    fi
  fi
  reste=$((PAUSE - SECONDS + debut)); [ $reste -gt 0 ] && sleep $reste
done
[ -f .github/veille/STOP ] && { echo "ARRÊT demandé"; exit 0; }
[ -z "$CLE" ] && { echo "pas de clé : pas de relance"; exit 0; }
appel -f -X POST "$API/algo-nba-releves/actions/workflows/veille.yml/dispatches" -d '{"ref":"main"}' && echo "relancée"
