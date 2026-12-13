# Fonctions d'aide chargées dans Blender par blender_pont.py : les IA s'en servent dans « blender_python ».
# Unités : mètres. Z vers le haut. Le devant de l'objet regarde vers -Y (la vue « face »).
import math

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

COULEURS = {"blanc": "#f2f2f2", "noir": "#111111", "gris": "#808080", "rouge": "#d42a2a", "vert": "#3a9d3a", "bleu": "#2a5bd4",
            "jaune": "#f2d22a", "orange": "#f28a1e", "marron": "#6b4423", "bois": "#a0703c", "rose": "#f29ab8", "violet": "#7d3cb5",
            "beige": "#d9c7a3", "argent": "#c0c0c8", "or": "#d4af37", "verre": "#cfe8f0", "beton": "#9a9a96", "cuivre": "#b87333"}


def _scene():
    return bpy.context.scene


def _lin(c):
    """Couleur « #rrggbb », nom (« rouge ») ou (r, g, b) 0-1 -> couleur linéaire RGBA."""
    if isinstance(c, str):
        c = COULEURS.get(c.lower().strip(), c).lstrip("#")
        c = tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))
        c = tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)
    c = tuple(c)
    return c + (1.0,) if len(c) == 3 else c


def _objet(nom, bm):
    me = bpy.data.meshes.new(nom)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(nom, me)
    _scene().collection.objects.link(ob)
    return ob


def _placer(ob, pos, rot):
    ob.location = Vector(pos)
    ob.rotation_euler = Euler([math.radians(a) for a in rot])
    return ob


def o(nom):
    """L'objet qui porte ce nom."""
    return bpy.data.objects[nom]


def boite(nom, largeur, profondeur, hauteur, pos=(0, 0, 0), rot=(0, 0, 0), biseau_=0):
    """Pavé centré sur pos (largeur en X, profondeur en Y, hauteur en Z). rot en degrés."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((largeur, profondeur, hauteur, 1)))
    ob = _placer(_objet(nom, bm), pos, rot)
    return biseau(ob, biseau_) if biseau_ else ob


def cylindre(nom, rayon, hauteur, pos=(0, 0, 0), rot=(0, 0, 0), cotes=48, biseau_=0):
    """Cylindre d'axe Z centré sur pos."""
    return cone(nom, rayon, rayon, hauteur, pos, rot, cotes, biseau_)


def cone(nom, rayon_bas, rayon_haut, hauteur, pos=(0, 0, 0), rot=(0, 0, 0), cotes=48, biseau_=0):
    """Cône ou cône tronqué d'axe Z centré sur pos (rayon_haut=0 : pointe)."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=cotes, radius1=rayon_bas, radius2=rayon_haut, depth=hauteur)
    ob = _placer(_objet(nom, bm), pos, rot)
    lisse_cotes(ob)
    return biseau(ob, biseau_) if biseau_ else ob


def sphere(nom, rayon, pos=(0, 0, 0), echelle=(1, 1, 1), rot=(0, 0, 0)):
    """Sphère (échelle différente par axe = ellipsoïde, ex. (1, 1, 0.6))."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=24, radius=rayon)
    bmesh.ops.scale(bm, vec=Vector(echelle), verts=bm.verts)
    ob = _placer(_objet(nom, bm), pos, rot)
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def _tourner(nom, bm, cotes):
    bmesh.ops.spin(bm, geom=bm.verts[:] + bm.edges[:], cent=(0, 0, 0), axis=(0, 0, 1), angle=2 * math.pi, steps=cotes, use_merge=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    ob = _objet(nom, bm)
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def tourner_profil(nom, points, pos=(0, 0, 0), rot=(0, 0, 0), cotes=64):
    """Objet de révolution (vase, bouteille, pied de lampe, roue…) : points = [(rayon, z), …] de bas en haut, tournés
    autour de l'axe Z. Commence et finis par un rayon 0 pour fermer le fond et le haut."""
    bm = bmesh.new()
    vs = [bm.verts.new((r, 0, z)) for r, z in points]
    for a, b in zip(vs, vs[1:]):
        bm.edges.new((a, b))
    return _placer(_tourner(nom, bm, cotes), pos, rot)


def tore(nom, grand_rayon, petit_rayon, pos=(0, 0, 0), rot=(0, 0, 0)):
    """Anneau (bouée, pneu, poignée ronde) d'axe Z."""
    bm = bmesh.new()
    vs = [bm.verts.new((grand_rayon + petit_rayon * math.cos(a), 0, petit_rayon * math.sin(a)))
          for a in (2 * math.pi * i / 24 for i in range(24))]
    for i in range(24):
        bm.edges.new((vs[i], vs[(i + 1) % 24]))
    return _placer(_tourner(nom, bm, 64), pos, rot)


def extruder(nom, points, epaisseur, pos=(0, 0, 0), rot=(0, 0, 0), plan="face"):
    """Silhouette 2D épaissie. plan « face » : points = [(x, z), …] vus de face, épaisseur vers Y.
    plan « dessus » : points = [(x, y), …] vus de dessus, épaisseur vers Z (posé sur z=0)."""
    bm, e = bmesh.new(), epaisseur
    if plan == "dessus":
        bas = [bm.verts.new((x, y, 0)) for x, y in points]
        haut = [bm.verts.new((x, y, e)) for x, y in points]
    else:
        bas = [bm.verts.new((x, -e / 2, z)) for x, z in points]
        haut = [bm.verts.new((x, e / 2, z)) for x, z in points]
    bm.faces.new(bas)
    bm.faces.new(list(reversed(haut)))
    n = len(points)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bas[i], bas[j], haut[j], haut[i]))
    return _placer(_objet(nom, bm), pos, rot)


def _maj():
    bpy.context.view_layer.update()


def _en_maillage(ob):
    _maj()
    nom = ob.name
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    nouv = bpy.data.objects.new(ob.name, me)
    nouv.matrix_world = ob.matrix_world.copy()
    _scene().collection.objects.link(nouv)
    data = ob.data
    bpy.data.objects.remove(ob)
    if data and data.users == 0:
        bpy.data.curves.remove(data)
    nouv.name = nom
    return nouv


def tube(nom, points, rayon, ferme=False):
    """Tuyau / fil / poignée / armature qui passe par des points 3D [(x, y, z), …], arrondi entre les points."""
    cu = bpy.data.curves.new(nom, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = rayon, 6, True
    sp = cu.splines.new("NURBS")
    sp.points.add(len(points) - 1)
    for p, (x, y, z) in zip(sp.points, points):
        p.co = (x, y, z, 1)
    sp.use_endpoint_u, sp.use_cyclic_u, sp.order_u = not ferme, ferme, min(4, len(points))
    sp.resolution_u = 16
    ob = bpy.data.objects.new(nom, cu)
    _scene().collection.objects.link(ob)
    ob = _en_maillage(ob)
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def texte3d(nom, texte, taille=0.2, epaisseur=0.02, pos=(0, 0, 0), rot=(90, 0, 0)):
    """Texte en relief (par défaut debout, lisible de face)."""
    cu = bpy.data.curves.new(nom, "FONT")
    cu.body, cu.size, cu.extrude, cu.align_x = texte, taille, epaisseur / 2, "CENTER"
    ob = bpy.data.objects.new(nom, cu)
    _scene().collection.objects.link(ob)
    _placer(ob, pos, rot)
    return _en_maillage(ob)


# ---------- modificateurs ----------
def appliquer(ob):
    """Rend définitifs les modificateurs de l'objet (biseau, lissage, miroir…)."""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ancien = ob.data
    ob.modifiers.clear()
    ob.data = me
    if ancien.users == 0:
        bpy.data.meshes.remove(ancien)
    return ob


def biseau(ob, largeur, segments=3):
    """Arrondit les arêtes vives (largeur en mètres)."""
    m = ob.modifiers.new("Biseau", "BEVEL")
    m.width, m.segments, m.limit_method = largeur, segments, "ANGLE"
    return ob


def lisser(ob, niveaux=2):
    """Surface douce et arrondie (subdivision), pour les formes organiques."""
    m = ob.modifiers.new("Lissage", "SUBSURF")
    m.levels = m.render_levels = niveaux
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def lisse_cotes(ob, angle=35):
    """Ombrage doux sur les faces courbes en gardant les arêtes nettes."""
    for p in ob.data.polygons:
        p.use_smooth = True
    try:
        ob.data.set_sharp_from_angle(angle=math.radians(angle))
    except (AttributeError, TypeError):
        pass
    return ob


def miroir(ob, axe="X", centre=None):
    """Symétrie de l'objet par rapport à son origine (ou au centre d'un autre objet). Pour faire les deux côtés d'un coup."""
    m = ob.modifiers.new("Miroir", "MIRROR")
    m.use_axis = [a in axe.upper() for a in "XYZ"]
    m.use_clip, m.use_mirror_merge = True, True
    if centre is not None:
        m.mirror_object = centre
    return ob


def repeter(ob, nombre, decalage=(1, 0, 0)):
    """Copies alignées (marches, lattes, dents) : decalage en mètres entre deux copies."""
    m = ob.modifiers.new("Repetition", "ARRAY")
    m.count, m.use_relative_offset, m.use_constant_offset = nombre, False, True
    m.constant_offset_displacement = decalage
    return ob


def repeter_cercle(ob, nombre, centre=(0, 0, 0)):
    """Copies tout autour de l'axe Z passant par centre (pieds de table, rayons de roue…). Renvoie la liste des objets."""
    _maj()
    objs, c = [ob], Vector(centre)
    for i in range(1, nombre):
        n = ob.copy()
        n.data = ob.data.copy()
        rot = Matrix.Translation(c) @ Matrix.Rotation(2 * math.pi * i / nombre, 4, "Z") @ Matrix.Translation(-c)
        n.matrix_world = rot @ ob.matrix_world
        n.name = f"{ob.name}.{i + 1}"
        _scene().collection.objects.link(n)
        objs.append(n)
    return objs


def epaisseur(ob, e):
    """Donne une épaisseur à une surface (coque, tôle, tissu)."""
    m = ob.modifiers.new("Epaisseur", "SOLIDIFY")
    m.thickness = e
    return ob


def effiler(ob, facteur=0.5, axe="Z"):
    """Rétrécit l'objet le long d'un axe (facteur > 0 : plus fin en haut)."""
    m = ob.modifiers.new("Effiler", "SIMPLE_DEFORM")
    m.deform_method, m.factor, m.deform_axis = "TAPER", facteur, axe.upper()
    return ob


def courber(ob, angle=45, axe="Z"):
    """Plie l'objet (angle en degrés)."""
    m = ob.modifiers.new("Courber", "SIMPLE_DEFORM")
    m.deform_method, m.angle, m.deform_axis = "BEND", math.radians(angle), axe.upper()
    return ob


def _booleen(ob, outil, op, garder):
    m = ob.modifiers.new("Booleen", "BOOLEAN")
    m.operation, m.object = op, outil
    appliquer(ob)
    if garder:
        outil.hide_render = outil.hide_viewport = True
    else:
        bpy.data.objects.remove(outil)
    return ob


def percer(ob, outil, garder=False):
    """Creuse l'objet avec la forme de l'outil (trou, fenêtre, encoche). L'outil est supprimé ensuite."""
    return _booleen(ob, outil, "DIFFERENCE", garder)


def unir(ob, outil, garder=False):
    """Fusionne l'outil dans l'objet (une seule pièce sans faces cachées à l'intérieur)."""
    return _booleen(ob, outil, "UNION", garder)


def intersecter(ob, outil, garder=False):
    """Ne garde que la partie commune aux deux formes."""
    return _booleen(ob, outil, "INTERSECT", garder)


def joindre(objs, nom=None):
    """Réunit plusieurs objets en un seul (garde leurs matériaux)."""
    objs = [x for x in objs if x.type == "MESH"]
    with bpy.context.temp_override(active_object=objs[0], object=objs[0], selected_objects=objs, selected_editable_objects=objs):
        bpy.ops.object.join()
    if nom:
        objs[0].name = nom
    return objs[0]


def materiau(ob, couleur="gris", metal=0.0, rugosite=0.5, transparence=0.0, lumiere=0.0, nom=None):
    """Couleur et aspect : couleur = « #rrggbb », un nom (rouge, bois, verre, argent…) ou (r, g, b).
    metal 0-1, rugosite 0 (miroir) - 1 (mat), transparence 0-1 (verre : 1), lumiere > 0 : l'objet éclaire."""
    c = _lin(couleur)
    m = bpy.data.materials.new(nom or f"{ob.name}_mat")
    try:
        m.use_nodes = True
    except AttributeError:
        pass
    m.diffuse_color = c[:3] + (1 - transparence * 0.7,)
    m.metallic, m.roughness = metal, rugosite
    p = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if m.node_tree else None
    if p:
        for k, v in (("Base Color", c), ("Metallic", metal), ("Roughness", rugosite), ("Transmission Weight", transparence)):
            if k in p.inputs:
                p.inputs[k].default_value = v
        if lumiere and "Emission Color" in p.inputs:
            p.inputs["Emission Color"].default_value = c
            p.inputs["Emission Strength"].default_value = lumiere
    ob.data.materials.clear()
    ob.data.materials.append(m)
    return ob


def vider_scene():
    """Supprime tous les objets (scène vide)."""
    for x in list(bpy.data.objects):
        bpy.data.objects.remove(x)


def _boite_englobante(objs):
    _maj()
    pts = [x.matrix_world @ Vector(c) for x in objs for c in x.bound_box]
    if not pts:
        return Vector((0, 0, 0)), Vector((1, 1, 1))
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def _visibles():
    return [x for x in _scene().objects if x.type in ("MESH", "CURVE", "SURFACE", "META", "FONT")
            and not x.name.startswith("IA_") and x.visible_get() and not x.hide_render]


def poser_au_sol():
    """Remonte ou descend tout pour que le bas de l'ensemble touche le sol (z = 0)."""
    mn, _ = _boite_englobante(_visibles())
    for x in _scene().objects:
        if x.parent is None and x.type not in ("CAMERA", "LIGHT"):
            x.location.z -= mn.z


def mesures():
    """Affiche la taille de chaque objet et de l'ensemble (en mètres)."""
    for x in _visibles():
        mn, mx = _boite_englobante([x])
        print(f"{x.name} : {mx.x - mn.x:.3f} x {mx.y - mn.y:.3f} x {mx.z - mn.z:.3f} m, de z={mn.z:.3f} à z={mx.z:.3f}")
    mn, mx = _boite_englobante(_visibles())
    print(f"ENSEMBLE : largeur {mx.x - mn.x:.3f}, profondeur {mx.y - mn.y:.3f}, hauteur {mx.z - mn.z:.3f} m")


VUES = {"trois-quarts": (1, -1.3, 0.8), "face": (0, -1, 0), "arriere": (0, 1, 0), "droite": (1, 0, 0),
        "gauche": (-1, 0, 0), "cote": (1, 0, 0), "dessus": (0, -0.0001, 1), "dessous": (0, -0.0001, -1)}


def _camera(nom, vue, w, h):
    objs = _visibles()
    mn, mx = _boite_englobante(objs)
    centre, taille = (mn + mx) / 2, mx - mn
    r = max(taille.length / 2, 0.01)
    d = Vector(VUES.get(vue, VUES["trois-quarts"])).normalized()
    cd = bpy.data.cameras.new(nom)
    cam = bpy.data.objects.new(nom, cd)
    _scene().collection.objects.link(cam)
    cd.clip_start, cd.clip_end = r / 1000, r * 100
    if vue in ("trois-quarts", None):
        cd.lens = 50
        cam.location = centre + d * r * 3.4
    else:                                       # vues de face, côté, dessus : sans perspective, pour comparer les proportions
        cd.type = "ORTHO"
        larg, haut = {"face": (0, 2), "arriere": (0, 2), "dessus": (0, 1), "dessous": (0, 1)}.get(vue, (1, 2))
        larg, haut = taille[larg], taille[haut]
        cd.ortho_scale = max(larg, haut * w / h) * 1.15 + 1e-3
        cam.location = centre + d * r * 4
    cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
    return cam


def apercu(chemin, vue="trois-quarts", w=640, h=480):
    """Image rapide (moteur Workbench) de la scène, cadrée automatiquement, enregistrée en PNG."""
    sc, rd = _scene(), _scene().render
    garde = (sc.camera, rd.engine, rd.resolution_x, rd.resolution_y, rd.resolution_percentage, rd.filepath,
             rd.image_settings.file_format, rd.film_transparent)
    sh = sc.display.shading
    garde_sh = (sh.light, sh.color_type, sh.show_shadows, sh.show_cavity)
    for m in bpy.data.materials:                # la couleur des nœuds -> couleur d'affichage (si l'IA a fait ses matériaux elle-même)
        if m.node_tree and tuple(m.diffuse_color)[:3] == (0.800000011920929, 0.800000011920929, 0.800000011920929):
            p = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if p and "Base Color" in p.inputs:
                m.diffuse_color = tuple(p.inputs["Base Color"].default_value)
    cam = _camera("IA_apercu", vue, w, h)
    try:
        sc.camera = cam
        rd.engine, rd.resolution_x, rd.resolution_y, rd.resolution_percentage = "BLENDER_WORKBENCH", w, h, 100
        rd.filepath, rd.image_settings.file_format, rd.film_transparent = chemin, "PNG", False
        sh.light, sh.color_type, sh.show_shadows, sh.show_cavity = "STUDIO", "MATERIAL", True, True
        bpy.ops.render.render(write_still=True)
    finally:
        cd = cam.data
        bpy.data.objects.remove(cam)
        bpy.data.cameras.remove(cd)
        (sc.camera, rd.engine, rd.resolution_x, rd.resolution_y, rd.resolution_percentage, rd.filepath,
         rd.image_settings.file_format, rd.film_transparent) = garde
        sh.light, sh.color_type, sh.show_shadows, sh.show_cavity = garde_sh
    return chemin


def preparer_rendu():
    """Avant un vrai rendu : ajoute caméra et lumières si la scène n'en a pas."""
    sc = _scene()
    if not sc.camera:
        cam = _camera("Camera", "trois-quarts", sc.render.resolution_x, sc.render.resolution_y)
        cam.name = cam.data.name = "Camera"
        sc.camera = cam
    if not any(x.type == "LIGHT" for x in sc.objects):
        mn, mx = _boite_englobante(_visibles())
        for nom, typ, pos, force in (("Soleil", "SUN", (2, -3, 5), 3.0), ("Lumiere_douce", "AREA", (-3, -2, 3), 300.0)):
            l = bpy.data.lights.new(nom, typ)
            l.energy = force * (1 if typ == "SUN" else max(1, (mx - mn).length ** 2))
            ob = bpy.data.objects.new(nom, l)
            sc.collection.objects.link(ob)
            ob.location = (mn + mx) / 2 + Vector(pos) * max(1, (mx - mn).length / 2)
            ob.rotation_euler = ((mn + mx) / 2 - ob.location).to_track_quat("-Z", "Y").to_euler()
    if sc.world is None:
        sc.world = bpy.data.worlds.new("Monde")
    sc.world.color = (0.05, 0.05, 0.06)


# ---------- Entraînement : comparer un modèle à un vrai modèle 3D ----------
def silhouettes(prefixe, vues=("face", "trois-quarts", "droite"), w=320, h=240):
    """Rend la forme de la scène (fond transparent) sous plusieurs angles : prefixe_vue.png. Sert à noter un modèle."""
    sc, rd = _scene(), _scene().render
    garde = (sc.camera, rd.engine, rd.resolution_x, rd.resolution_y, rd.resolution_percentage, rd.filepath, rd.film_transparent,
             rd.image_settings.file_format, rd.image_settings.color_mode)
    try:
        rd.engine, rd.resolution_x, rd.resolution_y, rd.resolution_percentage = "BLENDER_WORKBENCH", w, h, 100
        rd.film_transparent, rd.image_settings.file_format, rd.image_settings.color_mode = True, "PNG", "RGBA"
        for v in vues:
            cam = _camera("IA_silhouette", v, w, h)
            sc.camera = cam
            rd.filepath = f"{prefixe}_{v}.png"
            bpy.ops.render.render(write_still=True)
            cd = cam.data
            bpy.data.objects.remove(cam)
            bpy.data.cameras.remove(cd)
    finally:
        (sc.camera, rd.engine, rd.resolution_x, rd.resolution_y, rd.resolution_percentage, rd.filepath, rd.film_transparent,
         rd.image_settings.file_format, rd.image_settings.color_mode) = garde


def resume():
    """Les mesures de la scène en JSON (taille de l'ensemble et de chaque objet)."""
    import json as _j
    objs = _visibles()
    mn, mx = _boite_englobante(objs)
    out = {"ensemble": [round(v, 4) for v in (mx - mn)], "objets": []}
    for x in objs[:60]:
        a, b = _boite_englobante([x])
        mats = [m.name for m in getattr(x.data, "materials", []) if m] if x.data else []
        coul = []
        for m in getattr(x.data, "materials", []) or []:
            if m:
                c = m.diffuse_color
                coul.append("#%02x%02x%02x" % tuple(int(max(0, min(1, v)) ** (1 / 2.2) * 255) for v in c[:3]))
        out["objets"].append({"nom": x.name, "taille": [round(v, 4) for v in (b - a)], "centre": [round(v, 4) for v in (a + b) / 2],
                              "materiaux": mats, "couleurs": coul, "modificateurs": [m.type for m in x.modifiers]})
    print(_j.dumps(out, ensure_ascii=False))
    return out
