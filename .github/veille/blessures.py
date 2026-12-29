"""Rapport officiel des blessures NBA (PDF publié par la ligue plusieurs fois par jour) — UNE source d'absents parmi
d'autres (ESPN, et d'autres possibles comme RotoWire) ; aucune source n'est privilégiée (consigne du 17/12) :
on retient le statut le plus prudent.

nba_officiel("2026-12-16") -> (heure_du_rapport, {(equipe, "Prénom Nom"): statut}) ; statuts : Out, Doubtful,
Questionable, Probable, Available. Rien trouvé -> ("", {}).
Lecture : pdfplumber (pip install --break-system-packages pdfplumber). Le rapport donne aussi les RETOURS (« Available »).
"""
import re
import urllib.request
from datetime import datetime, timedelta, timezone

URL = "https://ak-static.cms.nba.com/referee/injury/Injury-Report_{jour}_{heure}.pdf"
STATUTS = ("Out", "Doubtful", "Questionable", "Probable", "Available")
EQUIPE = re.compile(r"^(?:.*?\(ET\)\s+\S+@\S+\s+)?\s*([A-Z][A-Za-z0-9.' ]+?(?:76ers|[A-Za-z]+))\s{2,}")
JOUEUR = re.compile(r"([A-Z][A-Za-z.'\- ]+?, [A-Z][A-Za-z.'\- ]+?)\s{2,}(" + "|".join(STATUTS) + r")\b")


def _heures_candidates(jour):
    """Heures de publication possibles du jour (ET), de la plus récente à la plus ancienne."""
    maintenant_et = (datetime.now(timezone.utc) - timedelta(hours=5)).replace(tzinfo=None)
    fin = min(maintenant_et, datetime.strptime(jour, "%Y-%m-%d") + timedelta(hours=23, minutes=45))
    t = fin.replace(minute=fin.minute - fin.minute % 15, second=0, microsecond=0)
    debut = datetime.strptime(jour, "%Y-%m-%d") - timedelta(hours=12)
    while t >= debut:
        yield t
        t -= timedelta(minutes=15)


def nba_officiel(jour, essais=60):
    for n, t in enumerate(_heures_candidates(jour)):
        if n >= essais:
            break
        url = URL.format(jour=t.strftime("%Y-%m-%d"), heure=t.strftime("%I_%M%p"))
        try:
            with urllib.request.urlopen(url, timeout=15) as r:
                data = r.read()
        except Exception:
            continue
        return t.strftime("%d/%m %I:%M %p ET"), lire(data)
    return "", {}


def lire(data):
    """Colonnes repérées par la position x des en-têtes de chaque page (pdfplumber)."""
    import io
    import pdfplumber
    res, equipe, x = {}, "", {}
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            mots = page.extract_words(x_tolerance=1.2)
            x2 = {m["text"]: m["x0"] for m in mots if m["text"] in ("Team", "Player", "Current", "Reason")}
            if len(x2) == 4:
                x = x2      # en-tête présent seulement sur certaines pages : on garde les colonnes précédentes
            if len(x) < 4:
                continue
            lignes = {}
            for m in mots:
                lignes.setdefault(round(m["top"] / 3), []).append(m)
            for cle in sorted(lignes):
                ms = sorted(lignes[cle], key=lambda m: m["x0"])
                eq = " ".join(m["text"] for m in ms if x["Team"] - 3 <= m["x0"] < x["Player"] - 3)
                nom = " ".join(m["text"] for m in ms if x["Player"] - 3 <= m["x0"] < x["Current"] - 3)
                st = " ".join(m["text"] for m in ms if x["Current"] - 3 <= m["x0"] < x["Reason"] - 3)
                if eq and eq != "Team" and not eq.startswith(("Injury", "Page")):
                    equipe = eq
                if "," in nom and st.split(" ")[0] in STATUTS:
                    famille, prenom = [y.strip() for y in nom.split(",", 1)]
                    res[(equipe, f"{prenom} {famille}")] = st.split(" ")[0]
    return res


if __name__ == "__main__":
    import sys
    heure, d = nba_officiel(sys.argv[1])
    print(heure, len(d))
    for (e, n), s in sorted(d.items()):
        print(e, "|", n, "|", s)
