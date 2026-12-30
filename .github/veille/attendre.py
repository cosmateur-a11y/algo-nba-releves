"""30/12/2026 6h31 (SA RÈGLE) : chercher les nouvelles toutes les 5 minutes, de 1 h avant un match jusqu'à son début ; rien le reste du temps. Affiche les secondes à attendre avant le prochain contrôle (0 = maintenant).
python3 attendre.py 27/betclic.json [heure UTC pour un essai, 2026-12-30T07:31]"""
import json, sys
from datetime import datetime, timedelta, timezone
AVANT = timedelta(minutes=60)


def attente(matchs, now):
    T = sorted({datetime.fromisoformat(m["tipoff_utc"].replace("Z", "+00:00")) for m in matchs}); T = [t for t in T if t > now]
    if not T: return 1800      # programme pas encore calculé : relire plus tard
    return max(0, int((T[0] - AVANT - now).total_seconds()))


if __name__ == "__main__":
    now = datetime.fromisoformat(sys.argv[2]).replace(tzinfo=timezone.utc) if len(sys.argv) > 2 else datetime.now(timezone.utc)
    print(attente(json.load(open(sys.argv[1]))["matchs"], now))
