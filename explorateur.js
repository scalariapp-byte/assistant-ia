// ---------- Fichiers : explorateur du PC et du Pi 5, façon Finder ----------
// PC (dossier perso) : lecture et modifications. Pi 5 (/mnt/pi5) : lecture seule (on peut copier vers le PC).
// Les fichiers peuvent être donnés à Claude (menu, bouton, ou bouton + de Claude qui ouvre l'explorateur).
const PERSO = '/home/lenovo';
const CORBEILLE = PERSO + '/.local/share/Trash/files';
const LIEUX = [
  { groupe: 'Favoris', items: [
    ['Dossier perso', PERSO, 'maison'], ['Bureau', PERSO + '/Bureau', 'ecran'], ['Documents', PERSO + '/Documents', 'doc'],
    ['Téléchargements', PERSO + '/Téléchargements', 'telech'], ['Images', PERSO + '/Images', 'image'],
    ['Musique', PERSO + '/Musique', 'musique'], ['Vidéos', PERSO + '/Vidéos', 'video'], ['Envoyés à Claude', PERSO + '/accueil/envois', 'claude'],
  ] },
  { groupe: 'Pi 5', items: [['Disque fichier', '/mnt/pi5/disque-fichier', 'disque'], ['Impression 3D', '/mnt/pi5/impression-3d', 'disque']] },
  { groupe: 'Autres', items: [['Corbeille', CORBEILLE, 'corbeille']] },
];
const LIEUX_RAPIDES = () => [
  { t: 'Précédent', f: () => exHistorique(-1), off: () => !estOuverte('fen-fichiers') || exIdx <= 0 },
  { t: 'Suivant', f: () => exHistorique(1), off: () => !estOuverte('fen-fichiers') || exIdx >= exHist.length - 1 },
  { t: 'Dossier parent', f: () => exParent(), off: () => !estOuverte('fen-fichiers') || !exParentDe(exChemin) },
  '-',
  ...LIEUX.flatMap(g => g.items).map(([t, c]) => ({ t, f: () => { ouvrirFichiers(); exAller(c); } })),
];

// Petites icônes de la colonne de gauche (traits, couleur d'accent)
const PICTOS = {
  maison: '<path d="M3 10l7-6 7 6v7h-4.5v-4.5h-5V17H3z"/>', ecran: '<rect x="2.5" y="4" width="15" height="10" rx="1.5"/><path d="M7 17h6M10 14v3"/>',
  doc: '<path d="M5 2.5h7l3.5 3.5v11.5H5z"/><path d="M12 2.5V6h3.5M7.5 10h5M7.5 13h5"/>', telech: '<circle cx="10" cy="10" r="7.5"/><path d="M10 6v7M7 10.5l3 3 3-3"/>',
  image: '<rect x="2.5" y="4" width="15" height="12" rx="1.5"/><circle cx="7" cy="8.5" r="1.5"/><path d="M3 15l4.5-4 3.5 3 2.5-2 4 3.5"/>',
  musique: '<path d="M8 15.5V4.5l8-2v11"/><circle cx="6" cy="15.5" r="2"/><circle cx="14" cy="13.5" r="2"/>',
  video: '<rect x="2.5" y="5" width="11" height="10" rx="1.5"/><path d="M13.5 9l4-2.5v7l-4-2.5"/>',
  claude: '<path d="M10 2.5v15M2.5 10h15M4.7 4.7l10.6 10.6M15.3 4.7L4.7 15.3"/>',
  disque: '<rect x="2.5" y="5" width="15" height="10" rx="2"/><circle cx="14" cy="10" r="1"/><path d="M5.5 10h5"/>',
  corbeille: '<path d="M4 5.5h12M8 5.5V3.5h4v2M5.5 5.5l1 11.5h7l1-11.5"/>',
};
const picto = n => `<svg viewBox="0 0 20 20" class="ex-picto">${PICTOS[n] || ''}</svg>`;

// Grandes icônes
const COULEURS = { pdf: '#e5484d', image: '#30a46c', video: '#8e4ec6', audio: '#e93d82', texte: '#0090ff', autre: '#8b8d98' };
const SVG_DOSSIER = '<svg viewBox="0 0 64 52" class="ex-svg"><path d="M3 9a4 4 0 0 1 4-4h15l5 5h30a4 4 0 0 1 4 4v3H3z" fill="#2f86d9"/>' +
  '<path d="M3 15h58v30a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4z" fill="#62b0f2"/><path d="M3 15h58v3H3z" fill="#7cc0f6"/></svg>';
function svgFichier(e) {
  const ext = (e.nom.includes('.') ? e.nom.split('.').pop() : '').slice(0, 4).toUpperCase() || 'DOC';
  return `<svg viewBox="0 0 48 60" class="ex-svg"><path d="M5 2h27l13 13v41a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2z" fill="#f2f2f5"/>` +
    `<path d="M32 2v11a2 2 0 0 0 2 2h11z" fill="#c8c8d0"/><rect x="3" y="38" width="42" height="13" rx="2" fill="${COULEURS[e.type] || COULEURS.autre}"/>` +
    `<text x="24" y="48" font-size="9" font-weight="bold" fill="#fff" text-anchor="middle" font-family="DejaVu Sans">${echapper(ext)}</text></svg>`;
}
const urlFs = c => '/fs/fichier?chemin=' + encodeURIComponent(c);
function iconeElement(e, chemin) {
  if (e.dossier) return SVG_DOSSIER;
  if (e.type === 'image' && e.taille < 25e6) return `<img class="ex-vignette" loading="lazy" src="${urlFs(chemin)}" alt="" draggable="false">`;
  return svgFichier(e);
}
const tailleTexte = o => o == null ? '' : o >= 1e9 ? (o / 1e9).toFixed(1).replace('.', ',') + ' Go' : o >= 1e6 ? (o / 1e6).toFixed(1).replace('.', ',') + ' Mo' :
  o >= 1e3 ? Math.round(o / 1e3) + ' Ko' : o + ' octets';
const TYPES_NOMS = { dossier: 'Dossier', image: 'Image', video: 'Vidéo', audio: 'Audio', pdf: 'Document PDF', texte: 'Texte', autre: 'Document' };
function dateTexte(t) {
  const d = new Date(t * 1000), auj = new Date();
  const h = d.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
  if (d.toDateString() === auj.toDateString()) return "Aujourd'hui à " + h;
  auj.setDate(auj.getDate() - 1);
  if (d.toDateString() === auj.toDateString()) return 'Hier à ' + h;
  return d.toLocaleDateString('fr-FR', { day: 'numeric', month: 'short', year: 'numeric' }) + ' à ' + h;
}

// ---------- État ----------
let exChemin = '', exHist = [], exIdx = -1, exElements = [], exVisibles = [], exSel = new Set(), exAncre = -1;
let exEcriture = false, exLibre = null, exCaches = false, exVue = localStorage.getItem('ex-vue') || 'icones';
let exPresse = null, exChoix = false, exDernierClic = { i: -1, t: 0 };
const plein = e => (exChemin === '/' ? '' : exChemin) + '/' + e.nom;
const nomLieu = c => (LIEUX.flatMap(g => g.items).find(l => l[1] === c) || [])[0];
function exParentDe(c) {
  if (!c || c === PERSO || LIEUX.flatMap(g => g.items).some(l => l[1] === c && !c.startsWith(PERSO + '/'))) return '';
  const p = c.slice(0, c.lastIndexOf('/')) || '/';
  return p.startsWith(PERSO) || p.startsWith('/mnt/pi5/') ? p : '';
}

async function exAller(chemin, opts = {}) {
  $('ex-zone').innerHTML = '<div class="ex-vide">Chargement…</div>';
  const r = await api('/api/fs/liste?chemin=' + encodeURIComponent(chemin) + (exCaches ? '&caches=1' : ''));
  if (!r || r.erreur) {
    $('ex-zone').innerHTML = `<div class="ex-vide">${echapper(r ? r.erreur : 'Le serveur ne répond pas')}</div>`;
    exElements = []; exVisibles = []; exSel.clear(); exChemin = chemin; exEcriture = false;
  } else {
    exChemin = r.chemin; exElements = r.elements; exEcriture = r.ecriture; exLibre = r.libre;
    exSel.clear(); exAncre = -1;
  }
  if (opts.historique !== false && exHist[exIdx] !== exChemin) { exHist = exHist.slice(0, exIdx + 1); exHist.push(exChemin); exIdx = exHist.length - 1; }
  $('ex-recherche').value = '';
  if (r && !r.erreur) exRendre(opts.selection);
  exMajBarre();
}
// ---------- Onglets (comme l'Explorateur de Windows 11) ----------
let exOnglets = [], exOng = 0;
function exGarderOnglet() { exOnglets[exOng] = { chemin: exChemin, hist: exHist, idx: exIdx }; }
function exNouvelOnglet(chemin) {
  exGarderOnglet(); exOng = exOnglets.length; exHist = []; exIdx = -1;
  exOnglets.push({ chemin, hist: [], idx: -1 }); exAller(chemin || PERSO);
}
function exChoisirOnglet(i) {
  if (i === exOng || !exOnglets[i]) return;
  exGarderOnglet(); exOng = i; const o = exOnglets[i];
  exHist = o.hist; exIdx = o.idx; exAller(o.chemin, { historique: false });
}
function exFermerOnglet(i) {
  if (exOnglets.length < 2) return fermerFichiers();
  exGarderOnglet(); exOnglets.splice(i, 1);
  const n = Math.min(i < exOng ? exOng - 1 : exOng, exOnglets.length - 1); exOng = -1; exChoisirOnglet(n);
}
function exMajOnglets() {
  exGarderOnglet();
  const z = $('ex-onglets'); z.innerHTML = '';
  exOnglets.forEach((o, i) => {
    const b = document.createElement('div'); b.className = 'ex-onglet' + (i === exOng ? ' actif' : '');
    const t = document.createElement('span'); t.textContent = nomLieu(o.chemin) || o.chemin.split('/').pop() || '/';
    const x = document.createElement('button'); x.textContent = '×'; x.title = "Fermer l'onglet";
    x.onclick = e => { e.stopPropagation(); exFermerOnglet(i); };
    b.onclick = () => exChoisirOnglet(i);
    b.onauxclick = e => { if (e.button === 1) exFermerOnglet(i); };
    b.append(t, x); z.append(b);
  });
  const plus = document.createElement('button'); plus.className = 'ex-plus'; plus.textContent = '+'; plus.title = 'Nouvel onglet (Ctrl+T)';
  plus.onclick = () => exNouvelOnglet(exChemin); z.append(plus);
}
function exHistorique(sens) {
  const i = exIdx + sens;
  if (i < 0 || i >= exHist.length) return;
  exIdx = i; exAller(exHist[i], { historique: false });
}
function exParent() {
  const p = exParentDe(exChemin);
  if (p) exAller(p, { selection: exChemin.split('/').pop() });
}
function exMajBarre() {
  const lieu = nomLieu(exChemin);
  $('ex-titre').textContent = lieu || exChemin.split('/').pop() || '/';
  exMajOnglets();
  $('ex-prec').disabled = exIdx <= 0; $('ex-suiv').disabled = exIdx >= exHist.length - 1;
  document.querySelectorAll('.ex-lieu').forEach(b => b.classList.toggle('actif', b.dataset.chemin === exChemin));
  document.querySelectorAll('.ex-vues button').forEach(b => b.classList.toggle('actif', b.dataset.vue === exVue));
  const sel = exSelection();
  $('ex-b-dossier').disabled = !exEcriture;
  $('ex-b-claude').disabled = !sel.some(e => !e.dossier);
  $('ex-b-corbeille').disabled = !exEcriture || !sel.length;
  $('ex-b-corbeille').style.display = exChemin === CORBEILLE ? 'none' : '';
  $('ex-b-vider').style.display = exChemin === CORBEILLE ? '' : 'none';
  $('ex-b-vider').disabled = !exElements.length;
  const n = exVisibles.length;
  $('ex-statut').textContent = (sel.length ? `${sel.length} sur ${n} sélectionné${sel.length > 1 ? 's' : ''}` : `${n} élément${n > 1 ? 's' : ''}`) +
    (exLibre != null ? ` · ${tailleTexte(exLibre)} disponibles` : '') + (exChemin.startsWith('/mnt/pi5') ? ' · lecture seule' : '');
  if (fenActive === 'fen-fichiers') majBarre();
}
const exSelection = () => [...exSel].sort((a, b) => a - b).map(i => exVisibles[i]).filter(Boolean);

function exRendre(selectionNom) {
  const q = $('ex-recherche').value.trim().toLowerCase();
  exVisibles = q ? exElements.filter(e => e.nom.toLowerCase().includes(q)) : exElements.slice();
  const zone = $('ex-zone');
  zone.className = 'vue-' + exVue;
  if (!exVisibles.length) {
    zone.innerHTML = `<div class="ex-vide">${q ? 'Aucun résultat' : exChemin === CORBEILLE ? 'La corbeille est vide' : 'Dossier vide'}</div>`;
  } else if (exVue === 'liste') {
    zone.innerHTML = '<div class="ex-entete"><span class="n">Nom</span><span class="d">Date de modification</span><span class="s">Taille</span><span class="ty">Type</span></div>' +
      exVisibles.map((e, i) => `<div class="ex-el" data-i="${i}"><span class="n"><span class="ic">${e.dossier ? SVG_DOSSIER : svgFichier(e)}</span>` +
        `<span class="nom">${echapper(e.nom)}</span></span><span class="d">${dateTexte(e.date)}</span><span class="s">${e.dossier ? '—' : tailleTexte(e.taille)}</span>` +
        `<span class="ty">${TYPES_NOMS[e.type] || ''}</span></div>`).join('');
  } else {
    zone.innerHTML = exVisibles.map((e, i) => `<div class="ex-el" data-i="${i}"><div class="ic">${iconeElement(e, plein(e))}</div>` +
      `<div class="nom">${echapper(e.nom)}</div></div>`).join('');
  }
  if (selectionNom) {
    const i = exVisibles.findIndex(e => e.nom === selectionNom);
    if (i >= 0) { exSel = new Set([i]); exAncre = i; }
  }
  exMajSelection(true);
}
function exMajSelection(defiler) {
  document.querySelectorAll('#ex-zone .ex-el').forEach(el => el.classList.toggle('sel', exSel.has(+el.dataset.i)));
  if (defiler && exAncre >= 0) document.querySelector(`#ex-zone .ex-el[data-i="${exAncre}"]`)?.scrollIntoView({ block: 'nearest' });
  exMajBarre();
}

// ---------- Clics, doigt, menu contextuel ----------
$('ex-zone').addEventListener('click', e => {
  const el = e.target.closest('.ex-el');
  if (!el) { if (!e.target.closest('.ex-entete')) { exSel.clear(); exMajSelection(); } return; }
  if (el.querySelector('input')) return;
  const i = +el.dataset.i, maintenant = Date.now();
  // double appui (souris ou doigt) : ouvrir
  if (exDernierClic.i === i && maintenant - exDernierClic.t < 450 && !e.ctrlKey && !e.shiftKey) { exDernierClic.i = -1; return exOuvrir(i); }
  exDernierClic = { i, t: maintenant };
  if (e.shiftKey && exAncre >= 0) {
    exSel = new Set(); for (let k = Math.min(exAncre, i); k <= Math.max(exAncre, i); k++) exSel.add(k);
  } else if (e.ctrlKey) { exSel.has(i) ? exSel.delete(i) : exSel.add(i); exAncre = i; }
  else { exSel = new Set([i]); exAncre = i; }
  exMajSelection();
});
let appuiLong = null;
$('ex-zone').addEventListener('pointerdown', e => {
  if (e.pointerType !== 'touch') return;
  const x = e.clientX, y = e.clientY, el = e.target.closest('.ex-el');
  clearTimeout(appuiLong);
  appuiLong = setTimeout(() => menuContextuel(x, y, el), 550);
});
['pointerup', 'pointercancel', 'pointermove'].forEach(t => $('ex-zone').addEventListener(t, e => {
  if (t !== 'pointermove' || Math.abs(e.movementX) + Math.abs(e.movementY) > 6) clearTimeout(appuiLong);
}));
$('ex-zone').addEventListener('contextmenu', e => { e.preventDefault(); menuContextuel(e.clientX, e.clientY, e.target.closest('.ex-el')); });

function menuContextuel(x, y, el) {
  if (el) { const i = +el.dataset.i; if (!exSel.has(i)) { exSel = new Set([i]); exAncre = i; exMajSelection(); } }
  else { exSel.clear(); exMajSelection(); }
  const items = el ? actionsSelection() : actionsDossier();
  const m = $('menu-ctx');
  m.innerHTML = items.map((it, i) => it === '-' ? '<hr>' : `<button class="item" data-i="${i}"${it.off && it.off() ? ' disabled' : ''}>` +
    `<span class="t">${echapper(it.t)}</span>${it.cle ? `<kbd>${it.cle}</kbd>` : ''}</button>`).join('');
  m.querySelectorAll('button').forEach(b => b.onclick = () => { fermerMenu(false); items[+b.dataset.i].f(); });
  m.style.left = Math.min(x, innerWidth - 270) + 'px';
  m.style.top = Math.min(y, innerHeight - 40 - items.length * 31) + 'px';
  ouvrirMenu('menu-ctx', $('ex-zone'));
}
function actionsSelection() {
  const sel = exSelection(), un = sel.length === 1 ? sel[0] : null, dansCorbeille = exChemin === CORBEILLE;
  return [
    { t: 'Ouvrir', f: () => exOuvrir(exVisibles.indexOf(un)), off: () => !un },
    { t: 'Ouvrir dans un nouvel onglet', f: () => exNouvelOnglet(plein(un)), off: () => !un || !un.dossier },
    { t: 'Envoyer à Claude', f: () => envoyerAClaude(sel.filter(e => !e.dossier).map(plein)), off: () => !sel.some(e => !e.dossier) },
    '-',
    { t: 'Renommer', f: () => exRenommer(), off: () => !un || !exEcriture || dansCorbeille },
    { t: 'Dupliquer', f: () => exAction({ action: 'copier', chemins: sel.map(plein), vers: exChemin }), off: () => !exEcriture },
    { t: 'Copier', cle: 'Ctrl+C', f: () => exCopier('copier') },
    { t: 'Couper', cle: 'Ctrl+X', f: () => exCopier('deplacer'), off: () => !exEcriture },
    { t: 'Copier vers Téléchargements', f: () => exAction({ action: 'copier', chemins: sel.map(plein), vers: PERSO + '/Téléchargements' }),
      off: () => !exChemin.startsWith('/mnt/pi5') },
    '-',
    { t: dansCorbeille ? 'Supprimer définitivement' : 'Mettre à la corbeille', cle: 'Suppr', f: () => exCorbeille(), off: () => !exEcriture },
  ];
}
function actionsDossier() {
  return [
    { t: 'Nouveau dossier', cle: 'Ctrl+Maj+N', f: () => exNouveauDossier(), off: () => !exEcriture },
    { t: exPresse ? `Coller ${exPresse.chemins.length} élément${exPresse.chemins.length > 1 ? 's' : ''}` : 'Coller', cle: 'Ctrl+V',
      f: () => exColler(), off: () => !exPresse || !exEcriture },
    '-',
    { t: 'Tout sélectionner', cle: 'Ctrl+A', f: () => { exSel = new Set(exVisibles.map((e, i) => i)); exMajSelection(); } },
    { t: 'Actualiser', f: () => exActualiser() },
  ];
}

// ---------- Actions ----------
async function exAction(corps, apres) {
  const r = await fetch('/api/fs/action', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corps) })
    .then(x => x.json()).catch(() => ({ erreur: 'Le serveur ne répond pas' }));
  if (r.erreur) { exMessage(r.erreur); return null; }
  await exActualiser(apres ? apres(r) : undefined);
  return r;
}
const exActualiser = sel => exAller(exChemin, { historique: false, selection: sel });
function exMessage(t) {
  $('ex-statut').textContent = '⚠ ' + t; $('ex-statut').classList.add('erreur');
  setTimeout(() => { $('ex-statut').classList.remove('erreur'); exMajBarre(); }, 4000);
}
function exNouveauDossier() {
  if (!exEcriture) return;
  exAction({ action: 'nouveau_dossier', dossier: exChemin }, r => r.nom).then(r => { if (r) setTimeout(exRenommer, 50); });
}
function exCorbeille() {
  const sel = exSelection();
  if (!sel.length || !exEcriture) return;
  if (exChemin === CORBEILLE && !confirm(`Supprimer définitivement ${sel.length} élément${sel.length > 1 ? 's' : ''} ?`)) return;
  exAction({ action: 'corbeille', chemins: sel.map(plein) });
}
function exCopier(mode) {
  const sel = exSelection();
  if (sel.length) exPresse = { mode, chemins: sel.map(plein) };
  exMessageDoux(`${sel.length} élément${sel.length > 1 ? 's' : ''} ${mode === 'copier' ? 'copié' : 'coupé'}${sel.length > 1 ? 's' : ''} : va dans un dossier et colle (Ctrl+V)`);
}
function exMessageDoux(t) { $('ex-statut').textContent = t; setTimeout(exMajBarre, 3000); }
function exColler() {
  if (!exPresse || !exEcriture) return;
  const p = exPresse;
  if (p.mode === 'deplacer') exPresse = null;
  exAction({ action: p.mode, chemins: p.chemins, vers: exChemin }, () => p.chemins[0].split('/').pop());
}
function exRenommer() {
  const sel = exSelection();
  if (sel.length !== 1 || !exEcriture) return;
  const i = exVisibles.indexOf(sel[0]), el = document.querySelector(`#ex-zone .ex-el[data-i="${i}"] .nom`);
  if (!el) return;
  const ancien = sel[0].nom, champ = document.createElement('input');
  champ.className = 'ex-renommer'; champ.value = ancien; champ.spellcheck = false;
  el.replaceChildren(champ);
  champ.focus();
  const point = ancien.lastIndexOf('.');
  champ.setSelectionRange(0, sel[0].dossier || point <= 0 ? ancien.length : point);
  let fini = false;
  const valider = ok => {
    if (fini) return; fini = true;
    const nom = champ.value.trim();
    if (ok && nom && nom !== ancien) exAction({ action: 'renommer', chemin: plein(sel[0]), nom }, () => nom);
    else exRendre(ancien);
    $('ex-zone').focus();
  };
  champ.onkeydown = e => { e.stopPropagation(); if (e.key === 'Enter') valider(true); else if (e.key === 'Escape') valider(false); };
  champ.onblur = () => valider(true);
}
function exOuvrir(i) {
  const e = exVisibles[i];
  if (!e) return;
  if (e.dossier) return exAller(plein(e));
  if (exChoix) { exSel = new Set([i]); return finirChoix(true); }
  voirFichier(i);
}

// ---------- Ouvrir / fermer la fenêtre ----------
function ouvrirFichiers(auDessusDeClaude) {
  fermerMenu(false); cacherDock();
  montrerFen('fen-fichiers', auDessusDeClaude);
  if (!exChemin) exAller(PERSO);
  $('ex-zone').focus({ preventScroll: true });
}
function reduireFichiers() { if (exChoix) finirChoix(false); cacherFen('fen-fichiers'); }
function fermerFichiers() { if (exChoix) finirChoix(false); cacherFen('fen-fichiers', true); }
$('app-fichiers').onclick = () => fenActive === 'fen-fichiers' ? reduireFichiers() : ouvrirFichiers();
$('m-fichiers').onclick = () => ouvrirFichiers();

// ---------- Donner des fichiers à Claude ----------
function envoyerAClaude(chemins) {
  if (!chemins.length) return;
  if (exChoix) finirChoix(false, true);
  ouvrirClaude();
  for (const c of chemins) if (!clJoints.some(j => j.chemin === c)) clJoints.push({ nom: c.split('/').pop(), chemin: c,
    apercu: TYPES_IMAGE.test(c) ? urlFs(c) : '' });
  afficherJoints();
  $('cl-texte').focus();
}
const TYPES_IMAGE = /\.(jpe?g|png|gif|webp|bmp|avif)$/i;
// Bouton + de Claude : l'explorateur s'ouvre par-dessus Claude pour choisir
function choisirPourClaude() {
  exChoix = true;
  $('fen-fichiers').classList.add('choix');
  ouvrirFichiers(true);
}
function finirChoix(ok, sansFermer) {
  const fichiers = ok ? exSelection().filter(e => !e.dossier).map(plein) : [];
  exChoix = false;
  $('fen-fichiers').classList.remove('choix');
  if (!sansFermer) cacherFen('fen-fichiers', true);
  if (ok) envoyerAClaude(fichiers); else if (estOuverte('fen-claude')) auPremierPlan('fen-claude');
}
$('cl-joindre').onclick = choisirPourClaude;
$('ex-choix-ok').onclick = () => finirChoix(true);
$('ex-choix-annuler').onclick = () => finirChoix(false);
$('ex-choix-autre').onclick = () => { finirChoix(false); $('cl-fichier').click(); };

// ---------- Barre d'outils, colonne, recherche ----------
$('ex-cote').innerHTML = LIEUX.map(g => `<div class="ex-groupe">${g.groupe}</div>` + g.items.map(([t, c, ic]) =>
  `<button class="ex-lieu" data-chemin="${c}">${picto(ic)}<span>${t}</span></button>`).join('')).join('');
document.querySelectorAll('.ex-lieu').forEach(b => b.onclick = () => exAller(b.dataset.chemin));
$('ex-prec').onclick = () => exHistorique(-1);
$('ex-suiv').onclick = () => exHistorique(1);
$('ex-recherche').oninput = () => { exSel.clear(); exRendre(); };
$('ex-recherche').onkeydown = e => { if (e.key === 'Escape') { $('ex-recherche').value = ''; exRendre(); $('ex-zone').focus(); } };
document.querySelectorAll('.ex-vues button').forEach(b => b.onclick = () => exChangerVue(b.dataset.vue));
function exChangerVue(v) { exVue = v; localStorage.setItem('ex-vue', v); exRendre(); }
$('ex-b-dossier').innerHTML = '<svg viewBox="0 0 20 20" class="ex-picto"><path d="M2.5 5.5a1 1 0 0 1 1-1h4l1.5 1.5h7.5a1 1 0 0 1 1 1V15a1 1 0 0 1-1 1h-13a1 1 0 0 1-1-1z"/><path d="M10 8.5v5M7.5 11h5"/></svg>';
$('ex-b-claude').innerHTML = '<img src="claude.png" alt="">';
$('ex-b-corbeille').innerHTML = picto('corbeille');
document.querySelector('.ex-vues [data-vue="icones"]').innerHTML = '<svg viewBox="0 0 20 20" class="ex-picto"><rect x="3" y="3" width="5.5" height="5.5" rx="1"/><rect x="11.5" y="3" width="5.5" height="5.5" rx="1"/><rect x="3" y="11.5" width="5.5" height="5.5" rx="1"/><rect x="11.5" y="11.5" width="5.5" height="5.5" rx="1"/></svg>';
document.querySelector('.ex-vues [data-vue="liste"]').innerHTML = '<svg viewBox="0 0 20 20" class="ex-picto"><path d="M3 5h14M3 10h14M3 15h14"/></svg>';
$('ex-b-dossier').onclick = exNouveauDossier;
$('ex-b-claude').onclick = () => envoyerAClaude(exSelection().filter(e => !e.dossier).map(plein));
$('ex-b-corbeille').onclick = exCorbeille;
$('ex-b-vider').onclick = () => { if (confirm('Vider la corbeille ? Les fichiers seront supprimés définitivement.')) exAction({ action: 'vider_corbeille' }); };

// ---------- Clavier ----------
function colonnesGrille() {
  const els = document.querySelectorAll('#ex-zone .ex-el');
  if (exVue === 'liste' || els.length < 2) return 1;
  const y = els[0].offsetTop; let n = 0;
  for (const el of els) { if (el.offsetTop !== y) break; n++; }
  return n || 1;
}
document.addEventListener('keydown', e => {
  if ($('visionneuse').classList.contains('ouvert')) return clavierVisionneuse(e);
  if (fenActive !== 'fen-fichiers' || menuOuvert || ['F2', 'F3', 'F4', 'F6'].includes(e.key)) return;
  if (e.target.matches && e.target.matches('input, textarea, select')) return;
  if (dockVisible() && $('dock').contains(document.activeElement)) return;
  const k = e.key, ctrl = e.ctrlKey, n = exVisibles.length;
  if (ctrl && (k === 't' || k === 'w' || k === 'Tab')) {
    e.preventDefault();
    if (k === 't') exNouvelOnglet(exChemin);
    else if (k === 'w') exFermerOnglet(exOng);
    else exChoisirOnglet((exOng + (e.shiftKey ? exOnglets.length - 1 : 1)) % exOnglets.length);
    return;
  }
  const aller = i => { i = Math.max(0, Math.min(n - 1, i)); if (e.shiftKey && exAncre >= 0) { exSel.add(i); } else exSel = new Set([i]); exAncre = i; exMajSelection(true); };
  const cour = exAncre >= 0 ? exAncre : -1, cols = colonnesGrille();
  if (k === 'ArrowRight' && exVue === 'icones') aller(cour + 1);
  else if (k === 'ArrowLeft' && exVue === 'icones') aller(Math.max(0, cour - 1));
  else if (k === 'ArrowDown') aller(cour < 0 ? 0 : cour + cols);
  else if (k === 'ArrowUp') aller(cour < 0 ? 0 : cour - cols);
  else if (k === 'Home') aller(0);
  else if (k === 'End') aller(n - 1);
  else if (k === 'Enter' && cour >= 0) exOuvrir(cour);
  else if (k === 'Backspace' || (e.altKey && k === 'ArrowUp')) exParent();
  else if (e.altKey && k === 'ArrowLeft') exHistorique(-1);
  else if (e.altKey && k === 'ArrowRight') exHistorique(1);
  else if (k === 'Delete') exCorbeille();
  else if (ctrl && k.toLowerCase() === 'a') { exSel = new Set(exVisibles.map((x, i) => i)); exMajSelection(); }
  else if (ctrl && k.toLowerCase() === 'c') exCopier('copier');
  else if (ctrl && k.toLowerCase() === 'x') exCopier('deplacer');
  else if (ctrl && k.toLowerCase() === 'v') exColler();
  else if (ctrl && e.shiftKey && k.toLowerCase() === 'n') exNouveauDossier();
  else if (ctrl && k.toLowerCase() === 'f') $('ex-recherche').focus();
  else if (k === 'Escape') { if (exChoix) finirChoix(false); else { exSel.clear(); exMajSelection(); } }
  else return;
  e.preventDefault(); e.stopImmediatePropagation();
}, true);

// ---------- Visionneuse et éditeur de texte ----------
let viIndex = -1, viTexteModifie = false, viChemin = '', viQuitter = false;
async function voirFichier(i) {
  const e = exVisibles[i]; if (!e) return;
  viIndex = i; viChemin = plein(e); viTexteModifie = false; viQuitter = false;
  const url = urlFs(viChemin), editable = e.type === 'texte' && exEcriture && e.taille < 5e6;
  $('vi-nom').textContent = e.nom; $('vi-modif').textContent = '';
  $('vi-enregistrer').style.display = editable ? '' : 'none';
  const images = exVisibles.filter(x => x.type === 'image').length > 1 && e.type === 'image';
  $('vi-prec').style.display = $('vi-suiv').style.display = images ? '' : 'none';
  let aide = 'Échap pour revenir aux fichiers';
  if (e.type === 'image') { $('vi-contenu').innerHTML = `<img src="${url}" alt="">`; if (images) aide = 'Gauche / droite : image précédente / suivante · ' + aide; }
  else if (e.type === 'video') $('vi-contenu').innerHTML = `<video src="${url}" controls autoplay></video>`;
  else if (e.type === 'audio') $('vi-contenu').innerHTML = `<audio src="${url}" controls autoplay></audio>`;
  else if (e.type === 'pdf') $('vi-contenu').innerHTML = `<iframe src="${url}"></iframe>`;
  else if (e.type === 'texte' || e.taille < 2e6) {
    const t = await fetch(url).then(r => r.text()).catch(() => null);
    if (t === null) $('vi-contenu').innerHTML = '<div class="ex-vide">Lecture impossible</div>';
    else if (/\u0000/.test(t.slice(0, 2000))) $('vi-contenu').innerHTML = '<div class="ex-vide">Ce type de fichier ne peut pas être affiché ici.</div>';
    else {
      $('vi-contenu').innerHTML = '<textarea id="vi-texte" spellcheck="false"></textarea>';
      $('vi-texte').value = t; $('vi-texte').readOnly = !editable;
      $('vi-texte').oninput = () => { viTexteModifie = true; $('vi-modif').textContent = '— modifié'; };
      if (editable) { aide = 'Ctrl+S pour enregistrer · ' + aide; $('vi-enregistrer').style.display = ''; }
    }
  } else $('vi-contenu').innerHTML = '<div class="ex-vide">Ce type de fichier ne peut pas être affiché ici.</div>';
  $('vi-aide').textContent = aide;
  $('visionneuse').classList.add('ouvert');
  ($('vi-texte') && !$('vi-texte').readOnly ? $('vi-texte') : $('vi-fermer')).focus({ preventScroll: true });
  majBarre();
}
async function enregistrerTexte() {
  if (!$('vi-texte') || $('vi-texte').readOnly) return;
  const r = await fetch('/api/fs/action', { method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ action: 'enregistrer', chemin: viChemin, texte: $('vi-texte').value }) }).then(x => x.json()).catch(() => ({ erreur: 'Le serveur ne répond pas' }));
  if (r.erreur) { $('vi-modif').textContent = '— ⚠ ' + r.erreur; return; }
  viTexteModifie = false; $('vi-modif').textContent = '— enregistré';
  setTimeout(() => { if (!viTexteModifie) $('vi-modif').textContent = ''; }, 2000);
}
function fermerVisionneuse() {
  if (viTexteModifie && !viQuitter) {
    viQuitter = true; $('vi-modif').textContent = '— non enregistré ! Ctrl+S pour enregistrer, ou Fermer encore pour abandonner';
    return;
  }
  $('vi-contenu').innerHTML = '';
  $('visionneuse').classList.remove('ouvert');
  const nom = exVisibles[viIndex]?.nom;
  exActualiser(nom);
  majBarre();
}
function imageVoisine(sens) {
  for (let i = viIndex + sens; i >= 0 && i < exVisibles.length; i += sens) if (exVisibles[i].type === 'image') return voirFichier(i);
}
function clavierVisionneuse(e) {
  const media = $('vi-contenu').querySelector('video, audio'), texte = $('vi-texte');
  if (e.ctrlKey && e.key.toLowerCase() === 's') enregistrerTexte();
  else if (e.key === 'Escape') fermerVisionneuse();
  else if (texte) return;                                    // dans le texte : les touches servent à écrire
  else if (e.key === 'Backspace') fermerVisionneuse();
  else if (e.key === 'ArrowRight' && !media) imageVoisine(1);
  else if (e.key === 'ArrowLeft' && !media) imageVoisine(-1);
  else if (e.key === ' ' && media) media.paused ? media.play() : media.pause();
  else if (media && (e.key === 'ArrowRight' || e.key === 'ArrowLeft')) media.currentTime += e.key === 'ArrowRight' ? 10 : -10;
  else return;
  e.preventDefault(); e.stopImmediatePropagation();
}
$('vi-fermer').onclick = fermerVisionneuse;
$('vi-enregistrer').onclick = enregistrerTexte;
$('vi-prec').onclick = () => imageVoisine(-1);
$('vi-suiv').onclick = () => imageVoisine(1);
$('vi-claude').onclick = () => { const c = viChemin; viTexteModifie = false; fermerVisionneuse(); envoyerAClaude([c]); };

// ---------- Menus de l'appli Fichiers (barre du haut) ----------
MENUS['fen-fichiers'] = () => {
  const sel = exSelection(), vi = $('visionneuse').classList.contains('ouvert');
  return [
    { titre: 'Fichier', items: [
      { t: 'Nouveau dossier', cle: 'Ctrl+Maj+N', f: exNouveauDossier, off: () => !exEcriture || vi },
      { t: 'Ouvrir', cle: 'Entrée', f: () => exOuvrir(exVisibles.indexOf(sel[0])), off: () => sel.length !== 1 || vi },
      { t: 'Envoyer à Claude', f: () => envoyerAClaude(vi ? [viChemin] : sel.filter(e => !e.dossier).map(plein)),
        off: () => !vi && !sel.some(e => !e.dossier) },
      '-',
      { t: 'Enregistrer', cle: 'Ctrl+S', f: enregistrerTexte, off: () => !vi || !$('vi-texte') || $('vi-texte').readOnly },
      { t: 'Renommer', f: exRenommer, off: () => sel.length !== 1 || !exEcriture || vi },
      { t: 'Mettre à la corbeille', cle: 'Suppr', f: exCorbeille, off: () => !sel.length || !exEcriture || vi },
      '-',
      { t: 'Fermer la fenêtre', f: () => vi ? fermerVisionneuse() : fermerFichiers() },
    ] },
    { titre: 'Édition', items: [
      { t: 'Copier', cle: 'Ctrl+C', f: () => exCopier('copier'), off: () => !sel.length },
      { t: 'Couper', cle: 'Ctrl+X', f: () => exCopier('deplacer'), off: () => !sel.length || !exEcriture },
      { t: 'Coller', cle: 'Ctrl+V', f: exColler, off: () => !exPresse || !exEcriture },
      '-',
      { t: 'Tout sélectionner', cle: 'Ctrl+A', f: () => { exSel = new Set(exVisibles.map((x, i) => i)); exMajSelection(); } },
      { t: 'Rechercher', cle: 'Ctrl+F', f: () => $('ex-recherche').focus() },
    ] },
    { titre: 'Présentation', items: [
      { t: 'Icônes', coche: () => exVue === 'icones', f: () => exChangerVue('icones') },
      { t: 'Liste', coche: () => exVue === 'liste', f: () => exChangerVue('liste') },
      '-',
      { t: 'Afficher les fichiers cachés', coche: () => exCaches, f: () => { exCaches = !exCaches; exActualiser(); } },
      { t: 'Actualiser', f: () => exActualiser() },
    ] },
    { titre: 'Aller', items: LIEUX_RAPIDES() },
    menuFenetre(),
  ];
};
majBarre();

(() => {
  // ===== Icônes du bureau : un clic sélectionne, un double-clic ouvre dans Fichiers =====
  const BUREAU = '/home/lenovo/Bureau';
  const SVG_DISQUE = '<svg viewBox="0 0 52 52"><rect x="3" y="12" width="46" height="28" rx="5" fill="#d9dbe0"/><rect x="3" y="12" width="46" height="14" rx="5" fill="#eceef2"/><circle cx="41" cy="33" r="2" fill="#5ad16b"/><rect x="9" y="31" width="20" height="3" rx="1.5" fill="#a9acb4"/></svg>';
  const SVG_NAS = '<svg viewBox="0 0 52 52"><rect x="10" y="4" width="32" height="44" rx="5" fill="#3a3d45"/><rect x="14" y="9" width="24" height="7" rx="2" fill="#555963"/><rect x="14" y="19" width="24" height="7" rx="2" fill="#555963"/><circle cx="18" cy="40" r="2" fill="#4fc3f7"/><circle cx="25" cy="40" r="2" fill="#5ad16b"/></svg>';
  async function biOuvrir(chemin, nom) {
    ouvrirFichiers();
    await exAller(chemin);
    if (nom) { const i = exVisibles.findIndex(x => x.nom === nom); if (i >= 0) exOuvrir(i); }
  }
  async function majBureau() {
    const r = await api('/api/fs/liste?chemin=' + encodeURIComponent(BUREAU));
    const els = [{ nom: 'Lenovo', ic: SVG_DISQUE, f: () => biOuvrir(PERSO) }, { nom: 'Pi 5', ic: SVG_NAS, f: () => biOuvrir('/mnt/pi5') }];
    (r && r.elements || []).forEach(e => els.push({ nom: e.nom, ic: iconeElement(e, BUREAU + '/' + e.nom),
      f: () => e.dossier ? biOuvrir(BUREAU + '/' + e.nom) : biOuvrir(BUREAU, e.nom) }));
    const z = $('bureau-icones'); z.innerHTML = '';
    els.forEach(o => {
      const b = document.createElement('div'); b.className = 'bi'; b.title = o.nom;
      b.innerHTML = `<div class="ic">${o.ic}</div><span>${echapper(o.nom)}</span>`;
      b.onclick = e => { e.stopPropagation(); z.querySelectorAll('.bi').forEach(x => x.classList.toggle('sel', x === b)); };
      b.ondblclick = () => { b.classList.remove('sel'); o.f(); };
      z.appendChild(b);
    });
  }
  document.addEventListener('click', e => { if (!e.target.closest('.bi')) document.querySelectorAll('.bi.sel').forEach(x => x.classList.remove('sel')); });
  majBureau(); setInterval(majBureau, 30000);
})();
