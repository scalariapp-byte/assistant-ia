"""Nouveau projet par la discussion : une petite IA locale (Ollama) pose les bonnes questions,
puis résume tout (nom, objectif, choix) pour préremplir la création du projet.
Tout reste sur le PC, aucun token Claude. Route /api/nouveau-projet (lancer.py).
"""
import json
import re
import time
import urllib.error
import urllib.request

API = "http://127.0.0.1:11434/api/"
OPTIONS = {"use_mmap": True, "num_gpu": 0, "temperature": 0.4}

MINIMUM = 6        # nombre de réponses de la personne avant que l'IA ait le droit de conclure

CONSIGNE = (
    "Tu aides un débutant à préciser son idée de projet informatique ; ensuite, une autre IA le programmera. "
    "Parle en français simple et tutoie. Aucun mot technique (pas de base de données, SQLite, framework, API…). "
    "À chaque message : une phrase très courte qui montre que tu as compris, puis UNE seule question, "
    "avec 2 ou 3 exemples de réponses entre parenthèses. "
    "Commence par des questions ouvertes sur l'idée, ne suppose rien. Sujets à éclaircir, dans cet ordre, en sautant ceux déjà réglés : "
    "1) sur quoi ça s'utilise (PC, téléphone, site internet) ; 2) pour qui ; 3) ce qu'on fait dedans, étape par étape ; "
    "4) les informations à garder ; 5) ce que l'écran principal montre ; 6) le style ; 7) ce qu'il ne faut surtout pas. "
    "Adapte tes questions au projet précis. Ne repose jamais une question déjà réglée. Ne code pas."
)
RAPPEL_QUESTION = "(Rappel : réponds en 2 phrases au maximum et termine par UNE nouvelle question, sur un sujet pas encore réglé.)"
RAPPEL_FIN = ("(Rappel : si un point important manque encore, pose UNE question. Sinon, résume le projet en 3 ou 4 lignes simples, "
              "puis écris : « Si c'est bon, appuie sur Créer le projet. »)")


def _api(chemin, corps=None, timeout=600):
    req = urllib.request.Request(API + chemin, data=json.dumps(corps).encode() if corps is not None else None,
                                 headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=timeout))


def _pret():
    """Ollama répond ? Sinon on le démarre (comme l'Équipe d'IA) et on attend un peu."""
    try:
        return _api("tags", timeout=3)
    except OSError:
        import equipe
        equipe.demarrer()
        for _ in range(20):
            time.sleep(1)
            try:
                return _api("tags", timeout=3)
            except OSError:
                pass
    raise OSError("Ollama ne démarre pas")


def choisir_modele(tags):
    """La petite IA installée (moins de 5,5 Go), de préférence Qwen / Llama 3.2 / Gemma / Phi."""
    m = [(x["name"], x.get("size", 0) / 1e9) for x in tags.get("models", [])]
    petites = sorted([x for x in m if 0 < x[1] < 5.5], key=lambda x: x[1])
    pref = [n for n, _ in petites if re.search(r"qwen3|qwen2\.5|llama3\.2|gemma|phi", n)]
    if pref:
        return pref[0]
    if petites:
        return petites[0][0]
    return min(m, key=lambda x: x[1])[0] if m else None


def _chat(modele, messages, format_=None):
    corps = {"model": modele, "stream": False, "think": False, "keep_alive": "5m", "options": OPTIONS, "messages": messages}
    if format_:
        corps["format"] = format_
    try:
        r = _api("chat", corps)
    except urllib.error.HTTPError:
        corps.pop("think")                         # modèle sans réglage de réflexion
        r = _api("chat", corps)
    t = r.get("message", {}).get("content", "")
    return re.sub(r"<think>.*?</think>", "", t, flags=re.S).strip()


def _propres(messages):
    return [{"role": "assistant" if m.get("role") == "assistant" else "user", "content": str(m.get("content", ""))[:4000]}
            for m in (messages or [])[-40:] if str(m.get("content", "")).strip()]


def parler(messages):
    modele = choisir_modele(_pret())
    if not modele:
        return {"erreur": "aucune IA installée dans Ollama (onglet Équipe d'IA > IA installées)"}
    fil = _propres(messages)
    debut = sum(m["role"] == "user" for m in fil) < MINIMUM
    if fil and fil[-1]["role"] == "user":            # rappel collé au dernier message : une petite IA oublie vite les consignes
        fil[-1]["content"] += "\n\n" + (RAPPEL_QUESTION if debut else RAPPEL_FIN)
    envoi = [{"role": "system", "content": CONSIGNE}] + fil
    texte = _chat(modele, envoi)
    if debut and "?" not in texte:                   # elle a conclu trop tôt : on lui redemande une question
        suite = _chat(modele, envoi + [{"role": "assistant", "content": texte}, {"role": "user", "content": "Pose-moi maintenant ta prochaine question, seulement la question."}])
        texte = (texte + "\n\n" + suite).strip()
    return {"texte": texte or "Peux-tu m'en dire un peu plus ?", "modele": modele}


def resumer(messages, cles):
    """Transforme la discussion en fiche de projet : nom, objectif et réponses aux questions connues."""
    modele = choisir_modele(_pret())
    if not modele:
        return {"erreur": "aucune IA installée dans Ollama"}
    cles = [c for c in (cles or []) if isinstance(c, dict) and c.get("k")][:80]
    liste = "\n".join(f"- {c['k']} : {c.get('q', '')}" + (f" (choix : {', '.join(map(str, c['o']))})" if c.get("o") else "")
                      for c in cles)
    discussion = "\n".join(("IA" if m["role"] == "assistant" else "Personne") + " : " + m["content"] for m in _propres(messages))
    schema = {"type": "object", "properties": {
        "nom": {"type": "string"}, "objectif": {"type": "string"},
        "choix": {"type": "object", "properties": {c["k"]: {"type": "string"} for c in cles}}},
        "required": ["nom", "objectif", "choix"]}
    consigne = ("Voici une discussion où une personne décrit le projet qu'elle veut créer. Remplis la fiche du projet en JSON.\n"
                "Seul compte ce que dit « Personne » : une idée proposée par « IA » ne vaut que si la personne l'a acceptée.\n"
                "- nom : un nom court et parlant (60 caractères max).\n"
                "- objectif : 1 à 3 phrases simples : à quoi ça sert, pour qui, ce que ça doit faire.\n"
                "- choix : pour chaque question ci-dessous dont la réponse ressort CLAIREMENT de la discussion, mets la réponse "
                "(reprends un des choix proposés quand c'est possible). N'invente rien : laisse de côté ce qui n'a pas été dit.\n\n"
                f"Questions :\n{liste}\n\nDiscussion :\n{discussion}")
    brut = _chat(modele, [{"role": "user", "content": consigne}], format_=schema)
    try:
        d = json.loads(brut)
    except ValueError:
        m = re.search(r"\{.*\}", brut, re.S)
        d = json.loads(m.group(0)) if m else {}
    connues = {c["k"] for c in cles}
    choix = {k: str(v).strip()[:200] for k, v in (d.get("choix") or {}).items()
             if k in connues and str(v).strip() and str(v).strip().lower() not in ("", "inconnu", "non précisé", "n/a", "aucun", "null")}
    return {"nom": str(d.get("nom") or "").strip()[:60], "objectif": str(d.get("objectif") or "").strip()[:400], "choix": choix, "modele": modele}


def route(corps):
    corps = corps if isinstance(corps, dict) else {}
    try:
        if corps.get("action") == "parler":
            return parler(corps.get("messages"))
        if corps.get("action") == "resumer":
            return resumer(corps.get("messages"), corps.get("cles"))
    except (OSError, ValueError, KeyError) as e:
        return {"erreur": str(e)[:300]}
    return {"erreur": "action inconnue"}
