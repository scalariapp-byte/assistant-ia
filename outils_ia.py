#!/usr/bin/env python3
"""Outils que les IA de l'équipe peuvent utiliser : Internet, un site précis, SolidWorks, les programmes du PC.

Utilisé de deux façons :
- par equipe.py pour les IA locales (Ollama « tools ») ;
- en ligne de commande par Claude : py -X utf8 outils_ia.py <outil> '{"param": "valeur"}'
"""
import html
import json
import os
import re
import ssl
import sys
import urllib.parse
import urllib.request

try:                                            # certificats à jour (le Python du PC n'a pas les bons)
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    CTX = ssl.create_default_context()
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"


# ---------- Internet ----------
def _get(url, donnees=None, timeout=20):
    req = urllib.request.Request(url, data=donnees, headers={"User-Agent": UA, "Accept-Language": "fr-FR,fr;q=0.9"})
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        brut = r.read(3_000_000)
        enc = r.headers.get_content_charset() or "utf-8"
    return brut.decode(enc, errors="replace")


def _texte(h):
    h = re.sub(r"(?is)<(script|style|noscript|svg|head)[^>]*>.*?</\1>", " ", h)
    h = re.sub(r"(?i)<br\s*/?>|</(p|div|li|h\d|tr)>", "\n", h)
    t = html.unescape(re.sub(r"<[^>]+>", " ", h))
    t = re.sub(r"[ \t\r\f\v]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n", t).strip()


def chercher_web(requete):
    h = _get("https://lite.duckduckgo.com/lite/", urllib.parse.urlencode({"q": requete, "kl": "fr-fr"}).encode())
    res = []
    for m in re.finditer(r"(?s)href=\"([^\"]+)\" class='result-link'>(.*?)</a>.*?class='result-snippet'>(.*?)</td>", h):
        res.append(f"- {_texte(m[2])}\n  {html.unescape(m[1])}\n  {_texte(m[3])}")
        if len(res) == 6:
            break
    return "\n".join(res) or "Aucun résultat."


def lire_page(url, sites=None):
    if not re.match(r"^https?://", url):
        url = urllib.parse.urljoin(sites[0], url) if sites else "https://" + url
    hotes = [urllib.parse.urlparse(s).hostname for s in sites or []]
    if sites and urllib.parse.urlparse(url).hostname not in hotes:
        return f"Refusé : cette IA n'a le droit de lire que {', '.join(hotes)}."
    t = _texte(_get(url))
    return t[:6000] + ("\n[… page coupée]" if len(t) > 6000 else "")


# ---------- SolidWorks (API COM, SolidWorks doit être installé) ----------
def _sw(lancer=True):
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    try:
        return win32com.client.GetActiveObject("SldWorks.Application")
    except Exception:
        if not lancer:
            return None
        sw = win32com.client.Dispatch("SldWorks.Application")
        sw.Visible = True
        return sw


def _doc():
    sw = _sw()
    d = sw.ActiveDoc
    if d is None:
        raise ValueError("aucun document ouvert dans SolidWorks (utilise sw_ouvrir d'abord)")
    return d


def _v(obj, nom):
    """SolidWorks par COM : sans argument, Python confond parfois méthode et valeur ; on essaie les deux."""
    import pythoncom
    import pywintypes
    import win32com.client
    try:
        x = getattr(obj, nom)
        return x() if callable(x) else x
    except pywintypes.com_error:
        ole = obj._oleobj_
        r = ole.Invoke(ole.GetIDsOfNames(nom), 0, pythoncom.DISPATCH_METHOD, True)
        return win32com.client.Dispatch(r) if type(r).__name__ == "PyIDispatch" else r


TYPES = {1: "pièce", 2: "assemblage", 3: "mise en plan"}


def sw_etat():
    sw = _sw(lancer=False)
    if sw is None:
        return "SolidWorks n'est pas ouvert."
    d = sw.ActiveDoc
    if d is None:
        return "SolidWorks est ouvert, aucun document actif."
    return f"Document actif : {_v(d, 'GetTitle')} ({TYPES.get(_v(d, 'GetType'), '?')})\nFichier : {_v(d, 'GetPathName') or 'pas encore enregistré'}"


def sw_ouvrir(chemin):
    if not os.path.exists(chemin):
        return f"Fichier introuvable : {chemin}"
    t = {".sldprt": 1, ".sldasm": 2, ".slddrw": 3}.get(os.path.splitext(chemin)[1].lower())
    if not t:
        return "Il faut un fichier .sldprt, .sldasm ou .slddrw."
    d = _sw().OpenDoc(chemin, t)
    return f"Ouvert : {_v(d, 'GetTitle')}" if d else "SolidWorks n'a pas pu ouvrir le fichier."


def sw_proprietes():
    d = _doc()
    cpm = d.Extension.CustomPropertyManager("")
    noms = _v(cpm, 'GetNames') or ()
    return "\n".join(f"- {n} : {cpm.Get(n)}" for n in noms) or "Aucune propriété personnalisée."


def sw_masse():
    d = _doc()
    if _v(d, 'GetType') == 3:
        return "La masse se calcule sur une pièce ou un assemblage, pas une mise en plan."
    import pythoncom
    from win32com.client import VARIANT
    st = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
    v = d.Extension.GetMassProperties2(1, st, False)    # [cx, cy, cz, volume m³, surface m², masse kg, …]
    if not v:
        return "SolidWorks n'a pas pu calculer la masse."
    return f"Masse : {v[5] * 1000:.2f} g\nVolume : {v[3] * 1e9:.1f} mm³\nSurface : {v[4] * 1e6:.1f} mm²\nCentre de gravité : {v[0] * 1000:.2f} ; {v[1] * 1000:.2f} ; {v[2] * 1000:.2f} mm"


def sw_cotes():
    d = _doc()
    res, f = [], _v(d, 'FirstFeature')
    while f is not None and len(res) < 60:
        dd = _v(f, 'GetFirstDisplayDimension')
        while dd is not None:
            dim = _v(dd, 'GetDimension')
            if dim is not None:
                ligne = f"- {'@'.join(str(_v(dim, 'FullName')).split('@')[:2])} = {_v(dim, 'SystemValue') * 1000:g} mm"
                if ligne not in res:
                    res.append(ligne)
            dd = f.GetNextDisplayDimension(dd)
        f = _v(f, 'GetNextFeature')
    return "\n".join(res) or "Aucune cote trouvée."


def sw_cote(nom, valeur_mm=None):
    d = _doc()
    p = d.Parameter(nom)
    if p is None:
        return f"Cote « {nom} » introuvable (format : D1@Esquisse1)."
    if valeur_mm in (None, ""):
        return f"{nom} = {p.SystemValue * 1000:g} mm"
    p.SystemValue = float(valeur_mm) / 1000
    _v(d, 'EditRebuild3')
    return f"{nom} mise à {float(valeur_mm):g} mm, pièce reconstruite."


def sw_exporter(format):
    d = _doc()
    f = str(format).lower().strip(". ")
    if f not in ("pdf", "step", "stl", "dxf", "png", "jpg"):
        return "Formats possibles : pdf, step, stl, dxf, png, jpg."
    base = _v(d, 'GetPathName')
    if not base:
        return "Enregistre d'abord le document dans SolidWorks."
    sortie = os.path.splitext(base)[0] + "." + f
    err = d.SaveAs3(sortie, 0, 2)
    return f"Exporté : {sortie}" if not err else f"Échec de l'export (code {err})."


def sw_reconstruire():
    _doc().EditRebuild3()
    return "Document reconstruit."


# ---------- Programmes du PC ----------
def ouvrir(chemin):
    chemin = os.path.expandvars(os.path.expanduser(chemin))
    os.startfile(chemin)
    return f"Ouvert : {chemin}"


# nom : (fonction, description, paramètres {nom: (description, obligatoire)})
OUTILS = {
    "chercher_web": (chercher_web, "Cherche sur Internet et renvoie les 6 premiers résultats (titre, lien, résumé).", {"requete": ("ce qu'il faut chercher", True)}),
    "lire_page": (lire_page, "Lit le texte d'une page web.", {"url": ("adresse de la page", True)}),
    "lire_site": (None, "Lit une page du site autorisé.", {"chemin": ("page du site, ex. / ou /contact", True)}),
    "sw_etat": (sw_etat, "Dit si SolidWorks est ouvert et quel document est actif.", {}),
    "sw_ouvrir": (sw_ouvrir, "Ouvre un fichier SolidWorks (.sldprt, .sldasm, .slddrw).", {"chemin": ("chemin complet du fichier", True)}),
    "sw_proprietes": (sw_proprietes, "Liste les propriétés personnalisées du document actif.", {}),
    "sw_masse": (sw_masse, "Donne la masse, le volume et la surface du document actif.", {}),
    "sw_cotes": (sw_cotes, "Liste toutes les cotes du document actif avec leur nom exact et leur valeur.", {}),
    "sw_cote": (sw_cote, "Lit une cote, ou la change si valeur_mm est donnée, puis reconstruit.", {"nom": ("nom exact de la cote (donné par sw_cotes), ex. D1@Esquisse1", True), "valeur_mm": ("nouvelle valeur en mm (vide = juste lire)", False)}),
    "sw_exporter": (sw_exporter, "Exporte le document actif à côté du fichier (pdf, step, stl, dxf, png, jpg).", {"format": ("pdf, step, stl, dxf, png ou jpg", True)}),
    "sw_reconstruire": (sw_reconstruire, "Reconstruit le document actif.", {}),
    "ouvrir": (ouvrir, "Ouvre un programme, un fichier ou un dossier du PC.", {"chemin": ("chemin ou nom du programme", True)}),
    # ---------- Tester une appli comme un humain (testeur.py) ----------
    "ecran": ("ecran", "Prend une capture de l'appli à tester et te la montre. À faire au début et après chaque action pour voir le résultat.", {}),
    "cliquer": ("cliquer", "Clique à une position de la dernière capture (en pixels sur l'image).", {"x": ("position horizontale en pixels", True), "y": ("position verticale en pixels", True)}),
    "double_clic": ("double_clic", "Double-clique à une position de la dernière capture.", {"x": ("position horizontale en pixels", True), "y": ("position verticale en pixels", True)}),
    "taper": ("taper", "Tape du texte dans le champ qui a le focus (clique d'abord dans le champ).", {"texte": ("le texte à taper", True)}),
    "touche": ("touche", "Appuie sur une touche : entree, echap, tab, retour, effacer, haut, bas, gauche, droite, accueil, suppr, espace.", {"nom": ("nom de la touche", True)}),
    "defiler": ("defiler", "Fait défiler la page vers le bas ou le haut.", {"direction": ("bas ou haut", True)}),
    # ---------- Tester par le texte, sans capture (lecteur.py) ----------
    "voir": ("lecteur.voir", "Lit l'appli à tester : la liste numérotée de ses boutons, champs et textes. À faire au début.", {}),
    "appuyer": ("lecteur.appuyer", "Appuie sur l'élément numéro N (bouton, case, onglet, lien…). Renvoie la nouvelle liste.", {"numero": ("numéro de l'élément dans la liste", True)}),
    "ecrire": ("lecteur.ecrire", "Remplace le contenu du champ numéro N par ce texte (texte vide = effacer). Renvoie la nouvelle liste.", {"numero": ("numéro du champ", True), "texte": ("le texte à écrire", True)}),
    "appuyer_touche": ("lecteur.appuyer_touche", "Appuie sur une touche : entree, echap, tab, retour, effacer, haut, bas, gauche, droite, accueil, suppr, espace.", {"nom": ("nom de la touche", True)}),
    "faire_defiler": ("lecteur.faire_defiler", "Fait défiler vers le bas ou le haut.", {"direction": ("bas ou haut", True)}),
    # ---------- Navigateur des IA (navigateur.py) : Google, sites… où l'utilisateur s'est connecté lui-même ----------
    "page_aller": ("navigateur.aller", "Va à une adresse dans le navigateur des IA (l'utilisateur y est déjà connecté à ses comptes : Gmail, Agenda, Drive…). Renvoie le texte de la page et ses éléments numérotés.", {"url": ("adresse, ex. mail.google.com", True)}),
    "page_lire": ("navigateur.lire", "Relit la page ouverte : texte et éléments numérotés (liens, boutons, champs).", {}),
    "page_cliquer": ("navigateur.cliquer", "Clique sur l'élément numéro N de la page.", {"numero": ("numéro de l'élément", True)}),
    "page_ecrire": ("navigateur.ecrire", "Remplace le contenu du champ numéro N par ce texte.", {"numero": ("numéro du champ", True), "texte": ("le texte", True)}),
    "page_touche": ("navigateur.touche", "Appuie sur une touche dans la page : entree, echap, tab, retour, haut, bas, gauche, droite, suppr, espace.", {"nom": ("nom de la touche", True)}),
    "page_defiler": ("navigateur.defiler", "Fait défiler la page vers le bas ou le haut.", {"direction": ("bas ou haut", True)}),
    "page_retour": ("navigateur.retour", "Revient à la page précédente.", {}),
    # ---------- Blender (blender.py + blender_pont.py) ----------
    "blender_ouvrir": ("blender.blender_ouvrir", "Prépare Blender (caché, l'utilisateur voit l'aperçu dans l'app), éventuellement sur un fichier .blend.", {"fichier": ("chemin d'un .blend, ou vide", False)}),
    "blender_etat": ("blender.blender_etat", "Liste les objets de la scène Blender (nom, type, position, taille, matériaux).", {}),
    "blender_python": ("blender.blender_python", "Exécute du Python dans Blender (module bpy) pour créer ou modifier la scène. Utilise print() pour voir des résultats. " + __import__("blender").AIDE, {"code": ("code Python", True)}),
    "blender_apercu": ("blender.blender_apercu", "Regarde le modèle sous un angle pour vérifier (et le comparer à l'image de référence s'il y en a une).", {"vue": ("trois-quarts, face, arriere, droite, gauche, dessus ou dessous", False)}),
    "image_reference": ("blender.image_reference", "Regarde l'image à modéliser, avec une grille en pixels pour mesurer. zone « x1,y1,x2,y2 » pour zoomer sur un détail.", {"zone": ("x1,y1,x2,y2 en pixels, ou vide pour toute l'image", False), "question": ("ce que tu veux savoir ; plusieurs questions sur des lignes séparées sont posées en même temps", False)}),
    "image_reperer": ("blender.image_reperer", "Trace la forme EXACTE (au pixel près) de parties de l'image : donne pour chacune un point bien au MILIEU de la partie ; la forme suit les bords de la couleur. Renvoie les positions et tailles en pixels (et en mètres si l'échelle est faite).", {"points": ("une ligne par partie : « nom : x, y »", True), "tolerance": ("écart de couleur accepté, 60 par défaut (plus petit si la zone déborde)", False)}),
    "image_forme": ("blender.image_forme", "Trace une forme à la main sur l'image : rectangle « x1,y1,x2,y2 » ou coins « x,y x,y x,y … ».", {"nom": ("nom de la partie", True), "points": ("les coordonnées en pixels", True)}),
    "image_echelle": ("blender.image_echelle", "Calcule l'échelle (mètres par pixel) à partir d'une forme tracée dont on connaît la vraie taille, puis donne toutes les formes en mètres.", {"nom": ("nom de la forme de référence", True), "cote": ("hauteur ou largeur", True), "metres": ("sa vraie taille en mètres", True)}),
    "image_formes": ("blender.image_formes", "Montre l'image avec toutes les formes tracées dessus (pour vérifier qu'elles collent) et leurs mesures.", {"question": ("question sur les formes, ou vide", False)}),
    "guide_formes": ("guide_formes.guide_formes", "Dessine le guide de modélisation : l'objet découpé en formes simples (cylindre, boîte, tore, sphère, cône, tube…) avec leurs mesures, montré à l'utilisateur. À faire AVANT de construire.", {"pieces": ("une pièce par ligne : nom : forme, nombre (ex. 4x), mesures en mm, position, inclinaison, couleur", True), "titre": ("ex. Décomposition géométrique du tabouret", False)}),
    "blender_rendu": ("blender.blender_rendu", "Fait un beau rendu de la scène en image PNG (ajoute caméra et lumières si besoin).", {"nom": ("nom du fichier image", False)}),
    "blender_exporter": ("blender.blender_exporter", "Exporte la scène : obj, stl, glb, gltf, fbx, usd ou ply.", {"format": ("format", True), "nom": ("nom du fichier", False)}),
    "blender_enregistrer": ("blender.blender_enregistrer", "Enregistre le fichier .blend.", {"chemin": ("chemin, ou vide pour le même fichier", False)}),
    # ---------- Aides (gérés par equipe.py : la même IA, plusieurs demandes en même temps) ----------
    # ---------- Dossier d'essai (essai.py) ----------
    "essai_ecrire": ("essai.ecrire", "Crée ou remplace un fichier du dossier d'essai. Donne le fichier ENTIER.", {"fichier": ("nom, ex. index.html", True), "contenu": ("le contenu complet du fichier", True)}),
    "essai_remplacer": ("essai.remplacer", "Change un morceau d'un fichier du dossier d'essai, sans tout réécrire.", {"fichier": ("nom du fichier", True), "ancien": ("le texte exact à remplacer, une seule fois dans le fichier", True), "nouveau": ("le nouveau texte", True)}),
    "essai_lire": ("essai.lire", "Lit un fichier du dossier d'essai.", {"fichier": ("nom du fichier", True)}),
    "essai_liste": ("essai.liste", "Liste les fichiers du dossier d'essai.", {}),
    "essai_tester": ("essai.tester", "Ouvre la page du dossier d'essai et donne les erreurs et le texte affiché.", {"fichier": ("nom de la page, index.html par défaut", False)}),
    "retenir": (None, "Note dans ton cerveau une leçon pour les prochaines missions : une erreur à ne plus faire, ou une astuce qui a marché. Courte et utile.", {"lecon": ("la leçon, en une phrase", True)}),
    "diviser": (None, "Fait faire plusieurs tâches indépendantes EN MÊME TEMPS par tes aides (plus rapide). Renvoie toutes les réponses.", {"taches": ("les tâches, une par ligne, chacune complète et précise", True), "contexte": ("ce que toutes les aides doivent savoir", False)}),
    "blender_parties": (None, "Construit plusieurs parties du modèle Blender EN MÊME TEMPS : tes aides écrivent le code de chaque partie, puis il est exécuté.", {"parties": ("une partie par ligne : nom : forme, mesures en mètres, position (x, y, z du centre), couleur", True), "contexte": ("infos communes : échelle, taille de l'ensemble, style", False)}),
    "attendre": ("attendre", "Attend quelques secondes (chargement).", {"secondes": ("nombre de secondes, 1 à 30", True)}),
}
GROUPES = {
    "web": ["chercher_web", "lire_page"],
    "site": ["lire_site"],
    "solidworks": ["sw_etat", "sw_ouvrir", "sw_proprietes", "sw_masse", "sw_cotes", "sw_cote", "sw_exporter", "sw_reconstruire"],
    "programmes": ["ouvrir"],
    "testeur": ["ecran", "cliquer", "double_clic", "taper", "touche", "defiler", "attendre"],
    "navigateur": ["page_aller", "page_lire", "page_cliquer", "page_ecrire", "page_touche", "page_defiler", "page_retour"],
    "blender": ["blender_ouvrir", "blender_etat", "blender_python", "blender_apercu", "image_reference", "image_reperer", "image_forme", "image_echelle", "image_formes", "guide_formes", "blender_rendu", "blender_exporter", "blender_enregistrer"],
    "essai": ["essai_ecrire", "essai_remplacer", "essai_lire", "essai_liste", "essai_tester"],
    "testeur_texte": ["voir", "appuyer", "ecrire", "appuyer_touche", "faire_defiler", "attendre"],
}


def schema(nom, desc=None):
    f, d, params = OUTILS[nom]
    return {"type": "function", "function": {"name": nom, "description": desc or d, "parameters": {
        "type": "object", "properties": {p: {"type": "string", "description": v[0]} for p, v in params.items()},
        "required": [p for p, v in params.items() if v[1]]}}}


def appeler(nom, args, sites=None):
    args = {k: v for k, v in (args or {}).items() if k in OUTILS.get(nom, (0, 0, {}))[2]}
    try:
        if nom == "lire_site":
            return lire_page(args.get("chemin") or "/", sites=sites or ["https://example.com"])
        f = OUTILS[nom][0]
        if isinstance(f, str):                 # outils de testeur.py / lecteur.py (chargés seulement si on s'en sert)
            import importlib
            mod, _, fn = f.rpartition(".")
            r = getattr(importlib.import_module(mod or "testeur"), fn)(**args)
            return r if isinstance(r, dict) else str(r)
        return str(f(**args))[:8000]
    except Exception as e:                     # l'IA lit l'erreur et peut réessayer autrement
        return f"Erreur : {str(e)[:1500]}"


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in OUTILS or sys.argv[1] in ("lire_site",):
        print("Outils : " + ", ".join(n for n in OUTILS if n != "lire_site"))
        sys.exit(1)
    r = appeler(sys.argv[1], json.loads(sys.argv[2]) if len(sys.argv) > 2 else {})
    print(r["texte"] + " Regarde l'image avec l'outil Read." if isinstance(r, dict) else r)
