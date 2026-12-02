"""Envoie l'alerte de 27/latest.json au sujet Firebase « effectifs » (secret FIREBASE_SA)."""
import json, os, subprocess, sys
import requests
from google.oauth2 import service_account
from google.auth.transport.requests import Request

def alerte(texte):
    try:
        return json.loads(texte).get("alerte")
    except ValueError:
        return None

neuve = alerte(open("27/latest.json").read())
if not neuve:
    sys.exit(print("Pas d'alerte."))
if os.environ.get("MANUEL") != "true":
    ancien = subprocess.run(["git", "show", "HEAD~1:27/latest.json"], capture_output=True, text=True).stdout
    if (alerte(ancien) or {}).get("id") == neuve["id"]:
        sys.exit(print("Alerte déjà envoyée."))
secret = os.environ.get("FIREBASE_SA", "").strip()
if not secret:
    sys.exit(print("Secret FIREBASE_SA absent : rien envoyé."))
info = json.loads(secret)
cred = service_account.Credentials.from_service_account_info(
    info, scopes=["https://www.googleapis.com/auth/firebase.messaging"])
cred.refresh(Request())
r = requests.post(f"https://fcm.googleapis.com/v1/projects/{info['project_id']}/messages:send",
                  headers={"Authorization": "Bearer " + cred.token}, timeout=20,
                  json={"message": {"topic": "effectifs",
                                    "notification": {"title": "Effectifs modifiés : actualiser M20",
                                                     "body": neuve["message"][:900]},
                                    "data": {"id": neuve["id"]},
                                    "android": {"priority": "HIGH", "ttl": "3600s",
                                                "notification": {"tag": "effectifs", "notification_count": 1}}}})
print(r.status_code, r.text[:300])
sys.exit(0 if r.ok else 1)
