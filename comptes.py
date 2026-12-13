"""Plusieurs comptes Claude sur le même PC : chaque compte connecté est gardé (jeton de connexion + profil),
et on passe de l'un à l'autre sans se reconnecter. L'historique (~/.claude/projects) reste commun.
Utilisé par serveur.py : /api/comptes, /api/comptes/basculer, /api/comptes/ajouter.
"""
import json
import os
import shutil

PERSO = os.path.expanduser("~")
CRED = os.path.join(PERSO, ".claude", ".credentials.json")
PROFIL = os.path.join(PERSO, ".claude.json")
DOSSIER = os.path.join(PERSO, ".config", "accueil-comptes")


def _lire(chemin, defaut=None):
    try:
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defaut


def _ecrire(chemin, donnees, prive=False):
    tmp = chemin + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, indent=2)
    if prive:
        os.chmod(tmp, 0o600)
    os.replace(tmp, chemin)


def actuel():
    return (_lire(PROFIL, {}) or {}).get("oauthAccount") or {}


def enregistrer():
    """Garde une copie du compte connecté (appelé souvent : le jeton rafraîchi par Claude reste à jour)."""
    a = actuel()
    uid = a.get("accountUuid")
    if not uid or not os.path.exists(CRED):
        return None
    d = os.path.join(DOSSIER, uid)
    os.makedirs(d, mode=0o700, exist_ok=True)
    os.chmod(DOSSIER, 0o700)
    shutil.copyfile(CRED, os.path.join(d, "credentials.json"))
    os.chmod(os.path.join(d, "credentials.json"), 0o600)
    _ecrire(os.path.join(d, "compte.json"), a, prive=True)
    return uid


def liste():
    enregistrer()
    uid = actuel().get("accountUuid")
    res = []
    if os.path.isdir(DOSSIER):
        for n in sorted(os.listdir(DOSSIER)):
            a = _lire(os.path.join(DOSSIER, n, "compte.json"))
            if a:
                res.append({"id": n, "nom": a.get("displayName") or a.get("fullName") or "", "email": a.get("emailAddress", ""),
                            "offre": a.get("organizationType") or a.get("billingType") or "", "actif": n == uid})
    return res


def basculer(uid):
    src = os.path.join(DOSSIER, os.path.basename(uid))
    a = _lire(os.path.join(src, "compte.json"))
    if not a or not os.path.exists(os.path.join(src, "credentials.json")):
        return False
    enregistrer()
    tmp = CRED + ".tmp"
    shutil.copyfile(os.path.join(src, "credentials.json"), tmp)
    os.chmod(tmp, 0o600)
    os.replace(tmp, CRED)
    p = _lire(PROFIL, {}) or {}
    p["oauthAccount"] = a
    _ecrire(PROFIL, p)
    return True


def retirer(uid):
    uid = os.path.basename(uid)
    if uid == actuel().get("accountUuid"):
        return False
    shutil.rmtree(os.path.join(DOSSIER, uid), ignore_errors=True)
    return True


def infos(uid):
    import urllib.request
    jeton = (_lire(os.path.join(DOSSIER, os.path.basename(uid), "credentials.json"), {}) or {}).get("claudeAiOauth", {}).get("accessToken", "")
    res = {}
    for nom in ("profile", "usage"):
        r = urllib.request.Request("https://api.anthropic.com/api/oauth/" + nom, headers={"Authorization": "Bearer " + jeton, "anthropic-beta": "oauth-2025-04-20"})
        try:
            res[nom] = json.load(urllib.request.urlopen(r, timeout=8))
        except Exception:
            res[nom] = None
    return res
