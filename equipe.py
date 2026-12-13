#!/usr/bin/env python3
"""Équipe d'IA : IA locales (Ollama) installées en 1 clic, membres reliés en graphe, missions où elles discutent."""
import json
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.parse
import urllib.error
import urllib.request

import connecteurs
import morceaux
import outils_ia
import suivi

DOSSIER = os.path.dirname(os.path.abspath(__file__))
FICHIER = os.path.join(DOSSIER, "equipe.json")
EN_LIGNE = ("web", "site", "connecteur")       # outils coupés en mode hors ligne
API = "http://127.0.0.1:11434/api/"
OLLAMA = shutil.which("ollama") or os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Ollama", "ollama.exe")
SANS_FENETRE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
CATALOGUE = [
    {"nom": "flint-1.1:40b-a2b-q4_K_M", "taille": "≈ 24 Go", "desc": "Recommandée pour ton PC (64 Go) : rapide sur le processeur, très fiable avec les outils (SolidWorks, Internet)."},
    {"nom": "llama3.2", "taille": "≈ 2 Go", "desc": "Petite et rapide, bonne à tout faire."},
    {"nom": "qwen2.5", "taille": "≈ 4,7 Go", "desc": "Très bonne en français et pour réfléchir."},
    {"nom": "mistral", "taille": "≈ 4,1 Go", "desc": "IA française, bonne pour écrire."},
    {"nom": "gemma2", "taille": "≈ 5,4 Go", "desc": "De Google, bonne pour rédiger et résumer."},
    {"nom": "deepseek-r1", "taille": "≈ 4,7 Go", "desc": "Réfléchit longtemps avant de répondre."},
    {"nom": "qwen2.5-coder", "taille": "≈ 4,7 Go", "desc": "Spécialiste du code."},
    {"nom": "phi3", "taille": "≈ 2,2 Go", "desc": "Très légère, pour les petits PC."},
]
_etat = {"installation": "", "demarre": False, "telechargements": {}}
_mission = {"etat": "", "messages": [], "question": "", "qui": ""}
_reponse = threading.Event()
_stop = threading.Event()


def _api(chemin, corps=None, methode=None, timeout=5):
    req = urllib.request.Request(API + chemin, data=None if corps is None else json.dumps(corps).encode(),
                                 method=methode, headers={"Content-Type": "application/json"})
    return urllib.request.urlopen(req, timeout=timeout)


def _lire():
    try:
        with open(FICHIER, encoding="utf-8") as f:
            eq = json.load(f)
    except (OSError, ValueError):
        eq = {}
    for k, v in (("agents", []), ("liens", []), ("outils", []), ("branches", []), ("hors_ligne", False), ("sans_depart", [])):
        eq.setdefault(k, v)
    for a in eq["agents"]:                          # ancien format : connecteurs cochés dans la fiche -> nœuds Outils
        for i, nom in enumerate(a.pop("outils", None) or []):
            oid = f"o{a['id']}{i}"
            eq["outils"].append({"id": oid, "type": "connecteur", "connecteur": nom, "nom": nom.replace("claude.ai ", ""),
                                 "url": "", "appli": "", "x": a.get("x", 0) + i * 100, "y": a.get("y", 0) + 190})
            eq["branches"].append([oid, a["id"]])
    return eq


def _outils_de(eq, agent_id):
    ids = {o for o, a in eq["branches"] if a == agent_id}
    return [o for o in eq["outils"] if o["id"] in ids]


def _ecrire(eq):
    with open(FICHIER, "w", encoding="utf-8") as f:
        json.dump(eq, f, ensure_ascii=False, indent=1)
    return {"ok": True}


def _ordre(eq):
    ids = [a["id"] for a in eq["agents"]]
    avant = {i: {a for a, b in eq["liens"] if b == i and a in ids} for i in ids}
    ordre = []
    while len(ordre) < len(ids):
        prets = [i for i in ids if i not in ordre and not avant[i] - set(ordre)]
        ordre += prets or [next(i for i in ids if i not in ordre)]
    return ordre


def demarrer():
    _etat["demarre"] = True
    if os.path.exists(OLLAMA):
        # 3 demandes à la fois : les « aides » d'une IA travaillent en même temps (environ 1,8 fois plus de texte par seconde)
        env = dict(os.environ, OLLAMA_NUM_PARALLEL=os.environ.get("OLLAMA_NUM_PARALLEL", "3"))
        subprocess.Popen([OLLAMA, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=SANS_FENETRE, env=env)
        time.sleep(2)
    return {"ok": True}


_pc = {}


def _infos_pc():
    """Mémoire, processeur, carte graphique : pour dire si une IA est conseillée pour ce PC."""
    if _pc:
        return _pc
    import ctypes

    class M(ctypes.Structure):
        _fields_ = [("l", ctypes.c_ulong), ("c", ctypes.c_ulong), ("total", ctypes.c_ulonglong), ("libre", ctypes.c_ulonglong),
                    ("a", ctypes.c_ulonglong), ("b", ctypes.c_ulonglong), ("v", ctypes.c_ulonglong), ("w", ctypes.c_ulonglong), ("x", ctypes.c_ulonglong)]
    m = M()
    m.l = ctypes.sizeof(M)
    try:
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        ram = round(m.total / 1024 ** 3)
    except (AttributeError, OSError):
        ram = 0

    def ps(cmd):
        try:
            return subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True, timeout=20,
                                  encoding="utf-8", errors="replace", creationflags=SANS_FENETRE).stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            return ""
    cpu = ps("(Get-CimInstance Win32_Processor).Name")
    gpu = ps("(Get-CimInstance Win32_VideoController | Select-Object -First 1).Name")
    # Ollama n'utilise que les cartes NVIDIA récentes et certaines AMD (RX 6000/7000…) : une RX 580 ne sert pas
    utile = bool(re.search(r"NVIDIA|RTX|GTX|RX ?[679]\d{3}|Radeon Pro W[67]", gpu, re.I))
    _pc.update(ram=ram, cpu=re.sub(r"\s+", " ", cpu), gpu=gpu, gpu_utile=utile)
    return _pc


def etat():
    try:
        modeles = [{"nom": m["name"], "taille": round(m.get("size", 0) / 1e9, 1)} for m in json.load(_api("tags"))["models"]]
        lance = True
    except (OSError, ValueError, KeyError):
        modeles, lance = [], False
    if not lance and not _etat["demarre"] and os.path.exists(OLLAMA):
        threading.Thread(target=demarrer, daemon=True).start()
    eq = _lire()
    return {"ollama": {"installe": os.path.exists(OLLAMA), "lance": lance, "installation": _etat["installation"]},
            "modeles": modeles, "telechargements": _etat["telechargements"], "catalogue": CATALOGUE,
            "equipe": eq, "ordre": _ordre(eq), "mission": dict(_mission, pause=suivi.pause["jeu"]), "avance": suivi.avancement(_mission), "vitesses": {m["nom"]: suivi.vitesse(m["nom"]) for m in modeles}, "equipes": [{"nom": x["nom"], "ia": [a["nom"] for a in x["equipe"]["agents"]]} for x in _equipes()], "pc": _infos_pc(), "amelioration": _amelio,
            "memoire": {"ia": _en_memoire() if lance else [], "libre": _ram_libre(), "eco": eq.get("eco_ram", True)},
            "blender": __import__("blender").etat_apercu(), "essai": __import__("essai").etat(), "ecole": __import__("entrainement").ETAT}


def _installer_ollama():
    _etat["installation"] = "installation d'Ollama… (quelques minutes)"
    r = subprocess.run(["winget", "install", "-e", "--id", "Ollama.Ollama", "--silent", "--accept-package-agreements",
                        "--accept-source-agreements"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       creationflags=SANS_FENETRE)
    _etat["installation"] = "" if r.returncode == 0 else "échec : " + (r.stdout or r.stderr).strip()[-200:]
    demarrer()


_annuler = set()


def _telecharger(nom):
    t = _etat["telechargements"]
    debut = time.time()
    t[nom] = {"pct": 0, "status": "préparation…", "fait": 0, "total": 0, "vitesse": 0, "debut": debut}
    _annuler.discard(nom)
    totaux, faits, dernier = {}, {}, (debut, 0)
    try:
        with _api("pull", {"model": nom}, timeout=3600) as r:
            for l in r:
                if nom in _annuler:
                    raise InterruptedError
                d = json.loads(l)
                if d.get("error"):
                    raise ValueError(d["error"])
                if d.get("digest") and d.get("total"):
                    totaux[d["digest"]] = d["total"]
                    faits[d["digest"]] = d.get("completed", 0)
                fait, total = sum(faits.values()), sum(totaux.values())
                maintenant = time.time()
                vitesse = t[nom]["vitesse"]
                if maintenant - dernier[0] >= 1:
                    v = (fait - dernier[1]) / (maintenant - dernier[0])
                    vitesse = v if not vitesse else vitesse * 0.7 + v * 0.3
                    dernier = (maintenant, fait)
                statut = d.get("status", "")
                statut = {"pulling manifest": "préparation…", "verifying sha256 digest": "vérification…",
                          "writing manifest": "finition…", "success": "terminé"}.get(statut, "téléchargement" if statut.startswith("pulling") else statut)
                t[nom] = {"pct": int(100 * fait / total) if total else 0, "status": statut, "fait": fait, "total": total,
                          "vitesse": max(0, vitesse), "debut": debut}
        t.pop(nom, None)
    except InterruptedError:
        t.pop(nom, None)
    except (OSError, ValueError) as e:
        msg = str(e)
        if "newer version" in msg:
            msg = "il faut un Ollama plus récent"
        elif "sharded" in msg:
            msg = "version en plusieurs morceaux : retourne dans la liste des versions et clique sur Installer, l'appli les recolle"
        t[nom] = {"pct": 0, "status": "échec : " + msg[:150], "fait": 0, "total": 0, "vitesse": 0, "debut": debut}
    finally:
        _annuler.discard(nom)


def _telecharger_morceaux(repo, v):
    nom, t = v["nom"], _etat["telechargements"]
    debut, dernier = time.time(), [time.time(), 0, 0.0]
    t[nom] = {"pct": 0, "status": "préparation…", "fait": 0, "total": 0, "vitesse": 0, "debut": debut}
    _annuler.discard(nom)
    fichier = os.path.join(morceaux.dossier_temp(), re.sub(r"[^\w.-]", "_", nom) + ".gguf")

    def progres(fait, total, etape):
        m = time.time()
        if m - dernier[0] >= 1:
            vi = (fait - dernier[1]) / (m - dernier[0])
            dernier[:] = [m, fait, vi if not dernier[2] else dernier[2] * 0.7 + vi * 0.3]
        t[nom] = {"pct": int(100 * fait / total) if total else 0, "status": etape, "fait": fait, "total": total,
                  "vitesse": max(0, dernier[2]), "debut": debut}
    try:
        morceaux.assembler(repo, v["fichiers"], fichier, progres, lambda: nom in _annuler)
        t[nom] = {**t[nom], "pct": 100, "status": "installation dans Ollama… (quelques minutes)", "vitesse": 0}
        morceaux.installer(OLLAMA, nom, fichier, SANS_FENETRE)
        t.pop(nom, None)
    except InterruptedError:
        t.pop(nom, None)
    except (OSError, ValueError) as e:
        t[nom] = {"pct": 0, "status": "échec : " + str(e)[:180], "fait": 0, "total": 0, "vitesse": 0, "debut": debut, "morceaux": True}
    finally:
        _annuler.discard(nom)
        for f in (fichier, os.path.join(morceaux.dossier_temp(), "Modelfile")):
            try:
                os.remove(f)
            except OSError:
                pass


class HorsLigne(Exception):
    pass


def _groupe(o):
    """Les outils d'un nœud « appli » (le testeur a deux modes : par le texte ou par des captures)."""
    g = o.get("appli")
    if g == "testeur" and o.get("mode") != "image":
        g = "testeur_texte"
    return outils_ia.GROUPES.get(g, [])


def _parler(a, systeme, texte, outils, hors_ligne, note):
    if hors_ligne:
        outils = [o for o in outils if o["type"] not in EN_LIGNE]
    sites = [o["url"] for o in outils if o["type"] == "site" and o.get("url")]
    test = next((o for o in outils if o.get("appli") == "testeur"), None)
    if test:
        import testeur
        testeur.choisir(test.get("cible") or "ecran")
        if test.get("mode") != "image":
            systeme += ("\n\nTu testes une appli comme un humain. Commence par « voir » : tu reçois la liste numérotée des boutons, "
                        "champs et textes. Agis avec « appuyer », « ecrire » et « appuyer_touche » en donnant le numéro ; chaque action "
                        "te renvoie la nouvelle liste : lis-la pour vérifier le résultat. ")
        else:
            systeme += ("\n\nTu testes une appli comme un humain. Commence par « ecran » pour voir. Clique en donnant des positions "
                        "en pixels sur la DERNIÈRE capture, puis reprends une capture après chaque action pour vérifier. ")
        systeme += ("Essaie les boutons et les cas bizarres (champ vide, texte trop long, retour en arrière). "
                    "À la fin, fais un rapport clair : ce qui marche, les bugs trouvés (où et comment les refaire), les idées d'amélioration.")
    bl = next((o for o in outils if o.get("appli") == "blender"), None)
    if bl:
        import blender
        blender.configurer(bl.get("image", ""), bl.get("mesure", ""), bl.get("voyeur", ""))
        systeme += CONSIGNE_BLENDER
        if bl.get("image"):
            systeme += CONSIGNE_IMAGE.format(mesure=bl.get("mesure") or "aucune : estime la taille réelle d'après ce qu'est l'objet")
    es = any(o.get("appli") == "essai" for o in outils)
    if es:
        import essai
        systeme += essai.consigne(a["modele"] == "claude")
        vu_avant, reprises = essai.empreinte(), 0
        bout = 2000 if vu_avant else 7000              # de quoi écrire une page, ou quelques changements : jamais de réponse sans fin
    sujets = list(dict.fromkeys(o.get("appli") or o["type"] for o in outils)) or ["general"]
    import cerveau
    systeme += cerveau.consigne(texte, sujets, int(suivi.r("lecons"))) + suivi.consigne(a["modele"])
    if bl:
        import entrainement
        systeme += entrainement.consigne(texte)
    if a["modele"] == "claude":
        if hors_ligne:
            raise HorsLigne
        permis, aide = [], ""
        if any(o["type"] == "web" for o in outils):
            permis += ["WebSearch", "WebFetch"]
        permis += [f"WebFetch(domain:{urllib.parse.urlparse(u).hostname})" for u in sites]
        permis += ["mcp__" + re.sub(r"\W", "_", o["connecteur"]) for o in outils if o["type"] == "connecteur" and o.get("connecteur")]
        noms = [n for o in outils if o["type"] == "appli" for n in _groupe(o)]
        if noms:
            permis.append("Bash(py -X utf8 outils_ia.py:*)")
            if test or bl:
                permis.append("Read")                   # pour regarder les images (capture, aperçu, référence)
            aide = "\n\nTu peux piloter le PC avec ces commandes (Bash, une par appel) :\n" + "\n".join(
                f"- py -X utf8 outils_ia.py {n} '{json.dumps({p: '...' for p in outils_ia.OUTILS[n][2]}, ensure_ascii=False)}' : {outils_ia.OUTILS[n][1]}" for n in noms)
        cmd = [connecteurs.CLAUDE, "-p"]
        if not any(o["type"] in ("web", "site") for o in outils):
            cmd += ["--disallowedTools", "WebSearch", "WebFetch"]
        if permis:
            cmd += ["--allowedTools", *permis]
        r = subprocess.run(cmd, input=systeme + aide + "\n\n" + texte, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=900, creationflags=SANS_FENETRE, cwd=DOSSIER)
        return (r.stdout or r.stderr).strip()
    noms = []
    for o in outils:
        noms += {"web": outils_ia.GROUPES["web"], "site": ["lire_site"]}.get(o["type"], _groupe(o) if o["type"] == "appli" else [])
    noms = [n for n in dict.fromkeys(noms) if not n.startswith("essai_")]      # les IA du PC écrivent le code dans leur réponse et le PC en fait des fichiers
    sch = [outils_ia.schema(n, f"Lit une page de : {', '.join(sites)}. Donne le chemin (/ pour l'accueil) ou l'adresse complète." if n == "lire_site" else None) for n in noms]
    if sch:
        systeme += ("\n\nTu as des outils : utilise-les toi-même, un appel après l'autre, jusqu'à ce que TOUT ce qui est demandé "
                    "soit fait. N'annonce pas ce que tu vas faire : fais-le. Réponds en texte seulement à la toute fin, avec le résultat.")
    msgs = [{"role": "system", "content": systeme}, {"role": "user", "content": texte}]
    erreurs, corrections, a_corriger = [], [], {}

    def _suivre(nom, args, res):                 # le cerveau suit les erreurs et ce qui les a corrigées
        suivi.outil(str(res).startswith("Erreur"))
        if nom == "retenir":
            return
        court = json.dumps(args, ensure_ascii=False)[:400]
        if str(res).startswith("Erreur") or "ATTENTION" in str(res):
            erreurs.append(f"{nom} {court} -> {str(res)[:300]}")
            a_corriger[nom] = erreurs[-1]
        elif nom == "blender_python" and _trace_codes is not None:
            _trace_codes.append(str(args.get("code", "")))
        if nom in a_corriger and not (str(res).startswith("Erreur") or "ATTENTION" in str(res)):
            corrections.append(f"Après l'erreur « {a_corriger.pop(nom)} », ceci a marché : {nom} {court}")

    def _fin(r):
        if erreurs and suivi.r("apprendre") == "oui":
            try:
                _apprendre(a, texte, erreurs, corrections, sujets, note)
            except (OSError, ValueError, KeyError):
                pass
        return r
    contenu, penser, relances = "", suivi.r("reflechir") == "oui" and "thinking" in _capacites(a["modele"]), 0
    voit = "vision" in _capacites(a["modele"])
    if sch:                                       # elle peut noter elle-même ce qu'elle apprend
        noms.append("retenir")
        sch.append(outils_ia.schema("retenir"))
    if suivi.aides(a) > 1 and sch and not es:            # ses « aides » : la même IA, plusieurs demandes en même temps
        noms += ["diviser"] + (["blender_parties"] if bl else [])
        sch += [outils_ia.schema("diviser")] + ([outils_ia.schema("blender_parties")] if bl else [])
        systeme += ("\n\nPour aller plus vite, découpe le travail : « diviser » fait faire plusieurs tâches indépendantes en même temps"
                    + (" ; « blender_parties » fait écrire et construire plusieurs parties du modèle en même temps (donne-les toutes d'un coup, "
                       "avec mesures en mètres et positions précises)" if bl else "") + ".")
    for _ in range(int(suivi.r("max_outils")) if suivi.r("max_outils") != "auto" else 40 if test or bl else 30 if es else 16):
        eco = _lire().get("eco_ram", True)
        if eco:
            _liberer(garder=a["modele"])
        # use_mmap : Ollama ne charge en mémoire que les morceaux de l'IA qu'elle lit vraiment (les « experts » utilisés)
        corps = {"model": a["modele"], "stream": False, "messages": msgs, "keep_alive": "2m" if eco else "10m",
                 "options": {"use_mmap": True, "num_gpu": 0}}
        if es:
            corps["options"]["num_predict"] = bout
        if penser is not None:
            corps["think"] = penser
        if sch:
            corps["tools"] = sch
        try:
            m = suivi.chat(corps, note, libre_texte=not sch)
        except urllib.error.HTTPError as e:
            err = e.read().decode(errors="replace")
            if "think" in err and corps.get("think") is not None:      # modèle sans réglage de réflexion
                penser = None
                continue
            if sch and "support tools" in err:
                note(f"{a['modele']} ne sait pas utiliser d'outils : elle répond sans (prends llama3.1 ou qwen pour les outils)")
                sch = []
                continue
            raise
        contenu = m.get("content") or contenu
        if not m.get("tool_calls") and sch and m.get("content"):   # outil écrit en texte au lieu d'être appelé : on le reconnaît
            appels = []
            for t in re.findall(r"\{[^{}]*\"name\"\s*:\s*\"(\w+)\"[^{}]*\"arguments\"\s*:\s*(\{.*?\})\s*\}", m["content"], re.S):
                try:
                    if t[0] in noms:
                        appels.append({"function": {"name": t[0], "arguments": json.loads(t[1], strict=False)}})
                except ValueError:
                    pass
            if appels:
                m = dict(m, content="", tool_calls=appels)
        if (m.get("content") or "").strip():
            _journal("pense", qui=a.get("nom") or a["modele"], texte=m["content"].strip()[:3000])
        if es and not m.get("tool_calls"):            # le code de sa réponse devient des fichiers, et l'app teste la page pour elle
            nb, rates, propre = essai.changements(contenu)
            faits, propre = essai.ramasser(propre)
            if nb:
                note(f"{nb} changement{'s' if nb > 1 else ''} dans les fichiers")
            if faits:
                note("fichiers créés dans le dossier d'essai : " + ", ".join(faits))
            bon, vu = True, ""
            if essai.empreinte() != vu_avant:
                vu_avant = essai.empreinte()
                bon, vu = essai.verifier()
                if vu:
                    note("test de la page : " + vu[:300])
            if reprises < (2 if not bon else 1 if rates else 0):    # elle corrige elle-même : on lui montre l'erreur
                reprises += 1
                msgs += [dict(m, content=contenu), {"role": "user", "content": ("" if bon else "L'app a testé ta page. " + vu[:1500] + "\n") + "\n".join(rates)[:1200]
                                                    + "\nCorrige seulement ça, sans réécrire tout le fichier. " + essai.AIDE_MORCEAU}]
                continue
            if faits or nb:                            # sa dernière phrase, sans le code
                propre = re.sub(r"\[fichier [^\]]+\]", "", propre).strip()
            return _fin(propre or "C'est fait, regarde l'aperçu.")
        if not m.get("tool_calls"):
            if sch and relances < 2 and re.search(r"\b(je (vais|regarde|commence|lance|ouvre)|ensuite|maintenant je)\b", contenu, re.I):
                relances += 1                                   # elle a annoncé une action sans la faire : on la relance
                msgs += [m, {"role": "user", "content": "Continue : fais-le avec tes outils jusqu'au bout."}]
                continue
            return _fin(contenu)
        msgs.append(m)
        for tc in m["tool_calls"]:
            f = tc.get("function", {})
            nom, args = f.get("name", ""), f.get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args or "{}")
                except ValueError:
                    args = {}
            if nom == "retenir" and nom in noms:
                res = cerveau.ajouter(args.get("lecon", ""), sujets[0], a["modele"])
            elif nom == "diviser" and nom in noms:
                res = _diviser(a, args, note)
            elif nom == "blender_parties" and nom in noms:
                res = _blender_parties(a, args, note)
            else:
                res = outils_ia.appeler(nom, args, sites) if nom in noms else "Outil non autorisé pour cette IA."
            note(f"{nom} " + ", ".join(f"{k} = {v}" for k, v in args.items())[:200])
            _journal("outil", qui=a.get("nom") or a["modele"], outil=nom, args={k: str(v)[:5000] for k, v in args.items()},
                     res=str(res["texte"] if isinstance(res, dict) else res)[:2000],
                     image=((res.get("images") or [res.get("image")])[0] if isinstance(res, dict) else None))
            if isinstance(res, dict):                  # une image : on ne garde que la dernière (mémoire, vitesse)
                imgs = res.get("images") or [res["image"]]
                if voit:
                    for x in msgs:
                        x.pop("images", None)
                    msgs.append({"role": "tool", "content": res["texte"], "tool_name": nom})
                    msgs.append({"role": "user", "content": "Voici l'image." if "question" in res else "Voici la capture d'écran actuelle.", "images": imgs})
                else:                                  # elle ne voit pas : une IA qui voit regarde à sa place et lui décrit
                    v = _voyeur(a.get("yeux") or (bl or {}).get("voyeur", ""))
                    if not v:
                        msgs.append({"role": "tool", "content": res["texte"] + "\n(Aucune IA qui voit les images n'est installée : installe par exemple qwen3.5:4b.)", "tool_name": nom})
                        continue
                    note(f"{v} regarde l'image…")
                    if _lire().get("eco_ram", True) and _ram_libre() < 30:
                        _liberer(garder=v)
                    qs = res.get("questions") or [res.get("question") or "Décris précisément cette image."]
                    if len(qs) > 1:
                        note(f"{len(qs)} questions sur l'image posées en même temps")
                    def regarde(q):
                        try:
                            return _regarder(v, imgs, q)
                        except (OSError, ValueError) as e:
                            return f"(les yeux n'ont pas pu regarder : {str(getattr(e, 'read', lambda: b'')() or e)[:200]})"
                    vus = _en_meme_temps(regarde, qs, suivi.aides(a))
                    vu = vus[0] if len(vus) == 1 else "\n\n".join(f"Q : {q}\nR : {r}" for q, r in zip(qs, vus))
                    note(f"{v} a vu : " + vu.replace("\n", " ")[:400])
                    _journal("yeux", qui=v, texte=vu[:4000])
                    msgs.append({"role": "tool", "content": res["texte"] + f"\n\nCe que voit {v} :\n" + vu, "tool_name": nom})
            else:
                msgs.append({"role": "tool", "content": res, "tool_name": nom})
                _suivre(nom, args, res)
    return _fin(contenu or "(elle a utilisé ses outils mais n'a pas conclu)")


_qui = [""]                                       # qui a lancé la mission : « Claude », ou rien si c'est toi


def _lancer(texte, mode, tours):
    eq = _lire()
    hors_ligne = eq["hors_ligne"]
    agents = {a["id"]: a for a in eq["agents"]}
    entrants = {y for x, y in eq["liens"]}
    ordre = [agents[i] for i in _ordre(eq) if not (i in eq["sans_depart"] and i not in entrants)]
    if not ordre:
        _mission.update(etat="erreur", messages=[{"de": "Erreur", "texte": "Aucune IA ne reçoit la mission : relie le départ à une IA."}])
        return
    M = _mission
    M.update(etat="en cours", messages=[{"de": "Toi", "texte": texte, "t": time.time()}], question="", qui="", depuis=time.time())
    avec_essai = {i for o, i in eq["branches"] if any(x["id"] == o and x.get("appli") == "essai" for x in eq["outils"])}
    if avec_essai & {a["id"] for a in ordre}:
        import essai
        essai.nouvelle_mission(texte)
        import atelier
        atelier.debut()
    equipe = "\n".join(f"- {a['nom']} : {a['role'] or 'aide'}" for a in ordre if not a.get("seule"))
    parents = {i: {x for x, y in eq["liens"] if y == i} for i in agents}

    def ancetres(i, vus=None):
        vus = set() if vus is None else vus
        for p in parents.get(i, ()):
            if p not in vus:
                vus.add(p)
                ancetres(p, vus)
        return vus
    noms = {a["nom"]: a for a in ordre}
    suivi.debut_mission(texte, ordre, tours)
    import progres
    progres.suivre(M, suivi.avancement, _qui[0])
    if avec_essai:                                   # construire une page prend bien plus de temps que donner un avis : poids de chaque tour dans le %
        prem = next((k for k, a in enumerate(ordre) if a["id"] in avec_essai), 0)
        longue = 250 if essai.empreinte() else 900
        suivi.M["poids"] = [longue if k == prem else 200 if a["id"] in avec_essai else 45 for k, a in enumerate(ordre)] * tours

    def dans_atelier(a, discussion, note):           # la page est construite morceau par morceau (atelier.py)
        if _lire().get("eco_ram", True):
            _liberer(garder=a["modele"])

        def demander_ia(systeme, demande_ia, maxi):
            corps = {"model": a["modele"], "stream": False, "think": False, "keep_alive": "5m", "options": {"use_mmap": True, "num_gpu": 0, "num_predict": maxi},
                     "messages": [{"role": "system", "content": systeme}, {"role": "user", "content": demande_ia}]}
            try:
                r = suivi.chat(corps).get("content", "")
            except urllib.error.HTTPError:           # modèle sans réglage de réflexion
                corps.pop("think")
                r = suivi.chat(corps).get("content", "")
            r = re.sub(r"<think>.*?</think>", "", r, flags=re.S).strip()
            _journal("pense", qui=a["nom"], texte=r[:3000])
            return r

        def avance(fait, total, quoi):
            suivi.M["morceaux"] = {"fait": fait, "total": total, "nom": quoi, "t": time.time()}
        try:
            return atelier.travailler(a["modele"], texte, discussion, demander_ia, note, avance)
        finally:
            suivi.M["morceaux"] = None
    dernier = next((a["id"] for a in reversed(ordre) if not a.get("seule")), None)
    QUESTIONS = ("Si la demande est vague ou s'il te manque une info importante, pose UNE question courte à l'utilisateur "
                "sur une ligne qui commence par QUESTION:")
    SEULES = ("Ne pose aucune question à l'utilisateur : si la demande est vague, décide toi-même de ce qui est le mieux et avance.")
    demande, relance = set(), set()
    try:
        for t in range(tours):
            file = list(ordre)
            while file:
                a = file.pop(0)
                # 2 questions au plus par mission, une par IA : après ta réponse, la même IA fait enfin son travail
                peut = mode == "questions" and len(demande) < 2 and a["id"] not in demande
                consigne = QUESTIONS if peut else SEULES
                if _stop.is_set():
                    raise InterruptedError
                suivi.verifier_mission()
                M["qui"] = a["nom"]
                seule, haut = a.get("seule"), ancetres(a["id"])
                if seule:
                    systeme = (f"Tu es {a['nom']}. Tu travailles seule, sans voir le travail des autres IA. Ton travail : "
                               f"{a['role'] or 'aider'}.\nFais ton travail sur la mission, en français simple. {consigne}")
                else:
                    systeme = (f"Tu es {a['nom']}, membre d'une équipe d'IA qui travaille ensemble. Ton travail : {a['role'] or 'aider'}.\n"
                               f"L'équipe, dans l'ordre :\n{equipe}\nLis la discussion, réponds aux autres si besoin et fais TA part "
                               f"du travail, en français simple. {consigne}"
                               + (" Tu es le dernier : donne le résultat final complet." if t == tours - 1 and a["id"] == dernier else ""))

                def lisible(m):
                    if m.get("outil"):
                        return False
                    qui = noms.get(m["de"])
                    if not qui:                        # toi, les erreurs
                        return True
                    if seule:
                        return qui["id"] == a["id"]
                    if qui.get("seule"):
                        return False
                    return not haut or qui["id"] in haut or qui["id"] == a["id"]
                vus = suivi.a_relire([m for m in M["messages"] if lisible(m)], a["modele"])
                discussion = "\n\n".join(f"[{m['de']}] {m['texte']}" for m in vus)
                debut = M["depuis"] = time.time()
                note = lambda t, a=a: M["messages"].append({"de": a["nom"], "outil": True, "texte": t, "t": time.time()})
                try:
                    r = None
                    if a["id"] in avec_essai:
                        if a["modele"] == "claude":
                            atelier.oublier()
                        elif not peut:
                            avis = "\n\n".join(f"[{m['de']}] {m['texte']}" for m in M["messages"][1:] if not m.get("outil"))
                            r = dans_atelier(a, avis, note)
                    if r is None:
                        r = _parler(a, systeme, "Discussion jusqu'ici :\n\n" + discussion, _outils_de(eq, a["id"]), hors_ligne, note)
                except HorsLigne:
                    note("Claude est coupé : mode hors ligne, il passe son tour")
                    continue
                r = re.sub(r"<think>.*?</think>", "", r, flags=re.S).strip()
                if suivi.r("relecture") == "oui" and a["id"] not in avec_essai and a["modele"] != "claude" and not re.search(r"^\W*QUESTION\s*:", r, re.M | re.I):
                    note("elle relit sa réponse")
                    relu = _simple(a["modele"], "Tu relis ton propre travail. Corrige les erreurs et les oublis, garde ce qui est bon. "
                                   "Donne SEULEMENT la version finale complète, en français, sans parler de la relecture.", f"La mission : {texte}\n\nTa réponse à relire :\n{r}")
                    r = re.sub(r"<think>.*?</think>", "", relu, flags=re.S).strip() or r
                suivi.fin_tour(a["modele"], time.time() - debut)
                M["messages"].append({"de": a["nom"], "texte": r, "t": debut, "ms": int((time.time() - debut) * 1000),
                                      "modele": a["modele"], "lu": len(vus)})
                q = re.search(r"^\W*QUESTION\s*:\s*(.+)$", r, re.M | re.I)
                if q and not peut and len(r) < 600 and (t, a["id"]) not in relance:      # une question au lieu du travail : elle recommence
                    relance.add((t, a["id"]))
                    M["messages"].append({"de": "Toi", "texte": "Plus de question : choisis toi-même ce qui est le mieux et fais ton travail maintenant.", "t": time.time()})
                    file.insert(0, a)
                    suivi.M["fait"] -= 1
                    continue
                if q and peut:
                    demande.add(a["id"])
                    M.update(question=q[1].strip(), etat="question")
                    _reponse.clear()
                    while not _reponse.wait(1):
                        if _stop.is_set():
                            raise InterruptedError
                    M.update(question="", etat="en cours")
                    file.insert(0, a)                  # avec ta réponse, elle reprend son tour
                    suivi.M["fait"] -= 1
        M["etat"] = "fini"
    except InterruptedError:
        M["etat"] = "arrêté"
    except Exception as e:                           # n'importe quelle erreur : la mission ne doit jamais rester « en cours » pour rien
        M["messages"].append({"de": "Erreur", "texte": str(e)[:300]})
        M["etat"] = "erreur"
    M["qui"] = ""
    suivi.fin_mission(M["etat"])
    _liberer()                                       # mission finie : plus aucune IA en mémoire (Ollama seul ne prend que ~50 Mo)


def _en_memoire():
    try:
        return [{"nom": m["name"], "go": round(m.get("size", 0) / 1e9, 1)} for m in json.load(_api("ps"))["models"]]
    except (OSError, ValueError, KeyError):
        return []


def _liberer(garder=""):
    """Sort de la mémoire les IA chargées (sauf « garder ») : une seule grosse IA en mémoire à la fois.
    Pendant une mission, les petites IA (moins de 5,5 Go) restent à côté : elles ne prennent presque rien et répondent tout de suite."""
    petites = set()
    if garder:
        try:
            petites = {m["name"] for m in json.load(_api("tags"))["models"] if m.get("size", 0) < 5.5e9}
        except (OSError, ValueError, KeyError):
            pass
    for m in _en_memoire():
        if m["nom"] != garder and m["nom"] not in petites:
            try:
                _api("generate", {"model": m["nom"], "keep_alive": 0}, timeout=30).read()
            except (OSError, ValueError):
                pass


def _ram_libre():
    import ctypes

    class M(ctypes.Structure):
        _fields_ = [("l", ctypes.c_ulong), ("c", ctypes.c_ulong), ("total", ctypes.c_ulonglong), ("libre", ctypes.c_ulonglong),
                    ("a", ctypes.c_ulonglong), ("b", ctypes.c_ulonglong), ("v", ctypes.c_ulonglong), ("w", ctypes.c_ulonglong), ("x", ctypes.c_ulonglong)]
    m = M()
    m.l = ctypes.sizeof(M)
    try:
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return round(m.libre / 1024 ** 3, 1)
    except (AttributeError, OSError):
        return 0


def _hf_json(url):
    return json.loads(outils_ia._get(url))


def _hf_chercher(texte, limite=20):
    """Modèles GGUF de Hugging Face (format que Ollama sait lancer), les plus téléchargés d'abord."""
    if not texte:
        return {"erreur": "écris ce que tu cherches"}
    try:
        res = _hf_json("https://huggingface.co/api/models?" + urllib.parse.urlencode(
            {"search": texte, "filter": "gguf", "sort": "downloads", "direction": -1, "limit": max(1, min(200, limite))}))
    except (OSError, ValueError) as e:
        return {"erreur": "Hugging Face ne répond pas : " + str(e)[:150]}
    return {"ok": True, "modeles": [{"id": m["id"], "telechargements": m.get("downloads", 0), "likes": m.get("likes", 0),
                                     "type": m.get("pipeline_tag") or ""} for m in res]}


def _hf_fichiers(repo):
    """Les versions (quantifications) d'un dépôt GGUF, avec leur taille totale."""
    repo = re.sub(r"^https?://(www\.)?(huggingface\.co|hf\.co)/", "", repo).strip("/")
    repo = "/".join(repo.split("/")[:2])
    if not re.match(r"^[\w.\-]+/[\w.\-]+$", repo):
        return {"erreur": "il faut un nom comme auteur/modele (ou le lien Hugging Face)"}
    try:
        arbre = _hf_json(f"https://huggingface.co/api/models/{repo}/tree/main?recursive=true")
    except (OSError, ValueError) as e:
        return {"erreur": "dépôt introuvable ou Hugging Face ne répond pas : " + str(e)[:150]}
    versions = {}
    for f in arbre:
        chemin = f.get("path", "")
        nomf = chemin.rsplit("/", 1)[-1].lower()
        if not nomf.endswith(".gguf") or "mmproj" in nomf or re.match(r"(mtp|dflash|draft)[-_]", nomf) or re.match(r"(?i)mtp/", chemin):
            continue
        q = re.search(r"(?i)(?:^|[._\-/])((?:UD-)?(?:I?Q\d[A-Z0-9_]*|BF16|F16|F32))(?:[._\-/]|$)", chemin.rsplit("/", 1)[-1]) \
            or re.search(r"(?i)(?:^|/)((?:UD-)?(?:I?Q\d[A-Z0-9_]*|BF16|F16|F32))/", chemin)
        if not q:
            continue
        v = versions.setdefault(q[1].upper(), {"quant": q[1], "groupes": {}})
        base = re.sub(r"-\d{5}-of-\d{5}(?=\.gguf$)", "", chemin, flags=re.I)
        g = v["groupes"].setdefault(base, {"octets": 0, "n": 0, "racine": "/" not in chemin, "fichiers": []})
        taille = f.get("size") or (f.get("lfs") or {}).get("size", 0)
        g["octets"] += taille
        g["n"] += 1
        g["fichiers"].append((chemin, taille))
    for v in versions.values():
        gs = list(v.pop("groupes").values())
        # Ollama prend d'abord les fichiers à la racine du dépôt
        g = max([x for x in gs if x["racine"]] or gs, key=lambda x: (x["racine"], x["octets"]))
        v["octets"], v["morceaux"], v["fichiers"] = g["octets"], g["n"], sorted(g["fichiers"])
    liste = sorted(versions.values(), key=lambda v: v["octets"])
    for v in liste:
        v["taille"] = round(v["octets"] / 1e9, 1)
        v["nom"] = f"hf.co/{repo}:{v['quant']}" if v["morceaux"] <= 1 else morceaux.nom_local(repo, v["quant"])
        if v["morceaux"] <= 1:
            v.pop("fichiers")
    return {"ok": True, "repo": repo, "versions": liste}


EQUIPES = os.path.join(DOSSIER, "equipes.json")
QUI_CHANGENT = {"ajouter", "modifier", "retirer", "ajouter_outil", "modifier_outil", "retirer_outil", "brancher", "debrancher", "lier", "delier", "couper_depart", "relier_depart"}


def _equipes():
    try:
        with open(EQUIPES, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def _garder_equipe(eq, nom):
    """Garde l'équipe actuelle sous un nom (une équipe du même nom est remplacée, sauf si elle est pareille)."""
    corps = {k: eq[k] for k in ("agents", "liens", "outils", "branches", "sans_depart")}
    l = [x for x in _equipes() if x["nom"] != nom]
    l.insert(0, {"nom": nom, "t": time.time(), "equipe": corps})
    with open(EQUIPES, "w", encoding="utf-8") as f:
        json.dump(l[:40], f, ensure_ascii=False, indent=1)


def _mettre_de_cote(eq):
    """Avant d'être remplacée, une équipe faite ou modifiée à la main est gardée dans « Mes équipes »."""
    if eq["agents"] and not eq.get("groupe"):
        _garder_equipe(eq, "Mon équipe du " + time.strftime("%d/%m à %Hh%M"))


def _appliquer_groupe(eq, c):
    """Remplace l'équipe par un groupe tout prêt (l'ancienne est gardée dans « Mes équipes »)."""
    ags = c.get("agents") or []
    if not ags:
        return {"erreur": "groupe vide"}
    if _mission["etat"] in ("en cours", "question"):
        return {"erreur": "une mission tourne déjà : attends la fin ou arrête-la"}
    _mettre_de_cote(eq)
    try:
        shutil.copyfile(FICHIER, FICHIER + ".avant-groupe")
    except OSError:
        pass
    base = int(time.time() * 1000)
    ids = [str(base + i) for i in range(len(ags))]
    nouv = {"agents": [], "liens": [], "outils": [], "branches": [], "hors_ligne": eq.get("hors_ligne", False), "eco_ram": eq.get("eco_ram", True), "sans_depart": []}
    for i, g in enumerate(ags):
        nouv["agents"].append({"id": ids[i], "x": int(g.get("x", 0)), "y": int(g.get("y", 0)), **_membre(g)})
    for de, vers in c.get("liens") or []:
        if 0 <= de < len(ids) and 0 <= vers < len(ids):
            nouv["liens"].append([ids[de], ids[vers]])
    for j, o in enumerate(c.get("outils") or []):
        if o.get("type") not in ("web", "site", "connecteur", "appli"):
            continue
        oid = f"o{base}{j}"
        nouv["outils"].append({"id": oid, "type": o["type"], "x": int(o.get("x", 0)), "y": int(o.get("y", 0)), **_outil(o)})
        pour = o.get("pour", -1)                       # une IA, ou plusieurs qui partagent le même outil
        for p in pour if isinstance(pour, list) else [pour]:
            if 0 <= int(p) < len(ids):
                nouv["branches"].append([oid, ids[int(p)]])
    nouv["groupe"] = str(c.get("nom") or "")[:60]          # tant qu'on ne la modifie pas, inutile d'en garder une copie
    return _ecrire(nouv)


# ---------- « Améliore cette page » : Claude modifie equipe.js à la demande ----------
_amelio = {"etat": "", "texte": "", "debut": 0, "fin": 0, "resultat": "", "copie": ""}
PAGE = os.path.join(DOSSIER, "equipe.js")


def _ameliorer(texte):
    if not texte:
        return {"erreur": "écris ce que tu veux changer"}
    if _amelio["etat"] == "en cours":
        return {"erreur": "une amélioration est déjà en cours"}
    copie = PAGE + ".avant-amelioration"
    shutil.copyfile(PAGE, copie)
    _amelio.update(etat="en cours", texte=texte, debut=time.time(), fin=0, resultat="", copie=copie)
    threading.Thread(target=_travail_amelioration, args=(texte,), daemon=True).start()
    return {"ok": True}


def _travail_amelioration(texte):
    consigne = ("Tu modifies la page « Équipe d'IA » d'une application web. Le SEUL fichier que tu as le droit de modifier est "
                "equipe.js (dans le dossier courant) : son interface est faite en JavaScript et CSS (constante STYLE). "
                "Lis-le, puis fais exactement ce que l'utilisateur demande ci-dessous, avec l'outil Edit, sans casser le reste "
                "(garde les noms des fonctions et des actions envoyées au serveur). Ne touche à aucun autre fichier. "
                "À la fin, réponds en 2 ou 3 phrases simples, en français, pour dire ce que tu as changé.\n\nDemande : " + texte)
    try:
        r = subprocess.run([connecteurs.CLAUDE, "-p", "--allowedTools", "Read", "Grep", "Edit(equipe.js)", "Edit(./equipe.js)"],
                           input=consigne, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=1800, creationflags=SANS_FENETRE, cwd=DOSSIER)
        sortie = (r.stdout or r.stderr).strip()
        noeud = shutil.which("node")
        if noeud:
            v = subprocess.run([noeud, "--check", PAGE], capture_output=True, text=True, creationflags=SANS_FENETRE)
            if v.returncode:
                shutil.copyfile(_amelio["copie"], PAGE)
                _amelio.update(etat="erreur", fin=time.time(), resultat="Le changement cassait la page : j'ai remis l'ancienne version.\n" + v.stderr[-300:])
                return
        change = open(PAGE, "rb").read() != open(_amelio["copie"], "rb").read()
        _amelio.update(etat="fini" if change else "rien", fin=time.time(), resultat=sortie[-1500:])
    except (OSError, subprocess.TimeoutExpired) as e:
        _amelio.update(etat="erreur", fin=time.time(), resultat=str(e)[:300])


def _annuler_amelioration():
    if not _amelio.get("copie") or not os.path.exists(_amelio["copie"]):
        return {"erreur": "rien à annuler"}
    shutil.copyfile(_amelio["copie"], PAGE)
    _amelio.update(etat="annulé", fin=time.time(), resultat="La page est revenue comme avant.")
    return {"ok": True}


def _membre(c):
    return {"nom": str(c.get("nom") or "IA").strip()[:30], "role": str(c.get("role") or "").strip()[:300],
            "modele": str(c.get("modele") or "claude"), "seule": bool(c.get("seule")),
            "yeux": str(c.get("yeux") or "")[:120], "aides": max(1, min(4, int(c.get("aides") or 3)))}


def _outil(c):
    url = str(c.get("url") or "").strip()[:300]
    if url and not re.match(r"^https?://", url):
        url = "https://" + url
    return {"nom": str(c.get("nom") or "").strip()[:40], "url": url, "connecteur": str(c.get("connecteur") or "")[:100],
            "appli": c.get("appli") if c.get("appli") in outils_ia.GROUPES else "", "cible": str(c.get("cible") or "").strip()[:80],
            "mode": "image" if c.get("mode") == "image" else "texte",
            "image": str(c.get("image") or "")[:400], "mesure": str(c.get("mesure") or "").strip()[:300],
            "voyeur": str(c.get("voyeur") or "")[:120]}


_caps = {}
_fil, _fil_n = [], [0]                             # le fil des actions de l'IA, pour la fenêtre « Ce que fait l'IA »


def _journal(genre, **k):
    """Garde une action (pensée, outil, regard, étape) : 150 au plus, et les images des 6 dernières seulement."""
    _fil_n[0] += 1
    _fil.append(dict(k, n=_fil_n[0], genre=genre, t=time.time()))
    del _fil[:-150]
    avec = [x for x in _fil if x.get("image")]
    for x in avec[:-6]:
        x.pop("image", None)
_trace_codes = None                               # l'école (entrainement.py) y récupère le code qui a marché


def _capacites(modele):
    if modele not in _caps:
        try:
            _caps[modele] = json.load(_api("show", {"model": modele}, timeout=20)).get("capabilities") or []
        except (OSError, ValueError):
            return []
    return _caps[modele]


def _voyeur(pref=""):
    """L'IA qui regarde les images pour une IA qui ne voit pas : celle choisie, sinon la plus grosse installée qui voit."""
    try:
        mods = sorted(json.load(_api("tags"))["models"], key=lambda m: -m.get("size", 0))
    except (OSError, ValueError, KeyError):
        return ""
    noms = [m["name"] for m in mods]
    if pref in noms and "vision" in _capacites(pref):
        return pref
    return next((n for n in noms if "vision" in _capacites(n)), "")


def _regarder(modele, images, question):
    """Une IA qui voit regarde les images et répond. Certaines (qwen3-vl) réfléchissent toujours avant de répondre :
    on limite la longueur et, si la réponse est vide, on prend la fin de sa réflexion."""
    corps = {"model": modele, "stream": False, "think": False, "keep_alive": "5m", "options": {"use_mmap": True, "num_gpu": 0, "num_predict": 1500},
             "messages": [{"role": "user", "content": question, "images": images}]}
    try:
        m = suivi.chat(corps)
    except urllib.error.HTTPError:
        corps.pop("think")
        m = suivi.chat(corps)
    r = (m.get("content") or "").strip()
    if not r:
        r = re.sub(r"</?think>", "", m.get("thinking") or "").strip()[-2500:]
    return r


def _apprendre(a, mission, erreurs, corrections, sujets, note):
    """Fin de mission : l'IA relit ses erreurs et ce qui les a corrigées, et en tire des leçons pour la prochaine fois."""
    import cerveau
    r = _simple(a["modele"], "Tu tires des leçons d'un travail. Réponds en français, sans introduction.",
                f"Mission : {mission[:500]}\n\nErreurs faites :\n" + "\n".join(erreurs[-8:])
                + ("\n\nCe qui a corrigé :\n" + "\n".join(corrections[-8:]) if corrections else "")
                + "\n\nÉcris 1 ou 2 leçons COURTES et réutilisables (une par ligne, commençant par « - »). Une leçon dit QUOI FAIRE, "
                  "et elle doit reprendre ce qui a vraiment MARCHÉ (la correction), jamais ce qui a échoué. N'invente rien qui ne soit "
                  "pas dans les erreurs et corrections ci-dessus. S'il n'y a pas de correction claire, écris seulement RIEN.")
    n = 0
    for l in r.splitlines():
        l = l.strip()
        if l.startswith(("-", "•", "*")) and "RIEN" not in l:
            cerveau.ajouter(l, sujets[0], a["modele"])
            n += 1
    if n:
        note(f"cerveau : {n} leçon(s) retenue(s)")


def _simple(modele, systeme, texte):
    """Une demande courte sans outils (pour les aides qui travaillent en parallèle)."""
    corps = {"model": modele, "stream": False, "think": False, "keep_alive": "5m", "options": {"use_mmap": True, "num_gpu": 0},
             "messages": [{"role": "system", "content": systeme}, {"role": "user", "content": texte}]}
    try:
        return suivi.chat(corps).get("content", "").strip()
    except urllib.error.HTTPError:
        corps.pop("think")
        return suivi.chat(corps).get("content", "").strip()


def _en_meme_temps(f, liste, n):
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=max(1, n)) as ex:
        return list(ex.map(f, liste))


def _lignes(t):
    return [x.strip(" -•*\t") for x in str(t or "").splitlines() if x.strip(" -•*\t")]


def _diviser(a, args, note):
    taches = _lignes(args.get("taches"))[:8]
    if not taches:
        return "Donne les tâches, une par ligne."
    note(f"{len(taches)} aides travaillent en même temps")
    ctx = str(args.get("contexte") or "")
    res = _en_meme_temps(lambda t: _simple(a["modele"], "Tu es une aide. Fais seulement la tâche donnée, complètement, en français.",
                                           (ctx + "\n\n" if ctx else "") + "Ta tâche : " + t), taches, suivi.aides(a))
    return "\n\n".join(f"### Tâche {i + 1} : {t}\n{r}" for i, (t, r) in enumerate(zip(taches, res)))


def _blender_parties(a, args, note):
    import blender
    parties = _lignes(args.get("parties"))[:12]
    if not parties:
        return "Donne les parties, une par ligne : nom : forme, mesures en mètres, position, couleur."
    note(f"{len(parties)} parties écrites en même temps par {min(len(parties), suivi.aides(a))} aides")
    ctx = str(args.get("contexte") or "")
    sys_ = ("Tu écris UNIQUEMENT du code Python pour Blender, entre ```python et ```, sans explication. Le code s'exécute dans un espace "
            "où ces fonctions existent déjà (n'importe rien d'autre que math si besoin, n'appelle jamais vider_scene) :\n" + blender.AIDE)

    def ecrire(p):
        r = _simple(a["modele"], sys_, (ctx + "\n\n" if ctx else "") + "Écris le code de cette partie seulement : " + p)
        m = re.search(r"```(?:python)?\s*\n(.*?)```", r, re.S)
        return m.group(1) if m else r
    codes = _en_meme_temps(ecrire, parties, suivi.aides(a))
    sortie = []
    for p, code in zip(parties, codes):
        r = outils_ia.appeler("blender_python", {"code": code})
        note(f"partie « {p[:50]} » : " + ("erreur" if str(r).startswith("Erreur") else "faite"))
        _journal("outil", qui="aide", outil="blender_python", args={"partie": p, "code": code[:5000]}, res=str(r)[:2000])
        if _trace_codes is not None and not str(r).startswith("Erreur"):
            _trace_codes.append(f"# {p}\n{code}")
        sortie.append(f"### {p}\n" + (f"{r}\nCode utilisé :\n{code[:1500]}" if str(r).startswith("Erreur") else (r if r != "fait" else "faite")))
    return "\n\n".join(sortie) + "\n\nRegarde le résultat avec blender_apercu et corrige les parties en erreur avec blender_python."


CONSIGNE_BLENDER = ("\n\nTu travailles dans Blender (caché : l'utilisateur voit un aperçu dans l'app). Construis avec « blender_python » "
                    "en utilisant les fonctions prêtes (boite, tourner_profil, extruder, percer, biseau, lisser, miroir, materiau…), "
                    "par petits morceaux (un appel par partie), en mètres. Si une erreur revient, corrige le code. Vérifie avec "
                    "« blender_apercu » et corrige ce qui ne va pas. À la fin, enregistre et donne les dimensions principales.")
CONSIGNE_IMAGE = ("\n\nOn te demande de modéliser en 3D l'objet de l'image de référence. Mesure de référence donnée par l'utilisateur : "
                  "« {mesure} ». Ne devine jamais une mesure : trace les formes au pixel près, c'est le programme qui mesure. Méthode :\n"
                  "1. « image_reference » sans zone, en demandant (une question par ligne) : la liste des parties de l'objet, et pour "
                  "chacune un point x,y bien AU MILIEU de la partie.\n"
                  "2. « image_reperer » avec toutes les parties d'un coup (« nom : x, y » par ligne) : chaque forme suit exactement les bords. "
                  "Lis les alertes (zone qui déborde, deux parties confondues) et refais ces parties avec un autre point ou une tolérance plus petite ; "
                  "si une partie n'a pas de bord net, trace-la avec « image_forme ».\n"
                  "3. « image_formes » : les yeux vérifient que chaque forme colle à sa partie ; corrige celles qui sont FAUX.\n"
                  "4. « image_echelle » avec la forme de référence : tu obtiens toutes les parties en mètres. Utilise CES nombres.\n"
                  "4b. « guide_formes » : découpe l'objet en formes simples (cylindre plat, 4x cylindres, tore, boîte…) avec, pour chaque pièce, "
                  "le nombre, les mesures en mm, la position (hauteur depuis le sol), l'inclinaison et la couleur. L'utilisateur voit ce guide.\n"
                  "5. Les coins des formes donnent les pentes et les positions (ex. le haut du toit, l'angle des murs). Ce qui n'est pas visible "
                  "(arrière, dessous, côté caché) : imagine-le logiquement (symétrie, forme habituelle) et dis-le.\n"
                  "6. Construis dans Blender EXACTEMENT ce que dit le guide (posé sur z=0, devant vers -Y), avec « blender_parties » pour aller vite.\n"
                  "7. « blender_apercu » vue face : compare avec la photo (à droite), corrige.\n"
                  "8. Enregistre, puis donne le tableau des mesures (pixels, mètres) et ce que tu as imaginé.")


def action(c):
    a = c.get("action")
    if str(a).startswith("suivi"):                    # suivi des IA et réglages (suivi.py)
        return suivi.action(c)
    if str(a).startswith("essai"):                    # dossier d'essai (essai.py)
        import essai
        return essai.action(c)
    if str(a).startswith("jeu"):                      # mode jeu (mode_jeu.py)
        import mode_jeu
        return mode_jeu.action(c)
    eq = _lire()
    nom = str(c.get("nom") or "").strip()
    if a in QUI_CHANGENT:
        eq.pop("groupe", None)
    if a == "equipe_garder":
        if not nom or not eq["agents"]:
            return {"erreur": "donne un nom à ton équipe"}
        _garder_equipe(eq, nom[:60])
        eq["groupe"] = nom[:60]
        return _ecrire(eq)
    if a == "equipe_reprendre":
        x = next((x for x in _equipes() if x["nom"] == nom), None)
        if not x:
            return {"erreur": "équipe introuvable"}
        if _mission["etat"] in ("en cours", "question"):
            return {"erreur": "une mission tourne déjà : attends la fin ou arrête-la"}
        _mettre_de_cote(eq)
        return _ecrire({**x["equipe"], "hors_ligne": eq.get("hors_ligne", False), "eco_ram": eq.get("eco_ram", True), "groupe": nom})
    if a == "equipe_oublier":
        l = [x for x in _equipes() if x["nom"] != nom]
        with open(EQUIPES, "w", encoding="utf-8") as f:
            json.dump(l, f, ensure_ascii=False, indent=1)
        return {"ok": True}
    if a == "installer_ollama":
        threading.Thread(target=_installer_ollama, daemon=True).start()
        return {"ok": True}
    if a == "demarrer":
        return demarrer()
    if a in ("installer", "desinstaller") and not re.match(r"^[\w.\-:/]{1,200}$", nom):
        return {"erreur": "nom d'IA invalide (ex. llama3.2)"}
    if a == "hf_chercher":
        return _hf_chercher(str(c.get("texte") or "").strip(), int(c.get("limite") or 20))
    if a == "annuler_telechargement":
        if nom in _etat["telechargements"]:
            if _etat["telechargements"][nom]["status"].startswith("échec"):
                _etat["telechargements"].pop(nom, None)
            else:
                _annuler.add(nom)
        return {"ok": True}
    if a == "appliquer_groupe":
        return _appliquer_groupe(eq, c)
    if a == "ameliorer":
        return _ameliorer(str(c.get("texte") or "").strip())
    if a == "annuler_amelioration":
        return _annuler_amelioration()
    if a == "hf_fichiers":
        return _hf_fichiers(str(c.get("repo") or "").strip())
    if a == "installer_morceaux":
        r = _hf_fichiers(str(c.get("repo") or ""))
        v = next((v for v in r.get("versions", []) if v["quant"] == c.get("quant") and v["morceaux"] > 1), None)
        if not v:
            return {"erreur": r.get("erreur") or "version introuvable"}
        libre = shutil.disk_usage(morceaux.dossier_temp()).free
        if libre < v["octets"] * 2.1:
            return {"erreur": f"pas assez de place sur le disque : il faut environ {round(v['octets'] * 2.1 / 1e9)} Go libres (il y en a {round(libre / 1e9)})"}
        threading.Thread(target=_telecharger_morceaux, args=(r["repo"], v), daemon=True).start()
        return {"ok": True, "nom": v["nom"]}
    if a == "installer":
        threading.Thread(target=_telecharger, args=(nom,), daemon=True).start()
        return {"ok": True}
    if a == "desinstaller":
        try:
            _api("delete", {"model": nom}, methode="DELETE")
            return {"ok": True}
        except OSError as e:
            return {"erreur": str(e)[:200]}
    if a == "ajouter":
        n = len(eq["agents"])
        eq["agents"].append({"id": str(int(time.time() * 1000)), "x": 30 + n % 4 * 190, "y": 30 + n // 4 % 3 * 100, **_membre(c)})
        return _ecrire(eq)
    if a in ("modifier", "placer"):
        for m in eq["agents"]:
            if m["id"] == c.get("id"):
                m.update(_membre(c) if a == "modifier" else {"x": int(c.get("x", 0)), "y": int(c.get("y", 0))})
        if a == "modifier" and c.get("seule"):          # indépendante : plus de fil vers elle ni depuis elle
            eq["liens"] = [l for l in eq["liens"] if c.get("id") not in l]
        return _ecrire(eq)
    if a == "retirer":
        eq["agents"] = [m for m in eq["agents"] if m["id"] != c.get("id")]
        eq["liens"] = [l for l in eq["liens"] if c.get("id") not in l]
        eq["branches"] = [b for b in eq["branches"] if b[1] != c.get("id")]
        return _ecrire(eq)
    if a == "ajouter_outil":
        if c.get("type") not in ("web", "site", "connecteur", "appli"):
            return {"erreur": "type d'outil inconnu"}
        o = {"id": "o" + str(int(time.time() * 1000)), "type": c["type"], "x": int(c.get("x", 0)), "y": int(c.get("y", 0)), **_outil(c)}
        eq["outils"].append(o)
        if any(m["id"] == c.get("pour") for m in eq["agents"]):
            eq["branches"].append([o["id"], c["pour"]])
        _ecrire(eq)
        return {"ok": True, "id": o["id"]}
    if a in ("modifier_outil", "placer_outil"):
        for o in eq["outils"]:
            if o["id"] == c.get("id"):
                o.update(_outil(c) if a == "modifier_outil" else {"x": int(c.get("x", 0)), "y": int(c.get("y", 0))})
        return _ecrire(eq)
    if a in ("cerveau", "cerveau_supprimer", "cerveau_ajouter"):
        import cerveau
        if a == "cerveau_supprimer":
            cerveau.supprimer(str(c.get("id")))
        if a == "cerveau_ajouter":
            r = cerveau.ajouter(str(c.get("texte") or ""), str(c.get("sujet") or "general")[:30], "toi")
            if r.startswith("Leçon trop"):
                return {"erreur": r}
        return {"lecons": cerveau.liste()}
    if a == "fil":
        d = int(c.get("depuis") or 0)
        return {"fil": [x for x in _fil if x["n"] > d][-60:], "dernier": _fil_n[0]}
    if a.startswith("ecole_"):
        import entrainement as en
        try:
            if a == "ecole_importer":
                en.importer(c.get("nom", ""), c.get("donnees", ""), c.get("etiquette", ""))
            elif a == "ecole_supprimer":
                en.supprimer(c.get("id"))
            elif a == "ecole_renommer":
                en.renommer(c.get("id"), c.get("etiquette", ""))
            elif a == "ecole_image":
                en.file_ajouter(c.get("nom", ""), c.get("donnees", ""), c.get("mesure", ""))
            elif a == "ecole_retirer_image":
                en.file_retirer(c.get("id"))
            elif a == "ecole_demarrer":
                en.demarrer(str(c.get("modele") or ""), str(c.get("yeux") or ""))
            elif a == "ecole_arreter":
                en.arreter()
        except Exception as e:
            return {"erreur": str(e)[:300]}
        return {"exemples": [{k: v for k, v in x.items() if k != "dossier"} | {"dossier": x["dossier"]} for x in en.exemples()],
                "file": en.file_liste(), "historique": en.historique()[-120:], "etat": en.ETAT}
    if a == "blender_image":
        import blender
        try:
            return {"chemin": blender.garder_image(c.get("nom", ""), c.get("donnees", ""))}
        except Exception as e:
            return {"erreur": "image illisible : " + str(e)[:150]}
    if a == "blender_voir":
        import blender
        return blender.voir_dans_blender()
    if a == "blender_demarrer":
        import blender
        try:
            blender.blender_ouvrir()
            return {"ok": True}
        except Exception as e:
            return {"erreur": str(e)[:200]}
    if a == "blender_fermer":
        import blender
        return blender.fermer()
    if a == "vision":
        return {"modeles": [m["nom"] for m in etat()["modeles"] if "vision" in _capacites(m["nom"])]}
    if a == "navigateur_ouvrir":
        import navigateur
        navigateur.ouvrir("https://accounts.google.com")
        return {"ok": True}
    if a == "fenetres":
        import testeur
        return {"fenetres": testeur.fenetres()}
    if a == "retirer_outil":
        eq["outils"] = [o for o in eq["outils"] if o["id"] != c.get("id")]
        eq["branches"] = [b for b in eq["branches"] if b[0] != c.get("id")]
        return _ecrire(eq)
    if a == "brancher":
        b = [c.get("outil"), c.get("agent")]
        if any(o["id"] == b[0] for o in eq["outils"]) and any(m["id"] == b[1] for m in eq["agents"]) and b not in eq["branches"]:
            eq["branches"].append(b)
        return _ecrire(eq)
    if a == "debrancher":
        eq["branches"].pop(int(c.get("i", 0)))
        return _ecrire(eq)
    if a == "eco_ram":
        eq["eco_ram"] = bool(c.get("valeur"))
        return _ecrire(eq)
    if a == "liberer":
        _liberer()
        return {"ok": True}
    if a == "hors_ligne":
        eq["hors_ligne"] = bool(c.get("valeur"))
        return _ecrire(eq)
    if a in ("couper_depart", "relier_depart"):
        i = str(c.get("id") or "")
        eq["sans_depart"] = [x for x in eq["sans_depart"] if x != i] + ([i] if a == "couper_depart" else [])
        return _ecrire(eq)
    if a == "lier":
        l = [c.get("de"), c.get("a")]
        if l[0] != l[1] and l not in eq["liens"] and [l[1], l[0]] not in eq["liens"]:
            eq["liens"].append(l)
            for m in eq["agents"]:                     # un fil = elle n'est plus indépendante
                if m["id"] in l:
                    m["seule"] = False
        return _ecrire(eq)
    if a == "delier":
        eq["liens"].pop(int(c.get("i", 0)))
        return _ecrire(eq)
    if a == "lancer":
        if _mission["etat"] in ("en cours", "question"):
            return {"erreur": "une mission tourne déjà"}
        if suivi._banc["actif"]:
            return {"erreur": "l'essai de vitesse des IA tourne : attends la fin ou arrête-le (Suivi et réglages)"}
        if not eq["agents"] or not str(c.get("texte") or "").strip():
            return {"erreur": "ajoute au moins une IA et écris la mission"}
        _qui[0] = "Claude" if c.get("qui") == "Claude" else ""
        _stop.clear()
        threading.Thread(target=_lancer, args=(str(c["texte"]).strip(), c.get("mode"), max(1, min(5, int(c.get("tours") or 1)))),
                         daemon=True).start()
        return {"ok": True}
    if a == "repondre":
        _mission["messages"].append({"de": "Toi", "texte": str(c.get("texte") or "").strip() or "Fais comme tu veux.", "t": time.time()})
        _reponse.set()
        return {"ok": True}
    if a == "arreter":
        _stop.set()
        return {"ok": True}
    return {"erreur": "action inconnue"}
