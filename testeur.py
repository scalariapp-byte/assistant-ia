"""Outil « Tester une appli » : l'IA regarde l'écran et agit comme un humain (clic, texte, touches, défilement).
Cible : une fenêtre Windows (par un morceau de son titre), tout l'écran, ou le téléphone branché en USB (adb).
Les captures sont réduites (1024 px max) : l'IA donne ses positions sur l'image qu'elle voit, on les remet à la vraie taille."""
import base64
import ctypes
import ctypes.wintypes as w
import io
import json
import os
import subprocess
import tempfile
import time

from PIL import Image, ImageGrab

import applis_tel

ETAT = os.path.join(tempfile.gettempdir(), "assistant-ia-testeur.json")   # gardé entre deux appels (Claude passe par la ligne de commande)
IMAGE = os.path.join(tempfile.gettempdir(), "assistant-ia-ecran.png")
LARGEUR = 1024
SANS_FENETRE = 0x08000000
U = ctypes.windll.user32
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)     # vraies positions en pixels, même avec le zoom Windows
except (AttributeError, OSError):
    U.SetProcessDPIAware()


def _etat():
    try:
        with open(ETAT, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _garder(**k):
    e = _etat()
    e.update(k)
    with open(ETAT, "w", encoding="utf-8") as f:
        json.dump(e, f)


def choisir(cible):
    """« telephone », « ecran » ou un morceau du titre d'une fenêtre."""
    _garder(cible=(cible or "ecran").strip())


def _telephone():
    return _etat().get("cible", "").lower() in ("telephone", "téléphone", "phone")


def _adb(*args, binaire=False):
    a = applis_tel.adb()
    if not a:
        raise RuntimeError("adb introuvable : branche le téléphone et installe les outils Android")
    r = subprocess.run([a, *args], capture_output=True, creationflags=SANS_FENETRE, timeout=30)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout).decode(errors="replace").strip()[:200] or "adb a échoué")
    return r.stdout if binaire else r.stdout.decode(errors="replace")


def _fenetre():
    """Rectangle (gauche, haut, droite, bas) de la cible, et la met au premier plan."""
    cible = _etat().get("cible", "ecran")
    if cible.lower() in ("", "ecran", "écran"):
        return (0, 0, U.GetSystemMetrics(0), U.GetSystemMetrics(1)), "tout l'écran"
    trouvees = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def voir(h, _):
        if U.IsWindowVisible(h):
            n = U.GetWindowTextLengthW(h)
            if n:
                b = ctypes.create_unicode_buffer(n + 1)
                U.GetWindowTextW(h, b, n + 1)
                if cible.lower() in b.value.lower():
                    trouvees.append((h, b.value))
        return True
    U.EnumWindows(voir, 0)
    if not trouvees:
        raise RuntimeError(f"aucune fenêtre ouverte dont le titre contient « {cible} » : ouvre l'appli d'abord")
    h, titre = trouvees[0]
    _garder(hwnd=h)
    if U.IsIconic(h):
        U.ShowWindow(h, 9)
    U.keybd_event(0x12, 0, 0, 0)                      # Alt : Windows autorise alors le premier plan
    U.SetForegroundWindow(h)
    U.keybd_event(0x12, 0, 2, 0)
    time.sleep(0.25)
    r = w.RECT()
    U.GetWindowRect(h, ctypes.byref(r))
    return (r.left, r.top, r.right, r.bottom), titre


def ecran():
    """Prend une capture de la cible. Renvoie un texte + l'image (base64) réduite."""
    if _telephone():
        img = Image.open(io.BytesIO(_adb("exec-out", "screencap", "-p", binaire=True)))
        zone, nom = (0, 0, img.width, img.height), "le téléphone"
    else:
        zone, nom = _fenetre()
        img = ImageGrab.grab(bbox=zone, all_screens=True)
    img = img.convert("RGB")
    k = min(1.0, LARGEUR / img.width)
    if k < 1:
        img = img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)
    img.save(IMAGE)
    _garder(echelle=k, gauche=zone[0], haut=zone[1], w=img.width, h=img.height)
    b = io.BytesIO()
    img.save(b, "PNG")
    return {"texte": f"Capture de {nom} : l'image fait {img.width} x {img.height} pixels (0,0 = en haut à gauche). "
                     f"Donne tes positions en pixels sur CETTE image. Fichier : {IMAGE}",
            "image": base64.b64encode(b.getvalue()).decode()}


def _vrai(x, y):
    e = _etat()
    if "echelle" not in e:
        raise RuntimeError("prends d'abord une capture avec « ecran »")
    x, y = float(x), float(y)
    if not (0 <= x <= e["w"] and 0 <= y <= e["h"]):
        raise RuntimeError(f"position en dehors de l'image ({e['w']} x {e['h']})")
    return round(e["gauche"] + x / e["echelle"]), round(e["haut"] + y / e["echelle"])


def _souris(x, y, double=False):
    U.SetCursorPos(x, y)
    time.sleep(0.05)
    for _ in range(2 if double else 1):
        U.mouse_event(2, 0, 0, 0, 0)
        U.mouse_event(4, 0, 0, 0, 0)
        time.sleep(0.08)


def cliquer(x, y):
    X, Y = _vrai(x, y)
    if _telephone():
        _adb("shell", "input", "tap", str(X), str(Y))
    else:
        _fenetre()
        _souris(X, Y)
    time.sleep(0.8)
    return f"Clic fait en ({x}, {y}). Prends une capture pour voir le résultat."


def double_clic(x, y):
    X, Y = _vrai(x, y)
    if _telephone():
        _adb("shell", "input", "tap", str(X), str(Y))
        _adb("shell", "input", "tap", str(X), str(Y))
    else:
        _fenetre()
        _souris(X, Y, True)
    time.sleep(0.8)
    return f"Double clic fait en ({x}, {y})."


def taper(texte):
    texte = str(texte)
    if _telephone():
        _adb("shell", "input", "text", texte.replace(" ", "%s").replace("'", "\\'").replace('"', '\\"'))
    else:
        _fenetre()

        class KI(ctypes.Structure):
            _fields_ = [("vk", ctypes.c_ushort), ("scan", ctypes.c_ushort), ("flags", ctypes.c_ulong),
                        ("time", ctypes.c_ulong), ("extra", ctypes.POINTER(ctypes.c_ulong))]

        class IN(ctypes.Structure):
            class _U(ctypes.Union):
                _fields_ = [("ki", KI), ("pad", ctypes.c_byte * 32)]
            _anonymous_ = ("u",)
            _fields_ = [("type", ctypes.c_ulong), ("u", _U)]
        for ch in texte:
            for haut in (0, 2):
                i = IN(type=1)
                i.ki = KI(0, ord(ch), 4 | haut, 0, None)      # KEYEVENTF_UNICODE
                U.SendInput(1, ctypes.byref(i), ctypes.sizeof(IN))
            time.sleep(0.01)
    time.sleep(0.4)
    return f"Texte tapé : {texte[:80]}"


TOUCHES = {"entree": (0x0D, "66"), "echap": (0x1B, "111"), "tab": (0x09, "61"), "retour": (0x08, "4"), "effacer": (0x08, "67"),
           "haut": (0x26, "19"), "bas": (0x28, "20"), "gauche": (0x25, "21"), "droite": (0x27, "22"), "accueil": (0x5B, "3"),
           "suppr": (0x2E, "112"), "espace": (0x20, "62")}


def touche(nom):
    n = str(nom).lower().replace("é", "e").replace("è", "e").strip()
    if n not in TOUCHES:
        raise RuntimeError("touches possibles : " + ", ".join(TOUCHES))
    pc, tel = TOUCHES[n]
    if _telephone():
        _adb("shell", "input", "keyevent", tel)
    else:
        _fenetre()
        U.keybd_event(pc, 0, 0, 0)
        U.keybd_event(pc, 0, 2, 0)
    time.sleep(0.6)
    return f"Touche {n} appuyée."


def defiler(direction):
    bas = str(direction).lower().startswith("b")
    if _telephone():
        e = _etat()
        w, h = e.get("w", 540) / e.get("echelle", 1), e.get("h", 1000) / e.get("echelle", 1)
        y1, y2 = (h * 0.7, h * 0.3) if bas else (h * 0.3, h * 0.7)
        _adb("shell", "input", "swipe", str(int(w / 2)), str(int(y1)), str(int(w / 2)), str(int(y2)), "300")
    else:
        (g, hh, d, b), _ = _fenetre()
        U.SetCursorPos((g + d) // 2, (hh + b) // 2)
        U.mouse_event(0x0800, 0, 0, -360 if bas else 360, 0)
    time.sleep(0.6)
    return f"Défilé vers le {'bas' if bas else 'haut'}."


def attendre(secondes):
    s = max(0.0, min(30.0, float(secondes or 1)))
    time.sleep(s)
    return f"Attendu {s:g} s."


def fenetres():
    """Titres des fenêtres ouvertes (pour choisir l'appli à tester)."""
    noms = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def voir(h, _):
        if U.IsWindowVisible(h):
            n = U.GetWindowTextLengthW(h)
            if n:
                b = ctypes.create_unicode_buffer(n + 1)
                U.GetWindowTextW(h, b, n + 1)
                t = b.value.strip()
                if t and t not in noms and t not in ("Program Manager", "Paramètres", "Settings"):
                    noms.append(t)
        return True
    U.EnumWindows(voir, 0)
    return noms[:40]
