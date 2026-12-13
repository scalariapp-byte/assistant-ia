#!/usr/bin/env python3
"""Petit serveur local de l'accueil télé (127.0.0.1:8080 seulement).

Sert la page d'accueil et quelques actions : éteindre, redémarrer,
volume, mode nuit (automatique de 21 h à 7 h, ou forcé).
"""
import json
import motif
import os
import re
import shutil
import subprocess
import boutique   # Boutique d'applis (boutique.py)
import systeme as amovibles    # clés USB / cartes SD, galerie, Launchpad (systeme.py)
import tel        # téléphone Android branché (tel.py)
import zlib
import sante       # état du PC (sante.py)


def surveiller_sante():
    """Chaque minute : alerte à l'écran si le PC chauffe trop ; une fois par jour (après midi) : rapport au journal."""
    ici = os.path.dirname(os.path.abspath(__file__))
    marque = os.path.join(ici, "sante-rapport.txt")
    alerte = 0
    while True:
        try:
            t = sante.chaleur()
            if t and t >= sante.TROP_CHAUD and time.time() - alerte > 900:
                alerte = time.time()
                subprocess.Popen(["python3", os.path.join(ici, "sante.py"), "--alerte", f"Le PC chauffe : {t} °C"],
                                 start_new_session=True)
            jour = time.strftime("%F")
            if time.localtime().tm_hour >= 12 and sante.lire(marque) != jour:
                with open(marque, "w") as f:
                    f.write(jour)
                sante.rapport()
        except Exception:
            pass
        time.sleep(60)


def ssh_actif():
    r = subprocess.run(["systemctl", "is-active", "ssh"], capture_output=True, text=True)
    return r.stdout.strip() == "active"
import struct
import sys
import shlex
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

DOSSIER = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("ACCUEIL_PORT", "8080"))
ORIGINE = f"http://127.0.0.1:{PORT}"
DEMARRAGE = str(int(time.time()))
ENVOIS = os.path.join(DOSSIER, "envois")          # fichiers joints aux messages pour Claude
TAILLE_MAX_ENVOI = 200 * 1024 * 1024
INDEX = os.environ.get("ACCUEIL_INDEX") or os.path.join(DOSSIER, "index.html")   # autre page : pour les tests
ETAT = os.path.join(DOSSIER, "etat.json")
ECRAN = "eDP-1"
GAMMA_JOUR = "1:1:1"
REGLAGES = os.path.join(DOSSIER, "reglages.json")

# Réglages modifiables depuis la fenêtre « Réglages » : nom -> (défaut, min, max) ou (défaut, [choix])
SCHEMA = {
    "nuit_debut": (21, 0, 23), "nuit_fin": (7, 0, 23),          # heures du mode nuit automatique
    "lum_jour": (70, 5, 100), "lum_nuit": (25, 1, 100),         # luminosité en %
    "chaleur": (50, 0, 100),                                     # couleur chaude la nuit (0 = aucune)
    "veille": (0, 0, 120),                                       # minutes avant d'éteindre l'écran (0 = jamais)
    "fond": ("aurore", ["aurore", "ocean", "foret", "coucher", "graphite", "nuit", "perso"]),
    "accent": ("bleu", ["bleu", "violet", "rose", "orange", "vert", "graphite"]),
    "dock_taille": (64, 44, 84), "dock_delai": (6, 2, 30),
    "horloge": (True, [True, False]), "secondes": (False, [True, False]),
    "economie": ("jamais", ["jamais", "batterie", "toujours"]),   # mode économie d'énergie
    "verrou_delai": (5, 0, 120),                                 # minutes sans geste avant de verrouiller (0 = jamais)
    "veille_pc_batterie": (15, 0, 240), "veille_pc_secteur": (0, 0, 240),   # vraie veille après X min (0 = jamais)
    "clavier": ("auto", ["auto", "actif", "coupe"]),
    "clavier_tactile": (True, [True, False]),                    # clavier à l'écran qui s'ouvre quand on touche un champ             # clavier + pavé : auto = coupés quand le Yoga est plié
}


def clavier_ecran_ouvert():
    """Vrai seulement si le clavier à l'écran tourne vraiment (le fichier pid peut rester après un arrêt brutal)."""
    try:
        pid = int(open("/tmp/clavier-ecran.pid").read())
        if b"clavier.py" in open(f"/proc/{pid}/cmdline", "rb").read():
            return True
    except (OSError, ValueError):
        pass
    try:
        os.remove("/tmp/clavier-ecran.pid")
    except OSError:
        pass
    return False


def lire_reglages():
    try:
        with open(REGLAGES) as f:
            r = json.load(f)
    except (OSError, ValueError):
        r = {}
    return {k: r.get(k, d[0]) if valide(k, r.get(k)) else d[0] for k, d in SCHEMA.items()}


def valide(cle, v):
    d = SCHEMA.get(cle)
    if d is None or v is None:
        return False
    if isinstance(d[1], list):
        return v in d[1] and type(v) is type(d[0])
    return type(v) is int and d[1] <= v <= d[2]


def changer_reglages(nouveaux):
    with verrou:
        r = lire_reglages()
        for k, v in (nouveaux or {}).items():
            if valide(k, v):
                r[k] = v
        tmp = REGLAGES + ".tmp"
        with open(tmp, "w") as f:
            json.dump(r, f)
        os.replace(tmp, REGLAGES)
        etat = lire_etat()
        etat.pop("applique", None)      # force la réapplication luminosité / couleur
        ecrire_etat(etat)
    appliquer_eco()
    appliquer_nuit()
    appliquer_veille(r)
    return r


def appliquer_veille(r=None):
    m = (r or lire_reglages())["veille"]
    env = dict(os.environ, DISPLAY=":0")
    if m:
        subprocess.run(["xset", "+dpms", "dpms", "0", "0", str(m * 60)], env=env, capture_output=True)
    else:
        subprocess.run(["xset", "-dpms"], env=env, capture_output=True)

verrou = threading.Lock()
IMAGES = {"/word.png": "image/png", "/powerpoint.webp": "image/webp", "/chrome.webp": "image/webp", "/falkon.png": "image/png", "/pi.png": "image/png", "/fichiers.webp": "image/webp",
          "/bascule-code.png": "image/png", "/claude.png": "image/png", "/reglages.png": "image/png", "/boutique.jpg": "image/jpeg"}
SCRIPTS = {"/fenetres.js": "text/javascript", "/boutique.js": "text/javascript", "/explorateur.js": "text/javascript", "/explorateur.css": "text/css", "/journal.js": "text/javascript", "/direct.js": "text/javascript", "/applis.js": "text/javascript", "/equipe.js": "text/javascript", "/accueil.js": "text/javascript"}   # morceaux de la page   # seules images servies (liste fermée)


def lancer(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=10)


def lire_etat():
    try:
        with open(ETAT) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"nuit": "auto"}


def ecrire_etat(etat):
    with open(ETAT, "w") as f:
        json.dump(etat, f)


# ---------- volume ----------
def volume():
    r = lancer("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@")
    m = re.search(r"([\d.]+)", r.stdout)
    return {"niveau": round(float(m.group(1)) * 100) if m else 0,
            "muet": "MUTED" in r.stdout}


# ---------- Bluetooth (bluetoothctl) ----------
MAC = re.compile(r"[0-9A-F]{2}(:[0-9A-F]{2}){5}")
bt_recherche = {"fin": 0}


def bt_liste(filtre=""):
    try:
        r = subprocess.run(["bluetoothctl", "devices"] + ([filtre] if filtre else []), capture_output=True, text=True, timeout=8)
    except subprocess.TimeoutExpired:
        return {}
    return {m.group(1): m.group(2) for m in re.finditer(r"Device ([0-9A-F:]{17}) (.+)", r.stdout)}


def bt_etat():
    try:
        show = subprocess.run(["bluetoothctl", "show"], capture_output=True, text=True, timeout=8).stdout
    except subprocess.TimeoutExpired:
        show = ""
    if "Controller" not in show:
        return {"present": True, "allume": False, "recherche": False, "appareils": []}
    tous, appaires, connectes = bt_liste(), bt_liste("Paired"), bt_liste("Connected")
    appareils = [{"mac": m, "nom": n, "appaire": m in appaires, "connecte": m in connectes}
                 for m, n in tous.items() if m in appaires or not MAC.fullmatch(n.replace("-", ":"))]   # sans les appareils sans nom
    return {"present": True, "allume": "Powered: yes" in show, "recherche": time.time() < bt_recherche["fin"], "appareils": appareils}


def bt_action(action, mac=""):
    def bc(*a, t=12):
        try:
            return subprocess.run(["bluetoothctl", "--timeout", str(t)] + list(a), capture_output=True, text=True, timeout=t + 5).stdout
        except subprocess.TimeoutExpired:
            return ""
    if action == "on":
        lancer("sudo", "-n", "modprobe", "btusb")
        lancer("sudo", "-n", "systemctl", "start", "bluetooth")
        for _ in range(10):
            if "Controller" in bc("list", t=2):
                break
            time.sleep(0.5)
    if action in ("on", "off"):
        bc("power", action, t=4)
    if action == "off":
        lancer("sudo", "-n", "systemctl", "stop", "bluetooth")
        lancer("sudo", "-n", "modprobe", "-r", "btusb")
    elif action == "rechercher":
        bt_recherche["fin"] = time.time() + 15
        threading.Thread(target=bc, args=("scan", "on"), kwargs={"t": 15}, daemon=True).start()
    elif action == "connecter" and MAC.fullmatch(mac):
        if mac not in bt_liste("Paired"):
            bc("pair", mac, t=20)
            bc("trust", mac, t=4)
        bc("connect", mac, t=15)
    elif action == "deconnecter" and MAC.fullmatch(mac):
        bc("disconnect", mac, t=6)
    elif action == "oublier" and MAC.fullmatch(mac):
        bc("remove", mac, t=6)
    return bt_etat()


def sorties_son():
    """Sorties audio (haut-parleurs, casque, Bluetooth, HDMI...) : [{id, nom, actif}]."""
    texte = lancer("wpctl", "status").stdout
    bloc = texte.split("Audio", 1)[-1].split("Sinks:", 1)[-1].split("Sources:", 1)[0]
    res = []
    for m in re.finditer(r"(\*)?\s+(\d+)\.\s+(.+?)\s+\[vol", bloc):
        res.append({"id": int(m.group(2)), "nom": m.group(3).strip(), "actif": bool(m.group(1))})
    return res


def changer_volume(action):
    if action == "plus":
        lancer("wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", "5%+")
    elif action == "moins":
        lancer("wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "5%-")
    elif action == "muet":
        lancer("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle")
    elif action.isdigit() and int(action) <= 100:     # niveau précis (curseur des réglages)
        lancer("wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{int(action)}%")
        lancer("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0")
    return volume()


# ---------- mode nuit ----------
def est_la_nuit():
    r, h = lire_reglages(), datetime.now().hour
    debut, fin = r["nuit_debut"], r["nuit_fin"]
    if debut == fin:
        return False
    return (h >= debut or h < fin) if debut > fin else (debut <= h < fin)


def gamma_nuit(chaleur):
    c = chaleur / 100
    return f"1:{1 - 0.3 * c:.2f}:{1 - 0.7 * c:.2f}"


def nuit_active(etat):
    mode = etat.get("nuit", "auto")
    return est_la_nuit() if mode == "auto" else mode == "nuit"


def appliquer_nuit():
    with verrou:
        etat = lire_etat()
        nuit = nuit_active(etat)
        if etat.get("applique") != nuit:
            r = lire_reglages()
            lum = r['lum_nuit'] if nuit else r['lum_jour']
            if etat.get("eco"):
                lum = max(1, round(lum * 0.75))      # économie d'énergie : écran un peu moins lumineux
            lancer("sudo", "-n", "brightnessctl", "-q", "set", f"{lum}%")
            subprocess.run(["xrandr", "--output", ECRAN, "--gamma", gamma_nuit(r["chaleur"]) if nuit else GAMMA_JOUR],
                           env=dict(os.environ, DISPLAY=":0"), capture_output=True, timeout=10)
            etat["applique"] = nuit
            ecrire_etat(etat)
        return {"mode": etat.get("nuit", "auto"), "nuit": nuit}


def lire_json(chemin):
    try:
        with open(chemin) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


# ---------- Économie d'énergie ----------
ECO = "/tmp/accueil-eco"          # présent quand le mode est actif (lu par la barre du haut : pile jaune)


def sur_batterie():
    return lire("/sys/class/power_supply/BAT1/status") == "Discharging"


def appliquer_eco():
    m = lire_reglages()["economie"]
    eco = m == "toujours" or (m == "batterie" and sur_batterie())
    with verrou:
        etat = lire_etat()
        change = etat.get("eco") != eco or os.path.exists(ECO) != eco
        if change:
            lancer("sudo", "-n", "/usr/local/sbin/accueil-energie", "eco" if eco else "normal")
            etat["eco"] = eco
            etat.pop("applique", None)          # luminosité à refaire
            ecrire_etat(etat)
            if eco:
                open(ECO, "w").close()
            elif os.path.exists(ECO):
                os.remove(ECO)
    if change:
        appliquer_nuit()
    return eco


def changer_nuit(mode):
    if mode in ("auto", "jour", "nuit"):
        with verrou:
            etat = lire_etat()
            etat["nuit"] = mode
            etat.pop("applique", None)
            ecrire_etat(etat)
    return appliquer_nuit()


def surveiller_nuit():
    while True:
        try:
            appliquer_eco()                     # suit le branchement / débranchement du chargeur
            appliquer_nuit()
        except Exception:
            pass
        time.sleep(15)


# ---------- infos système (fenêtre Réglages > Système) ----------
def lire(chemin, defaut=""):
    try:
        with open(chemin) as f:
            return f.read().strip()
    except OSError:
        return defaut


def systeme():
    os_nom = next((l.split("=", 1)[1].strip('"') for l in lire("/etc/os-release").splitlines()
                   if l.startswith("PRETTY_NAME=")), "Linux")
    mem = {l.split(":")[0]: int(l.split()[1]) * 1024 for l in lire("/proc/meminfo").splitlines() if l.split()}
    disque = os.statvfs("/")
    bat = "/sys/class/power_supply/BAT1"
    wifi = lancer("nmcli", "-t", "-f", "active,ssid", "dev", "wifi").stdout if os.path.exists("/usr/bin/nmcli") else ""
    ssid = next((l[4:] for l in wifi.splitlines() if l.startswith("oui:") or l.startswith("yes:")), "")
    ip = lancer("hostname", "-I").stdout.split()
    lum = lancer("brightnessctl", "-m").stdout.split(",")
    return {
        "nom": os.uname().nodename, "systeme": os_nom, "noyau": os.uname().release,
        "allume_depuis": int(float(lire("/proc/uptime", "0").split()[0])),
        "memoire": {"total": mem.get("MemTotal", 0), "utilise": mem.get("MemTotal", 0) - mem.get("MemAvailable", 0)},
        "disque": {"total": disque.f_blocks * disque.f_frsize,
                   "utilise": (disque.f_blocks - disque.f_bfree) * disque.f_frsize},
        "batterie": {"niveau": int(lire(bat + "/capacity", "0") or 0), "etat": lire(bat + "/status")}
        if os.path.exists(bat) else None,
        "wifi": ssid, "ip": ip[0] if ip else "",
        "luminosite": int(lum[3].rstrip("%")) if len(lum) > 3 else None,
    }


# ---------- Informations matériel et logiciel (Réglages > Ce PC) ----------
cache_materiel = {"t": 0, "donnees": None}


def _cmd(*cmd, sudo=False):
    try:
        return subprocess.run((["sudo", "-n"] if sudo else []) + list(cmd), capture_output=True, text=True,
                              timeout=8).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _taille(o):
    for u in ("o", "Ko", "Mo", "Go", "To"):
        if o < 1024 or u == "To":
            return f"{o:.0f} {u}" if u in ("o", "Ko") else f"{o:.1f} {u}".replace(".", ",")
        o /= 1024


def materiel():
    """Tout ce qu'on sait du PC, rangé par rubriques : [{titre, icone, lignes: [[nom, valeur], ...]}].
    Le fixe (modèle, processeur, barrettes...) est gardé 10 min ; le reste (température, batterie) est relu."""
    if cache_materiel["donnees"] and time.time() - cache_materiel["t"] < 600:
        fixe = cache_materiel["donnees"]
    else:
        fixe = _materiel_fixe()
        cache_materiel.update(t=time.time(), donnees=fixe)
    return {"resume": fixe["resume"], "rubriques": fixe["rubriques"] + _materiel_vivant()}


def _materiel_fixe():
    dmi = lambda n: lire(f"/sys/class/dmi/id/{n}")
    cpu = {}
    for l in _cmd("lscpu").splitlines():
        if ":" in l:
            k, v = l.split(":", 1)
            cpu[k.strip()] = v.strip()
    nom_cpu = re.sub(r"\s+", " ", cpu.get("Nom de modèle", cpu.get("Model name", "")).replace("(R)", "").replace("(TM)", "")).strip()
    rub = []
    modele = dmi("product_version") or dmi("product_name")
    rub.append({"titre": "Ordinateur", "icone": "💻", "lignes": [
        ["Modèle", modele], ["Référence", dmi("product_name")], ["Fabricant", dmi("sys_vendor").capitalize()],
        ["Gamme", dmi("product_family")], ["Format", "Portable convertible 2 en 1 (écran tactile qui se retourne)"
                                           if "YOGA" in modele.upper() else dmi("chassis_type")],
        ["Nom sur le réseau", os.uname().nodename],
        ["Numéro de série", dmi("product_serial") or _cmd("dmidecode", "-s", "system-serial-number", sudo=True).strip() or "—"]]})
    freq = lambda k: (f"{float(cpu[k].replace(',', '.')) / 1000:.2f} GHz".replace(".", ",") if cpu.get(k) else "—")
    gouv = lire("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor")
    rub.append({"titre": "Processeur", "icone": "🧠", "lignes": [
        ["Modèle", nom_cpu], ["Cœurs / fils", f"{cpu.get('Cœur(s) par socket', cpu.get('Core(s) per socket', '?'))} cœurs, "
                                               f"{cpu.get('Processeur(s)', cpu.get('CPU(s)', '?'))} fils"],
        ["Fréquence", f"{freq('Vitesse minimale du processeur en MHz')} à {freq('Vitesse maximale du processeur en MHz')}"],
        ["Mémoire cache", " · ".join(f"{k.replace('Cache ', '')} {cpu[k]}" for k in cpu if k.startswith("Cache"))],
        ["Architecture", cpu.get("Architecture", "")], ["Fabricant", cpu.get("Identifiant constructeur", cpu.get("Vendor ID", "")).replace("GenuineIntel", "Intel")],
        ["Gestion de la vitesse", gouv]]})
    # Mémoire vive : barrettes (dmidecode, root)
    barrettes, bloc = [], {}
    for l in _cmd("dmidecode", "-t", "17", sudo=True).splitlines() + [""]:
        l = l.strip()
        if not l:
            if bloc.get("Size", "No Module").lower().startswith(("no ", "none")) is False and bloc.get("Size"):
                barrettes.append(bloc)
            bloc = {}
        elif ":" in l:
            k, v = l.split(":", 1)
            bloc[k.strip()] = v.strip()
    total = int(lire("/proc/meminfo").split()[1]) * 1024
    lignes = [["Mémoire vive totale", _taille(total) + " (vue par le système)"]]
    for i, b in enumerate(barrettes, 1):
        info = [b.get("Size", "")]
        for k in ("Type", "Speed", "Manufacturer", "Part Number"):
            v = b.get(k, "")
            if v and v.lower() not in ("unknown", "none", "not specified", "undefined"):
                info.append(v)
        lignes.append([f"Emplacement {i}" + (f" ({b['Locator']})" if b.get("Locator") else ""), " · ".join(info)])
    zram = lire("/sys/block/zram0/disksize")
    if zram and zram != "0":
        lignes.append(["Mémoire compressée (zram)", _taille(int(zram))])
    rub.append({"titre": "Mémoire", "icone": "🧩", "lignes": lignes})
    # Stockage
    lignes = []
    try:
        disques = json.loads(_cmd("lsblk", "-J", "-b", "-d", "-o", "NAME,MODEL,SIZE,ROTA,TRAN,TYPE")).get("blockdevices", [])
    except ValueError:
        disques = []
    for d in disques:
        if d.get("type") != "disk" or d["name"].startswith(("zram", "loop")):
            continue
        sorte = "disque dur (à plateaux)" if d.get("rota") in (True, "1", 1) else "SSD"
        lignes.append([f"Disque {d['name']}", f"{(d.get('model') or '').strip()} · {_taille(int(d['size']))} · {sorte}"
                                               + (f" · {d['tran'].upper()}" if d.get("tran") else "")])
    for point in ("/", "/home"):
        try:
            s = os.statvfs(point)
        except OSError:
            continue
        if point == "/home" and os.stat("/home").st_dev == os.stat("/").st_dev:
            continue
        lignes.append([f"Partition {point}", f"{_taille((s.f_blocks - s.f_bfree) * s.f_frsize)} utilisés sur {_taille(s.f_blocks * s.f_frsize)}"])
    rub.append({"titre": "Stockage", "icone": "💽", "lignes": lignes})
    # Graphisme et écran
    pci = _cmd("lspci").splitlines()
    vga = next((l.split(": ", 1)[1] for l in pci if "VGA" in l), "")
    xr = _cmd("xrandr", "--current")
    ecran = re.search(r"(\S+) connected.*?(\d+)x(\d+)\+\d+\+\d+.*?(\d+)mm x (\d+)mm", xr)
    lignes = [["Puce graphique", ("Intel HD Graphics (Bay Trail) — " if "Atom" in vga else "")
               + re.sub(r" \(rev \w+\)", "", vga).replace("Intel Corporation ", "Intel ")]]
    if ecran:
        pouces = (int(ecran.group(4)) ** 2 + int(ecran.group(5)) ** 2) ** 0.5 / 25.4
        hz = re.search(r"(\d+\.\d+)\*", xr)
        lignes += [["Écran intégré", f"{pouces:.1f} pouces · {ecran.group(2)} × {ecran.group(3)}".replace(".", ",")
                    + (f" · {float(hz.group(1)):.0f} Hz" if hz else "")]]
    entrees = lire("/proc/bus/input/devices")
    tactile = re.search(r'N: Name="(ATML[^"]*|[^"]*[Tt]ouch[Ss]creen[^"]*)"', entrees)
    if tactile:
        lignes.append(["Écran tactile", tactile.group(1).split(" ")[0].replace("ATML1000:00", "Atmel maXTouch (ATML1000)")])
    rub.append({"titre": "Graphisme et écran", "icone": "🖥️", "lignes": lignes})
    # Réseau
    lignes = []
    for l in pci:
        if "Network controller" in l or "Ethernet controller" in l:
            lignes.append(["Wi-Fi" if "Network" in l else "Ethernet (câble)",
                           re.sub(r" \(rev \w+\)", "", l.split(": ", 1)[1]).replace("Intel Corporation", "Intel")
                           .replace("Realtek Semiconductor Co., Ltd.", "Realtek")])
    for n in sorted(os.listdir("/sys/class/net")):
        if n == "lo":
            continue
        mac = lire(f"/sys/class/net/{n}/address")
        lignes.append([f"Carte {n}", (mac + " · " if mac and n != "tailscale0" else "") + ("connectée" if lire(f"/sys/class/net/{n}/operstate") in ("up", "unknown") else "débranchée")])
    rub.append({"titre": "Réseau", "icone": "📶", "lignes": lignes})
    # Périphériques intégrés (USB, son, caméra, Bluetooth, capteurs)
    lignes = []
    son = re.findall(r"\]: ([^\n]+)", lire("/proc/asound/cards"))
    if son:
        lignes.append(["Carte son", ", ".join(s.strip() for s in son)])
    for l in _cmd("lsusb").splitlines():
        m = re.match(r"Bus \d+ Device \d+: ID (\S+) (.*)", l)
        if m and "root hub" not in m.group(2) and "Hub" not in m.group(2):
            nom = m.group(2)
            sorte = ("Caméra" if re.search(r"cam", nom, re.I) else "Bluetooth" if "Bluetooth" in nom
                     else "Lecteur de cartes SD" if "Card Reader" in nom else "USB")
            lignes.append([sorte, nom.replace("Intel Corp.", "Intel").replace("Realtek Semiconductor Corp.", "Realtek")])
    for nom in re.findall(r'N: Name="([^"]+)"', entrees):
        if "keyboard" in nom.lower():
            lignes.append(["Clavier", nom.replace("AT Translated Set 2 keyboard", "Clavier intégré (PS/2)")])
        elif "touchpad" in nom.lower():
            lignes.append(["Pavé tactile", nom.replace("ETPS/2 ", "")])
    capteurs = sorted({lire(f"/sys/bus/iio/devices/{d}/name") for d in os.listdir("/sys/bus/iio/devices")} - {""}) \
        if os.path.isdir("/sys/bus/iio/devices") else []
    if capteurs:
        capteurs = sorted({re.sub(r"-(any-motion-)?dev\d+$", "", c) for c in capteurs})
        lignes.append(["Capteurs", "2 accéléromètres (" + ", ".join(capteurs) + ") : écran retourné / plié"
                       if len(capteurs) == 2 else ", ".join(capteurs)])
    rub.append({"titre": "Périphériques intégrés", "icone": "🔌", "lignes": lignes})
    # Carte mère, BIOS
    rub.append({"titre": "Carte mère et BIOS", "icone": "🔧", "lignes": [
        ["Carte mère", f"{dmi('board_vendor').capitalize()} {dmi('board_name')}"],
        ["BIOS", f"{dmi('bios_vendor').capitalize()} {dmi('bios_version')} du {dmi('bios_date')}"],
        ["Démarrage", "UEFI" if os.path.isdir("/sys/firmware/efi") else "BIOS classique (Legacy)"],
        ["Veille", "profonde (S3)" if "[deep]" in lire("/sys/power/mem_sleep") else "légère (s2idle)"]]})
    # Logiciels
    os_nom = next((l.split("=", 1)[1].strip('"') for l in lire("/etc/os-release").splitlines()
                   if l.startswith("PRETTY_NAME=")), "Linux")
    premiere = lambda *c: (_cmd(*c).strip().splitlines() or [""])[0]
    lignes = [["Système", os_nom], ["Noyau Linux", os.uname().release], ["Gestionnaire de fenêtres", premiere("openbox", "--version")],
              ["Serveur graphique", "X11 (Xorg)"], ["Effets (transparence)", "picom" if shutil.which("picom") else "—"],
              ["Claude Code", premiere(os.path.expanduser("~/.local/bin/claude"), "--version")],
              ["Google Chrome", premiere("google-chrome", "--version").replace("Google Chrome ", "")]]
    for nom, cmd in (("Navigateur", "falkon"),):
        if shutil.which(cmd):
            v = re.search(r"[\d.]+", _cmd("dpkg-query", "-W", "-f=${Version}", cmd))
            lignes.append([nom, f"Falkon {v.group(0) if v else ''}".strip()])
    lignes += [["Python", sys.version.split()[0]], ["Paquets installés", str(sum(1 for l in _cmd("dpkg-query", "-f", ".\n", "-W").splitlines()))]]
    rub.append({"titre": "Logiciels", "icone": "🧾", "lignes": lignes})
    resume = {"modele": modele, "processeur": nom_cpu, "memoire": _taille(sum(int(re.sub(r"\D", "", b.get("Size", "0")) or 0) * (1024 ** 3 if "GB" in b.get("Size", "") else 1024 ** 2) for b in barrettes) or total),
              "disque": lignes and next((v for k, v in sum((r["lignes"] for r in rub if r["titre"] == "Stockage"), []) if k.startswith("Disque")), ""),
              "graphisme": "Intel HD Graphics (Bay Trail)" if "Atom" in vga else vga, "systeme": os_nom,
              "ecran": next((v for r in rub for k, v in r["lignes"] if k == "Écran intégré"), "")}
    return {"resume": resume, "rubriques": rub}


def _materiel_vivant():
    """Ce qui bouge : batterie, températures, allumé depuis, mémoire utilisée."""
    lignes = []
    bat = "/sys/class/power_supply/BAT1"
    if os.path.exists(bat):
        neuf, plein = int(lire(bat + "/energy_full_design", "0") or 0), int(lire(bat + "/energy_full", "0") or 0)
        etat = {"Charging": "en charge", "Discharging": "sur batterie", "Full": "pleine", "Not charging": "branchée"}.get(lire(bat + "/status"), lire(bat + "/status"))
        lignes = [["Niveau", f"{lire(bat + '/capacity')} % · {etat}"],
                  ["Modèle", f"{lire(bat + '/manufacturer')} {lire(bat + '/model_name')}".strip()],
                  ["Capacité", f"{plein / 1e6:.1f} Wh sur {neuf / 1e6:.1f} Wh d'origine".replace(".", ",") if neuf else "—"],
                  ["Santé", f"{round(100 * plein / neuf)} %" if neuf else "—"], ["Cycles de charge", lire(bat + "/cycle_count", "—")]]
        p = int(lire(bat + "/power_now", "0") or 0)
        if p:
            lignes.append(["Consommation", f"{p / 1e6:.1f} W".replace(".", ",")])
        lignes.append(["Chargeur", "branché" if lire("/sys/class/power_supply/ADP1/online") == "1" else "débranché"])
    rub = [{"titre": "Batterie", "icone": "🔋", "lignes": lignes}] if lignes else []
    temps = []
    for z in sorted(os.listdir("/sys/class/thermal")):
        t = lire(f"/sys/class/thermal/{z}/temp")
        typ = lire(f"/sys/class/thermal/{z}/type")
        if t.lstrip("-").isdigit() and int(t) > 0 and typ and "INT3400" not in typ:
            temps.append([{"TCPU": "Processeur", "soc_dts0": "Puce (capteur 1)", "soc_dts1": "Puce (capteur 2)"}.get(typ, typ),
                          f"{int(t) / 1000:.0f} °C"])
    mem = {l.split(":")[0]: int(l.split()[1]) * 1024 for l in lire("/proc/meminfo").splitlines() if l.split()}
    secs = int(float(lire("/proc/uptime", "0").split()[0]))
    rub.append({"titre": "En ce moment", "icone": "⏱️", "lignes": [
        ["Allumé depuis", f"{secs // 86400} j {secs % 86400 // 3600} h {secs % 3600 // 60} min" if secs >= 86400 else f"{secs // 3600} h {secs % 3600 // 60} min"],
        ["Mémoire utilisée", f"{_taille(mem.get('MemTotal', 0) - mem.get('MemAvailable', 0))} sur {_taille(mem.get('MemTotal', 0))}"],
        ["Charge du processeur", lire("/proc/loadavg").split(" ")[0].replace(".", ",") + " (moyenne sur 1 min, 2 = plein)"]] + temps})
    return rub


# ---------- Pi 5 ----------
# Interrogé seulement quand la page « Pi 5 » est ouverte. La clé du Lenovo
# ne peut lancer que /usr/local/bin/etat-pi sur le Pi (lecture seule).
PI = os.environ.get("ASSISTANT_PI", "")
cache_pi = {"t": 0, "donnees": None}


def etat_pi():
    """État du Pi 5. Répond tout de suite avec le dernier état connu et le relit en arrière-plan
    (l'appli Pi s'ouvre sans attendre la connexion SSH)."""
    if time.time() - cache_pi["t"] < 4:
        return cache_pi["donnees"]
    if cache_pi.get("donnees") is not None:
        if not cache_pi.get("lecture"):
            cache_pi["lecture"] = True
            threading.Thread(target=_lire_pi, daemon=True).start()
        return cache_pi["donnees"]
    return _lire_pi()


def _lire_pi():
    try:
        r = subprocess.run(
            ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8",
             "-o", "StrictHostKeyChecking=accept-new",
             "-o", "ControlMaster=auto", "-o", "ControlPath=/tmp/accueil-ssh-pi", "-o", "ControlPersist=10m", PI],
            capture_output=True, text=True, timeout=15)
        donnees = json.loads(r.stdout) if r.returncode == 0 else {"erreur": "Pi injoignable"}
    except (subprocess.TimeoutExpired, ValueError):
        donnees = {"erreur": "Pi injoignable"}
    cache_pi.update(t=time.time(), donnees=donnees, lecture=False)
    return donnees


# ---------- Fichiers du Pi 5 (partages Samba montés en lecture seule) ----------
RACINE_PI = "/mnt/pi5"
PARTAGES = {"disque-fichier": "Disque fichier", "impression-3d": "Impression 3D"}
TYPES = {
    "image": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".avif"},
    "video": {".mp4", ".webm", ".mkv", ".mov", ".m4v", ".ogv"},
    "audio": {".mp3", ".m4a", ".ogg", ".opus", ".wav", ".flac", ".aac"},
    "pdf": {".pdf"},
    "texte": {".txt", ".md", ".csv", ".log", ".json", ".gcode", ".ini", ".cfg"},
}
MIME = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".gif": "image/gif",
        ".webp": "image/webp", ".bmp": "image/bmp", ".avif": "image/avif",
        ".mp4": "video/mp4", ".m4v": "video/mp4", ".webm": "video/webm", ".mkv": "video/x-matroska",
        ".mov": "video/quicktime", ".ogv": "video/ogg", ".mp3": "audio/mpeg", ".m4a": "audio/mp4",
        ".ogg": "audio/ogg", ".opus": "audio/ogg", ".wav": "audio/wav", ".flac": "audio/flac",
        ".aac": "audio/aac", ".pdf": "application/pdf"}


def type_fichier(nom):
    ext = os.path.splitext(nom)[1].lower()
    return next((t for t, exts in TYPES.items() if ext in exts), "autre")


def chemin_sur(relatif):
    """Chemin réel sous /mnt/pi5, ou None s'il sort de là (« .. », liens...)."""
    reel = os.path.realpath(os.path.join(RACINE_PI, relatif.lstrip("/")))
    return reel if reel == RACINE_PI or reel.startswith(RACINE_PI + "/") else None


def lister(relatif):
    if relatif.strip("/") == "":
        return {"chemin": "", "elements": [{"nom": n, "titre": t, "dossier": True} for n, t in PARTAGES.items()]}
    reel = chemin_sur(relatif)
    if not reel or not os.path.isdir(reel):
        return {"erreur": "Dossier introuvable"}
    elements = []
    try:
        with os.scandir(reel) as it:
            for e in it:
                if e.name.startswith("."):
                    continue
                try:
                    st = e.stat()
                    dossier = e.is_dir()
                except OSError:
                    continue
                elements.append({"nom": e.name, "dossier": dossier, "taille": 0 if dossier else st.st_size,
                                 "date": int(st.st_mtime), "type": "dossier" if dossier else type_fichier(e.name)})
    except OSError:
        return {"erreur": "Le Pi 5 ne répond pas, ou le mot de passe du partage n'est pas réglé"}
    elements.sort(key=lambda x: (not x["dossier"], x["nom"].lower()))
    return {"chemin": relatif.strip("/"), "elements": elements}


# ---------- Explorateur de fichiers (PC + Pi 5) ----------
# Le PC (dossier perso) se lit et se modifie ; le Pi 5 (/mnt/pi5) se lit seulement.
PERSO = os.path.realpath(os.path.expanduser("~"))
CORBEILLE = os.path.join(PERSO, ".local/share/Trash")
TAILLE_MAX_TEXTE = 5 * 1024 * 1024


def dans(reel, racine):
    return reel == racine or reel.startswith(racine + "/")


def fs_reel(chemin, ecriture=False):
    """Chemin réel autorisé (dossier perso, ou Pi 5 en lecture), sinon None."""
    if not chemin or not chemin.startswith("/"):
        return None
    reel = os.path.realpath(chemin)
    if dans(reel, PERSO) or dans(reel, "/media"):      # dossier perso, clés USB, cartes SD, disques branchés
        return reel
    if not ecriture and dans(reel, RACINE_PI):
        return reel
    return None


def fs_liste(chemin, caches=False):
    reel = fs_reel(chemin)
    if not reel:
        return {"erreur": "Emplacement non autorisé"}
    if not os.path.isdir(reel):
        return {"erreur": "Dossier introuvable"}
    elements = []
    try:
        with os.scandir(reel) as it:
            for e in it:
                if e.name.startswith(".") and not caches:
                    continue
                try:
                    st = e.stat()
                    dossier = e.is_dir()
                except OSError:
                    continue
                elements.append({"nom": e.name, "dossier": dossier, "taille": 0 if dossier else st.st_size,
                                 "date": int(st.st_mtime), "type": "dossier" if dossier else type_fichier(e.name)})
    except PermissionError:
        return {"erreur": "Accès refusé"}
    except OSError:
        return {"erreur": "Le Pi 5 ne répond pas (éteint, ou mot de passe du partage pas réglé)"
                if dans(reel, RACINE_PI) else "Lecture impossible"}
    elements.sort(key=lambda x: (not x["dossier"], x["nom"].lower()))
    try:
        st = os.statvfs(reel)
        libre = st.f_bavail * st.f_frsize
    except OSError:
        libre = None
    return {"chemin": reel, "elements": elements, "libre": libre,
            "ecriture": fs_reel(reel, True) is not None and os.access(reel, os.W_OK)}


def nom_libre(dossier, nom):
    """« nom », ou « nom 2 », « nom 3 »... s'il existe déjà."""
    base, ext = os.path.splitext(nom) if not os.path.isdir(os.path.join(dossier, nom)) else (nom, "")
    essai, n = nom, 2
    while os.path.lexists(os.path.join(dossier, essai)):
        essai, n = f"{base} {n}{ext}", n + 1
    return essai


def nom_valide(nom):
    return isinstance(nom, str) and nom.strip() and "/" not in nom and nom not in (".", "..") and len(nom) <= 255


def vers_corbeille(reel):
    """Corbeille standard de Linux (~/.local/share/Trash), comme les autres explorateurs."""
    from urllib.parse import quote
    os.makedirs(os.path.join(CORBEILLE, "files"), exist_ok=True)
    os.makedirs(os.path.join(CORBEILLE, "info"), exist_ok=True)
    nom = nom_libre(os.path.join(CORBEILLE, "files"), os.path.basename(reel))
    with open(os.path.join(CORBEILLE, "info", nom + ".trashinfo"), "w") as f:
        f.write(f"[Trash Info]\nPath={quote(reel)}\nDeletionDate={time.strftime('%Y-%m-%dT%H:%M:%S')}\n")
    shutil.move(reel, os.path.join(CORBEILLE, "files", nom))


def fs_action(d):
    """Actions de l'explorateur. Renvoie {"ok": True, ...} ou {"erreur": "..."}."""
    a = d.get("action")
    protege = {PERSO, os.path.join(PERSO, ".local/share/Trash/files")}
    if a == "nouveau_dossier":
        dossier = fs_reel(d.get("dossier", ""), True)
        if not dossier or not os.path.isdir(dossier):
            return {"erreur": "Impossible de créer un dossier ici"}
        nom = nom_libre(dossier, d.get("nom") if nom_valide(d.get("nom")) else "Nouveau dossier")
        os.mkdir(os.path.join(dossier, nom))
        return {"ok": True, "nom": nom}
    if a == "renommer":
        reel = fs_reel(d.get("chemin", ""), True)
        nom = d.get("nom")
        if not reel or reel in protege or not nom_valide(nom):
            return {"erreur": "Impossible de renommer"}
        cible = os.path.join(os.path.dirname(reel), nom.strip())
        if os.path.lexists(cible):
            return {"erreur": "Ce nom est déjà pris"}
        os.rename(reel, cible)
        return {"ok": True, "nom": nom.strip()}
    if a == "corbeille":
        n = 0
        for c in d.get("chemins", [])[:500]:
            reel = fs_reel(c, True)
            if reel and reel not in protege and os.path.lexists(reel):
                if dans(reel, CORBEILLE):
                    shutil.rmtree(reel) if os.path.isdir(reel) and not os.path.islink(reel) else os.remove(reel)
                    info = os.path.join(CORBEILLE, "info", os.path.basename(reel) + ".trashinfo")
                    if os.path.exists(info):
                        os.remove(info)
                else:
                    vers_corbeille(reel)
                n += 1
        return {"ok": True, "n": n}
    if a == "vider_corbeille":
        for sous in ("files", "info"):
            shutil.rmtree(os.path.join(CORBEILLE, sous), ignore_errors=True)
        return {"ok": True}
    if a in ("copier", "deplacer"):
        vers = fs_reel(d.get("vers", ""), True)
        if not vers or not os.path.isdir(vers):
            return {"erreur": "On ne peut pas mettre de fichiers ici" + (" (le Pi 5 est en lecture seule)" if dans(os.path.realpath(d.get("vers", "/")), RACINE_PI) else "")}
        n = 0
        for c in d.get("chemins", [])[:500]:
            src = fs_reel(c, ecriture=(a == "deplacer"))
            if not src or src in protege or not os.path.lexists(src) or dans(vers, src):
                continue
            nom = os.path.basename(src)
            if a == "deplacer" and os.path.dirname(src) == vers:
                continue
            cible = os.path.join(vers, nom_libre(vers, nom))
            if a == "deplacer":
                shutil.move(src, cible)
            elif os.path.isdir(src):
                shutil.copytree(src, cible, symlinks=True)
            else:
                shutil.copy2(src, cible)
            n += 1
        return {"ok": True, "n": n}
    if a == "enregistrer":
        reel = fs_reel(d.get("chemin", ""), True)
        texte = d.get("texte")
        if not reel or not isinstance(texte, str) or len(texte) > TAILLE_MAX_TEXTE or os.path.isdir(reel):
            return {"erreur": "Impossible d'enregistrer ce fichier"}
        tmp = reel + ".enregistrement~"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(texte)
        if os.path.exists(reel):
            shutil.copymode(reel, tmp)
        os.replace(tmp, reel)
        return {"ok": True}
    return {"erreur": "action inconnue"}


# ---------- Claude (Claude Code du Lenovo, en mode non interactif) ----------
# La page envoie un message ; on lance « claude -p » et on renvoie son flux JSON
# ligne par ligne. Les conversations sont gardées dans claude-conversations.json.
CLAUDE = os.environ.get("ACCUEIL_CLAUDE") or os.path.expanduser("~/.local/bin/claude")   # autre programme : pour les tests
CONV = os.path.join(DOSSIER, "claude-conversations.json")
sys.path.insert(0, DOSSIER)
try:
    import guide        # mémo pour le mode « une demande à la fois » (guide.py)
except Exception:
    guide = None
MODES = {"auto", "acceptEdits", "plan", "bypassPermissions"}
# Choix du modèle (Claude Code) : ceux qui répondent sur ce compte (essayés le 2026-12-05)
MODELES = {"claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5", "claude-fable-5-2", "claude-fable-5-1", "claude-fable-5",
           "claude-opus-5", "claude-sonnet-5", "claude-opus-4-8", "claude-opus-4-7", "claude-opus-4-6", "claude-sonnet-4-6",
           "claude-opus-4-5-20251101", "claude-haiku-4-5-20251001", "claude-opus-4-1-20250805", "claude-opus-4-20250514"}
compte_cache = {"t": 0, "info": None}


def compte_claude():
    """Compte connecté (adresse et forfait), via « claude auth status ». Gardé 10 min."""
    if compte_cache["info"] is None or time.time() - compte_cache["t"] > 600:
        try:
            d = json.loads(subprocess.run([CLAUDE, "auth", "status"], capture_output=True, text=True, timeout=20).stdout)
            compte_cache["info"] = {"email": d.get("email", ""), "forfait": d.get("subscriptionType", "")} if d.get("loggedIn") else {}
        except (OSError, ValueError, subprocess.TimeoutExpired):
            compte_cache["info"] = {}
        compte_cache["t"] = time.time()
    return compte_cache["info"]
verrou_conv = threading.Lock()
en_cours = {}   # id de requête -> processus claude


# ---------- « En direct » dans le Journal : ce que Claude fait, étape par étape (/api/direct) ----------
# Chaque demande envoyée à Claude devient une « tâche » ; ses événements sont simplifiés et gardés ici
# (les 60 dernières, tous projets confondus, aussi dans journal/direct.json pour survivre à un redémarrage du serveur).
FICHIER_DIRECT = os.path.join(DOSSIER, "journal", "direct.json")
verrou_direct = threading.Lock()
try:
    with open(FICHIER_DIRECT) as f:
        direct = [t for t in json.load(f) if t.get("projet")]   # sans projet = conversation non connectée : on ne garde rien
except (OSError, ValueError):
    direct = []
for _t in direct:      # demande coupée par un redémarrage du serveur : elle ne restera pas « en cours » pour toujours
    if not _t.get("fin"):
        _t.update(fin=(_t["evs"][-1]["h"] if _t.get("evs") else _t["debut"]), phase="Interrompu")


def _court(v, n):
    """Raccourcit les longues valeurs (entrées d'outils) pour garder le flux léger."""
    if isinstance(v, str):
        return v if len(v) <= n else v[:n] + f"… (+{len(v) - n} caractères)"
    if isinstance(v, dict):
        return {k: _court(x, n) for k, x in v.items()}
    if isinstance(v, list):
        return [_court(x, n) for x in v[:30]]
    return v


def direct_debut(rid, message, projet, garder=True):
    t = {"id": rid or f"t{int(time.time() * 1000)}", "message": message[:4000], "projet": projet,
         "debut": time.time(), "fin": None, "phase": "Réfléchit", "evs": [], "quota0": lire_quota()}
    if garder:          # conversation « Non connectée » : rien dans l'onglet En direct de l'Assistant IA
        with verrou_direct:
            direct.append(t)
            del direct[:-60]
    return t


def direct_ev(t, ev):
    """Garde l'essentiel d'un événement de claude -p : textes, actions (outils), résultats, bilan."""
    ty, h = ev.get("type"), round(time.time(), 1)
    if ty == "stream_event":
        cb = (ev.get("event") or {}).get("content_block") or {}
        t["phase"] = {"thinking": "Réfléchit", "tool_use": "Prépare une action", "text": "Écrit"}.get(cb.get("type"), t["phase"])
    elif ty == "assistant":
        for b in (ev.get("message") or {}).get("content") or []:
            if b.get("type") == "text" and b.get("text", "").strip():
                t["evs"].append({"k": "texte", "t": b["text"][:6000], "h": h})
            elif b.get("type") == "tool_use":
                t["evs"].append({"k": "outil", "id": b.get("id"), "nom": b.get("name"), "entree": _court(b.get("input") or {}, 2500), "h": h})
                t["phase"] = "Agit"
    elif ty == "user":
        for b in (ev.get("message") or {}).get("content") or []:
            if isinstance(b, dict) and b.get("type") == "tool_result":
                c = b.get("content")
                if isinstance(c, list):
                    c = "\n".join(x.get("text", "") for x in c if isinstance(x, dict))
                t["evs"].append({"k": "res", "id": b.get("tool_use_id"), "err": bool(b.get("is_error")), "r": str(c or "")[:1500], "h": h})
        direct_verifs(t)
        t["phase"] = "Réfléchit"
    elif ty == "result":
        u = ev.get("usage") or {}
        t["evs"].append({"k": "bilan", "err": bool(ev.get("is_error")), "duree": ev.get("duration_ms"), "etapes": ev.get("num_turns"),
                         "cout": ev.get("total_cost_usd"), "sortie": u.get("output_tokens"), "h": h})
    elif ty == "texte_brut":
        t["evs"].append({"k": "texte", "t": str(ev.get("texte", ""))[:2000], "h": h})


def direct_verifs(t):
    """Ajoute les vérifications automatiques (verifie.py, lancé par Claude Code après chaque modif) faites depuis la dernière fois."""
    try:
        with open("/tmp/accueil-verifs.jsonl") as f:
            for ligne in f:
                v = json.loads(ligne)
                if v.get("t") and v["t"] != t["id"]:       # vérification d'une autre conversation lancée en même temps
                    continue
                if v.get("h", 0) > t.get("hv", t["debut"]):
                    t["evs"].append({"k": "verif", "f": v.get("f"), "ok": v.get("ok"), "m": v.get("m"), "h": v["h"]})
                    t["hv"] = v["h"]
    except (OSError, ValueError):
        pass


def direct_fin(t, reponse, session):
    t.update(fin=time.time(), reponse=(reponse or "")[:12000], session=session, phase="Terminé")
    q0, q1 = t.get("quota0") or {}, lire_quota()
    if session:      # part du quota (5 h / semaine) prise par cette conversation, lue dans l'app (Tokens consommés)
        try:
            with open(QUOTA_CONV) as f:
                parts = json.load(f)
        except (OSError, ValueError):
            parts = {}
        p = parts.setdefault(session, {})
        for k in ("cinq_heures", "semaine"):
            if k in q0 and k in q1 and q0[k].get("remise") == q1[k].get("remise"):
                p[k] = round(p.get(k, 0) + max(0, q1[k]["pourcent"] - q0[k]["pourcent"]), 4)
        with open(QUOTA_CONV + ".tmp", "w") as f:
            json.dump(parts, f)
        os.replace(QUOTA_CONV + ".tmp", QUOTA_CONV)
    with verrou_direct:
        try:
            tmp = FICHIER_DIRECT + ".tmp"
            with open(tmp, "w") as f:
                json.dump(direct, f, ensure_ascii=False)
            os.replace(tmp, FICHIER_DIRECT)
        except OSError:
            pass


def direct_api(q):
    """Liste des tâches + la tâche demandée (ou la dernière) à partir de l'événement n."""
    with verrou_direct:
        vus = [t for t in direct if t.get("projet") and t["message"].startswith("QUESTION:") == ((q.get("q") or [""])[0] == "1")]
        liste = [{k: t.get(k) for k in ("id", "message", "projet", "debut", "fin", "phase")} for t in vus]
        tid = (q.get("t") or [""])[0]
        t = next((x for x in vus if x["id"] == tid), None) or (vus[-1] if vus else None)
        if not t:
            return {"liste": [], "tache": None}
        try:
            n = max(0, int((q.get("n") or ["0"])[0])) if t["id"] == tid else 0
        except ValueError:
            n = 0
        tache = {k: v for k, v in t.items() if k != "evs"}
        tache.update(evs=t["evs"][n:], n=n, total=len(t["evs"]), maintenant=time.time())
        return {"liste": liste, "tache": tache, "quota": lire_quota()}


LIBRES = os.path.join(DOSSIER, "journal", "libres.json")    # sessions « Non connectée », gardées côté serveur


def lire_libres():
    try:
        with open(LIBRES) as f:
            return set(json.load(f))
    except (OSError, ValueError):
        return set()


def ecrire_libres(s):
    with open(LIBRES + ".tmp", "w") as f:
        json.dump(sorted(s), f)
    os.replace(LIBRES + ".tmp", LIBRES)


def lire_conversations():
    try:
        with open(CONV) as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def ecrire_conversations(convs):
    tmp = CONV + ".tmp"
    with open(tmp, "w") as f:
        json.dump(convs, f, ensure_ascii=False, indent=0)   # lignes courtes : un grep ne sort pas tout le fichier
    os.replace(tmp, CONV)


def taille_contexte(usage):
    """Tokens envoyés à Claude au dernier appel = taille de la conversation (ce qui est renvoyé à chaque message)."""
    if not isinstance(usage, dict):
        return None
    t = sum(usage.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    return t or None


def contexte_session(session):
    """Taille de la conversation lue dans le fichier de session de Claude Code (dernier appel au modèle).
    Sert pour les conversations d'avant la jauge, qui n'ont pas encore de taille enregistrée."""
    chemin = os.path.expanduser(f"~/.claude/projects/-home-lenovo/{session}.jsonl")
    try:
        with open(chemin, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 3_000_000))
            lignes = f.read().decode(errors="replace").splitlines()
    except OSError:
        return None
    for l in reversed(lignes):
        if '"usage"' not in l:
            continue
        try:
            e = json.loads(l)
        except ValueError:
            continue
        if e.get("type") == "assistant" and isinstance(e.get("message"), dict):
            t = taille_contexte(e["message"].get("usage"))
            if t:
                return t
    return None


def noter_contexte(session, contexte, info=None):
    """Met à jour la taille de la conversation (et ajoute une ligne d'info, ex. après un compactage)."""
    with verrou_conv:
        convs = lire_conversations()
        conv = next((c for c in convs if c["id"] == session), None)
        if not conv:
            return
        if contexte:
            conv["contexte"] = contexte
        if info:
            conv["messages"].append({"role": "info", "texte": info})
        ecrire_conversations(convs)


def enregistrer_echange(session, titre, question, reponse, outils, contexte=None, unique=None):
    with verrou_conv:
        convs = lire_conversations()
        conv = next((c for c in convs if c["id"] == session), None)
        if not conv:
            titre = titre.split("\n\nFichiers joints (à lire) :")[0].replace("\n", " ").strip() or "Fichiers joints"
            conv = {"id": session, "titre": titre[:60], "messages": []}
            if unique:      # « Une demande à la fois » : la conversation d'avant du même projet est retirée de la liste
                conv["unique"] = unique   # (même si la page a été rechargée entre-temps ; l'historique reste dans le Journal)
                convs = [c for c in convs if c.get("unique") != unique]
            convs.insert(0, conv)
        conv["date"] = int(time.time())
        if contexte:
            conv["contexte"] = contexte
        conv["messages"] += [{"role": "user", "texte": question},
                             {"role": "assistant", "texte": reponse, "outils": outils}]
        convs.sort(key=lambda c: -c.get("date", 0))
        ecrire_conversations(convs)


QUOTA = os.path.join(DOSSIER, "quota.json")
QUOTA_CONV = os.path.join(DOSSIER, "journal", "quota-conversations.json")


def noter_quota(info):
    """Limites d'utilisation (5 h et semaine), envoyées par Claude Code à chaque réponse (rate_limit_event)."""
    fen = info.get("unifiedWindows") or {}
    donnees = {"maj": int(time.time()), "statut": info.get("status")}
    for cle, nom in (("five_hour", "cinq_heures"), ("seven_day", "semaine")):
        w = fen.get(cle)
        if isinstance(w, dict) and isinstance(w.get("utilization"), (int, float)):
            donnees[nom] = {"pourcent": round(w["utilization"] * 100, 4), "remise": w.get("resetsAt"), "statut": w.get("status")}
    if "cinq_heures" in donnees or "semaine" in donnees:
        with open(QUOTA + ".tmp", "w") as f:
            json.dump(donnees, f)
        os.replace(QUOTA + ".tmp", QUOTA)
    return donnees


def lire_quota():
    try:
        with open(QUOTA) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def claude_connecte():
    return os.path.exists(os.path.expanduser("~/.claude/.credentials.json"))


# ---------- claude.ai (mode Chat) ----------
X = dict(os.environ, DISPLAY=":0")
claude_fen = {"id": ""}
# Liens de la colonne de gauche de claude.ai (mode Chat, écran 1366x768)
LIENS_WEB = {"projets": (67, 133), "artefacts": (75, 167), "taches": (100, 201), "design": (67, 235)}


def xdo(*args):
    return subprocess.run(["xdotool", *args], env=X, capture_output=True, text=True)


meteo_cache = {"t": 0, "d": None}


def meteo():
    """Météo du coin (wttr.in devine la ville tout seul), gardée 30 min pour ne pas la redemander sans arrêt."""
    if meteo_cache["d"] and time.time() - meteo_cache["t"] < 1800:
        return meteo_cache["d"]
    try:
        r = subprocess.run(["curl", "-s", "-m", "8", "https://wttr.in/?format=j1&lang=fr"],
                           capture_output=True, text=True, timeout=10)
        j = json.loads(r.stdout)
        c, jour = j["current_condition"][0], j["weather"][0]
        meteo_cache["d"] = {"ville": j["nearest_area"][0]["areaName"][0]["value"], "temp": int(c["temp_C"]),
                            "ciel": (c.get("lang_fr") or c["weatherDesc"])[0]["value"], "code": int(c["weatherCode"]),
                            "max": int(jour["maxtempC"]), "min": int(jour["mintempC"])}
        meteo_cache["t"] = time.time()
    except Exception:
        pass
    return meteo_cache["d"] or {}


def claude_web(destination=""):
    """Passe sur claude.ai tout de suite : la fenêtre déjà ouverte est simplement ramenée devant
    (son numéro est gardé en mémoire), sans relancer de script. Sinon on l'ouvre."""
    fen = claude_fen["id"]
    open("/tmp/claude-chat-vite", "w").close()   # l'en-tête de claude-bascule.py se pose avant même que Chrome passe devant
    if not fen or xdo("windowactivate", fen).returncode != 0:
        fen = ""
        for w in xdo("search", "--classname", r"^claude\.ai__recents$").stdout.split():
            if xdo("getwindowname", w).stdout.strip() and xdo("windowactivate", w).returncode == 0:
                fen = w
                break
        claude_fen["id"] = fen
        if not fen:
            subprocess.Popen([os.path.join(DOSSIER, "claude-web.sh")], env=X, start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
    g = re.fullmatch(r"geo:(max|(\d+),(\d+),(\d+),(\d+))", destination)
    if g:
        # Même place et même taille que la fenêtre Code qu'on quitte : rien ne bouge en passant de l'une à l'autre
        if g.group(1) == "max":
            subprocess.run(["wmctrl", "-i", "-r", fen, "-b", "add,maximized_vert,maximized_horz"], env=X)
        else:
            subprocess.run(["wmctrl", "-i", "-r", fen, "-b", "remove,maximized_vert,maximized_horz"], env=X)
            subprocess.run(["wmctrl", "-i", "-r", fen, "-e", "0," + ",".join(g.groups()[1:])], env=X)
        return
    if destination in LIENS_WEB:
        # D'abord le mode Chat du site (bouton bulle), puis le lien voulu.
        # Positions mesurées dans la page : on ajoute le haut de la fenêtre (sous la barre du haut)
        m = re.search(r"Absolute upper-left Y:\s+(-?\d+)", subprocess.run(["xwininfo", "-id", fen], env=X,
                      capture_output=True, text=True).stdout)
        haut = int(m.group(1)) if m else 0
        time.sleep(0.3)
        xdo("mousemove", "226", str(21 + haut), "click", "1")
        time.sleep(1.2)
        x, y = LIENS_WEB[destination]
        xdo("mousemove", str(x), str(y + haut), "click", "1")


# ---------- Netflix / YouTube : chacun sa fenêtre (profil de l'accueil, donc déjà connecté) ----------
FOND_PRET = threading.Event()     # image de l appli prise (touche-windows.sh) : la page la prépare avant de passer devant
SITES = {"netflix": ("https://www.netflix.com/browse", r"^www\.netflix\.com__browse$"),
         "youtube": ("https://www.youtube.com", r"^www\.youtube\.com$"),
         "word": ("https://word.cloud.microsoft", r"^word\.cloud\.microsoft"),
         "powerpoint": ("https://powerpoint.cloud.microsoft", r"^powerpoint\.cloud\.microsoft")}


def fond_image(cible, donnees):
    """Image choisie par l'utilisateur : recadrée à la taille de l'écran (1366x768).
    Bureau -> fond-bureau.jpg (page) ; verrou -> verrou-fond.png (Tk ne lit que le PNG)."""
    import gi
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf, GLib
    try:
        ch = GdkPixbuf.PixbufLoader()
        ch.write(donnees); ch.close()
        p = ch.get_pixbuf().apply_embedded_orientation()
        W, H = 1366, 768
        e = max(W / p.get_width(), H / p.get_height())
        w, h = max(W, round(p.get_width() * e)), max(H, round(p.get_height() * e))
        q = p.scale_simple(w, h, GdkPixbuf.InterpType.HYPER).new_subpixbuf((w - W) // 2, (h - H) // 2, W, H)
        if cible == "bureau":
            q.savev(os.path.join(DOSSIER, "fond-bureau.jpg"), "jpeg", ["quality"], ["90"])
        else:
            q.savev(os.path.join(DOSSIER, "verrou-fond.png"), "png", [], [])
        return {"ok": True}
    except (GLib.Error, AttributeError, ZeroDivisionError):
        return {"erreur": "Image illisible"}


def fenetres_x():
    """Fenêtres ouvertes (hors accueil et barres) pour la vue « apps ouvertes »."""
    liste = fenetres_liste()
    # Aperçu frais de chaque fenêtre (les réduites gardent leur dernier aperçu)
    if liste:
        try:
            subprocess.run([os.path.join(DOSSIER, "vignettes.py")] + [w["id"] for w in liste], env=X, timeout=4)
        except subprocess.TimeoutExpired:
            pass
    for w in liste:
        w["vignette"] = os.path.exists(f"/tmp/vignettes/{w['id']}-thumb.png")
    return liste


def fenetres_liste():
    """Fenêtres ouvertes (hors accueil et barres), avec l'appli du dock à laquelle elles appartiennent."""
    r = subprocess.run(["wmctrl", "-lx"], env=X, capture_output=True, text=True).stdout
    liste = []
    for l in r.splitlines():
        c = l.split(None, 4)
        if len(c) < 5 or c[1] == "-1" or c[4].startswith("Accueil - Google Chrome") or "Barre du haut" in c[4]:
            continue
        ident = str(int(c[0], 16))
        titre = re.sub(r" [-–] Google Chrome$", "", c[4]).strip() or c[2].split(".")[-1]
        inst, _, cls = c[2].rpartition(".")
        app = next((n for n, (_, motif) in SITES.items() if re.search(motif, inst)), None)
        if not app and titre.endswith(" · téléphone"):
            cls = titre[:-12]
            app = "tel-" + next((a["paquet"] for a in tel._applis["v"] if a["nom"] == cls), "")
        if not app and titre == "Chrome du téléphone":
            app = "chrome"   # Chrome du téléphone (scrcpy, mode ⚡) : même placement que le navigateur du dock
        if not app:
            app = ("claude" if inst.startswith("claude.ai") else "chrome" if cls in ("Navigateur", "Google-chrome", "falkon", "Chromium", "chromium")
                   else "terminal" if cls == "Terminal" else cls.lower() or None)   # autre appli : sa classe (bouton du dock id="app-<classe>")
        liste.append({"id": ident, "titre": titre, "app": app, "classe": cls})
    return liste

def icone_fenetre(ident):
    """Icône d'une fenêtre (_NET_WM_ICON) en PNG, pour les applis qui n'ont pas d'icône dans le dock. Gardée dans /tmp/icones."""
    chemin = f"/tmp/icones/{ident}.png"
    if os.path.exists(chemin):
        return chemin
    sortie = subprocess.run(["xprop", "-id", ident, "-notype", "32c", "_NET_WM_ICON"], env=X, capture_output=True, text=True).stdout
    v = [int(x) for x in re.findall(r"\d+", sortie.partition("=")[2])]
    choix, i = None, 0
    while i + 2 <= len(v):                       # plusieurs tailles à la suite : on garde la plus proche de 64 px
        l, h = v[i], v[i + 1]
        if l <= 0 or h <= 0 or i + 2 + l * h > len(v):
            break
        if choix is None or abs(l - 64) < abs(choix[0] - 64):
            choix = (l, h, i + 2)
        i += 2 + l * h
    if not choix:
        return None
    l, h, debut = choix
    lignes = bytearray()
    for y in range(h):
        lignes.append(0)
        for p in v[debut + y * l: debut + (y + 1) * l]:
            lignes += bytes(((p >> 16) & 255, (p >> 8) & 255, p & 255, (p >> 24) & 255))

    def bloc(t, dn):
        return struct.pack(">I", len(dn)) + t + dn + struct.pack(">I", zlib.crc32(t + dn) & 0xffffffff)
    os.makedirs("/tmp/icones", exist_ok=True)
    with open(chemin, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", l, h, 8, 6, 0, 0, 0))
                + bloc(b"IDAT", zlib.compress(bytes(lignes))) + bloc(b"IEND", b""))
    return chemin


def theme_barres(v):
    """Clair / sombre : les barres Tk (barre-haut.py) lisent leur couleur au démarrage, on les relance si ça change."""
    f = os.path.expanduser("~/.config/accueil-theme")
    try:
        with open(f) as g:
            if g.read().strip() == v:
                return
    except OSError:
        pass
    if v.endswith("-perso"):          # fond perso : couleur moyenne du haut de la photo, pour la barre Tk
        try:
            import gi
            gi.require_version("GdkPixbuf", "2.0")
            from gi.repository import GdkPixbuf
            p = GdkPixbuf.Pixbuf.new_from_file(os.path.join(DOSSIER, "fond-bureau.jpg")).new_subpixbuf(0, 0, 1366, 30).scale_simple(1, 1, GdkPixbuf.InterpType.BILINEAR)
            v += " #%02x%02x%02x" % tuple(p.get_pixels()[:3])
        except Exception:
            pass
    with open(f, "w") as g:
        g.write(v)
    subprocess.run(["pkill", "-f", "^python3 " + os.path.join(DOSSIER, "barre-haut.py")])
    time.sleep(0.3)
    for args in ([], ["--code"]):
        subprocess.Popen(["python3", os.path.join(DOSSIER, "barre-haut.py"), *args], env=X, start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def ouvrir_site(nom):
    url, instance = SITES[nom]
    for w in xdo("search", "--classname", instance).stdout.split():
        if xdo("getwindowname", w).stdout.strip() and xdo("windowactivate", w).returncode == 0:
            return
    # Sans --user-data-dir : la fenêtre s'ouvre dans le Chrome de l'accueil (ses connexions)
    subprocess.Popen(["google-chrome", "--app=" + url], env=X, start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    threading.Thread(target=sans_plein_ecran, args=(instance,), daemon=True).start()


def charger_fichier(chemin):
    """Word / PowerPoint en ligne : quand on clique « Charger », la fenêtre de choix reçoit le fichier toute seule."""
    fin = time.time() + 180
    while time.time() < fin:
        time.sleep(0.5)
        w = xdo("search", "--onlyvisible", "--name", "^(Ouvrir|Open|Charger|Upload)").stdout.split()
        if w:
            time.sleep(0.6)
            xdo("windowactivate", "--sync", w[-1])
            xdo("key", "ctrl+l")
            xdo("type", "--delay", "15", chemin)
            xdo("key", "Return")
            return


def sans_plein_ecran(instance):
    """Le Chrome de l accueil est en mode kiosque : ses fenetres --app s ouvrent en plein ecran, sans barre
    ni boutons. On les remet en fenetre agrandie (barre Openbox avec fermer / reduire / agrandir)."""
    fin = time.time() + 20
    while time.time() < fin:
        time.sleep(0.4)
        for w in xdo("search", "--classname", instance).stdout.split():
            etat = subprocess.run(["xprop", "-id", w, "_NET_WM_STATE"], env=X, capture_output=True, text=True).stdout
            if "FULLSCREEN" in etat:
                subprocess.run(["wmctrl", "-i", "-r", w, "-b", "remove,fullscreen"], env=X)
                subprocess.run(["wmctrl", "-i", "-r", w, "-b", "add,maximized_vert,maximized_horz"], env=X)
                return


def fermer_app(nom):
    """Clic droit sur une appli du dock -> Fermer : ferme poliment (comme la croix) toutes ses fenêtres.
    Netflix, YouTube, Word, PowerPoint : reconnues par leur nom d'instance ; Chrome : classe Navigateur sauf claude.ai ; Terminal : kitty."""
    if nom in SITES:
        garde = lambda inst, cls: re.search(SITES[nom][1], inst)
    elif nom == "chrome":
        garde = lambda inst, cls: (cls == "Navigateur" and not inst.startswith("claude.ai")) or cls in ("falkon", "Chromium", "chromium")   # claude.ai (Chat) : même Chrome, appli à part
    elif nom == "terminal":
        garde = lambda inst, cls: cls == "Terminal"
    else:                                         # autre appli (ajoutée au bout du dock) : reconnue par sa classe
        n = 0
        for w in fenetres_liste():
            if w["app"] == nom:
                subprocess.run(["wmctrl", "-ic", hex(int(w["id"]))], env=X)
                n += 1
        return n
    n = 0
    for l in subprocess.run(["wmctrl", "-lx"], env=X, capture_output=True, text=True).stdout.splitlines():
        c = l.split(None, 4)
        if len(c) < 3 or c[4:] and c[4].startswith("Accueil - Google Chrome"):
            continue
        inst, _, cls = c[2].rpartition(".")
        if garde(inst, cls):
            subprocess.run(["wmctrl", "-ic", c[0]], env=X)
            n += 1
    return n


def revenir():
    """2e appui sur Windows : retour sur l'appli d'où l'on venait (notée par touche-windows.sh)."""
    try:
        with open("/tmp/touche-windows.precedent") as f:
            fen = f.read().strip()
    except OSError:
        return
    if fen.isdigit():
        xdo("windowactivate", fen)


def fenetres_ids():
    return {l.split()[0] for l in subprocess.run(["wmctrl", "-l"], env=X, capture_output=True, text=True).stdout.splitlines() if l.strip()}


def activer_nouvelle(avant):
    """Une appli lancée depuis le dock par-dessus une autre : Openbox (anti vol de focus) pose sa nouvelle
    fenêtre DERRIÈRE celle qu on vient de ramener. On la passe devant dès qu elle apparaît (8 s au plus)."""
    fin = time.time() + 8
    while time.time() < fin:
        time.sleep(0.25)
        for w in fenetres_ids() - avant:
            if "Barre" not in xdo("getwindowname", w).stdout:
                xdo("windowactivate", w)
                return


# ---------- Profils Chrome (profil « navigation ») ----------
PROFILS_NOMS = os.path.join(DOSSIER, "profils-chrome.json")


def noms_profils():
    try:
        with open(PROFILS_NOMS) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def profils_chrome():
    try:
        with open(os.path.expanduser("~/.config/chrome-navigation/Local State")) as f:
            cache = json.load(f).get("profile", {}).get("info_cache", {})
    except (OSError, ValueError):
        cache = {}
    noms = noms_profils()
    dossiers = list(cache) + [d for d in noms if d not in cache]
    return [{"dossier": d, "nom": noms.get(d) or cache.get(d, {}).get("name") or d} for d in dossiers or ["Default"]]


# ---------- Wi-Fi (nmcli ; sudo car le serveur n'a pas les droits réseau de la session) ----------
def nm(*args, temps=15):
    return subprocess.run(["sudo", "-n", "nmcli", *args], capture_output=True, text=True, timeout=temps)


def champs(ligne):
    """Une ligne de « nmcli -t » : champs séparés par « : », les « : » du nom étant écrits « \\: »."""
    return [c.replace("\\:", ":").replace("\\\\", "\\") for c in re.split(r"(?<!\\):", ligne)]


wifi_cache = {"t": 0, "etat": None}
wifi_verrou = threading.Lock()


def wifi_etat(rescan=False):
    """Sans rescan : résultat gardé 20 s et aucune recherche radio. Les barres et la page demandent
    l'état toutes les 30 s chacune ; avec « --rescan auto » le Wi-Fi rescannait sans arrêt, ce qui
    coupe la radio un instant et fait saccader internet."""
    with wifi_verrou:
        if not rescan and wifi_cache["etat"] and time.time() - wifi_cache["t"] < 20:
            return wifi_cache["etat"]
        etat = wifi_lire(rescan)
        wifi_cache.update(t=time.time(), etat=etat)
        return etat


def wifi_oublier():
    wifi_cache["etat"] = None


def wifi_lire(rescan):
    actif = nm("-t", "radio", "wifi").stdout.strip() == "enabled"
    reseaux = {}
    if actif:
        connus = {c[0] for c in map(champs, nm("-t", "-f", "NAME,TYPE", "con", "show").stdout.splitlines())
                  if len(c) > 1 and c[1] == "802-11-wireless"}
        sortie = nm("-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "dev", "wifi", "list",
                    "--rescan", "yes" if rescan else "no", temps=30).stdout
        for c in map(champs, sortie.splitlines()):
            if len(c) < 4 or not c[1]:
                continue
            r = {"ssid": c[1], "signal": int(c[2] or 0), "securise": bool(c[3] and c[3] != "--"),
                 "connecte": c[0] == "*", "connu": c[1] in connus}
            ancien = reseaux.get(r["ssid"])
            if not ancien or r["connecte"] or (r["signal"] > ancien["signal"] and not ancien["connecte"]):
                reseaux[r["ssid"]] = r
    liste = sorted(reseaux.values(), key=lambda r: (not r["connecte"], -r["signal"]))
    return {"actif": actif, "reseaux": liste}


def wifi_connecter(ssid, mdp):
    wifi_oublier()
    if not mdp and ssid in {c[0] for c in map(champs, nm("-t", "-f", "NAME", "con", "show").stdout.splitlines())}:
        r = nm("con", "up", "id", ssid, temps=45)
    else:
        r = nm("dev", "wifi", "connect", ssid, *(["password", mdp] if mdp else []), temps=45)
    if r.returncode == 0:
        return {"ok": True}
    texte = (r.stderr or r.stdout).lower()
    if "secrets" in texte or "password" in texte or "802-1x" in texte or "mot de passe" in texte:
        if mdp:
            nm("con", "delete", "id", ssid)     # mauvais mot de passe : on n'enregistre pas ce réseau
        return {"ok": False, "mdp": True, "erreur": "Mot de passe incorrect" if mdp else "Mot de passe demandé"}
    return {"ok": False, "erreur": "Connexion impossible"}


connexion = {"proc": None}


def lancer_connexion():
    """Lance « claude auth login » : la page de connexion (avec le bouton Google)
    s'ouvre dans le Chrome de navigation ; une fois connecté, retour au bureau."""
    p = connexion["proc"]
    if p and p.poll() is None:
        p.terminate()
    env = dict(os.environ, BROWSER=os.path.join(DOSSIER, "navigateur-chrome.sh"), DISPLAY=":0")
    p = subprocess.Popen([CLAUDE, "auth", "login", "--claudeai"], env=env, cwd=os.path.expanduser("~"),
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    connexion["proc"] = p

    def attendre():
        try:
            p.wait(timeout=900)
        except subprocess.TimeoutExpired:
            p.terminate()
            return
        if connexion["proc"] is p and claude_connecte():
            subprocess.Popen([os.path.join(DOSSIER, "touche-windows.sh"), "bureau"], start_new_session=True,
                             env=dict(os.environ, DISPLAY=":0"),
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    threading.Thread(target=attendre, daemon=True).start()


# ---------- serveur ----------

AUTO_COMPACT = 50_000   # au-delà (tokens relus à chaque étape), la conversation est compactée avant d'être reprise


def compacter(session, corps):
    """Résume la conversation (/compact de Claude Code) : les messages suivants coûtent beaucoup moins de tokens.
    Le résumé est fait par le modèle de la conversation si son cache est encore chaud, sinon par Sonnet 5.5."""
    if not re.fullmatch(r"[0-9a-f-]{36}", session):
        return {"erreur": "conversation invalide"}
    # Même modèle et mêmes réglages que la conversation si elle a servi dans l'heure : son cache (1 h) est encore là,
    # elle est relue à 10 % du prix. Sinon Sonnet 5.5 (rien à relire en cache : le modèle le moins cher pour un bon résumé).
    # (mesuré : compacter une conversation Opus avec Sonnet relisait tout au prix fort, 0 token lu en cache)
    modele, fichier = "claude-sonnet-5-5", os.path.expanduser(f"~/.claude/projects/-home-lenovo/{session}.jsonl")
    try:
        if time.time() - os.path.getmtime(fichier) < 55 * 60:
            with open(fichier, "rb") as f:
                f.seek(max(0, os.path.getsize(fichier) - 400_000))
                trouves = re.findall(rb'"model":"(claude-[a-z0-9.-]+)"', f.read())
            if trouves:
                modele = trouves[-1].decode()
    except OSError:
        pass
    options, env = options_claude(corps)      # surtout pas --disable-slash-commands : /compact ne marcherait plus
    cmd = [CLAUDE, "-p", "/compact", "--resume", session, "--model", modele,
           "--output-format", "stream-json", "--verbose"] + options
    if corps.get("effort") in ("low", "medium", "high", "xhigh", "max"):
        cmd += ["--effort", corps["effort"]]
    try:
        sortie = subprocess.run(cmd, cwd=os.path.expanduser("~"), env=env, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=600).stdout
    except subprocess.TimeoutExpired:
        return ({"erreur": "trop long"})
    avant = apres = None
    for ligne in sortie.splitlines():
        try:
            ev = json.loads(ligne)
        except ValueError:
            continue
        if ev.get("type") == "rate_limit_event" and isinstance(ev.get("rate_limit_info"), dict):
            noter_quota(ev["rate_limit_info"])
        if ev.get("subtype") == "compact_boundary":
            m = ev.get("compact_metadata") or {}
            avant, apres = m.get("pre_tokens"), m.get("post_tokens")
    if not apres:
        return ({"erreur": "le compactage n'a pas eu lieu"})
    k = lambda n: f"{round(n / 1000)} k"
    noter_contexte(session, apres, f"Conversation compactée : {k(avant)} → {k(apres)} tokens")
    return {"ok": True, "avant": avant, "apres": apres}


def options_claude(corps, unique=False):
    """Réglages d'économie communs à l'envoi et au compactage (mêmes réglages = le compactage relit le cache)."""
    args = []
    env = dict(os.environ, PATH=os.path.dirname(CLAUDE) + ":" + os.environ.get("PATH", ""))
    # Outils choisis un par un dans la fenêtre Claude (par défaut 5 au lieu d'une vingtaine : ~6 700 tokens de moins)
    outils = corps.get("outils")
    if isinstance(outils, list):
        choisis = [o for o in outils if isinstance(o, str) and re.fullmatch(r"[A-Za-z]{2,40}", o)]
        msg = str(corps.get("message") or "").lower()
        if msg and set(choisis) == {"Bash", "Read", "Edit", "Write", "WebSearch"}:     # chaque notice d'outil est relue à chaque étape
            if not re.search(r"web|internet|en ligne|site|google|actualit|prix|github|wikip|télécharg|cherche sur|recherche sur", msg):
                choisis.remove("WebSearch")
            if not re.search(r"\bcr[ée]{1,2}[res]*\b|nouve(au|l|lle)|génère|fichier", msg):
                choisis.remove("Write")
        args += ["--tools", ",".join(dict.fromkeys(choisis))]      # liste vide : aucun outil
    elif corps.get("eco") is not False:
        args += ["--tools", "Bash,Read,Edit,Write,WebSearch"]
    if corps.get("libre"):
        env["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] = "1"   # sans la mémoire auto : elle demande d'écrire des fiches dans le Journal
    else:
        env["ACCUEIL_CONNECTE"] = "1"      # verifie.py n'écrit dans l'Assistant IA que pour les conversations connectées
        args += ["--settings", json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash|Read|Edit|Write|WebSearch|WebFetch", "hooks": [
            {"type": "command", "command": 'py "' + os.path.join(DOSSIER, 'guide.py').replace(os.sep, '/') + '" garde', "timeout": 180}]}]}})]
    if corps.get("eco") is not False:
        # Économie maximale : longues sorties de commandes raccourcies avant d'arriver dans la conversation
        # (une commande trop bavarde ne remplit plus la conversation ; Read limité : lire par morceaux les gros fichiers)
        # Tout ce qui entre dans la conversation est relu en cache à chaque étape suivante : sorties plafonnées bas
        env.update(BASH_MAX_OUTPUT_LENGTH="4000", MAX_MCP_OUTPUT_TOKENS="4000", CLAUDE_CODE_FILE_READ_MAX_OUTPUT_TOKENS="6000",
                   # Compactage automatique aussi PENDANT une demande, vers ~AUTO_COMPACT tokens au lieu de ~170 k : le cache relu reste petit
                   CLAUDE_CODE_AUTO_COMPACT_WINDOW=str(AUTO_COMPACT + 30_000),
                   # Sans la « mémoire auto » (~1 100 tokens de consignes par demande) : le journal et le mémo du guide la remplacent
                   CLAUDE_CODE_DISABLE_AUTO_MEMORY="1",
                   # Sans les consignes git (commits, pull requests) : l'accueil n'est pas un dépôt git (mesuré : -519 tokens par étape)
                   CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS="1",
                   # Sans le rappel « l'utilisateur n'a pas eu de nouvelles » : la fenêtre montre déjà chaque étape en direct,
                   # et il faisait écrire des messages d'avancement (tokens de sortie, les plus chers)
                   CLAUDE_CODE_SILENT_TURN_REMINDER="0")
        if unique:
            # Une demande à la fois : la conversation ne sera jamais reprise, donc cache de 5 min au lieu d'1 h.
            # Chaque écriture en cache coûte 1,25× au lieu de 2× (une grosse demande écrit 100 à 160 k tokens).
            env["CLAUDE_CODE_PROMPT_CACHE_TTL"] = "5m"
        # Sans les connecteurs claude.ai (Claude Docs, Exa, Gemini...) : ils se branchent pendant la réponse
        # et ajoutent ~10 500 tokens à chaque étape après le premier outil (mesuré : 18 605 → 8 126)
        args += ["--strict-mcp-config"]
    return args, env

class Accueil(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def repondre(self, code, corps, type_="application/json"):
        donnees = corps if isinstance(corps, bytes) else json.dumps(corps).encode()
        self.send_response(code)
        self.send_header("Content-Type", type_ + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(donnees)

    def envoyer_fichier(self, reel):
        """Envoie un fichier, par morceaux si demandé (Range : avancer dans une vidéo)."""
        taille = os.path.getsize(reel)
        debut, fin = 0, taille - 1
        plage = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if plage and (plage.group(1) or plage.group(2)):
            if plage.group(1):
                debut = int(plage.group(1))
                fin = int(plage.group(2)) if plage.group(2) else fin
            else:
                debut = max(0, taille - int(plage.group(2)))
            fin = min(fin, taille - 1)
            if debut > fin:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{taille}")
                return self.end_headers()
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {debut}-{fin}/{taille}")
        else:
            self.send_response(200)
        ext = os.path.splitext(reel)[1].lower()
        mime = MIME.get(ext, "text/plain; charset=utf-8" if type_fichier(reel) == "texte" else "application/octet-stream")
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(fin - debut + 1))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        with open(reel, "rb") as f:
            f.seek(debut)
            reste = fin - debut + 1
            while reste > 0:
                bloc = f.read(min(1 << 20, reste))
                if not bloc:
                    break
                try:
                    self.wfile.write(bloc)
                except (BrokenPipeError, ConnectionResetError):
                    return
                reste -= len(bloc)

    def do_GET(self):
        if self.path == "/api/sante":
            return self.repondre(200, sante.mesures())
        if self.path == "/api/skills":
            import skills
            return self.repondre(200, skills.liste())
        if self.path.startswith("/api/skills/"):        # catalogue : groupes, GitHub (recherche, dépôt, aperçu)
            import skills
            u = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            try:
                if u.path == "/api/skills/groupes":
                    return self.repondre(200, skills.groupes())
                if u.path == "/api/skills/github":
                    return self.repondre(200, skills.github_chercher(q.get("q", "")))
                if u.path == "/api/skills/explorer":
                    return self.repondre(200, skills.github_explorer(q.get("repo", "")))
                if u.path == "/api/skills/apercu":
                    return self.repondre(200, skills.github_apercu(q.get("repo", ""), q.get("chemin", "")))
            except Exception as e:
                return self.repondre(200, {"erreur": f"GitHub injoignable ({e.__class__.__name__})"})
        if self.path.startswith("/api/applis-tel"):       # applis du téléphone branché en USB
            import applis_tel
            u = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            if not q.get("serie"):
                return self.repondre(200, {"appareils": applis_tel.appareils()})
            return self.repondre(200, applis_tel.liste_rapide(q["serie"], q.get("systeme") == "1"))
        if self.path.startswith("/api/github"):           # compte GitHub connecté ?
            import github
            return self.repondre(200, github.etat("vite=1" in self.path))
        if self.path.startswith("/api/connecteurs"):     # connecteurs (serveurs MCP) de Claude Code
            import connecteurs
            return self.repondre(200, connecteurs.liste("maj=1" in self.path))
        if self.path.startswith("/api/equipe/ref?"):     # image de référence de l'outil Blender (seulement dans son dossier)
            bases = [os.path.realpath(os.path.expandvars(rf"%LOCALAPPDATA%\AssistantIA\{d}")) for d in ("blender", "exemples")]
            f = os.path.realpath(parse_qs(urlparse(self.path).query).get("c", [""])[0])
            if not any(f.startswith(b + os.sep) for b in bases) or not os.path.isfile(f):
                return self.repondre(404, {"erreur": "introuvable"})
            with open(f, "rb") as g:
                return self.repondre(200, g.read(), MIME.get(os.path.splitext(f)[1].lower(), "image/png"))
        if self.path.startswith("/api/equipe/apercu"):   # aperçu de Blender (caché) pour la petite fenêtre de l'équipe
            f = os.path.join(os.environ.get("TEMP", DOSSIER), "assistant-ia-blender.png")
            if not os.path.exists(f):
                return self.repondre(404, {"erreur": "pas d'aperçu"})
            with open(f, "rb") as g:
                return self.repondre(200, g.read(), "image/png")
        if self.path == "/api/equipe":                   # équipe d'IA locales (equipe.py)
            import equipe
            return self.repondre(200, equipe.etat())
        if self.path == "/api/ssh":
            return self.repondre(200, {"actif": ssh_actif()})
        if self.path.startswith("/api/boutique/chercher"):
            q = parse_qs(urlparse(self.path).query).get("q", [""])[0]
            return self.repondre(200, boutique.chercher(q))
        if self.path == "/api/boutique/etats":
            return self.repondre(200, boutique.etats)
        if self.path.startswith("/api/boutique/") and "?" in self.path:
            quoi, args = self.path[14:].split("?", 1)
            v = (list(parse_qs(args).values()) or [[""]])[0][0]
            if quoi == "fiche":
                return self.repondre(200, boutique.fiche(v) or {"erreur": "Appli introuvable."})
            if quoi == "github":
                return self.repondre(200, boutique.gh_chercher(v))
            if quoi == "lien":
                return self.repondre(200, boutique.lien(v))
            if quoi == "rayon":
                return self.repondre(200, boutique.rayon(v))
        if self.path == "/api/boutique/decouvrir":
            return self.repondre(200, boutique.decouvrir())
        if self.path == "/api/disques":
            return self.repondre(200, amovibles.disques())
        if self.path == "/api/tel/applis":
            return self.repondre(200, tel.applis())
        if self.path == "/api/tel":
            return self.repondre(200, tel.etat_complet())
        if self.path.startswith("/api/galerie"):
            q = parse_qs(urlparse(self.path).query)
            return self.repondre(200, {"sources": [{"id": s["id"], "nom": s["nom"]} for s in amovibles.sources_galerie()],
                                       "photos": amovibles.galerie(q.get("src", ["tout"])[0])})
        if self.path.startswith("/miniature?"):
            c = parse_qs(urlparse(self.path).query).get("c", [""])[0]
            reel = fs_reel(c)
            f = reel and amovibles.miniature(reel)
            if f:
                with open(f, "rb") as g:
                    return self.repondre(200, g.read(), "image/jpeg")
            return self.repondre(404, {"erreur": "pas de miniature"})
        if self.path == "/api/placements":
            return self.repondre(200, amovibles.placements())
        if self.path == "/api/launchpad":
            return self.repondre(200, amovibles.applis_pc(boutique.trouver_icone))
        if self.path.startswith("/icone-pc?v="):
            c = amovibles.chemin_desktop(unquote(self.path.partition("=")[2]))
            f = c and boutique.trouver_icone(amovibles.lire_desktop(c).get("Icon", ""), "")
            if f and os.path.exists(f):
                with open(f, "rb") as g:
                    return self.repondre(200, g.read(), "image/svg+xml" if f.endswith(".svg") else "image/png")
            return self.repondre(404, {"erreur": "pas d icone"})
        if self.path == "/api/reparations":
            try:
                with open(os.path.join(DOSSIER, "reparations.log"), encoding="utf-8") as f:
                    return self.repondre(200, {"lignes": f.read().splitlines()[-30:]})
            except OSError:
                return self.repondre(200, {"lignes": []})
        if self.path == "/api/boutique/mes-applis":
            return self.repondre(200, boutique.mes_applis())
        if self.path == "/api/apps-installees":
            return self.repondre(200, [{k: a.get(k) for k in ("id", "pkg", "nom", "classe", "dock", "repo")} for a in boutique.lire_installees()])
        if self.path.startswith("/icone-catalogue?v="):
            f = boutique.chemin_icone_catalogue(unquote(self.path.partition("=")[2]))
            if f:
                with open(f, "rb") as g:
                    return self.repondre(200, g.read(), "image/png")
            return self.repondre(404, {"erreur": "pas d icone"})
        if self.path.startswith("/icone-app?v="):        # icône d'une appli installée (seulement celles de apps-installees.json)
            ident = unquote(self.path.partition("=")[2])
            f = next((a.get("icone") for a in boutique.lire_installees() if a["id"] == ident), None)
            if f and os.path.exists(f):
                with open(f, "rb") as g:
                    return self.repondre(200, g.read(), "image/svg+xml" if f.endswith(".svg") else "image/png")
            return self.repondre(404, {"erreur": "pas d icone"})
        if self.path == "/api/fond-attente":           # attente longue de la page (pas de sondage)
            pret = FOND_PRET.wait(25)
            FOND_PRET.clear()
            return self.repondre(200, {"pret": pret})
        url = urlparse(self.path)
        if url.path == "/api/chrome/profils":
            return self.repondre(200, profils_chrome())
        if url.path == "/api/meteo":
            return self.repondre(200, meteo())
        if url.path == "/api/direct":        # vue « En direct » du Journal
            return self.repondre(200, direct_api(parse_qs(url.query)))
        if url.path == "/api/journal":
            import journal
            q = parse_qs(url.query)
            t = (q.get("type") or [""])[0]
            fiches = [dict(f) for f in journal.chercher((q.get("q") or [""])[0][:200], t if t in journal.TYPES else None, avec_images=True)]
            for f in fiches:
                f["ou"] = [f"{r['f']}:{r['ligne']}" if r["ligne"] else f"{r['f']} (repère introuvable)" for r in journal.localiser(f)]
            return self.repondre(200, fiches)
        if url.path == "/api/comptes":
            import comptes
            return self.repondre(200, {"comptes": comptes.liste(), "occupe": bool(en_cours)})
        if url.path == "/api/comptes/infos":
            import comptes
            return self.repondre(200, comptes.infos((parse_qs(url.query).get("v") or [""])[0]))
        if url.path == "/api/tokens":       # vue « Tokens » du Journal (tokens.py lit les transcriptions de Claude Code)
            try:
                import tokens
                c = getattr(tokens, "_cache", None)        # gardé 30 s : la vue s'ouvre tout de suite (calcul ~0,2 s)
                if not c or time.time() - c[0] > 30 or "maj=1" in (url.query or ""):
                    tokens._cache = c = (time.time(), tokens.calculer())
                return self.repondre(200, c[1])
            except Exception as e:
                return self.repondre(500, {"erreur": str(e)})
        if url.path == "/api/projets":
            tout = guide.journal.charger()
            fiches = {f["id"]: {"id": f["id"], "titre": f.get("titre"), "type": f.get("type"), "fichiers": f.get("fichiers", []), "mots": f.get("mots", [])} for f in tout}
            p = guide.charger()
            for x in p:      # toutes les fiches du projet, rangées par sous-projet (vue Sommaire du Journal)
                x["fiches"] = [{**fiches[f["id"]], "sous": f.get("sous", ""), "date": f.get("date", ""), "texte": f.get("texte", ""),
                                "code": bool(f.get("code")), "image": f.get("image"), "origine": f.get("origine")} for f in tout if f.get("projet", "accueil") == x["id"]]
            import tokens
            du = tokens.durees()
            for x in p:
                x["duree"] = sum(du.get(c["id"], 0) for c in x["conv"])
                for c in x["conv"]:
                    c["fiches"] = [fiches[i] for i in c.get("fiches", []) if i in fiches]
                    if c.get("en_cours"):     # demande en cours : rangée tout de suite dans son sous-projet probable
                        x["fiches"].append({"id": "en-" + c["id"], "titre": c["titre"], "type": "encours", "sous": c.get("sous", ""),
                                            "date": time.strftime("%Y-%m-%d %H:%M"), "texte": "En cours : " + ", ".join(c["fichiers"]),
                                            "fichiers": c["fichiers"], "mots": []})
            lies = {i for x in p for c in x["conv"] for i in [f["id"] for f in c["fiches"]]}
            acc = next(x for x in p if x["id"] == "accueil")
            acc["libres"] = [f for i, f in fiches.items() if i not in lies]      # fiches d'avant les projets
            return self.repondre(200, p)
        if url.path == "/api/journal/code":
            import journal
            i = (parse_qs(url.query).get("id") or [""])[0]
            f = next((x for x in journal.charger() if str(x.get("id")) == i), None)
            return self.repondre(200, journal.localiser(f, True) if f else [])
        if url.path == "/api/journal/image":
            # seulement les images listées dans le journal, dans le dossier de l'accueil
            import journal
            f = (parse_qs(url.query).get("f") or [""])[0]
            if f in {x.get("image") for x in journal.charger()}:
                reel = os.path.realpath(os.path.join(DOSSIER, f))
                if reel.startswith(DOSSIER + os.sep) and os.path.isfile(reel):
                    return self.envoyer_fichier(reel)
            return self.repondre(404, {"erreur": "introuvable"})
        if url.path == "/api/wifi":
            return self.repondre(200, wifi_etat("scan=1" in url.query))
        if url.path == "/api/precedent":
            # L'appli d'où l'on vient (notée par touche-windows.sh) est-elle claude.ai ?
            try:
                with open("/tmp/touche-windows.precedent") as f:
                    fen = f.read().strip()
            except OSError:
                fen = ""
            classe = subprocess.run(["xprop", "-id", fen, "WM_CLASS"], env=X, capture_output=True,
                                    text=True).stdout if fen.isdigit() else ""
            return self.repondre(200, {"claude": '"claude.ai__recents"' in classe})
        if url.path == "/api/colonne":
            # Largeur de la colonne de gauche de claude.ai, mesurée par claude-bascule.py
            try:
                with open("/tmp/claude-colonne") as f:
                    largeur = int(f.read().strip())
            except (OSError, ValueError):
                largeur = 0
            try:
                with open("/tmp/claude-fenetre") as f:      # place de claude.ai (claude-bascule.py)
                    m, x, y, l, h = map(int, f.read().split())
                fenetre = {"max": bool(m), "x": x, "y": y, "l": l, "h": h}
            except (OSError, ValueError):
                fenetre = None
            return self.repondre(200, {"largeur": largeur if 200 <= largeur <= 500 else 0, "fenetre": fenetre})
        if url.path.startswith("/api/fs/") or url.path == "/fs/fichier":
            # Fichiers du PC : seulement pour la page d'accueil (pas pour Netflix, YouTube...)
            if self.headers.get("Sec-Fetch-Site", "same-origin") not in ("same-origin", "none"):
                return self.repondre(403, {"erreur": "refusé"})
            q = parse_qs(url.query)
            if url.path == "/api/fs/liste":
                return self.repondre(200, fs_liste(q.get("chemin", [""])[0], q.get("caches", ["0"])[0] == "1"))
            if url.path == "/fs/fichier":
                reel = fs_reel(q.get("chemin", [""])[0])
                if not reel or not os.path.isfile(reel):
                    return self.repondre(404, {"erreur": "introuvable"})
                try:
                    return self.envoyer_fichier(reel)
                except OSError:
                    return self.repondre(502, {"erreur": "lecture impossible"})
            return self.repondre(404, {"erreur": "introuvable"})
        if url.path in SCRIPTS:
            with open(os.path.join(DOSSIER, url.path[1:]), "rb") as f:
                return self.repondre(200, f.read(), SCRIPTS[url.path])
        if url.path == "/api/fichiers":
            return self.repondre(200, lister(parse_qs(url.query).get("chemin", [""])[0]))
        if url.path == "/fichier":
            reel = chemin_sur(parse_qs(url.query).get("chemin", [""])[0])
            if not reel or not os.path.isfile(reel):
                return self.repondre(404, {"erreur": "introuvable"})
            try:
                return self.envoyer_fichier(reel)
            except OSError:
                return self.repondre(502, {"erreur": "lecture impossible"})
        if self.path in ("/", "/index.html"):
            with open(INDEX, "rb") as f:
                return self.repondre(200, f.read(), "text/html")
        if self.path == "/api/apps-ouvertes":          # point sous les applis du dock (léger : sans aperçus)
            liste = fenetres_liste()
            return self.repondre(200, {"apps": sorted({w["app"] for w in liste if w["app"]}), "fenetres": liste})
        if self.path.startswith("/icone-tel?v="):
            f = tel.icone(unquote(self.path.partition("=")[2]))
            if f:
                with open(f, "rb") as g:
                    return self.repondre(200, g.read(), "image/png")
            return self.repondre(404, {"erreur": "pas d icone"})
        if self.path.startswith("/icone?id="):
            ident = self.path.partition("=")[2]
            f = ident.isdigit() and icone_fenetre(ident)
            if f:
                with open(f, "rb") as g:
                    return self.repondre(200, g.read(), "image/png")
            return self.repondre(404, {"erreur": "pas d icone"})
        if self.path == "/api/fenetres":
            return self.repondre(200, fenetres_x())
        if self.path.startswith("/vignette?id="):
            ident = re.match(r"/vignette\?id=(\d+)", self.path)
            f = ident and f"/tmp/vignettes/{ident.group(1)}-thumb.png"
            if f and os.path.exists(f):
                with open(f, "rb") as g:
                    return self.repondre(200, g.read(), "image/png")
            return self.repondre(404, {"erreur": "pas de vignette"})
        if self.path.split("?")[0] == "/fond-bureau.jpg" and os.path.exists(os.path.join(DOSSIER, "fond-bureau.jpg")):
            with open(os.path.join(DOSSIER, "fond-bureau.jpg"), "rb") as f:
                return self.repondre(200, f.read(), "image/jpeg")
        if self.path.split("?")[0] == "/fond-appli.jpg" and os.path.exists("/tmp/fond-appli.jpg"):
            with open("/tmp/fond-appli.jpg", "rb") as f:     # image de l'appli, derrière le dock (touche-windows.sh)
                return self.repondre(200, f.read(), "image/jpeg")
        if self.path in IMAGES:
            with open(os.path.join(DOSSIER, self.path[1:]), "rb") as f:
                return self.repondre(200, f.read(), IMAGES[self.path])
        if self.path == "/api/bt":
            return self.repondre(200, bt_etat())
        if self.path == "/api/sorties":
            return self.repondre(200, sorties_son())
        if self.path == "/api/batterie":
            h = lire_json(HISTO) or {}
            return self.repondre(200, {"niveau": h.get("niveau", []), "ecran": h.get("ecran", {}), "sante": sante_batterie(),
                                       "cycles": lire(BAT + "/cycle_count")})
        if self.path == "/api/etat":
            bat = "/sys/class/power_supply/BAT1"
            batterie = {"niveau": int(lire(bat + "/capacity", "0") or 0), "etat": lire(bat + "/status")} \
                if os.path.exists(bat) else None
            return self.repondre(200, {"volume": volume(), "nuit": appliquer_nuit(), "batterie": batterie,
                                       "eco": os.path.exists(ECO), "tablette": lire_json("/tmp/accueil-tablette"),
                                       "clavier_tactile": lire_reglages().get("clavier_tactile") is not False,
                                       "clavier": clavier_ecran_ouvert()})
        if self.path == "/api/version":
            dates = [os.path.getmtime(INDEX)] + [os.path.getmtime(os.path.join(DOSSIER, s[1:])) for s in SCRIPTS
                                                  if os.path.exists(os.path.join(DOSSIER, s[1:]))]
            return self.repondre(200, {"version": f"{int(max(dates))}-{DEMARRAGE}",
                                       "attente": os.path.exists("/tmp/accueil-relance-attente")})
        if self.path == "/api/reprise":
            # Après une relance faite par Claude : la page rouvre Claude Code (une seule fois)
            try:
                os.remove("/tmp/accueil-reprise")
                return self.repondre(200, {"claude": True})
            except OSError:
                return self.repondre(200, {"claude": False})
        if self.path == "/api/reglages":
            return self.repondre(200, lire_reglages())
        if self.path == "/api/systeme":
            return self.repondre(200, systeme())
        if self.path == "/api/materiel":
            return self.repondre(200, materiel())
        if self.path == "/api/pi":
            return self.repondre(200, etat_pi())
        if self.path == "/api/verrou":
            return self.repondre(200, {"schema": motif.existe(), "verrouille": os.path.exists("/tmp/accueil-verrou")})
        if self.path == "/api/claude/compte":
            return self.repondre(200, compte_claude())
        if self.path == "/api/claude/quota":
            return self.repondre(200, lire_quota())
        if self.path == "/api/claude/conversations":
            convs = lire_conversations()
            return self.repondre(200, {"connecte": claude_connecte(), "conversations":
                                       [{"id": c["id"], "titre": c["titre"], "date": c.get("date", 0)} for c in convs]})
        if url.path == "/api/claude/conversation":
            cid = parse_qs(url.query).get("id", [""])[0]
            conv = next((c for c in lire_conversations() if c["id"] == cid), None)
            if conv and not conv.get("contexte") and re.fullmatch(r"[0-9a-f-]{36}", cid):
                conv["contexte"] = contexte_session(cid)
            return self.repondre(200 if conv else 404, conv or {"erreur": "introuvable"})
        self.repondre(404, {"erreur": "introuvable"})

    def claude_envoyer(self):
        """Lance claude -p et renvoie son flux (une ligne JSON par événement)."""
        try:
            corps = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0) or b"{}")
        except ValueError:
            return self.repondre(400, {"erreur": "requête invalide"})
        message = str(corps.get("message", "")).strip()
        session = str(corps.get("session") or "")
        libres = lire_libres()
        if session in libres:      # non connectée une fois = toujours non connectée, même si la page a oublié (autre navigateur...)
            corps["libre"] = True
        mode = corps.get("mode") if corps.get("mode") in MODES else "auto"
        modele = corps.get("modele") if corps.get("modele") in MODELES else ""
        effort = corps.get("effort") if corps.get("effort") in ("low", "medium", "high", "xhigh", "max") else ""
        if message.startswith("QUESTION:"):
            modele, effort = "claude-sonnet-5-5", "low"
        rid = str(corps.get("requete", ""))[:40]
        if not message:
            return self.repondre(400, {"erreur": "message vide"})
        if session and not re.fullmatch(r"[0-9a-f-]{36}", session):
            return self.repondre(400, {"erreur": "conversation invalide"})
        cmd = [CLAUDE, "-p", "", "--output-format", "stream-json", "--verbose",
               "--include-partial-messages", "--permission-mode", mode]
        compacte = None
        if session:
            cmd += ["--resume", session]
            taille = next((c.get("contexte") for c in lire_conversations() if c["id"] == session), None) or contexte_session(session) or 0
            if taille > AUTO_COMPACT and not message.startswith("/"):   # compactage automatique : chaque étape relira le résumé
                compacte = compacter(session, corps)
        if modele:
            cmd += ["--model", modele]
        if effort:
            cmd += ["--effort", effort]
        # consigne fixe (identique à chaque demande : reste dans le cache) : l'utilisateur ne lit que le français
        cmd += ["--append-system-prompt", "Réponds toujours en français, avec des mots simples."]
        libre = corps.get("libre") is True
        projet = str(corps.get("projet") or "")[:40]
        avant = max([f.get("id", 0) for f in guide.journal.charger()] or [0]) if guide and guide.journal else 0
        envoi = message
        if guide and not libre:
            try:   # mémo du projet (+ fil et fiches proches en mode « une demande à la fois »), préparé ici, sans tokens.
                # Mis en tête du message et PAS dans --append-system-prompt : les consignes système restent identiques
                # d'une demande à l'autre, donc lues dans le cache de Claude (mesuré : 4 538 → 1 441 tokens recalculés)
                m = guide.memo(message, projet, session, bool(corps.get("unique")) and not session)
                if m and not message.startswith("/"):        # une commande « /… » doit rester au début
                    envoi = f"<guide>\n{m}\n</guide>\n\n{message}"
            except Exception:
                pass
        cmd[2] = envoi
        if corps.get("competences") is False:
            cmd += ["--disable-slash-commands"]     # sans la liste des compétences (pdf, Word...) : ~6 700 tokens de moins
        options, env = options_claude(corps, unique=bool(corps.get("unique")) and not session)
        env["ACCUEIL_PROJET"] = projet      # guide.py garde : interrupteur SSH du projet
        try:
            import skills
            if skills.actifs():             # skills activés dans l'Assistant IA : Claude doit pouvoir s'en servir
                if "--disable-slash-commands" in cmd:
                    cmd.remove("--disable-slash-commands")
                if "--tools" in options:
                    i = options.index("--tools") + 1
                    if "Skill" not in options[i].split(","):
                        options[i] = ",".join(x for x in options[i].split(",") + ["Skill"] if x)
        except Exception:
            pass
        if rid:
            env = dict(env, ACCUEIL_TACHE=rid)   # verifie.py note à quelle demande appartient chaque vérification
        cmd += options
        proc = subprocess.Popen(cmd, cwd=os.path.expanduser("~"), env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        en_cours[rid] = proc
        tache = direct_debut(rid, message, projet, not libre)
        if compacte and compacte.get("ok"):
            direct_ev(tache, {"type": "texte_brut", "texte": f"Conversation compactée automatiquement : {round(compacte['avant'] / 1000)} k → {round(compacte['apres'] / 1000)} k tokens relus par étape."})
        def suivre(fichier=None):    # diagramme du projet rempli en direct, à côté : le flux n'attend jamais
            if guide and not libre:
                threading.Thread(target=lambda: guide.en_direct(tache["id"], projet, message, fichier), daemon=True).start()
        suivre()
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        nouvelle_session, reponse, outils, textes, contexte = session, "", [], [], None
        par_id, page = {}, True
        try:
            for ligne in proc.stdout:
                ligne = ligne.strip()
                if not ligne:
                    continue
                try:
                    ev = json.loads(ligne)
                except ValueError:
                    ev = {"type": "texte_brut", "texte": ligne}
                    ligne = json.dumps(ev, ensure_ascii=False)
                if ev.get("session_id"):
                    nouvelle_session = ev["session_id"]
                    if not tache.get("session") and not libre:
                        tache["session"] = nouvelle_session
                        with verrou_direct, open(FICHIER_DIRECT, "w") as f:
                            json.dump(direct, f, ensure_ascii=False)
                    if libre and nouvelle_session not in libres:
                        libres.add(nouvelle_session)
                        ecrire_libres(libres)
                if ev.get("type") == "rate_limit_event" and isinstance(ev.get("rate_limit_info"), dict):
                    noter_quota(ev["rate_limit_info"])
                if ev.get("type") == "assistant":
                    contexte = taille_contexte(ev.get("message", {}).get("usage")) or contexte
                    for b in ev.get("message", {}).get("content", []):
                        if b.get("type") == "tool_use":
                            o = {"nom": b.get("name"), "entree": b.get("input", {})}
                            outils.append(o)
                            par_id[b.get("id")] = o
                        elif b.get("type") == "text" and b.get("text"):
                            textes.append(b["text"])
                if ev.get("type") == "user":
                    for b in (ev.get("message", {}).get("content") or []):
                        if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id") in par_id:
                            c = b.get("content")
                            if isinstance(c, list):
                                c = "\n".join(x.get("text", "") for x in c if isinstance(x, dict))
                            par_id[b["tool_use_id"]].update(resultat=str(c or "")[:3000], erreur=bool(b.get("is_error")))
                if ev.get("type") == "system" and ev.get("subtype") == "compact_boundary":
                    contexte = (ev.get("compact_metadata") or {}).get("post_tokens") or contexte
                if ev.get("type") == "result":
                    reponse = ev.get("result") or ""
                try:
                    direct_ev(tache, ev)
                except Exception:
                    pass
                if ev.get("type") == "assistant":
                    for b in (ev.get("message") or {}).get("content") or []:
                        if b.get("type") == "tool_use" and b.get("name") in ("Edit", "Write", "NotebookEdit"):
                            suivre((b.get("input") or {}).get("file_path"))
                try:
                    if page:
                        self.wfile.write((ligne + "\n").encode())
                        self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):
                    page = False
        finally:
            proc.wait()
            en_cours.pop(rid, None)
        reponse = reponse or "\n\n".join(textes)
        direct_fin(tache, reponse, nouvelle_session)
        try:
            if guide and not libre:
                guide.fin_direct(tache["id"])
        except Exception:
            pass
        if nouvelle_session and (reponse or outils):
            enregistrer_echange(nouvelle_session, message, message, reponse, outils, contexte,
                                (projet or "libre") if corps.get("unique") and not session else None)
            if guide and not libre:
                try:      # l'échange va dans son projet ; les fiches ajoutées pendant la réponse y sont reliées
                    nouvelles = [f["id"] for f in guide.journal.charger() if f.get("id", 0) > avant] if guide.journal else []
                    guide.noter(nouvelle_session, projet, message, reponse, outils, nouvelles)
                except Exception:
                    pass

    def claude_compacter(self):
        try:
            corps = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0) or b"{}")
        except ValueError:
            return self.repondre(400, {"erreur": "requête invalide"})
        r = compacter(str(corps.get("session") or ""), corps)
        return self.repondre(400 if r.get("erreur") == "conversation invalide" else 200, r)

    def claude_fichier(self, nom):
        """Reçoit un fichier joint (corps brut) et renvoie l'endroit où il est rangé."""
        from urllib.parse import unquote
        taille = int(self.headers.get("Content-Length", 0) or 0)
        if not 0 < taille <= TAILLE_MAX_ENVOI:
            return self.repondre(413, {"erreur": "fichier vide ou trop gros (200 Mo max)"})
        nom = re.sub(r"[^\w.\- ()]+", "_", os.path.basename(unquote(nom)))[:120].strip(". ") or "fichier"
        os.makedirs(ENVOIS, exist_ok=True)
        chemin = os.path.join(ENVOIS, time.strftime("%Y%m%d-%H%M%S-") + str(time.time_ns())[-6:] + "-" + nom)
        with open(chemin, "wb") as f:
            reste = taille
            while reste > 0:
                bloc = self.rfile.read(min(1 << 20, reste))
                if not bloc:
                    break
                f.write(bloc)
                reste -= len(bloc)
        return self.repondre(200, {"chemin": chemin, "nom": nom, "taille": taille - reste})

    def do_POST(self):
        # Refuse les requêtes venant d'un autre site (Netflix, YouTube...)
        origine = self.headers.get("Origin", "")
        if origine and origine != ORIGINE:
            return self.repondre(403, {"erreur": "refusé"})
        chemin, _, valeur = self.path.partition("?v=")
        if chemin == "/api/fenetre" and valeur.isdigit():
            xdo("windowactivate", valeur)
            return self.repondre(200, {"ok": True})
        if chemin == "/api/tel":
            return self.repondre(200, tel.action(unquote(valeur)))
        if chemin == "/api/fermer-app":
            return self.repondre(200, {"fermees": fermer_app(valeur)})
        if chemin == "/api/fond/image" and valeur in ("bureau", "verrou"):
            return self.repondre(200, fond_image(valeur, self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 40_000_000))))
        if chemin == "/api/fond/defaut" and valeur == "verrou":
            shutil.copy(os.path.join(DOSSIER, "verrou-defaut.png"), os.path.join(DOSSIER, "verrou-fond.png"))
            return self.repondre(200, {"ok": True})
        if chemin.startswith("/api/claude/") or chemin == "/api/projets":
            # Claude peut agir sur le Lenovo : l'origine doit être l'accueil, obligatoirement
            if origine != ORIGINE:
                return self.repondre(403, {"erreur": "refusé"})
            if chemin == "/api/claude/envoyer":
                return self.claude_envoyer()
            if chemin == "/api/claude/analyse":
                subprocess.run(["scrot", "-o", "/tmp/assistant-ia.png"], env=dict(os.environ, DISPLAY=":0"), capture_output=True, timeout=10)
                return self.repondre(200, {"design": guide.web("Lis l'image /tmp/assistant-ia.png (capture de l'app Assistant IA) et liste ses défauts (bugs visibles, mise en page cassée ou mal rangée). Cherche sur internet des modèles d'apps récentes (Dribbble, Mobbin, Apple HIG Liquid Glass) et invente un nouveau design précis : couleurs hex, police Google Fonts, tailles, espacements, rayons, composants.")})
            if chemin == "/api/claude/compacter":
                return self.claude_compacter()
            if chemin == "/api/claude/arreter":
                proc = en_cours.get(valeur)
                if proc:
                    proc.terminate()
                return self.repondre(200, {"ok": True})
            if chemin == "/api/claude/connexion":
                lancer_connexion()
                return self.repondre(200, {"ok": True})
            if chemin == "/api/claude/supprimer":
                with verrou_conv:
                    ecrire_conversations([c for c in lire_conversations() if c["id"] != valeur])
                return self.repondre(200, {"ok": True})
            if chemin == "/api/projets":
                try:
                    corps = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0) or b"{}")
                except ValueError:
                    corps = {}
                return self.repondre(200, guide.action(corps if isinstance(corps, dict) else {}))
            if chemin == "/api/claude/fichier":
                return self.claude_fichier(valeur)
        if chemin == "/api/fs/action":
            if origine != ORIGINE:
                return self.repondre(403, {"erreur": "refusé"})
            try:
                corps = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0) or b"{}")
                return self.repondre(200, fs_action(corps if isinstance(corps, dict) else {}))
            except ValueError:
                return self.repondre(400, {"erreur": "requête invalide"})
            except OSError as e:
                return self.repondre(200, {"erreur": "Opération impossible : " + (e.strerror or str(e))})
        if chemin == "/api/reglages":
            if origine != ORIGINE:
                return self.repondre(403, {"erreur": "refusé"})
            try:
                corps = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0) or b"{}")
            except ValueError:
                return self.repondre(400, {"erreur": "requête invalide"})
            return self.repondre(200, changer_reglages(corps if isinstance(corps, dict) else {}))
        if chemin == "/api/wifi" and valeur in ("on", "off"):
            nm("radio", "wifi", valeur)
            wifi_oublier()
            return self.repondre(200, {"ok": True})
        if chemin == "/api/wifi/connecter":
            try:
                corps = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0) or 0)) or b"{}")
            except ValueError:
                return self.repondre(400, {"erreur": "requête invalide"})
            ssid = str(corps.get("ssid", ""))[:64]
            if not ssid:
                return self.repondre(400, {"erreur": "réseau manquant"})
            r = wifi_connecter(ssid, str(corps.get("mdp", ""))[:128])
            wifi_oublier()          # état relu après la connexion, pas celui d'avant
            return self.repondre(200, r)
        if chemin == "/api/volume":
            return self.repondre(200, changer_volume(valeur))
        if chemin == "/api/pret":
            with open("/tmp/accueil-pret", "w") as f:
                f.write(str(time.time()))
            return self.repondre(200, {"ok": True})
        if chemin == "/api/clavier" and valeur in ("ouvrir", "fermer", "basculer"):
            ouvert = clavier_ecran_ouvert()
            if valeur == "ouvrir" and lire_reglages().get("clavier_tactile") is False:
                return self.repondre(200, {"ok": False, "coupe": True})      # clavier à l'écran désactivé (Réglages)
            if valeur == "basculer" or (valeur == "ouvrir") != ouvert:
                subprocess.Popen(["python3", os.path.join(DOSSIER, "clavier.py")], start_new_session=True,
                                 env=dict(os.environ, DISPLAY=":0"))
            return self.repondre(200, {"ok": True})
        if chemin == "/api/sortie" and valeur.isdigit() and int(valeur) in [s["id"] for s in sorties_son()]:
            lancer("wpctl", "set-default", valeur)
            return self.repondre(200, sorties_son())
        if chemin == "/api/bt":
            action, _, mac = valeur.partition(":")
            return self.repondre(200, bt_action(action, mac))
        if chemin == "/api/nuit":
            return self.repondre(200, changer_nuit(valeur))
        if chemin == "/api/theme" and re.fullmatch(r"(clair|sombre)-(transparent|fond)-[a-z]+", valeur):
            threading.Thread(target=theme_barres, args=(valeur,), daemon=True).start()
            return self.repondre(200, {"ok": True})
        if chemin == "/api/site" and valeur.partition(":")[0] in SITES:
            nom, _, fichier = unquote(valeur).partition(":")
            if fichier:
                threading.Thread(target=charger_fichier, args=(fichier,), daemon=True).start()
            threading.Thread(target=ouvrir_site, args=(nom,), daemon=True).start()
            return self.repondre(200, {"ok": True})
        if chemin == "/api/boutique/installer":
            return self.repondre(200, {"ok": boutique.installer(unquote(valeur), X)})
        if chemin == "/api/boutique/desinstaller":
            return self.repondre(200, {"ok": boutique.desinstaller(unquote(valeur), X)})
        if chemin == "/api/apps-installees/dock":
            boutique.basculer_dock(unquote(valeur))
            return self.repondre(200, {"ok": True})
        if chemin == "/api/disques/ejecter":
            return self.repondre(200, {"ok": amovibles.ejecter(unquote(valeur))})
        if chemin.startswith("/api/comptes/"):
            import comptes
            if en_cours:
                return self.repondre(200, {"ok": False, "erreur": "Claude travaille : attends qu'il ait fini"})
            if chemin == "/api/comptes/basculer":
                return self.repondre(200, {"ok": comptes.basculer(unquote(valeur))})
            if chemin == "/api/comptes/retirer":
                return self.repondre(200, {"ok": comptes.retirer(unquote(valeur))})
            if chemin == "/api/comptes/ajouter":     # terminal ouvert : l'utilisateur se connecte lui-même (/login)
                comptes.enregistrer()
                subprocess.Popen(["kitty", "--class", "Terminal", "--title", "Ajouter un compte Claude", "sh", "-c",
                                  "echo 'Ajouter un compte Claude : tape /login puis suis les étapes. Ferme cette fenêtre quand c est fini.'; echo; "
                                  + shlex.quote(CLAUDE)], env=X, start_new_session=True, cwd=os.path.expanduser("~"),
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return self.repondre(200, {"ok": True})
        if chemin == "/api/placements":
            cle, _, mode = unquote(valeur).rpartition(":")
            return self.repondre(200, amovibles.choisir_placement(cle, mode))
        if chemin == "/api/lancer-pc":
            return self.repondre(200, {"ok": amovibles.lancer_pc(unquote(valeur), X)})
        if chemin == "/api/reparer":
            r = subprocess.run(["python3", os.path.join(DOSSIER, "reparer.py"), "--json"], capture_output=True, text=True, timeout=120)
            try:
                return self.repondre(200, json.loads(r.stdout))
            except ValueError:
                return self.repondre(200, [{"nom": "Analyse", "etat": "probleme", "detail": (r.stderr or "échec")[-200:]}])
        if chemin == "/api/boutique/ouvrir":
            return self.repondre(200, {"ok": boutique.ouvrir(unquote(valeur), X, fenetres_liste, xdo)})
        if chemin == "/api/lancer":
            return self.repondre(200, {"ok": boutique.lancer(unquote(valeur), X, fenetres_liste, xdo)})
        if chemin == "/api/fond-pret":
            FOND_PRET.set()
            return self.repondre(200, {"ok": True})
        if chemin == "/api/revenir" and valeur == "attendre":   # appli du dock ouverte devant l appli d avant : d abord celle-ci
            revenir()
            threading.Thread(target=activer_nouvelle, args=(fenetres_ids(),), daemon=True).start()
            return self.repondre(200, {"ok": True})
        if chemin == "/api/revenir":
            threading.Thread(target=revenir, daemon=True).start()
            return self.repondre(200, {"ok": True})
        if chemin == "/api/claude-web":
            threading.Thread(target=claude_web, args=(valeur,), daemon=True).start()
            return self.repondre(200, {"ok": True})
        if chemin == "/api/code-devant":
            # La page affiche (ou non) Claude Code : barre-haut.py --code se montre par-dessus
            if valeur == "1":
                open("/tmp/claude-code-devant", "w").close()
            elif os.path.exists("/tmp/claude-code-devant"):
                os.remove("/tmp/claude-code-devant")
            return self.repondre(200, {"ok": True})
        if chemin == "/api/chrome/nouveau":
            # Nouveau profil Chrome : un dossier « Profil-N » (Chrome le crée) et son nom gardé ici
            try:
                corps = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0) or 0)) or b"{}")
            except ValueError:
                return self.repondre(400, {"erreur": "requête invalide"})
            nom = str(corps.get("nom", "")).strip()[:40] or "Profil"
            noms = noms_profils()
            existants = set(noms) | {p["dossier"] for p in profils_chrome()}
            n = 1
            while f"Profil-{n}" in existants:
                n += 1
            noms[f"Profil-{n}"] = nom
            with open(PROFILS_NOMS, "w") as f:
                json.dump(noms, f, ensure_ascii=False)
            valeur, chemin = f"Profil-{n}", "/api/navigateur"
        if chemin in ("/api/navigateur", "/api/terminal"):
            script = {"/api/navigateur": "navigateur.sh", "/api/terminal": "terminal.sh"}[chemin]
            env = dict(os.environ)
            if chemin == "/api/navigateur" and re.fullmatch(r"(Default|Profile \d+|Profil-\d+)", unquote(valeur)):
                env["CHROME_PROFIL"] = unquote(valeur)
            subprocess.Popen([os.path.join(DOSSIER, script)], start_new_session=True, env=env,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return self.repondre(200, {"ok": True})
        if chemin == "/api/veille":
            subprocess.Popen(["python3", os.path.join(DOSSIER, "verrou.py"), "--veille"], start_new_session=True,
                             env=dict(os.environ, DISPLAY=":0"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return self.repondre(200, {"ok": True})
        if chemin == "/api/verrouiller":
            subprocess.Popen(["python3", os.path.join(DOSSIER, "verrou.py")], start_new_session=True,
                             env=dict(os.environ, DISPLAY=":0"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return self.repondre(200, {"ok": True})
        if chemin == "/api/verrou":
            # Définir / changer / supprimer le schéma : il faut donner l'actuel s'il y en a un
            if origine != ORIGINE:
                return self.repondre(403, {"erreur": "refusé"})
            try:
                corps = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0) or b"{}")
            except ValueError:
                return self.repondre(400, {"erreur": "requête invalide"})
            if not isinstance(corps, dict) or not motif.verifier(corps.get("ancien")):
                time.sleep(1)
                return self.repondre(200, {"erreur": "Ce n'est pas le bon schéma"})
            nouveau = corps.get("nouveau")
            if nouveau is not None and not motif.valide(nouveau):
                return self.repondre(200, {"erreur": "Il faut relier au moins 4 points"})
            motif.enregistrer(nouveau)
            return self.repondre(200, {"ok": True, "schema": nouveau is not None})
        if chemin == "/api/eteindre":
            self.repondre(200, {"ok": True})
            return lancer("sudo", "-n", "systemctl", "poweroff")
        if chemin == "/api/camera":
            # Photo prise par l'Appareil photo : JPEG en base64 -> ~/Images/Appareil photo/
            import base64
            n = int(self.headers.get("Content-Length", 0) or 0)
            if not 0 < n < 20_000_000:
                return self.repondre(400, {"erreur": "photo trop grosse"})
            try:
                donnees = base64.b64decode(json.loads(self.rfile.read(n)).get("jpeg", "").split(",")[-1])
            except (ValueError, AttributeError):
                return self.repondre(400, {"erreur": "photo illisible"})
            if donnees[:3] != b"\xff\xd8\xff":
                return self.repondre(400, {"erreur": "pas un JPEG"})
            dossier = os.path.expanduser("~/Images/Appareil photo")
            os.makedirs(dossier, exist_ok=True)
            nom = time.strftime("Photo %Y-%m-%d %H.%M.%S.jpg")
            with open(os.path.join(dossier, nom), "wb") as f:
                f.write(donnees)
            for cle in [k for k in amovibles._galerie if k != "pi"]:
                amovibles._galerie.pop(cle, None)   # la nouvelle photo apparaît tout de suite dans Photos
            return self.repondre(200, {"ok": True, "nom": nom})
        if chemin == "/api/applis-tel":
            if origine != ORIGINE:
                return self.repondre(403, {"erreur": "refusé"})
            import applis_tel
            try:
                corps = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0) or 0)) or b"{}")
            except ValueError:
                corps = {}
            return self.repondre(200, applis_tel.action(corps if isinstance(corps, dict) else {}))
        if chemin == "/api/github":
            if origine != ORIGINE:
                return self.repondre(403, {"erreur": "refusé"})
            import github
            try:
                corps = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0) or 0)) or b"{}")
            except ValueError:
                corps = {}
            return self.repondre(200, github.action(corps if isinstance(corps, dict) else {}))
        if chemin == "/api/equipe":                       # équipe d'IA locales (equipe.py)
            if origine != ORIGINE:
                return self.repondre(403, {"erreur": "refusé"})
            import equipe
            try:
                corps = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0) or 0)) or b"{}")
            except ValueError:
                corps = {}
            return self.repondre(200, equipe.action(corps if isinstance(corps, dict) else {}))
        if chemin == "/api/connecteurs":
            if origine != ORIGINE:
                return self.repondre(403, {"erreur": "refusé"})
            import connecteurs
            try:
                corps = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0) or 0)) or b"{}")
            except ValueError:
                corps = {}
            return self.repondre(200, connecteurs.action(corps if isinstance(corps, dict) else {}))
        if chemin == "/api/skills":
            # Skills de Claude (Réglages de Claude de l'Assistant IA) : créer, activer/désactiver, supprimer
            if origine != ORIGINE:
                return self.repondre(403, {"erreur": "refusé"})
            import skills
            try:
                corps = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0) or 0)) or b"{}")
            except ValueError:
                corps = {}
            return self.repondre(200, skills.action(corps if isinstance(corps, dict) else {}))
        if chemin == "/api/ssh":
            # Coupe ou rallume l'accès à distance (SSH), aussi après redémarrage
            act = "disable" if ssh_actif() else "enable"
            subprocess.run(["sudo", "-n", "systemctl", act, "--now", "ssh"], timeout=20, capture_output=True)
            return self.repondre(200, {"actif": ssh_actif()})
        if chemin == "/api/redemarrer":
            self.repondre(200, {"ok": True})
            return lancer("sudo", "-n", "systemctl", "reboot")
        self.repondre(404, {"erreur": "introuvable"})


# ---------- Historique de la batterie et du temps d'écran (page Batterie, comme sur Mac) ----------
HISTO = os.path.join(DOSSIER, "batterie-historique.json")
BAT = "/sys/class/power_supply/BAT1"


def inactivite_ms():
    """Temps sans geste (clavier, souris, tactile), en ms, par l'extension XScreenSaver. None si impossible."""
    try:
        import ctypes
        x11, xss = ctypes.CDLL("libX11.so.6"), ctypes.CDLL("libXss.so.1")
        x11.XOpenDisplay.restype = ctypes.c_void_p
        x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x11.XDefaultRootWindow.restype = ctypes.c_ulong
        x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        x11.XCloseDisplay.argtypes = [ctypes.c_void_p]

        class Info(ctypes.Structure):
            _fields_ = [("window", ctypes.c_ulong), ("state", ctypes.c_int), ("kind", ctypes.c_int),
                        ("til_or_since", ctypes.c_ulong), ("idle", ctypes.c_ulong), ("eventMask", ctypes.c_ulong)]
        xss.XScreenSaverAllocInfo.restype = ctypes.POINTER(Info)
        xss.XScreenSaverQueryInfo.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(Info)]
        d = x11.XOpenDisplay(b":0")
        if not d:
            return None
        i = xss.XScreenSaverAllocInfo()
        xss.XScreenSaverQueryInfo(d, x11.XDefaultRootWindow(d), i)
        idle = i.contents.idle
        x11.XCloseDisplay(d)
        return idle
    except Exception:
        return None


def historique():
    """Toutes les minutes : écran utilisé ? Tous les quarts d'heure : niveau de batterie. Gardé 10 jours."""
    h = lire_json(HISTO) or {}
    h.setdefault("niveau", [])
    h.setdefault("ecran", {})
    n = 0
    while True:
        try:
            idle = inactivite_ms()
            if idle is not None and idle < 60000 and not os.path.exists("/tmp/accueil-verrou"):
                cle = time.strftime("%Y-%m-%d %H")
                h["ecran"][cle] = min(60, h["ecran"].get(cle, 0) + 1)
            if n % 15 == 0 and os.path.exists(BAT):
                h["niveau"].append([int(time.time()), int(lire(BAT + "/capacity", "0") or 0),
                                    1 if lire(BAT + "/status") in ("Charging", "Full", "Not charging") else 0])
                limite = time.time() - 10 * 86400
                h["niveau"] = [p for p in h["niveau"] if p[0] > limite]
                garde = time.strftime("%Y-%m-%d %H", time.localtime(limite))
                h["ecran"] = {k: v for k, v in h["ecran"].items() if k >= garde}
                with open(HISTO + ".tmp", "w") as f:
                    json.dump(h, f)
                os.replace(HISTO + ".tmp", HISTO)
        except Exception:
            pass
        n += 1
        time.sleep(60)


def sante_batterie():
    try:
        return round(int(lire(BAT + "/energy_full")) * 100 / int(lire(BAT + "/energy_full_design")))
    except (ValueError, ZeroDivisionError):
        return None


if __name__ == "__main__":
    appliquer_veille()
    try:
        appliquer_eco()
    except Exception:
        pass
    threading.Thread(target=surveiller_nuit, daemon=True).start()
    threading.Thread(target=historique, daemon=True).start()
    amovibles.demarrer()                     # montage tout seul des clés USB et cartes SD
    threading.Thread(target=amovibles.surveiller_placements, args=(fenetres_liste, X), daemon=True).start()
    threading.Thread(target=surveiller_sante, daemon=True).start()
    threading.Thread(target=etat_pi, daemon=True).start()          # appli Pi prête dès le démarrage
    threading.Thread(target=boutique.decouvrir, daemon=True).start()   # Boutique prête dès le démarrage
    ThreadingHTTPServer(("127.0.0.1", PORT), Accueil).serve_forever()
