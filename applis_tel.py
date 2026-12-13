"""Applis d'un téléphone Android branché en USB (débogage USB) : liste avec vrais noms et icônes, suppression, remise.
Les noms et icônes sont lus dans l'APK (copié un moment sur le PC, puis effacé) et gardés en cache."""
import base64, glob, json, os, re, shutil, subprocess, tempfile, threading, zipfile

CACHE = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~/.cache"), "AssistantIA", "applis-tel.json")
TAILLE_MAX = 200 * 1024 * 1024              # au-delà, on ne copie pas l'APK : nom tiré du nom technique
INDISPENSABLES = re.compile(r"^(android|com\.android\.(systemui|phone|settings|providers\..*|packageinstaller|permissioncontroller|shell|server\..*|networkstack.*|bluetooth|nfc|se|inputmethod.*|launcher3?|keychain|externalstorage|mms\.service|location\.fused|cellbroadcast.*|vending)|"
                           r"com\.google\.android\.(gms|gsf|packageinstaller|permissioncontroller|ext\.services|networkstack.*|modulemetadata|webview|inputmethod\.latin)|com\.miui\.(home|securitycore|core|system)|com\.xiaomi\.(xmsf|finddevice)|com\.qualcomm\..*|com\.mediatek\..*|com\.oppo\.launcher|com\.coloros\.(safecenter|launcher))$")
_verrou = threading.Lock()
_cache = None
_travail = set()


def adb():
    for c in [shutil.which("adb"), os.path.expandvars(r"%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe"),
              os.path.join(os.environ.get("ANDROID_HOME", ""), "platform-tools", "adb.exe")]:
        if c and os.path.isfile(c):
            return c
    return None


def aapt2():
    t = sorted(glob.glob(os.path.expandvars(r"%LOCALAPPDATA%\Android\Sdk\build-tools\*\aapt2.exe")) + glob.glob(os.path.expanduser("~/Android/Sdk/build-tools/*/aapt2")))
    return t[-1] if t else shutil.which("aapt2")


def _run(args, t=60):
    a = adb()
    if not a:
        return 1, ""
    try:
        r = subprocess.run([a, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=t)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)


def _charger():
    global _cache
    if _cache is None:
        try:
            _cache = json.load(open(CACHE, encoding="utf-8"))
        except (OSError, ValueError):
            _cache = {}
    return _cache


def _sauver():
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    with open(CACHE + ".neuf", "w", encoding="utf-8") as f:
        json.dump(_cache, f)
    os.replace(CACHE + ".neuf", CACHE)


def appareils():
    if not adb():
        return {"erreur": "outils Android (adb) introuvables sur ce PC"}
    _, o = _run(["devices", "-l"], 15)
    v = []
    for l in o.splitlines()[1:]:
        m = re.match(r"(\S+)\s+(device|unauthorized|offline)\b(.*)", l)
        if m:
            mo = re.search(r"model:(\S+)", m.group(3))
            if m.group(2) == "device" and m.group(1) not in _deck:
                _deck[m.group(1)] = "com.myblackwhite.deck" in _run(["-s", m.group(1), "shell", "pm", "list", "packages", "com.myblackwhite.deck"], 15)[1]
            deck = _deck.get(m.group(1), False)
            v.append({"serie": m.group(1), "etat": m.group(2), "modele": (mo.group(1) if mo else m.group(1)).replace("_", " "), "deck": deck})
            if m.group(2) == "device" and m.group(1) not in _vus:     # dès qu'il est vu : noms et icônes préparés en fond
                _vus.add(m.group(1))
                threading.Thread(target=lambda s0=m.group(1), dk=deck: (liste_rapide(s0), None if dk else liste_rapide(s0, True)), daemon=True).start()
    return v


def joli_nom(pkg):
    """Nom de secours tiré du nom technique : com.whatsapp -> Whatsapp, com.facebook.katana -> Facebook Katana."""
    morceaux = [x for x in pkg.split(".") if x not in ("com", "org", "net", "android", "app", "apps", "mobile", "fr", "de", "io", "co", "www")]
    return " ".join(x.capitalize() for x in morceaux[-2:]) or pkg


class ZipDistant:
    """Lit seulement les morceaux utiles d'un APK resté sur le téléphone (dd par blocs) : pas de copie de tout l'APK."""
    BLOC = 65536

    def __init__(self, serie, chemin):
        import struct
        self.serie, self.chemin = serie, chemin
        _, t = _run(["-s", serie, "shell", "stat", "-c", "%s", chemin], 15)
        self.taille = int(t.strip()) if t.strip().isdigit() else 0
        if not self.taille:
            raise OSError("taille inconnue")
        fin = self.lire(max(0, self.taille - 66000), min(self.taille, 66000))
        i = fin.rfind(b"PK\x05\x06")
        if i < 0:
            raise OSError("zip illisible")
        nb, taille_cd, debut_cd = struct.unpack("<HII", fin[i + 10:i + 20])
        cd = self.lire(debut_cd, taille_cd)
        self.entrees, p = {}, 0
        for _ in range(nb):
            if cd[p:p + 4] != b"PK\x01\x02":
                break
            meth, = struct.unpack("<H", cd[p + 10:p + 12])
            tc, tn = struct.unpack("<II", cd[p + 20:p + 28])
            ln, le, lc = struct.unpack("<HHH", cd[p + 28:p + 34])
            off, = struct.unpack("<I", cd[p + 42:p + 46])
            nom = cd[p + 46:p + 46 + ln].decode("utf-8", "replace")
            self.entrees[nom] = (meth, tc, off)
            p += 46 + ln + le + lc

    def lire(self, debut, n):
        a = adb()
        b0, b1 = debut // self.BLOC, (debut + n + self.BLOC - 1) // self.BLOC
        cmd = f"dd if='{self.chemin}' bs={self.BLOC} skip={b0} count={b1 - b0} 2>/dev/null"
        r = subprocess.run([a, "-s", self.serie, "exec-out", cmd], capture_output=True, timeout=120)
        o = debut - b0 * self.BLOC
        return r.stdout[o:o + n]

    def get(self, nom):
        import struct, zlib
        meth, tc, off = self.entrees[nom]
        h = self.lire(off, 30)
        ln, le = struct.unpack("<HH", h[26:30])
        brut = self.lire(off + 30 + ln + le, tc)
        return zlib.decompressobj(-15).decompress(brut) if meth == 8 else brut


def _lire_apk(serie, pkg, chemin):
    """Nom et icône lus directement dans l'APK du téléphone (seulement les morceaux utiles), puis cache."""
    cle = f"{serie}|{chemin}"
    info = {"nom": joli_nom(pkg), "icone": None, "v": 2}
    d = tempfile.mkdtemp(prefix="apk-")
    try:
        if not aapt2():
            return
        rz = ZipDistant(serie, chemin)
        mini = os.path.join(d, "base.apk")
        with zipfile.ZipFile(mini, "w") as z:
            for n in ("AndroidManifest.xml", "resources.arsc"):
                if n in rz.entrees:
                    z.writestr(n, rz.get(n))

        def avoir(n):                                   # ajoute au mini APK un fichier demandé (icône, calque…)
            with zipfile.ZipFile(mini) as z0:
                if n in z0.namelist():
                    return
            if n in rz.entrees:
                with zipfile.ZipFile(mini, "a") as z1:
                    z1.writestr(n, rz.get(n))
        r = subprocess.run([aapt2(), "dump", "badging", mini], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        o = r.stdout or ""
        m = re.search(r"application-label-fr(?:-FR)?:'([^']*)'", o) or re.search(r"application-label:'([^']*)'", o) or re.search(r"application: label='([^']*)'", o)
        if m and m.group(1).strip():
            info["nom"] = m.group(1).strip()
        icones = re.findall(r"application-icon-(\d+):'([^']+)'", o)
        pngs = [(int(a), b) for a, b in icones if b.endswith((".png", ".webp"))]
        if not pngs:
            bases = {os.path.splitext(os.path.basename(b))[0] for _, b in icones}
            dens = {"xxxhdpi": 640, "xxhdpi": 480, "xhdpi": 320, "hdpi": 240, "mdpi": 160}
            for n in rz.entrees:
                if n.startswith("res/") and n.endswith((".png", ".webp")) and ("mipmap" in n or "drawable" in n):
                    b0 = os.path.splitext(os.path.basename(n))[0]
                    if b0 in bases or any(b0 == x + suf for x in bases for suf in ("_round", "_foreground")):
                        pngs.append((next((v for k, v in dens.items() if k in n), 200) - (100 if b0.endswith("_foreground") else 0), n))
        for _, nom in sorted(pngs, key=lambda x: abs(x[0] - 240)):
            if nom in rz.entrees:
                info["icone"] = f"data:image/{'webp' if nom.endswith('.webp') else 'png'};base64," + base64.b64encode(rz.get(nom)).decode()
                break
        if not info["icone"]:
            mi = re.search(r"application: label='[^']*' icon='([^']+\.xml)'", o) or next((re.match(r"(.*)", b) for _, b in icones if b.endswith(".xml")), None)
            if mi:
                import icone_vecteur
                icone_vecteur._local.avoir = avoir
                info["icone"] = icone_vecteur.svg(aapt2(), mini, None, mi.group(1))
    except Exception:
        pass
    finally:
        shutil.rmtree(d, ignore_errors=True)
        with _verrou:
            _charger()[cle] = info
            _sauver()
        _travail.discard(cle)


def _remplir(serie, manquants):
    """3 lectures en parallèle : les icônes arrivent vite."""
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as ex:
        for pkg, chemin in manquants:
            ex.submit(_lire_apk, serie, pkg, chemin)


_vus = set()


def _systeme(serie):
    _, o = _run(["-s", serie, "shell", "pm", "list", "packages", "-s"], 60)
    return {l.strip()[8:] for l in o.splitlines() if l.startswith("package:")}


def _lanceur(serie):
    """Applis qui ont une icône sur l'écran d'accueil (celles que l'utilisateur voit, Gemini, YouTube… comprises)."""
    _, o = _run(["-s", serie, "shell", "cmd", "package", "query-activities", "--brief", "-a", "android.intent.action.MAIN", "-c", "android.intent.category.LAUNCHER"], 60)
    return {l.strip().split("/")[0] for l in o.splitlines() if "/" in l}


def liste(serie, systeme=False):
    """Mes applis = tout ce qui a une icône sur l'écran d'accueil ; système = le reste (composants cachés)."""
    c, o = _run(["-s", serie, "shell", "pm", "list", "packages", "-f"], 60)
    if c and "package:" not in o:
        return {"erreur": "téléphone injoignable : " + o.strip()[-200:]}
    sys_, lanc = _systeme(serie), _lanceur(serie)
    apps, manquants = [], []
    cache = _charger()
    for l in o.splitlines():
        m = re.match(r"package:(.+)=([^=\s]+)$", l.strip())
        if not m:
            continue
        chemin, pkg = m.group(1), m.group(2)
        visible = pkg not in sys_ or pkg in lanc
        if visible == systeme:
            continue
        cle = f"{serie}|{chemin}"
        info = cache.get(cle)
        if info and info.get("v") != 2:
            info = None
        if not info and cle not in _travail:
            _travail.add(cle)
            manquants.append((pkg, chemin))
        apps.append({"pkg": pkg, "nom": (info or {}).get("nom") or joli_nom(pkg), "icone": (info or {}).get("icone"),
                     "pret": bool(info), "systeme": pkg in sys_, "indispensable": bool(INDISPENSABLES.match(pkg))})
    presentes = {l.strip().split("=")[-1] for l in o.splitlines() if l.startswith("package:")}
    supprimees = []                                     # applis du fabricant retirées pour l'utilisateur : on peut les remettre
    _, tout = _run(["-s", serie, "shell", "pm", "list", "packages", "-u", "-s", "-f"], 60)
    for l in tout.splitlines():
        m = re.match(r"package:(.+)=([^=\s]+)$", l.strip())
        if not m or m.group(2) in presentes:
            continue
        chemin, pkg = m.group(1), m.group(2)
        cle = f"{serie}|{chemin}"
        info = cache.get(cle)
        if info and info.get("v") != 2:
            info = None
        if not info and cle not in _travail:
            _travail.add(cle)
            manquants.append((pkg, chemin))
        supprimees.append({"pkg": pkg, "nom": (info or {}).get("nom") or joli_nom(pkg), "icone": (info or {}).get("icone")})
    if manquants:
        threading.Thread(target=_remplir, args=(serie, manquants), daemon=True).start()
    apps.sort(key=lambda a: a["nom"].lower())
    supprimees.sort(key=lambda a: a["nom"].lower())
    return {"apps": apps, "supprimees": supprimees, "en_cours": len(_travail)}


_dernier, _deck, _maj = {}, {}, {}


def liste_rapide(serie, systeme=False):
    """Répond tout de suite avec la dernière liste connue, et la met à jour en fond (affichage instantané)."""
    import time
    k = (serie, bool(systeme))
    if k in _dernier:
        if time.time() - _maj.get(k, 0) > 3:
            _maj[k] = time.time()
            threading.Thread(target=lambda: _dernier.__setitem__(k, liste(serie, systeme)), daemon=True).start()
        r = dict(_dernier[k])
        r["en_cours"] = len(_travail)
        return r
    _maj[k] = time.time()
    _dernier[k] = liste(serie, systeme)
    return _dernier[k]


def supprimer(serie, pkgs, systeme=False):
    res, sys_ = [], _systeme(serie)
    for p in pkgs:
        if not re.fullmatch(r"[\w.]+", p or ""):
            continue
        if INDISPENSABLES.match(p):
            res.append({"pkg": p, "ok": False, "msg": "indispensable au téléphone, gardée"})
            continue
        args = ["shell", "pm", "uninstall", "-k", "--user", "0", p] if p in sys_ else ["uninstall", p]
        c, o = _run(["-s", serie, *args], 120)
        ok = "Success" in o
        res.append({"pkg": p, "ok": ok, "msg": "supprimée" if ok else o.strip()[-160:]})
    return {"resultats": res}


def remettre(serie, pkg):
    if not re.fullmatch(r"[\w.]+", pkg or ""):
        return {"erreur": "nom invalide"}
    c, o = _run(["-s", serie, "shell", "cmd", "package", "install-existing", pkg], 60)
    return {"ok": True} if "installed" in o.lower() and "fail" not in o.lower() else {"erreur": o.strip()[-200:] or "impossible"}


def apk_du_projet(pid):
    """APK le plus récent du dossier du projet (sorties de compilation), ou None."""
    import guide
    x = next((y for y in guide.charger() if y["id"] == pid), None)
    if not x:
        return None, "projet inconnu"
    d = os.path.expanduser(str(x.get("dossier") or "").split(" ; ")[0].split(" (")[0].strip())
    if not os.path.isdir(d):
        return None, "dossier du projet introuvable sur ce PC"
    apks = [f for f in glob.glob(os.path.join(d, "**", "*.apk"), recursive=True) if "intermediates" not in f and "anciennes-copies" not in f]
    if not apks:
        return None, "aucun APK compilé dans le dossier du projet : demande à Claude de compiler l'appli"
    return max(apks, key=os.path.getmtime), None


def installer(serie, pid):
    apk, err = apk_du_projet(pid)
    if err:
        return {"erreur": err}
    c, o = _run(["-s", serie, "install", "-r", apk], 300)
    if "Success" in o:
        return {"ok": True, "apk": os.path.basename(apk)}
    if "INSTALL_FAILED_UPDATE_INCOMPATIBLE" in o:
        return {"erreur": "une autre version (signée autrement) est déjà sur le téléphone : supprime-la d'abord dans Applis du téléphone"}
    if "INSTALL_FAILED_USER_RESTRICTED" in o:
        return {"erreur": "le téléphone a refusé : sur Xiaomi, active « Installer via USB » dans Options pour les développeurs"}
    return {"erreur": o.strip()[-200:] or "installation impossible"}


def action(c):
    serie = str(c.get("serie") or "")
    if not re.fullmatch(r"[\w.:-]+", serie):
        return {"erreur": "téléphone non choisi"}
    a = c.get("action")
    if a == "supprimer":
        r = supprimer(serie, [str(x) for x in (c.get("pkgs") or [])][:200], bool(c.get("systeme")))
    elif a == "installer":
        r = installer(serie, str(c.get("projet") or ""))
    elif a == "remettre":
        r = remettre(serie, str(c.get("pkg") or ""))
    else:
        return {"erreur": "action inconnue"}
    for k in [k for k in _dernier if k[0] == serie]:
        _dernier[k] = liste(serie, k[1])
    return r
    return {"erreur": "action inconnue"}
