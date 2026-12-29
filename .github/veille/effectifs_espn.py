"""Effectifs ESPN et blessures ESPN pour le moteur (19/12, point 9 de la section 8).

- fantomes(equipe, noms) : joueurs comptés par la base pour une équipe mais absents de son effectif ESPN
  actuel (joueurs échangés / coupés, « fantômes » du 18/12 : Murphy, Poole, Porter Jr., Gordon…).
- blessures() : statuts ESPN (« Out » relu avec son commentaire : questionable = incertain = présent).
- meme_joueur(a, b) : comparaison de noms tolérante (accents, points, Jr./III, correspondances
  de engine/noms_correspondances.json, puis nom de famille + initiale).
Sans réseau : renvoie None, le moteur continue sans ce garde-fou (message sur stderr).
"""
import json
import re
import unicodedata
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/"
SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}
try:
    CORR = {k: v for k, v in json.loads((HERE / "noms_correspondances.json").read_text()).items() if not k.startswith("_")}
except Exception:
    CORR = {}


def norme(nom):
    s = unicodedata.normalize("NFKD", nom or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[.'’`]", "", s).replace("-", " ")
    mots = [m for m in s.split() if m not in SUFFIXES]
    s = " ".join(mots)
    return CORR.get(s, s)


def meme_joueur(a, b):
    na, nb = norme(a), norme(b)
    if na == nb or sorted(na.split()) == sorted(nb.split()):
        return True
    pa, pb = na.split(), nb.split()
    # nom de famille identique + même initiale (Alexandre / Alex Sarr, Darius Acuff Jr.)
    return len(pa) >= 2 and len(pb) >= 2 and pa[-1] == pb[-1] and pa[0][0] == pb[0][0]


def _json(url):
    with urllib.request.urlopen(url, timeout=20) as r:
        return json.load(r)


_IDS = {}


def _ids():
    if not _IDS:
        d = _json(BASE + "teams")
        for t in d["sports"][0]["leagues"][0]["teams"]:
            _IDS[t["team"]["displayName"]] = t["team"]["id"]
        if "LA Clippers" in _IDS:
            _IDS.setdefault("Los Angeles Clippers", _IDS["LA Clippers"])
    return _IDS


def effectif(equipe):
    """Liste des noms de l'effectif ESPN actuel, ou None si indisponible / suspect (< 8 joueurs)."""
    try:
        i = _ids().get(equipe)
        if not i:
            return None
        noms = [a["displayName"] for a in _json(BASE + f"teams/{i}/roster").get("athletes", [])]
        return noms if len(noms) >= 8 else None
    except Exception:
        return None


def fantomes(equipe, noms):
    """Noms (de la base) qui ne sont PLUS dans l'effectif ESPN de l'équipe. None si effectif indisponible."""
    eff = effectif(equipe)
    if eff is None:
        return None
    return [n for n in noms if not any(meme_joueur(n, e) for e in eff)]


def categorie(statut, commentaire=""):
    """out / douteux / incertain / probable / None (même règle que betclic_lignes.categorie)."""
    s, c = (statut or "").lower(), (commentaire or "").lower()
    if s in ("out", "suspension"):
        if "doubtful" in c:
            return "douteux"
        if any(m in c for m in ("questionable", "game-time", "gametime", "game time", "probable")):
            return "incertain"
        return "out"
    if s == "doubtful":
        return "douteux"
    if s in ("questionable", "day-to-day", "game time decision", "gtd"):
        return "incertain"
    if s == "probable":
        return "probable"
    return None


def blessures():
    """[(équipe, joueur, catégorie, commentaire)] depuis ESPN, ou None si indisponible."""
    try:
        d = _json(BASE + "injuries")
    except Exception:
        return None
    res = []
    for eq in d.get("injuries", []):
        for b in eq.get("injuries", []):
            res.append((eq.get("displayName", ""), b["athlete"]["displayName"],
                        categorie(b.get("status", ""), b.get("shortComment", "")), b.get("shortComment", "")))
    return res
