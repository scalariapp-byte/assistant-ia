"""Atelier : l'équipe construit une page web morceau par morceau (fond, barre, menu, horloge...) dans le dossier d'essai.

Une IA du PC ralentit et s'embrouille quand le texte est long. Ici elle écrit un petit morceau à la fois, sans relire le reste :
1. elle fait la liste des morceaux, avec leur place à l'écran ;
2. elle écrit chaque morceau ; l'app l'assemble, teste la page et lui montre l'erreur s'il y en a une ;
3. le testeur mesure la page finie (vide, mal rempli, coupé) et refait les morceaux ratés. Un changement demandé ne refait que les morceaux concernés.
"""
import difflib
import json
import os
import re
import shutil
import time
import unicodedata

import essai

MAXI = 12                                        # morceaux par page
_tour = [0]                                      # combien d'IA de cette mission ont déjà travaillé dans l'atelier
PLAN = "morceaux/plan.json"

BASE_CSS = """*{box-sizing:border-box;margin:0}html,body{height:100%}body{font-family:'Segoe UI Variable','Segoe UI',system-ui,sans-serif;font-size:13px;color:#fff;background:#15131f}
button{font:inherit;color:inherit;background:none;border:0;cursor:pointer}
.morceau[hidden]{display:none!important}.dedans{height:100%}
.ecran{overflow:hidden}.ecran .morceau{position:fixed;overflow:hidden}
.verre{background:rgba(24,18,44,.38);backdrop-filter:blur(28px) saturate(1.7);border:1px solid rgba(255,255,255,.16);border-radius:14px;box-shadow:0 12px 40px rgba(0,0,0,.35)}
.fenetre{position:fixed;z-index:900;width:min(440px,80vw);min-height:220px;display:flex;flex-direction:column;overflow:hidden}
.fenetre>header{display:flex;align-items:center;padding:8px 8px 8px 14px;font-weight:600;cursor:move;background:rgba(255,255,255,.08)}.fenetre>header b{flex:1}
.fenetre>header button{width:30px;height:26px;border-radius:7px;font-size:16px;line-height:1}.fenetre>header button:hover{background:#e5484d}.fenetre>div{flex:1;padding:14px;overflow:auto}
.fenetre.appli{width:min(580px,90vw);height:min(420px,80vh);background:rgba(24,18,44,.72)}
.ecran .verre>.dedans>:only-child:has(>svg:only-child){height:100%;padding:5px!important}.ecran .verre>.dedans>:only-child>svg:only-child{width:100%!important;height:100%!important;display:block}
.fenetre.appli{color-scheme:dark;scrollbar-color:rgba(255,255,255,.3) transparent}
.fenetre.appli>div{display:flex;flex-direction:column;gap:10px}
:where(.appli) button{padding:7px 12px;border-radius:9px;background:rgba(255,255,255,.12);transition:.15s}:where(.appli) button:hover{filter:brightness(1.25)}:where(.appli) button.fort,:where(.appli) button.actif{background:linear-gradient(135deg,#7c5cff,#e84393)}
:where(.appli) input,:where(.appli) textarea,:where(.appli) select{font:inherit;color:#fff;background:rgba(0,0,0,.28);border:1px solid rgba(255,255,255,.18);border-radius:9px;padding:8px 10px;width:100%;outline:0;resize:none}:where(.appli) textarea{min-height:90px}:where(.appli) option{color:#000}:where(.appli) input[type=range],:where(.appli) input[type=checkbox]{width:auto;accent-color:#a56bff}:where(.appli) canvas{max-width:100%;border-radius:10px}
:where(.appli) .haut{display:flex;flex-direction:column;gap:10px}:where(.appli) .haut:only-child{flex:1;min-height:0}:where(.appli) .haut>*{flex-shrink:0}:where(.appli) .plein{flex:1;min-height:0;overflow:auto}:where(.appli) .rang{display:flex;gap:8px;align-items:center}:where(.appli) .haut>textarea{flex:1}:where(.appli) .haut>input{flex:0 0 auto}
:where(.appli) .colonnes{display:grid;grid-template-columns:170px 1fr;gap:12px;flex:1;min-height:0}:where(.appli) .colonnes>*{min-height:0;overflow:auto}
:where(.appli) .colonnes.haut{display:grid}:where(.appli) .liste>input{flex:0 0 auto!important;cursor:text}:where(.appli) .colonnes .liste{width:auto!important;max-width:none!important}
:where(.appli) .liste{display:flex;flex-direction:column;gap:5px}:where(.appli) .liste>*{text-align:left;cursor:pointer;padding:8px 10px;border-radius:9px;background:rgba(255,255,255,.08);flex-shrink:0}:where(.appli) .liste>*:hover,:where(.appli) .liste>.actif{background:rgba(165,107,255,.45)}
:where(.appli) .grille{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;align-content:start}:where(.appli) .grille button{aspect-ratio:auto!important}
:where(.appli) .carte{padding:12px;border-radius:12px;background:rgba(255,255,255,.08)}:where(.appli) .grand{font-size:20px;font-weight:700}:where(.appli) .liste .grand{font-size:13px}:where(.appli) input.grand{font-size:28px;text-align:right}:where(.appli) .doux{opacity:.65;font-size:12px}"""

BASE_JS = """window.App={
 el:i=>document.getElementById(i),
 ouvrir(i){const e=this.el(i);if(e){e.hidden=false;e._t=Date.now();App.ajuster()}},
 fermer(i){const e=this.el(i);if(e)e.hidden=true},
 basculer(i){const e=this.el(i);if(e)e.hidden?this.ouvrir(i):this.fermer(i)},
 fenetre(titre,contenu){const A=App.trouver(titre);if(A)titre=A.nom;let f=[...document.querySelectorAll('.fenetre')].find(x=>x._n===titre);if(f){f.style.display='';if(!A&&contenu)f.lastChild.innerHTML=contenu}else{const n=document.querySelectorAll('.fenetre').length;f=document.createElement('section');f._n=titre;f.className='fenetre verre';
  f.style.left=(18+n%6*4)+'vw';f.style.top=(14+n%6*5)+'vh';f.innerHTML='<header><b></b><button title="Fermer">\\u00d7</button></header><div></div>';f.querySelector('b').textContent=titre;f.lastChild.innerHTML=A?'':contenu||'';
  f.querySelector('button').onclick=()=>{f.style.display='none'};document.body.append(f);
  f.firstChild.onpointerdown=e=>{if(e.target.tagName==='BUTTON')return;const r=f.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top,m=v=>{f.style.left=v.clientX-x+'px';f.style.top=Math.max(0,v.clientY-y)+'px'};addEventListener('pointermove',m);addEventListener('pointerup',()=>removeEventListener('pointermove',m),{once:true})};
  f.onpointerdown=()=>App.devant(f);
  if(A){f.classList.add('appli');const d=f.lastChild;d.className=A.id;d.append(document.getElementById('t-'+A.id).content.cloneNode(true));App.essayer(A.id,A.f,d)}}App.devant(f);return f.lastChild},
 _z:900,devant(f){f.style.zIndex=++this._z},
 applis:[],nu:t=>t.normalize('NFD').replace(/[\\u0300-\\u036f]/g,'').toLowerCase().trim(),
 appli(id,noms,f){this.applis.push({id,noms:noms.map(this.nu),nom:noms[0],f})},
 trouver(t){t=this.nu(t);return this.applis.find(a=>a.noms.includes(t))||this.applis.find(a=>a.noms.some(n=>n.length>3&&t.split(/\\s+/).includes(n)))},
 morceau(i,f){this.essayer(i,f,this.el(i).firstElementChild)},
 essayer(i,f,d){try{f(d)}catch(e){const l=(e.stack||'').match(/:(\\d+):\\d+\\)?$/m);console.error(e.message+' (morceau '+i+(l?' ligne '+l[1]:'')+')')}},
 mesurer(){const R=[];document.querySelectorAll('.fenetre.appli>div').forEach(d=>{if(!d.querySelector('button,input,textarea,canvas,svg,select')&&d.innerText.trim().length<120)R.push([d.className,'la fenêtre est presque vide : mets un vrai contenu utile, avec des boutons qui marchent'])});if(!document.body.classList.contains('ecran'))return R;document.querySelectorAll('.morceau').forEach(m=>{if(m.hidden||m.id==='fond')return;const b=m.getBoundingClientRect();let g=1e9,h=1e9,d=0,k=0;
  m.querySelectorAll('*').forEach(e=>{if(!e.offsetParent&&!(e instanceof SVGElement))return;const t=[...e.childNodes].some(n=>n.nodeType===3&&n.data.trim());if(!t&&!/^(svg|canvas|button|input|textarea|img)$/i.test(e.tagName))return;let r;if(t){const q=document.createRange();q.selectNodeContents(e);r=q.getBoundingClientRect()}else r=e.getBoundingClientRect();if(!r.width||!r.height)return;g=Math.min(g,r.left);h=Math.min(h,r.top);d=Math.max(d,r.right);k=Math.max(k,r.bottom)});
  const petit=b.width<200&&b.height<200,l=(Math.min(d,b.right)-Math.max(g,b.left))/b.width,v=(Math.min(k,b.bottom)-Math.max(h,b.top))/b.height;let a='';
  if(d<=g)a='le morceau est vide';else if(k>b.bottom+12||d>b.right+12)a='le contenu est trop grand : il est coupé. Range-le mieux (grille, éléments plus petits, moins de lignes)';
  else if(l<(petit?.7:.5))a='le contenu est tassé sur '+Math.round(l*100)+' % de la largeur : étale-le avec une grille ou des colonnes';else if(v<(petit?.6:.45))a='le contenu ne remplit que '+Math.round(v*100)+' % de la hauteur : agrandis et répartis';
  if(a)R.push([m.id,a])});return R},
 ajuster(){if(!document.body.classList.contains('ecran'))return;document.querySelectorAll('.morceau').forEach(m=>{if(m.hidden||m.id==='fond')return;const d=m.firstElementChild;d.style.cssText='';let z=1;
  for(let k=0;k<4;k++){const r=Math.min(m.clientHeight/m.scrollHeight,m.clientWidth/m.scrollWidth);if(r>.985)break;m._r=r;z=Math.max(.6,z*r);d.style.cssText='transform-origin:0 0;transform:scale('+z+');width:'+100/z+'%;height:'+100/z+'%'}})}
};
addEventListener('click',e=>{document.querySelectorAll('.morceau[data-menu]').forEach(m=>{if(!m.hidden&&!m.contains(e.target)&&!(e.target.closest&&e.target.closest('.fenetre'))&&Date.now()-(m._t||0)>80&&e.isTrusted)m.hidden=true})});
addEventListener('resize',()=>App.ajuster());addEventListener('load',()=>{App.ajuster();let t=0;new MutationObserver(()=>{if(!t)t=setTimeout(()=>{t=0;App.ajuster()},250)}).observe(document.body,{childList:true,subtree:true});if(location.search==='?essai=1')App.applis.forEach(a=>App.fenetre(a.nom))});"""

REGLES = """Tu construis une page web morceau par morceau. Un programme assemble les morceaux. Écran : 1280 x 720 pixels.

La demande de l'utilisateur :
{mission}

Règles pour chaque morceau :
- Le programme a déjà créé la boîte du morceau à sa place, avec un style de verre flou (fond sombre transparent, texte blanc, coins arrondis). Toi, tu remplis l'intérieur.
- Pas d'Internet : aucune image, police ou bibliothèque en ligne. Icônes en emoji ou en SVG dessiné à la main, posées sur de petits carrés arrondis en couleur.
- Style moderne et soigné : dégradés, espaces réguliers, petites tailles de texte (11 à 14 px), gros chiffres pour l'heure ou la température, effet au survol.
- Textes en français, vrais noms et vraies valeurs d'exemple, jamais « App 1 » ni « Contenu ici ».
- Dans le <script>, la variable « racine » est déjà l'intérieur de ton morceau : racine.querySelector('.x'). Utilise addEventListener, jamais onclick= dans le HTML.
- Fonctions déjà prêtes : App.basculer('id') ouvre ou ferme un autre morceau ; App.fenetre('Titre', '<p>contenu</p>') ouvre une vraie fenêtre qu'on déplace et qu'on ferme. Les applis citées dans la liste des morceaux ont déjà leur contenu : App.fenetre('Nom de l\'appli') suffit.
- Un SVG a un viewBox et width:100%; height:100% dans le <style> : jamais une taille en pixels, il doit remplir sa place.
- Pour faire tourner une aiguille SVG : el.setAttribute('transform', `rotate(${{angle}} 60 60)`), sans transform-origin. Des éléments répétés (graduations, jours, icônes) se créent dans le <script> avec une boucle : jamais un commentaire à la place. Plus de 6 éléments semblables : une liste dans le <script> ([['📁','Explorateur'], …]), pas 12 fois le même HTML.
- Les noms de variables n'ont ni accent ni apostrophe : dateJour, jamais aujourd'hui.
- Tout ce qui ressemble à un bouton doit faire quelque chose."""


# ---------- les applis qui s'ouvrent dans une fenêtre ----------
# noms qui veulent dire la même appli, et ce qu'elle doit savoir faire
APPLIS = [
    (("Explorateur", "Fichiers", "Explorateur de fichiers"), "une colonne de dossiers à gauche (Bureau, Documents, Images, Téléchargements) ; un clic montre les fichiers de ce dossier à droite, en grille, avec une icône, le nom et la taille"),
    (("Navigateur", "Edge", "Web", "Internet", "Navigateur web"), "des onglets, une barre d'adresse et une page d'accueil avec 6 raccourcis colorés ; un raccourci ou une adresse affiche une petite page inventée, avec un bouton retour"),
    (("Courriel", "Messagerie", "Mail", "Messages", "E-mail"), "une liste de 5 messages inventés à gauche ; un clic affiche le message à droite ; un bouton Nouveau message ouvre un petit formulaire qui ajoute le message aux envoyés"),
    (("Musique", "Lecteur musique", "Lecteur de musique", "Spotify"), "6 chansons inventées ; un clic choisit la chanson ; lecture/pause, suivant, précédent, et une barre de temps qui avance"),
    (("Photos", "Galerie", "Images"), "une grille de 8 images faites en dégradés CSS colorés (paysages simples) ; un clic affiche l'image en grand avec précédent, suivant et retour"),
    (("Vidéo", "Films", "Lecteur vidéo", "Vidéos"), "un écran avec une petite animation dessinée dans un canvas, lecture/pause, barre de temps, et une liste de 3 vidéos qui changent l'animation"),
    (("Calendrier", "Agenda"), "le mois en cours calculé avec new Date(), en 7 colonnes, mois précédent et suivant ; un clic sur un jour permet d'ajouter un événement, montré par un point"),
    (("Notes", "Bloc-notes", "Éditeur", "Éditeur de texte", "Word"), "une liste de notes à gauche, un grand textarea à droite, boutons Nouvelle et Supprimer ; le texte est gardé quand on change de note"),
    (("Mots-clés", "Mots de passe", "Clés"), "des mots-clés en étiquettes colorées : en ajouter avec un champ, en supprimer avec une croix, les filtrer"),
    (("Dictionnaire",), "une recherche parmi 15 mots français avec leur vraie définition ; la liste se filtre en tapant ; un clic montre la définition"),
    (("Traducteur", "Traduction"), "un champ de texte français ; un bouton Traduire qui traduit mot à mot vers l'anglais ou l'espagnol avec une liste de 30 mots courants"),
    (("Calculatrice",), "un affichage et une grille de boutons faite avec la liste ['C','±','%','÷','7','8','9','×','4','5','6','-','1','2','3','+','0',',','='] ; garde en mémoire le premier nombre, l'opération et le nombre tapé ; remplace la virgule par un point avant de calculer ; la division par zéro affiche Erreur"),
    (("Jeux", "Jeu"), "un morpion contre l'ordinateur : grille 3 x 3 cliquable, message de victoire, score, bouton Rejouer"),
    (("Paramètres", "Réglages"), "des interrupteurs (Wi-Fi, Bluetooth, mode nuit), un curseur de volume et un curseur de luminosité qui change la luminosité de la page avec document.body.style.filter"),
    (("Météo",), "la météo de 3 villes inventée : un clic change de ville ; température, icône, et les 5 prochains jours"),
    (("Dessin", "Paint"), "un canvas où on dessine à la souris, 8 couleurs, taille du pinceau, bouton Effacer"),
]


def _simple(t):
    return "".join(c for c in unicodedata.normalize("NFD", t) if not unicodedata.combining(c)).lower().strip()


def _famille(nom):
    """(noms qui désignent la même appli, ce qu'elle doit faire)"""
    n = _simple(nom)
    for noms, quoi in APPLIS:
        if n in map(_simple, noms):
            return list(noms), quoi
    return [nom], f"une vraie petite appli « {nom} », simple mais utile, avec un contenu d'exemple en français et des boutons qui marchent"


def _ajouter_applis(plan):
    """Cherche les applis que la page ouvre avec App.fenetre('Nom') et les ajoute au plan. Renvoie celles du plan."""
    for m in [m for m in plan["morceaux"] if m["etat"] != "appli"]:
        try:
            code = essai.lire(f"morceaux/{m['id']}.html")
        except (OSError, ValueError):
            continue
        for _, t in re.findall(r"App\.fenetre\(\s*(['\"`])((?:\\.|(?!\1).){2,40})\1", code):
            t = t.replace("\\", "")
            deja = [_simple(n) for x in plan["morceaux"] if x["etat"] == "appli" for n in x["noms"]]
            if "$" in t or _simple(t) in deja or sum(x["etat"] == "appli" for x in plan["morceaux"]) >= 16:
                continue
            noms, quoi = _famille(t)
            plan["morceaux"].append({"id": "appli-" + (re.sub(r"[^a-z0-9]+", "-", _simple(noms[0])).strip("-") or "x")[:20], "nom": noms[0], "noms": noms, "etat": "appli", "contenu": quoi})
    return [m for m in plan["morceaux"] if m["etat"] == "appli"]


# ---------- le plan ----------
def _etat():
    d = essai._dossier()
    try:
        with open(os.path.join(d or "", PLAN), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _garder(plan):
    essai.ecrire(PLAN, json.dumps(plan, ensure_ascii=False, indent=1))


def _lignes_plan(t, deja=()):
    """Lit les lignes « id | nom | x y largeur hauteur | visible/caché/ouvert | contenu »."""
    res, vus = [], set(deja)
    for l in t.splitlines():
        c = [x.strip(" *`-") for x in l.strip().strip("|").split("|")]
        if len(c) < 5:
            continue
        n = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", c[2])]
        i = re.sub(r"[^a-z0-9]+", "-", c[0].lower()).strip("-")[:24]
        if len(n) < 4 or not i or i in vus or i == "id":
            continue
        x, y = min(95, n[0]), min(96, n[1])
        etat = "cache" if re.search(r"(?i)cach", c[3]) else "ouvert" if re.search(r"(?i)ouvert", c[3]) else "visible"
        m = {"id": i, "nom": c[1][:40] or i, "x": x, "y": y, "l": max(3, min(100 - x, n[2])), "h": max(3, min(100 - y, n[3])), "etat": etat, "contenu": " ".join(c[4:])[:900]}
        if i == "fond":
            m.update(x=0, y=0, l=100, h=100, etat="visible")
        vus.add(i)
        res.append(m)
    return res[:MAXI]


def _chevauchent(ms):
    v = [m for m in ms if m["id"] != "fond" and m["etat"] == "visible"]
    res = []
    for k, a in enumerate(v):
        for b in v[k + 1:]:
            l = min(a["x"] + a["l"], b["x"] + b["l"]) - max(a["x"], b["x"])
            h = min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"])
            if l > 0.5 and h > 0.5:
                res.append((a, b))
    return res


def _planifier(demander, mission, avis):
    consigne = ("\n\nPour l'instant, n'écris aucun code : fais la liste des morceaux.\n"
                "Première ligne : « TYPE : ecran » si tout tient sur un écran (bureau, appli, jeu, tableau de bord), « TYPE : page » pour un site qu'on fait défiler, "
                "ou « TYPE : autre » si la demande n'est pas quelque chose à regarder dans une page web.\n"
                "Puis une ligne par morceau, 4 à 11 morceaux, exactement sous cette forme :\n"
                "id | nom | x y largeur hauteur | visible ou caché ou ouvert | contenu précis\n"
                "x y largeur hauteur : en pourcentage de l'écran. Le premier morceau s'appelle fond (0 0 100 100) : c'est le décor. Les morceaux visibles ne se touchent pas. "
                "« caché » : un menu fermé au départ ; « ouvert » : un menu ouvert au départ qu'un clic ailleurs ferme. Respecte les places données par l'utilisateur.\n"
                "Exemple : horloge | Horloge | 42 3 12 18 | visible | horloge ronde à aiguilles qui avance, graduations fines")
    demande = (f"Avis de l'équipe :\n{avis[:1500]}\n\n" if avis else "") + "Donne la liste maintenant."
    t = demander(consigne, demande, 1400)
    ty = re.search(r"(?i)type\s*:\s*\W*(ecran|écran|page|autre)", t)
    ty = ty[1].lower().replace("é", "e") if ty else "ecran"
    ms = _lignes_plan(t)
    if ty == "autre" or len(ms) < 3:
        return None
    ch = _chevauchent(ms) if ty == "ecran" else []
    if ch:
        t2 = demander(consigne, demande + "\n\nTa liste d'avant :\n" + t[:3000] + "\n\nCes morceaux se touchent : " + ", ".join(f"{a['id']} et {b['id']}" for a, b in ch)
                      + ". Redonne toute la liste avec des places corrigées.", 1400)
        ms2 = _lignes_plan(t2)
        if len(ms2) >= len(ms) - 1 and len(_chevauchent(ms2)) < len(ch):
            ms = ms2
    if not any(m["id"] == "fond" for m in ms):
        ms.insert(0, {"id": "fond", "nom": "Fond", "x": 0, "y": 0, "l": 100, "h": 100, "etat": "visible", "contenu": "un beau décor en dégradé qui va avec la demande"})
    return {"type": ty, "mission": mission[:6000], "morceaux": ms}


# ---------- assembler la page ----------
def _parties(code):
    """Sépare le HTML, le style et le script d'un morceau."""
    m = re.search(r"```(?:html)?[^\n]*\n(.*?)(?:\n```|\Z)", code, re.S)
    code = m[1] if m else code
    css = "\n".join(re.findall(r"(?is)<style[^>]*>(.*?)(?:</style>|\Z)", code))
    js = "\n".join(re.findall(r"(?is)<script[^>]*>(.*?)(?:</script>|\Z)", code))
    h = re.sub(r"(?is)<(style|script)[^>]*>.*?(</\1>|\Z)", "", code)
    js = re.sub(r"(?m)^\s*(?:const|let|var)\s+racine\s*=[^;\n]*;?\s*$", "", js)      # « racine » existe déjà
    if re.search(r"rotate\([^)]*,", js + code):                  # rotation SVG autour d'un point : transform-origin la décalerait une deuxième fois
        css = re.sub(r"transform-origin\s*:[^;}]*;?", "", css)
    h = re.sub(r"(?i)</?(html|head|body|!doctype|meta|title|link)\b[^>]*>", "", h).strip()
    return h, css.strip(), js.strip()


def _images_cles(css):
    """Sort les @keyframes du style : ils doivent rester en dehors de @scope."""
    cles, reste, i = [], "", 0
    for m in re.finditer(r"@(?:-webkit-)?keyframes[^{]*\{", css):
        if m.start() < i:
            continue
        n, j = 1, m.end()
        while j < len(css) and n:
            n += {"{": 1, "}": -1}.get(css[j], 0)
            j += 1
        reste += css[i:m.start()]
        cles.append(css[m.start():j])
        i = j
    return "\n".join(cles), reste + css[i:]


def assembler(plan):
    corps, styles, scripts = [], [], []
    ecran = plan["type"] == "ecran"
    for k, m in enumerate(plan["morceaux"]):
        try:
            h, css, js = _parties(essai.lire(f"morceaux/{m['id']}.html"))
        except (OSError, ValueError):
            continue
        i = m["id"]
        if m["etat"] == "appli":
            cles, css = _images_cles(css)
            corps.append(f'<template id="t-{i}">\n{h}\n</template>')
            styles.append(f"<style>\n{cles}\n@scope (.{i}) {{\n{css}\n}}\n</style>")
            scripts.append(f"<script>App.appli('{i}', {json.dumps(m['noms'], ensure_ascii=False)}, racine => {{\n{js}\n}})</script>")
            continue
        z = 0 if i == "fond" else 50 + k if m["etat"] != "visible" else 10 + k
        place = f"left:{m['x']}%;top:{m['y']}%;width:{m['l']}%;height:{m['h']}%;z-index:{z}" if ecran else ("position:fixed;inset:0;z-index:-1" if i == "fond" else "")
        corps.append(f'<section id="{i}" class="morceau{"" if i == "fond" or not ecran else " verre"}" style="{place}"{" data-menu" if m["etat"] != "visible" else ""}'
                     f'{" hidden" if m["etat"] == "cache" else ""}><div class="dedans">\n{h}\n</div></section>')
        cles, css = _images_cles(css)
        if css.strip() or cles:
            styles.append(f"<style>\n{cles}\n@scope (#{i}) {{\n{css}\n}}\n</style>")
        if js:
            scripts.append(f"<script>App.morceau('{i}', racine => {{\n{js}\n}})</script>")
    socle = _socle("pc.js")
    titre = re.sub(r"[<>&]", "", plan.get("mission", "Essai"))[:60]
    essai.ecrire("index.html", f'<!DOCTYPE html>\n<html lang="fr">\n<head>\n<meta charset="UTF-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>{titre}</title>\n'
                 f"<style>\n{BASE_CSS}\n</style>\n" + "\n".join(styles) + f"\n<script>\n{BASE_JS}\n</script>\n{'<script id=socle>' + socle + '</script>' if socle else ''}\n</head>\n<body{' class=ecran' if ecran else ''}>\n" + "\n".join(corps) + "\n" + "\n".join(scripts) + "\n</body>\n</html>")


def _socle(nom):
    """Fonctions déjà prêtes propres à ce projet (pc.js) et leur mode d'emploi pour les IA (pc.txt)."""
    try:
        return essai.lire("morceaux/" + nom)
    except (OSError, ValueError):
        return ""


def _erreurs():
    bon, vu = essai.verifier()
    if bon or "vide à l'écran" in vu:               # seul le fond est posé : pas encore de texte, c'est normal
        return []
    return [l[2:] for l in vu.splitlines() if l.startswith("- ")] or [vu]


# ---------- écrire un morceau ----------
def _nu(e):
    """L'erreur sans son numéro de ligne, qui change quand la page grandit."""
    return re.sub(r"ligne \d+", "", e)


def _faire(demander, plan, m, note, changer=""):
    """Écrit (ou refait) un morceau, l'essaie dans la page, et garde l'ancien si le nouveau est raté."""
    f = f"morceaux/{m['id']}.html"
    try:
        avant = essai.lire(f)
    except (OSError, ValueError):
        avant = ""
    autres = "\n".join(f"- {x['id']} : {x['nom']}" + ("" if x["etat"] == "visible" else " (appli : App.fenetre('" + x["nom"] + "'))" if x["etat"] == "appli" else " (menu : App.basculer('" + x["id"] + "'))") for x in plan["morceaux"])
    appli = m["etat"] == "appli"
    l, h = (550, 350) if appli else (round(1280 * m["l"] / 100), round(720 * m["h"] / 100))
    texte = (("" if appli else f"Les morceaux de la page :\n{autres}\n\n") + f"Écris maintenant SEULEMENT le morceau « {m['nom']} » (id {m['id']}).\nContenu : {m['contenu']}\n")
    if m["id"] == "fond":
        texte += ("C'est le décor, derrière tout : il remplit tout l'écran, sans texte ni bouton. Un seul élément en position:absolute; inset:0, avec un SVG (viewBox=\"0 0 1280 720\", "
                  "preserveAspectRatio=\"none\", width et height 100%) : un <rect> en grand dégradé, puis 6 à 8 vagues <path> l'une devant l'autre. CHAQUE vague traverse tout l'écran, du bord gauche au bord droit, avec des courbes larges, puis se ferme sous l'écran, exactement comme : d=\"M-50 380 C 250 180, 480 560, 760 360 S 1150 120, 1330 260 L 1330 770 L -50 770 Z\". Change les hauteurs à chaque vague, de la plus haute à la plus basse. Chaque vague a son linearGradient horizontal de 3 couleurs vives qui change de la gauche vers la droite.\n")
    elif appli:
        texte += ("C'est l'intérieur de la fenêtre de cette appli (550 x 350 pixels, la barre de titre existe déjà). L'appli doit vraiment marcher. Remplis la fenêtre : height:100%. "
                  "Dans le <script>, cherche les éléments avec racine.querySelector, pas document.getElementById.\n"
                  "N'écris PAS de style : tout est déjà décoré. Balises prêtes : button (classes fort, actif), input, textarea. Classes prêtes : colonnes (liste à gauche, détail à droite), liste (ses enfants cliquables, actif = choisi), "
                  "grille (4 colonnes), haut (empile sur toute la hauteur), plein (prend la place qui reste), rang (côte à côte), carte, grand (gros chiffre), doux (petit texte). Un petit <style> seulement pour ce qui manque vraiment.\n"
                  "Écris court : très peu de HTML, les données dans une liste du <script>, les éléments créés par une boucle. 45 lignes au maximum. Choisis l'action d'un bouton d'après son textContent, avec exactement le même caractère dans la liste et dans le test.\n")
    elif plan["type"] == "ecran":
        texte += f"Sa boîte fait {l} x {h} pixels : remplis-la bien, sans dépasser. Mets du padding à l'intérieur, pas de position:fixed.\n"
    else:
        texte += "Il prend toute la largeur de la page, sa hauteur suit son contenu.\n"
    if changer:
        texte += f"\nCe qu'il faut changer : {changer}\nGarde le reste.\n"
    if avant:
        texte += f"\nSon code actuel :\n```html\n{avant[:9000]}\n```\n"
    texte += "\nRéponds seulement avec un bloc ```html : le HTML de l'intérieur, puis un <style>, puis un <script> si besoin. 90 lignes au maximum, une règle CSS par ligne, sans commentaires."
    connues = {_nu(e) for e in _erreurs()} if any(os.path.isfile(os.path.join(essai._dossier(), f"morceaux/{x['id']}.html")) for x in plan["morceaux"]) else set()
    suite, probleme = texte, ""
    for essai_n in range(2):
        code = demander("", suite, 2200 if appli else 3500)
        hh, css, js = _parties(code)
        if hh and m["id"] != "fond" and ("</script>" not in code if appli else not css or "</style>" not in code):      # coupée avant la fin : elle écrit la suite
            note(f"{m['nom']} : long, elle écrit la suite")
            _, css, js = _parties(demander("", f"Voici le HTML du morceau « {m['nom']} » (boîte de {l} x {h} pixels, contenu voulu : {m['contenu']}) :\n```html\n{hh[:7000]}\n```\n"
                                           "Il manque son style et son script. Réponds seulement avec un bloc ```html contenant un <style> court (grilles en display:grid, icônes sur petits carrés colorés, "
                                           "espaces adaptés à la boîte) puis un <script>. Ne redonne pas le HTML.", 2600))
        if changer and avant and essai_n == 0 and difflib.SequenceMatcher(None, avant, code, autojunk=False).quick_ratio() > .97 and re.sub(r"\s", "", hh) in re.sub(r"\s", "", avant):
            note(f"{m['nom']} : elle a recopié l'ancien, elle recommence de zéro")      # sans l'ancien code sous les yeux
            suite = texte.split("\nSon code actuel :\n")[0] + f"\nContenu voulu, à refaire entièrement : {changer}\n" + texte[texte.rindex("\nRéponds seulement"):]
            continue
        if not (hh or css):
            probleme = "réponse vide"
            continue
        propre = hh + (f"\n<style>\n{css}\n</style>" if css else "") + (f"\n<script>\n{js}\n</script>" if js else "")
        essai.ecrire(f, propre)
        assembler(plan)
        err = [e for e in _erreurs() if _nu(e) not in connues]
        if not err:
            return True
        page = essai.lire_tout("index.html")
        err = [e + (f" : la ligne est « {page[int(n[1]) - 1].strip()[:140]} »" if (n := re.search(r"ligne (\d+)", e)) and 0 < int(n[1]) <= len(page) else "") for e in err]
        probleme = err[0]
        note(f"{m['nom']} : erreur trouvée, elle corrige ({probleme[:120]})")
        suite = texte + f"\n\nTon code d'avant :\n```html\n{propre[:8000]}\n```\nL'essai a trouvé : {' ; '.join(err)[:600]}\nCorrige et redonne le morceau entier."
    if avant:                                      # l'ancien marchait : on le remet
        essai.ecrire(f, avant)
        assembler(plan)
        note(f"{m['nom']} : nouvel essai raté, l'ancien est gardé")
        return False
    try:                                           # sans ses boutons, il s'affiche au moins
        hh, css, _ = _parties(essai.lire(f))
        essai.ecrire(f, hh + f"\n<style>\n{css}\n</style>")
        assembler(plan)
        if not [e for e in _erreurs() if _nu(e) not in connues]:
            note(f"{m['nom']} : affiché, mais ses boutons ne marchent pas ({probleme[:80]})")
            return True
        os.remove(essai._chemin(essai._dossier(), f))
        assembler(plan)
    except (OSError, ValueError):
        pass
    note(f"{m['nom']} : raté, laissé de côté ({probleme[:80]})")
    return False


def debut():
    _tour[0] = 0


def oublier():
    """Claude va modifier la page à la main : elle n'est plus montée par morceaux."""
    d = essai._dossier()
    if d and os.path.isdir(os.path.join(d, "morceaux")):
        shutil.rmtree(os.path.join(d, "morceaux"), ignore_errors=True)


def _refaire(demander, plan, a_faire, note, avance):      # ce qui est fait reste, même si la mission est arrêtée en route
    faits, rates = [], []
    for k, (m, quoi) in enumerate(a_faire):
        avance(k, len(a_faire), m["nom"])
        if _faire(demander, plan, m, note, quoi):
            faits.append(m["nom"])
            note(f"{m['nom']} : refait ({k + 1} sur {len(a_faire)})")
        else:
            rates.append(m["nom"])
    return ("C'est changé : " + ", ".join(faits) + (". Pas réussi : " + ", ".join(rates) if rates else "") + ". Regarde l'aperçu.") if faits else "Mes corrections n'ont pas marché : la page d'avant est gardée."


def travailler(modele, mission, avis, demander_ia, note, avance):
    """Le tour d'une IA dans l'atelier. Renvoie sa réponse, ou None si la demande ne se fait pas par morceaux."""
    plan, premier = _etat(), _tour[0] == 0
    _tour[0] += 1
    d = essai._dossier()
    if not plan:
        if not d or essai._fichiers(d):
            return None

    def demander(en_plus, texte, maxi):
        but = "Un faux bureau Windows en verre flou, dont les applis s'ouvrent dans des fenêtres." if "intérieur de la fenêtre de cette appli" in texte else (plan or {}).get("mission") or mission[:6000]
        return demander_ia(REGLES.format(mission=but) + "\n" + _socle("pc.txt") + en_plus, texte, maxi)       # consigne courte pour une appli : elle écrit plus vite

    if not plan:                                   # ---- première fois : tout construire ----
        avance(0, 10, "la liste des morceaux")
        plan = _planifier(lambda c, t, n: demander_ia(REGLES.format(mission=mission[:6000]) + c, t, n), mission, avis)
        if not plan:
            return None
        _garder(plan)
        ms = plan["morceaux"]
        note(f"{len(ms)} morceaux à faire : " + ", ".join(m["nom"] for m in ms))
        faits = []
        for k, m in enumerate(ms):
            avance(k, len(ms), m["nom"])
            t = time.time()
            if _faire(demander, plan, m, note):
                faits.append(m["nom"])
                note(f"{m['nom']} : fait en {time.time() - t:.0f} s ({k + 1} sur {len(ms)})")
        avance(len(ms), len(ms), "la fin")
        return f"La page est construite : {len(faits)} morceaux sur {len(ms)} ({', '.join(faits)}). Regarde l'aperçu dans la fenêtre Essai."

    # ---- la page existe : un changement demandé, ou le testeur qui relit ----
    avance(0, 4, "mesure la page")
    if not premier:
        _erreurs()                                 # ouvre la page : l'app mesure chaque morceau (App.mesurer)
        avis = {x[0]: x[1] for x in essai.DERNIER["avis"]}
        a_faire = [(m, avis[m["id"]]) for m in plan["morceaux"] if m["id"] in avis][:3]
        if not a_faire:
            return "J'ai ouvert la page, essayé ses boutons et mesuré chaque morceau : rien à corriger."
        note("à corriger : " + " ; ".join(f"{m['nom']} ({q})" for m, q in a_faire)[:500])
        return _refaire(demander, plan, a_faire, note, avance)
    manquent = [(m, "") for m in plan["morceaux"] if not os.path.isfile(os.path.join(d, "morceaux", m["id"] + ".html"))]
    if manquent:                                   # mission arrêtée en route : elle finit ce qui n'est pas encore construit
        note("à construire : " + ", ".join(m["nom"] for m, _ in manquent))
        return _refaire(demander, plan, manquent, note, avance)
    applis = _ajouter_applis(plan)
    liste = "\n".join(f"{m['id']} | {m['nom']} | fenêtre de cette appli" if m["etat"] == "appli" else f"{m['id']} | {m['nom']} | {m['x']:g} {m['y']:g} {m['l']:g} {m['h']:g} | {m['etat']} | {m['contenu'][:200]}" for m in plan["morceaux"])
    combien = 5
    t = demander("\n\nLa page existe déjà. N'écris pas de code maintenant.",
                 f"Les morceaux de la page :\n{liste}\n\n" + f"Le changement demandé par l'utilisateur :\n{mission[:2500]}"
                 + f"\n\nQuels morceaux faut-il refaire ? {combien} au maximum (les applis ne comptent pas), une ligne par morceau : id | ce qu'il faut changer, précisément."
                 "\nPour un morceau à ajouter : id | nom | x y largeur hauteur | visible ou caché | contenu.\nPour donner un vrai contenu aux fenêtres des applis : applis | toutes, ou les noms des applis concernées.\nSi rien n'est à faire, réponds RIEN.", 700)
    a_faire, fenetres = [], []
    for l in t.splitlines():
        c = [x.strip(" *`-") for x in l.strip().strip("|").split("|")]
        if len(c) > 1 and re.fullmatch(r"applis?|fen[eê]tres?", c[0].lower()):
            dites = [m for m in applis if any(re.search(r"\b" + re.escape(_simple(n)) + r"\b", _simple(" ".join(c[1:]))) for n in m["noms"])]
            fenetres = dites if dites and "tou" not in c[1].lower() else applis
            continue
        if re.fullmatch(r"(?i)(rien.*|aucun changement.*|ok|-*)\W*", c[-1]):       # « note | … | RIEN » : pas la peine de la refaire
            continue
        m = next((m for m in plan["morceaux"] if m["id"] == c[0].lower()), None)
        if m and len(c) > 1 and not any(m is x for x, _ in a_faire):
            if len(c) >= 5 and m["etat"] != "appli":     # la ligne entière redonnée : place ou contenu changés
                n = _lignes_plan(l)
                if n:
                    m.update({k: n[0][k] for k in ("x", "y", "l", "h", "etat")})
            a_faire.append((m, " ".join(c[4:] if len(c) >= 5 else c[1:])))
        elif len(c) >= 5:
            n = _lignes_plan(l, [m["id"] for m in plan["morceaux"]])
            if n and len(plan["morceaux"]) < MAXI + 3:
                plan["morceaux"].append(n[0])
                a_faire.append((n[0], ""))
    if re.search(r"(?i)toutes (?:les|ses) (?:fen[eê]tres|applis?)|\bles fen[eê]tres\b", mission):
        fenetres = applis                          # demandé en toutes lettres : aucune appli n'est oubliée
    a_faire = [x for x in a_faire if x[0] not in fenetres][:combien] + [(m, "") for m in fenetres]
    if not a_faire:
        return "Je n'ai pas trouvé quel morceau changer. Redis-le en nommant la partie : le menu, la barre, l'horloge…"
    a_faire = [x for k, x in enumerate(a_faire) if not any(x[0] is y[0] for y in a_faire[:k])]
    _garder(plan)
    return _refaire(demander, plan, a_faire, note, avance)
