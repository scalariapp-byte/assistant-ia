"""Le « cerveau » des IA : un carnet de leçons apprises (erreurs à éviter, astuces qui marchent), gardé dans cerveau.json.
Avant chaque mission, l'IA relit les leçons qui concernent son travail ; après, elle note ce qu'elle a appris.
C'est du texte : aucune mémoire (RAM) en plus, juste quelques lignes ajoutées à sa consigne."""
import difflib
import json
import os
import re
import threading
import time

FICHIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cerveau.json")
MAXI = 300
_verrou = threading.Lock()
VIDES = set("le la les un une des de du d l et ou a à au aux en dans sur pour par avec sans ce cette ces qui que quoi "
            "est sont il elle on ne pas plus se sa son ses leur leurs je tu nous vous y faire fait".split())


def _lire():
    try:
        with open(FICHIER, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def _ecrire(l):
    with open(FICHIER, "w", encoding="utf-8") as f:
        json.dump(l, f, ensure_ascii=False, indent=1)


def _mots(t):
    return {m for m in re.findall(r"[a-zàâçéèêëîïôûùüÿœ0-9_]{3,}", str(t).lower()) if m not in VIDES}


def liste():
    return sorted(_lire(), key=lambda x: (x["sujet"], -x.get("fois", 1)))


def ajouter(texte, sujet="general", source="ia"):
    """Ajoute une leçon ; si une presque pareille existe, elle est renforcée au lieu d'être recopiée."""
    texte = re.sub(r"\s+", " ", str(texte)).strip(" -•*")[:300]
    if len(texte) < 12:
        return "Leçon trop courte."
    with _verrou:
        l = _lire()
        for x in l:
            if x["sujet"] == sujet and difflib.SequenceMatcher(None, x["texte"].lower(), texte.lower()).ratio() > 0.8:
                x["fois"] = x.get("fois", 1) + 1
                x["date"] = time.strftime("%Y-%m-%d")
                _ecrire(l)
                return "Leçon déjà connue : renforcée."
        l.append({"id": f"{int(time.time() * 1000)}", "texte": texte, "sujet": sujet, "source": source, "fois": 1,
                  "date": time.strftime("%Y-%m-%d")})
        if len(l) > MAXI:                                       # on oublie les leçons les moins utiles et les plus vieilles
            l.sort(key=lambda x: (x.get("fois", 1), x["date"]))
            l = l[len(l) - MAXI:]
        _ecrire(l)
    return "Leçon retenue."


def supprimer(i):
    with _verrou:
        _ecrire([x for x in _lire() if x["id"] != i])


def pertinentes(mission, sujets, n=12):
    """Les leçons qui concernent ce travail : même sujet (outil), puis mots en commun avec la mission."""
    m, sujets = _mots(mission), set(sujets) | {"general"}
    notes = []
    for x in _lire():
        if x["sujet"] == "vitesse":                          # leçons de vitesse : données à part, à l'IA concernée (suivi.py)
            continue
        s = (3 if x["sujet"] in sujets and x["sujet"] != "general" else 2 if x["sujet"] == "general" else 0)
        s += len(m & _mots(x["texte"])) * 0.5 + min(x.get("fois", 1), 5) * 0.3 + (2 if x["source"] == "toi" else 0)
        if s >= 1.5 or (x["sujet"] in sujets and x["sujet"] != "general"):
            notes.append((s, x))
    return [x for _, x in sorted(notes, key=lambda p: -p[0])[:n]]


def consigne(mission, sujets, n=12):
    l = pertinentes(mission, sujets, n)
    if not l:
        return ""
    return ("\n\nLeçons apprises lors des missions précédentes (respecte-les, elles évitent des erreurs déjà faites) :\n"
            + "\n".join(f"- {x['texte']}" for x in l))
