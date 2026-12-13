#!/usr/bin/env python3
"""Vérification automatique après chaque modification de Claude (hook PostToolUse de Claude Code).
Erreur trouvée -> message sur stderr + code 2 : Claude est prévenu tout seul, sans lancer de vérification lui-même.
Chaque résultat est noté dans /tmp/accueil-verifs.jsonl, affiché dans le Journal (vue En direct).
Usage manuel : python3 verifie.py fichier…"""
import json, os, re, subprocess, sys, time

JOURNAL = "/tmp/accueil-verifs.jsonl"
GJS = """const [, b] = imports.gi.GLib.file_get_contents(ARGV[0]);
try { new Function(new TextDecoder().decode(b)); } catch (e) { print((e.lineNumber || 2) - 2 + ': ' + e.message); }"""


def js(src, decalage=0):
    tmp = f"/tmp/verif-{os.getpid()}.js"
    with open(tmp, "w") as f:
        f.write(src)
    try:
        r = subprocess.run(["gjs", "-c", GJS, tmp], capture_output=True, text=True, timeout=20).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return None
    finally:
        os.remove(tmp)
    if not r:
        return None
    n, _, msg = r.partition(": ")
    return f"ligne {int(n) + decalage if n.lstrip('-').isdigit() else n} : {msg}"


def verifier(chemin):
    ext = os.path.splitext(chemin)[1].lower()
    try:
        src = open(chemin, encoding="utf-8", errors="replace").read()
    except OSError:
        return None
    if ext == ".py":
        try:
            compile(src, chemin, "exec")
        except SyntaxError as e:
            return f"ligne {e.lineno} : {e.msg}"
    elif ext == ".js":
        return js(src)
    elif ext == ".json":
        try:
            json.loads(src)
        except ValueError as e:
            return str(e)
    elif ext in (".sh", ".bash") or src.startswith("#!/bin/sh") or src.startswith("#!/bin/bash"):
        r = subprocess.run(["bash", "-n", chemin], capture_output=True, text=True)
        return r.stderr.strip() or None
    elif ext in (".html", ".htm"):
        for m in re.finditer(r"<script(?![^>]*\bsrc=)(?![^>]*type=[\"'](?:module|importmap|application/json))[^>]*>(.*?)</script>", src, re.S | re.I):
            err = js(m.group(1), src.count("\n", 0, m.start(1)))
            if err:
                return "script intégré, " + err
    elif ext == ".css":
        sans = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
        if sans.count("{") != sans.count("}"):
            return f"accolades déséquilibrées ({sans.count('{')} « {{ » pour {sans.count('}')} « }} »)"
    return None


def noter(chemin, err):
    if not os.environ.get("ACCUEIL_CONNECTE"):     # conversation non connectée / Claude Code du terminal : rien dans l'Assistant IA
        return
    try:
        lignes = open(JOURNAL).readlines()[-300:] if os.path.exists(JOURNAL) else []
        lignes.append(json.dumps({"h": round(time.time(), 1), "t": os.environ.get("ACCUEIL_TACHE", ""), "f": chemin, "ok": not err, "m": err or ""}, ensure_ascii=False) + "\n")
        with open(JOURNAL, "w") as f:
            f.writelines(lignes)
    except OSError:
        pass


def main():
    if len(sys.argv) > 1:
        chemins = sys.argv[1:]
    else:
        try:
            ti = (json.load(sys.stdin) or {}).get("tool_input") or {}
        except ValueError:
            return 0
        chemins = [ti.get("file_path") or ti.get("notebook_path") or ""]
    erreurs = []
    for c in filter(None, chemins):
        err = verifier(c)
        noter(c, err)
        if err:
            erreurs.append(f"{c} — {err}")
    if erreurs:
        print("Vérification automatique : erreur de syntaxe\n" + "\n".join(erreurs), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
