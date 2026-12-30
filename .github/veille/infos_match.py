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


def prevus(m, d, date, memo):
    """{joueur: [équipe, points, rebonds, passes, 3 points]} dans le calcul publié en ce moment"""
    lg = m.get("ligue") or "NBA"; f = f"{date}.json" if lg == "NBA" else f"{lg.lower()}.json"
    if f not in memo: memo[f] = lire(d / f, {"matchs": []})["matchs"]
    for x in memo[f]:
        if x["tipoff_utc"][:16] == m["tipoff_utc"][:16] and (x.get("match") == m["match"] if lg != "NBA" else x.get("teams") == m["equipes"]):
            return {j["nom"]: [j["equipe"], *[round(float(v), 1) for v in (j.get("prevu") or j.get("moyennes") or [])[:4]]] for j in x["joueurs"] if sum((j.get("prevu") or j.get("moyennes") or [0])[:3]) > 0}
    return {}


def cinqs(m, d, date, memo):
    """{nom simple: 1 dans le cinq annoncé, 0 non} pour les clubs dont le cinq est annoncé (Europe : champ cinq de releve_nbl ; NBA : five « confirme »)"""
    prevus(m, d, date, memo); lg = m.get("ligue") or "NBA"; f = f"{date}.json" if lg == "NBA" else f"{lg.lower()}.json"
    x = next((x for x in memo[f] if x["tipoff_utc"][:16] == m["tipoff_utc"][:16] and (x.get("match") == m["match"] if lg != "NBA" else x.get("teams") == m["equipes"])), {"joueurs": []}); sur = {j["equipe"] for j in x["joueurs"] if j.get("five") == "confirme"}
    return {profite.simple(j["nom"]): j["cinq"] if "cinq" in j else int(j.get("five") == "confirme") for j in x["joueurs"] if "cinq" in j or j["equipe"] in sur}


# 30/12 9h04 (SA DEMANDE, cas Procida : 15,3 points « déjà faits » sans Luwawu en 3 matchs, 2 au match suivant) : part du gain qui reste au match suivant, selon le nombre de matchs vus (engine/etudes/etude_reste_du_gain.py, 6 600 cas)
RESTE = lambda n, nba: (.55 if n <= 3 else .65 if n <= 5 else .8 if n <= 9 else .9) if nba else (.5 if n <= 3 else .57 if n <= 5 else .65 if n <= 9 else .9)
MINI = (("pts", .4), ("reb", .3), ("pas", .3), ("tp", .2))      # 30/12 4h09 (sa demande) : 3 points ajoutés
# 29/12 21h (SA DEMANDE, cas Llull 5,0 points et 3,0 passes ; SON OUI de 21h27) : 1res lignes Winamax 4,5 points, 2,5 rebonds et passes ; 6 points ou moins, moins de 3,5 rebonds ou passes = trop juste, pas montré. Preuve et minutes : engine/etudes/etude_qui_montrer.py
MONTRE = lambda s, v: v > 6 if s == "pts" else v >= (1.5 if s == "tp" else 3.5)


def cumuler(e, equipe, cur, nom=None):
    """2.37 (29/12 20h47, SA DEMANDE : « marquer en gros les lignes des joueurs qui ont été redistribués ») : e["gains"] = {joueur: [équipe, {stat: [avant toutes les nouvelles du match, maintenant]}]} ; avant = None pour un joueur qui revient dans le calcul"""
    G = e.setdefault("gains", {}); vieux = e["prevus"]
    for n, v in cur.items():
        if v[0] != equipe: continue
        a = vieux.get(n)
        if a is None and n != nom: continue
        for i, (s, _) in enumerate(MINI[:len(v) - 1], 1): G.setdefault(n, [equipe, {}])[1].setdefault(s, [a[i] if a and len(a) > i else None if not a else v[i], v[i]])


def tenables(m, d, date, memo):
    """30/12 (SA REMARQUE : « mieux vaut les sous-estimer que les enlever ») : {joueur: {stat: [ligne, chance]}}, ligne Winamax la plus haute à 70 % ou plus"""
    prevus(m, d, date, memo); lg = m.get("ligue") or "NBA"; f = f"{date}.json" if lg == "NBA" else f"{lg.lower()}.json"; O = {}
    x = next((x for x in memo[f] if x["tipoff_utc"][:16] == m["tipoff_utc"][:16] and (x.get("match") == m["match"] if lg != "NBA" else x.get("teams") == m["equipes"])), {"joueurs": []})
    for j in x["joueurs"]:
        if j.get("winamax"): C = {s: [(k - .5, p) for k, p in zip(e, j["winamax"][i])] for i, (s, e) in enumerate((("pts", range(5, 56, 5)), ("reb", (3, 5, 7, 10, 13)), ("pas", (3, 5, 7, 10, 13)), ("tp", range(1, 9))))}
        else: C = {s: (j.get("chances") or {}).get(c, []) for s, c in (("pts", "pts"), ("reb", "rebonds"), ("pas", "passes"), ("tp", "trois-points"))}
        O[j["nom"]] = {s: [max(k for k, p in L if p >= 70), round(max((k, p) for k, p in L if p >= 70)[1])] for s, L in C.items() if any(p >= 70 for _, p in L)}
    return O


def a_jouer(d, m, sortis, memo):
    """30/12 9h12 (SA DEMANDE : « les plus, les moins, et ce qu'il faut jouer ») : [[joueur, équipe, stat, ligne, vraie cote, chance, pick]] : les picks du match, puis 4 lignes au plus à 70 % ou plus et à 1,05 ou plus, une par joueur"""
    lit = lambda n: memo.setdefault(n, json.loads((d / n).read_text()) if (d / n).exists() else {})
    P, Q = lit("picks.json"), lit("paliers.json"); lg = m.get("ligue") or "NBA"; O = []
    jours = [*P.get("jours", {}).values()] if lg == "NBA" else [*P.get("ligues", {}).get(lg, {}).values()]
    for p in (p for J in jours for p in J if p.get("tipoff_utc") == m["tipoff_utc"] and p.get("equipes") == m["equipes"] and p.get("type") == "joueur" and p["cible"] not in sortis): O.append([p["cible"], p["equipe"], p["stat"], p["ligne"], p["cote"], round(p["chance"]), 1])
    vus, R = {o[0] for o in O}, {}
    for x in (Q.get("matchs", []) if lg == "NBA" else Q.get("ligues", {}).get(lg, [])):
        if x["tipoff_utc"] != m["tipoff_utc"] or x["equipes"] != m["equipes"]: continue
        for l in x["lignes"]:
            n, eq, s, li, c, ch = l[:6]
            if ch >= 70 and c >= 1.05 and n not in vus and n not in sortis and (n not in R or c > R[n][4]): R[n] = [n, eq, s, li, c, round(ch), 0]
    return O + sorted(R.values(), key=lambda o: -o[5])[:4]


def par_equipe(L, n=6):
    """6 joueurs au plus PAR ÉQUIPE (30/12 : avec 6 par match, une équipe cachait l'autre)"""
    V = {}
    return [o for o in L if (V.__setitem__(o[1], V.get(o[1], 0) + 1) or V[o[1]] <= n)]


def gagnants(e, m, R, cur, prof=None, cinq=None):
    """[[joueur, équipe, {stat: [avant, maintenant]}, [[stat, avec, sans, matchs, absent]], peu]] : seulement ceux qui y gagnent, les plus gros gains d'abord ; peu = 1 : moins de 20 min de moyenne sur 10 matchs et pas annoncé titulaire, rangé en dernier"""
    O = {}
    for n, (eq, S) in (e.get("gains") or {}).items():
        if n not in cur: continue
        T = {s: [S[s][0], cur[n][i]] for i, (s, mini) in enumerate(MINI, 1) if s in S and MONTRE(s, cur[n][i]) and (S[s][0] is None or cur[n][i] - S[s][0] >= mini)}
        if T: O[n] = [n, eq, T, []]
    dehors = {profite.simple(y["joueur"]) for y in R.values() if y["etat"] == "absent"}
    for n, L in (m.get("profite") or {}).items():
        V = [[*p[:5], round(p[1] + RESTE(p[3], (m.get("ligue") or "NBA") == "NBA") * (p[2] - p[1]), 1), cur.get(n, [0] * 5)[1 + ("pts", "reb", "pas", "tp").index(p[0])]] for p in L if profite.simple(p[4]) in dehors and p[5]]; V = [v for v in V if MONTRE(v[0], v[5])]
        if V and (n in O or n in cur): O.setdefault(n, [n, cur[n][0], {}, []])[3] = V
    poids = lambda o: sum((b - (a or 0)) * (1 if s == "pts" else 2) for s, (a, b) in o[2].items()) + sum((v[5] - v[1]) * (1 if v[0] == "pts" else 2) / 3 for v in o[3])
    for o in O.values():
        f = profite.fiche(prof or {}, o[0], o[1]); g = [x[2] for x in (f or {}).get("g", []) if x[2] > 0][-10:]
        o.append(int(not (cinq or {}).get(profite.simple(o[0])) and (not g or sum(g) / len(g) < 20)))
    return par_equipe(sorted(O.values(), key=lambda o: (o[4], -poids(o))))


def perdants(e, cur):
    """2.39 (30/12 4h01, SA DEMANDE, cas Lillard : « mets aussi ceux qui perdent ») : [[joueur, équipe, {stat: [avant, maintenant]}]], mêmes seuils que les gagnants, 6 au plus"""
    O = []
    for n, (eq, S) in (e.get("gains") or {}).items():
        if n not in cur: continue
        T = {s: [S[s][0], cur[n][i]] for i, (s, mini) in enumerate(MINI, 1) if s in S and S[s][0] is not None and round(S[s][0] - cur[n][i], 2) >= mini}
        if any(MONTRE(s, a) for s, (a, _) in T.items()): O.append([n, eq, T])      # 30/12 : toutes ses catégories en baisse, dès qu'une seule est jouable
    return par_equipe(sorted(O, key=lambda o: -sum((a - b) * (1 if s == "pts" else 2) for s, (a, b) in o[2].items())))


def effets(E, k, infos, cur):
    """29/12 20h (SA DEMANDE : « avec le calcul de l'algo, ce que ça donne pour les joueurs ») : quand un joueur sort du calcul ou y revient, garder ce que l'algo donne en plus ou en moins à ses coéquipiers (avant -> après)."""
    e = E.setdefault(k, {"prevus": {}, "effets": {}}); vieux = e["prevus"]; pris = set()
    if vieux and cur:
        for y in infos:
            nom = next((n for n in {**vieux, **cur} if profite.simple(n) == profite.simple(y["joueur"])), None); av, ap = nom in vieux, nom in cur
            if not nom or av == ap or y["equipe"] in pris: continue
            L = [[n, s, vieux[n][i], v[i]] for n, v in cur.items() if n != nom and n in vieux and v[0] == y["equipe"] for i, (s, mini) in enumerate((("pts", .4), ("reb", .3), ("pas", .3)), 1) if len(v) > i and len(vieux[n]) > i and (v[i] - vieux[n][i]) * (1 if av else -1) >= mini and max(v[i], vieux[n][i]) >= profite.BAS[s]]      # au moins le premier palier Winamax
            if y["equipe"] not in pris: cumuler(e, y["equipe"], cur, None if av else nom)
            pris.add(y["equipe"]); e["effets"][profite.simple(nom)] = {"sens": "plus" if av else "moins", "L": sorted(L, key=lambda t: -abs(t[3] - t[2]) * (1 if t[1] == "pts" else 2))[:5]}
    # 30/12 (SA RÈGLE, cas Doncic) : incertain déjà compté puis confirmé présent : les prévisions ne bougent pas, mais le fil montre ce que sa présence change (simulation « sans lui », veille/recalculer.py)
    S = e.pop("sans", None)
    if S and cur:
        for n, v in cur.items():
            if v[0] not in S["equipes"]: continue
            G = e.setdefault("gains", {}).setdefault(n, [v[0], {}])[1]; x = S["prevus"].get(n)
            for i, (s, _) in enumerate(MINI[:len(v) - 1], 1):
                a = G.get(s, [v[i]])[0]; G[s] = [None if n in S["noms"] else v[i] if not x or a is None else round(a + x[i] - v[i], 1), v[i]]
    if cur: e["prevus"] = cur
    return e["effets"]


def raisons(m, R, cur, prof):
    """31/12 0h32 (SA DEMANDE : « il faut absolument que tu mettes la raison : tel joueur est absent et redistribue ses points, ses passes ») : {équipe: [[joueur, "absent" ou "revient", points, rebonds, passes, 3 points]]}. Absent = sa moyenne des 10 derniers matchs (ce qui est à redistribuer) ; de retour = sa prévision (ce qu'il reprend)"""
    O = {}; cites = {profite.simple(v[4]) for g in m.get("gains") or [] for v in g[3]}; touchees = {g[1] for g in (m.get("gains") or []) + (m.get("pertes") or [])}
    def moyennes(n, e):
        g = [x for x in (profite.fiche(prof or {}, n, e) or {}).get("g", []) if x[2] > 0][-10:]
        return [round(sum(x[c] for x in g) / len(g), 1) for c in (3, 4, 5, 6, 2)] if g else None
    for n, y in R.items():
        if y["equipe"] not in touchees: continue
        if y["etat"] == "absent" and ((not y.get("connu") and not y.get("hors")) or n in cites):
            if (v := moyennes(y["joueur"], y["equipe"])) and v[4] >= 8: O.setdefault(y["equipe"], []).append([y["joueur"], "absent", *v[:4]])
        elif y["etat"] == "revient" and not y.get("connu"):
            if v := next((v for c, v in cur.items() if profite.simple(c) == n), None): O.setdefault(y["equipe"], []).append([y["joueur"], "revient", *v[1:5]])
    for a in m.get("absents") or []:      # absent plus ancien, cité par « Sans … »
        n = profite.simple(a["joueur"])
        if n in cites and a["equipe"] in touchees and not any(profite.simple(x[0]) == n for x in O.get(a["equipe"], [])) and (v := moyennes(a["joueur"], a["equipe"])): O.setdefault(a["equipe"], []).append([a["joueur"], "absent", *v[:4]])
    return {e: sorted(L, key=lambda x: (x[1] != "absent", -sum(x[2:5])))[:5] for e, L in O.items()}


def eviter(m, prof, nom, equipe):
    f = profite.fiche(prof, nom, equipe)
    if not f or not f["g"]: return []
    g = [x for x in f["g"][-10:] if x[2] > 0]
    if not g: return []
    faux = copy.copy(m); faux["absents"] = [{"joueur": f["nom"], "equipe": equipe, "statut": "Out", "manques": 0, "moy": [sum(x[c] for x in g) / len(g) for c in (3, 4, 5, 2)]}]; dehors = {profite.simple(a["joueur"]) for a in m.get("absents") or [] if a["statut"].lower().startswith(("out", "absent"))}
    R = [[j["nom"], s] for j in prof["joueurs"] if j["equipe"] == equipe and j["nom"] != f["nom"] and profite.simple(j["nom"]) not in dehors for s in profite.I if (p := profite.de(faux, prof, j["nom"], equipe, s)) and p[1] is not None]
    return R[:5]


def poser(b, depot):
    d = Path(depot) / "27"; I = lire(d / "infos_match.json", {}); V = {}; P = {}; E = lire(d / "effets_match.json", {}); memo = {}; hier = (utc() - timedelta(hours=30)).strftime("%Y-%m-%dT%H:%M"); E = {c: v for c, v in E.items() if c.split(":", 2)[2] > hier}
    VJ = lire(d / "veille.json", {"changements": []})
    for q, lg, mt, tip, eq, nom, avant, apres, src, _ in VJ["changements"]:
        V.setdefault(f"{lg}:{mt}:{tip[:16]}", []).append({"joueur": nom, "equipe": eq, "etat": {"présent": "revient"}.get(apres, apres), "motif": "", "source": src, "quand": q})
    for m in b["matchs"]:
        m.pop("infos", None); k = cle(m); R = {}
        for x in sorted(I.get(k, []) + V.get(k, []), key=lambda x: x["quand"]):
            a = R.get(profite.simple(x["joueur"])); y = dict(x)
            if a and a["etat"] == y["etat"]: y["motif"] = y["motif"] or a["motif"]; y["quand"] = a["quand"]      # même nouvelle revue plus tard : garder la première heure
            if not y["motif"]: y["motif"] = next((s["statut"].split("(", 1)[1].rstrip(")") for s in m.get("absents") or [] if s["joueur"] == x["joueur"] and "(" in s["statut"]), "")
            y["motif"] = FR.get(y["motif"].strip().lower(), y["motif"])
            R[profite.simple(x["joueur"])] = y
        # 2.36 (29/12 20h24) : absents déjà connus des matchs à venir dans les 14 h, sinon le fil ne montre que les changements ; heure = première fois vue ; pas ceux absents depuis plus de 5 matchs
        if m["tipoff_utc"][:16] < (utc() + timedelta(hours=14)).strftime("%Y-%m-%dT%H:%M"):
            deja = E.setdefault(k, {"prevus": {}, "effets": {}}).setdefault("connus", {})
            for a in m.get("absents") or []:
                n, s = profite.simple(a["joueur"]), a["statut"].lower()
                if n in R or not a.get("moy") or a["moy"][3] < 12 or a.get("manques", 99) > 5: continue
                mot = a["statut"].split("(", 1)[1].rstrip(")") if "(" in a["statut"] else ""; etat = "verifier" if s.startswith("absent au dernier") else "absent" if s.startswith(("out", "douteux", "doubtful", "absent", "forfait")) else "incertain"
                if deja.get(n, ["", ""])[1] != etat: deja[n] = [utc().strftime("%Y-%m-%dT%H:%MZ"), etat]
                R[n] = {"joueur": a["joueur"], "equipe": a["equipe"], "etat": etat, "motif": "absent au dernier match" if etat == "verifier" else FR.get(mot.strip().lower(), mot), "connu": True, "quand": deja[n][0]}
        cur = prevus(m, d, b.get("date"), memo); m.pop("gains", None); m.pop("pertes", None); m.pop("rien", None); m.pop("ajouer", None); m.pop("raisons", None)
        F = effets(E, k, R.values(), cur)
        horsjeu = {a["joueur"] for a in m.get("absents") or [] if not a["statut"].lower().startswith("présent")}
        if not R:
            if J := a_jouer(d, m, horsjeu, memo): m["ajouer"] = J
            continue
        C = cinqs(m, d, b.get("date"), memo); vu5 = E[k].setdefault("cinqs", {})      # 2.37 : un incertain annoncé dans le cinq = nouvelle, « titulaire »
        for n, y in R.items():
            if n not in C or y["etat"] == "absent": continue
            if C[n]:
                if y["etat"] != "revient": y["quand"] = vu5.setdefault(n, utc().strftime("%Y-%m-%dT%H:%MZ")); y["etat"] = "revient"; y.pop("connu", None)
                y["cinq"] = 1
            elif y["etat"] == "revient": y["cinq"] = 0
        for n, t in E[k].get("reposte", {}).items():      # 30/12 : nouvelle repostée au moment du recalcul, avec les plus et les moins
            if n in R and R[n]["etat"] in ("absent", "revient"): R[n]["quand"] = max(t, R[n]["quand"]); R[n].pop("connu", None)
        lg = m.get("ligue") or "NBA"; f = d / f"{profite.FIC.get(lg)}.json"; prof = P.get(lg) or P.setdefault(lg, lire(f, {"joueurs": [], "equipes": [], "matchs": []}))
        U = tenables(m, d, b.get("date"), memo)
        if g := gagnants(E[k], m, R, cur, prof, C): m["gains"] = [[*o, {s: U.get(o[0], {}).get(s) for s in {*o[2], *(v[0] for v in o[3])}}] for o in g]
        if g := perdants(E[k], cur): m["pertes"] = [[*o, {s: U.get(o[0], {}).get(s) for s in o[2]}] for o in g]
        if g := raisons(m, R, cur, prof): m["raisons"] = g      # 31/12 : POURQUOI ils en profitent ou y perdent
        if J := a_jouer(d, m, {y["joueur"] for y in R.values() if y["etat"] in ("absent", "incertain", "verifier")} | horsjeu, memo): m["ajouer"] = J
        if E[k].get("reposte") and not m.get("gains") and not m.get("pertes"): m["rien"] = 1      # recalculé, mais trop petit pour bouger une ligne (30/12, cas Massa, 6 min)
        for y in R.values():
            if y["etat"] in ("incertain", "diminue"): y["eviter"] = eviter(m, prof, y["joueur"], y["equipe"])
            z = profite.simple(y["joueur"])
            if z in F: y["effets"] = {**F[z], "L": [t for t in F[z]["L"] if max(t[2], t[3]) >= profite.BAS[t[1]]]}
            vus = [[n, *p[:4]] for n, L in (m.get("profite") or {}).items() for p in L if profite.simple(p[4]) == z]
            if vus and y["etat"] == "absent": y["vus"] = sorted(vus, key=lambda t: t[2] - t[3])[:4]
        m["infos"] = sorted(R.values(), key=lambda y: (ETATS.index(y["etat"]), y["joueur"]))
    (d / "effets_match.json").write_text(json.dumps(E, ensure_ascii=False, separators=(",", ":")))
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
