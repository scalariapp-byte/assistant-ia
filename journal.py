#!/usr/bin/env python3
"""Journal de l'accueil : ce que Claude a réalisé, les bugs et leur solution, les images (données / créées).

Sert à Claude à la place de relire les longues conversations (économie de tokens) :
  python3 ~/accueil/journal.py cherche "clavier tactile"      # recherche intelligente, résultats triés, courts
                                       # (petits mots ignorés ; captures exclues sauf --type image ou « capture » dans la recherche)
  python3 ~/accueil/journal.py cherche bug verrou --type bug  # filtrer par onglet : realisation | bug | image
  python3 ~/accueil/journal.py voir 12                        # une fiche en entier (avec fichier:ligne du code)
  python3 ~/accueil/journal.py code 12                        # les morceaux de code concernés (lignes actuelles)
  python3 ~/accueil/journal.py liste [--type bug]             # titres seulement
  python3 ~/accueil/journal.py ajoute --type bug --titre "..." --texte "..." [--fichiers a.py,b.html] [--mots x,y] [--image chemin]
                                       [--code "fichier::texte repère" ...]   (repère = texte présent sur la 1re ligne du morceau ; "::N" à la fin = N lignes)
Affiché aussi dans l'app « Journal » de l'accueil (dock). Données : journal/journal.json.
"""
import argparse
import json
import os
import re
import sys
import time
import unicodedata

DOSSIER = os.path.dirname(os.path.abspath(__file__))
FICHIER = os.path.join(DOSSIER, "journal", "journal.json")
TYPES = ("realisation", "bug", "image")

# Mots qui veulent dire la même chose (la recherche trouve l'un en cherchant l'autre)
SYNONYMES = [
    {"bug", "erreur", "probleme", "plantage", "panne", "casse", "corrige", "correction", "fix"},
    {"token", "tokens", "quota", "consomme", "consommation", "economie", "eco", "cout"},
    {"clavier", "keyboard", "touche", "touches", "saisie"},
    {"tactile", "doigt", "touch", "ecran tactile"},
    {"barre", "menubar", "menu", "menus", "bandeau"},
    {"verrou", "verrouillage", "verrouille", "lock", "schema", "deverrouiller"},
    {"veille", "suspendre", "suspend", "sleep", "dormir"},
    {"batterie", "energie", "pile", "autonomie"},
    {"token", "tokens", "contexte", "compacter", "compact", "quota"},
    {"modele", "model", "opus", "sonnet", "haiku", "fable", "effort"},
    {"fenetre", "fenetres", "feux", "agrandir", "reduire", "fermer"},
    {"fichier", "fichiers", "explorateur", "finder", "dossier"},
    {"image", "images", "photo", "capture", "icone", "png"},
    {"recharge", "rechargement", "reload", "relance", "redemarre", "reprise"},
    {"theme", "clair", "sombre", "couleur", "blanc", "noir"},
    {"plie", "plier", "tablette", "tente", "charniere"},
    {"claude", "code", "chat", "conversation"},
]


def norm(t):
    t = unicodedata.normalize("NFD", str(t).lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def racine(m):
    for fin in ("ements", "ement", "ations", "ation", "ees", "ee", "es", "er", "e", "s", "x"):
        if len(m) > len(fin) + 3 and m.endswith(fin):
            return m[: -len(fin)]
    return m


def mots(t, vides=False):
    """Mots ramenés à leur racine (« vides=True » : sans les mots qui ne disent rien du sujet)."""
    ms = (m.strip(".-") for m in re.findall(r"[a-z0-9_.-]+", norm(t)))
    return [racine(m) for m in ms if len(m) > 1 and not (vides and m in VIDES)]


def proche(a, b):
    """Une faute de frappe près (mots de 5 lettres et plus)."""
    if abs(len(a) - len(b)) > 1 or min(len(a), len(b)) < 5:
        return False
    if len(a) == len(b):
        d = [i for i in range(len(a)) if a[i] != b[i]]
        return len(d) == 1 or (len(d) == 2 and d[1] == d[0] + 1 and a[d[0]] == b[d[1]] and a[d[1]] == b[d[0]])
    court, long_ = sorted((a, b), key=len)
    return any(long_[:i] + long_[i + 1:] == court for i in range(len(long_)))


SYN = {}
for groupe in SYNONYMES:
    rs = {racine(norm(g)) for g in groupe}
    for r in rs:
        SYN.setdefault(r, set()).update(rs)


def charger():
    try:
        with open(FICHIER, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def sauver(fiches):
    os.makedirs(os.path.dirname(FICHIER), exist_ok=True)
    with open(FICHIER + ".tmp", "w", encoding="utf-8") as f:
        json.dump(fiches, f, ensure_ascii=False, indent=1)
    os.replace(FICHIER + ".tmp", FICHIER)


# Mots qui ne disent rien du sujet (ignorés par la recherche ; sinon « qui », « des », « encore » trouvent n'importe quoi)
VIDES = set("""le la les un une des du de d l au aux ce ces cet cette se sa son ses mon ma mes ton ta tes leur leurs
notre nos votre vos et ou mais donc or ni car que qui quoi dont quand comme si pour par sur sous dans avec sans chez
en y a est sont etre ai as avait fait faire fais font peut peux veux voudrais faut il ils elle elles on je tu nous vous
moi toi lui eux me te ne pas plus moins tres trop bien aussi encore deja tout tous toute toutes rien chaque meme
autre autres alors puis apres avant ici la-bas oui non ok svp stp merci truc trucs chose choses regarde regarder voir
vois vite peu beaucoup marche fonctionne cherche chercher trouve trouver mettre met mets veut va vas aller sa ca cela ceci c qu j n s t m the a an of to
in is it and or for on with that this be""".split())
_index = {"cle": None}


def _cle_fichier():
    try:
        st = os.stat(FICHIER)
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def index():
    """Mots de chaque fiche, calculés une fois et gardés dans journal/.index.pickle (refait si journal.json change)."""
    cle = _cle_fichier()
    if _index["cle"] == cle and cle:
        return _index["fiches"], _index["champs"]
    cache = FICHIER.replace("journal.json", ".index.pickle")
    try:
        import pickle
        with open(cache, "rb") as f:
            c = pickle.load(f)
        if c["cle"] == cle:
            _index.update(c)
            return c["fiches"], c["champs"]
    except Exception:
        pass
    fiches = charger()
    champs = [(frozenset(mots(f.get("titre", ""))),
               frozenset(mots(" ".join(f.get("mots", []) + f.get("fichiers", []) + [f.get("sous", "")]))),
               frozenset(mots(f.get("texte", "")))) for f in fiches]
    _index.update(cle=cle, fiches=fiches, champs=champs)
    try:
        import pickle
        with open(cache + ".tmp", "wb") as f:
            pickle.dump({"cle": cle, "fiches": fiches, "champs": champs}, f, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(cache + ".tmp", cache)
    except OSError:
        pass
    return fiches, champs


def termes_de(q):
    return list(dict.fromkeys(mots(q, vides=True)))


def chercher(q="", type_=None, fiches=None, scores=False, avec_images=None):
    """Fiches triées par pertinence (titre > mots-clés/fichiers > texte), puis les plus récentes.
    Les captures (type image) sont laissées de côté sauf avec --type image ou si on parle de capture/image."""
    if fiches is None:
        fiches, champs = index()
    else:
        champs = [(frozenset(mots(f.get("titre", ""))), frozenset(mots(" ".join(f.get("mots", []) + f.get("fichiers", []) + [f.get("sous", "")]))),
                   frozenset(mots(f.get("texte", "")))) for f in fiches]
    termes = termes_de(q)
    images = avec_images if avec_images is not None else type_ == "image" or any(t.startswith(("captur", "imag", "photo", "screen", "icon")) for t in termes)
    garder = [i for i, f in enumerate(fiches) if (f.get("type") == type_ if type_ else (images or f.get("type") != "image"))]
    if not termes:
        r = sorted((fiches[i] for i in garder), key=lambda f: (f.get("date", ""), f.get("id", 0)), reverse=True)
        return [(0, f) for f in r] if scores else r
    # valeur de chaque mot du vocabulaire pour chaque terme : calculée une seule fois (et non fiche par fiche)
    vocab = set().union(*(c for i in garder for c in champs[i])) if garder else set()
    valeurs = []
    for t in termes:
        variantes = SYN.get(t, set()) | {t}
        v = {}
        for m in vocab:
            if m in variantes:
                v[m] = 1 if m == t else 0.6
            elif len(t) >= 3 and (m.startswith(t) or (len(t) >= 4 and t in m)):
                v[m] = 0.5
            elif abs(len(m) - len(t)) <= 1 and proche(m, t):
                v[m] = 0.5
        valeurs.append(v)
    res = []
    for i in garder:
        score, trouves = 0, 0
        for v in valeurs:
            meilleur = 0
            for poids, ms in zip((3, 2, 1), champs[i]):
                for m in (ms & v.keys()):
                    meilleur = max(meilleur, poids * v[m])
            if meilleur:
                trouves += 1
                score += meilleur
        if trouves:
            res.append((score * trouves / len(termes), fiches[i]))     # bonus quand tous les mots sont trouvés
    res.sort(key=lambda r: (r[0], r[1].get("date", "")), reverse=True)
    return res if scores else [f for _, f in res]


def localiser(fiche, extrait=False):
    """Où est le code de la fiche aujourd'hui : on cherche le texte repère (les numéros de ligne changent)."""
    res = []
    for c in fiche.get("code", []):
        chemin = os.path.realpath(os.path.join(DOSSIER, c["f"]))
        r = {"f": c["f"], "a": c["a"], "ligne": None}
        try:
            if not chemin.startswith(DOSSIER + os.sep):
                raise OSError
            with open(chemin, encoding="utf-8", errors="replace") as f:
                lignes = f.read().split("\n")
        except OSError:
            res.append(r)
            continue
        i = next((k for k, l in enumerate(lignes) if c["a"] and c["a"] in l), None)
        if i is not None:
            r["ligne"] = i + 1
            if extrait:
                # le bloc : lignes suivantes plus indentées que la 1re (fonction, règle...), 40 lignes au plus
                ind = len(lignes[i]) - len(lignes[i].lstrip())
                fin = i + 1
                while "n" not in c and fin < len(lignes) and fin - i < 40:
                    l = lignes[fin]
                    if l.strip() and len(l) - len(l.lstrip()) <= ind:
                        if l.strip()[0] in "}])" or l.strip().startswith("</"):
                            fin += 1
                        break
                    fin += 1
                if "n" in c:                     # nombre de lignes imposé
                    fin = min(len(lignes), i + c["n"])
                while fin > i + 1 and not lignes[fin - 1].strip():
                    fin -= 1
                r["extrait"] = "\n".join(lignes[i:fin])
        res.append(r)
    return res


# anciens noms de sous-projets, regroupés le 07/12/2026 (clé = nom normalisé)
ANCIENS_SOUS = {"bureau, dock et fenetres": "Fenêtres et dock", "fenetres": "Fenêtres et dock", "barre du haut": "Barre de menus",
                "rechargement": "Démarrage et extinction", "journal": "Assistant IA", "tokens consommes": "Assistant IA › Tokens"}


def ajouter(type_, titre, texte="", fichiers=(), mots_cles=(), image=None, origine=None, date=None, code=(), sous="", projet=""):
    fiches = charger()
    fiche = {"id": max([f["id"] for f in fiches] or [0]) + 1, "date": date or time.strftime("%Y-%m-%d"),
             "type": type_, "titre": titre, "texte": texte, "fichiers": list(fichiers), "mots": list(mots_cles)}
    if projet and projet != "accueil":
        fiche["projet"] = projet
    if sous:
        sous = " › ".join(x.strip() for x in sous.replace(">", "›").split("›") if x.strip())
        tete, _, reste = sous.partition(" › ")
        tete = ANCIENS_SOUS.get(norm(tete), tete)           # anciens noms de groupes → nom actuel (pas de doublon)
        fiche["sous"] = tete + (" › " + reste if reste else "")
    if image:
        fiche["image"] = image
    if origine:
        fiche["origine"] = origine
    if code:
        fiche["code"] = []
        for x in code:
            if "::" not in x and re.match(r"[\w./~-]+\.\w+:", x):     # « fichier:repère » (un seul « : ») → coupé quand même
                x = x.replace(":", "::", 1)
            f, _, a = x.partition("::")
            a, _, n = a.partition("::")
            f = re.sub(r"^(~|/home/\w+)/accueil/", "", f.strip())
            if not a.strip():
                print(f"attention : repère vide pour {f} (format : --code \"fichier::texte repère\")", file=sys.stderr)
                continue
            fiche["code"].append({"f": f, "a": a, **({"n": int(n)} if n.isdigit() else {})})
        manque = [c for c in localiser(fiche) if not c["ligne"]]
        for c in manque:
            print(f"attention : repère introuvable dans {c['f']} : {c['a']}", file=sys.stderr)
        if not fiche["code"]:
            del fiche["code"]
    fiches.append(fiche)
    sauver(fiches)
    return fiche


def court(f, n=70):
    t = f.get("texte", "").replace("\n", " ")
    return f"#{f['id']} [{f['type']}] " + (f"({f['sous']}) " if f.get("sous") else "") + f["titre"] + (f" — {t[:n]}{'…' if len(t) > n else ''}" if t else "")


def main():
    p = argparse.ArgumentParser()
    s = p.add_subparsers(dest="cmd", required=True)
    c = s.add_parser("cherche"); c.add_argument("q", nargs="*"); c.add_argument("--type", choices=TYPES); c.add_argument("-n", type=int, default=4)
    v = s.add_parser("voir"); v.add_argument("id", type=int, nargs="+")
    k = s.add_parser("code"); k.add_argument("id", type=int)
    li = s.add_parser("liste"); li.add_argument("--type", choices=TYPES)
    s.add_parser("sous", help="sous-projets existants (à réutiliser avec ajoute --sous)")
    a = s.add_parser("ajoute")
    a.add_argument("--type", choices=TYPES, required=True); a.add_argument("--titre", required=True)
    a.add_argument("--texte", default=""); a.add_argument("--fichiers", default=""); a.add_argument("--mots", default="")
    a.add_argument("--image"); a.add_argument("--origine", choices=("utilisateur", "claude"))
    a.add_argument("--code", action="append", default=[])
    a.add_argument("--sous", default="", help="sous-projet, ex. « Clavier » ou « Claude Code › Modèle et quota » (voir : journal.py sous)")
    a.add_argument("--projet", default="", help="id du projet (défaut : accueil)")
    o = p.parse_args()
    if o.cmd == "cherche":
        r = chercher(" ".join(o.q), o.type)
        print("\n".join(court(f) for f in r[: o.n]) or "rien trouvé")
        if len(r) > o.n:
            print(f"(+{len(r) - o.n} autres, -n pour plus)")
    elif o.cmd == "voir":      # texte compact (pas de JSON indenté : moins de tokens à lire pour Claude)
        par_id = {f["id"]: f for f in charger()}
        for i in o.id:
            f = par_id.get(i)
            if not f:
                print(f"pas de fiche {i}")
                continue
            print(f"#{f['id']} [{f['type']}] {f.get('date', '')} " + (f"({f['sous']}) " if f.get("sous") else "") + f["titre"])
            if f.get("texte"):
                print(f["texte"])
            plus = [f"fichiers : {', '.join(f['fichiers'])}" if f.get("fichiers") else "", f"image : {f['image']}" if f.get("image") else ""]
            if any(plus):
                print(" | ".join(x for x in plus if x))
            for r in localiser(f):
                print(f"  code : {r['f']}:{r['ligne'] or '?'}  ({r['a']})")
    elif o.cmd == "code":
        f = {x["id"]: x for x in charger()}.get(o.id, {})
        if not f.get("code"):
            print(f"pas de fiche {o.id}" if not f else "cette fiche n'a pas de code")
        for r in localiser(f, True):
            print(f"--- {r['f']}:{r['ligne'] or 'repère introuvable'}")
            print(r.get("extrait", ""))
    elif o.cmd == "liste":
        for f in chercher("", o.type):
            print(f"#{f['id']} [{f['type']}] " + (f"({f['sous']}) " if f.get("sous") else "") + f["titre"])
    elif o.cmd == "sous":
        from collections import Counter
        n = Counter((f.get("projet", "accueil"), f.get("sous") or "(sans sous-projet)") for f in charger())
        for (pj, so), k in sorted(n.items()):
            print(f"{pj} : {so}  ({k})")
    else:
        sp = lambda x: [y.strip() for y in x.split(",") if y.strip()]
        f = ajouter(o.type, o.titre, o.texte, sp(o.fichiers), sp(o.mots), o.image, o.origine, code=o.code, sous=o.sous, projet=o.projet)
        print(f"fiche #{f['id']} ajoutée")


if __name__ == "__main__":
    sys.exit(main())
