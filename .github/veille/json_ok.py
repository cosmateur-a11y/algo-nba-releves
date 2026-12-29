"""29/12 20h35 : betclic.json publié avec des marques de conflit git (deux tâches au même moment), appli bloquée 7 minutes. Contrôle que tous les fichiers 27/*.json se lisent.
python3 json_ok.py DEPOT [--reparer] : sortie 1 si un fichier est illisible ; --reparer reprend sa dernière version lisible dans l'historique. Appelé avant chaque push (.git/hooks/pre-push, posé par installer.sh) et à chaque passage de la veille."""
import json, subprocess, sys
from pathlib import Path
D = Path(sys.argv[1]); mal = []
def lisible(t):
    try: json.loads(t); return True
    except ValueError: return False
for f in sorted((D / "27").glob("*.json")):
    if not lisible(f.read_text()): mal.append(f)
for f in mal[:]:
    if "--reparer" not in sys.argv: break
    g = lambda *a: subprocess.run(["git", "-C", str(D), *a], capture_output=True, text=True).stdout; n = f"27/{f.name}"
    for c in g("log", "--format=%h", "-30", "--", n).split():
        t = g("show", f"{c}:{n}")
        if t and lisible(t): f.write_text(t); mal.remove(f); print("RÉPARÉ", n, "depuis", c); break
print("ILLISIBLES :", [f.name for f in mal]) if mal else None
sys.exit(1 if mal else 0)
