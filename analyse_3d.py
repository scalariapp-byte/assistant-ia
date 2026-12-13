# Lancé par entrainement.py : blender -b --factory-startup --python analyse_3d.py -- fichier dossier
# Importe un modèle 3D, le pose au sol, enregistre ses mesures (infos.json), une « photo » (photo.png) et ses silhouettes.
import json
import os
import sys

import bpy

ICI = os.path.dirname(os.path.abspath(__file__))
ESPACE = {"bpy": bpy, "__name__": "__ia__"}
exec(compile(open(os.path.join(ICI, "blender_aide.py"), encoding="utf-8").read(), "blender_aide.py", "exec"), ESPACE)
fichier, dossier = sys.argv[sys.argv.index("--") + 1:][:2]
ext = os.path.splitext(fichier)[1].lower()
ESPACE["vider_scene"]()
if ext == ".blend":
    with bpy.data.libraries.load(fichier) as (src, dst):
        dst.objects = list(src.objects)
    for o in dst.objects:
        if o is not None and o.type in ("MESH", "CURVE", "SURFACE", "META", "FONT"):
            bpy.context.scene.collection.objects.link(o)
else:
    {".obj": lambda: bpy.ops.wm.obj_import(filepath=fichier), ".stl": lambda: bpy.ops.wm.stl_import(filepath=fichier),
     ".glb": lambda: bpy.ops.import_scene.gltf(filepath=fichier), ".gltf": lambda: bpy.ops.import_scene.gltf(filepath=fichier),
     ".fbx": lambda: bpy.ops.import_scene.fbx(filepath=fichier), ".ply": lambda: bpy.ops.wm.ply_import(filepath=fichier),
     ".usd": lambda: bpy.ops.wm.usd_import(filepath=fichier), ".usdz": lambda: bpy.ops.wm.usd_import(filepath=fichier)}[ext]()
for o in list(bpy.context.scene.objects):                 # on ne garde que les formes (pas caméras ni lumières importées)
    if o.type in ("CAMERA", "LIGHT", "EMPTY") and not o.children:
        bpy.data.objects.remove(o)
ESPACE["poser_au_sol"]()
infos = ESPACE["resume"]()
ESPACE["apercu"](os.path.join(dossier, "photo.png"), "trois-quarts", 1024, 768)
ESPACE["apercu"](os.path.join(dossier, "photo_face.png"), "face", 1024, 768)
ESPACE["silhouettes"](os.path.join(dossier, "vrai"))
with open(os.path.join(dossier, "infos.json"), "w", encoding="utf-8") as f:
    json.dump(infos, f, ensure_ascii=False)
print("ANALYSE OK")
