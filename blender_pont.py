# Tourne DANS Blender (blender -b --python blender_pont.py) : Blender caché, sans fenêtre. Écoute sur 127.0.0.1:9877,
# exécute le code Python envoyé par l'Assistant IA (avec les fonctions d'aide de blender_aide.py), puis refait
# une petite image d'aperçu que l'app affiche.
import contextlib
import io
import json
import os
import queue
import socket
import threading
import time
import traceback

import bpy

PORT = 9877
ICI = os.path.dirname(os.path.abspath(__file__))
APERCU = os.path.join(os.environ.get("TEMP", ICI), "assistant-ia-blender.png")
_a_faire = queue.Queue()
ESPACE = {"bpy": bpy, "__name__": "__ia__"}
exec(compile(open(os.path.join(ICI, "blender_aide.py"), encoding="utf-8").read(), "blender_aide.py", "exec"), ESPACE)


def _executer():
    while not _a_faire.empty():
        code, reponse = _a_faire.get()
        if code == "__quitter__":
            reponse.put({"ok": True, "sortie": "Blender fermé."})
            time.sleep(0.3)
            os._exit(0)
        sortie = io.StringIO()
        try:
            with contextlib.redirect_stdout(sortie):
                exec(code, ESPACE)
            r = {"ok": True, "sortie": sortie.getvalue()}
        except Exception:
            r = {"ok": False, "sortie": sortie.getvalue(), "erreur": traceback.format_exc(limit=3)}
        try:
            ESPACE["apercu"](APERCU)                   # l'aperçu de l'app suit chaque changement
        except Exception:
            pass
        reponse.put(r)
    return 0.1


def _client(c):
    with c:
        donnees = b""
        while not donnees.endswith(b"\n"):
            b = c.recv(65536)
            if not b:
                return
            donnees += b
        r = queue.Queue()
        _a_faire.put((json.loads(donnees)["code"], r))
        try:
            c.sendall(json.dumps(r.get(timeout=3600)).encode() + b"\n")
        except queue.Empty:
            c.sendall(json.dumps({"ok": False, "erreur": "trop long (plus d'une heure)"}).encode() + b"\n")


def _ecouter():
    s = socket.socket()
    s.bind(("127.0.0.1", PORT))
    s.listen(4)
    while True:
        c, _ = s.accept()
        threading.Thread(target=_client, args=(c,), daemon=True).start()


threading.Thread(target=_ecouter, daemon=True).start()
print("Assistant IA : pont Blender prêt sur le port", PORT, flush=True)
try:
    ESPACE["apercu"](APERCU)
except Exception:
    traceback.print_exc()
if bpy.app.background:                                 # Blender caché : c'est ce script qui fait tourner la boucle
    while True:
        _executer()
        time.sleep(0.05)
else:
    bpy.app.timers.register(_executer, persistent=True)
