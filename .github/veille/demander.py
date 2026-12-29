"""Sortie 0 s'il y a un match à recalculer (plus de 12 minutes avant le début), 1 sinon. python3 demander.py 27/betclic.json"""
import json, sys
from datetime import datetime, timedelta, timezone
L = [m["match"] for m in json.load(open(sys.argv[1]))["matchs"] if m.get("a_recalculer") and datetime.fromisoformat(m["tipoff_utc"].replace("Z", "+00:00")) > datetime.now(timezone.utc) + timedelta(minutes=12)]
print("à recalculer :", L); sys.exit(0 if L else 1)
