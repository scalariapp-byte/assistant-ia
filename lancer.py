"""Assistant IA sur Windows : reprend le serveur de l'accueil du Lenovo (serveur.py) sans ses parties Linux.

  py lancer.py      ouvre http://127.0.0.1:8090/ (seulement l'Assistant IA)

Les routes de l'Assistant IA (journal, projets, en direct, tokens, comptes, Claude) passent au vrai serveur.
Toutes les autres (Wi-Fi, fenêtres, Pi, son...) répondent vide, sans rien lancer.
"""
import io
import json
import os
import sys
import threading
import types
import time
import webbrowser

ICI = os.path.dirname(os.path.abspath(__file__))
os.chdir(ICI)
sys.path.insert(0, ICI)
os.environ.setdefault("ACCUEIL_PORT", "8090")
ANDROID = "com.termux" in os.environ.get("PREFIX", "") or os.path.isdir("/data/data/com.termux")   # Termux sur un téléphone
TELEPHONE = ANDROID or os.environ.get("ASSISTANT_TELEPHONE") == "1"     # page adaptée au téléphone (telephone.css / .js)
if os.name == "nt":
    os.environ.setdefault("ACCUEIL_CLAUDE", os.path.expanduser(r"~\.local\bin\claude.exe"))
else:                          # Linux / Termux : le « claude » trouvé dans le PATH
    import shutil
    os.environ.setdefault("ACCUEIL_CLAUDE", shutil.which("claude") or os.path.expanduser("~/.local/bin/claude"))
os.environ.setdefault("ACCUEIL_INDEX", os.path.join(ICI, "assistant.html"))
if os.name == "nt" and not os.environ.get("OLLAMA_MODELS"):   # dossier des modèles Ollama choisi dans Windows (ici sur D:)
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
            os.environ["OLLAMA_MODELS"] = winreg.QueryValueEx(k, "OLLAMA_MODELS")[0]
    except OSError:
        pass
if os.name == "nt":
    os.makedirs(r"C:\tmp", exist_ok=True)      # le code d'origine écrit dans /tmp (= C:\tmp sous Windows)
elif ANDROID and not os.access("/tmp", os.W_OK):   # Termux n'a pas de /tmp : le code d'origine y écrit, on l'envoie dans $PREFIX/tmp
    import builtins
    _TMP = os.path.join(os.environ.get("PREFIX", "/data/data/com.termux/files/usr"), "tmp")
    os.makedirs(_TMP, exist_ok=True)

    def _vers_tmp(x):
        return _TMP + x[4:] if isinstance(x, str) and (x == "/tmp" or x.startswith("/tmp/")) else x

    def _detourner(f):
        def g(*a, **k):
            return f(*[_vers_tmp(x) for x in a], **k)
        return g
    builtins.open = _detourner(builtins.open)
    for _m, _noms in ((os, ("remove", "unlink", "makedirs", "listdir", "replace", "rename", "stat")),
                      (os.path, ("exists", "isfile", "isdir", "getmtime", "getsize"))):
        for _n in _noms:
            setattr(_m, _n, _detourner(getattr(_m, _n)))
import interrupteur  # noqa: E402   IA éteintes = aucune IA ne peut démarrer (interrupteur.py)
if os.name == "nt":            # aucun programme lancé par l'app (Claude, ssh, py) n'ouvre de fenêtre de terminal
    import subprocess
    _Popen = subprocess.Popen

    class _SansFenetre(_Popen):
        def __init__(self, *a, **k):
            if interrupteur.eteintes() and interrupteur.est_programme_ia(a[0] if a else k.get("args", "")):
                raise OSError("Les IA sont éteintes (bouton en haut de l'Assistant IA pour les rallumer)")
            k["creationflags"] = k.get("creationflags", 0) | 0x08000000      # CREATE_NO_WINDOW
            super().__init__(*a, **k)
    subprocess.Popen = _SansFenetre
import urllib.request  # noqa: E402
_urlopen = urllib.request.urlopen


def _urlopen_garde(url, *a, **k):            # Ollama (port 11434) injoignable pour l'app quand les IA sont éteintes
    adresse = url.full_url if hasattr(url, "full_url") else str(url)
    if ":11434" in adresse and interrupteur.eteintes():
        raise OSError("Les IA sont éteintes (bouton en haut de l'Assistant IA pour les rallumer)")
    return _urlopen(url, *a, **k)


urllib.request.urlopen = _urlopen_garde
if os.name != "nt":            # Linux / téléphone : les mesures de pc.py viennent de /proc (pc_unix.py)
    import pc_unix
    sys.modules["pc"] = pc_unix
for m in ("motif", "boutique", "systeme", "tel", "sante"):   # modules propres au Lenovo
    sys.modules[m] = types.ModuleType(m)

import serveur  # noqa: E402

DERNIERE = [time.time()]
BLOQUER = ("/api/claude/envoyer", "/api/claude/analyse", "/api/claude/compacter")   # demandes à une IA, refusées quand elles sont éteintes
BLOQUER_EQUIPE = ("lancer", "repondre", "ameliorer", "demarrer", "installer", "installer_morceaux", "installer_ollama", "ecole_demarrer", "suivi_banc")
serveur.SCRIPTS["/interrupteur.js"] = "text/javascript"
serveur.SCRIPTS["/suivi.js"] = "text/javascript"
serveur.SCRIPTS["/progres.js"] = "text/javascript"
GARDER = ("/api/journal", "/api/direct", "/api/projets", "/api/tokens", "/api/comptes", "/api/claude/", "/api/version", "/api/skills", "/api/connecteurs", "/api/github", "/api/applis-tel", "/api/equipe")


MANIFESTE = json.dumps({"name": "Assistant IA", "short_name": "Assistant IA", "start_url": "/", "scope": "/", "display": "standalone",
                        "background_color": "#000000", "theme_color": "#000000",
                        "icons": [{"src": "/telephone-icone.png", "sizes": "1024x1024", "type": "image/png", "purpose": "any"}]}).encode()


def page_telephone():
    """La page, avec la taille d'écran du téléphone et ses retouches (telephone.css, telephone.js)."""
    with open(serveur.INDEX, encoding="utf-8") as f:
        html = f.read()
    html = html.replace("<head>", '<head>\n<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'
                        '<meta name="theme-color" content="#000000"><link rel="manifest" href="/telephone.webmanifest">'
                        '<link rel="stylesheet" href="/telephone.css">', 1)
    return html.replace("</body>", '<script src="/telephone.js"></script>\n</body>', 1).encode("utf-8")


def filtre(methode):
    def f(self):
        DERNIERE[0] = time.time()              # la page est encore ouverte
        chemin = self.path.split("?")[0]
        if TELEPHONE and methode == "do_GET":
            if chemin in ("/", "/index.html"):
                return self.repondre(200, page_telephone(), "text/html")
            if chemin == "/telephone.webmanifest":     # « Ajouter à l'écran d'accueil » : une appli sans la barre de Chrome
                return self.repondre(200, MANIFESTE, "application/manifest+json")
            if chemin == "/telephone-icone.png":
                with open(os.path.join(ICI, "assistant-1024.png"), "rb") as g:
                    return self.repondre(200, g.read(), "image/png")
            if chemin in ("/telephone.css", "/telephone.js"):
                with open(os.path.join(ICI, chemin[1:]), "rb") as g:
                    return self.repondre(200, g.read(), "text/css" if chemin.endswith("css") else "text/javascript")
        if chemin == "/api/nouveau-projet" and methode == "do_POST":   # petite IA qui pose les questions d'un nouveau projet
            try:
                corps = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0) or 0)) or b"{}")
            except ValueError:
                corps = {}
            import projet_ia
            return self.repondre(200, projet_ia.route(corps))
        if chemin == "/api/progres" and methode == "do_GET":     # où en sont les IA, même lancées par Claude (progres.py)
            import progres
            return self.repondre(200, progres.lire())
        if chemin == "/api/interrupteur":
            corps = {}
            if methode == "do_POST":
                try:
                    corps = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0) or 0)) or b"{}")
                except ValueError:
                    corps = {}
            return self.repondre(200, interrupteur.route("POST" if methode == "do_POST" else "GET", corps))
        if methode == "do_POST" and interrupteur.eteintes() and (chemin in BLOQUER or chemin == "/api/equipe"):
            brut = self.rfile.read(int(self.headers.get("Content-Length", 0) or 0))
            try:
                action = (json.loads(brut or b"{}") or {}).get("action")
            except (ValueError, AttributeError):
                action = None
            if chemin in BLOQUER or action in BLOQUER_EQUIPE:
                return self.repondre(200, {"erreur": "Les IA sont éteintes. Rallume-les avec le bouton « IA éteintes » en haut (mot de passe du PC)."})
            self.rfile = io.BytesIO(brut)          # autre réglage de l'équipe : on le laisse passer
        if chemin.startswith("/api/equipe/essai/") and methode == "do_GET":   # aperçu du dossier d'essai (essai.py)
            import essai
            return essai.servir(self)
        if chemin.startswith("/api/") and not chemin.startswith(GARDER):
            if methode == "do_POST":
                self.rfile.read(int(self.headers.get("Content-Length", 0) or 0))
            if chemin == "/api/fond-attente":      # la page redemande dès qu'on répond : répondre tout de suite = 550 demandes par seconde
                time.sleep(30)
            return self.repondre(200, {})
        return getattr(serveur.Accueil, "_" + methode)(self)
    return f


for m in ("do_GET", "do_POST"):
    setattr(serveur.Accueil, "_" + m, getattr(serveur.Accueil, m))
    setattr(serveur.Accueil, m, filtre(m))

CHROMES = [os.path.expandvars(p) for p in (r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
                                            r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
                                            r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe")]
PROFIL = os.path.expandvars(r"%LOCALAPPDATA%\AssistantIA\chrome")   # son propre Chrome, séparé du tien


def fenetres_existantes():
    """Fenêtres « Assistant IA » déjà ouvertes (Windows), pour ne jamais en ouvrir une deuxième."""
    if os.name != "nt":
        return []
    import ctypes
    from ctypes import wintypes
    u, v = ctypes.windll.user32, []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def f(h, _):
        if u.IsWindowVisible(h):
            t, c = ctypes.create_unicode_buffer(256), ctypes.create_unicode_buffer(64)
            u.GetWindowTextW(h, t, 256)
            u.GetClassNameW(h, c, 64)
            if t.value == "Assistant IA" and c.value.startswith("Chrome_WidgetWin"):
                v.append(h)
        return True
    u.EnumWindows(f, 0)
    return v


def ouvrir_fenetre(url):
    """Fenêtre d'appli à part : pas d'onglets ni de barre d'adresse, profil Chrome à elle.
    Si elle est déjà ouverte, on la remet devant (et on ferme les doublons) au lieu d'en ouvrir une autre."""
    if "--sans-fenetre" in sys.argv:
        return None
    deja = fenetres_existantes()
    if deja:
        import ctypes
        u = ctypes.windll.user32
        for h in deja[1:]:
            u.PostMessageW(h, 0x0010, 0, 0)            # WM_CLOSE : doublons
        u.ShowWindow(deja[0], 9)                         # SW_RESTORE
        u.SetForegroundWindow(deja[0])
        return None
    if ANDROID:                # téléphone : le navigateur d'Android ouvre la page
        import subprocess
        try:
            subprocess.Popen(["termux-open-url", url])
        except OSError:
            print("Ouvre cette adresse dans ton navigateur :", url)
        return None
    chrome = next((c for c in CHROMES if os.path.isfile(c)), None)
    if not chrome:
        webbrowser.open(url)
        return None
    import subprocess
    return subprocess.Popen([chrome, f"--app={url}", f"--user-data-dir={PROFIL}", "--no-first-run",
                             "--no-default-browser-check", "--window-size=1200,800", "--disable-features=Translate"])


if __name__ == "__main__":
    url = f"http://127.0.0.1:{serveur.PORT}/"
    try:
        httpd = serveur.ThreadingHTTPServer(("127.0.0.1", serveur.PORT), serveur.Accueil)
    except OSError:              # déjà lancé : on rouvre juste la fenêtre
        ouvrir_fenetre(url)
        sys.exit(0)
    print("Assistant IA :", url)
    if interrupteur.eteintes():   # éteintes avant le redémarrage : Ollama a pu se relancer tout seul avec Windows
        threading.Thread(target=interrupteur.eteindre, daemon=True).start()
    import sync_pi           # nouvelles fiches échangées avec le Lenovo via le Pi 5, toutes les 2 min
    threading.Thread(target=sync_pi.boucle, daemon=True).start()
    import applis_tel        # téléphone branché : noms et icônes préparés tout de suite, pour un affichage instantané
    threading.Thread(target=applis_tel.appareils, daemon=True).start()
    if os.name == "nt":
        import mode_jeu      # mode jeu (Windows) : son veilleur tourne à part, seulement si tu l'as activé
        threading.Thread(target=mode_jeu.lancer_veilleur, daemon=True).start()
    if "--sans-navigateur" in sys.argv:
        httpd.serve_forever()
    else:
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        ouvrir_fenetre(url)
        while time.time() - DERNIERE[0] < 150:  # plus aucune requête depuis 150 s : fenêtre fermée, on s'arrête
            time.sleep(10)
