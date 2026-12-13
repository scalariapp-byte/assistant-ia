#!/usr/bin/env python3
"""Skills de Claude Code gérés depuis l'Assistant IA.

Un skill = un dossier ~/.claude/skills/<nom>/SKILL.md (en-tête name + description, puis les instructions).
Désactivé : rangé dans ~/.claude/skills-desactives (Claude ne le voit plus). Supprimé : mis dans
~/.claude/skills-corbeille (récupérable), jamais effacé.
"""
import os
import re
import shutil
import time

ACTIFS = os.path.expanduser("~/.claude/skills")
OFF = os.path.expanduser("~/.claude/skills-desactives")
CORBEILLE = os.path.expanduser("~/.claude/skills-corbeille")
NOM_OK = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


def _lire(dossier, nom):
    try:
        with open(os.path.join(dossier, nom, "SKILL.md"), encoding="utf-8") as f:
            t = f.read()
    except OSError:
        return None
    desc, corps = "", t
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", t, re.S)
    if m:
        corps = m[2]
        d = re.search(r"^description:\s*(.*)$", m[1], re.M)
        desc = d[1].strip().strip('"').strip("'") if d else ""
    return {"nom": nom, "description": desc, "texte": corps.strip(), "actif": dossier == ACTIFS}


def liste():
    res = []
    for d in (ACTIFS, OFF):
        if os.path.isdir(d):
            res += [s for s in (_lire(d, n) for n in sorted(os.listdir(d))) if s]
    return res


def actifs():
    return [s for s in liste() if s["actif"]]


def _ou(nom):
    return next((d for d in (ACTIFS, OFF) if os.path.isfile(os.path.join(d, nom, "SKILL.md"))), None)


def enregistrer(nom, description, texte):
    nom = str(nom or "").strip().lower()
    description = " ".join(str(description or "").split())[:1000]
    texte = str(texte or "").strip()
    if not NOM_OK.match(nom):
        return {"erreur": "nom : minuscules, chiffres et tirets seulement (ex. resume-reunion)"}
    if not description or not texte:
        return {"erreur": "il faut une description (quand l'utiliser) et des instructions"}
    dossier = os.path.join(_ou(nom) or ACTIFS, nom)
    os.makedirs(dossier, exist_ok=True)
    with open(os.path.join(dossier, "SKILL.md"), "w", encoding="utf-8") as f:
        f.write(f"---\nname: {nom}\ndescription: {description.replace(chr(10), ' ')}\n---\n\n{texte}\n")
    return {"ok": True}


def basculer(nom):
    d = _ou(str(nom or ""))
    if not d:
        return {"erreur": "skill introuvable"}
    vers = OFF if d == ACTIFS else ACTIFS
    os.makedirs(vers, exist_ok=True)
    shutil.move(os.path.join(d, nom), os.path.join(vers, nom))
    return {"ok": True, "actif": vers == ACTIFS}


def supprimer(nom):
    d = _ou(str(nom or ""))
    if not d:
        return {"erreur": "skill introuvable"}
    os.makedirs(CORBEILLE, exist_ok=True)
    shutil.move(os.path.join(d, nom), os.path.join(CORBEILLE, f"{nom}-{time.strftime('%Y%m%d-%H%M%S')}"))
    return {"ok": True}


def action(corps):
    a = corps.get("action")
    if a == "enregistrer":
        return enregistrer(corps.get("nom"), corps.get("description"), corps.get("texte"))
    if a == "basculer":
        return basculer(corps.get("nom"))
    if a == "supprimer":
        return supprimer(corps.get("nom"))
    return {"erreur": "action inconnue"}


# ---------- Catalogue : groupes (dépôt officiel anthropics/skills) et recherche sur GitHub ----------
import json as _json
import urllib.parse
import urllib.request

OFFICIEL = "anthropics/skills"
GROUPES = [
    ("Documents bureautiques", "Lire et créer des Word, Excel, PowerPoint et PDF.", ["docx", "xlsx", "pptx", "pdf"]),
    ("Design et création", "Affiches, art génératif, thèmes, interfaces soignées, GIF animés.",
     ["canvas-design", "algorithmic-art", "theme-factory", "frontend-design", "brand-guidelines", "slack-gif-creator"]),
    ("Développement", "Créer des connecteurs MCP, tester des applis web, utiliser l'API Claude.",
     ["mcp-builder", "webapp-testing", "web-artifacts-builder", "claude-api", "skill-creator"]),
    ("Écriture et communication", "Rédiger à deux des documents, messages internes.", ["doc-coauthoring", "internal-comms"]),
]
_cache = {}


def _get(url, brut=False):
    if url in _cache and time.time() - _cache[url][0] < 600:
        return _cache[url][1]
    req = urllib.request.Request(url, headers={"User-Agent": "assistant-ia", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        d = r.read().decode("utf-8", "replace")
    v = d if brut else _json.loads(d)
    _cache[url] = (time.time(), v)
    return v


def _analyser(t):
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", t, re.S)
    if not m:
        return {"name": "", "description": "", "texte": t.strip()}
    g = lambda k: (re.search(rf"^{k}:\s*(.*)$", m[1], re.M) or [None, ""])[1].strip().strip('"').strip("'")
    return {"name": g("name"), "description": g("description"), "texte": m[2].strip()}


def groupes():
    installes = {s["nom"] for s in liste()}
    return [{"nom": n, "resume": r, "skills": [{"repo": OFFICIEL, "chemin": f"skills/{k}/SKILL.md", "nom": k, "installe": k in installes} for k in ks]}
            for n, r, ks in GROUPES]


def github_chercher(q):
    q = " ".join(str(q or "").split())[:80]
    d = _get("https://api.github.com/search/repositories?per_page=40&q=" + urllib.parse.quote(f"{q} claude skill".strip()))
    res = []
    for x in d.get("items", []):      # seulement ce qui concerne Claude : « claude » ET « skill » dans le nom, la description ou les sujets
        t = " ".join([x["full_name"], x.get("description") or "", " ".join(x.get("topics") or [])]).lower()
        sujets = " ".join(x.get("topics") or []).lower()
        if "claude" in t and ("skill" in x["name"].lower() or "skill" in sujets):   # un dépôt DE skills, pas un projet qui en parle
            res.append({"repo": x["full_name"], "description": x.get("description") or "", "etoiles": x.get("stargazers_count", 0)})
    return res[:15]


def github_explorer(repo):
    """Les SKILL.md d'un dépôt (au plus 200)."""
    if not re.match(r"^[\w.-]+/[\w.-]+$", str(repo or "")):
        return {"erreur": "dépôt invalide"}
    info = _get(f"https://api.github.com/repos/{repo}")
    arbre = _get(f"https://api.github.com/repos/{repo}/git/trees/{info.get('default_branch', 'main')}?recursive=1")
    chemins = [x["path"] for x in arbre.get("tree", []) if x["path"].endswith("SKILL.md")][:200]
    installes = {s["nom"] for s in liste()}
    return [{"repo": repo, "chemin": c, "nom": (c.rsplit("/", 2)[-2] if "/" in c else repo.split("/")[1]).lower(),
             "installe": (c.rsplit("/", 2)[-2] if "/" in c else "").lower() in installes} for c in chemins]


def github_apercu(repo, chemin):
    if not re.match(r"^[\w.-]+/[\w.-]+$", str(repo or "")) or ".." in str(chemin) or not str(chemin).endswith("SKILL.md"):
        return {"erreur": "adresse invalide"}
    a = _analyser(_get(f"https://raw.githubusercontent.com/{repo}/HEAD/{urllib.parse.quote(chemin)}", brut=True))
    return {"repo": repo, "chemin": chemin, "nom": a["name"] or chemin.rsplit("/", 2)[-2], **a}


def installer_github(repo, chemin, actif=True):
    """Installe le skill avec les fichiers de son dossier (scripts, modèles : 80 fichiers et 5 Mo au plus)."""
    a = github_apercu(repo, chemin)
    if a.get("erreur"):
        return a
    nom = re.sub(r"[^a-z0-9-]+", "-", (a["nom"] or "").lower()).strip("-")[:64]
    r = enregistrer(nom, a["description"] or f"Skill {nom} (de {repo})", a["texte"])
    if not r.get("ok"):
        return r
    dossier = os.path.join(_ou(nom), nom)
    base = chemin.rsplit("/", 1)[0] + "/" if "/" in chemin else ""
    try:
        info = _get(f"https://api.github.com/repos/{repo}")
        arbre = _get(f"https://api.github.com/repos/{repo}/git/trees/{info.get('default_branch', 'main')}?recursive=1")
        total = 0
        for x in [x for x in arbre.get("tree", []) if x["type"] == "blob" and x["path"].startswith(base) and x["path"] != chemin][:80]:
            if x.get("size", 0) > 1_000_000 or total > 5_000_000 or ".." in x["path"]:
                continue
            req = urllib.request.Request(f"https://raw.githubusercontent.com/{repo}/HEAD/{urllib.parse.quote(x['path'])}", headers={"User-Agent": "assistant-ia"})
            with urllib.request.urlopen(req, timeout=20) as rep:
                octets = rep.read()
            cible = os.path.normpath(os.path.join(dossier, x["path"][len(base):]))
            if not cible.startswith(os.path.normpath(dossier) + os.sep):
                continue
            os.makedirs(os.path.dirname(cible), exist_ok=True)
            with open(cible, "wb") as f:
                f.write(octets)
            total += len(octets)
    except Exception:
        pass                                  # le SKILL.md suffit pour la plupart des skills
    with open(os.path.join(dossier, "source.txt"), "w", encoding="utf-8") as f:
        f.write(f"https://github.com/{repo}/blob/HEAD/{chemin}\n")
    if not actif:
        basculer(nom)
    return r


DEPART = ["docx", "xlsx", "pptx", "pdf", "frontend-design", "canvas-design", "theme-factory", "doc-coauthoring",
          "skill-creator", "mcp-builder", "webapp-testing"]


def amorcer():
    """Une seule fois : installe des skills officiels de départ, désactivés (aucun token tant qu'on ne les active pas)."""
    marque = os.path.expanduser("~/.claude/skills-depart-installes")
    if os.path.exists(marque):
        return 0
    deja, n = {s["nom"] for s in liste()}, 0
    for k in DEPART:
        if k not in deja and installer_github(OFFICIEL, f"skills/{k}/SKILL.md", actif=False).get("ok"):
            n += 1
    with open(marque, "w") as f:
        f.write(time.strftime("%F"))
    return n


_action_base = action


def action(corps):
    if corps.get("action") == "installer":
        try:
            return installer_github(corps.get("repo"), corps.get("chemin"))
        except Exception as e:
            return {"erreur": f"GitHub injoignable ({e.__class__.__name__})"}
    return _action_base(corps)
