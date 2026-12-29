"""🕒 DERNIÈRES INFOS PAR MATCH (29/12/2026, 19h30, SA DEMANDE : « mettre ces résultats-là quelque part dans les matchs, pour que tout le monde voie »).
Réserve : 27/infos_match.json du dépôt public (survit aux recalculs) ; poser() les met dans betclic.json matchs[].infos avec les changements vus par la veille (27/veille.json). Le plus récent gagne pour un même joueur.
Ajouter : python3 -I engine/infos_match.py DEPOT LIGUE:EXT@DOM 'Prénom Nom' 'Équipe' absent|incertain|diminue|verifier|revient 'motif court' [--hors]   (--hors = l'algo ne le comptait déjà pas)
« incertain » ou « diminue » : eviter = coéquipiers qui font nettement plus SANS lui (engine/profite.py) ; s'il joue, ne pas les jouer pour ça. Motif : fait lu dans une source, jamais inventé."""
import copy, json, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); import profite
ETATS = ("absent", "incertain", "diminue", "verifier", "revient"); FR = {"finger": "doigt", "ankle": "cheville", "knee": "genou", "calf": "mollet", "thigh": "cuisse", "hamstring": "ischio-jambiers", "shoulder": "épaule", "back": "dos", "foot": "pied", "hand": "main", "wrist": "poignet", "hip": "hanche", "groin": "adducteurs", "illness": "malade", "personal": "raison personnelle", "toe": "orteil", "elbow": "coude", "rib": "côtes", "concussion": "commotion", "head": "tête", "leg": "jambe", "achilles": "tendon d'Achille", "suspension": "suspendu", "undisclosed": "", "unknown": "", "autre motif": "", "annoncé absent": "", "annoncé incertain": ""}      # 365Scores écrit en anglais
utc = lambda: datetime.now(timezone.utc)
cle = lambda m: f"{m.get('ligue') or 'NBA'}:{m['match']}:{m['tipoff_utc'][:16]}"
lire = lambda f, v: json.loads(f.read_text()) if f.exists() else v


def eviter(m, prof, nom, equipe):
    f = profite.fiche(prof, nom, equipe)
    if not f or not f["g"]: return []
    g = [x for x in f["g"][-10:] if x[2] > 0]
    if not g: return []
    faux = copy.copy(m); faux["absents"] = [{"joueur": f["nom"], "equipe": equipe, "statut": "Out", "manques": 0, "moy": [sum(x[c] for x in g) / len(g) for c in (3, 4, 5, 2)]}]; dehors = {profite.simple(a["joueur"]) for a in m.get("absents") or [] if a["statut"].lower().startswith(("out", "absent"))}
    R = [[j["nom"], s] for j in prof["joueurs"] if j["equipe"] == equipe and j["nom"] != f["nom"] and profite.simple(j["nom"]) not in dehors for s in profite.I if (p := profite.de(faux, prof, j["nom"], equipe, s)) and p[1] is not None]
    return R[:5]


def poser(b, depot):
    d = Path(depot) / "27"; I = lire(d / "infos_match.json", {}); V = {}; P = {}
    for q, lg, mt, tip, eq, nom, avant, apres, src, _ in lire(d / "veille.json", {"changements": []})["changements"]:
        V.setdefault(f"{lg}:{mt}:{tip[:16]}", []).append({"joueur": nom, "equipe": eq, "etat": {"présent": "revient"}.get(apres, apres), "motif": "", "source": src, "quand": q})
    for m in b["matchs"]:
        m.pop("infos", None); k = cle(m); R = {}
        for x in sorted(I.get(k, []) + V.get(k, []), key=lambda x: x["quand"]):
            a = R.get(profite.simple(x["joueur"])); y = dict(x)
            if a and a["etat"] == y["etat"] and not y["motif"]: y["motif"] = a["motif"]
            if not y["motif"]: y["motif"] = next((s["statut"].split("(", 1)[1].rstrip(")") for s in m.get("absents") or [] if s["joueur"] == x["joueur"] and "(" in s["statut"]), "")
            y["motif"] = FR.get(y["motif"].strip().lower(), y["motif"])
            R[profite.simple(x["joueur"])] = y
        if not R: continue
        lg = m.get("ligue") or "NBA"; f = d / f"{profite.FIC.get(lg)}.json"; prof = P.get(lg) or P.setdefault(lg, lire(f, {"joueurs": [], "equipes": [], "matchs": []}))
        for y in R.values():
            if y["etat"] in ("incertain", "diminue"): y["eviter"] = eviter(m, prof, y["joueur"], y["equipe"])
        m["infos"] = sorted(R.values(), key=lambda y: (ETATS.index(y["etat"]), y["joueur"]))
    return b


def ajouter(depot, match, nom, equipe, etat, motif, hors=False):
    assert etat in ETATS, etat; d = Path(depot) / "27"; I = lire(d / "infos_match.json", {}); b = json.loads((d / "betclic.json").read_text()); lg, mt = match.split(":", 1)
    M = [m for m in b["matchs"] if (m.get("ligue") or "NBA") == lg and m["match"] == mt and m["tipoff_utc"][:16] > (utc() - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")]
    if not M or equipe not in M[0]["equipes"]: sys.exit(f"MATCH OU ÉQUIPE INCONNU : {match} {[m['equipes'] for m in M]}")
    k = cle(min(M, key=lambda m: m["tipoff_utc"])); vieux = (utc() - timedelta(days=2)).strftime("%Y-%m-%dT%H:%M"); I = {c: v for c, v in I.items() if c.split(":", 2)[2] > vieux}
    I[k] = [x for x in I.get(k, []) if x["joueur"] != nom] + [{"joueur": nom, "equipe": equipe, "etat": etat, "motif": motif, "hors": hors, "quand": utc().strftime("%Y-%m-%dT%H:%MZ")}]
    (d / "infos_match.json").write_text(json.dumps(I, ensure_ascii=False, indent=1)); enregistrer(depot)


def enregistrer(depot):
    from horodater import horodater
    f = Path(depot) / "27/betclic.json"; f.write_text(json.dumps(horodater(poser(json.loads(f.read_text()), depot)), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--hors"]
    if len(a) == 1: enregistrer(a[0])
    else: ajouter(*a[:6], hors="--hors" in sys.argv)
    print({cle(m): [(x["joueur"], x["etat"], x["motif"], x.get("eviter")) for x in m["infos"]] for m in json.loads((Path(a[0]) / "27/betclic.json").read_text())["matchs"] if m.get("infos")} if len(a) == 1 else "OK")
