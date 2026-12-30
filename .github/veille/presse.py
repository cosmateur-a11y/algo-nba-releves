"""PRESSE ET SITES DES CLUBS (30/12/2026 9h33, SA DEMANDE : « mettre une surveillance directement dans la presse et sur les sites des clubs »). Appelé par veille.py, sans Claude.
1. s_euroligue() : tableau des blessés de l'Euroligue de basketnews.com (statut par joueur) = une vraie source, comme ESPN en NBA.
2. passer() : nouvelles des clubs qui jouent dans les 5 h et presse, 3 jours au plus. Une phrase qui contient un joueur du soir ET un mot de blessure -> « ❔ À vérifier » dans le fil, avec le nom du site. JAMAIS absent d'office : une phrase se lit mal par programme ; la tâche T-20 (Claude) tranche. Lignes et calcul inchangés.
Respecte robots.txt ; un site qui refuse les robots (ou nomme ClaudeBot, GPTBot, anthropic-ai) n'est jamais lu. Un article n'est ouvert qu'une fois, un site relu toutes les 15 min au plus. Mémoire : 27/presse.json. Essai : python3 presse.py DEPOT [heures]"""
import html, json, re, sys, urllib.request, urllib.robotparser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
ICI = Path(__file__).resolve().parent; sys.path[:0] = [str(ICI), str(ICI.parent)]
import effectifs_espn as espn
UA = "Mozilla/5.0 (compatible; veille-effectifs/1.0)"; JOURS = 3
# équipe (nom de nos fichiers) -> fil de nouvelles, ou page d'accueil quand le club n'a pas de fil
CLUBS = {
    "Telekom Baskets Bonn": "https://www.telekom-baskets-bonn.de/rss.xml", "Hamburg Towers": "https://www.hamburgtowers.de/feed/", "Basketball Lowen Braunschweig": "https://www.basketball-loewen.de/feed", "N.R. Ludwigsburg": "https://www.mhp-riesen-ludwigsburg.de/feed/",
    "Rostock Seawolves": "https://www.seawolves.de/feed/", "Mitteldeutscher": "https://www.mitteldeutscherbc.de/feed/", "Phoenix Hagen": "https://www.phoenix-hagen.de/feed/", "Bv Chemnitz 99": "https://www.chemnitz99.de/feed.rss", "Wurzburg Baskets": "https://www.wuerzburg-baskets.de/feed.rss",
    "Alba Berlin": "https://www.albaberlin.de", "Ratiopharm Ulm": "https://www.ratiopharmulm.com", "Baskets Oldenburg": "https://www.ewe-baskets.de", "Brose Bamberg": "https://www.bamberg.basketball", "SC Rasta Vechta": "https://www.rasta-vechta.de", "TBB Trier": "https://www.gladiators-trier.de",
    "Skyliners Frankfurt": "https://www.skyliners-frankfurt.de", "Science City Jena": "https://www.medipolis-sc-jena.de", "Bayern Munich": "https://fcbayern.com/basketball/de/news",
    "Casademont Zaragoza": "https://basketzaragoza.net/rss.xml", "La Laguna Tenerife": "https://www.cbcanarias.net/feed/", "Joventut de Badalona": "https://www.penya.com/ca/?format=feed&type=rss", "Basquet Girona": "https://www.basquetgirona.com", "Baskonia Vitoria": "https://www.baskonia.com",
    "UCAM Murcia": "https://www.ucamdeportes.com", "Unicaja Málaga": "https://www.unicajabaloncesto.com", "Baxi Manresa": "https://www.basquetmanresa.com", "Valencia Basket": "https://www.valenciabasket.com", "Bilbao Basket": "https://www.bilbaobasket.biz", "Forca Lleida": "https://www.hioposlleida.com",
    "MoraBanc Andorra": "https://www.bcandorra.com", "Monbus Obradoiro": "https://www.obradoirocab.com", "San Pablo Burgos": "https://www.sanpablobgs.com", "Breogán": "https://cbbreogan.com",
    "Reyer Venezia": "https://www.reyer.it/feed/", "Hapoel Jerusalem": "https://www.hapoel.co.il/feed/", "Neptūnas": "https://www.bcneptunas.lt/feed/", "Lietkabelis": "https://www.kklietkabelis.lt/feed/", "Cluj Napoca": "https://u-bt.ro", "Dolomiti Energia Trento": "https://www.aquilabasket.it"}
PRESSE = {"basketball.de": ("https://basketball.de/feed/", {"BBL"}), "Gigantes": ("https://www.gigantes.com/feed/", {"ACB", "EL", "EC"}), "Solobasket": ("https://www.solobasket.com/rss.xml", {"ACB", "EL", "EC"}), "Piratas del Basket": ("https://www.piratasdelbasket.net/feed/", {"ACB", "EL", "EC"}),
          "BasketNews": ("https://basketnews.com/rss", {"EL", "EC", "ACB", "BBL"}), "Sportando": ("https://sportando.basketball/en/feed/", {"EL", "EC", "ACB", "BBL"})}
MAL = re.compile(r"\b(verletz\w*|fallt aus|fallen aus|ausfall\w*|ausgefallen|fehlt|fehlen|verzichten|angeschlagen|fraglich|erkrankt\w*|krankheit\w*|grippe\w*|muskelfaser\w*|banderriss|reha|lesi\w+|baja|bajas|baixa|baixes|es duda|ser duda|son duda|molestias|esguince|rotura|no podra\w*|infortun\w*|indisponib\w*|lesion\w*|acciacc\w*|injur\w+|ruled out|sidelined|questionable|doubtful|will miss|traum\w*|nezais\w*|accidentat\w*|blesse\w*|forfait)\b")
BIEN = re.compile(r"\b(ausgefoult\w*|foulout|jugo \d+|anoto|eliminad\w*|zuruck\w*|comeback\w*|wieder fit|ruckkehr\w*|recuperad\w*|vuelve\w*|vuelta|regres\w+|reaparec\w*|torna\w*|rientr\w*|recuperat\w*|returns?|returned|is back|cleared|sugrizo|revine|retour|nachverpflicht\w*|vertrag\w*|ficha\w*|signs?|signed)\b")
simple = lambda s: espn.norme(s) if s else ""
def plat(s):
    import unicodedata; return re.sub(r"[^a-z0-9.!?;\n ]", " ", "".join(c for c in unicodedata.normalize("NFKD", s.replace("ß", "ss").replace("ø", "o").replace("ł", "l")) if not unicodedata.combining(c)).lower())


def page(u, n=600000):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=15); return r.read(n).decode("utf-8", "ignore")


REGLES = {}
def permis(u):
    b = "/".join(u.split("/")[:3])
    if b not in REGLES:
        try: t = page(b + "/robots.txt")
        except urllib.error.HTTPError as e: t = "" if e.code in (404, 410) else None
        except Exception: raise RuntimeError("injoignable")
        if t is not None and re.search(r"(?im)^user-agent:\s*(claudebot|gptbot|anthropic-ai)", t): t = None
        REGLES[b] = t and urllib.robotparser.RobotFileParser() if t else t
        if t: REGLES[b].parse(t.splitlines())
    r = REGLES[b]; return False if r is None else True if r == "" else r.can_fetch(UA, u)


def s_euroligue():
    """[(nom, niveau, détail)] ; « Uncertain » pour simple choix de l'entraîneur ignoré ; Doubtful = incertain"""
    if not permis("https://basketnews.com/rss"): raise RuntimeError("refus")
    u = html.unescape(re.search(r"<link>\s*([^<\s]*euroleague-injury-report[^<\s#]*)", page("https://basketnews.com/rss")).group(1))
    t = html.unescape(re.sub("<[^>]+>", "|", re.sub(r"(?s)<(script|style).*?</\1>", "", page(u, 3000000)))); C = [c.strip() for c in t.split("|") if c.strip()]; R = []
    for i in range(len(C) - 4):
        if C[i] not in ("PG", "SG", "SF", "PF", "C") or not C[i + 3].startswith("Round"): continue
        nom, s, mot = C[i + 1], C[i + 2].lower(), C[i + 4]; choix = "coach" in mot.lower() and not re.search(r"injur|ill|surg|ankle|knee|muscle|hamstring|back|calf|groin", mot.lower())
        if s in ("uncertain", "doubtful") and not choix: R.append((nom, 1, MOTIF(mot)))
        elif s == "out": R.append((nom, 2, MOTIF(mot)))
    if len(R) < 15: raise RuntimeError("page illisible")
    return R


FR = (("concussion", "commotion"), ("hamstring", "ischio"), ("achilles", "tendon d'Achille"), ("ankle", "cheville"), ("knee", "genou"), ("meniscus", "ménisque"), ("calf", "mollet"), ("groin", "adducteurs"), ("back", "dos"), ("shoulder", "épaule"), ("thumb", "pouce"), ("finger", "doigt"), ("foot", "pied"), ("hand", "main"), ("wrist", "poignet"), ("elbow", "coude"),
      ("hip", "hanche"), ("quad", "quadriceps"), ("ill", "malade"), ("flu", "malade"), ("covid", "malade"), ("suspen", "suspendu"), ("regist", "pas inscrit"), ("roster", "pas inscrit"), ("personal", "raisons personnelles"), ("injury management", "ménagé"), ("muscle", "muscle"), ("coach", "choix de l'entraîneur"), ("surg", "opéré"), ("injur", "blessé"))
MOTIF = lambda t: next((f for e, f in FR if re.search(r"\b" + e, t.lower())), "")


def articles(u, vus):
    """[(adresse, date, texte)] des 3 derniers jours, pas encore lus"""
    if not permis(u): return None
    t, R, lim = page(u, 3000000), [], datetime.now(timezone.utc) - timedelta(days=JOURS); net = lambda x: re.sub(r"[ \t]+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"</(p|li|h\d|div|td)>|<br ?/?>", "\n", re.sub(r"(?s)<(script|style|nav|footer|header).*?</\1>", " ", x))))
    if "<item" in t:
        for x in re.findall(r"(?s)<item.*?</item>", t)[:40]:
            x = re.sub(r"(?s)<!\[CDATA\[(.*?)\]\]>", r"\1", x); a = re.search(r"<link>\s*([^<\s]+)", x); d = re.search(r"<pubDate>\s*([^<]+?)\s*<", x)
            try: d = parsedate_to_datetime(d.group(1)); d = d if d.tzinfo else d.replace(tzinfo=timezone.utc)
            except Exception: continue
            if not a or d < lim or a.group(1) in vus: continue
            txt = net(html.unescape(x))
            if len(txt) < 900 and permis(a.group(1)) and u not in [p[0] for p in PRESSE.values()]:      # fil du club avec un résumé seulement : ouvrir l'article
                try: txt += "\n" + net(html.unescape(page(a.group(1))))
                except Exception: pass
            R.append((a.group(1), d, txt))
        return R
    b = "/".join(u.split("/")[:3]); L = []
    for h, txt in re.findall(r'(?s)<a [^>]*href="([^"#]+)"[^>]*>(.*?)</a>', t):
        h = urllib.parse.urljoin(u, html.unescape(h)); titre = re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", txt)).strip()
        if h.startswith(b) and len(h) > len(b) + 20 and h not in L and (len(titre) > 25 or re.search(r"news|noticia|actual|notizie", h)): L.append(h)
    for h in [h for h in L if h not in vus][:10]:
        if not permis(h): continue
        try: x = page(h)
        except Exception: continue
        d = re.search(r'(?:published_time"[^>]*content="|datePublished"\s*:\s*"|<time[^>]*datetime=")(\d{4}-\d\d-\d\d)', x)
        d = datetime.fromisoformat(d.group(1)).replace(tzinfo=timezone.utc) + timedelta(hours=12) if d else None
        if d is None:
            q = re.search(r"\b(\d{1,2})[./-](\d{1,2})[./-](20\d\d)\b", re.sub("<[^>]+>", " ", x))
            try: d = datetime(int(q.group(3)), int(q.group(2)), int(q.group(1)), 12, tzinfo=timezone.utc)
            except Exception: d = None
        R.append((h, d or lim - timedelta(days=1), net(html.unescape(x)) if d and d >= lim else ""))
    return R


def chercher(txt, joueurs, club):
    """joueurs = [(nom, équipe)] ; nom entier, ou nom de famille seul sur le site de son club s'il n'y en a qu'un"""
    fam = {}
    for n, e in joueurs: fam.setdefault(plat(n).split()[-1] if plat(n).split()[-1] not in ("jr", "ii", "iii") else plat(n).split()[-2], []).append(n)
    R = {}
    for p in re.split(r"[.!?;\n]+", plat(txt)):
        m = MAL.search(p)
        if not m or BIEN.search(p) or len(p) > 500: continue
        for n, e in joueurs:
            q = re.sub(r"\s+", " ", plat(n)).strip(); f = next(k for k, v in fam.items() if n in v)
            if re.search(r"\b" + re.escape(q) + r"\b", re.sub(r"\s+", " ", p)) or club == e and len(f) > 3 and len(fam[f]) == 1 and re.search(r"\b" + re.escape(f) + r"\b", p): R[n] = (e, m.group(0), re.sub(r"\s+", " ", p).strip())
    return R


def passer(d, venir, heures=5, montrer=False):
    """rend les nouvelles « à vérifier » : [(match, joueur, équipe, site, date)] ; tient 27/presse.json"""
    now = datetime.now(timezone.utc); lit = lambda n, v: json.loads((d / n).read_text()) if (d / n).exists() else v; P = lit("presse.json", {"vus": {}, "lu": {}, "sites": {}}); fic = {"LNB": "lnb", "BBL": "bbl", "ACB": "acb", "EL": "el", "EC": "ec"}
    M = [m for m in venir if m.get("ligue") in fic and datetime.fromisoformat(m["tipoff_utc"].replace("Z", "+00:00")) < now + timedelta(hours=heures)]; J, ou = [], {}
    for m in M:
        for j in lit(fic[m["ligue"]] + "_profils.json", {"joueurs": []})["joueurs"]:
            g = [x[2] for x in j.get("g", [])[-10:] if x[2] > 0]
            if j["equipe"] in m["equipes"] and g and sum(g) / len(g) >= 8: J.append((j["nom"], j["equipe"])); ou[j["nom"], j["equipe"]] = m
    S = [(e, CLUBS[e], e) for m in M for e in m["equipes"] if e in CLUBS] + [(n, u, None) for n, (u, L) in PRESSE.items() if L & {m["ligue"] for m in M}]
    S = [s for s in {s[1]: s for s in S}.values() if P["lu"].get(s[1], "") < f"{now - timedelta(minutes=14):%Y-%m-%dT%H:%MZ}"]
    def un(s):
        try: return s, articles(s[1], P["vus"])
        except Exception as e: return s, str(e)[:30] if isinstance(e, RuntimeError) else type(e).__name__
    with ThreadPoolExecutor(8) as ex: T = list(ex.map(un, S))
    for (nom, u, club), A in T:
        P["lu"][u] = f"{now:%Y-%m-%dT%H:%MZ}"; P["sites"][nom] = "refuse les robots" if A is None else "ok" if isinstance(A, list) else f"panne ({A})"
        if not isinstance(A, list): continue
        for a, quand, txt in A:
            H = chercher(txt, [x for x in J if club is None or x[1] == club], club); P["vus"][a] = {"d": f"{quand:%Y-%m-%d}", "vu": f"{now:%Y-%m-%d}", "h": [[n, e, mot, nom] for n, (e, mot, _) in H.items()]}
            if montrer:
                for n, (e, mot, p) in H.items(): print(f"{nom} {quand:%d/%m} | {n} ({e}) | {mot} | …{p[max(0, p.find(mot) - 90):p.find(mot) + 110]}…")
    vieux = f"{now - timedelta(days=JOURS + 4):%Y-%m-%d}"; P["vus"] = {a: v for a, v in P["vus"].items() if v["vu"] >= vieux}
    (d / "presse.json").write_text(json.dumps(P, ensure_ascii=False, separators=(",", ":"))); R = {}
    for v in P["vus"].values():
        for n, e, mot, site in v["h"]:
            m = ou.get((n, e))
            if m and v["d"] >= f"{now - timedelta(days=JOURS):%Y-%m-%d}" and v["d"] > R.get((n, e), ("",) * 5)[4]: R[n, e] = (m, n, e, "site du club" if site == e else site, v["d"])
    return [*R.values()]


if __name__ == "__main__":
    import tempfile, shutil
    d = Path(tempfile.mkdtemp()); [shutil.copy(f, d) for f in (Path(sys.argv[1]) / "27").glob("*_profils.json")]; B = json.loads((Path(sys.argv[1]) / "27/betclic.json").read_text())
    try: E = s_euroligue(); print("EUROLIGUE", len(E), E[:4])
    except Exception as e: print("EUROLIGUE", type(e).__name__, e)
    V = [m for m in B["matchs"] if m["tipoff_utc"] > f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%MZ}"]; R = passer(d, V, int(sys.argv[2]) if len(sys.argv) > 2 else 14, True)
    print(len(R), "à vérifier"); print(json.loads((d / "presse.json").read_text())["sites"])
