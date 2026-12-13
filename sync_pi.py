#!/usr/bin/env python3
"""Échange des nouvelles fiches du journal entre le Lenovo et le PC Windows, via le Pi 5 (boîte aux lettres).

Chaque PC dépose ses nouvelles fiches sur le Pi (~/assistant-boite/vers-<autre>/). L'autre PC, dès qu'il est
allumé, les récupère, les ajoute à son journal, puis les efface du Pi. Même fichier sur les deux PC.
  python3 sync_pi.py        un échange (envoi puis réception)
Lancé toutes les 2 min par serveur.py (Lenovo) et lancer.py (Windows).
"""
import json
import os
import subprocess
import time

import journal

PI = os.environ.get("ASSISTANT_PI", "")      # ex. utilisateur@adresse-du-pi ; vide = pas d'échange
MOI = "windows" if os.name == "nt" else "lenovo"
AUTRE = "lenovo" if MOI == "windows" else "windows"
ETAT = os.path.join(journal.DOSSIER, "journal", "sync-etat.json")
COPIE = 444          # fiches communes aux deux PC au moment de la copie : jamais renvoyées


def ssh(cmd, entree=None):
    """Action de la boîte aux lettres du Pi (~/assistant-boite/boite.sh : deposer, liste, lire, effacer)."""
    cle = os.path.expanduser("~/.ssh/boite_pi")          # Lenovo : clé limitée à la boîte aux lettres
    opts = ["-i", cle, "-o", "IdentitiesOnly=yes"] if os.path.isfile(cle) else []
    return subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", *opts, PI, "assistant-boite/boite.sh " + cmd], input=entree,
                          capture_output=True, text=True, encoding="utf-8", timeout=60)


def uid(f):
    return f.get("uid") or f"{MOI}-{f['id']}"


def lire_etat(fiches):
    try:
        with open(ETAT, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"envoyes": [uid(f) for f in fiches if f["id"] <= COPIE]}


def projets():
    try:
        import guide
        return {x["id"]: x for x in guide.charger()}
    except Exception:
        return {}


def envoyer(fiches, etat):
    """Envoie les nouvelles fiches des projets partagés (bouton « Partagé avec l'autre PC » de chaque projet).
    Les fiches d'un projet non partagé attendent : elles partiront si on le partage plus tard."""
    deja, pr = set(etat["envoyes"]), projets()
    partage = lambda f: pr.get(f.get("projet") or "accueil", {}).get("partage") is not False
    liste = [dict(f, uid=uid(f), pc=MOI) for f in fiches if uid(f).startswith(MOI + "-") and uid(f) not in deja and partage(f)]
    if not liste:
        return 0
    ids = {f.get("projet") or "accueil" for f in liste}
    cles = ("id", "nom", "objectif", "choix", "date", "dossier", "parent")
    paquet = {"fiches": liste, "projets": [{k: pr[i][k] for k in cles if k in pr[i]} for i in ids if i in pr]}
    nom = f"{int(time.time() * 1000)}-{MOI}.json"
    r = ssh(f"deposer {AUTRE} {nom}", json.dumps(paquet, ensure_ascii=False))
    if r.returncode != 0 or r.stdout.strip() != "ok":      # pas confirmé par le Pi : on réessaiera
        return 0
    etat["envoyes"] += [p["uid"] for p in liste]
    return len(liste)


def ajouter_projets(liste):
    """Projets reçus de l'autre PC : créés ici s'ils n'existent pas (sans leurs conversations)."""
    try:
        import guide
        with guide.verrou:
            p = guide.charger()
            connus = {x["id"] for x in p}
            nouveaux = [dict(x, conv=[], partage=True) for x in liste if isinstance(x, dict) and x.get("id") and x["id"] not in connus]
            if nouveaux:
                guide.sauver(p + nouveaux)
    except Exception:
        pass


def recevoir():
    r = ssh(f"liste {MOI}")
    total = 0
    noms = r.stdout.split() if r.returncode == 0 else []
    for nom in sorted(n for n in noms if n.endswith(".json") and "/" not in n):
        c = ssh(f"lire {MOI} {nom}")
        try:
            paquet = json.loads(c.stdout) if c.returncode == 0 else None
        except ValueError:
            paquet = None
        if isinstance(paquet, dict):           # format avec les projets
            ajouter_projets(paquet.get("projets") or [])
            paquet = paquet.get("fiches")
        if not isinstance(paquet, list):
            continue
        fiches = journal.charger()
        connus = {uid(f) for f in fiches}
        nid = max([f["id"] for f in fiches] or [0])
        for p in paquet:
            if not isinstance(p, dict) or p.get("uid") in connus:
                continue
            nid += 1
            p["id"] = nid                      # nouveau numéro ici ; uid garde l'origine (pas de doublon)
            fiches.append(p)
            connus.add(p["uid"])
            total += 1
        journal.sauver(fiches)
        ssh(f"effacer {MOI} {nom}")           # reçu : effacé du Pi
    return total


def echanger():
    fiches = journal.charger()
    etat = lire_etat(fiches)
    envoyees = envoyer(fiches, etat)
    with open(ETAT + ".tmp", "w", encoding="utf-8") as f:
        json.dump(etat, f)
    os.replace(ETAT + ".tmp", ETAT)
    return envoyees, recevoir()


def boucle(intervalle=120):
    if not PI:
        return
    while True:
        try:
            echanger()
        except Exception:
            pass
        time.sleep(intervalle)


if __name__ == "__main__":
    e, r = echanger()
    print(f"{e} fiche(s) envoyée(s) au Pi, {r} reçue(s)")
