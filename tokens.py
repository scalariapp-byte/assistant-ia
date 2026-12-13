#!/usr/bin/env python3
"""Compteur de tokens Claude Code (pour l'app Journal, vue « Tokens »).

Lit tout seul les transcriptions de Claude Code (~/.claude/projects/**/*.jsonl, sous-agents compris),
compte chaque appel au modèle une seule fois (même identifiant de message = même appel) et fait les totaux :
par jour, par modèle, par conversation, par projet de l'accueil.
Un cache (journal/tokens-cache.json) évite de relire les fichiers qui n'ont pas changé.

« Poids » = coût relatif d'un appel, en tokens d'entrée équivalents, avec les rapports de prix d'Anthropic :
entrée ×1, écriture de cache ×1,25 (5 min) ou ×2 (1 h), lecture de cache ×0,1, sortie ×5.
C'est ce poids, plus que le total brut, qui fait monter le quota.

Usage : python3 tokens.py            → résumé texte
        python3 tokens.py --json     → toutes les données (ce que lit /api/tokens)
"""
import calendar
import glob
import json
import os
import re
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
SOURCES = os.path.expanduser("~/.claude/projects")
CACHE = os.path.join(ICI, "journal", "tokens-cache.json")
PROJETS = os.path.join(ICI, "journal", "projets.json")
QUOTA_CONV = os.path.join(ICI, "journal", "quota-conversations.json")   # % de quota mesuré par conversation (serveur.py)


def lire_json(chemin):
    try:
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}
VERSION = 2


def lire_fichier(chemin):
    """Une transcription → (lignes d'appels, titre). Ligne = [id, ts, modèle, entrée, écr5m, écr1h, lecture, sortie, session]."""
    appels, vus, titre = [], set(), ""
    with open(chemin, encoding="utf-8", errors="replace") as f:
        for l in f:
            if not titre and '"type":"user"' in l.replace(" ", ""):
                try:
                    e = json.loads(l)
                    c = e.get("message", {}).get("content")
                    if isinstance(c, list):
                        c = " ".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")
                    if isinstance(c, str):      # on enlève les blocs ajoutés automatiquement (<system-reminder>, <guide>...)
                        c = re.sub(r"<([a-z_-]+)[^>]*>.*?</\1>", " ", c, flags=re.S)
                        if c.strip() and not c.lstrip().startswith("<"):
                            titre = " ".join(c.split())[:120]
                except ValueError:
                    pass
            if '"usage"' not in l:
                continue
            try:
                e = json.loads(l)
            except ValueError:
                continue
            m = e.get("message") or {}
            u, mid = m.get("usage"), m.get("id")
            if e.get("type") != "assistant" or not isinstance(u, dict) or not mid or mid in vus:
                continue
            modele = m.get("model") or "?"
            if modele.startswith("<"):        # messages synthétiques (erreurs locales) : pas un vrai appel
                continue
            vus.add(mid)
            cc = u.get("cache_creation") or {}
            ecr = u.get("cache_creation_input_tokens") or 0
            e1h = cc.get("ephemeral_1h_input_tokens") or 0
            try:
                ts = calendar.timegm(time.strptime(e["timestamp"][:19], "%Y-%m-%dT%H:%M:%S"))
            except (KeyError, ValueError):
                ts = int(os.path.getmtime(chemin))
            appels.append([mid, ts, modele, u.get("input_tokens") or 0, max(ecr - e1h, 0), e1h,
                           u.get("cache_read_input_tokens") or 0, u.get("output_tokens") or 0, e.get("sessionId") or ""])
    return appels, titre


def charger_tout():
    try:
        with open(CACHE, encoding="utf-8") as f:
            cache = json.load(f)
        if cache.get("v") != VERSION:
            cache = {}
    except (OSError, ValueError):
        cache = {}
    fichiers = cache.get("fichiers", {})
    neufs, change = {}, False
    for chemin in glob.glob(os.path.join(SOURCES, "**", "*.jsonl"), recursive=True):
        try:
            st = os.stat(chemin)
        except OSError:
            continue
        sig = [int(st.st_mtime), st.st_size]
        ancien = fichiers.get(chemin)
        if ancien and ancien["sig"] == sig:
            neufs[chemin] = ancien
            continue
        try:
            appels, titre = lire_fichier(chemin)
        except OSError:
            continue
        neufs[chemin] = {"sig": sig, "appels": appels, "titre": titre}
        change = True
    if change or len(neufs) != len(fichiers):
        try:
            tmp = CACHE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"v": VERSION, "fichiers": neufs}, f, separators=(",", ":"))
            os.replace(tmp, CACHE)
        except OSError:
            pass
    return neufs


def poids(a):
    return a[3] + a[4] * 1.25 + a[5] * 2 + a[6] * 0.1 + a[7] * 5


def nom_modele(m):
    m = m.replace("claude-", "")
    for fam in ("opus", "sonnet", "haiku", "fable"):
        if fam in m:
            v = m.replace(fam, "").strip("-").split("-")
            v = ".".join(x for x in v[:2] if x.isdigit() and len(x) < 3)
            return f"{fam.capitalize()} {v}".strip()
    return m


def durees(pause=300):
    t = {}
    for d in charger_tout().values():
        for a in d["appels"]:
            t.setdefault(a[8], set()).add(a[1])
    return {k: sum(b - a for a, b in zip(sorted(v), sorted(v)[1:]) if b - a < pause) for k, v in t.items()}


def calculer(jours=30):
    fichiers = charger_tout()
    titres, appels, vus, essais = {}, [], set(), set()
    for chemin, d in fichiers.items():
        sess = os.path.splitext(os.path.basename(chemin))[0]
        if os.path.relpath(chemin, SOURCES).startswith("-tmp"):   # lancées depuis /tmp : mes essais de mesure
            essais.update(a[8] for a in d["appels"])
        if d["titre"] and "/subagents/" not in chemin:
            titres.setdefault(sess, d["titre"])
        for a in d["appels"]:
            if a[0] not in vus:          # une conversation reprise recopie les anciens messages : on ne compte qu'une fois
                vus.add(a[0])
                appels.append(a)
    appels.sort(key=lambda a: a[1])

    # projets de l'accueil : session → projet, et les titres connus
    sess_projet, noms_projets = {}, {"__essais": "Essais de mesure"}
    try:
        with open(PROJETS, encoding="utf-8") as f:
            for p in json.load(f):
                noms_projets[p["id"]] = p.get("nom") or p["id"]
                for c in p.get("conv", []):
                    sess_projet[c["id"]] = p["id"]
                    if c.get("titre"):
                        titres[c["id"]] = c["titre"]
    except (OSError, ValueError, KeyError):
        pass

    vide = lambda: {"appels": 0, "entree": 0, "ecriture": 0, "lecture": 0, "sortie": 0, "poids": 0.0}

    def ajouter(t, a):
        t["appels"] += 1
        t["entree"] += a[3]
        t["ecriture"] += a[4] + a[5]
        t["lecture"] += a[6]
        t["sortie"] += a[7]
        t["poids"] += poids(a)

    maintenant = time.time()
    auj = time.strftime("%Y-%m-%d")
    total, aujourdhui, semaine = vide(), vide(), vide()
    par_jour, par_modele, par_sess, par_projet, par_heure = {}, {}, {}, {}, {}
    for a in appels:
        jour = time.strftime("%Y-%m-%d", time.localtime(a[1]))
        ajouter(total, a)
        if jour == auj:
            ajouter(aujourdhui, a)
            h = time.localtime(a[1]).tm_hour
            ajouter(par_heure.setdefault(h, vide()), a)
        if maintenant - a[1] < 7 * 86400:
            ajouter(semaine, a)
        ajouter(par_jour.setdefault(jour, vide()), a)
        ajouter(par_modele.setdefault(nom_modele(a[2]), vide()), a)
        s = par_sess.setdefault(a[8], {**vide(), "debut": a[1], "fin": a[1], "modeles": {}})
        ajouter(s, a)
        s["fin"] = a[1]
        s["modeles"][nom_modele(a[2])] = s["modeles"].get(nom_modele(a[2]), 0) + 1
        s["contexte_max"] = max(s.get("contexte_max", 0), a[3] + a[4] + a[5] + a[6])
        pj = sess_projet.get(a[8], "__essais" if a[8] in essais else "")
        ajouter(par_projet.setdefault(pj, vide()), a)

    # les N derniers jours, même vides, pour un graphique régulier
    serie = []
    for i in range(jours - 1, -1, -1):
        j = time.strftime("%Y-%m-%d", time.localtime(maintenant - i * 86400))
        t = par_jour.get(j, vide())
        serie.append({"jour": j, **t, "par_appel": round((t["entree"] + t["ecriture"] + t["lecture"]) / t["appels"]) if t["appels"] else 0})

    convs = []
    for sid, s in par_sess.items():
        convs.append({"id": sid, "titre": (titres.get(sid) or "(sans titre)") if sid in sess_projet else "Conversation non connectée", "essai": sid in essais,
                      "projet": noms_projets.get(sess_projet.get(sid, "__essais" if sid in essais else ""), ""),
                      "modele": max(s["modeles"], key=s["modeles"].get), **{k: v for k, v in s.items() if k != "modeles"},
                      "par_appel": round((s["entree"] + s["ecriture"] + s["lecture"]) / s["appels"]) if s["appels"] else 0})
    convs.sort(key=lambda c: -c["fin"])
    parts = lire_json(QUOTA_CONV)
    for c in convs:
        c["quota"] = parts.get(c["id"], {})

    arr = lambda d: {k: (round(v) if isinstance(v, float) else v) for k, v in d.items()}
    return {
        "maj": int(maintenant),
        "fichiers": len(fichiers),
        "total": arr(total), "aujourdhui": arr(aujourdhui), "semaine": arr(semaine),
        "jours": [arr(x) for x in serie],
        "heures": [arr({"heure": h, **par_heure.get(h, vide())}) for h in range(24)],
        "modeles": sorted(({"nom": k, **arr(v)} for k, v in par_modele.items()), key=lambda x: -x["poids"]),
        "projets": sorted(({"nom": noms_projets.get(k, "Hors projet") if k else "Hors projet", **arr(v)} for k, v in par_projet.items()), key=lambda x: -x["poids"]),
        "conversations": [arr(c) for c in convs[:150]],
        "quota": lire_json(os.path.join(ICI, "quota.json")),
        "debut": appels[0][1] if appels else 0,
    }


def lisible(n):
    n = float(n)
    for s, d in (("G", 1e9), ("M", 1e6), ("k", 1e3)):
        if abs(n) >= d:
            return f"{n / d:.1f} {s}".replace(".", ",")
    return str(int(n))


if __name__ == "__main__":
    r = calculer()
    if "--json" in sys.argv:
        print(json.dumps(r, ensure_ascii=False))
        sys.exit()
    for nom, t in (("Aujourd'hui", r["aujourdhui"]), ("7 jours", r["semaine"]), ("Total", r["total"])):
        print(f"{nom:12} {t['appels']:6} appels · entrée {lisible(t['entree'])} · cache écrit {lisible(t['ecriture'])} · "
              f"cache lu {lisible(t['lecture'])} · sortie {lisible(t['sortie'])} · poids {lisible(t['poids'])}")
    print("Modèles :", ", ".join(f"{m['nom']} {lisible(m['poids'])}" for m in r["modeles"]))
