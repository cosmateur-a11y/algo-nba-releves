"""👕 QUI PROFITE DE L'ABSENT (29/12/2026, SA DEMANDE 14h45 et 14h47 : « que les joueurs de la catégorie de l'absent », ou ceux qui jouent sur deux catégories dont une est touchée).
Règle, mesurée avant (engine/etudes/etude_categorie_absent.py et etude_gain_sans_lui.py, NBA 3 saisons et 6 championnats) :
  - l'absent : 18 min ou plus, comptait dans la stat (9 pts, 4,5 reb ou 3 pas), manque depuis 5 matchs au plus ; « incertain » ne compte pas ;
  - le joueur : même POSTE ; ailiers et pivots se remplacent aussi pour les points et les rebonds ; 12 min ou plus ;
  - « prouvé » : 3 matchs ou plus avec ET sans l'absent cette saison, et au moins +2 points, +1 rebond ou +0,8 passe sans lui, et au moins le premier palier Winamax atteint. Déjà vu à +4,7 pts en NBA -> +3,1 en vrai le soir (deux tiers) ; déjà vu en baisse -> rien, il n'est donc pas cité ;
  - pas assez de matchs : cité sans chiffre dans la phrase du pick, jamais de 👕.
La chance de l'algo n'est PAS changée. completer(dépot) écrit betclic.json matchs[].profite = {joueur: [[stat, avec, sans, matchs sans, absent, sûr]]}."""
import json, os, sys, unicodedata
from pathlib import Path
I = {"pts": 0, "reb": 1, "pas": 2}; MINI = {"pts": 9, "reb": 4.5, "pas": 3}; GAIN = {"pts": 2, "reb": 1, "pas": .8}; BAS = {"pts": 4.5, "reb": 2.5, "pas": 2.5}; NOM = {"pts": "points", "reb": "rebonds", "pas": "passes"}; POSTE = {"G": "arrière", "F": "ailier", "C": "pivot"}
SUITE = {"pts": "il devrait prendre plus de tirs", "reb": "il y a plus de rebonds à prendre", "pas": "il devrait avoir plus souvent le ballon"}
FIC = {"NBA": "profils", "LNB": "lnb_profils", "BBL": "bbl_profils", "ACB": "acb_profils", "EL": "el_profils", "EC": "ec_profils", "NBL": "nbl_profils"}
moy = lambda l: sum(l) / len(l); fr = lambda v: f"{v:.1f}".replace(".", ",")


def simple(n):
    n = "".join(c for c in unicodedata.normalize("NFKD", n or "").encode("ascii", "ignore").decode().lower().replace("-", " ") if c.isalnum() or c == " ")
    return " ".join(w for w in n.split() if w not in ("jr", "sr", "ii", "iii", "iv"))


def court(n): return " ".join(w for w in n.split()[1:] if w.rstrip(".") not in ("Jr", "Sr", "II", "III", "IV")) or n


def fiche(prof, nom, equipe):
    k = simple(nom); return next((j for j in prof.get("joueurs", []) if j["equipe"] == equipe and simple(j["nom"]) == k), None)


def saison(m): return "2026-10-15" if (m.get("ligue") or "NBA") == "NBA" else "2026-09-01"


def touche(a, j, stat):
    """même poste, ou ailier / pivot pour les points et les rebonds"""
    return bool(a and j) and (a == j or stat != "pas" and {a, j} == {"F", "C"})


def de(m, prof, nom, equipe, stat):
    """[stat, avec, sans, matchs sans, absent, sûr, poste de l'absent] ou None ; avec et sans à None quand il n'y a pas assez de matchs"""
    if stat not in I or equipe not in prof.get("equipes", []): return None
    j = fiche(prof, nom, equipe); M, n, d0 = prof["matchs"], prof["equipes"].index(equipe), saison(m)
    if not j or not j["g"] or moy([x[2] for x in j["g"][-10:]]) < 12: return None
    ici = lambda g: {x[0]: x for x in g if x[2] > 0 and M[x[0]][0] >= d0 and n in M[x[0]][2:4]}; J = ici(j["g"]); sur = []; possible = []
    for a in m.get("absents") or []:
        s = a["statut"].lower()
        if a["equipe"] != equipe or not a.get("moy") or a.get("manques", 99) > 5 or a["moy"][3] < 18 or a["moy"][I[stat]] < MINI[stat] or not s.startswith(("out", "absent", "forfait")) or simple(a["joueur"]) == simple(nom): continue
        f = fiche(prof, a["joueur"], equipe)
        if not f or not touche(f.get("poste"), j.get("poste"), stat): continue
        A = ici(f["g"]); av = [x[3 + I[stat]] for i, x in J.items() if i in A]; sa = [x[3 + I[stat]] for i, x in J.items() if A and i not in A and M[i][0] > M[min(A, key=lambda i: M[i][0])][0]]; c = not s.startswith("absent")
        if len(av) < 3 or len(sa) < 3: possible.append((a["moy"][I[stat]], [stat, None, None, len(sa), a["joueur"], c, f["poste"]]))
        elif moy(sa) - moy(av) >= GAIN[stat] and moy(sa) >= BAS[stat]: sur.append((moy(sa) - moy(av), [stat, round(moy(av), 1), round(moy(sa), 1), len(sa), a["joueur"], c, f["poste"]]))
    return max(sur or possible, key=lambda t: t[0])[1] if sur or possible else None


def phrase(p, nom=""):
    """« Sans Larkin (arrière), il passe de 8,2 à 12,4 points (en 5 matchs). »"""
    s, av, sa, n, a, c, po = p; q = court(a)
    if simple(q).split()[-1:] == simple(nom).split()[-1:]: q = f"{a[0]}. {q}"      # Charlie Brown et Darius Brown
    return (f"Sans {q} ({POSTE[po]}), " if c else f"Si {q} ({POSTE[po]}) ne joue toujours pas, ") + (f"il passe de {fr(av)} à {fr(sa)} {NOM[s]} (en {n} matchs)." if av is not None else SUITE[s] + ".")


def completer(depot, bet=None):
    d = Path(depot) / "27"; b = bet or json.loads((d / "betclic.json").read_text()); P, tout = {}, {}
    for m in b["matchs"]:
        lg = m.get("ligue") or "NBA"; m.pop("profite", None); f = d / f"{FIC.get(lg)}.json"
        if not m.get("absents") or not f.exists() or os.environ.get("M20_PROFITE") == "0": continue
        prof = P.setdefault(lg, None) or P.update({lg: json.loads(f.read_text())}) or P[lg]; dehors = {simple(a["joueur"]) for a in m["absents"]}; R = {}; g = d / f"{lg.lower()}.json"
        prevus = {simple(j["nom"]) for x in json.loads(g.read_text())["matchs"] if x["match"] == m["match"] and x["tipoff_utc"] == m["tipoff_utc"] for j in x["joueurs"]} if lg != "NBA" and g.exists() else set()      # un joueur parti garde sa fiche : il ne profite de rien
        for j in prof["joueurs"]:
            if j["equipe"] not in m["equipes"] or simple(j["nom"]) in dehors or prevus and simple(j["nom"]) not in prevus: continue
            L = [p for s in I if (p := de(m, prof, j["nom"], j["equipe"], s)) and p[1] is not None]
            if L: R[j["nom"]] = L
        if R: m["profite"] = tout[f"{lg}:{m['match']}"] = R
    if bet is None: (d / "betclic.json").write_text(json.dumps(b, ensure_ascii=False, indent=1))
    return tout


if __name__ == "__main__":
    for k, R in completer(sys.argv[1], json.loads((Path(sys.argv[1]) / "27/betclic.json").read_text())).items():
        print(k); [print("  ", n, ":", " ".join(phrase(p, n) for p in L)) for n, L in R.items()]
