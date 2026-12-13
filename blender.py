"""Outils Blender pour les IA. Blender tourne caché (blender -b) avec un petit « pont » (blender_pont.py) : l'IA lui envoie
du Python (bpy + les fonctions d'aide de blender_aide.py) et l'app montre une petite image d'aperçu.
Avec une image de référence, l'IA mesure l'objet sur l'image et le modélise en 3D."""
import base64
import io
import json
import os
import socket
import subprocess
import time

DOSSIER = os.path.dirname(os.path.abspath(__file__))
PORT = 9877
SORTIES = os.path.join(os.path.expanduser("~"), "Documents", "Assistant IA - Blender")
TEMP = os.environ.get("TEMP", DOSSIER)
APERCU = os.path.join(TEMP, "assistant-ia-blender.png")
VUE = os.path.join(TEMP, "assistant-ia-blender-vue.png")
GRILLE = os.path.join(TEMP, "assistant-ia-reference.png")
ETAT = os.path.join(TEMP, "assistant-ia-blender.json")
REFS = os.path.expandvars(r"%LOCALAPPDATA%\AssistantIA\blender")
SANS_FENETRE = 0x08000000

AIDE = """Fonctions prêtes (mètres, Z en haut, le devant regarde vers -Y, rot en degrés ; chacune renvoie l'objet ; les formes sont CENTRÉES sur pos : une boîte de hauteur h posée au sol a pos z = h/2) :
boite(nom, largeur, profondeur, hauteur, pos, rot, biseau_) ; cylindre(nom, rayon, hauteur, pos, rot) ; cone(nom, rayon_bas, rayon_haut, hauteur, pos, rot) ;
sphere(nom, rayon, pos, echelle=(1,1,1)) ; tore(nom, grand_rayon, petit_rayon, pos, rot) ;
tourner_profil(nom, [(rayon, z), ...], pos) : objet de révolution (vase, bouteille, roue), commence et finis par rayon 0 ;
extruder(nom, [(x, z), ...], epaisseur, pos, rot, plan="face") : silhouette vue de face épaissie vers Y (plan="dessus" : [(x, y)...] épaissie vers Z) ;
tube(nom, [(x, y, z), ...], rayon) : tuyau/fil/poignée arrondi ; texte3d(nom, texte, taille, epaisseur, pos) ;
biseau(obj, largeur) arrondit les arêtes ; lisser(obj, niveaux) forme douce ; miroir(obj, "X") symétrie ; repeter(obj, nombre, (dx, dy, dz)) ;
repeter_cercle(obj, nombre, centre) copies en rond ; epaisseur(obj, e) ; effiler(obj, facteur) ; courber(obj, angle) ;
percer(obj, outil) trou/encoche ; unir(obj, outil) ; intersecter(obj, outil) ; joindre([objs], nom) ; appliquer(obj) ;
materiau(obj, couleur="#rrggbb" ou rouge/bois/verre/argent…, metal=0..1, rugosite=0..1, transparence=0..1, lumiere=0) ;
o("nom") retrouve un objet ; vider_scene() ; poser_au_sol() ; mesures() affiche les tailles. Les variables restent d'un appel à l'autre."""


def _blender():
    base = os.path.expandvars(r"%ProgramFiles%\Blender Foundation")
    if os.path.isdir(base):
        for d in sorted(os.listdir(base), reverse=True):
            c = os.path.join(base, d, "blender.exe")
            if os.path.isfile(c):
                return c
    return None


def _envoyer(code, timeout=3600):
    with socket.create_connection(("127.0.0.1", PORT), timeout=3) as s:
        s.settimeout(timeout)
        s.sendall(json.dumps({"code": code}).encode() + b"\n")
        donnees = b""
        while not donnees.endswith(b"\n"):
            b = s.recv(65536)
            if not b:
                break
            donnees += b
    r = json.loads(donnees)
    if not r.get("ok"):
        raise RuntimeError((r.get("sortie") or "") + (r.get("erreur") or "erreur dans Blender"))
    return r.get("sortie") or "fait"


def pret():
    try:
        socket.create_connection(("127.0.0.1", PORT), timeout=0.3).close()
        return True
    except OSError:
        return False


def etat_apercu():
    return {"actif": pret(), "maj": int(os.path.getmtime(APERCU) * 1000) if os.path.exists(APERCU) else 0}


def blender_ouvrir(fichier=""):
    """Lance Blender caché (relié à l'IA), éventuellement sur un fichier .blend."""
    fichier = str(fichier or "").strip().strip('"')
    if pret():
        if fichier:
            _envoyer(f"bpy.ops.wm.open_mainfile(filepath={fichier!r})")
        return "Blender est prêt." + (f" Fichier ouvert : {fichier}" if fichier else "")
    b = _blender()
    if not b:
        raise RuntimeError("Blender n'est pas installé")
    journal = open(os.path.join(TEMP, "assistant-ia-blender.log"), "w", encoding="utf-8", errors="replace")
    subprocess.Popen([b, "-b"] + ([fichier] if fichier else []) + ["--python", os.path.join(DOSSIER, "blender_pont.py")],
                     stdout=journal, stderr=subprocess.STDOUT, creationflags=SANS_FENETRE, cwd=DOSSIER)
    for _ in range(120):
        time.sleep(0.5)
        if pret():
            return "Blender est prêt (il travaille caché, l'aperçu s'affiche dans l'app)." + (f" Fichier ouvert : {fichier}" if fichier else "")
    raise RuntimeError("Blender ne répond pas")


def _assurer():
    if not pret():
        blender_ouvrir()


def fermer():
    if pret():
        try:
            _envoyer("__quitter__", timeout=5)
        except (OSError, ValueError):
            pass
    return {"ok": True}


def voir_dans_blender():
    """Ouvre une copie de la scène dans le vrai Blender, avec sa fenêtre (pour regarder ou retoucher toi-même)."""
    _assurer()
    os.makedirs(REFS, exist_ok=True)
    f = os.path.join(REFS, "scene-de-l-ia.blend")
    _envoyer(f"import bpy\nbpy.ops.wm.save_as_mainfile(filepath={f!r}, copy=True)")
    subprocess.Popen([_blender(), f])
    return {"ok": True}


def blender_etat():
    """Le fichier ouvert et la liste des objets de la scène."""
    _assurer()
    return _envoyer("""
import bpy
s = bpy.context.scene
print('Fichier :', bpy.data.filepath or '(pas encore enregistré)')
for x in s.objects:
    d = x.dimensions
    mats = ', '.join(m.name for m in getattr(x.data, 'materials', []) if m) if x.data else ''
    print(f'- {x.name} ({x.type}) position {tuple(round(v, 3) for v in x.location)} taille {tuple(round(v, 3) for v in d)}'
          + (f' matériaux : {mats}' if mats else ''))
""")


def blender_python(code):
    """Exécute du Python dans Blender ; renvoie ce qui est affiché avec print()."""
    _assurer()
    return _envoyer(str(code))[:6000]


def _b64(chemin, maxi=1024):
    from PIL import Image
    im = Image.open(chemin).convert("RGB")
    im.thumbnail((maxi, maxi))
    b = io.BytesIO()
    im.save(b, "PNG")
    return base64.b64encode(b.getvalue()).decode()


def reference():
    try:
        with open(ETAT, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def configurer(image="", mesure="", voyeur=""):
    ancien = reference()
    garde = {k: ancien[k] for k in ("formes", "echelle") if k in ancien and ancien.get("image") == image}
    _sauver(dict(garde, image=image, mesure=mesure, voyeur=voyeur))


def _sauver(e):
    with open(ETAT, "w", encoding="utf-8") as f:
        json.dump(e, f, ensure_ascii=False)


# ---------- Formes tracées sur l'image, au pixel près ----------
TEINTES = [(255, 60, 60), (60, 200, 255), (255, 210, 0), (120, 255, 90), (255, 90, 230), (255, 140, 0), (160, 120, 255), (0, 255, 200)]


def _enveloppe(pts):
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts
    def tour(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    bas, haut = [], []
    for p in pts:
        while len(bas) >= 2 and tour(bas[-2], bas[-1], p) <= 0:
            bas.pop()
        bas.append(p)
    for p in reversed(pts):
        while len(haut) >= 2 and tour(haut[-2], haut[-1], p) <= 0:
            haut.pop()
        haut.append(p)
    return bas[:-1] + haut[:-1]


def _simplifier(poly, eps=3.0, maxi=10):
    """Enlève les points presque alignés : garde les vrais coins."""
    import math
    while True:
        if len(poly) <= 3:
            return poly
        pire, i_pire = None, -1
        for i in range(len(poly)):
            a, b, c = poly[i - 1], poly[i], poly[(i + 1) % len(poly)]
            base = math.dist(a, c) or 1
            d = abs((c[0] - a[0]) * (a[1] - b[1]) - (a[0] - b[0]) * (c[1] - a[1])) / base
            if pire is None or d < pire:
                pire, i_pire = d, i
        if pire < eps or len(poly) > maxi:
            poly = poly[:i_pire] + poly[i_pire + 1:]
        else:
            return poly


def _baguette(im, x, y, tol):
    """Toute la zone autour du point (x, y) jusqu'aux bords nets (changement brusque de couleur), comme la baguette
    magique d'un logiciel de dessin. Suit les dégradés (ombre, lumière) mais s'arrête aux contours."""
    import numpy as np
    from PIL import Image, ImageDraw
    a = np.asarray(im, dtype=np.float32)
    saut = np.zeros(a.shape[:2], np.float32)                 # le plus grand écart de couleur avec un voisin
    dx = np.sqrt(((a[:, 1:] - a[:, :-1]) ** 2).sum(2))
    dy = np.sqrt(((a[1:] - a[:-1]) ** 2).sum(2))
    saut[:, 1:] = np.maximum(saut[:, 1:], dx)
    saut[:, :-1] = np.maximum(saut[:, :-1], dx)
    saut[1:] = np.maximum(saut[1:], dy)
    saut[:-1] = np.maximum(saut[:-1], dy)
    c = a[max(0, y - 1):y + 2, max(0, x - 1):x + 2].reshape(-1, 3).mean(0)
    proche = np.sqrt(((a - c) ** 2).sum(2)) <= tol * 1.6
    libre = (saut <= tol / 3) & proche
    if not libre[y, x]:
        raise RuntimeError(f"le point {x},{y} est sur un bord ou un détail : donne un point bien au milieu de la partie")
    m = Image.fromarray(libre.astype(np.uint8) * 255).copy()
    ImageDraw.floodfill(m, (x, y), 128)
    zone = np.asarray(m) == 128
    z = zone.copy()                                         # on rend le liseré d'un pixel du bord
    z[1:] |= zone[:-1]; z[:-1] |= zone[1:]; z[:, 1:] |= zone[:, :-1]; z[:, :-1] |= zone[:, 1:]
    zone = z & proche
    ys, xs = np.nonzero(zone)
    bord = []
    for r in np.unique(ys):
        cols = xs[ys == r]
        bord += [(int(cols.min()), int(r)), (int(cols.max()) + 1, int(r))]
    return zone, _simplifier(_enveloppe(bord))


def _forme_texte(nom, f, echelle):
    x1, y1, x2, y2 = f["boite"]
    t = f"- {nom} : de x={x1} à {x2}, y={y1} à {y2} -> {x2 - x1} px de large, {y2 - y1} px de haut"
    if echelle:
        t += f" = {(x2 - x1) * echelle:.2f} m x {(y2 - y1) * echelle:.2f} m"
    t += " | coins : " + " ".join(f"({a},{b})" for a, b in f["poly"])
    return t


def _ligne_forme(l):
    nom, _, reste = l.partition(":")
    nombres = [int(float(v)) for v in __import__("re").findall(r"-?\d+(?:\.\d+)?", reste)]
    return nom.strip(), nombres


def image_reperer(points, tolerance=60):
    """Pour chaque ligne « nom : x, y » (un point AU MILIEU de la partie), trace la forme exacte de la partie."""
    from PIL import Image
    e = reference()
    if not e.get("image"):
        raise RuntimeError("aucune image de référence")
    im = Image.open(e["image"]).convert("RGB")
    W, H = im.size
    formes, sortie = e.get("formes", {}), []
    for l in _lignes(points)[:12]:
        nom, n = _ligne_forme(l)
        if len(n) < 2 or not nom:
            sortie.append(f"- ligne ignorée « {l} » : écris « nom : x, y »")
            continue
        x, y = max(0, min(W - 1, n[0])), max(0, min(H - 1, n[1]))
        try:
            zone, poly = _baguette(im, x, y, float(tolerance or 60))
        except RuntimeError as err:
            sortie.append(f"- {nom} : {err}")
            continue
        ys, xs = zone.nonzero()
        f = {"boite": [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1], "poly": poly, "point": [x, y]}
        formes[nom] = f
        part = zone.sum() / (W * H)
        alerte = " ATTENTION : la zone prend presque toute l'image (elle a débordé sur le fond) : baisse la tolérance ou choisis un autre point" if part > 0.45 else \
                 " ATTENTION : zone minuscule : le point est peut-être sur un détail, pas sur la partie" if zone.sum() < 30 else ""
        meme = next((k for k, v in formes.items() if k != nom and v["boite"] == f["boite"]), None)
        if meme:
            alerte += f" ATTENTION : même zone que « {meme} » : les deux ne sont pas séparées (point mal placé ou tolérance trop grande)"
        sortie.append(_forme_texte(nom, f, e.get("echelle")) + alerte)
    e["formes"] = formes
    _sauver(e)
    return "Formes tracées :\n" + "\n".join(sortie) + "\n\nVérifie-les avec image_formes (elles sont dessinées sur l'image)."


def image_forme(nom, points):
    """Trace une forme à la main : « x1,y1,x2,y2 » (rectangle) ou une liste de coins « x,y x,y x,y … »."""
    e = reference()
    n = [int(float(v)) for v in __import__("re").findall(r"-?\d+(?:\.\d+)?", str(points))]
    if len(n) == 4:
        poly = [(n[0], n[1]), (n[2], n[1]), (n[2], n[3]), (n[0], n[3])]
    elif len(n) >= 6 and len(n) % 2 == 0:
        poly = list(zip(n[0::2], n[1::2]))
    else:
        raise RuntimeError("donne 4 nombres (rectangle) ou des paires x,y (au moins 3 coins)")
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    e.setdefault("formes", {})[str(nom).strip()] = {"boite": [min(xs), min(ys), max(xs), max(ys)], "poly": poly}
    _sauver(e)
    return "Forme tracée :\n" + _forme_texte(str(nom).strip(), e["formes"][str(nom).strip()], e.get("echelle"))


def image_echelle(nom, cote, metres):
    """L'échelle vient d'une forme tracée dont on connaît la vraie taille (ex. porte, hauteur, 2)."""
    e = reference()
    f = e.get("formes", {}).get(str(nom).strip())
    if not f:
        raise RuntimeError(f"pas de forme « {nom} » : trace-la d'abord avec image_reperer")
    x1, y1, x2, y2 = f["boite"]
    px = (y2 - y1) if str(cote).lower().startswith("h") else (x2 - x1)
    m = float(str(metres).replace(",", ".").replace("m", "").strip())
    e["echelle"] = m / px
    _sauver(e)
    return (f"Échelle : {m} m / {px} px = {e['echelle']:.5f} m par pixel.\nToutes les formes en mètres :\n"
            + "\n".join(_forme_texte(k, v, e["echelle"]) for k, v in e.get("formes", {}).items())
            + "\n(Attention à la perspective : ce qui est plus loin que la référence paraît plus petit.)")


def _dessiner(im, formes, f=1.0, ox=0, oy=0):
    from PIL import ImageDraw
    d = ImageDraw.Draw(im, "RGBA")
    for i, (nom, fo) in enumerate(formes.items()):
        c = TEINTES[i % len(TEINTES)]
        pts = [((a - ox) * f, (b - oy) * f) for a, b in fo["poly"]]
        d.polygon(pts, outline=c + (255,), fill=c + (40,))
        d.line(pts + pts[:1], fill=c + (255,), width=2)
        bx = fo["boite"]
        x, y = ((bx[0] + bx[2]) / 2 - ox) * f - 3.5 * len(nom) - 3, ((bx[1] + bx[3]) / 2 - oy) * f - 7
        d.rectangle([x, y, x + 7 * len(nom) + 6, y + 14], fill=(0, 0, 0, 190))
        d.text((x + 3, y + 1), nom, fill=c + (255,))


def image_formes(question=""):
    """Montre l'image avec toutes les formes tracées dessus, et leurs mesures."""
    from PIL import Image
    e = reference()
    if not e.get("formes"):
        return "Aucune forme tracée : utilise image_reperer."
    im = Image.open(e["image"]).convert("RGB")
    f = min(1024 / max(im.size), 1.0)
    im = im.resize((int(im.width * f), int(im.height * f)))
    _dessiner(im, e["formes"], f)
    im.save(GRILLE)
    b = io.BytesIO()
    im.save(b, "PNG")
    texte = "Formes tracées (dessinées en couleur sur l'image) :\n" + "\n".join(_forme_texte(k, v, e.get("echelle")) for k, v in e["formes"].items()) + f"\n(image : {GRILLE})"
    return {"texte": texte, "images": [base64.b64encode(b.getvalue()).decode()],
            "question": str(question).strip() or ("Chaque forme colorée porte un nom. Pour CHAQUE forme : colle-t-elle exactement à la partie "
                                                  "de l'objet dont elle porte le nom ? Réponds « nom : OK » ou « nom : FAUX, la vraie partie est vers x,y ». "
                                                  "Dis aussi quelles parties de l'objet n'ont pas encore de forme.")}


def blender_apercu(vue="trois-quarts"):
    """Image du modèle sous un angle : trois-quarts, face, arriere, droite, gauche, dessus, dessous."""
    vue = str(vue or "trois-quarts").lower().replace("é", "e").replace("è", "e").replace(" ", "-")
    _assurer()
    _envoyer(f"apercu({VUE!r}, {vue!r}, 800, 600)")
    ref = reference().get("image")
    texte, deux = f"Aperçu du modèle, vue {vue} (image : {VUE}).", bool(ref and os.path.exists(ref))
    if deux:                                          # une seule image : à gauche le modèle, à droite la photo (moins de mémoire)
        from PIL import Image
        a, b = Image.open(VUE).convert("RGB"), Image.open(ref).convert("RGB")
        a.thumbnail((640, 640)), b.thumbnail((640, 640))
        c = Image.new("RGB", (a.width + b.width + 10, max(a.height, b.height)), (255, 255, 255))
        c.paste(a, (0, 0)), c.paste(b, (a.width + 10, 0))
        c.save(VUE)
        texte += " À gauche le modèle, à droite la photo de référence."
    return {"texte": texte, "images": [_b64(VUE, 1280)],
            "question": (f"À GAUCHE : le modèle 3D actuel vu {vue}. À DROITE : la photo de l'objet à reproduire." if deux else f"Le modèle 3D vu {vue}.")
                        + " Liste précisément ce qui ne va pas : formes, proportions, positions, couleurs, parties manquantes ou en trop."}


def _lignes(t):
    return [x.strip(" -•*\t") for x in str(t or "").splitlines() if x.strip(" -•*\t")]


def _pas(n):
    for p in (5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000):
        if n / p <= 12:
            return p
    return 5000


def image_reference(zone="", question=""):
    """L'image à modéliser, avec une grille graduée en pixels. zone « x1,y1,x2,y2 » : zoom sur un morceau."""
    from PIL import Image, ImageDraw
    ref = reference()
    chemin = ref.get("image")
    if not chemin or not os.path.exists(chemin):
        raise RuntimeError("aucune image de référence : l'utilisateur doit en choisir une dans le réglage de l'outil Blender")
    im = Image.open(chemin).convert("RGB")
    W, H = im.size
    x1, y1, x2, y2 = 0, 0, W, H
    if str(zone or "").strip():
        try:
            x1, y1, x2, y2 = [int(float(v)) for v in str(zone).replace(";", ",").split(",")[:4]]
            x1, x2 = sorted((max(0, x1), min(W, x2)))
            y1, y2 = sorted((max(0, y1), min(H, y2)))
            if x2 - x1 < 8 or y2 - y1 < 8:
                raise ValueError
            im = im.crop((x1, y1, x2, y2))
        except ValueError:
            raise RuntimeError("zone : donne 4 nombres « x1,y1,x2,y2 » en pixels de l'image entière")
    f = min(1024 / max(im.size), 3.0)
    im = im.resize((max(1, int(im.width * f)), max(1, int(im.height * f))))
    if ref.get("formes"):
        _dessiner(im, ref["formes"], f, x1, y1)
    d = ImageDraw.Draw(im, "RGBA")
    pas = _pas(max(x2 - x1, y2 - y1))
    for v in range((x1 // pas + 1) * pas, x2, pas):
        X = (v - x1) * f
        d.line([(X, 0), (X, im.height)], fill=(255, 0, 80, 110), width=1)
        d.rectangle([X + 1, 0, X + 8 * len(str(v)) + 3, 12], fill=(0, 0, 0, 160))
        d.text((X + 2, 0), str(v), fill=(255, 255, 0, 255))
    for v in range((y1 // pas + 1) * pas, y2, pas):
        Y = (v - y1) * f
        d.line([(0, Y), (im.width, Y)], fill=(255, 0, 80, 110), width=1)
        d.rectangle([0, Y + 1, 8 * len(str(v)) + 3, Y + 13], fill=(0, 0, 0, 160))
        d.text((2, Y + 1), str(v), fill=(255, 255, 0, 255))
    im.save(GRILLE)
    b = io.BytesIO()
    im.save(b, "PNG")
    texte = (f"Image de référence de {W} x {H} pixels" + (f", zoom sur la zone {x1},{y1} à {x2},{y2}" if (x1, y1, x2, y2) != (0, 0, W, H) else "")
             + f". Grille : une ligne tous les {pas} pixels, les nombres jaunes sont les pixels de l'image entière (x en haut, y à gauche). "
             + (f"Mesure de référence donnée par l'utilisateur : « {ref['mesure']} ». " if ref.get("mesure") else "") + f"(image : {GRILLE})")
    qs = [q for q in _lignes(question) if q.rstrip().endswith("?")]   # seules les vraies questions sont posées à part
    if len(qs) > 1:                                   # plusieurs questions : posées en même temps
        return {"texte": texte, "images": [base64.b64encode(b.getvalue()).decode()],
                "questions": [q + " Réponds avec des nombres en pixels lus sur la grille." for q in qs[:4]]}
    return {"texte": texte, "images": [base64.b64encode(b.getvalue()).decode()],
            "question": (str(question).strip() or "Décris précisément l'objet : ses parties, leurs formes et couleurs, et pour chaque partie "
                         "sa position et sa taille en pixels (lis les nombres de la grille).")
                        + " Réponds avec des nombres en pixels lus sur la grille."}


def blender_rendu(nom="rendu"):
    """Fait un beau rendu de la scène en image PNG (dans Documents/Assistant IA - Blender)."""
    _assurer()
    os.makedirs(SORTIES, exist_ok=True)
    chemin = os.path.join(SORTIES, (str(nom).strip() or "rendu") + ".png")
    _envoyer(f"preparer_rendu()\nbpy.context.scene.render.filepath = {chemin!r}\nbpy.ops.render.render(write_still=True)")
    return f"Rendu enregistré : {chemin}"


EXPORTS = {"obj": "bpy.ops.wm.obj_export(filepath=F)", "stl": "bpy.ops.wm.stl_export(filepath=F)",
           "glb": "bpy.ops.export_scene.gltf(filepath=F)", "gltf": "bpy.ops.export_scene.gltf(filepath=F, export_format='GLTF_SEPARATE')",
           "fbx": "bpy.ops.export_scene.fbx(filepath=F)", "usd": "bpy.ops.wm.usd_export(filepath=F)", "ply": "bpy.ops.wm.ply_export(filepath=F)"}


def blender_exporter(format, nom="export"):
    """Exporte la scène (obj, stl, glb, gltf, fbx, usd, ply) dans Documents/Assistant IA - Blender."""
    f = str(format).lower().strip(". ")
    if f not in EXPORTS:
        raise RuntimeError("formats possibles : " + ", ".join(EXPORTS))
    _assurer()
    os.makedirs(SORTIES, exist_ok=True)
    chemin = os.path.join(SORTIES, f"{str(nom).strip() or 'export'}.{f}")
    _envoyer(f"import bpy\nF = {chemin!r}\n{EXPORTS[f]}")
    return f"Exporté : {chemin}"


def blender_enregistrer(chemin=""):
    """Enregistre le fichier .blend (au même endroit, ou à l'adresse donnée)."""
    _assurer()
    chemin = str(chemin or "").strip().strip('"')
    if not chemin:
        return _envoyer("import bpy, os\nif bpy.data.filepath:\n    bpy.ops.wm.save_mainfile()\n    print('Enregistré :', bpy.data.filepath)\n"
                        f"else:\n    os.makedirs({SORTIES!r}, exist_ok=True)\n    p = os.path.join({SORTIES!r}, 'scene.blend')\n"
                        "    bpy.ops.wm.save_as_mainfile(filepath=p)\n    print('Enregistré :', p)")
    return _envoyer(f"import bpy\nbpy.ops.wm.save_as_mainfile(filepath={chemin!r})\nprint('Enregistré :', {chemin!r})")


def garder_image(nom, donnees_b64):
    """Image de référence envoyée par la page : rangée dans %LOCALAPPDATA%\\AssistantIA\\blender."""
    os.makedirs(REFS, exist_ok=True)
    ext = os.path.splitext(str(nom))[1].lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
        ext = ".png"
    chemin = os.path.join(REFS, f"reference-{int(time.time())}{ext}")
    with open(chemin, "wb") as f:
        f.write(base64.b64decode(str(donnees_b64).split(",", 1)[-1]))
    from PIL import Image
    Image.open(chemin).verify()
    return chemin
