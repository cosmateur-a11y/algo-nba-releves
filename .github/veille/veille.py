"""VEILLE DES EFFECTIFS (29/12/2026, SA DEMANDE : « un script de veille des sites qui donnent les effectifs… dès qu'il y a un changement notable, mettre à jour automatiquement »).
Tourne sur GitHub (dépôt public, .github/workflows/veille.yml, toutes les 10 minutes environ), sans Claude. python3 veille.py DEPOT_PUBLIC [--essai]
Sources lues par programme : ESPN blessures, rapport officiel NBA, RotoWire (NBA) ; 365Scores (Euroligue surtout) ; basketguru.fr (France) ; basketball.com.au (Australie).
Depuis le 30/12 : tableau des blessés Euroligue de BasketNews, et presse.py (sites des clubs et presse, Allemagne, Espagne, Euroligue, Eurocoupe) = « à vérifier » dans le fil.
Compare à 27/betclic.json. Joueur compté présent et maintenant absent ou incertain : ajouté aux absents du match, ses lignes et ses picks retirés tout de suite ; un joueur de 12 min ou plus qui passe absent, ou qui revient : match « a_recalculer » (engine/veille/recalculer.py refait les chances des autres).
Statut le plus prudent entre les sources. Une source en panne n'efface jamais un absent. Journal : 27/veille.json. Aucun mot de passe."""
import html, json, os, re, subprocess, sys, unicodedata, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
ICI = Path(__file__).resolve().parent; sys.path[:0] = [str(ICI), str(ICI.parent), str(ICI.parent / "nbl")]
import absents_nbl, blessures, cinq, presse, effectifs_espn as espn
NOW = datetime.now(timezone.utc); FIC = {"NBA": "profils", "LNB": "lnb_profils", "BBL": "bbl_profils", "ACB": "acb_profils", "EL": "el_profils", "EC": "ec_profils", "NBL": "nbl_profils"}
C365 = {"NBL": 5486, "LNB": 38, "EL": None, "EC": None, "BBL": None, "ACB": None}; NIV = {1: "incertain", 2: "out"}; NOTABLE = 12
quand = lambda t: datetime.fromisoformat(t.replace("Z", "+00:00"))


CINQS = {}
def page(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read().decode("utf-8", "ignore")


def niveau(s):
    """2 = ne joue pas, 1 = incertain, 0 = joue"""
    s = (s or "").lower()
    if s.startswith(("out", "absent", "forfait", "doubtful", "douteux", "missing", "ofs", "suspen")): return 2
    return 1 if s.startswith(("incertain", "question", "day-to-day", "gtd", "ques", "test", "doubt")) else 0


# chaque source : liste de (nom, niveau, détail)
def s_espn():
    L = espn.blessures()
    if not L: raise RuntimeError("vide")
    return [(n, {"out": 2, "douteux": 2, "incertain": 1}.get(c, 0), (d or "")[:140]) for _, n, c, d in L]


def s_rapport():
    h, d = blessures.nba_officiel(f"{NOW.astimezone(ZoneInfo('America/New_York')):%Y-%m-%d}")
    if not d: raise RuntimeError("pas de rapport")
    return [(n, 2 if s in ("Out", "Doubtful") else 1 if s == "Questionable" else 0, f"rapport de {h}") for (_, n), s in d.items()]


def s_rotowire():
    t = page("https://www.rotowire.com/basketball/nba-lineups.php"); R = []; CINQS["NBA"] = [(None, n) for n in cinq.confirmes_nba(t)]      # 30/12 : cinq confirmés
    for b in re.findall(r'<li class="lineup__player.*?</li>', t, re.S):
        n = re.search(r'<a title="([^"]+)"', b) or re.search(r"<a[^>]*>([^<]+)</a>", b); s = re.search(r'lineup__inj">([^<]+)<', b)
        if n: R.append((html.unescape(n.group(1)), niveau(s.group(1)) if s else 0, "page des cinq de départ"))
    if len(R) < 10: raise RuntimeError("page illisible")
    return R


def s_basketguru():
    t = html.unescape(re.sub(r"<script.*?</script>|<style.*?</style>", "", page("https://basketguru.fr/blessures"), flags=re.S)); t = re.sub(r"(\| ?)+", "|", re.sub(r"\s+", " ", re.sub("<[^>]+>", "|", t)))
    R = [(n.strip(), niveau(s), d.strip()) for n, s, d in re.findall(r"\|([^|]{4,40})\|[\U0001F1E6-\U0001F1FF]{2}\|[^|]+\|(Absent|Incertain|Forfait saison)\|([^|]+)", t)]
    if len(R) < 3: raise RuntimeError("page illisible")
    return R


def s_nbl():
    L = absents_nbl.lire()["absents"]
    if not L: raise RuntimeError("vide")
    return [(j["joueur"], niveau(j["statut"]), j["blessure"]) for j in L]


def s_365(ids, matchs):
    """{(ligue, heure): [(nom, niveau, détail)]} pour les matchs des 12 h à venir"""
    lire = lambda u: json.loads(page("https://webws.365scores.com/web/" + u)); Q = "appTypeId=5&langId=1&timezoneName=UTC&userCountryId=5"; R = {}
    M = [m for m in matchs if m.get("ligue") in ids and quand(m["tipoff_utc"]) < NOW + timedelta(hours=12)]
    for jour in sorted({m["tipoff_utc"][:10] for m in M}):
        j = datetime.fromisoformat(jour)
        for g in lire(f"games/allscores/?{Q}&sports=2&startDate={j:%d/%m/%Y}&endDate={j:%d/%m/%Y}")["games"]:
            for lg in {m["ligue"] for m in M if ids[m["ligue"]] == g["competitionId"] and abs((quand(m["tipoff_utc"]) - datetime.fromisoformat(g["startTime"])).total_seconds()) < 3600}:
                z = lire(f"game/?{Q}&gameId={g['id']}")["game"]; noms = {x["id"]: x["name"] for x in z.get("members", [])}
                for c in ("homeCompetitor", "awayCompetitor"):
                    M5 = (z[c].get("lineups") or {}).get("members", []); T5 = [noms.get(a["id"], "") for a in M5 if a.get("statusText") == "Starting"]
                    if len(T5) == 5 and sum(a.get("statusText") in ("Starting", "Substitute") for a in M5) >= 8: CINQS.setdefault(lg, []).append((g["startTime"], T5))
                    for a in M5:
                        s = a.get("statusText"); n = 2 if s == "Missing" else 1 if s == "Doubtful" else 0
                        if s in ("Missing", "Doubtful", "Starting", "Substitute"): R.setdefault(lg, []).append((noms.get(a["id"], ""), n, (a.get("injury") or {}).get("reason") or ""))
    return R


CACHE = {}
def ranger(L, joueurs):
    """nom lu -> joueur de nos fiches. Nom exact d'abord ; nom approché seulement s'il ne reste QU'UN joueur possible dans tout le championnat (Julian et Justin Champagnie, Kris et Keegan Murray)."""
    if (id(L), id(joueurs)) in CACHE: return CACHE[id(L), id(joueurs)]
    N, R = {}, {}
    for j in joueurs: N.setdefault(espn.norme(j["nom"]), set()).add(j["nom"])
    for q, n, x in L:
        k = N.get(espn.norme(q)) or {j["nom"] for j in joueurs if espn.meme_joueur(q, j["nom"])}
        if len(k) == 1 and n >= R.get(min(k), (0,))[0]: R[min(k)] = (n, x)
    CACHE[id(L), id(joueurs)] = R; return R


def lignes_sans(m, retirer):
    for c in ("sures", "fun2", "fun", "pm", "toutes", "lignes"):
        if m.get(c): m[c] = [l for l in m[c] if (m["tipoff_utc"], l.get("joueur")) not in retirer]


def nettoyer(d, retirer):
    """retire des picks, « Moins solides », paliers et interceptions / contres les (début, joueur) de « retirer »"""
    lit = lambda n: json.loads((d / n).read_text())
    P = {n: lit(n) for n in ("picks.json", "moins.json", "paliers.json", "intctr.json") if (d / n).exists()}; garde = lambda L: [x for x in L if (x["tipoff_utc"], x.get("cible")) not in retirer]
    for D in [P.get("picks.json", {}).get("jours", {}), P.get("moins.json", {}).get("jours", {}), *P.get("picks.json", {}).get("ligues", {}).values()]:
        for k in D: D[k] = garde(D[k])
    for m in [*P.get("paliers.json", {}).get("matchs", []), *(m for L in P.get("paliers.json", {}).get("ligues", {}).values() for m in L), *P.get("intctr.json", {}).get("matchs", [])]:
        m["lignes"] = [l for l in m["lignes"] if (m["tipoff_utc"], l.get("joueur") if isinstance(l, dict) else l[0]) not in retirer]
    for n, v in P.items(): (d / n).write_text(json.dumps(v, ensure_ascii=False, **({"separators": (",", ":")} if n in ("paliers.json", "intctr.json") else {"indent": 1})))


def main(depot, essai=False):
    d = Path(depot) / "27"; lit = lambda n, v=None: json.loads((d / n).read_text()) if (d / n).exists() else v
    B = lit("betclic.json"); J = lit("veille.json", {"sources": {}, "changements": []}); venir = [m for m in B["matchs"] if NOW + timedelta(minutes=5) < quand(m["tipoff_utc"]) < NOW + timedelta(hours=36)]; ligues = {m.get("ligue") or "NBA" for m in venir}
    ids = {**{k: v for k, v in C365.items() if v}, **{k: v["id365"] for k, v in json.loads((ICI / "ligues.json" if (ICI / "ligues.json").exists() else ICI.parent / "ligues/ligues.json").read_text()).items()}}
    vues, etat = {}, {}
    for nom, f, lg in (("ESPN", s_espn, {"NBA"}), ("rapport NBA", s_rapport, {"NBA"}), ("RotoWire", s_rotowire, {"NBA"}), ("basketguru.fr", s_basketguru, {"LNB", "EL", "EC"}), ("BasketNews", presse.s_euroligue, {"EL"}), ("liste NBL", s_nbl, {"NBL"}), ("365Scores", lambda: s_365(ids, venir), set(ids))):
        if not lg & ligues: continue
        try:
            r = f(); vues[nom] = r if isinstance(r, dict) else {l: r for l in lg}
            if nom == "basketguru.fr": vues[nom] = {l: r if l == "LNB" else [(q, min(n, 1) if x.startswith("Autre motif") else n, x) for q, n, x in r] for l in lg}      # « autre motif » = règle des étrangers ou repos en championnat : seulement incertain en coupe d'Europe
            etat[nom] = "ok"
        except Exception as e: etat[nom] = f"panne ({type(e).__name__})"
    prof, neufs, retirer = {}, [], set()
    for m in venir:
        lg = m.get("ligue") or "NBA"; p = prof.setdefault(lg, lit(f"{FIC[lg]}.json", {"joueurs": []})); S = {s: v.get(lg, []) for s, v in vues.items() if lg in v}
        if not S: continue
        S = {s: ranger(L, p["joueurs"]) for s, L in S.items()}
        if lg == "NBA": presents = set((m.get("releve") or {}).get("prevues") or {})
        else: presents = {j["nom"] for x in lit(f"{lg.lower()}.json", {"matchs": []})["matchs"] if x["match"] == m["match"] and x["tipoff_utc"] == m["tipoff_utc"] for j in x["joueurs"] if j.get("jouer", 100) > 0}
        absents = m.setdefault("absents", [])
        for e in m["equipes"]:
            for j in (j for j in p["joueurs"] if j["equipe"] == e and j["g"]):
                nom = j["nom"]; dit = {s: L[nom] for s, L in S.items() if nom in L}
                ici = next((a for a in absents if a["equipe"] == e and espn.meme_joueur(a["joueur"], nom)), None); avant = niveau(ici["statut"]) if ici else 0; pire = max(dit.items(), key=lambda t: t[1][0], default=None); n = pire[1][0] if pire else 0
                g = [x for x in j["g"][-10:] if x[2] > 0]; mn = sum(x[2] for x in g) / len(g) if g else 0; moy = [round(sum(x[c] for x in g) / len(g), 1) for c in (3, 4, 5, 2)] if g else None
                if not ici and nom not in presents: continue
                if n > avant:
                    src = ", ".join(s for s, v in dit.items() if v[0] == n); mot = NIV[n] if lg == "NBA" else {2: "Out", 1: "Incertain"}[n] + f" ({pire[1][1] or 'annoncé absent'})" if n == 2 else f"Incertain ({pire[1][1] or 'annoncé incertain'})" if lg != "NBA" else NIV[n]
                    x = ici or {"joueur": nom, "equipe": e, "moy": moy, "manques": 0, "important": bool(moy and (mn >= 24 and (moy[0] >= 14 or sum(moy[:3]) >= 22) if lg == "NBA" else mn >= 20 and (moy[0] >= 11 or sum(moy[:3]) >= 16)))}
                    x.update(statut=mot, source=src, detail=pire[1][1], veille=f"{NOW:%Y-%m-%dT%H:%MZ}", change={"avant": ici["statut"] if ici else "présent", "quand": f"{NOW:%Y-%m-%dT%H:%MZ}"})
                    if not ici: absents.append(x)
                    retirer.add((m["tipoff_utc"], nom)); neufs.append([lg, m["match"], m["tipoff_utc"], e, nom, ["présent", "incertain", "absent"][avant], ["", "incertain", "absent"][n], src, round(mn)])
                    if n == 2 and mn >= NOTABLE: m.setdefault("a_recalculer", {})[nom] = [e, "absent"]
                elif n < avant and ici and mn >= NOTABLE and (ici.get("veille") and any(s in S for s in ici.get("source", "").split(", ")) or lg == "NBA" and {"ESPN", "rapport NBA"} <= set(S) and "ESPN" in str(ici.get("source"))):
                    if n == 1:      # 30/12 (SA RÈGLE) : absent -> incertain = pas confirmé, pas de recalcul ; ses lignes restent retirées
                        neufs.append([lg, m["match"], m["tipoff_utc"], e, nom, "absent", "incertain", ", ".join(dit) or ", ".join(S), round(mn)]); m.get("a_recalculer", {}).pop(nom, None); ici.update(statut="incertain" if lg == "NBA" else f"Incertain ({pire[1][1] or 'annoncé incertain'})", source=", ".join(dit) or ici.get("source", ""), veille=f"{NOW:%Y-%m-%dT%H:%MZ}"); continue
                    if nom not in m.get("a_recalculer", {}): neufs.append([lg, m["match"], m["tipoff_utc"], e, nom, ["", "incertain", "absent"][avant], ["présent", "incertain"][n], ", ".join(dit) or ", ".join(S), round(mn)]); m.setdefault("a_recalculer", {})[nom] = [e, ["revient", "incertain"][n]]
        lignes_sans(m, retirer)
        for t, n in retirer:
            if t == m["tipoff_utc"]: (m.get("profite") or {}).pop(n, None)
    # 30/12 9h33 (SA DEMANDE) : presse et sites des clubs -> « ❔ À vérifier » dans le fil, jamais absent d'office
    N = []
    try:
        I = lit("infos_match.json", {})
        for m, n, e, site, date in ([] if essai else presse.passer(d, venir, int(os.environ.get("PRESSE_H", 5)))):
            k = f"{m['ligue']}:{m['match']}:{m['tipoff_utc'][:16]}"; L = I.setdefault(k, [])
            if any(espn.meme_joueur(a["joueur"], n) for a in m.get("absents", []) if a["equipe"] == e) or any(espn.meme_joueur(x["joueur"], n) for x in L): continue
            L.append({"joueur": n, "equipe": e, "etat": "verifier", "motif": f"{site}, {date[8:]}/{date[5:7]}", "quand": f"{NOW:%Y-%m-%dT%H:%MZ}"}); N.append(n)
        if N: (d / "infos_match.json").write_text(json.dumps(I, ensure_ascii=False, indent=1)); print("À VÉRIFIER (presse) :", N)
        if not essai and {m.get("ligue") for m in venir} & {"BBL", "ACB", "EL", "EC", "LNB"}: etat["presse et clubs"] = "ok"
    except Exception as e: etat["presse et clubs"] = f"panne ({type(e).__name__})"
    try: N5 = 0 if essai else cinq.relever(d, B, venir, CINQS, prof, NOW)      # 30/12 11h56 : cinq de départ, à la place des réveils T-20
    except Exception as e: N5 = 0; etat["cinq de départ"] = f"panne ({type(e).__name__})"
    panne = {s: v for s, v in etat.items() if (v == "ok") != (J["sources"].get(s, "ok") == "ok")}
    for x in neufs: print(f"{x[0]} {x[1]} : {x[4]} ({x[3]}, {x[8]} min) {x[5]} -> {x[6]} [{x[7]}]")
    print("SOURCES :", etat, "|", len(venir), "matchs suivis | changements :", len(neufs))
    if essai: return bool(neufs)
    (d / "veille_etat.json").write_text(json.dumps({"controle": f"{NOW:%Y-%m-%dT%H:%MZ}", "matchs": len(venir), "sources": etat, "changements": len(neufs)}, ensure_ascii=False))      # 2.36 : « dernier contrôle » du fil d'actu
    if not (neufs or panne or N or N5): return False
    J.update(maj=f"{NOW:%Y-%m-%dT%H:%MZ}", sources=etat); J["changements"] = ([[J["maj"], *x] for x in neufs] + J["changements"])[:200]; (d / "veille.json").write_text(json.dumps(J, ensure_ascii=False, indent=1))
    if neufs or N or N5:
        import infos_match; infos_match.poser(B, depot)
        nettoyer(d, retirer)
        B["lu_utc"], B["lu_paris"] = f"{NOW:%Y-%m-%dT%H:%MZ}", f"{NOW.astimezone(ZoneInfo('Europe/Paris')):%d/%m %Hh%M}"; (d / "betclic.json").write_text(json.dumps(B, ensure_ascii=False, indent=1))
    return bool(neufs)


if __name__ == "__main__":
    main(sys.argv[1], "--essai" in sys.argv)
