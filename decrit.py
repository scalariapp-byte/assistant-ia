#!/usr/bin/env python3
"""Captures d'écran décrites à Claude par l'Assistant IA (hook PreToolUse de Claude Code, outil Read).
Quand Claude veut lire une image, l'app la lit à sa place, sans IA : texte de l'image (OCR tesseract, fra+eng),
d'abord les lignes qui parlent de la demande en cours, zones de l'écran, couleurs principales.
Une image décrite coûte quelques centaines de tokens au lieu de ~1 500, et Claude n'a pas à deviner le texte.
Si Claude a vraiment besoin de voir l'image (couleurs, mise en page), il la relit : la 2e lecture passe.
Seulement pour les conversations connectées à l'Assistant IA (ACCUEIL_CONNECTE).
"""
import json, os, re, subprocess, sys, time

IMAGES = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")
VUS = "/tmp/accueil-images-decrites.json"
MOTS_VIDES = set("le la les un une des de du et ou a à au aux en dans sur pour par que qui quoi est sont ce cet cette ces je tu il on fait faire met mettre plus pas ne se sa son ses mon ma mes ton ta tes avec quand comme mais donc".split())


def demande_en_cours(transcript):
    """Mots de la dernière demande de l'utilisateur (pour mettre en avant ce qui intéresse Claude)."""
    try:
        with open(transcript, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 400_000))
            lignes = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return set()
    for l in reversed(lignes):
        try:
            d = json.loads(l)
        except ValueError:
            continue
        c = (d.get("message") or {}).get("content")
        if d.get("type") == "user" and isinstance(c, str):
            c = re.sub(r"<guide>.*?</guide>", "", c, flags=re.S)
            return {m for m in re.findall(r"[\wàâäéèêëîïôöùûüç]{4,}", c.lower()) if m not in MOTS_VIDES}
    return set()


def ocr(chemin):
    try:
        r = subprocess.run(["tesseract", chemin, "-", "-l", "fra+eng", "--psm", "3", "tsv"], capture_output=True, text=True, timeout=25)
    except (OSError, subprocess.TimeoutExpired):
        return [], 0, 0
    lignes, L, H = {}, 0, 0
    for l in r.stdout.splitlines()[1:]:
        c = l.split("\t")
        if len(c) < 12:
            continue
        if c[0] == "1":
            L, H = int(c[8]), int(c[9])
        if c[11].strip() and float(c[10] or -1) > 55:
            k = (c[2], c[3], c[4])
            x = lignes.setdefault(k, {"mots": [], "x": int(c[6]), "y": int(c[7])})
            x["mots"].append(c[11].strip())
    return [v for v in lignes.values() if len(" ".join(v["mots"])) > 1], L, H


def couleurs(chemin):
    try:
        import gi
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf
        p = GdkPixbuf.Pixbuf.new_from_file_at_scale(chemin, 48, 48, True)
        px, n, rs = p.get_pixels(), p.get_n_channels(), p.get_rowstride()
        from collections import Counter
        c = Counter()
        for y in range(p.get_height()):
            for x in range(p.get_width()):
                i = y * rs + x * n
                c[tuple(v // 32 * 32 + 16 for v in px[i:i + 3])] += 1
        return ["#%02x%02x%02x" % k for k, _ in c.most_common(4)]
    except Exception:
        return []


def zone(x, y, L, H):
    return ("haut" if y < H / 3 else "milieu" if y < 2 * H / 3 else "bas") + "-" + ("gauche" if x < L / 3 else "centre" if x < 2 * L / 3 else "droite")


def decrire(chemin, mots):
    lignes, L, H = ocr(chemin)
    t = [f"[APP] Image décrite par l'Assistant IA (au lieu de l'envoyer) : {os.path.basename(chemin)}" + (f", {L}×{H}" if L else "")]
    if lignes:
        lignes.sort(key=lambda v: (v["y"] // 12, v["x"]))
        txt = lambda v: " ".join(v["mots"])
        utiles = [v for v in lignes if mots & set(re.findall(r"[\wàâäéèêëîïôöùûüç]{4,}", txt(v).lower()))]
        if utiles:
            t.append("Lignes liées à la demande : " + " | ".join(f"{txt(v)} ({zone(v['x'], v['y'], L, H)})" for v in utiles[:12]))
        par_zone = {}
        for v in lignes:
            par_zone.setdefault(zone(v["x"], v["y"], L, H), []).append(txt(v))
        tout = "\n".join(f"- {z} : " + " | ".join(ls)[:400] for z, ls in par_zone.items())
        t.append("Texte de l'écran par zone :\n" + tout[:2200])
    else:
        t.append("Aucun texte lisible dans l'image.")
    c = couleurs(chemin)
    if c:
        t.append("Couleurs principales : " + ", ".join(c))
    t.append("Si tu dois vraiment voir l'image (mise en page, couleurs, dessin), relis le même fichier : il sera envoyé.")
    return "\n".join(t)


def main():
    try:
        e = json.load(sys.stdin) or {}
    except ValueError:
        return 0
    chemin = (e.get("tool_input") or {}).get("file_path") or ""
    if not os.environ.get("ACCUEIL_CONNECTE") or not chemin.lower().endswith(IMAGES) or not os.path.isfile(chemin):
        return 0
    try:
        vus = json.load(open(VUS))
    except (OSError, ValueError):
        vus = {}
    cle = f"{chemin}:{int(os.path.getmtime(chemin))}"
    if time.time() - vus.get(cle, 0) < 600:          # 2e lecture : Claude veut vraiment voir l'image
        return 0
    vus = {k: v for k, v in vus.items() if time.time() - v < 3600}
    vus[cle] = time.time()
    with open(VUS, "w") as f:
        json.dump(vus, f)
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": decrire(chemin, demande_en_cours(e.get("transcript_path", "")))}}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
