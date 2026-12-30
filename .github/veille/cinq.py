"""CINQ DE DÉPART LUS PAR LA VEILLE (30/12/2026 11h56, SA DÉCISION : plus de réveils 20 min avant, la veille suffit). Remplace la lecture faite par les réveils T-20.
relever() (veille.py, dépôt public) : NBA = RotoWire « Confirmed » seulement ; ailleurs = composition 365Scores. Écrit 27/cinq_etat.json {« LIGUE|heure|équipe » : {cinq, fait}}.
NBA, cinq égal à celui déjà prévu : pastille « confirmé » posée tout de suite, pas de recalcul. Sinon, et toujours hors NBA : recalcul demandé (demander.py, entre 26 et 5 min avant), fait par recalculer.py qui appelle preparer() puis fini()."""
import html, json, re, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
ICI = Path(__file__).resolve().parent; sys.path[:0] = [str(ICI), str(ICI.parent)]
import effectifs_espn as espn
heure = lambda t: datetime.fromisoformat(t.replace("Z", "+00:00")); lit = lambda f, v: json.loads(f.read_text()) if f.exists() else v
ecrire = lambda f, v: f.write_text(json.dumps(v, ensure_ascii=False, indent=1))


def confirmes_nba(page):
    """[[5 noms]] des équipes « Confirmed Lineup » de la page RotoWire"""
    R = []
    for u in re.findall(r'(?s)<ul class="lineup__list.*?</ul>', page):
        if "Confirmed Lineup" in u and len(n := [html.unescape(x) for x in re.findall(r'<a title="([^"]+)"', u.split("lineup__title")[0])]) >= 5: R.append(n[:5])
    return R


def reconnaitre(noms, equipe, joueurs):
    """les 5 noms de nos fiches, ou None si un seul est inconnu"""
    J = [j["nom"] for j in joueurs if j["equipe"] == equipe]; R = []
    for n in noms:
        k = [x for x in J if espn.norme(x) == espn.norme(n)] or [x for x in J if espn.meme_joueur(n, x)]
        if len(k) != 1: return None
        R.append(k[0])
    return R if len(set(R)) == 5 else None


def relever(d, B, venir, listes, prof, maintenant):
    """listes = {ligue: [(heure ou None, [5 noms])]} ; rend le nombre de cinq nouveaux"""
    f = d / "cinq_etat.json"; E = lit(f, {}); neufs = 0; lim = f"{maintenant - timedelta(days=1):%Y-%m-%dT%H:%M}"; E = {k: v for k, v in E.items() if k.split("|")[1] > lim}
    for m in venir:
        lg = m.get("ligue") or "NBA"; t = heure(m["tipoff_utc"])
        if t > maintenant + timedelta(minutes=75): continue
        for h, noms in listes.get(lg, []):
            if h and abs((heure(h) - t).total_seconds()) > 3600: continue
            for e in m["equipes"]:
                c5 = reconnaitre(noms, e, prof.get(lg, {"joueurs": []})["joueurs"]); k = f"{lg}|{m['tipoff_utc'][:16]}|{e}"
                if not c5 or sorted(E.get(k, {}).get("cinq", [])) == sorted(c5): continue
                E[k] = {"cinq": c5, "lu": f"{maintenant:%Y-%m-%dT%H:%MZ}", "fait": ""}; neufs += 1; print("CINQ DE DÉPART", lg, e, ":", ", ".join(c5))
                if lg != "NBA": continue
                g = d / f"{B['date']}.json"; r = lit(g, {"matchs": []}); J = [j for x in r["matchs"] if x["teams"] == m["equipes"] and x["tipoff_utc"][:16] == m["tipoff_utc"][:16] for j in x["joueurs"] if j["equipe"] == e]
                if {j["nom"] for j in J if j.get("five")} == set(c5):      # comme prévu : confirmé, sans recalcul
                    for j in J:
                        if j["nom"] in c5: j["five"] = "confirme"
                    for c in ("sures", "fun2", "fun", "pm", "toutes", "lignes"):
                        for l in m.get(c) or []:
                            if l.get("joueur") in c5: l["cinq"] = "confirme"
                    ecrire(g, r); E[k]["fait"] = "comme prévu"
    if neufs: ecrire(f, E)
    return neufs


def attendus(d, maintenant, de=3, a=75):
    return {k: v for k, v in lit(d / "cinq_etat.json", {}).items() if not v["fait"] and maintenant + timedelta(minutes=de) < heure(k.split("|")[1] + "Z") <= maintenant + timedelta(minutes=a)}


def preparer(depot, B, maintenant):
    """dans recalculer.py : écrit les cinq là où le moteur les lit ; rend ({(ligue, heure, équipe)}, nouveaux absents ou revenus de la composition)"""
    d = Path(depot) / "27"; A = attendus(d, maintenant); infos = []
    if not A: return set(), infos
    import cinq_annonce, effectifs_t20
    f = ICI.parent / "cinq_confirmes.json"; C = lit(f, {}); nba = False
    for k, v in A.items():
        lg, t, e = k.split("|")
        if lg == "NBA": C.setdefault(B["date"], {})[e] = v["cinq"]; nba = True
        else: cinq_annonce.noter(lg, t, e, v["cinq"], v["lu"])
    if nba: ecrire(f, C)
    if any(not k.startswith("NBA|") for k in A):
        try: infos = effectifs_t20.main(depot, 75, False, calcul=False) or []
        except Exception as x: print("COMPOSITIONS, échec :", type(x).__name__, x)
    return {tuple(k.split("|")) for k in A}, infos


def fini(depot, cles, maintenant):
    f = Path(depot) / "27/cinq_etat.json"; E = lit(f, {})
    for c in cles:
        if (k := "|".join(c)) in E: E[k]["fait"] = f"{maintenant:%Y-%m-%dT%H:%MZ}"
    ecrire(f, E)
