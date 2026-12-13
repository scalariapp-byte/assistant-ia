#!/usr/bin/env python3
"""Connecteurs (serveurs MCP) de Claude Code, gérés depuis l'Assistant IA, via « claude mcp »."""
import os
import re
import subprocess
import time

CLAUDE = os.environ.get("ACCUEIL_CLAUDE") or os.path.expanduser("~/.local/bin/claude" + (".exe" if os.name == "nt" else ""))
_cache = {"t": 0, "v": None}


def _claude(*args, timeout=90):
    return subprocess.run([CLAUDE, "mcp", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


def liste(maj=False):
    """[{nom, cible, etat, claudeai}] ; gardé 2 min (la commande vérifie chaque connecteur, c'est lent)."""
    if not maj and _cache["v"] is not None and time.time() - _cache["t"] < 120:
        return _cache["v"]
    try:
        r = _claude("list")
    except (OSError, subprocess.TimeoutExpired):
        return {"erreur": "claude mcp list ne répond pas"}
    v = []
    for l in r.stdout.splitlines():
        m = re.match(r"^(.+?): (.+) - (.+)$", l.strip())
        if m:
            nom = m[1]
            d = m[3].lower()
            etat = "connecté" if ("connected" in d and "not" not in d) or "✔" in m[3] else ("à autoriser" if "auth" in d else "erreur")
            v.append({"nom": nom, "cible": m[2], "etat": etat,
                      "detail": m[3].strip(), "claudeai": nom.startswith("claude.ai ")})
    _cache.update(t=time.time(), v=v)
    return v


def ajouter(nom, url):
    nom, url = str(nom or "").strip(), str(url or "").strip()
    if not re.match(r"^[A-Za-z0-9_-]{1,40}$", nom):
        return {"erreur": "nom : lettres, chiffres, - et _ (ex. sentry)"}
    if not re.match(r"^https?://\S+$", url):
        return {"erreur": "adresse : un lien http(s) vers le serveur MCP"}
    r = _claude("add", "--transport", "http", "-s", "user", nom, url)
    _cache["v"] = None
    return {"ok": True} if r.returncode == 0 else {"erreur": (r.stderr or r.stdout).strip()[:300]}


def retirer(nom):
    nom = str(nom or "")
    if nom.startswith("claude.ai "):
        return {"erreur": "connecteur claude.ai : à retirer sur claude.ai (Réglages > Connecteurs)"}
    r = _claude("remove", nom)
    _cache["v"] = None
    return {"ok": True} if r.returncode == 0 else {"erreur": (r.stderr or r.stdout).strip()[:300]}


def action(corps):
    a = corps.get("action")
    if a == "ajouter":
        return ajouter(corps.get("nom"), corps.get("url"))
    if a == "retirer":
        return retirer(corps.get("nom"))
    return {"erreur": "action inconnue"}
