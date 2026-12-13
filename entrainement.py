"""L'école des IA pour la 3D.
- Bibliothèque : tes modèles 3D (obj, stl, glb, fbx, blend…). Blender les analyse : vraies mesures, « photo », silhouettes.
- Entraînement tout seul : l'IA refait un modèle de la bibliothèque à partir de sa photo, le programme compare avec le vrai
  (taille et forme vues de face, de trois-quarts et de côté) et donne une note. L'IA tire des leçons de ses écarts (cerveau)
  et garde le code de ses meilleurs essais (recettes), qu'elle réutilise ensuite dans les vraies missions.
- File d'images : des images à modéliser seule, l'une après l'autre ; chaque résultat est enregistré (.blend et .glb)."""
import base64
import json
import os
import re
import shutil
import subprocess
import threading
import time

ICI = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.expandvars(r"%LOCALAPPDATA%\AssistantIA\exemples")
HISTO = os.path.join(BASE, "historique.json")
FILE = os.path.join(BASE, "file.json")
RESULTATS = os.path.join(os.path.expanduser("~"), "Documents", "Assistant IA - Blender", "Fait seul")
FORMATS = (".obj", ".stl", ".glb", ".gltf", ".fbx", ".blend", ".ply", ".usd", ".usdz")
SANS_FENETRE = 0x08000000
ETAT = {"actif": False, "etape": "", "item": "", "depuis": 0, "modele": "", "yeux": ""}
_stop = threading.Event()
_verrou = threading.Lock()


def _lire(f, defaut):
    try:
        with open(f, encoding="utf-8") as g:
            return json.load(g)
    except (OSError, ValueError):
        return defaut


def _ecrire(f, v):
    os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f, "w", encoding="utf-8") as g:
        json.dump(v, g, ensure_ascii=False, indent=1)


# ---------- bibliothèque ----------
def exemples():
    out = []
    if not os.path.isdir(BASE):
        return out
    for d in sorted(os.listdir(BASE)):
        m = _lire(os.path.join(BASE, d, "exemple.json"), None)
        if m:
            m["dossier"] = os.path.join(BASE, d)
            out.append(m)
    return out


def _analyser(fichier, dossier):
    import blender
    r = subprocess.run([blender._blender(), "-b", "--factory-startup", "--python", os.path.join(ICI, "analyse_3d.py"), "--", fichier, dossier],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900, creationflags=SANS_FENETRE)
    if "ANALYSE OK" not in r.stdout:
        lignes = [l for l in (r.stdout + r.stderr).splitlines() if "Error" in l or "rror:" in l]
        raise RuntimeError("Blender n'a pas pu lire ce fichier : " + (" ".join(lignes[-3:]) or "erreur inconnue")[:300])


def importer(nom, donnees_b64, etiquette=""):
    ext = os.path.splitext(str(nom))[1].lower()
    if ext not in FORMATS:
        raise RuntimeError("formats acceptés : " + ", ".join(FORMATS))
    i = f"{int(time.time() * 1000)}"
    dossier = os.path.join(BASE, i)
    os.makedirs(dossier)
    fichier = os.path.join(dossier, "modele" + ext)
    try:
        with open(fichier, "wb") as f:
            f.write(base64.b64decode(str(donnees_b64).split(",", 1)[-1]))
        _analyser(fichier, dossier)
    except Exception:
        shutil.rmtree(dossier, ignore_errors=True)
        raise
    etiquette = str(etiquette or "").strip() or re.sub(r"[_\-.]+", " ", os.path.splitext(os.path.basename(nom))[0]).strip()
    _ecrire(os.path.join(dossier, "exemple.json"), {"id": i, "nom": os.path.basename(nom), "etiquette": etiquette[:60],
                                                    "infos": _lire(os.path.join(dossier, "infos.json"), {}),
                                                    "essais": 0, "meilleur": None, "date": time.strftime("%Y-%m-%d")})
    return i


def supprimer(i):
    if re.fullmatch(r"\d+", str(i)):
        shutil.rmtree(os.path.join(BASE, str(i)), ignore_errors=True)


def renommer(i, etiquette):
    f = os.path.join(BASE, str(i), "exemple.json")
    m = _lire(f, None)
    if m:
        m["etiquette"] = str(etiquette).strip()[:60]
        _ecrire(f, m)


# ---------- note : comparer l'essai de l'IA au vrai modèle ----------
def _masque(chemin):
    import numpy as np
    from PIL import Image
    return np.asarray(Image.open(chemin).convert("RGBA"))[:, :, 3] > 20


def noter(dossier):
    """Compare la scène de Blender (l'essai) au vrai modèle de l'exemple. Renvoie la note et les écarts mesurés."""
    import blender
    vrai = _lire(os.path.join(dossier, "infos.json"), {})
    essai = json.loads(blender._envoyer("resume()").strip().splitlines()[-1])
    blender._envoyer(f"silhouettes({os.path.join(dossier, 'essai')!r})")
    formes = {}
    for v in ("face", "trois-quarts", "droite"):
        a, b = _masque(os.path.join(dossier, f"vrai_{v}.png")), _masque(os.path.join(dossier, f"essai_{v}.png"))
        formes[v] = float((a & b).sum() / max(1, (a | b).sum()))
    ecarts, notes_taille = [], []
    for nom, x, y in zip(("largeur", "profondeur", "hauteur"), vrai.get("ensemble", [0, 0, 0]), essai.get("ensemble", [0, 0, 0])):
        if x > 1e-4:
            e = (y - x) / x
            notes_taille.append(max(0.0, 1 - abs(e)))
            ecarts.append(f"{nom} : vraie {x:.2f} m, la tienne {y:.2f} m ({e * 100:+.0f} %)")
    forme = sum(formes.values()) / len(formes)
    taille = sum(notes_taille) / len(notes_taille) if notes_taille else 0
    nb_v, nb_e = len(vrai.get("objets", [])), len(essai.get("objets", []))
    return {"note": round(100 * (0.6 * forme + 0.4 * taille)), "forme": round(100 * forme), "taille": round(100 * taille),
            "vues": {k: round(100 * v) for k, v in formes.items()}, "ecarts": ecarts, "pieces": [nb_v, nb_e]}


# ---------- ce que les missions réutilisent ----------
def _mots(t):
    return {m for m in re.findall(r"[a-zàâçéèêëîïôûùüÿœ0-9]{3,}", str(t).lower())}


def consigne(mission):
    """Exemples de la bibliothèque qui ressemblent à la mission : vraies mesures + recette qui a marché."""
    m, out = _mots(mission), []
    for e in exemples():
        if not (m & _mots(e["etiquette"])):
            continue
        inf = e.get("infos") or {}
        t = f"Exemple réel « {e['etiquette']} » : {' x '.join(f'{v:.2f}' for v in inf.get('ensemble', []))} m (largeur x profondeur x hauteur)"
        parts = [f"{o['nom']} {' x '.join(f'{v:.2f}' for v in o['taille'])} m" for o in inf.get("objets", [])[:10]]
        if parts:
            t += " ; pièces : " + ", ".join(parts)
        rec = os.path.join(e["dossier"], "recette.py")
        if os.path.exists(rec) and e.get("meilleur"):
            t += f"\nTon meilleur code pour cet objet (note {e['meilleur']}/100), à reprendre et améliorer :\n```python\n" + open(rec, encoding="utf-8").read()[:2500] + "\n```"
        out.append(t)
    return ("\n\nModèles 3D réels de ta bibliothèque (vraies proportions, pour être réaliste) :\n" + "\n\n".join(out[:3])) if out else ""


# ---------- file d'images à faire seule ----------
def file_liste():
    return _lire(FILE, [])


def file_ajouter(nom, donnees_b64, mesure):
    import blender
    chemin = blender.garder_image(nom, donnees_b64)
    with _verrou:
        f = file_liste()
        f.append({"id": f"{int(time.time() * 1000)}", "nom": os.path.basename(str(nom)), "image": chemin, "mesure": str(mesure or "")[:200],
                  "etat": "en attente", "resultat": ""})
        _ecrire(FILE, f)


def file_retirer(i):
    with _verrou:
        _ecrire(FILE, [x for x in file_liste() if x["id"] != i])


def _file_maj(i, **k):
    with _verrou:
        f = file_liste()
        for x in f:
            if x["id"] == i:
                x.update(k)
        _ecrire(FILE, f)


def historique():
    return _lire(HISTO, [])


# ---------- la boucle ----------
def _b64(chemin):
    try:
        import base64
        return base64.b64encode(open(chemin, "rb").read()).decode()
    except OSError:
        return None


def _une_mission(equipe, agent, image, mesure, mission, trace):
    import blender
    blender._assurer()
    blender._envoyer("exec(open(r'%s', encoding='utf-8').read(), globals())\nvider_scene()" % os.path.join(ICI, "blender_aide.py"))
    o = [{"id": "o", "type": "appli", "appli": "blender", "image": image, "mesure": mesure, "voyeur": agent.get("yeux", ""),
          "nom": "", "url": "", "connecteur": "", "cible": ""}]
    blender.configurer(image, mesure, agent.get("yeux", ""))
    equipe._trace_codes = trace
    try:
        def note(t):
            if _stop.is_set():
                raise InterruptedError
            ETAT.update(etape=str(t)[:160])
        return equipe._parler(agent, "Tu es Modeleur 3D. Réponds en français.", mission, o, False, note)
    finally:
        equipe._trace_codes = None


def _boucle(agent):
    import blender
    import cerveau
    import equipe
    while not _stop.is_set():
        attente = [x for x in file_liste() if x["etat"] == "en attente"]
        if attente:                                                   # d'abord tes images
            x = attente[0]
            ETAT.update(item="Image : " + x["nom"], depuis=time.time(), etape="démarrage")
            equipe._journal("etape", texte="Nouvelle image à modéliser : " + x["nom"])
            _file_maj(x["id"], etat="en cours")
            try:
                rep = _une_mission(equipe, agent, x["image"], x["mesure"], "Modélise en 3D l'objet de l'image, le plus fidèlement possible.", [])
                os.makedirs(RESULTATS, exist_ok=True)
                base = os.path.join(RESULTATS, re.sub(r"[^\w\- ]", "_", os.path.splitext(x["nom"])[0]) + "-" + x["id"][-5:])
                blender._envoyer(f"import bpy\nbpy.ops.wm.save_as_mainfile(filepath={base + '.blend'!r}, copy=True)\n"
                                 f"bpy.ops.export_scene.gltf(filepath={base + '.glb'!r})")
                _file_maj(x["id"], etat="fait", resultat=base + ".blend", reponse=str(rep)[:1500])
            except InterruptedError:
                _file_maj(x["id"], etat="en attente")
                break
            except Exception as e:
                _file_maj(x["id"], etat="erreur", resultat=str(e)[:300])
            continue
        ex = exemples()
        if not ex:
            ETAT.update(etape="Rien à faire : ajoute des modèles 3D ou des images.", item="")
            break
        e = min(ex, key=lambda x: (x.get("essais", 0), x.get("meilleur") or 0))   # l'exemple le moins travaillé
        inf = e.get("infos") or {}
        haut = (inf.get("ensemble") or [0, 0, 1])[2]
        ETAT.update(item="Exercice : " + e["etiquette"], depuis=time.time(), etape="démarrage")
        equipe._journal("etape", texte=f"Nouvel exercice : refaire « {e['etiquette']} » depuis sa photo", image=_b64(os.path.join(e["dossier"], "photo.png")))
        trace, t0 = [], time.time()
        try:
            _une_mission(equipe, agent, os.path.join(e["dossier"], "photo.png"), f"l'objet entier fait {haut:.2f} m de haut",
                         f"Exercice : modélise en 3D l'objet de l'image (c'est un(e) {e['etiquette']}), le plus fidèlement possible.", trace)
            if _stop.is_set():
                break
            ETAT.update(etape="correction : comparaison avec le vrai modèle")
            n = noter(e["dossier"])
        except InterruptedError:
            break
        except Exception as err:
            if _stop.is_set():
                break
            n = {"note": 0, "forme": 0, "taille": 0, "vues": {}, "ecarts": [f"l'essai a échoué : {str(err)[:200]}"], "pieces": [0, 0]}
        duree = round(time.time() - t0)
        h = historique()
        h.append({"date": time.strftime("%Y-%m-%d %H:%M"), "exemple": e["id"], "etiquette": e["etiquette"], "note": n["note"],
                  "forme": n["forme"], "taille": n["taille"], "duree": duree, "modele": agent["modele"]})
        _ecrire(HISTO, h[-500:])
        m = _lire(os.path.join(e["dossier"], "exemple.json"), {})
        m["essais"] = m.get("essais", 0) + 1
        if n["note"] > (m.get("meilleur") or 0) and trace:              # meilleur essai : on garde son code (recette)
            m["meilleur"] = n["note"]
            with open(os.path.join(e["dossier"], "recette.py"), "w", encoding="utf-8") as f:
                f.write("\n\n".join(trace)[-8000:])
        _ecrire(os.path.join(e["dossier"], "exemple.json"), m)
        ETAT.update(etape=f"note {n['note']}/100 : le cerveau tire des leçons")
        equipe._journal("note", texte=f"Note : {n['note']}/100 (forme {n['forme']}, tailles {n['taille']}) en {round(duree / 60)} min", ecarts=n.get("ecarts", [])[:8])
        try:                                                          # leçons tirées des écarts mesurés
            r = equipe._simple(agent["modele"], "Tu tires des leçons d'un exercice de modélisation 3D. Réponds en français, sans introduction.",
                               f"Exercice : refaire un(e) {e['etiquette']} depuis une photo. Note {n['note']}/100 "
                               f"(forme {n['forme']}, taille {n['taille']}). Ressemblance de la silhouette par vue : {n['vues']}. "
                               f"Écarts : {'; '.join(n['ecarts'])}. Pièces : vrai modèle {n['pieces'][0]}, le tien {n['pieces'][1]}.\n"
                               "Écris 1 ou 2 leçons COURTES et concrètes pour faire mieux la prochaine fois (une par ligne, commençant par "
                               "« - »), basées seulement sur ces écarts. Si la note est bonne et qu'il n'y a rien à corriger, écris RIEN.")
            for l in r.splitlines():
                if l.strip().startswith(("-", "•")) and "RIEN" not in l:
                    cerveau.ajouter(l, "blender", agent["modele"])
        except (OSError, ValueError, KeyError):
            pass
        equipe._liberer()
    ETAT.update(actif=False)
    if ETAT["etape"].startswith(("note", "correction", "démarrage")) or _stop.is_set():
        ETAT["etape"] = "Arrêté."


def demarrer(modele, yeux=""):
    if ETAT["actif"]:
        return
    _stop.clear()
    agent = {"id": "ecole", "nom": "Modeleur", "modele": modele, "yeux": yeux, "aides": 3, "role": "Modélise des objets 3D dans Blender."}
    ETAT.update(actif=True, modele=modele, yeux=yeux, etape="démarrage", item="")
    threading.Thread(target=_boucle, args=(agent,), daemon=True).start()


def arreter():
    _stop.set()
    ETAT["etape"] = "arrêt demandé : il finit l'étape en cours…"
