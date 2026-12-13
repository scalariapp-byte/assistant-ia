"""Transforme l'icône vectorielle (ou adaptative) d'un APK en SVG, avec aapt2 : vector, group, path, adaptive-icon, inset, couleurs."""
import base64, re, subprocess, threading, zipfile

_local = threading.local()          # avoir(chemin) : fait venir un fichier dans le mini APK avant lecture


def _avoir(n):
    f = getattr(_local, "avoir", None)
    if f:
        f(n)

ATTR = re.compile(r'^\s*A: (?:[^:]*:)?(?:http://schemas\.android\.com/apk/res/android:)?(\w+)(?:\(0x[0-9a-f]+\))?=(.*)$')


def _cmd(aapt2, *args):
    try:
        return subprocess.run([aapt2, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60).stdout or ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def ressources(aapt2, apk):
    """id (0x7f...) -> liste de (config, valeur) : fichier res/... ou couleur #aarrggbb."""
    res, cur = {}, None
    for l in _cmd(aapt2, "dump", "resources", apk).splitlines():
        m = re.match(r"\s*resource (0x[0-9a-f]+) ", l)
        if m:
            cur = m.group(1)
            continue
        m = re.match(r"\s+\(([^)]*)\)\s+(.*)$", l)
        if cur and m:
            v = m.group(2)
            f = re.match(r"\(file\) (\S+)", v)
            c = re.search(r"#[0-9a-fA-F]{6,8}", v)
            r = re.search(r"@(0x[0-9a-f]+)", v)
            res.setdefault(cur, []).append((m.group(1), f.group(1) if f else (c.group(0) if c else (r.group(1) if r else None))))
    return res


def _choisir(res, rid, profondeur=0):
    """Meilleure valeur d'une ressource : fichier vectoriel / anydpi d'abord, puis la plus grande image."""
    vals = [v for c, v in res.get(rid, []) if v]
    if not vals or profondeur > 4:
        return None
    for v in vals:
        if v.startswith("0x"):
            return _choisir(res, v, profondeur + 1)
    fichiers = [v for v in vals if v.startswith("res/")]
    if fichiers:
        xml = [v for v in fichiers if v.endswith(".xml")]
        if xml:
            return sorted(xml, key=lambda v: ("anydpi" not in v, len(v)))[0]
        ordre = ["xxxhdpi", "xxhdpi", "xhdpi", "hdpi", "mdpi"]
        return sorted(fichiers, key=lambda v: next((i for i, k in enumerate(ordre) if k in v), 9))[0]
    return vals[0]


def _couleur(v, res):
    v = (v or "").strip()
    m = re.match(r"@(0x[0-9a-f]+)", v)
    if m:
        v = _choisir(res, m.group(1)) or ""
    m = re.fullmatch(r"#([0-9a-fA-F]{8})", v)
    if m:
        a, rgb = int(m.group(1)[:2], 16) / 255, m.group(1)[2:]
        return f"#{rgb}", round(a, 3)
    m = re.fullmatch(r"#([0-9a-fA-F]{6})", v)
    return (f"#{m.group(1)}", 1) if m else (None, 1)


def _num(v, d=0.0):
    m = re.match(r"-?[\d.]+(?:e-?\d+)?", (v or "").strip())
    return float(m.group(0)) if m else d


def _arbre(aapt2, apk, chemin):
    """Lignes de xmltree -> arbre [(nom, attrs, enfants)]."""
    racine = ("#", {}, [])
    pile = [(-1, racine)]
    _avoir(chemin)
    for l in _cmd(aapt2, "dump", "xmltree", "--file", chemin, apk).splitlines():
        ind = len(l) - len(l.lstrip())
        m = re.match(r"\s*E: (\S+)", l)
        if m:
            while pile and pile[-1][0] >= ind:
                pile.pop()
            n = (m.group(1).split(":")[-1], {}, [])
            pile[-1][1][2].append(n)
            pile.append((ind, n))
            continue
        m = ATTR.match(l)
        if m and len(pile) > 1:
            v = m.group(2)
            q = re.match(r'"(.*?)"(?: \(Raw:|$)', v)
            pile[-1][1][1][m.group(1)] = q.group(1) if q else v
    return racine[2][0] if racine[2] else None


def _vecteur(n, res):
    """Élément vector -> (viewBox w, h, contenu svg)."""
    w, h = _num(n[1].get("viewportWidth"), 24), _num(n[1].get("viewportHeight"), 24)

    def rendu(e):
        nom, a, enf = e
        if nom == "path":
            d = a.get("pathData", "")
            if not d:
                return ""
            fill, fa = _couleur(a.get("fillColor"), res)
            stroke, sa = _couleur(a.get("strokeColor"), res)
            if not fill and not stroke and any(x[0] == "attr" for x in enf):
                fill, fa = "#9e9e9e", 1            # dégradé : on met un gris neutre
            s = f'<path d="{d}" fill="{fill or "none"}"'
            if fill:
                s += f' fill-opacity="{round(fa * _num(a.get("fillAlpha"), 1), 3)}"'
                if a.get("fillType", "").lower() in ("evenodd", "1"):
                    s += ' fill-rule="evenodd"'
            if stroke:
                s += f' stroke="{stroke}" stroke-opacity="{round(sa * _num(a.get("strokeAlpha"), 1), 3)}" stroke-width="{_num(a.get("strokeWidth"), 1)}"'
            return s + "/>"
        if nom == "group":
            px, py = _num(a.get("pivotX")), _num(a.get("pivotY"))
            t = f'translate({_num(a.get("translateX")) + px},{_num(a.get("translateY")) + py}) rotate({_num(a.get("rotation"))}) scale({_num(a.get("scaleX"), 1)},{_num(a.get("scaleY"), 1)}) translate({-px},{-py})'
            return f'<g transform="{t}">' + "".join(rendu(x) for x in enf) + "</g>"
        return ""
    return w, h, "".join(rendu(x) for x in n[2])


def _calque(aapt2, apk, z, res, ref, taille):
    """Un calque (fond ou premier plan) en contenu SVG dans un carré taille x taille."""
    m = re.match(r"@(0x[0-9a-f]+)", ref or "")
    v = _choisir(res, m.group(1)) if m else ref
    if not v:
        return ""
    if v.startswith("#"):
        c, a = _couleur(v, res)
        return f'<rect width="{taille}" height="{taille}" fill="{c}" fill-opacity="{a}"/>' if c else ""
    if v.endswith((".png", ".webp", ".jpg")):
        try:
            _avoir(v)
            with zipfile.ZipFile(apk) as z0:
                b = base64.b64encode(z0.read(v)).decode()
        except KeyError:
            return ""
        return f'<image href="data:image/{"webp" if v.endswith(".webp") else "png"};base64,{b}" width="{taille}" height="{taille}"/>'
    if v.endswith(".xml"):
        n = _arbre(aapt2, apk, v)
        if not n:
            return ""
        if n[0] == "vector":
            w, h, c = _vecteur(n, res)
            return f'<svg viewBox="0 0 {w} {h}" width="{taille}" height="{taille}">{c}</svg>'
        if n[0] == "inset":
            i = n[1].get("inset", "0")
            p = _num(i) / 100 if "%" in i or "fraction" in i else 0
            dedans = _calque(aapt2, apk, z, res, n[1].get("drawable"), taille * (1 - 2 * p))
            return f'<g transform="translate({taille * p},{taille * p})">{dedans}</g>'
        if n[0] in ("layer-list",):
            return "".join(_calque(aapt2, apk, z, res, x[1].get("drawable"), taille) for x in n[2] if x[0] == "item")
        if n[0] == "bitmap":
            return _calque(aapt2, apk, z, res, n[1].get("src"), taille)
        if n[0] == "shape":
            for x in n[2]:
                if x[0] == "solid":
                    c, a = _couleur(x[1].get("color"), res)
                    if c:
                        return f'<rect width="{taille}" height="{taille}" fill="{c}" fill-opacity="{a}"/>'
    return ""


def svg(aapt2, apk, z, icone):
    """Chemin de l'icône (res/....xml) -> data URI SVG, ou None."""
    res = ressources(aapt2, apk)
    n = _arbre(aapt2, apk, icone)
    if not n:
        return None
    if n[0] == "adaptive-icon":
        fond = premier = ""
        for x in n[2]:
            ref = x[1].get("drawable") or next((y[1].get("drawable") or y[1].get("src") for y in x[2] if y[1].get("drawable") or y[1].get("src")), None)
            if x[0] == "background":
                fond = _calque(aapt2, apk, z, res, ref, 108)
            elif x[0] == "foreground":
                premier = _calque(aapt2, apk, z, res, ref, 108)
        if not (fond or premier):
            return None
        corps = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="18 18 72 72"><rect x="18" y="18" width="72" height="72" fill="#fff"/>{fond}{premier}</svg>'
    elif n[0] == "vector":
        w, h, c = _vecteur(n, res)
        if not c:
            return None
        corps = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">{c}</svg>'
    else:
        c = _calque(aapt2, apk, z, res, icone, 108)
        if not c:
            return None
        corps = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 108 108">{c}</svg>'
    return "data:image/svg+xml;base64," + base64.b64encode(corps.encode()).decode()
