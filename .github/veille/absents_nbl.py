"""Absents NBL (17/12/2026) : liste des blessés de basketball.com.au (« NBL Injury Report »), qui reprend la liste
officielle de la NBL (mise à jour à la main par la ligue, date affichée) et la complète par ses propres informations.

Usage : python3 -I engine/nbl/absents_nbl.py [sortie.json]   (défaut : data/nbl/absents.json)
Statuts : Out, Out for the season, Day-to-Day, Test, Doubtful… ; « Available » = la ligue n'a rien dit (pas un feu vert).
Règle : aucun pari sur un joueur non « Available » ; le moteur retire les « Out ».
Autres sources à recouper (pas encore lues automatiquement) : nbl.com.au (« NBL27: The latest injury updates »),
sites des clubs (rapports de blessures avant chaque match), journalistes (Olgun Uluc / ESPN).
"""
import html
import json
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

URL = "https://www.basketball.com.au/news/nbl-injury-report"
EQUIPES = ["Adelaide 36ers", "Brisbane Bullets", "Cairns Taipans", "Illawarra Hawks", "Melbourne United",
           "New Zealand Breakers", "Perth Wildcats", "South East Melbourne Phoenix", "Sydney Kings",
           "Tasmania JackJumpers"]
STATUTS = ("Out for the season", "Out", "Day-to-Day", "Day-To-Day", "Test", "Doubtful", "Questionable", "Available")


def lire():
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
    brut = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
    t = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " | ", brut)))
    maj = re.search(r"The NBL last updated on ([^;.]+)", t)
    joueurs = []
    # sections « Équipe – N injuries » ; dans chaque section, motifs « Nom | | Statut | | Blessure | | Retour »
    reperes = [(m.start(), m.group(1)) for m in re.finditer(r"(" + "|".join(EQUIPES) + r") [–-] \d+ injur", t)]
    for i, (debut, equipe) in enumerate(reperes):
        fin = reperes[i + 1][0] if i + 1 < len(reperes) else len(t)
        bloc = t[debut:fin]
        motif = r"\| ([A-Z][A-Za-z'’.\- ]{2,40}?) \| \| (" + "|".join(re.escape(s) for s in STATUTS) + r") \|( \| ([^|]{0,40}?) \| \| ([^|]{0,30}?) \|)?"
        for m in re.finditer(motif, bloc):
            nom, statut = m.group(1).strip(), m.group(2)
            if nom in ("Player", "Status") or statut == "Available":
                continue
            joueurs.append({"equipe": equipe, "joueur": nom, "statut": statut,
                            "blessure": (m.group(4) or "").strip(), "retour": (m.group(5) or "").strip()})
    vus, uniques = set(), []
    for j in joueurs:
        if (j["equipe"], j["joueur"]) not in vus:
            vus.add((j["equipe"], j["joueur"]))
            uniques.append(j)
    return {"source": URL, "liste_nbl_maj": maj.group(1).strip() if maj else "",
            "lu_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "absents": uniques}


if __name__ == "__main__":
    sortie = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "data" / "nbl" / "absents.json")
    d = lire()
    sortie.write_text(json.dumps(d, ensure_ascii=False, indent=1))
    print(f"ABSENTS NBL : {len(d['absents'])} joueurs (liste NBL du {d['liste_nbl_maj']}) -> {sortie}")
    for j in d["absents"]:
        print(f"  {j['equipe']:30s} {j['joueur']:28s} {j['statut']:20s} {j['blessure']} {j['retour']}")
