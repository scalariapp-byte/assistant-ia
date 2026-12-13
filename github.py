"""Envoi d'un projet sur GitHub par l'Assistant IA (GitHub CLI « gh » + git).
La connexion se fait dans une fenêtre gh (navigateur) : l'app ne voit jamais le mot de passe."""
import os, re, shutil, subprocess
import guide

IGNORE = """# Ajouté par l'Assistant IA : ces fichiers ne partent jamais sur GitHub
.env
.env.*
*.keystore
*.jks
key.properties
local.properties
google-services.json
*.pem
*.key
id_rsa*
secrets*
build/
.gradle/
.idea/
node_modules/
__pycache__/
*.pyc
*.apk
*.aab
.venv/
venv/
*.log
.DS_Store
Thumbs.db
""".splitlines()
SENSIBLE = re.compile(r"(^|/)(\.env|key\.properties|local\.properties|google-services\.json|id_rsa|secrets)|\.(keystore|jks|pem|key)$", re.I)
GROS = 50 * 1024 * 1024


def _cmd(args, dossier=None, t=120):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GH_PROMPT_DISABLED="1")
    try:
        r = subprocess.run(args, cwd=dossier, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=t, env=env)
        return r.returncode, (r.stdout or "").strip(), (r.stderr or "").strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, "", str(e)


def _chrome_ouvert():
    """Une fenêtre du Chrome normal est-elle ouverte ? (celle de l'app n'a pas « Google Chrome » dans son titre)"""
    if os.name != "nt":
        return True
    import ctypes
    u, vu = ctypes.windll.user32, []

    def f(h, _):
        if u.IsWindowVisible(h):
            b = ctypes.create_unicode_buffer(300)
            u.GetWindowTextW(h, b, 300)
            if b.value.endswith("Google Chrome"):
                vu.append(h)
        return True
    u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)(f), 0)
    return bool(vu)


def attente():
    """Connexion en cours ? Non si gh a fini, ou si Chrome a été fermé sans valider le code (on arrête alors gh)."""
    import time
    pr = _login.get("proc")
    if not pr or pr.poll() is not None:
        return False
    if _chrome_ouvert():
        _login["vu"] = True
        return True
    if _login.get("vu") or time.time() - _login.get("t", 0) > 40:
        try:
            pr.kill()
        except OSError:
            pass
        _login.clear()
        return False
    return True


def etat(vite=False):
    if not shutil.which("gh"):
        return {"gh": False, "compte": None}
    if attente():
        return {"gh": True, "compte": None, "attente": True, "code": _login.get("code"), "url": _login.get("url"), "droits": _login.get("droits", "")}
    if vite:                                      # juste savoir s'il y a un code à montrer, sans demander à GitHub
        return {"gh": True, "attente": False}
    c, o, e = _cmd(["gh", "api", "user", "--jq", ".login"], t=20)
    if c == 0 and o:
        return {"gh": True, "compte": o}
    # Pas de réponse de GitHub (PC qui démarre, VPN, pas d'internet) : le jeton gardé par Windows
    # suffit pour savoir que le compte est toujours connecté, sans rien demander à GitHub.
    ct, tok, _ = _cmd(["gh", "auth", "token", "--hostname", "github.com"], t=10)
    cu, u, _ = _cmd(["gh", "config", "get", "-h", "github.com", "user"], t=10)
    try:
        with open(r"C:\tmp\github-etat.log" if os.name == "nt" else "/tmp/github-etat.log", "w", encoding="utf-8") as f:
            f.write(f"gh api user -> {c} : {e[-500:]}\njeton local : {'oui' if ct == 0 and tok else 'non'}\n")
    except OSError:
        pass
    compte = u if ct == 0 and tok and cu == 0 and u else None
    return {"gh": True, "compte": compte, "hors_ligne": bool(compte)}


_login = {}
CHROMES = [os.path.expandvars(x) for x in (r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
           r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe", r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe")]


def app_devant(delai=2.5):
    """Remet la fenêtre de l'Assistant IA devant Chrome (pour voir le code), après que la page GitHub s'est ouverte."""
    if os.name != "nt":
        return
    import ctypes, threading, time
    from ctypes import wintypes

    def faire():
        time.sleep(delai)
        u, v = ctypes.windll.user32, []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def f(h, _):
            t = ctypes.create_unicode_buffer(256)
            u.GetWindowTextW(h, t, 256)
            if u.IsWindowVisible(h) and t.value == "Assistant IA":
                v.append(h)
            return True
        u.EnumWindows(f, 0)
        for h in v[:1]:
            u.ShowWindow(h, 9)                                   # SW_RESTORE
            u.keybd_event(0x12, 0, 0, 0); u.keybd_event(0x12, 0, 2, 0)   # Alt : Windows autorise alors le passage devant
            u.SetWindowPos(h, -1, 0, 0, 0, 0, 0x0003)            # au-dessus de tout...
            u.SetWindowPos(h, -2, 0, 0, 0, 0, 0x0003)            # ...puis normal, mais devant Chrome
            u.SetForegroundWindow(h)
    threading.Thread(target=faire, daemon=True).start()


def ouvrir_navigateur(url):
    """Ouvre la page dans TON Chrome habituel (celui où tu es connecté à GitHub), jamais dans la fenêtre de l'Assistant IA."""
    if not re.match(r"https://github\.com/", url or ""):
        return {"erreur": "adresse refusée"}
    chrome = next((c for c in CHROMES if os.path.isfile(c)), None) if os.name == "nt" else None
    if chrome:                    # sans --user-data-dir : va dans le Chrome normal (dernier profil utilisé), pas celui de l'app
        subprocess.Popen([chrome, "--new-tab", url])
    elif os.name == "nt":
        os.startfile(url)
    else:
        subprocess.Popen(["xdg-open", url])
    return {"ok": True}


def connecter(droits=""):
    """Connexion sans terminal : gh donne un code à usage unique, on ouvre la page GitHub dans le navigateur,
    l'utilisateur y colle le code ; gh attend la validation en arrière-plan puis règle git."""
    import threading
    if not shutil.which("gh"):
        return {"erreur": "GitHub CLI (gh) n'est pas installé sur ce PC"}
    import time
    if _login.get("proc") and _login["proc"].poll() is None:
        if _login.get("code") and time.time() - _login.get("t", 0) < 13 * 60:     # même code encore valable : on rouvre juste la page (Chrome a pu être fermé)
            ouvrir_navigateur(_login["url"])
            app_devant()
            return {"ok": True, "code": _login["code"], "url": _login["url"]}
        try:
            _login["proc"].kill()                  # code périmé (15 min chez GitHub) ou bloqué : on recommence
        except OSError:
            pass
    env = dict(os.environ, GH_BROWSER="cmd /c rem" if os.name == "nt" else "true")
    droits = re.sub(r"[^a-z_:,]", "", droits or "")      # droit en plus (ex. delete_repo) : même code à valider sur GitHub
    pr = subprocess.Popen(["gh", "auth", "refresh", "-h", "github.com", "-s", droits] if droits else ["gh", "auth", "login", "--hostname", "github.com", "--web", "--git-protocol", "https", "--skip-ssh-key"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=env)
    _login.clear()
    _login["proc"] = pr
    _login["t"] = time.time()
    _login["droits"] = droits
    trouve = threading.Event()

    def lire():
        for ligne in pr.stdout:
            m = re.search(r"code[^A-Z0-9]*\(?([A-Z0-9]{4}-[A-Z0-9]{4})", ligne)
            if m:
                _login["code"] = m.group(1)
            m = re.search(r"https://\S+", ligne)
            if m:
                _login["url"] = m.group(0)
            if _login.get("code") and _login.get("url"):
                trouve.set()
        pr.wait()
        if pr.returncode == 0:
            _cmd(["gh", "auth", "setup-git"], t=30)
        trouve.set()
    threading.Thread(target=lire, daemon=True).start()
    try:
        pr.stdin.write(chr(10))
        pr.stdin.flush()
    except OSError:
        pass
    trouve.wait(20)
    if not _login.get("code"):
        return {"erreur": "GitHub n'a pas donné de code (connexion internet ?)"}
    url = _login.get("url") or "https://github.com/login/device"
    ouvrir_navigateur(url)
    app_devant()
    return {"ok": True, "code": _login["code"], "url": url}


def deconnecter():
    c, _, e = _cmd(["gh", "auth", "logout", "--hostname", "github.com"], t=20)
    return {"ok": True} if c == 0 else {"erreur": e or "déconnexion impossible"}


def _projet(pid):
    p = next((x for x in guide.charger() if x["id"] == pid), None)
    if not p:
        return None, None, {"erreur": "projet inconnu"}
    d = os.path.expanduser(str(p.get("dossier") or "").split(" ; ")[0].split(" (")[0].strip())
    if not d or not os.path.isdir(d):
        return p, None, {"erreur": "dossier du projet introuvable sur ce PC : " + (p.get("dossier") or "non indiqué")}
    return p, d, None


def _depot_par_defaut(p, d):
    c, o, _ = _cmd(["git", "remote", "get-url", "origin"], d, 10)
    m = re.search(r"github\.com[:/](.+?/.+?)(\.git)?$", o) if c == 0 else None
    if m:
        return m.group(1)
    if p.get("github"):
        return p["github"]
    for v in (p.get("choix") or {}).values():
        m = re.search(r"github\.com/([\w.-]+/[\w.-]+)", str(v))
        if m:
            return m.group(1)
    return re.sub(r"[^A-Za-z0-9._-]+", "-", p.get("nom") or p["id"]).strip("-").lower()


def preparer(pid):
    """Prépare le dossier (git init, .gitignore protecteur) et liste ce qui partira, sans rien envoyer."""
    p, d, err = _projet(pid)
    if err:
        return err
    if not os.path.isdir(os.path.join(d, ".git")):
        _cmd(["git", "init", "-b", "main"], d)
    gi = os.path.join(d, ".gitignore")
    deja = set(open(gi, encoding="utf-8", errors="replace").read().splitlines()) if os.path.exists(gi) else set()
    manque = [l for l in IGNORE if l and not l.startswith("#") and l not in deja]
    if manque:
        with open(gi, "a", encoding="utf-8") as f:
            f.write(("\n" if deja else "") + IGNORE[0] + "\n" + "\n".join(manque) + "\n")
    c, o, e = _cmd(["git", "add", "-A", "--dry-run"], d)
    if c:
        return {"erreur": e or "git ne peut pas lire le dossier"}
    nouveaux = [l[5:-1] if l.startswith("add '") else l for l in o.splitlines() if l.startswith("add ")]
    gros = [f for f in nouveaux if os.path.getsize(os.path.join(d, f)) > GROS] if nouveaux else []
    if gros:                                          # GitHub refuse les fichiers de plus de 100 Mo : on les garde sur le PC
        with open(gi, "a", encoding="utf-8") as f:
            f.write("\n".join("/" + g for g in gros) + "\n")
        nouveaux = [f for f in nouveaux if f not in gros]
    _, suivis, _ = _cmd(["git", "ls-files"], d)
    exclus = []
    for racine, dossiers, fichiers in os.walk(d):
        dossiers[:] = [x for x in dossiers if x != ".git"]
        for f in fichiers:
            r = os.path.relpath(os.path.join(racine, f), d).replace("\\", "/")
            if SENSIBLE.search(r):
                exclus.append(r)
        if len(exclus) > 30:
            break
    sensibles_envoyes = [f for f in nouveaux + suivis.splitlines() if SENSIBLE.search(f)]
    tous = sorted(set(suivis.splitlines()) | set(nouveaux))
    return {"ok": True, "dossier": d, "depot": _depot_par_defaut(p, d), "fichiers": tous[:400], "total": len(tous),
            "changes": len(nouveaux), "exclus": exclus[:30], "gros": gros, "alerte": sensibles_envoyes[:20]}


def envoyer(pid, depot, message="", prive=True):
    p, d, err = _projet(pid)
    if err:
        return err
    e0 = etat()
    if not e0["compte"]:
        return {"erreur": "connecte d'abord ton compte GitHub"}
    compte = e0["compte"]
    depot = (depot or "").strip().strip("/")
    if not re.fullmatch(r"([\w.-]+/)?[\w.-]+", depot):
        return {"erreur": "nom de dépôt invalide (lettres, chiffres, - _ .)"}
    if "/" not in depot:
        depot = f"{compte}/{depot}"
    prep = preparer(pid)
    if prep.get("erreur"):
        return prep
    if prep["alerte"]:
        return {"erreur": "fichiers secrets déjà suivis par git, envoi bloqué : " + ", ".join(prep["alerte"][:5])}
    _cmd(["gh", "auth", "setup-git"], t=20)
    ident = []
    if _cmd(["git", "config", "user.email"], d, 10)[0]:
        _, uid, _ = _cmd(["gh", "api", "user", "--jq", ".id"], t=20)
        ident = ["-c", f"user.name={compte}", "-c", f"user.email={uid}+{compte}@users.noreply.github.com"]
    _cmd(["git", "add", "-A"], d)
    if _cmd(["git", "diff", "--cached", "--quiet"], d)[0]:
        c, _, e = _cmd(["git", *ident, "commit", "-m", message.strip() or "Mise à jour envoyée par l'Assistant IA"], d)
        if c:
            return {"erreur": "commit impossible : " + e[-300:]}
    elif _cmd(["git", "rev-parse", "HEAD"], d, 10)[0]:
        return {"erreur": "rien à envoyer (dossier vide ?)"}
    c, url, _ = _cmd(["git", "remote", "get-url", "origin"], d, 10)
    if c:
        if _cmd(["gh", "repo", "view", depot, "--json", "name"], t=30)[0]:
            c, _, e = _cmd(["gh", "repo", "create", depot, "--private" if prive else "--public", "--source", d, "--remote", "origin"], d, 90)
            if c:
                return {"erreur": "création du dépôt impossible : " + e[-300:]}
        else:
            _cmd(["git", "remote", "add", "origin", f"https://github.com/{depot}.git"], d)
    c, _, e = _cmd(["git", "push", "-u", "origin", "HEAD"], d, 300)
    if c:
        if "rejected" in e or "fetch first" in e:
            return {"erreur": "le dépôt GitHub contient des choses que ce PC n'a pas (envoyées à la main ?). "
                              "Rien n'a été écrasé. Demande à Claude de fusionner les deux avant de renvoyer."}
        return {"erreur": "envoi refusé : " + e[-300:]}
    _, url, _ = _cmd(["git", "remote", "get-url", "origin"], d, 10)
    m = re.search(r"github\.com[:/](.+?/.+?)(\.git)?$", url)
    with guide.verrou:
        pp = guide.charger()
        for x in pp:
            if x["id"] == pid:
                x["github"] = m.group(1) if m else depot
        guide.sauver(pp)
    return {"ok": True, "url": "https://github.com/" + (m.group(1) if m else depot)}


def action(c):
    a = c.get("action")
    if a == "connecter":
        return connecter(str(c.get("droits") or ""))
    if a == "deconnecter":
        return deconnecter()
    if a == "ouvrir":
        return ouvrir_navigateur(str(c.get("url") or ""))
    if a == "preparer":
        return preparer(str(c.get("id")))
    if a == "envoyer":
        return envoyer(str(c.get("id")), str(c.get("depot") or ""), str(c.get("message") or ""), c.get("prive", True) is not False)
    return {"erreur": "action inconnue"}
