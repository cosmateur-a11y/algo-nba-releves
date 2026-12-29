#!/bin/bash
# Veille en continu (29/12) : le départ programmé de GitHub ne vient pas, donc la tâche contrôle PASSAGES fois, toutes les PAUSE secondes, puis se relance elle-même (CLE_VEILLE).
# Arrêt : créer le fichier .github/veille/STOP dans le dépôt public. bash boucle.sh PAUSE PASSAGES
PAUSE=${1:-600}; N=${2:-5}; API=https://api.github.com/repos/cosmateur-a11y
git config user.name "veille"; git config user.email "veille@users.noreply.github.com"
appel() { curl -sS -H "Authorization: Bearer $CLE" -H "Accept: application/vnd.github+json" "$@"; }
for n in $(seq 1 "$N"); do
  echo "=== passage $n à $(date -u +%H:%M:%S)"
  for i in 1 2 3; do
    git fetch -q origin main && git reset -q --hard origin/main
    python3 .github/veille/json_ok.py . >/dev/null || { git fetch -q --deepen=30 origin main; python3 .github/veille/json_ok.py . --reparer; }
    timeout 240 python3 .github/veille/veille.py . || echo "veille en échec"
    git add 27; git diff --cached --quiet && { echo "rien à publier"; break; }
    m="Veille : effectifs"; [ "$(git diff --cached --name-only)" = "27/veille_etat.json" ] && m="Veille : contrôle, rien de neuf"; git commit -q -m "$m $(date -u +%H:%M)"; git push -q && break
  done
  if python3 .github/veille/demander.py 27/betclic.json; then
    if [ -z "$CLE" ]; then echo "pas de clé CLE_VEILLE : recalcul fait avant le match"
    # déjà en cours, ou en échec depuis moins d'une heure : pas redemandé
    elif appel "$API/algo-nba-app/actions/workflows/recalcul.yml/runs?per_page=1" | python3 .github/veille/demander.py --libre; then
      appel -f -X POST "$API/algo-nba-app/actions/workflows/recalcul.yml/dispatches" -d '{"ref":"main"}' && echo "recalcul demandé"
    fi
  fi
  [ "$n" = "$N" ] || sleep "$PAUSE"
done
[ -f .github/veille/STOP ] && { echo "ARRÊT demandé"; exit 0; }
[ -z "$CLE" ] && { echo "pas de clé : pas de relance"; exit 0; }
sleep "$PAUSE"
appel -f -X POST "$API/algo-nba-releves/actions/workflows/veille.yml/dispatches" -d "{\"ref\":\"main\",\"inputs\":{\"pause\":\"$PAUSE\",\"passages\":\"$N\"}}" && echo "relancée"
