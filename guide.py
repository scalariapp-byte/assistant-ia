#!/usr/bin/env python3
"""Projets et guide de Claude (calcul 100 % local : aucun token dépensé pour le préparer).

Un projet = un objectif principal + les choix du questionnaire (type, langage...) + ses conversations Claude
(chaque échange : demande, début de réponse, fichiers modifiés, fiches du journal ajoutées). Le projet « accueil »
reçoit tout ce qui n'est relié à rien. Affiché en diagramme dans l'app Journal (onglet Projets).

À chaque demande, serveur.py met un mini-mémo (~450 tokens max) en tête du message (pas dans les consignes système :
sinon le cache de Claude est refait à chaque demande, ~4 500 tokens recalculés au lieu de ~1 400) :
  - toujours si un projet est choisi : son nom, son objectif, ses choix (1 ligne) ;
  - en mode « une demande à la fois » : les 2 derniers échanges du projet + les fiches du journal proches.
Données : journal/projets.json.
  py guide.py "texte de la demande" [projet]    # affiche le mémo (pour tester)
"""
import json
import os
import re
import sys
import threading
import time


def _net(t):
    return re.sub(r'\*\*|\|?\s*:?-{3,}:?\s*\||\|', ' ', t)

DOSSIER = os.path.dirname(os.path.abspath(__file__))
FICHIER = os.path.join(DOSSIER, "journal", "projets.json")
GARDER = 2          # échanges rappelés dans le mémo
MAX = 2800          # caractères maximum du mémo (~700 tokens, avec le code déjà localisé)
verrou = threading.Lock()
finis = set()

sys.path.insert(0, DOSSIER)
try:
    import journal
except Exception:       # le guide ne doit jamais empêcher d'envoyer une demande
    journal = None

ACCUEIL = {"id": "accueil", "nom": "Écran d'accueil", "objectif": "Mon écran d'accueil maison (~/accueil) : bureau façon Mac, "
           "apps, Claude Code intégré.", "choix": {"Type": "Application web", "Langages": "Python + HTML/CSS/JS"}, "conv": []}


def court(t, n):
    t = " ".join(str(t or "").split())
    return t if len(t) <= n else t[:n - 1] + "…"


def charger():
    try:
        with open(FICHIER, encoding="utf-8") as f:
            p = json.load(f)
    except (OSError, ValueError):
        p = []
    if not any(x["id"] == "accueil" for x in p):
        p.append(dict(ACCUEIL, date=time.strftime("%Y-%m-%d")))
    return p


def sauver(p):
    os.makedirs(os.path.dirname(FICHIER), exist_ok=True)
    with open(FICHIER + ".tmp", "w", encoding="utf-8") as f:
        json.dump(p, f, ensure_ascii=False, indent=1)
    os.replace(FICHIER + ".tmp", FICHIER)


def projet_de(session, voulu, p=None):
    """Le projet d'une conversation : celui où elle est déjà, sinon celui choisi, sinon « accueil »."""
    p = p or charger()
    if session:
        for x in p:
            if any(c["id"] == session for c in x["conv"]):
                return x
    return next((x for x in p if x["id"] == voulu), None) or next(x for x in p if x["id"] == "accueil")


# Le « bout de code » qui interdit à Claude de parler : mis dans chaque mémo, en premier des consignes.
# Écrit pour une IA, pas pour un humain : style télégraphique, le moins de tokens possible.
SILENCE = "SILENCE: 0 texte avant/entre actions sauf, juste avant chaque Edit/Write, 1 ligne « → <ce que ça change pour l'utilisateur, mots simples, 0 nom de fichier/fonction> »; 0 question/QCM à l'utilisateur: agir directement. Fin: tableau md seul (+Problème/Solution si échec restant)."


# toujours envoyée (même en conversation reprise) : l'app pousse Claude à écrire le moins de code possible
CODE_MIN = "CODE MIN: réutiliser fonctions/styles/fichiers existants; 0 fichier/fonction nouveau évitable; 0 commentaire, gestion d'erreur, option non demandés; plus petit diff."

# demandes envoyées par l'onglet « Questions » de l'Assistant IA : répondre, ne rien modifier
QUESTION = ("QUESTION sur l'app ~/accueil (Python serveur.py + index.html/*.js): répondre en français simple, le minimum: 1-3 phrases ou puces courtes, 0 paragraphe long, 0 intro/récap, 0 nuance non demandée; "
            "lire code/journal de l'app si besoin; 0 lecture des autres projets (dossiers, fiches, conversations) ni de projets.json; 0 modification, 0 fiche journal, 0 relance.")


def sous_probable(demande, fiches=()):
    """Devine le sous-projet (journal.py --sous) : celui le plus fréquent parmi les fiches proches de la demande."""
    if not journal:
        return ""
    try:
        r = list(fiches) or [f for s, f in journal.chercher(demande, scores=True)[:5] if s >= 1.5]
        noms = [f.get("sous") for f in r if f.get("sous")]
        return max(set(noms), key=noms.count) if noms else ""
    except Exception:
        return ""


def en_direct(tache, voulu, demande, fichier=None):
    """Pendant la réponse : la demande apparaît tout de suite dans le diagramme du projet (rangée dans son
    sous-projet probable), et chaque fichier modifié s'y ajoute. Remplacée par la vraie conversation à la fin (noter)."""
    with verrou:
        if tache in finis:
            return
        p = charger()
        x = next((y for y in p if any(c["id"] == tache for c in y["conv"])), None) or projet_de("", voulu, p)
        c = next((c for c in x["conv"] if c["id"] == tache), None)
        if not c:
            c = {"id": tache, "en_cours": True, "titre": court(demande.split("\n\nFichiers joints")[0], 70), "date": int(time.time()),
                 "echanges": 0, "fichiers": [], "fiches": [], "demande": court(demande, 200), "reponse": "",
                 "sous": sous_probable(demande)}
            x["conv"].append(c)
        f = (fichier or "").replace(os.path.expanduser("~") + "/", "~/")
        if f and f not in c["fichiers"]:
            c["fichiers"].append(f)
        sauver(p)


def fin_direct(tache):
    """Fin de la réponse : retire la demande « en cours » du diagramme (noter met la vraie conversation)."""
    with verrou:
        finis.add(tache)
        p = charger()
        for x in p:
            x["conv"] = [c for c in x["conv"] if c["id"] != tache]
        sauver(p)


def noter(session, voulu, demande, reponse, outils, fiches=()):
    """Appelé par serveur.py après chaque échange."""
    fichiers = []
    for o in outils or []:
        e = o.get("entree") or {}
        if o.get("nom") in ("Edit", "Write", "NotebookEdit") and e.get("file_path"):
            f = e["file_path"].replace(os.path.expanduser("~") + "/", "~/")
            if f not in fichiers:
                fichiers.append(f)
    with verrou:
        p = charger()
        x = projet_de(session, voulu, p)
        c = next((c for c in x["conv"] if c["id"] == session), None)
        if not c:
            c = {"id": session, "titre": court(demande.split("\n\nFichiers joints")[0], 70), "echanges": 0, "fichiers": [], "fiches": []}
            x["conv"].append(c)
        c.update(date=int(time.time()), echanges=c["echanges"] + 1, demande=court(demande, 200), reponse=court(reponse, 220),
                 fichiers=(c["fichiers"] + [f for f in fichiers if f not in c["fichiers"]])[-8:],
                 fiches=c["fiches"] + [i for i in fiches if i not in c["fiches"]])
        sauver(p)
    return x["id"]


def memo(demande, voulu="", session="", unique=True):
    x = projet_de(session, voulu)
    lignes = []
    if x["id"] != "accueil" or unique:
        choix = ", ".join(f"{k} : {v}" for k, v in (x.get("choix") or {}).items())
        lignes.append(f"Projet: {x['nom']}. But: {court(x.get('objectif'), 220)}" + (f" ({court(choix, 700)})" if choix else ""))
        if x.get("dossier"):
            lignes.append(f"Dossier: {x['dossier']}")
    if unique:
        lignes[0] += " Mode 1 demande, sans historique."
        der = sorted(x["conv"], key=lambda c: c.get("date", 0))[-GARDER:]
        if der:
            lignes.append("Demandes récentes (ancien→récent):")
            for c in der:
                l = f"- {court(c['demande'], 130)} → {court(_net(c['reponse']), 150)}"
                lignes.append(l + (f" [{','.join(c['fichiers'][-4:])}]" if c.get("fichiers") else ""))
        if journal:
            try:     # fiches proches : seulement celles de ce projet (toutes pour l'accueil)
                miens = None if x["id"] == "accueil" else {i for c in x["conv"] for i in c.get("fiches", [])}
                # seulement les fiches vraiment proches (score >= 1,5 et au moins la moitié du meilleur), sans les captures
                autres = {i for y in charger() if y["id"] != "accueil" for c in y["conv"] for i in c.get("fiches", [])} if demande.startswith("QUESTION:") else set()
                r = [(s, f) for s, f in journal.chercher(demande, scores=True) if (miens is None or f["id"] in miens) and f["id"] not in autres]
                fiches = [f for s, f in r[:3] if s >= 1.5 and s >= r[0][0] / 2]
            except Exception:
                fiches = []
            if fiches:
                lignes.append("Fiches proches: " + "; ".join(
                    f"#{f['id']} {court(f.get('titre'), 60)} [{','.join(f.get('fichiers', [])[:3])}]" for f in fiches))
                # recherches anticipées : où est ce code AUJOURD'HUI (lignes recalculées), pour ne pas avoir à le chercher
                ou = []
                for f in fiches:
                    try:
                        ou += [f"{c['f']}:{c['ligne']} ({court(c['a'], 40)})" for c in journal.localiser(f) if c["ligne"]]
                    except Exception:
                        pass
                if ou:
                    lignes.append("Code déjà localisé (aller direct): " + "; ".join(dict.fromkeys(ou[:6])))
            nf = len({y for f in fiches for y in f.get("fichiers", [])})
            lignes.append(f"PLAN TOKENS: viser ≤{4 + 2 * nf if nf else 8} étapes; " + ("code localisé → sed -n direct, 0 recherche; " if fiches else "1 grep -n groupé pour localiser; ")
                          + "web = WebSearch seulement (l'app cherche, tu attends); l'app bloque les détours ([APP]) : suivre son conseil.")
            sous = sous_probable(demande, fiches)
            if sous:
                lignes.append(f"Fiche de fin: --sous \"{sous}\" (pas besoin de journal.py sous).")
        # chaque étape relit toute la conversation : moins d'étapes = le plus gros gain (mesuré : 102 étapes → 5,7 M tokens relus)
        lignes.append("ÉCO: chaque étape relit tout. Grouper commandes indépendantes en 1 appel; lire lignes utiles (grep -n, sed -n); "
                      "ne pas relire fichier modifié; éditer via Edit/Write (pas sed/heredoc); syntaxe auto-vérifiée → 0 test/vérif. "
                      "Appels indépendants (plusieurs Read/Bash/Edit sur fichiers différents) dans le MÊME message = 1 seule étape. "
                      "Images: l app les décrit en texte ([APP]), relire seulement si la vue est indispensable.")
        # remplace la « mémoire auto » de Claude Code, coupée en mode Économie (~1 100 tokens de moins par demande)
        lignes.append("JOURNAL (jamais relire anciennes convs): py " + os.path.join(DOSSIER, "journal.py").replace(os.sep, "/") + " cherche <mots>|voir|code <n°>. "
                      "Fin: journal.py ajoute --type realisation|bug|image --titre --texte (≤300 car., télégraphique) --fichiers --mots --code \"fichier::repère\" "
                      "--sous \"<sous>\"" + (" --projet " + x["id"] if x["id"] != "accueil" else "") +
                      ("; puis ~/accueil/relancer-apres.sh (jamais relancer serveur). "
                       "Sauvegardes: ~/accueil-sauvegardes/<nouveau dossier> (jamais ~/accueil)." if x["id"] == "accueil" else "."))
    # SILENCE : l'app Assistant IA raconte elle-même les actions (vue « En direct ») ; Claude ne doit pas parler.
    lignes[1:1] = [QUESTION] if demande.startswith("QUESTION:") else [SILENCE, CODE_MIN]     # juste après le titre : jamais coupées
    texte = "\n".join(lignes)
    if len(texte) > MAX:      # trop long : on raccourcit le milieu, jamais la dernière ligne (consignes du journal)
        debut = "\n".join(lignes[:-1])
        texte = debut[:max(0, MAX - len(lignes[-1]) - 2)] + "…\n" + lignes[-1]
    return texte


def action(corps):
    """Depuis l'app Journal : creer | modifier | supprimer | relier (une conversation) | delier."""
    with verrou:
        p = charger()
        a, i = corps.get("action"), str(corps.get("id") or "")
        x = next((x for x in p if x["id"] == i), None)
        if a == "creer":
            nom = court(corps.get("nom"), 60)
            if not nom or not str(corps.get("objectif") or "").strip():
                return {"erreur": "nom et objectif obligatoires"}
            base = re.sub(r"[^a-z0-9]+", "-", (journal.norm(nom) if journal else nom.lower())).strip("-")[:30] or "projet"
            i, n = base, 2
            while any(y["id"] == i for y in p):
                i, n = f"{base}-{n}", n + 1
            choix = {court(k, 40): court(v, 200) for k, v in (corps.get("choix") or {}).items() if v}
            x = {"id": i, "nom": nom, "objectif": court(corps.get("objectif"), 400), "choix": choix,
                 "date": time.strftime("%Y-%m-%d"), "conv": [], "dossier": (os.path.join("C:" + os.sep, "Projets", i) if os.name == "nt" else f"~/projets/{i}")}
            try:
                os.makedirs(os.path.expanduser(x["dossier"]), exist_ok=True)   # tous les projets au même endroit
            except OSError:
                pass
            p.insert(0, x)
        elif not x:
            return {"erreur": "projet introuvable"}
        elif a == "modifier":
            for k in ("nom", "objectif"):
                if str(corps.get(k) or "").strip():
                    x[k] = court(corps[k], 400)
        elif a == "supprimer" and i == "accueil":
            return {"erreur": "le projet Écran d'accueil ne peut pas être supprimé"}
        elif a == "supprimer":
            acc = next(y for y in p if y["id"] == "accueil")
            acc["conv"] += x["conv"]          # ses conversations ne sont pas perdues
            p.remove(x)
        elif a == "dossier":                   # emplacement des fichiers du projet
            x["dossier"] = court(corps.get("dossier"), 300)
        elif a == "ouvrir":                    # ouvre le dossier du projet sur ce PC
            d = os.path.expanduser(str(x.get("dossier") or "").split(" ; ")[0].split(" (")[0].strip())
            if not os.path.isdir(d):
                return {"erreur": "dossier introuvable sur ce PC : " + (x.get("dossier") or "non indiqué")}
            import subprocess
            subprocess.Popen(["explorer", d] if os.name == "nt" else ["xdg-open", d])
            return {"ok": True}
        elif a == "partage":                   # partager (ou non) ce projet avec l'autre PC (sync_pi.py)
            x["partage"] = bool(corps.get("actif"))
        elif a == "ssh":                       # interrupteur SSH du projet (False = commandes ssh refusées)
            x["ssh"] = bool(corps.get("actif"))
        elif a == "relier":
            s = str(corps.get("session") or "")
            deja = None
            for y in p:                        # une conversation n'est que dans un projet
                for c in [c for c in y["conv"] if c["id"] == s]:
                    y["conv"].remove(c)
                    deja = c
            if deja:
                x["conv"].append(deja)
            elif s:
                x["conv"].append({"id": s, "titre": court(corps.get("titre"), 70), "date": int(time.time()),
                                      "echanges": 0, "fichiers": [], "fiches": [], "demande": "", "reponse": ""})
        sauver(p)
        return {"ok": True, "id": x["id"] if a != "supprimer" else ""}


def web(consigne):
    """Recherche faite par un petit Claude (Haiku) à part. "" si elle échoue : Claude fait alors la recherche lui-même."""
    import subprocess
    try:
        r = subprocess.run(["claude", "-p", consigne + " Réponds en 12 lignes max : faits utiles + URL sources, rien d'autre.",
                        "--model", "haiku", "--tools", "WebSearch,WebFetch,Read", "--allowedTools", "WebSearch,WebFetch,Read",
                        "--disable-slash-commands"], capture_output=True, text=True, timeout=170, stdin=subprocess.DEVNULL,
                           env=dict(os.environ, CLAUDE_CODE_DISABLE_AUTO_MEMORY="1"))
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout.strip()[:3000] if r.returncode == 0 else ""


def garde():
    """Hook PreToolUse : l'app fait le web à la place de Claude (il attend) et l'arrête avant un mauvais chemin."""
    e = json.load(sys.stdin)
    nom, x = e.get("tool_name"), e.get("tool_input") or {}
    fic = f"/tmp/accueil-garde-{e.get('session_id', '')}.json"
    try:
        with open(fic) as f:
            s = json.load(f)
    except (OSError, ValueError):
        s = {"n": 0, "modif": 0, "lus": [], "cmds": [], "dits": []}
    s["n"] += 1
    cmd, p = str(x.get("command") or ""), str(x.get("file_path") or "")
    raison, avis = None, None
    if nom == "WebSearch":
        r = web(f"Recherche web : {x.get('query')}.")
        raison = ("[APP] Recherche faite par l'app (tu étais en pause), résultat :\n" + r) if r else None
    elif nom == "WebFetch":
        r = web(f"Lis {x.get('url')} et extrais : {x.get('prompt')}.")
        raison = ("[APP] Page lue par l'app (tu étais en pause), résultat :\n" + r) if r else None
    elif re.search(r"\b(curl|wget)\b[^|;&]*https?://(?!127\.0\.0\.1|localhost)", cmd):
        raison = "[APP] Pas de web direct : appelle WebSearch, l'app cherche à ta place et te relance avec le résultat."
    elif re.search(r"\b(pkill|killall|kill)\b.*serveur|python3?\s+\S*serveur\.py", cmd):
        raison = "[APP] Ne jamais relancer le serveur : ~/accueil/relancer-apres.sh à la fin."
    elif nom == "Read" and p in s["lus"] and not x.get("offset"):
        avis = (f"lu:{p}:{s['modif']}", "[APP] Fichier déjà lu et pas modifié depuis : réutilise-le, ou grep -n / sed -n sur les lignes utiles.")
    elif nom == "Bash" and f"{cmd}|{s['modif']}" in s["cmds"]:
        avis = (f"cmd:{cmd}:{s['modif']}", "[APP] Même commande déjà lancée, rien n'a changé depuis : même résultat, avance.")
    elif nom == "Bash" and re.fullmatch(r"\s*cat\s+(\S+)\s*", cmd) and os.path.isfile(os.path.expanduser(cmd.split()[1])) \
            and sum(1 for _ in open(os.path.expanduser(cmd.split()[1]), errors="ignore")) > 300:
        avis = (f"cat:{cmd}", "[APP] Gros fichier : grep -n puis sed -n sur les lignes utiles au lieu de tout lire.")
    elif nom == "Bash" and re.search(r"\b(find|grep\s+-\w*r\w*)\b.*\s(~|/|/home/\w+)/?(\s|$)", cmd):
        avis = (f"large:{cmd}", "[APP] Recherche trop large : cible ~/accueil (ou le dossier du projet).")
    elif nom == "Bash" and re.match(r"\s*(grep|rg)\s", cmd) and not re.search(r"[|;&`<>\n]|\$\(|\s-\w*[clLq]\b|\s-m\s?\d", cmd):
        # recherche simple sans limite : l'app la raccourcit (chaque ligne de résultat est relue à toutes les étapes suivantes)
        x = dict(x, command=cmd.rstrip() + " | cut -c1-220 | awk 'NR<=60; NR==61{print \"[APP] sortie coupée à 60 lignes : affine la recherche\"}'")
        s["cmds"] = (s["cmds"] + [f"{cmd}|{s['modif']}"])[-40:]
        with open(fic, "w") as f:
            json.dump(s, f)
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow", "updatedInput": x}}, ensure_ascii=False))
        return
    elif s["n"] >= 30:
        avis = ("etapes", "[APP] 30 étapes : chaque étape relit toute la conversation. Termine au plus court.")
    if avis and avis[0] not in s["dits"]:
        s["dits"].append(avis[0])
        raison = avis[1] + " (Relance la même action si elle est vraiment nécessaire.)"
    if not raison and nom == "Bash" and re.search(r"(^|[\s;&|(`])(ssh|scp|sftp|rsync)(\.exe)?(\s|$)", cmd):
        pr = os.environ.get("ACCUEIL_PROJET", "")
        if pr and next((y for y in charger() if y["id"] == pr), {}).get("ssh") is False:
            raison = ("Connexion SSH coupée pour ce projet (interrupteur SSH dans l'Assistant IA). "
                      "Fais sans SSH, ou demande à l'utilisateur de la rallumer.")
    if raison:
        pass
    elif nom == "Read":
        s["lus"].append(p)
    elif nom in ("Edit", "Write"):
        s["modif"] += 1
        s["lus"] = [y for y in s["lus"] if y != p]
    elif nom == "Bash":
        s["cmds"] = (s["cmds"] + [f"{cmd}|{s['modif']}"])[-40:]
    with open(fic, "w") as f:
        json.dump(s, f)
    if raison:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": raison}}, ensure_ascii=False))


if __name__ == "__main__" and sys.argv[1:] == ["garde"]:
    garde()
elif __name__ == "__main__":
    print(memo(sys.argv[1] if len(sys.argv) > 1 else "", sys.argv[2] if len(sys.argv) > 2 else ""))
