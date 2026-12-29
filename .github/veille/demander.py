"""Sortie 0 s'il y a un match à recalculer (plus de 12 minutes avant le début), 1 sinon. python3 demander.py 27/betclic.json"""
import json, sys
from datetime import datetime, timedelta, timezone
if sys.argv[1] == "--libre":      # réponse de l'API GitHub sur l'entrée : 0 = on peut relancer un recalcul
    r = (json.load(sys.stdin).get("workflow_runs") or [None])[0]; age = (datetime.now(timezone.utc) - datetime.fromisoformat(r["created_at"].replace("Z", "+00:00"))).total_seconds() if r else 9e9
    libre = not r or r["status"] == "completed" and (r["conclusion"] == "success" or age > 3600); print("" if libre else "recalcul déjà en cours ou en échec récent"); sys.exit(0 if libre else 1)
L = [m["match"] for m in json.load(open(sys.argv[1]))["matchs"] if m.get("a_recalculer") and datetime.fromisoformat(m["tipoff_utc"].replace("Z", "+00:00")) > datetime.now(timezone.utc) + timedelta(minutes=12)]
print("à recalculer :", L); sys.exit(0 if L else 1)
