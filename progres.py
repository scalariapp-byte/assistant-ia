"""Progression du travail des IA, partagée entre programmes : l'app la montre en haut de toutes ses pages,
même quand c'est Claude qui fait tourner les IA sur une copie d'essai.

  py progres.py 40 "Claude teste la page"     Claude écrit lui-même où il en est
  py progres.py 100 "Essai terminé"
"""
import json
import os
import sys
import threading
import time

FICHIER = os.path.join(os.path.expanduser("~"), ".assistant-ia", "progres.json")
QUI = os.environ.get("ASSISTANT_QUI", "")        # « Claude » quand c'est lui qui lance une copie de l'app


def ecrire(pct, detail, qui="", fini=False, dure=20):
    try:
        os.makedirs(os.path.dirname(FICHIER), exist_ok=True)
        tmp = FICHIER + f".{os.getpid()}"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"pct": int(pct), "detail": str(detail)[:160], "qui": qui, "fini": fini, "jusque": time.time() + dure}, f, ensure_ascii=False)
        os.replace(tmp, FICHIER)
    except OSError:
        pass


def lire():
    try:
        with open(FICHIER, encoding="utf-8") as f:
            p = json.load(f)
        return p if time.time() < p["jusque"] else {}
    except (OSError, ValueError, KeyError):
        return {}


def suivre(mission, avancement, qui=""):
    """Pendant une mission : écrit où elle en est toutes les 2 secondes."""
    qui = qui or QUI

    def boucle():
        time.sleep(1)
        while mission["etat"] in ("en cours", "question"):
            a = avancement(mission)
            if a:
                ecrire(a["pct"], a["detail"], qui)
            time.sleep(2)
        ecrire(100, {"fini": "Mission terminée", "arrêté": "Mission arrêtée"}.get(mission["etat"], "Mission arrêtée par une erreur"), qui, True, 90)
    threading.Thread(target=boucle, daemon=True).start()


if __name__ == "__main__":
    n = int(sys.argv[1])
    ecrire(n, " ".join(sys.argv[2:]) or "travail en cours", "Claude", n >= 100, 90 if n >= 100 else 600)
