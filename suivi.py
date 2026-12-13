"""Suivi des IA : chaque demande à une IA locale passe par chat(), qui la mesure, voit si elle rame ou si la mémoire
manque, s'adapte tout de suite et garde une leçon dans le cerveau. 25 réglages (REGLAGES) + 25 mesures (mesures())."""
import http.client
import io
import json
import os
import queue
import re
import shutil
import statistics
import threading
import time
import urllib.error

import interrupteur
import mode_jeu
import pc

FICHIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "suivi.json")
ON = [["oui", "Oui"], ["non", "Non"]]


def R(cle, groupe, nom, aide, defaut, choix):
    return dict(cle=cle, groupe=groupe, nom=nom, aide=aide, defaut=defaut, choix=choix)


REGLAGES = [
    R("longueur", "Réponses", "Longueur des réponses", "Plus court = plus rapide.", "normale", [["courte", "Courte (150 mots)"], ["normale", "Normale"], ["longue", "Longue et détaillée"]]),
    R("creativite", "Réponses", "Créativité", "Basse pour du code ou des faits, haute pour des idées.", "auto", [["auto", "Réglage de l'IA"], ["0.2", "Basse, précise"], ["0.7", "Moyenne"], ["1.1", "Haute"]]),
    R("ton", "Réponses", "Façon de parler", "Comment les IA t'écrivent.", "simple", [["simple", "Mots simples"], ["technique", "Technique"], ["drole", "Avec de l'humour"]]),
    R("reflechir", "Réponses", "Réfléchir avant de répondre", "Souvent meilleur, mais bien plus lent.", "non", ON),
    R("relecture", "Réponses", "Relire sa réponse", "Chaque IA se relit et corrige. Double le temps.", "non", ON),
    R("cpu", "Vitesse", "Force du processeur", "Moins = le PC reste plus fluide à côté.", "auto", [["auto", "Automatique (garde 2 cœurs pour toi)"], ["2", "2 cœurs"], ["4", "4 cœurs"], ["6", "6 cœurs (tout)"]]),
    R("priorite", "Vitesse", "Priorité des IA", "« Après toi » : les IA laissent passer ce que tu fais.", "basse", [["basse", "Après toi"], ["normale", "Comme les autres"]]),
    R("aides", "Vitesse", "Aides en même temps", "Les petites mains d'une IA qui découpe son travail.", "3", [["1", "1"], ["2", "2"], ["3", "3"], ["4", "4"]]),
    R("seuil", "Vitesse", "Lente en dessous de", "À partir de quand une IA se considère lente.", "3", [["1.5", "1 mot par seconde"], ["3", "2 mots par seconde"], ["6", "4 mots par seconde"], ["0", "Jamais"]]),
    R("si_lente", "Vitesse", "Si elle est lente", "Ce qu'elle fait toute seule.", "raccourcir", [["raccourcir", "Elle va à l'essentiel"], ["petite", "Une IA plus légère prend la suite"], ["prevenir", "Elle me prévient seulement"]]),
    R("ram_garder", "Mémoire", "Mémoire à laisser libre", "Les IA évitent de descendre en dessous.", "6", [["3", "3 Go"], ["6", "6 Go"], ["10", "10 Go"], ["16", "16 Go"], ["24", "24 Go"]]),
    R("si_ram", "Mémoire", "Si la mémoire manque", "Avant de charger une IA trop grosse.", "petite", [["petite", "Prendre une IA plus légère"], ["prevenir", "Essayer et me prévenir"], ["arreter", "Arrêter la mission"]]),
    R("eco_ram", "Mémoire", "Une seule grosse IA à la fois", "Économise beaucoup de mémoire.", "oui", ON),
    R("garder", "Mémoire", "Garder l'IA prête", "Combien de temps elle reste en mémoire pendant une mission.", "auto", [["auto", "Automatique"], ["0", "Elle sort tout de suite"], ["10m", "10 minutes"], ["30m", "30 minutes"]]),
    R("contexte", "Mémoire", "Mémoire de discussion", "Plus grande = elle se souvient de plus, mais prend de la place.", "auto", [["auto", "Automatique"], ["4096", "Petite"], ["8192", "Moyenne"], ["16384", "Grande"], ["32768", "Très grande"]]),
    R("relire", "Limites", "Messages relus par chaque IA", "Moins = plus rapide, mais elle peut oublier un détail.", "tout", [["tout", "Toute la discussion"], ["8", "Les 8 derniers"], ["4", "Les 4 derniers"], ["2", "Les 2 derniers"]]),
    R("max_reponse", "Limites", "Temps maxi par réponse", "Après, elle rend ce qu'elle a déjà écrit.", "15", [["3", "3 minutes"], ["8", "8 minutes"], ["15", "15 minutes"], ["30", "30 minutes"]]),
    R("max_mission", "Limites", "Temps maxi par mission", "Après, la mission s'arrête.", "0", [["0", "Pas de limite"], ["15", "15 minutes"], ["30", "30 minutes"], ["60", "1 heure"], ["120", "2 heures"]]),
    R("max_outils", "Limites", "Actions maxi avec ses outils", "Évite qu'une IA tourne en rond.", "auto", [["auto", "Automatique"], ["8", "8"], ["16", "16"], ["30", "30"]]),
    R("pause_jeu", "Limites", "Pause pendant un jeu", "La mission libère la mémoire, puis reprend seule. Il faut activer le Mode jeu.", "oui", ON),
    R("apprendre", "Cerveau", "Apprendre de ses erreurs", "Une leçon dans le cerveau après une erreur corrigée.", "oui", ON),
    R("apprendre_vite", "Cerveau", "Apprendre de ses lenteurs", "Elle retient pourquoi elle a été lente.", "oui", ON),
    R("lecons", "Cerveau", "Leçons relues avant de travailler", "Plus = plus prudente, un peu plus lente.", "12", [["0", "Aucune"], ["5", "5"], ["12", "12"], ["25", "25"]]),
    R("conscience", "Cerveau", "Dire aux IA leur état", "Elles savent leur vitesse et la mémoire qui reste.", "oui", ON),
    R("son", "Cerveau", "Son à la fin d'une mission", "Un petit son de Windows quand c'est fini.", "non", ON),
]
DEFAUTS = {x["cle"]: x["defaut"] for x in REGLAGES}
_P = ("longueur", "reflechir", "relecture", "relire", "seuil", "si_lente", "max_reponse", "lecons")
PROFILS = {
    "rapide": dict(zip(_P, ("courte", "non", "non", "4", "6", "petite", "8", "5"))),
    "equilibre": {k: DEFAUTS[k] for k in _P},
    "soigne": dict(zip(_P, ("longue", "non", "oui", "tout", "1.5", "prevenir", "30", "25"))),
}
MOT = 0.7                                          # un « morceau » écrit par une IA vaut à peu près 0,7 mot
_v = threading.RLock()
_d = None
_actifs = [0]
VIDE = {"debut": 0, "fin": 0, "texte": "", "appels": 0, "ecrits": 0, "lus": 0, "t_ecrit": 0.0, "t_lu": 0.0, "t_charge": 0.0, "outils": 0, "erreurs": 0,
        "lenteurs": 0, "ajust": 0, "lecons": 0, "ram_min": None, "cpu": [], "tours": [], "fait": 0, "plein": 0, "pause": 0.0}
M = dict(VIDE)                                     # la mission en cours, ou la dernière
live = {"mots": 0, "debut": 0, "modele": ""}
pause = {"jeu": ""}
_banc = {"actif": False, "modele": "", "fait": 0, "total": 0}


class Pause(Exception):
    """Un jeu vient de démarrer pendant une réponse."""


def _donnees():
    global _d
    with _v:
        if _d is None:
            try:
                with open(FICHIER, encoding="utf-8") as f:
                    _d = json.load(f)
            except (OSError, ValueError):
                _d = {}
            for k, v in (("reglages", {}), ("modeles", {}), ("missions", []), ("evenements", []), ("total", 0), ("reussies", 0)):
                _d.setdefault(k, v)
        return _d


def _garder():
    with _v:
        t = FICHIER + ".tmp"
        try:
            with open(t, "w", encoding="utf-8") as f:
                json.dump(_donnees(), f, ensure_ascii=False, indent=1)
            os.replace(t, FICHIER)
        except OSError:                             # OneDrive tient le fichier : ce sera pour la prochaine fois
            pass


def r(cle):
    if cle == "eco_ram":                            # même réglage que le bouton « Économie de mémoire » d'IA installées
        import equipe
        return "oui" if equipe._lire().get("eco_ram", True) else "non"
    return _donnees()["reglages"].get(cle, DEFAUTS[cle])


def court(modele):
    return re.sub(r"-(Instruct|GGUF).*$", "", re.sub(r"^hf\.co/[^/]+/", "", modele)).replace(":latest", "")


def evenement(texte, genre="info", note=None):
    texte = re.sub(r"(\d)\.(\d+)(?= (?:mots|Go|%))", r"\1,\2", texte)
    with _v:
        _donnees()["evenements"].insert(0, {"t": time.time(), "texte": texte, "genre": genre})
        del _donnees()["evenements"][60:]
    if note:
        note(texte)


# ---------- une mission ----------
def _surveiller(mission):
    """Pendant une mission : note la mémoire la plus basse et l'occupation du processeur."""
    while M is mission and not mission["fin"]:
        libre = pc.memoire()[0]
        mission["ram_min"] = libre if mission["ram_min"] is None else min(mission["ram_min"], libre)
        mission["cpu"] = (mission["cpu"] + [pc.processeur()])[-30:]
        time.sleep(2)


def debut_mission(texte, agents, tours):
    global M
    M = {**VIDE, "cpu": [], "debut": time.time(), "texte": texte[:120], "tours": [a["modele"] for _ in range(tours) for a in agents]}
    threading.Thread(target=_surveiller, args=(M,), daemon=True).start()


def fin_tour(modele, secondes):
    M["fait"] += 1
    with _v:
        x = _modele(modele)
        x["tours"] = (x.get("tours", []) + [round(secondes, 1)])[-15:]


def fin_mission(etat):
    M["fin"] = time.time()
    with _v:
        d = _donnees()
        d["total"] += 1
        d["reussies"] += etat == "fini"
        d["missions"].insert(0, {"t": M["debut"], "texte": M["texte"], "etat": etat, "duree": round(M["fin"] - M["debut"] - M["pause"]),
                                 "mots": round(_vit(M["ecrits"], M["t_ecrit"]) * MOT, 1), "ram_min": M["ram_min"], "lenteurs": M["lenteurs"], "ajust": M["ajust"]})
        del d["missions"][30:]
        _garder()
    if r("son") == "oui":
        try:
            import winsound
            winsound.MessageBeep()
        except (ImportError, RuntimeError):
            pass


def verifier_mission():
    m = float(r("max_mission"))
    if m and M["debut"] and not M["fin"] and time.time() - M["debut"] - M["pause"] > m * 60:
        evenement(f"Temps maxi de la mission atteint ({int(m)} min) : elle s'arrête.", "alerte")
        raise InterruptedError


def outil(erreur):
    M["outils"] += 1
    M["erreurs"] += bool(erreur)


# ---------- ce que l'IA sait d'elle-même ----------
def _vit(n, s):
    return round(n / s, 1) if s else 0


def _modele(nom):
    return _donnees()["modeles"].setdefault(nom, {"vitesses": [], "niveau": 0, "bons": 0, "appels": 0})


def vitesse(nom):
    v = _donnees()["modeles"].get(nom, {}).get("vitesses")
    return round(statistics.median(v), 1) if v else 0


def _niveau(nom):
    """0 = normale, 1 = réponses plus courtes, 2 = encore plus courtes et discussion raccourcie."""
    return _donnees()["modeles"].get(nom, {}).get("niveau", 0) if r("si_lente") == "raccourcir" else 0


def consigne(modele):
    """Ajouté à la consigne de l'IA : ton, longueur, son état (mémoire, vitesse) et ses leçons de vitesse."""
    t = {"simple": "", "technique": " Tu peux être technique et précis.", "drole": " Ajoute une touche d'humour."}[r("ton")]
    n = _niveau(modele)
    if r("longueur") == "courte" or n >= 2:
        t += " Réponse COURTE : 150 mots au maximum (sauf pour du code)."
    elif n == 1:
        t += " Va à l'essentiel : 300 mots au maximum (sauf pour du code)."
    elif r("longueur") == "longue":
        t += " Donne une réponse longue, complète et détaillée."
    if modele == "claude":
        return t
    if r("conscience") == "oui":
        libre, total = pc.memoire()
        v = vitesse(modele)
        t += f"\n\nTon état : tu tournes sur le PC de l'utilisateur, {libre:.0f} Go de mémoire libres sur {total:.0f}"
        t += " (presque plein : fais simple, une chose à la fois)" if libre < float(r("ram_garder")) + 2 else ""
        t += f" ; tu écris environ {max(1, round(v * MOT))} mots par seconde" if v else ""
        t += " (c'est lent : pas d'introduction ni de répétition)" if v and v < float(r("seuil")) else ""
        t += ". Tiens-en compte, mais n'en parle pas dans ta réponse."
    if r("apprendre_vite") == "oui" and r("lecons") != "0":
        import cerveau
        l = [x["texte"] for x in cerveau._lire() if x["sujet"] == "vitesse" and x["source"] in (modele, "toi")][:4]
        t += "\n\nPour aller vite :\n" + "\n".join("- " + x for x in l) if l else ""
    return t


def a_relire(messages, modele):
    """Les messages à relire : la mission, puis seulement les derniers si la discussion doit rester courte."""
    n = 0 if r("relire") == "tout" else int(r("relire"))
    if _niveau(modele) >= 2:
        n = min(n or 4, 4)
    return messages if not n or len(messages) <= n + 1 else messages[:1] + messages[-n:]


def aides(a):
    n = min(int(a.get("aides") or 3), int(r("aides")))
    return 1 if pc.memoire()[0] < float(r("ram_garder")) else n


def _besoin(m):
    """Mémoire qu'il faudra pour charger une IA (Go). Les IA à « experts » ne chargent qu'une partie de leur fichier."""
    vu = _donnees()["modeles"].get(m["name"], {}).get("ram")
    if vu:                                          # déjà mesuré sur ce PC : plus juste que l'estimation
        return vu
    go = m.get("size", 0) / 1e9
    return go * 0.7 if re.search(r"\d+b-a\d", m["name"], re.I) else go * 1.15 + 0.5


def _installees():
    import equipe
    return {m["name"]: m for m in json.load(equipe._api("tags"))["models"]}


def _plus_legere(modele, corps, place=None):
    """L'IA installée la plus capable parmi les plus légères, qui sait faire la même chose (outils, images)."""
    import equipe
    mods = _installees()
    if modele not in mods:
        return ""
    veut = {"tools"} if corps.get("tools") else set()
    if any(m.get("images") for m in corps["messages"]):
        veut.add("vision")
    ici = _besoin(mods[modele])
    ok = [m for n, m in mods.items() if n != modele and _besoin(m) < ici * 0.75 and (place is None or _besoin(m) <= place)
          and "completion" in equipe._capacites(n) and veut <= set(equipe._capacites(n))
          and not (vitesse(n) and vitesse(modele) and vitesse(n) <= vitesse(modele))]
    return max(ok, key=_besoin)["name"] if ok else ""


def _choisir(corps, note):
    """Avant de charger : assez de mémoire ? Et si cette IA rame depuis plusieurs réponses, une plus légère prend la suite."""
    import equipe
    modele, libre, garder = corps["model"], pc.memoire()[0], float(r("ram_garder"))
    charges = {m["nom"] for m in equipe._en_memoire()}
    info = None if modele in charges else _installees().get(modele)
    _avant[modele] = libre if info else None
    if info and libre - _besoin(info) < garder:
        if charges and _actifs[0] == 0:             # d'abord faire de la place en sortant les autres IA
            equipe._liberer()
            time.sleep(1)
            libre = pc.memoire()[0]
        if libre - _besoin(info) < garder:
            quoi = f"Mémoire trop juste pour {court(modele)} : {libre} Go libres, il en faut environ {_besoin(info):.0f} et {garder:.0f} doivent rester libres"
            autre = _plus_legere(modele, corps, libre - garder) if r("si_ram") == "petite" else ""
            if autre:
                M["ajust"] += 1
                evenement(f"{quoi}. {court(autre)} prend sa place.", "ajuste", note)
                return autre
            if r("si_ram") == "arreter":
                raise OSError(quoi + ".")
            evenement(quoi + ". Elle essaie quand même.", "alerte", note)
    if r("si_lente") == "petite" and _modele(modele)["niveau"] >= 2:
        autre = _plus_legere(modele, corps)
        if autre:
            M["ajust"] += 1
            evenement(f"{court(modele)} est trop lente ici : {court(autre)} prend la suite.", "ajuste", note)
            return autre
    return modele


def _arret():
    import equipe
    if interrupteur.eteintes():
        raise OSError("Les IA sont éteintes (bouton en haut de l'Assistant IA pour les rallumer)")
    if equipe._stop.is_set() and (equipe._mission["etat"] in ("en cours", "question") or _banc["actif"]):
        raise InterruptedError
    if equipe._mission["etat"] == "en cours":
        verifier_mission()


def _attendre_jeu(note):
    """Un jeu tourne : les IA sortent de la mémoire et attendent la fin du jeu."""
    import equipe
    jeu = mode_jeu.jeu_en_cours() if r("pause_jeu") == "oui" else ""
    if not jeu:
        return
    if not pause["jeu"]:
        pause["jeu"] = jeu
        evenement(f"Tu joues à {jeu} : les IA se mettent en pause et libèrent la mémoire.", "ajuste", note)
        equipe._liberer()
    debut = time.time()
    try:
        while mode_jeu.jeu_en_cours() and r("pause_jeu") == "oui":
            _arret()
            time.sleep(2)
            M["pause"] += time.time() - debut
            debut = time.time()
    finally:
        pause["jeu"] = ""
    evenement("Jeu fini : les IA reprennent.", "info", note)


def _priorite():
    """Les IA passent après ce que tu fais (priorité basse de Windows) : elles gardent toute la puissance inutilisée."""
    veut = pc.BASSE if r("priorite") == "basse" else pc.NORMALE
    for pid, _, nom in pc.processus():
        if nom.lower().startswith(("ollama", "llama-server")):
            p = pc.lire_priorite(pid)
            if p and p[0] in (pc.BASSE, pc.NORMALE, 0x8000) and p[0] != veut:      # 0x8000 : Ollama se met lui-même au-dessus des autres
                pc.mettre_priorite(pid, veut, p[1], p[2])


def _flux(corps, limite):
    """Envoie la demande et lit la réponse mot par mot : on peut l'arrêter, la mettre en pause ou la couper à tout moment."""
    c = http.client.HTTPConnection("127.0.0.1", 11434, timeout=limite + 60)
    q = queue.Queue()

    def lire():
        try:
            c.request("POST", "/api/chat", json.dumps(corps).encode(), {"Content-Type": "application/json"})
            rep = c.getresponse()
            if rep.status != 200:
                q.put(urllib.error.HTTPError("http://127.0.0.1:11434/api/chat", rep.status, rep.reason, rep.headers, io.BytesIO(rep.read())))
                return
            for l in rep:
                if l.strip():
                    q.put(json.loads(l))
            q.put(OSError("le moteur des IA s'est arrêté en pleine réponse"))
        except Exception as e:                      # connexion coupée (souvent par nous)
            q.put(e if isinstance(e, OSError) else OSError("le moteur des IA a coupé : " + str(e)))
    threading.Thread(target=lire, daemon=True).start()
    m, debut, prio = {"role": "assistant", "content": ""}, time.time(), 0
    live.update(mots=0, debut=0, modele=corps["model"])
    try:
        while True:
            _arret()
            if r("pause_jeu") == "oui" and mode_jeu.jeu_en_cours():
                raise Pause
            if time.time() - debut > limite:
                return m, None
            if time.time() - prio > (2 if time.time() - debut < 60 else 10):   # Ollama démarre chaque IA en priorité haute : on la baisse vite
                prio = time.time()
                _priorite()
            try:
                x = q.get(timeout=1)
                while True:                         # tout ce qui est déjà arrivé, d'un coup
                    if isinstance(x, Exception):
                        raise x
                    if x.get("error"):
                        raise OSError(str(x["error"])[:300])
                    n = x.get("message") or {}
                    m["content"] += n.get("content") or ""
                    if n.get("thinking"):
                        m["thinking"] = m.get("thinking", "") + n["thinking"]
                    if n.get("tool_calls"):
                        m["tool_calls"] = m.get("tool_calls", []) + n["tool_calls"]
                    if n.get("content") or n.get("thinking"):
                        live["debut"] = live["debut"] or time.time()
                        live["mots"] += 1
                    if x.get("done"):
                        return m, x
                    x = q.get_nowait()
            except queue.Empty:
                pass
    finally:
        live.update(mots=0, debut=0, modele="")
        if c.sock:
            try:
                c.sock.shutdown(2)                  # Ollama arrête d'écrire tout de suite
            except (OSError, AttributeError):
                pass
        c.close()


def _options(corps, libre_texte):
    o = corps["options"]
    if r("creativite") != "auto" and libre_texte:
        o["temperature"] = float(r("creativite"))
    # mesuré sur ce PC : 4 cœurs écrivent aussi vite que 6 (c'est la mémoire qui limite), et 2 restent libres pour les logiciels
    coeurs = max(2, (os.cpu_count() or 4) // 2)
    o["num_thread"] = int(r("cpu")) if r("cpu") != "auto" else max(2, coeurs - 2)
    if r("contexte") != "auto":
        o["num_ctx"] = int(r("contexte"))
    elif pc.memoire()[1] >= 48:                      # 4096 par défaut dans Ollama : au-delà, l'IA oublie le début et écrit sans jamais finir
        o["num_ctx"] = 16384
    if r("garder") != "auto":
        corps["keep_alive"] = 0 if r("garder") == "0" else r("garder")


def chat(corps, note=None, libre_texte=False):
    """Une demande à une IA locale (remplace l'appel direct à Ollama). Renvoie le message, comme Ollama."""
    corps = dict(corps, stream=True, options=dict(corps.get("options") or {}))
    _options(corps, libre_texte)
    voulu = corps["model"]
    while True:
        _arret()
        _attendre_jeu(note)
        corps["model"] = _choisir(dict(corps, model=voulu), note)
        _actifs[0] += 1
        try:
            m, fin = _flux(corps, float(r("max_reponse")) * 60)
            break
        except Pause:
            continue                                # la même demande est refaite après le jeu
        except urllib.error.HTTPError:
            if corps["model"] != voulu and "think" in corps:      # l'IA remplaçante n'a pas ce réglage
                corps.pop("think")
                continue
            raise
        finally:
            _actifs[0] -= 1
    if fin is None:
        M["lenteurs"] += 1
        evenement(f"{court(corps['model'])} a dépassé {r('max_reponse')} minutes : sa réponse est coupée.", "alerte", note)
        _ralentir(corps["model"], "", note)
        _garder()
        m["content"] = m["content"] or "(Pas de réponse dans le temps prévu.)"
        m.pop("tool_calls", None)
        return m
    _mesurer(corps["model"], fin, note)
    return m


def _mesurer(modele, f, note):
    def s(k):
        return (f.get(k) or 0) / 1e9
    ecrits, lus, te, tl, tc = f.get("eval_count") or 0, f.get("prompt_eval_count") or 0, s("eval_duration"), s("prompt_eval_duration"), s("load_duration")
    seuil, seul = float(r("seuil")), _actifs[0] == 0    # des aides en même temps se partagent le processeur : on ne juge pas
    with _v:
        for k, n in (("appels", 1), ("ecrits", ecrits), ("lus", lus), ("t_ecrit", te), ("t_lu", tl), ("t_charge", tc)):
            M[k] += n
        x = _modele(modele)
        x["appels"] += 1
        habituelle, v, vus = vitesse(modele), _vit(ecrits, te), len(x["vitesses"])
        if ecrits >= 15 and seul:
            x["vitesses"] = (x["vitesses"] + [v])[-20:]
        if tc > 1:
            x["charge"] = round(tc, 1)
    if _avant.get(modele) and seul:                 # ce qu'elle prend vraiment, une fois chargée
        pris = _avant.pop(modele) - pc.memoire()[0]
        if pris > 1:
            x["ram"] = round(pris if not x.get("ram") else (x["ram"] + pris) / 2, 1)
    ctx = _contexte(modele)
    if ctx:
        M["plein"] = round(100 * (lus + ecrits) / ctx)
        if M["plein"] >= 90:
            evenement(f"Mémoire de discussion de {court(modele)} presque pleine ({M['plein']} %) : elle peut oublier le début.", "alerte", note)
    if ecrits < 15 or not seul or not seuil:
        return _garder()
    long = lus + ecrits > 2500                      # un long texte ralentit toujours l'IA (mesuré : 16 puis 7 par seconde) : ce n'est pas le PC qui est occupé
    seuil = seuil / 2 if long else seuil
    occupe = vus >= 3 and v < habituelle * 0.5 and not long
    if v >= seuil and not occupe:
        with _v:
            x["bons"] = x.get("bons", 0) + 1
            if x["bons"] >= 6 and x["niveau"]:      # ça va mieux : elle retrouve peu à peu sa liberté
                x["niveau"], x["bons"] = x["niveau"] - 1, 0
                evenement(f"{court(modele)} a retrouvé sa vitesse : elle peut de nouveau répondre plus longuement.")
        return _garder()
    libre, total = pc.memoire()[0], te + tl + tc
    if libre < float(r("ram_garder")):
        pourquoi, lecon = f"la mémoire est presque pleine ({libre} Go libres)", "Quand la mémoire du PC est presque pleine, fais une seule chose à la fois et ne demande pas d'aides en parallèle."
    elif occupe:
        pourquoi, lecon = f"le PC est occupé par autre chose, d'habitude elle écrit {habituelle * MOT:.0f} mots par seconde", ""
    elif tl > total * 0.5:
        pourquoi, lecon = "elle a beaucoup de texte à relire", "Relire une longue discussion prend plus de temps que répondre : résume en quelques lignes ce que les suivants doivent savoir."
    elif ecrits > 900:
        pourquoi, lecon = "sa réponse est très longue", "Les réponses longues prennent trop de temps : donne directement le résultat, en 300 mots au maximum."
    else:
        pourquoi, lecon = "elle est lourde pour ce PC", "Tu écris lentement sur ce PC : pas d'introduction, pas de répétition, seulement le résultat utile."
    M["lenteurs"] += 1
    evenement(f"{court(modele)} se trouve lente ({v * MOT:.1f} mots par seconde) : {pourquoi}.", "lente", note)
    if not occupe:
        _ralentir(modele, lecon, note)
    _garder()


def _ralentir(modele, lecon="", note=None):
    """Elle a été lente : elle se règle plus court et retient pourquoi."""
    with _v:
        x = _modele(modele)
        avant = x["niveau"]
        x["niveau"], x["bons"] = min(2, avant + 1), 0
    if x["niveau"] > avant and r("si_lente") == "raccourcir":
        M["ajust"] += 1
        evenement(f"{court(modele)} s'adapte : " + ("réponses de 300 mots maxi." if x["niveau"] == 1 else "réponses de 150 mots maxi et discussion raccourcie."), "ajuste", note)
    if lecon and r("apprendre_vite") == "oui":
        import cerveau
        if cerveau.ajouter(lecon, "vitesse", modele) == "Leçon retenue.":
            M["lecons"] += 1
            evenement(f"Cerveau : {court(modele)} a retenu « {lecon} »", "lecon", note)


_avant = {}                                        # mémoire libre juste avant de charger chaque IA
_ctx = {}


def _contexte(modele):
    """Taille de la mémoire de discussion de l'IA chargée."""
    if modele not in _ctx or time.time() - _ctx[modele][0] > 60:
        import equipe
        try:
            n = next((m.get("context_length") or 0 for m in json.load(equipe._api("ps"))["models"] if m["name"] == modele), 0)
        except (OSError, ValueError, KeyError):
            n = 0
        _ctx[modele] = (time.time(), n)
    return _ctx[modele][1]


# ---------- essai de vitesse de toutes les IA ----------
def _banc_travail():
    import equipe
    equipe._stop.clear()
    try:
        mods = sorted(_installees().values(), key=lambda m: m["size"])
        _banc.update(total=len(mods), fait=0)
        for info in mods:
            n = info["name"]
            if equipe._mission["etat"] in ("en cours", "question"):
                break
            _banc.update(modele=court(n), t=time.time())
            equipe._liberer()
            time.sleep(1)
            if pc.memoire()[0] - _besoin(info) < float(r("ram_garder")):
                evenement(f"Essai de {court(n)} sauté : pas assez de mémoire libre.", "alerte")
                _banc["fait"] += 1
                continue
            corps = {"model": n, "stream": True, "keep_alive": "1m", "options": {"use_mmap": True, "num_gpu": 0, "num_predict": 60},
                     "messages": [{"role": "user", "content": "Décris la mer en 40 mots, en français."}]}
            try:
                _, f = _flux(corps, 300)
                if f:
                    with _v:
                        x = _modele(n)
                        v = _vit(f.get("eval_count") or 0, (f.get("eval_duration") or 0) / 1e9)
                        x["vitesses"] = (x["vitesses"] + [v])[-20:]
                        x["charge"] = round((f.get("load_duration") or 0) / 1e9, 1)
                    evenement(f"Essai : {court(n)} écrit {v * MOT:.1f} mots par seconde, prête en {x['charge']:.0f} s.")
            except Pause:
                evenement("Essai arrêté : tu joues.")
                break
            except InterruptedError:
                break
            except OSError as e:
                evenement(f"Essai de {court(n)} raté : {str(e)[:120]}", "alerte")
            _banc["fait"] += 1
    except (OSError, ValueError, KeyError) as e:
        evenement("Essai impossible : " + str(e)[:150], "alerte")
    finally:
        _banc.update(actif=False, modele="")
        equipe._liberer()
        _garder()


# ---------- pour la page ----------
def _duree(s):
    s = int(s)
    return f"{s} s" if s < 60 else f"{s // 60} min {s % 60:02d}" if s < 3600 else f"{s // 3600} h {s % 3600 // 60:02d}"


def mesures(e):
    """Les 25 mesures. « e » est l'état de l'équipe (equipe.etat())."""
    d, m, (libre, total) = _donnees(), M, pc.memoire()
    ms = e["mission"]
    tourne = ms["etat"] in ("en cours", "question")
    ecoule = ((m["fin"] or time.time()) - m["debut"] - m["pause"]) if m["debut"] else 0
    reste = m["tours"][m["fait"]:]
    prevu = sum(statistics.median(d["modeles"].get(n, {}).get("tours") or [60]) for n in reste)
    attente = max(5, prevu - (time.time() - (ms.get("depuis") or time.time()))) if tourne and reste else 0
    ici = {x["nom"] for x in e["modeles"]}
    vs = {n: vitesse(n) for n, x in d["modeles"].items() if x["vitesses"] and n in ici}
    garder, seuil, rien = float(r("ram_garder")), float(r("seuil")), "pas encore"
    vif = live["debut"] and time.time() - live["debut"] > 2
    vit = _vit(live["mots"], time.time() - live["debut"]) if vif else _vit(m["ecrits"], m["t_ecrit"])
    cpu = round(sum(m["cpu"][-5:]) / len(m["cpu"][-5:])) if tourne and m["cpu"] else pc.processeur()
    try:
        disque = shutil.disk_usage(os.environ.get("OLLAMA_MODELS") or os.path.expanduser("~")).free / 2**30
    except OSError:
        disque = 0
    noms = {"": "Aucune mission", "en cours": "En cours", "question": "Attend ta réponse", "fini": "Finie", "arrêté": "Arrêtée", "erreur": "Erreur"}

    def L(cle, groupe, nom, val, aide, etat=""):
        return dict(cle=cle, groupe=groupe, nom=nom, valeur=str(val) if cle in ("rapide", "lente", "qui") else str(val).replace(".", ","), aide=aide, etat=etat)
    return [
        L("etat", "La mission", "État", "En pause (jeu)" if pause["jeu"] else noms.get(ms["etat"], ms["etat"]), "Où en est la mission.", "mal" if ms["etat"] == "erreur" else "bien" if tourne else ""),
        L("qui", "La mission", "Au travail", ms.get("qui") or "personne", "L'IA qui travaille en ce moment."),
        L("etapes", "La mission", "Étapes finies", f"{m['fait']} sur {len(m['tours'])}" if m["tours"] else rien, "Une étape = une IA qui a fini son tour."),
        L("temps", "La mission", "Temps passé", _duree(ecoule) if m["debut"] else rien, "Sans les pauses pendant un jeu."),
        L("reste", "La mission", "Temps restant", "environ " + _duree(attente) if attente else "aucun", "Calculé avec les missions précédentes."),
        L("appels", "Son travail", "Demandes faites", m["appels"], "Nombre de fois où une IA a été interrogée."),
        L("ecrits", "Son travail", "Mots écrits", round((m["ecrits"] + live["mots"]) * MOT), "Environ, réflexion comprise."),
        L("lus", "Son travail", "Mots relus", round(m["lus"] * MOT), "Ce que les IA ont dû lire avant de répondre."),
        L("outils", "Son travail", "Outils utilisés", m["outils"], "Internet, Blender, SolidWorks, test d'appli."),
        L("erreurs", "Son travail", "Erreurs d'outils", m["erreurs"], "Une erreur corrigée devient une leçon.", "attention" if m["erreurs"] else ""),
        L("vitesse", "Sa vitesse", "Vitesse d'écriture", f"{vit * MOT:.1f} mots/s" if vit else rien, "En direct pendant une mission.", "" if not vit else "attention" if vit < seuil else "bien"),
        L("lecture", "Sa vitesse", "Vitesse de lecture", f"{_vit(m['lus'], m['t_lu']) * MOT:.0f} mots/s" if m["t_lu"] else rien, "À quelle vitesse elle relit la discussion."),
        L("charge", "Sa vitesse", "Temps de démarrage", _duree(m["t_charge"]) if m["appels"] else rien, "Temps passé à charger les IA.", "attention" if m["t_charge"] > 60 else ""),
        L("rapide", "Sa vitesse", "IA la plus rapide", court(max(vs, key=vs.get)) if vs else rien, "Parmi celles déjà essayées."),
        L("lente", "Sa vitesse", "IA la plus lente", court(min(vs, key=vs.get)) if len(vs) > 1 else rien, "Parmi celles déjà essayées."),
        L("ram", "Le PC", "Mémoire libre", f"{libre} Go sur {total:.0f}", f"Limite choisie : {garder:.0f} Go.", "mal" if libre < garder else "attention" if libre < garder + 3 else "bien"),
        L("ram_ia", "Le PC", "Réservée par les IA", f"{sum(x['go'] for x in e['memoire']['ia']):.1f} Go", "Les IA chargées en ce moment."),
        L("ram_min", "Le PC", "Mémoire au plus bas", f"{m['ram_min']} Go" if m["ram_min"] is not None else rien, "Le pire moment de la dernière mission.", "" if m["ram_min"] is None else "mal" if m["ram_min"] < garder else "bien"),
        L("cpu", "Le PC", "Processeur", f"{cpu} %", "100 % pendant une mission, c'est normal."),
        L("disque", "Le PC", "Place pour les IA", f"{disque:.0f} Go", "Sur le disque où elles sont rangées.", "attention" if disque < 40 else ""),
        L("lenteurs", "S'améliorer", "Ralentissements vus", m["lenteurs"], "L'IA a remarqué qu'elle était lente.", "attention" if m["lenteurs"] else ""),
        L("ajust", "S'améliorer", "Ajustements faits", m["ajust"], "Changements faits toute seule."),
        L("lecons", "S'améliorer", "Leçons de vitesse", m["lecons"], "Notées dans le cerveau à cette mission."),
        L("plein", "S'améliorer", "Discussion remplie à", f"{m['plein']} %" if m["plein"] else rien, "À 100 %, elle oublie le début.", "mal" if m["plein"] >= 90 else "attention" if m["plein"] >= 70 else ""),
        L("reussies", "S'améliorer", "Missions réussies", f"{d['reussies']} sur {d['total']}", "Depuis la création du suivi."),
    ]


def avancement(ms):
    """Où on en est, en % : l'essai de vitesse ou la mission (None si rien ne tourne)."""
    if _banc["actif"]:
        part = min(0.95, (time.time() - _banc.get("t", time.time())) / 150)      # une IA prend au plus 2 min 30 environ
        return {"pct": int(100 * (_banc["fait"] + part) / (_banc["total"] or 8)), "titre": "Essai de vitesse des IA", "detail": f"{_banc['modele'] or 'préparation'} ({_banc['fait'] + 1} sur {_banc['total'] or '?'})"}
    if ms["etat"] not in ("en cours", "question") or not M["tours"]:
        return None
    prevus = M.get("poids") or [statistics.median(_donnees()["modeles"].get(n, {}).get("tours") or [60]) for n in M["tours"]]
    n, total = M["fait"], sum(prevus) or 1
    passe, mo = time.time() - (ms.get("depuis") or time.time()), M.get("morceaux")
    if n >= len(prevus):
        part = 0
    elif mo:                                        # page construite par morceaux : on sait vraiment où elle en est
        part = min(0.98, (mo["fait"] + min(0.9, (time.time() - mo["t"]) / 90)) / max(1, mo["total"])) * prevus[n]
    else:                                           # sinon une estimation, qui avance de moins en moins vite au lieu de se bloquer
        part = 0.95 * (1 - 2.718 ** (-1.5 * passe / max(1, prevus[n]))) * prevus[n]
    quoi = (f"en pause, tu joues à {pause['jeu']}" if pause["jeu"] else "attend ta réponse" if ms["etat"] == "question"
            else "se prépare (l'IA se charge en mémoire ou relit la discussion)" if live["modele"] and not live["debut"] and not mo
            else f"fait : {mo['nom']}" + (f" ({mo['fait'] + 1} sur {mo['total']})" if mo["fait"] < mo["total"] else "") if mo else "écrit")
    return {"pct": min(99, int(100 * (sum(prevus[:n]) + part) / total)), "titre": "Mission en cours", "detail": f"{ms.get('qui') or 'L’équipe'} {quoi}"}


def etat():
    import equipe
    e, d = equipe.etat(), _donnees()
    ias = []
    for m in e["modeles"]:
        x = d["modeles"].get(m["nom"], {})
        ias.append({"court": court(m["nom"]), "taille": m["taille"], "mots": round(vitesse(m["nom"]) * MOT, 1), "charge": x.get("charge", 0), "ram": x.get("ram", 0), "niveau": x.get("niveau", 0)})
    return {"definitions": REGLAGES, "reglages": {x["cle"]: r(x["cle"]) for x in REGLAGES}, "mesures": mesures(e), "evenements": d["evenements"][:20],
            "ias": sorted(ias, key=lambda x: -x["mots"]), "missions": d["missions"][:10], "banc": _banc, "avance": avancement(e["mission"]), "eteintes": interrupteur.eteintes(),
            "profil": next((p for p, v in PROFILS.items() if all(r(k) == x for k, x in v.items())), "")}


def _regler(cle, valeur):
    x = next((x for x in REGLAGES if x["cle"] == cle), None)
    if not x or valeur not in [c[0] for c in x["choix"]]:
        return False
    if cle == "eco_ram":
        import equipe
        equipe.action({"action": "eco_ram", "valeur": valeur == "oui"})
    else:
        _donnees()["reglages"][cle] = valeur
    if cle in ("si_lente", "seuil"):                # nouvelle règle : on repart de zéro
        for m in _donnees()["modeles"].values():
            m["niveau"] = 0
    return True


def action(c):
    import equipe
    a = c["action"]
    if a == "suivi_regler" and not _regler(str(c.get("cle")), str(c.get("valeur"))):
        return {"erreur": "réglage inconnu"}
    if a == "suivi_profil":
        for k, v in PROFILS.get(str(c.get("nom")), {}).items():
            _regler(k, v)
    if a == "suivi_defaut":
        for k, v in DEFAUTS.items():
            _regler(k, v)
    if a == "suivi_banc":
        if _banc["actif"] or equipe._mission["etat"] in ("en cours", "question"):
            return {"erreur": "une IA travaille déjà, attends qu'elle ait fini"}
        _banc.update(actif=True, modele="", fait=0, total=0)
        threading.Thread(target=_banc_travail, daemon=True).start()
    if a == "suivi_banc_stop" and _banc["actif"]:
        equipe._stop.set()
    if a in ("suivi_regler", "suivi_profil", "suivi_defaut"):
        _garder()
    return etat()
