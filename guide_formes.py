"""Guide de modélisation en formes simples : l'IA découpe l'objet en pièces (forme, nombre, mesures, position),
le programme dessine une planche cotée (comme un guide de montage) avec la photo de référence dans un coin.
La planche s'affiche dans la fenêtre « Ce que fait l'IA » ; le texte sert ensuite à construire pièce par pièce."""
import base64
import io
import os
import re
import sys
import time

DOSSIER = os.path.expandvars(r"%LOCALAPPDATA%\AssistantIA\blender")
COULEURS = {"bois": (200, 135, 90), "chêne": (190, 140, 90), "noir": (60, 60, 66), "gris": (150, 160, 170), "métal": (150, 162, 175),
            "metal": (150, 162, 175), "acier": (150, 162, 175), "alu": (185, 192, 200), "blanc": (235, 235, 235), "rouge": (210, 70, 60),
            "bleu": (70, 120, 210), "vert": (80, 170, 100), "jaune": (235, 200, 70), "orange": (240, 140, 60), "marron": (130, 85, 55),
            "brun": (130, 85, 55), "verre": (170, 215, 235), "tissu": (160, 120, 170), "tuile": (180, 80, 60), "brique": (175, 90, 70),
            "béton": (170, 170, 165), "pierre": (160, 155, 145), "or": (220, 180, 70), "rose": (230, 140, 170), "violet": (140, 90, 190)}
FORMES = [("tore", ("tore", "anneau", "repose", "jante", "bague")), ("cone", ("cône", "cone", "pointe", "entonnoir")),
          ("sphere", ("sphère", "sphere", "boule", "bille", "dôme", "dome")), ("tube", ("tube", "tuyau", "barre ronde", "pied", "tige", "câble")),
          ("cylindre", ("cylindre", "disque", "rond", "roue", "pastille", "assise ronde")),
          ("boite", ("boîte", "boite", "cube", "pavé", "pave", "planche", "plaque", "panneau", "mur", "dalle", "rectangle")),
          ("toit", ("toit", "prisme", "pente", "triangle"))]


def _police(gras, taille):
    from PIL import ImageFont
    for f in (("arialbd.ttf", "segoeuib.ttf") if gras else ("arial.ttf", "segoeui.ttf")):
        try:
            return ImageFont.truetype(os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", f), taille)
        except OSError:
            pass
    return ImageFont.load_default()


def _couleur(t):
    m = re.search(r"#([0-9a-fA-F]{6})", t)
    if m:
        return tuple(int(m.group(1)[i:i + 2], 16) for i in (0, 2, 4))
    t = t.lower()
    for k, v in COULEURS.items():
        if re.search(r"\b" + k, t):
            return v
    return (170, 175, 185)


def _forme(t):
    t = t.lower()
    for f, mots in FORMES:
        if any(m in t for m in mots):
            return f
    return "boite"


def _nombre(t):
    for x in [y.strip() for y in str(t).split("|")]:
        m = (re.search(r"(?:^|[\s,(])(\d{1,2})\s*[x×](?=\s|,|$)", x) or re.search(r"[x×]\s*(\d{1,2})\b", x)
             or re.match(r"(\d{1,2})\s+[a-zàâéèêîôû]", x, re.I))
        if m:
            return max(1, int(m.group(1)))
    return 1


def _icone(d, cx, cy, forme, c, n):
    """Dessine la forme simple, ombrée, dans une case de 150 x 120 centrée sur (cx, cy)."""
    clair = tuple(min(255, int(v * 1.25 + 20)) for v in c)
    sombre = tuple(int(v * 0.62) for v in c)
    trait = (40, 40, 48)
    if forme == "cylindre":
        d.rectangle([cx - 55, cy - 12, cx + 55, cy + 12], fill=sombre)
        d.ellipse([cx - 55, cy + 2, cx + 55, cy + 22], fill=sombre, outline=trait)
        d.ellipse([cx - 55, cy - 22, cx + 55, cy - 2], fill=clair, outline=trait)
        d.line([cx - 55, cy - 12, cx - 55, cy + 12], fill=trait); d.line([cx + 55, cy - 12, cx + 55, cy + 12], fill=trait)
    elif forme == "tube":
        k = min(n, 4)
        for i in range(k):
            x = cx - (k - 1) * 14 + i * 28
            d.rectangle([x - 6, cy - 45, x + 6, cy + 45], fill=c, outline=trait)
            d.rectangle([x - 6, cy - 45, x - 2, cy + 45], fill=clair)
            d.ellipse([x - 6, cy - 49, x + 6, cy - 41], fill=clair, outline=trait)
    elif forme == "tore":
        d.ellipse([cx - 58, cy - 24, cx + 58, cy + 24], fill=c, outline=trait, width=2)
        d.ellipse([cx - 42, cy - 13, cx + 42, cy + 13], fill=(255, 255, 255), outline=trait, width=2)
        d.arc([cx - 58, cy - 24, cx + 58, cy + 24], 190, 350, fill=clair, width=4)
    elif forme == "sphere":
        d.ellipse([cx - 40, cy - 40, cx + 40, cy + 40], fill=c, outline=trait, width=2)
        d.ellipse([cx - 24, cy - 28, cx - 4, cy - 10], fill=clair)
    elif forme == "cone":
        d.polygon([(cx, cy - 48), (cx - 42, cy + 30), (cx + 42, cy + 30)], fill=c, outline=trait)
        d.polygon([(cx, cy - 48), (cx - 42, cy + 30), (cx - 14, cy + 34)], fill=clair)
        d.ellipse([cx - 42, cy + 22, cx + 42, cy + 40], fill=sombre, outline=trait)
    elif forme == "toit":
        d.polygon([(cx - 60, cy + 25), (cx - 20, cy - 35), (cx + 60, cy - 35), (cx + 20, cy + 25)], fill=c, outline=trait)
        d.polygon([(cx - 60, cy + 25), (cx - 20, cy - 35), (cx - 20, cy + 25)], fill=sombre, outline=trait)
    else:
        d.polygon([(cx - 50, cy - 15), (cx - 15, cy - 38), (cx + 55, cy - 38), (cx + 20, cy - 15)], fill=clair, outline=trait)
        d.polygon([(cx - 50, cy - 15), (cx + 20, cy - 15), (cx + 20, cy + 35), (cx - 50, cy + 35)], fill=c, outline=trait)
        d.polygon([(cx + 20, cy - 15), (cx + 55, cy - 38), (cx + 55, cy + 12), (cx + 20, cy + 35)], fill=sombre, outline=trait)


def _couper(d, texte, police, largeur):
    lignes, ligne = [], ""
    for mot in texte.split():
        essai = (ligne + " " + mot).strip()
        if d.textlength(essai, font=police) > largeur and ligne:
            lignes.append(ligne)
            ligne = mot
        else:
            ligne = essai
    return lignes + ([ligne] if ligne else [])


def dessiner(pieces, titre, reference=None):
    """pieces : liste de (nom, texte). Renvoie l'image PIL de la planche."""
    from PIL import Image, ImageDraw
    W, ent, haut_p = 1240, 130, 150
    H = max(ent + len(pieces) * haut_p + 40, 760)
    im = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([8, 8, W - 9, H - 9], outline=(20, 20, 20), width=3)
    d.text((W // 2, 44), "GUIDE DE MODÉLISATION EN FORMES SIMPLES", font=_police(True, 34), fill=(15, 15, 15), anchor="mm")
    d.text((W // 2, 88), titre[:90], font=_police(False, 21), fill=(60, 60, 60), anchor="mm")
    gras, fin, petit = _police(True, 21), _police(False, 17), _police(False, 14)
    for i, (nom, txt) in enumerate(pieces):
        y = ent + i * haut_p
        if i:
            d.line([40, y - 4, 820, y - 4], fill=(225, 225, 228))
        n = _nombre(txt + "|" + nom)
        _icone(d, 115, y + 66, _forme(nom + " " + txt), _couleur(txt + " " + nom), n)
        d.text((215, y + 12), f"{i + 1}. {nom.upper()}"[:42], font=gras, fill=(15, 15, 15))
        yy = y + 42
        for morceau in [m.strip() for m in re.split(r"[;,]\s*(?![^()]*\))", txt) if m.strip()][:6]:
            for l in _couper(d, "• " + morceau, fin, 590)[:2]:
                d.text((222, yy), l, font=fin, fill=(45, 45, 50))
                yy += 21
            if yy > y + haut_p - 18:
                break
    if reference and os.path.isfile(reference):
        r = Image.open(reference).convert("RGB")
        r.thumbnail((340, 340))
        x0, y0 = W - r.width - 40, ent + 6
        d.rectangle([x0 - 10, y0 - 34, x0 + r.width + 10, y0 + r.height + 10], outline=(20, 20, 20), width=2)
        d.text((x0, y0 - 28), "Référence", font=gras, fill=(15, 15, 15))
        im.paste(r, (x0, y0))
        d.text((x0, y0 + r.height + 18), f"{len(pieces)} sortes de pièces, {sum(_nombre(t + '|' + n) for n, t in pieces)} pièces en tout",
               font=petit, fill=(80, 80, 85))
    return im


def guide_formes(pieces, titre=""):
    """Outil de l'IA : une pièce par ligne « nom : forme, nombre, mesures, position, inclinaison, couleur »."""
    lignes = [x.strip(" -•*\t") for x in str(pieces or "").splitlines() if x.strip(" -•*\t")]
    liste = []
    for l in lignes[:14]:
        nom, _, reste = l.partition(":")
        liste.append((nom.strip() or "pièce", reste.strip() or nom.strip()))
    if not liste:
        return "Donne les pièces, une par ligne : nom : forme, nombre, mesures (mm ou m), position, inclinaison, couleur."
    try:
        import blender
        ref = (blender.reference() or {}).get("image")
    except Exception:
        ref = None
    im = dessiner(liste, titre or "Décomposition de l'objet en formes simples", ref)
    os.makedirs(DOSSIER, exist_ok=True)
    chemin = os.path.join(DOSSIER, "guide.png")
    im.save(chemin)
    eq = sys.modules.get("equipe")
    if eq and hasattr(eq, "_journal"):
        b = io.BytesIO()
        im.convert("RGB").save(b, "PNG")
        eq._journal("guide", texte=titre or "Guide de modélisation", image=base64.b64encode(b.getvalue()).decode(), t2=time.time())
    total = sum(_nombre(t + "|" + n) for n, t in liste)
    return (f"Guide dessiné : {len(liste)} sortes de pièces ({total} pièces en tout), affiché à l'utilisateur. "
            "Construis maintenant chaque pièce EXACTEMENT avec ces mesures (en mètres dans Blender : 360 mm = 0.36), "
            "par exemple avec « blender_parties » en reprenant ces lignes telles quelles.")
