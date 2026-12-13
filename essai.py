"""Dossier d'essai de l'équipe d'IA : les IA y créent leurs fichiers (une page web, un petit programme), tu vois l'aperçu dans l'app.

- un dossier par mission dans C:\\Projets\\essais ; les outils des IA ne peuvent rien écrire ailleurs ;
- aucun programme créé n'est lancé ni installé : seules les pages web sont montrées, enfermées (pas d'Internet, pas d'accès à l'app).
"""
import html
import json
import os
import re
import subprocess
import tempfile
import time
import unicodedata

ICI = os.path.dirname(os.path.abspath(__file__))
BASE = os.environ.get("ASSISTANT_ESSAIS") or r"C:\Projets\essais"
ETAT = os.path.join(ICI, "essai.json")           # le dossier en cours (sur disque : Claude passe par un autre programme)
PORT = os.environ.get("ACCUEIL_PORT", "8090")
ROUTE = "/api/equipe/essai/"
MIME = {".html": "text/html", ".htm": "text/html", ".css": "text/css", ".js": "text/javascript", ".json": "application/json", ".svg": "image/svg+xml"}
TEXTE = {".txt", ".md", ".csv", ".xml", ".ini", ".toml", ".yml", ".yaml", ".sql", ".theme", ".reg",
         ".py", ".ps1", ".bat", ".cmd", ".sh", ".kt", ".java", ".c", ".cpp", ".h", ".cs", ".rs", ".go", ".ts", ".tsx", ".jsx", ".scss", ".lua", ".ahk", ".xaml"}
PROGRAMMES = {".py", ".ps1", ".bat", ".cmd", ".sh", ".reg", ".ahk", ".theme"}
MAX_FICHIER, MAX_FICHIERS = 400_000, 60
RESERVES = re.compile(r"(?i)^(con|prn|aux|nul|com\d|lpt\d)(\.|$)")
VIDES = set("fais fait moi une un le la les de des du ecris cree je veux projet avec et qui pour que soit".split())


def _lire_etat():
    try:
        with open(ETAT, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _ecrire_etat(**k):
    e = {**_lire_etat(), **k}
    with open(ETAT, "w", encoding="utf-8") as f:
        json.dump(e, f, ensure_ascii=False)


def _dossier(nom=None):
    """Le dossier d'un essai (celui en cours si rien n'est donné), ou None."""
    nom = nom if nom is not None else _lire_etat().get("dossier", "")
    if not nom or not re.match(r"^[\w\-]+\Z", nom):
        return None
    d = os.path.join(BASE, nom)
    return d if os.path.isdir(d) else None


def _chemin(d, nom):
    """Le vrai chemin d'un fichier de l'essai. Refuse tout ce qui sort du dossier."""
    nom = str(nom or "").strip().replace("\\", "/")
    while nom.startswith("./"):
        nom = nom[2:]
    bouts = nom.split("/")
    if not nom or len(nom) > 120 or len(bouts) > 4 or any(
            not re.match(r"^[\w\- .()]+\Z", b) or b.startswith(".") or b[-1] in " ." or RESERVES.match(b) for b in bouts):
        raise ValueError("nom de fichier refusé : donne un nom simple, par exemple index.html ou js/app.js")
    f = os.path.realpath(os.path.join(d, *bouts))
    if not f.startswith(os.path.realpath(d) + os.sep):
        raise ValueError("refusé : ce fichier est en dehors du dossier d'essai")
    return f


def _fichiers(d):
    liste_f = []
    for r, ds, fs in os.walk(d):
        ds[:] = [x for x in ds if not x.startswith(".")]
        for n in fs:
            f = os.path.join(r, n)
            try:
                s = os.stat(f)
            except OSError:
                continue
            liste_f.append({"nom": os.path.relpath(f, d).replace("\\", "/"), "octets": s.st_size, "t": s.st_mtime})
        if len(liste_f) > 200:
            break
    return sorted(liste_f, key=lambda x: (not x["nom"].lower().startswith("index.htm"),
                                          os.path.splitext(x["nom"])[1].lower() not in (".html", ".htm"), x["nom"]))


# ---------- la mission ----------
def nouvelle_mission(texte):
    """Un dossier neuf par mission, sauf si tu as demandé de changer l'essai en cours."""
    if _lire_etat().get("corriger") and _dossier():
        _ecrire_etat(corriger=False)
        return
    t = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode().lower()
    mots = [m for m in re.findall(r"[a-z0-9]+", t) if m not in VIDES]
    nom = base = time.strftime("%Y-%m-%d") + "-" + ("-".join(mots[:4])[:40] or "essai")
    n = 2
    while os.path.exists(os.path.join(BASE, nom)):
        nom, n = f"{base}-{n}", n + 1
    os.makedirs(os.path.join(BASE, nom))
    _ecrire_etat(dossier=nom, corriger=False)


AIDE_MORCEAU = ("Pour changer un morceau, écris exactement ceci, avec 1 à 5 lignes copiées telles quelles du fichier puis les nouvelles :\n"
                "Fichier : index.html\n<<<<<<< SEARCH\nles lignes actuelles\n=======\nles nouvelles lignes\n>>>>>>> REPLACE\n"
                "L'app fait le changement et reteste la page. ")


def consigne(claude=False):
    """Ce que l'IA doit savoir du dossier. Les IA du PC écrivent le code dans leur réponse (on le voit avancer, rien n'est perdu si
    elles sont coupées) : c'est l'app qui en fait des fichiers. Claude, lui, a l'outil essai_ecrire."""
    d = _dossier()
    deja = _fichiers(d) if d else []
    t = ("\n\nTu travailles dans un dossier d'essai. L'utilisateur voit l'aperçu de index.html dans l'app : pour tout ce qui se regarde (page, appli, jeu, "
         "maquette, nouveau style de Windows), le résultat est une page index.html qui marche seule, belle, avec des boutons qui marchent vraiment. "
         "Pas d'Internet dans l'aperçu : aucune bibliothèque, police ou image en ligne, pas de type=\"module\" ; dessine en CSS, en SVG ou avec des symboles. "
         "Rien n'est installé sur le PC : ne dis jamais que c'est installé, l'utilisateur décide après avoir vu l'aperçu. ")
    if claude:
        t += "Écris les fichiers avec essai_ecrire, change-les avec essai_remplacer, puis lance essai_tester et corrige. "
    elif not deja:
        t += ("Pour créer un fichier, écris une ligne « Fichier : index.html » puis le fichier ENTIER entre ``` : l'app l'enregistre et teste la page toute seule. "
              "Mets tout (style et JavaScript) dans le seul fichier index.html, très compact : 200 lignes au maximum, une règle CSS par ligne, presque pas de commentaires. Chaque bouton montré doit marcher. Soigne le style : couleurs qui vont ensemble, arrondis, ombres, vrais noms et symboles au lieu de lettres seules. ")
    else:
        t += ("Les fichiers existent déjà, ils sont ci-dessous. Ne les recopie pas et ne les réécris pas en entier. "
              + AIDE_MORCEAU + "L'app a déjà ouvert la page et essayé ses boutons sans erreur : cherche plutôt ce qui manque par rapport à la demande, ce qui ne répond "
              "pas au clic, ce qui est moche. 3 changements au maximum, les plus utiles, sans répéter le même. Si tout est bon, ne change rien et dis-le. "
              "Pour créer un fichier de plus : une ligne « Fichier : nom » puis le fichier entier entre ```. ")
    t += "À la fin, réponds en quelques phrases simples : ce que tu as fait et ce qu'on peut essayer."
    reste = 24000
    for x in deja[:20]:
        c = "" if claude else lire(x["nom"])
        t += f"\n\nFichier déjà là : {x['nom']} ({x['octets']} octets)" + (f"\n```\n{c}\n```" if c and len(c) < reste else " (trop long pour être montré)")
        reste -= len(c)
    return t


# ---------- les outils des IA ----------
def _en_cours():
    d = _dossier()
    if not d:
        nouvelle_mission("essai")
        d = _dossier()
    return d


def ecrire(fichier, contenu):
    d = _en_cours()
    f = _chemin(d, fichier)
    ext = os.path.splitext(f)[1].lower()
    if ext not in MIME and ext not in TEXTE:
        raise ValueError(f"type de fichier refusé ({ext or 'sans extension'}) : seulement des fichiers texte (html, css, js, svg, py, md…)")
    contenu = contenu if isinstance(contenu, str) else json.dumps(contenu, ensure_ascii=False, indent=1)
    m = re.match(r"^\s*```[\w+\-]*\n(.*?)\n?```\s*$", contenu, re.S) if ext != ".md" else None   # code rendu entre ``` par habitude
    contenu = m[1] if m else contenu
    if not contenu.strip():
        raise ValueError("contenu vide : donne le fichier complet")
    if len(contenu.encode("utf-8")) > MAX_FICHIER:
        raise ValueError("fichier trop gros (400 Ko maximum)")
    if not os.path.exists(f) and len(_fichiers(d)) >= MAX_FICHIERS:
        raise ValueError(f"déjà {MAX_FICHIERS} fichiers dans le dossier : c'est le maximum")
    os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f, "w", encoding="utf-8", newline="\n") as g:
        g.write(contenu)
    return f"Écrit : {fichier} ({len(contenu)} caractères)."


def lire(fichier):
    with open(_chemin(_en_cours(), fichier), encoding="utf-8", errors="replace") as g:
        t = g.read()
    return t[:24000] + ("\n[… fichier coupé]" if len(t) > 24000 else "")


def lire_tout(fichier):
    with open(_chemin(_en_cours(), fichier), encoding="utf-8", errors="replace") as g:
        return g.read().split("\n")


def remplacer(fichier, ancien, nouveau):
    f = _chemin(_en_cours(), fichier)
    with open(f, encoding="utf-8") as g:
        t = g.read()
    n = t.count(ancien) if ancien else 0
    if n != 1:
        raise ValueError("ce morceau n'est pas dans le fichier : relis-le avec essai_lire et copie le texte exact" if not n
                         else f"ce morceau est {n} fois dans le fichier : donne un morceau plus long, unique")
    t = t.replace(ancien, nouveau)
    if len(t.encode("utf-8")) > MAX_FICHIER:
        raise ValueError("fichier trop gros (400 Ko maximum)")
    with open(f, "w", encoding="utf-8", newline="\n") as g:
        g.write(t)
    return f"Changé dans {fichier}."


def liste():
    return "\n".join(f"{x['nom']} ({x['octets']} octets)" for x in _fichiers(_en_cours())) or "Le dossier est vide."


# Ajouté au début de chaque page montrée : mémoire locale de remplacement (la vraie est fermée dans l'aperçu) et relevé des erreurs
_DEBUT = r"""<script>(()=>{const m=()=>{const o=new Map();return{getItem:k=>o.has(''+k)?o.get(''+k):null,setItem:(k,v)=>{o.set(''+k,''+v)},removeItem:k=>{o.delete(''+k)},clear:()=>o.clear(),key:i=>[...o.keys()][i]??null,get length(){return o.size}}};
for(const n of['localStorage','sessionStorage'])try{Object.defineProperty(window,n,{value:m(),configurable:true})}catch(e){}
const E=[],a=t=>{if(E.length<20){E.push((''+t).slice(0,300));document.documentElement.setAttribute('data-essai-erreurs',JSON.stringify(E))}};
addEventListener('error',e=>a(e.message?e.message+' ('+(e.filename||'').split('/').pop()+' ligne '+(e.lineno||'?')+')':'fichier introuvable : '+(e.target.src||e.target.href||'')),true);
if(location.search==='?essai=1'){window.alert=()=>{};window.confirm=()=>true;window.prompt=()=>'essai';addEventListener('load',()=>setTimeout(()=>{if(window.App&&App.mesurer)document.documentElement.setAttribute('data-essai-avis',JSON.stringify(App.mesurer()));let n=0;for(const b of[...document.querySelectorAll('button,[onclick],[role=button]')].filter(b=>b.title!=='Fermer').slice(0,200)){const v=E.length;try{b.click();n++}catch(e){a(e)}if(E.length>v)E[E.length-1]+=' (en cliquant sur : '+(b.textContent.trim().slice(0,30)||b.id||b.className)+')'}document.documentElement.setAttribute('data-essai-erreurs',JSON.stringify(E));document.documentElement.setAttribute('data-essai-clics',n)},300))}
addEventListener('unhandledrejection',e=>a(e.reason));addEventListener('securitypolicyviolation',e=>a('bloqué, pas d\'Internet dans l\'aperçu : '+e.blockedURI));
const c=console.error;console.error=(...x)=>{a(x.join(' '));c(...x)}})()</script>""".replace("\n", "")     # sur une seule ligne : les numéros de ligne des erreurs restent justes


def _chrome():
    return next((c for c in (os.path.expandvars(p) for p in (
        r"%ProgramFiles%\Google\Chrome\Application\chrome.exe", r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
        r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe", r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe")) if os.path.isfile(c)), None)


DERNIER = {"avis": []}                           # ce que la page a mesuré au dernier test : [id du morceau, ce qui ne va pas]


def tester(fichier="index.html"):
    """Ouvre la page dans un Chrome caché et à part, relève les erreurs et le texte affiché."""
    d, fichier = _en_cours(), fichier or "index.html"
    f = _chemin(d, fichier)
    if not os.path.isfile(f):
        raise ValueError(f"{fichier} n'existe pas encore : écris-le avec essai_ecrire. Dans le dossier : {liste()}")
    if os.path.splitext(f)[1].lower() not in (".html", ".htm"):
        if f.lower().endswith(".py"):
            with open(f, encoding="utf-8") as g:
                compile(g.read(), fichier, "exec")         # vérifie l'écriture, ne lance rien
            return f"{fichier} : le code Python est bien écrit (il n'a pas été lancé)."
        return "Seules les pages web peuvent être testées ici : les programmes ne sont jamais lancés."
    chrome = _chrome()
    if not chrome:
        return "Test impossible : Chrome n'est pas installé."
    profil = os.path.join(tempfile.gettempdir(), "assistant-ia-essai")
    url = f"http://127.0.0.1:{PORT}{ROUTE}{os.path.basename(d)}/{os.path.relpath(f, os.path.realpath(d))}".replace("\\", "/").replace(" ", "%20") + "?essai=1"
    try:
        r = subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions", f"--user-data-dir={profil}",
                            "--window-size=1280,800", "--virtual-time-budget=3000", "--timeout=20000", "--dump-dom", url],
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=40, creationflags=0x08000000)
    except subprocess.TimeoutExpired:
        raise ValueError("la page ne finit jamais de charger : cherche une boucle sans fin dans le JavaScript")
    dom = r.stdout.decode("utf-8", "replace")
    if "<body" not in dom or '{"erreur": "introuvable"}' in dom:
        return "Test impossible : la page n'a pas pu s'ouvrir."
    m = re.search(r'data-essai-erreurs="([^"]*)"', dom)
    try:
        err = list(dict.fromkeys(json.loads(html.unescape(m[1])))) if m else []
    except ValueError:
        err = []
    v = re.search(r'data-essai-avis="([^"]*)"', dom)
    DERNIER["avis"] = json.loads(html.unescape(v[1])) if v else []
    corps = re.sub(r"(?is)<(script|style|svg|head)\b.*?</\1>", " ", dom)
    texte = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", corps)).split())
    if err:
        return "Erreur dans la page :\n- " + "\n- ".join(err) + "\nCorrige, puis relance essai_tester."
    if not texte and "<canvas" not in dom and "<svg" not in dom:
        return "Erreur : la page est vide à l'écran. Vérifie que les éléments sont bien créés."
    n = re.search(r'data-essai-clics="(\d+)"', dom)
    return f"Aucune erreur. {n[1] if n else 0} boutons essayés. Texte affiché : {texte[:1200]}"


NOMS = r"([\w\-]+(?:/[\w\-]+)*\.(?:html|css|js|py|ps1|svg|json|md|txt|bat))\b"


def _changer(nom, ancien, nouveau):
    """Remplace un morceau, même si l'IA s'est trompée dans les espaces au début des lignes."""
    try:
        return remplacer(nom, ancien, nouveau)
    except ValueError:
        t = lire(nom).split("\n")
        a = [x.strip() for x in ancien.strip("\n").split("\n")]
        ou = [i for i in range(len(t) - len(a) + 1) if [x.strip() for x in t[i:i + len(a)]] == a] if any(a) else []
        if len(ou) != 1:
            raise
        return ecrire(nom, "\n".join(t[:ou[0]] + nouveau.strip("\n").split("\n") + t[ou[0] + len(a):]))


def changements(texte):
    """Fait les changements « chercher / remplacer » écrits dans la réponse. Renvoie (nombre, erreurs, réponse sans eux)."""
    faits, erreurs = [0], []
    dernier = ["index.html"]

    def un(m):
        n = re.findall(NOMS, m[1] or "")
        dernier[0] = n[-1] if n else dernier[0]
        try:
            _changer(dernier[0], m[2], m[3])
            faits[0] += 1
        except (ValueError, OSError) as e:
            erreurs.append(f"changement raté dans {dernier[0]} ({'ces lignes ne sont pas dans le fichier, recopie-les exactement' if 'pas dans' in str(e) else str(e)[:150]}) : {m[2].strip()[:120]}")
        return "\n"
    propre = re.sub(r"((?:[^\n]*\n){0,3}?)(?:```[\w]*\n)?<{5,9} ?SEARCH[^\n]*\n(.*?)\n?={5,9}\n(.*?)\n?>{5,9} ?REPLACE[^\n]*(?:\n```)?", un, "\n" + texte, flags=re.S)
    return faits[0], erreurs, propre.strip()


def ramasser(texte):
    """Fait de vrais fichiers avec le code écrit dans la réponse. Renvoie (noms des fichiers, réponse sans le code)."""
    faits = []
    defaut = {"html": "index.html", "css": "style.css", "javascript": "script.js", "js": "script.js", "python": "programme.py", "py": "programme.py", "powershell": "script.ps1"}

    def un(m):
        avant, langue, code = m[1], m[2].lower(), m[3]
        n = re.search(NOMS, avant) or re.match(r"\s*(?://|#|/\*|<!--)\s*" + NOMS, code)
        nom = n[1] if n else defaut.get(langue) or ("index.html" if re.match(r"(?i)\s*<(!doctype|html)", code) else None)
        if not nom or nom in faits or len(code.strip()) < 40:
            return m[0]
        # un fichier qui existe déjà n'est remplacé que par un fichier entier, pas par un extrait cité dans la réponse
        entier = re.search(r"(?i)<(!doctype|html)\b", code[:300]) if nom.endswith(".html") else re.search(r"(?i)fichier\s*:", avant)
        if not entier and os.path.exists(_chemin(_en_cours(), nom)):
            return m[0]
        try:
            ecrire(nom, code)
        except (ValueError, OSError):
            return m[0]
        faits.append(nom)
        return f"\n[fichier {nom} enregistré dans le dossier d'essai]"
    propre = re.sub(r"\n([^\n]*)\n+```([\w+\-]*)[^\n]*\n(.*?)(?:\n```|\Z)", un, "\n\n" + texte, flags=re.S)
    return faits, propre.strip()


def verifier():
    """Après le travail d'une IA : teste la page index.html. Renvoie (tout va bien ?, ce qui a été vu)."""
    d = _dossier()
    if not d or not os.path.isfile(os.path.join(d, "index.html")):
        return True, ""
    try:
        r = tester("index.html")
    except (ValueError, OSError) as e:
        r = "Erreur : " + str(e)
    return not r.startswith("Erreur"), r


def empreinte():
    d = _dossier()
    return tuple((x["nom"], x["t"], x["octets"]) for x in _fichiers(d)) if d else ()


# ---------- l'aperçu dans l'app ----------
def servir(h):
    """Montre un fichier d'un essai. La page est enfermée : pas d'Internet, et elle ne peut rien demander à l'app."""
    from urllib.parse import unquote
    bouts = unquote(h.path.split("?")[0][len(ROUTE):]).split("/", 1)
    d = _dossier(bouts[0]) if bouts[0] else None
    try:
        f = _chemin(d, bouts[1] if len(bouts) > 1 and bouts[1] else "index.html") if d else ""
    except ValueError:
        f = ""
    if not f or not os.path.isfile(f):
        return h.repondre(404, {"erreur": "introuvable"})
    with open(f, "rb") as g:
        corps = g.read()
    ext = os.path.splitext(f)[1].lower()
    if ext in (".html", ".htm"):
        t = corps.decode("utf-8", "replace")
        m = re.search(r"(?i)<head(\s[^>]*)?>", t) or re.search(r"(?i)<html[^>]*>", t) or re.search(r"(?i)<!doctype[^>]*>", t)
        i = m.end() if m else 0
        corps = (t[:i] + _DEBUT + t[i:]).encode("utf-8")
    ici = f"http://127.0.0.1:{PORT}{ROUTE}{bouts[0]}/"
    h.send_response(200)
    h.send_header("Content-Type", MIME.get(ext, "text/plain") + "; charset=utf-8")
    h.send_header("Content-Length", str(len(corps)))
    h.send_header("Cache-Control", "no-store")
    h.send_header("X-Content-Type-Options", "nosniff")
    h.send_header("Content-Security-Policy", "sandbox allow-scripts allow-modals allow-forms; default-src 'none'; "
                  f"script-src 'unsafe-inline' 'unsafe-eval' {ici}; style-src 'unsafe-inline' {ici}; img-src data: blob: {ici}; "
                  f"font-src data: {ici}; media-src data: blob: {ici}; connect-src 'none'; frame-src 'none'; form-action 'none'; base-uri 'none'")
    h.end_headers()
    h.wfile.write(corps)


def etat():
    try:
        d = _dossier()
        fics = _fichiers(d) if d else []
        tous = []
        if os.path.isdir(BASE):
            tous = [(x.stat().st_mtime, x.name) for x in os.scandir(BASE) if x.is_dir() and re.match(r"^[\w\-]+\Z", x.name)]
        return {"dossier": os.path.basename(d) if d else "", "corriger": bool(d and _lire_etat().get("corriger")),
                "fichiers": [{"nom": x["nom"], "octets": x["octets"]} for x in fics], "maj": max([x["t"] for x in fics] or [0]),
                "essais": [n for _, n in sorted(tous, reverse=True)[:30]],
                "programmes": [x["nom"] for x in fics if os.path.splitext(x["nom"])[1].lower() in PROGRAMMES]}
    except OSError:
        return {"dossier": "", "corriger": False, "fichiers": [], "maj": 0, "essais": [], "programmes": []}


def action(c):
    a = c.get("action")
    if a == "essai_choisir":
        if not _dossier(str(c.get("nom") or "")):
            return {"erreur": "essai introuvable"}
        _ecrire_etat(dossier=c["nom"], corriger=False)
    elif a == "essai_corriger":
        if not _dossier():
            return {"erreur": "aucun essai à changer pour l'instant"}
        _ecrire_etat(corriger=bool(c.get("oui", True)))
    elif a == "essai_dossier":
        d = _dossier()
        if not d:
            return {"erreur": "aucun essai pour l'instant"}
        os.startfile(d)
    return {"ok": True, "essai": etat()}
