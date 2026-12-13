"""Mode jeu : quand tu utilises un jeu ou un gros logiciel, ce qui ne sert pas passe au ralenti, puis tout revient comme avant.

Rien n'est jamais fermé ni désinstallé : les programmes choisis passent en priorité basse et en mode économie de Windows,
et rendent la mémoire qu'ils n'utilisent pas. Le jeu lui-même n'est pas touché (les anti-triche n'aiment pas ça).
Ce qui a été ralenti est noté dans un fichier : même après une coupure, le prochain démarrage remet tout en place.

  mode_jeu.py --veille     surveille en continu (lancé par l'Assistant IA, un seul à la fois)
"""
import ctypes
import json
import os
import re
import subprocess
import sys
import time

import pc

DOSSIER = os.environ.get("ASSISTANT_IA_DOSSIER") or os.path.join(os.path.expanduser("~"), ".assistant-ia")
REGLAGES, ETAT = os.path.join(DOSSIER, "mode-jeu-reglages.json"), os.path.join(DOSSIER, "mode-jeu.json")
DEFAUT = {"actif": False, "memoire": False, "logiciels": False, "demarrage": False, "choix": {}}
# Connus et sans danger à ralentir : nom du programme -> nom clair, ralenti d'office ? (1 = seulement ceux qui travaillent dans ton dos :
# ralentir ce que tu ouvres pendant que tu travailles, comme WhatsApp ou Everything, se sent tout de suite)
CONNUS = {"onedrive": ("OneDrive", 1), "onedrive.sync.service": ("OneDrive (synchro)", 1), "overwolf": ("Overwolf", 1), "curseforge": ("CurseForge", 1),
          "nordlocker": ("NordLocker", 1), "opera": ("Opera", 1), "browser_assistant": ("Assistant Opera", 1), "whatsapp.root": ("WhatsApp", 0),
          "whatsapp": ("WhatsApp", 0), "phoneexperiencehost": ("Mobile connecté", 0), "crossdeviceservice": ("Liaison téléphone", 0),
          "crossdeviceresume": ("Reprise téléphone", 0), "microsoft.cmdpal.ui": ("Palette de commandes", 0), "everything": ("Everything", 0),
          "powertoys.shortcutguide": ("PowerToys Guide", 0), "powertoys.colorpickerui": ("PowerToys Couleurs", 0), "powertoys.quickaccess": ("PowerToys Accès rapide", 0),
          "chrome": ("Chrome", 0), "msedge": ("Edge", 0), "firefox": ("Firefox", 0), "claude": ("Claude", 0), "spotify": ("Spotify", 0)}
# Jamais touchés : Windows, sécurité, anti-triche, VPN, pilotes, son, vocal, lanceurs de jeux, et les programmes de cette app
JAMAIS = re.compile(r"^(system|registry|csrss|wininit|winlogon|services|lsass|svchost|dwm|explorer|audiodg|conhost|sihost|taskhostw|ctfmon|textinputhost|"
                    r"msmpeng|nissrv|securityhealth.*|vgc|vgtray|vgk.*|easyanticheat.*|beservice.*|battleye.*|faceit.*|nord(vpn|sec|update).*|tailscale.*|"
                    r"amd.*|rads.*|rtk.*|nv.*|dx light.*|librehardwaremonitor|tabletdriver.*|gaomon.*|discord.*|teamspeak.*|obs64|steam.*|gameoverlay.*|"
                    r"epicgames.*|epicwebhelper|riotclient.*|ealauncher|eadesktop|eabackground.*|ubisoft.*|upc|gaming.*|xbox.*|gamebar.*|"
                    r"python.*|pyw?|pwsh|powershell|cmd|adb|node|ssh|ollama.*|llama-server|msedgewebview2|runtimebroker|lockapp)$", re.I)
CHEMIN_JEU = re.compile(r"\\(steamapps\\common|epic games|riot games|xboxgames|ea games|origin games|ubisoft game launcher\\games|gog galaxy\\games|rockstar games)\\"
                        r"|roblox.*player|\\minecraft|\.minecraft\\", re.I)
PAS_JEU = re.compile(r"launcher|riot client|riotclient|crashreport|easyanticheat|battleye|redist|setup|unins", re.I)
PAS_PLEIN_ECRAN = re.compile(r"^(chrome|msedge|firefox|opera|vlc|mpc.*|explorer|powerpnt|lockapp|claude|applicationframehost|photos|video.ui|"
                             r"searchhost|startmenuexperiencehost|shellexperiencehost|textinputhost|microsoft\.cmdpal.*|powertoys.*|windowsterminal|code|netflix)$", re.I)
LOGICIELS = {"sldworks": "SolidWorks", "blender": "Blender", "fusion360": "Fusion", "freecad": "FreeCAD", "photoshop": "Photoshop", "adobe premiere pro": "Premiere",
             "afterfx": "After Effects", "resolve": "DaVinci Resolve", "unity": "Unity", "unrealeditor": "Unreal", "bambu-studio": "Bambu Studio", "orca-slicer": "Orca Slicer",
             "prusa-slicer": "PrusaSlicer", "ultimaker-cura": "Cura", "studio64": "Android Studio", "illustrator": "Illustrator", "kdenlive": "Kdenlive", "gimp": "GIMP", "capcut": "CapCut"}


def _lire(f, d):
    try:
        with open(f, encoding="utf-8") as h:
            return {**d, **json.load(h)}
    except (OSError, ValueError, TypeError):
        return dict(d)


def _ecrire(f, o):
    os.makedirs(DOSSIER, exist_ok=True)
    t = f"{f}.{os.getpid()}"
    with open(t, "w", encoding="utf-8") as h:
        json.dump(o, h, ensure_ascii=False)
    for _ in range(5):
        try:
            return os.replace(t, f)
        except PermissionError:            # l'autre programme est en train de le lire
            time.sleep(0.05)


def reglages():
    return _lire(REGLAGES, DEFAUT)


def en_cours():
    """Ce qui se passe maintenant (None si le veilleur ne tourne pas) ; lu aussi par les IA pour se mettre en pause."""
    e = _lire(ETAT, {})
    return e if time.time() - e.get("battement", 0) < 25 else None


def jeu_en_cours():
    e = en_cours()
    return e["nom"] if e and e.get("actif") and e.get("genre") == "jeu" else ""


def _base(chemin):
    return re.sub(r"\.exe$", "", os.path.basename(chemin), flags=re.I).lower()


def classer(chemin, plein):
    """(genre, nom clair) du programme au premier plan, ou None si c'est un usage ordinaire."""
    b = _base(chemin)
    if CHEMIN_JEU.search(chemin) and not PAS_JEU.search(chemin):
        m = re.search(r"\\(?:common|Epic Games|Riot Games|XboxGames|EA Games|Rockstar Games)\\([^\\]+)", chemin, re.I)
        return "jeu", m[1] if m else b
    if b in LOGICIELS:
        return "logiciel", LOGICIELS[b]
    if plein and not PAS_PLEIN_ECRAN.match(b) and not JAMAIS.match(b) and "\\windows\\" not in chemin.lower():
        return "jeu", os.path.splitext(os.path.basename(chemin))[0]
    return None


def a_ralentir(b, choix):
    return not JAMAIS.match(b) and bool(choix.get(b, CONNUS.get(b, ("", 0))[1]))


def _remettre(pid, x):
    i = pc.infos(int(pid))
    if i and i["ne"] == x["ne"]:                   # le même programme (Windows réutilise les numéros)
        pc.mettre_priorite(int(pid), *x["avant"])


class Veilleur:
    def __init__(self):
        self.touches = _lire(ETAT, {}).get("touches") or {}
        self.jeu, self.vu, self.depuis, self.tour, self.rendu = None, 0, 0, 0, 0
        self.tout_remettre()                        # restes d'une coupure précédente
        self.noter()

    def tout_remettre(self):
        for pid, x in self.touches.items():
            _remettre(pid, x)
        self.touches = {}

    def noter(self):
        j = self.jeu
        _ecrire(ETAT, {"battement": time.time(), "actif": bool(j), "genre": j and j["genre"], "nom": j and j["nom"], "depuis": self.depuis,
                       "rendu": self.rendu, "touches": self.touches})

    def pas(self, r):
        pid, plein = pc.premier_plan()
        i = pc.infos(pid) if pid else None
        c = classer(i["chemin"], plein) if i else None
        if c and (c[0] == "jeu" or r["logiciels"]) and not (self.jeu and self.jeu["genre"] == "jeu" and c[0] != "jeu" and self.vivant()):
            if not self.jeu or (self.jeu["pid"], self.jeu["ne"]) != (pid, i["ne"]):
                if not self.jeu:
                    self.depuis, self.rendu, self.tour = time.time(), 0, 0
                self.jeu = {"pid": pid, "ne": i["ne"], "genre": c[0], "nom": c[1]}
            self.vu = time.time()
        # un jeu compte tant qu'il est ouvert (même réduit) ; un logiciel, 2 minutes après que tu l'as quitté
        if self.jeu and (not self.vivant() or self.jeu["genre"] == "logiciel" and time.time() - self.vu > 120):
            self.jeu = None
            self.tout_remettre()
        if self.jeu:
            if str(pid) in self.touches:            # tu reviens sur ce programme : il reprend toute sa vitesse
                _remettre(pid, self.touches.pop(str(pid)))
            if self.tour % 4 == 0:
                self.ralentir(r, _base(i["chemin"]) if i else "")
            self.tour += 1
        self.noter()

    def vivant(self):
        i = pc.infos(self.jeu["pid"])
        return bool(i and i["ne"] == self.jeu["ne"])

    def ralentir(self, r, devant):
        nouveaux = []
        for pid, _, nom in pc.processus():
            b = _base(nom)
            if pid == self.jeu["pid"] or b == devant or str(pid) in self.touches or not a_ralentir(b, r["choix"]):
                continue
            i, avant = pc.infos(pid), pc.lire_priorite(pid)
            if not i or not avant or not avant[0] or CHEMIN_JEU.search(i["chemin"]):
                continue
            self.touches[str(pid)] = {"ne": i["ne"], "nom": b, "avant": avant}
            nouveaux.append((pid, avant, i["mo"]))
        if nouveaux:
            self.noter()                            # noté AVANT de toucher : une coupure ici ne laisse rien au ralenti
        for pid, avant, mo in nouveaux:
            if not pc.mettre_priorite(pid, pc.REPOS if avant[0] == pc.REPOS else pc.BASSE, 1, 1):
                self.touches.pop(str(pid), None)
            elif r["memoire"] and pc.rendre_memoire(pid):
                self.rendu += mo


def veiller():
    k = ctypes.windll.kernel32
    m = k.CreateMutexW(None, False, "AssistantIA-mode-jeu-" + re.sub(r"\W", "_", DOSSIER))
    if not m or k.GetLastError() == 183:            # déjà un veilleur
        return
    v = Veilleur()
    while True:
        r = reglages()
        if not r["actif"]:
            break
        try:
            v.pas(r)
        except OSError:
            pass
        time.sleep(3)
    v.jeu = None
    v.tout_remettre()
    _ecrire(ETAT, {"battement": 0, "touches": {}})


def lancer_veilleur():
    if reglages()["actif"] and not en_cours():
        exe = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        subprocess.Popen([exe if os.path.exists(exe) else sys.executable, "-X", "utf8", os.path.abspath(__file__), "--veille"],
                         cwd=os.path.dirname(os.path.abspath(__file__)), creationflags=0x08000000, close_fds=True)


# ---------- ce qui se lance avec Windows (même interrupteur que le Gestionnaire des tâches) ----------
_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
_OK = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved" + chr(92)
# conseil : ces programmes se lancent très bien tout seuls quand on en a besoin
INUTILES = re.compile(r"overwolf|curseforge|opera.*assistant|opera gx stable|roblox|^eadm$|riotclient", re.I)
GARDER = re.compile(r"nord|tailscale|security|vanguard|tablet|uidriver|dx light|amd|deck|onedrive", re.I)
MOT_VEILLEUR = "Assistant IA mode jeu.lnk"


def _dossier_demarrage():
    return os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup")


def _approuve(sous, nom):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _OK + sous) as k:
            return not winreg.QueryValueEx(k, nom)[0][0] & 1        # 02/06 = allumé, 03 = coupé
    except (OSError, IndexError, TypeError):
        return True


def demarrage():
    import winreg
    l = []
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN) as k:
            for n in range(winreg.QueryInfoKey(k)[1]):
                l.append(("Run", winreg.EnumValue(k, n)[0]))
    except OSError:
        pass
    try:
        l += [("StartupFolder", f) for f in os.listdir(_dossier_demarrage()) if f.lower().endswith(".lnk") and f != MOT_VEILLEUR]
    except OSError:
        pass
    return [{"sous": s, "cle": n, "nom": {"EADM": "EA (jeux)", "UIDriver": "Tablette Gaomon", "TabletDriver": "Tablette Gaomon (pilote)"}.get(n, re.sub(r"^com\.|^electron\.app\.|\.lnk$", "", n)),
             "allume": _approuve(s, n), "conseil": "couper" if INUTILES.search(n) else "garder" if GARDER.search(n) else ""}
            for s, n in sorted(l, key=lambda x: x[1].lower())]


def demarrage_changer(sous, cle, allume):
    import struct
    import winreg
    if sous not in ("Run", "StartupFolder") or not any(x["cle"] == cle and x["sous"] == sous for x in demarrage()):
        return {"erreur": "programme introuvable"}
    quand = 0 if allume else int((time.time() + 11644473600) * 1e7)
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _OK + sous) as k:
        winreg.SetValueEx(k, cle, 0, winreg.REG_BINARY, struct.pack("<IQ", 2 if allume else 3, quand))
    return {"ok": True}


def _raccourci(oui):
    f = os.path.join(_dossier_demarrage(), MOT_VEILLEUR)
    if not oui:
        if os.path.exists(f):
            os.remove(f)
        return
    exe = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    q = lambda t: "'" + t.replace("'", "''") + "'"
    subprocess.run(["powershell", "-NoProfile", "-Command",
                    f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut({q(f)});$s.TargetPath={q(exe)};"
                    f"$s.Arguments={q(chr(45) + 'X utf8 ' + chr(34) + os.path.abspath(__file__) + chr(34) + ' --veille')};"
                    f"$s.WorkingDirectory={q(os.path.dirname(os.path.abspath(__file__)))};$s.Save()"], timeout=30, creationflags=0x08000000)


def etat():
    r, e, vus = reglages(), en_cours(), {}
    for pid, _, nom in pc.processus():
        b = _base(nom)
        if JAMAIS.match(b):
            continue
        i = pc.infos(pid)
        if not i or (b not in CONNUS and "\\windows\\" in i["chemin"].lower()):
            continue
        x = vus.setdefault(b, {"cle": b, "nom": CONNUS.get(b, (os.path.splitext(nom)[0],))[0], "mo": 0, "n": 0, "connu": b in CONNUS})
        x["mo"] += i["mo"]
        x["n"] += 1
    progs = [{**x, "ralentir": a_ralentir(x["cle"], r["choix"])} for x in vus.values() if x["connu"] or x["mo"] > 60 or x["cle"] in r["choix"]]
    return {"reglages": {k: r[k] for k in DEFAUT if k != "choix"}, "veille": bool(e), "maintenant": {k: e.get(k) for k in ("actif", "genre", "nom", "depuis", "rendu")} if e else None,
            "ralentis": sorted({CONNUS.get(x["nom"], (x["nom"],))[0] for x in (e or {}).get("touches", {}).values()}),
            "programmes": sorted(progs, key=lambda x: -x["mo"]), "demarrage": demarrage(), "memoire": pc.memoire()}


def action(c):
    a, r = c.get("action"), reglages()
    if a == "jeu_regler" and c.get("cle") in DEFAUT and c["cle"] != "choix":
        r[c["cle"]] = bool(c.get("valeur"))
        _ecrire(REGLAGES, r)
        if c["cle"] == "demarrage" or c["cle"] == "actif" and not r["actif"]:
            if c["cle"] == "actif":
                r["demarrage"] = False
                _ecrire(REGLAGES, r)
            _raccourci(r["demarrage"])
        lancer_veilleur()
    elif a == "jeu_choix":
        b = str(c.get("cle") or "")[:80].lower()
        if JAMAIS.match(b):
            return {"erreur": "ce programme doit rester à pleine vitesse"}
        r["choix"][b] = bool(c.get("valeur"))
        _ecrire(REGLAGES, r)
    elif a == "jeu_demarrage":
        x = demarrage_changer(str(c.get("sous")), str(c.get("cle")), bool(c.get("valeur")))
        if x.get("erreur"):
            return x
    return etat()


if __name__ == "__main__" and "--veille" in sys.argv:
    veiller()
