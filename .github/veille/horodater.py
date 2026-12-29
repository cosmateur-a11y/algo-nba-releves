"""26/12/2026 : l'appli compare lu_utc de 27/betclic.json pour savoir s'il y a du nouveau. Tout programme qui réécrit ce fichier doit passer par ici (la Bundesliga est restée invisible une demi-heure, heure non changée)."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo


def horodater(d):
    n = datetime.now(timezone.utc)
    d["lu_utc"], d["lu_paris"] = n.strftime("%Y-%m-%dT%H:%MZ"), n.astimezone(ZoneInfo("Europe/Paris")).strftime("%d/%m %Hh%M")
    return d
