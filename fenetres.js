// ---------- Fenêtres de l'accueil, façon Mac ----------
// - la fenêtre ouverte, ou touchée, passe devant toutes les autres ;
// - Claude en plein écran est une appli « plein écran » : ouvrir une autre appli la range (elle continue derrière) ;
// - boutons rouge (fermer), jaune (réduire), vert (agrandir / taille normale) partout ; double-clic sur la barre = vert ;
// - on déplace une fenêtre en tirant sa barre du haut (souris ou doigt) ;
// - la barre du haut affiche le nom et les menus de l'appli au premier plan (Fichier, Édition, Présentation...).
const FENETRES = {
  'fen-fichiers': { nom: 'Fichiers', app: 'app-fichiers' },
  'fen-pi': { nom: 'Pi 5', app: 'app-pi' },
  'fen-reglages': { nom: 'Réglages', app: 'app-reglages' },
  'fen-claude': { nom: 'Claude', app: 'app-claude' },
  'fen-journal': { nom: 'Assistant IA', app: 'app-journal' },
  'fen-boutique': { nom: 'Boutique', app: 'app-boutique' },
  'fen-photos': { nom: 'Photos', app: 'app-photos' },
  'fen-camera': { nom: 'Appareil photo', app: 'app-camera' },
};
let zFen = 20, fenActive = null;
const estOuverte = id => $(id).classList.contains('ouvert') && !$(id)._fermeture;
const claudePleinEcran = () => estOuverte('fen-claude') && $('fen-claude').classList.contains('plein');

function montrerFen(id, auDessusDeClaude) {
  if (id !== 'fen-claude' && claudePleinEcran() && !auDessusDeClaude) reduireClaude();
  const dejaOuverte = $(id).classList.contains('ouvert') && !$(id)._fermeture;
  $(id).classList.add('ouvert');
  $(FENETRES[id].app)?.classList.add('lance');
  auPremierPlan(id, auDessusDeClaude);
  if (!dejaOuverte) animerFen(id, true);
}
// Comme macOS : la fenêtre sort de son icône du dock en grandissant, et y retourne en se fermant
function animerFen(id, ouvrir) {
  const f = $(id);
  if (id === 'fen-claude' || document.body.classList.contains('eco') || !f.animate) return false;
  const ic = $(FENETRES[id]?.app), r = f.getBoundingClientRect();
  let o = `50% ${innerHeight - r.top}px`;
  if (ic && ic.offsetParent) { const a = ic.getBoundingClientRect(); o = `${a.left + a.width / 2 - r.left}px ${a.top + a.height / 2 - r.top}px`; }
  const k = [{ scale: .06, opacity: 0, transformOrigin: o }, { scale: 1, opacity: 1, transformOrigin: o }];
  const jeton = f._jeton = {};
  f._fermeture = !ouvrir;
  const an = f.animate(ouvrir ? k : k.reverse(), { duration: ouvrir ? 200 : 170, easing: ouvrir ? 'cubic-bezier(.2,.9,.25,1)' : 'cubic-bezier(.5,0,.8,.4)' });
  if (!ouvrir) an.onfinish = () => { if (f._jeton === jeton) { f.classList.remove('ouvert'); f._fermeture = false; } };
  return true;
}
function auPremierPlan(id, auDessusDeClaude) {
  const f = $(id);
  if (zFen > 800) {                      // renumérote de temps en temps (les menus et le dock restent au-dessus)
    zFen = 20;
    [...document.querySelectorAll('.fenetre')].sort((a, b) => (+a.style.zIndex || 0) - (+b.style.zIndex || 0))
      .forEach(x => { if (+x.style.zIndex < 900) x.style.zIndex = ++zFen; });
  }
  f.style.zIndex = auDessusDeClaude ? 955 : (id === 'fen-claude' && f.classList.contains('plein')) ? 950 : ++zFen;
  fenActive = id;
  majBarre();
}
function cacherFen(id, fermer) {
  if (!animerFen(id, false)) $(id).classList.remove('ouvert');
  if (fermer) $(FENETRES[id].app)?.classList.remove('lance');
  if (fenActive === id || (fenActive && !estOuverte(fenActive))) {
    const reste = [...document.querySelectorAll('.fenetre.ouvert')].filter(x => x.id !== id).sort((a, b) => (+b.style.zIndex || 0) - (+a.style.zIndex || 0));
    fenActive = reste[0] ? reste[0].id : null;
  }
  majBarre();
}
const ACTIONS_FEN = {
  'fen-fichiers': { fermer: () => fermerFichiers(), reduire: () => reduireFichiers() },
  'fen-pi': { fermer: () => fermerPi(), reduire: () => reduirePi() },
  'fen-reglages': { fermer: () => fermerReglages(), reduire: () => reduireReglages() },
  'fen-claude': { fermer: () => fermerClaude(), reduire: () => reduireClaude() },
  'fen-journal': { fermer: () => cacherFen('fen-journal', true), reduire: () => cacherFen('fen-journal') },
  'fen-boutique': { fermer: () => cacherFen('fen-boutique', true), reduire: () => cacherFen('fen-boutique') },
  'fen-photos': { fermer: () => cacherFen('fen-photos', true), reduire: () => cacherFen('fen-photos') },
  'fen-camera': { fermer: () => { arreterCamera(); cacherFen('fen-camera', true); }, reduire: () => { arreterCamera(); cacherFen('fen-camera'); } },
};
function fermerApp(id) { ACTIONS_FEN[id].fermer(); }
function reduireApp(id) { ACTIONS_FEN[id].reduire(); }
// ---------- Bouton vert : déplacer, redimensionner, organiser ----------
const ICONES_VERT = {   // petits écrans dessinés : la partie noire = où va la fenêtre
  gauche: '<rect x="3" y="3" width="8" height="14" rx="1"/>', droite: '<rect x="13" y="3" width="8" height="14" rx="1"/>',
  haut: '<rect x="3" y="3" width="18" height="6" rx="1"/>', bas: '<rect x="3" y="11" width="18" height="6" rx="1"/>',
  remplir: '<rect x="3" y="3" width="18" height="14" rx="1"/>',
  deux: '<rect x="3" y="3" width="8" height="14" rx="1"/><rect x="13" y="3" width="8" height="14" rx="1" opacity=".4"/>',
  trois: '<rect x="3" y="3" width="8" height="14" rx="1"/><rect x="13" y="3" width="8" height="6" rx="1" opacity=".4"/><rect x="13" y="11" width="8" height="6" rx="1" opacity=".4"/>',
  quatre: '<rect x="3" y="3" width="8" height="6" rx="1"/><rect x="13" y="3" width="8" height="6" rx="1" opacity=".4"/><rect x="3" y="11" width="8" height="6" rx="1" opacity=".4"/><rect x="13" y="11" width="8" height="6" rx="1" opacity=".4"/>',
};
const iconeVert = n => `<svg viewBox="0 0 24 20" width="34" height="28"><rect x="1" y="1" width="22" height="18" rx="3" fill="none" stroke="currentColor" stroke-width="1.6"/><g fill="currentColor">${ICONES_VERT[n]}</g></svg>`;
function placer(id, x, y, l, h) {   // en fractions de la zone libre (sous la barre des menus)
  const f = $(id), W = innerWidth, H = innerHeight - 30, m = 4;
  f.classList.remove('plein');
  Object.assign(f.style, { transform: 'none', left: Math.round(x * W + m) + 'px', top: Math.round(30 + y * H + m) + 'px',
    width: Math.round(l * W - 2 * m) + 'px', height: Math.round(h * H - 2 * m) + 'px' });
}
function organiser(id, n) {
  const autres = [...document.querySelectorAll('.fenetre.ouvert')].map(f => f.id).filter(x => x !== id && !$(x)._fermeture && FENETRES[x])
    .sort((a, b) => (+$(b).style.zIndex || 0) - (+$(a).style.zIndex || 0)).slice(0, n - 1);
  const cases = { 2: [[0, 0, .5, 1], [.5, 0, .5, 1]], 3: [[0, 0, .5, 1], [.5, 0, .5, .5], [.5, .5, .5, .5]],
    4: [[0, 0, .5, .5], [.5, 0, .5, .5], [0, .5, .5, .5], [.5, .5, .5, .5]] }[n];
  [id, ...autres].forEach((f, i) => placer(f, ...cases[i]));
  autres.forEach(auPremierPlan); auPremierPlan(id);
}
function menuVert(id, bouton) {
  let m = $('menu-vert');
  if (!m) { m = document.createElement('div'); m.id = 'menu-vert'; m.className = 'menu'; document.body.append(m); }
  const b = (n, t) => `<button class="mv-ic" data-a="${n}" title="${t}">${iconeVert(n)}</button>`;
  m.innerHTML = '<div class="titre">Déplacer et redimensionner</div><div class="mv-ligne">' +
    b('gauche', 'Moitié gauche') + b('droite', 'Moitié droite') + b('haut', 'Moitié haute') + b('bas', 'Moitié basse') +
    '</div><hr><div class="titre">Remplir et organiser</div><div class="mv-ligne">' +
    b('remplir', "Remplir l'écran") + b('deux', "Avec la fenêtre d'à côté") + b('trois', 'Avec 2 autres fenêtres') + b('quatre', 'Avec 3 autres fenêtres') +
    '</div><hr><button class="item" data-a="plein">' + ($(id).classList.contains('plein') ? 'Quitter le plein écran' : 'Plein écran') + '</button>';
  const r = bouton.getBoundingClientRect();
  m.style.left = Math.max(6, r.left - 20) + 'px'; m.style.top = (r.bottom + 8) + 'px'; m.style.right = 'auto';
  m.onclick = e => {
    const a = e.target.closest('[data-a]')?.dataset.a; if (!a) return;
    fermerMenu(false);
    ({ gauche: () => placer(id, 0, 0, .5, 1), droite: () => placer(id, .5, 0, .5, 1), haut: () => placer(id, 0, 0, 1, .5),
      bas: () => placer(id, 0, .5, 1, .5), remplir: () => placer(id, 0, 0, 1, 1), deux: () => organiser(id, 2),
      trois: () => organiser(id, 3), quatre: () => organiser(id, 4), plein: () => agrandir(id) })[a]();
    auPremierPlan(id);
  };
  if (menuOuvert === 'menu-vert') fermerMenu(false);
  ouvrirMenu('menu-vert', bouton);
}
function agrandir(id) {
  const f = $(id);
  if (!f.classList.contains('plein')) {
    f.dataset.pos = JSON.stringify([f.style.left, f.style.top, f.style.transform, f.style.width, f.style.height]);
    f.style.width = f.style.height = '';
    f.style.left = f.style.top = f.style.transform = '';
    f.classList.add('plein');
  } else {
    f.classList.remove('plein');
    try { [f.style.left, f.style.top, f.style.transform, f.style.width = '', f.style.height = ''] = JSON.parse(f.dataset.pos || '[]'); } catch (e) {}
  }
  auPremierPlan(id);
}

document.querySelectorAll('.fenetre').forEach(f => {
  const id = f.id, feux = f.querySelector('.feux');
  if (!feux || !FENETRES[id]) return;
  feux.querySelector('.rouge').onclick = e => { e.stopPropagation(); fermerApp(id); };
  feux.querySelector('.jaune').onclick = e => { e.stopPropagation(); reduireApp(id); };
  const vert = feux.querySelector('.vert');
  vert.onclick = e => { e.stopPropagation(); if (!vert._menu) agrandir(id); vert._menu = false; };
  // Comme sur Mac : survoler le bouton vert (ou appui long au doigt) montre « Déplacer et redimensionner »
  let attente = null;
  vert.addEventListener('pointerenter', e => { if (e.pointerType === 'mouse') attente = setTimeout(() => menuVert(id, vert), 550); });
  vert.addEventListener('pointerleave', () => clearTimeout(attente));
  vert.addEventListener('pointerdown', e => { if (e.pointerType !== 'mouse') attente = setTimeout(() => { vert._menu = true; menuVert(id, vert); }, 450); });
  vert.addEventListener('pointerup', () => clearTimeout(attente));
  vert.addEventListener('contextmenu', e => { e.preventDefault(); menuVert(id, vert); });
  // Poignées : la barre de titre (Claude : la ligne des boutons rouge/jaune/vert et celle du titre)
  f.querySelectorAll('.titre-fen, .cl-entete, .cl-haut').forEach(barre => {
  barre.addEventListener('dblclick', e => { if (!e.target.closest('button, input, select')) agrandir(id); });
  // Toucher une fenêtre la fait passer devant
  f.addEventListener('pointerdown', () => { if (fenActive !== id && !(f.style.zIndex >= 955)) auPremierPlan(id); }, true);
  // Déplacer en tirant la barre du haut
  barre.addEventListener('pointerdown', e => {
    if (e.target.closest('button, input, select, textarea, .cl-bascule') || f.classList.contains('plein') || e.button > 0) return;
    const r = f.getBoundingClientRect(), dx = e.clientX - r.left, dy = e.clientY - r.top;
    let bouge = false;
    const deplacer = ev => {
      if (!bouge && Math.abs(ev.clientX - e.clientX) + Math.abs(ev.clientY - e.clientY) < 4) return;
      bouge = true;
      f.style.transform = 'none';
      f.style.left = Math.min(innerWidth - 100, Math.max(100 - r.width, ev.clientX - dx)) + 'px';
      f.style.top = Math.min(innerHeight - 60, Math.max(30, ev.clientY - dy)) + 'px';
    };
    const finir = () => { removeEventListener('pointermove', deplacer); removeEventListener('pointerup', finir); removeEventListener('pointercancel', finir); };
    addEventListener('pointermove', deplacer); addEventListener('pointerup', finir); addEventListener('pointercancel', finir);
    try { barre.setPointerCapture(e.pointerId); } catch (err) {}   // le doigt peut sortir de la barre sans lâcher la fenêtre
  });
  });
});

// ---------- Barre du haut : menus de l'appli au premier plan ----------
// Chaque appli donne ses menus : [{ titre, items: [{ t, cle, f, off(), coche() } | '-'] }]
const MENUS = {};
const menuFenetre = () => ({ titre: 'Fenêtre', items: [
  { t: 'Réduire', cle: 'Ctrl+M', f: () => fenActive && reduireApp(fenActive), off: () => !fenActive },
  { t: 'Agrandir / taille normale', f: () => fenActive && agrandir(fenActive), off: () => !fenActive },
  { t: 'Fermer la fenêtre', f: () => fenActive && fermerApp(fenActive), off: () => !fenActive },
  '-',
  ...Object.entries(FENETRES).filter(([id]) => $(FENETRES[id].app)?.classList.contains('lance'))
    .map(([id, d]) => ({ t: id === 'fen-claude' ? 'Claude Code' : d.nom, icone: $(d.app)?.querySelector('img')?.src || '', coche: () => fenActive === id, f: () => OUVRIR_APP[id]() })),
  ...(window.itemsApps ? itemsApps() : []),           // applis à part (Netflix, Word, Falkon...), avec leur icône
] });
const OUVRIR_APP = {
  'fen-fichiers': () => ouvrirFichiers(), 'fen-pi': () => ouvrirPi(), 'fen-reglages': () => ouvrirReglages(), 'fen-claude': () => ouvrirClaude(),
  'fen-journal': () => ouvrirJournal(), 'fen-boutique': () => ouvrirBoutique(), 'fen-photos': () => ouvrirPhotos(), 'fen-camera': () => ouvrirCamera(),
};
MENUS.bureau = () => [
  { titre: 'Fichier', items: [
    { t: 'Nouvelle fenêtre Fichiers', f: () => ouvrirFichiers() },
    '-',
    { t: 'Ouvrir Claude', f: () => ouvrirClaude() },
    { t: 'État du Pi 5', f: () => ouvrirPi() },
    { t: 'Réglages…', f: () => ouvrirReglages() },
  ] },
  { titre: 'Aller', items: LIEUX_RAPIDES() },
  menuFenetre(),
];
MENUS['fen-pi'] = () => [
  { titre: 'Présentation', items: [{ t: 'Actualiser', f: () => chargerPi() }] },
  menuFenetre(),
];
MENUS['fen-reglages'] = () => [
  { titre: 'Présentation', items: [...document.querySelectorAll('.re-lieu')].map(b => ({
    t: b.textContent.trim(), coche: () => b.classList.contains('actif'), f: () => pageReglages(b.dataset.page) })) },
  menuFenetre(),
];
MENUS['fen-claude'] = () => [
  { titre: 'Fichier', items: [
    { t: 'Nouvelle session', f: () => clNouveau(), off: () => clEnCours },
    { t: 'Joindre des fichiers…', f: () => choisirPourClaude() },
    { t: 'Joindre depuis la fenêtre système…', f: () => $('cl-fichier').click() },
    '-',
    { t: 'Supprimer cette conversation', off: () => !clSession || clEnCours, f: () => {
      if (confirm('Supprimer cette conversation ?')) api('/api/claude/supprimer?v=' + clSession, true).then(clNouveau);
    } },
  ] },
  { titre: 'Édition', items: [
    { t: 'Copier la dernière réponse', f: () => {
      const m = [...document.querySelectorAll('.cl-msg.assistant')].pop();
      if (m) navigator.clipboard.writeText(m.innerText);
    } },
    { t: 'Rechercher dans les sessions', f: () => $('cl-chercher').click() },
  ] },
  { titre: 'Présentation', items: [
    { t: 'Barre latérale', coche: () => !$('cl-cote').classList.contains('ferme'), f: () => $('cl-cote').classList.toggle('ferme') },
    { t: 'Plein écran', coche: () => $('fen-claude').classList.contains('plein'), f: () => agrandir('fen-claude') },
    '-',
    { t: 'Claude (conversations normales)', f: () => api('/api/claude-web', true) },
  ] },
  { titre: 'Historique', items: [{ t: 'Rechercher dans les sessions', f: () => $('cl-chercher').click() }] },
  menuFenetre(),
];

function majBarre() {
  const app = fenActive || 'bureau';
  $('mb-app').textContent = fenActive ? FENETRES[fenActive].nom : 'Bureau';
  const menus = (MENUS[app] || MENUS.bureau)();
  $('mb-menus').innerHTML = menus.map((m, i) => `<button class="mb mb-menu" data-i="${i}">${m.titre}</button>`).join('');
  $('mb-menus').querySelectorAll('.mb-menu').forEach(b => b.onclick = () => ouvrirMenuApp(b));
  document.body.classList.toggle('claude-plein', fenActive === 'fen-claude' && claudePleinEcran());
  document.body.classList.toggle('claude-actif', fenActive === 'fen-claude' && estOuverte('fen-claude'));
  const codeDevant = document.body.classList.contains('claude-actif');
  if (codeDevant !== window.codeSignal) { window.codeSignal = codeDevant; fetch('/api/code-devant?v=' + (codeDevant ? 1 : 0), { method: 'POST' }).catch(() => {}); }
  document.querySelectorAll('.fenetre').forEach(f => f.classList.toggle('actif-fen', f.id === fenActive));
  if (menuOuvert === 'menu-barre') fermerMenu(false);
}
function ouvrirMenuApp(b) {
  if (menuOuvert === 'menu-barre' && avantMenu === b) return fermerMenu();
  fermerMenu(false);
  const m = (MENUS[fenActive || 'bureau'] || MENUS.bureau)()[+b.dataset.i];
  const el = $('menu-barre');
  el.innerHTML = m.items.map((it, i) => it === '-' ? '<hr>' :
    `<button class="item" data-i="${i}"${it.off && it.off() ? ' disabled' : ''}><span class="coche">${it.coche && it.coche() ? '✓' : ''}</span>` +
    (it.icone ? `<img class="mi-ic" src="${it.icone}" alt="" onerror="this.style.visibility='hidden'">` : it.icone === '' ? '<span class="mi-ic"></span>' : '') + `<span class="t">${echapper(it.t)}</span>${it.cle ? `<kbd>${it.cle}</kbd>` : ''}</button>`).join('');
  el.style.left = Math.min(b.getBoundingClientRect().left, innerWidth - 280) + 'px';
  el.querySelectorAll('button').forEach(x => x.onclick = () => { fermerMenu(false); m.items[+x.dataset.i].f(); });
  ouvrirMenu('menu-barre', b);
}
// Survoler un autre menu quand un menu est ouvert passe directement à celui-là (comme sur Mac)
$('mb-menus').addEventListener('mouseover', e => {
  const b = e.target.closest('.mb-menu');
  if (b && menuOuvert === 'menu-barre' && avantMenu !== b) ouvrirMenuApp(b);
});

// Claude plein écran : la barre réapparaît en haut de l'écran (souris) ou avec le dock (touche Windows)
let minuteurBarre = null;
function revelerBarre(oui) {
  clearTimeout(minuteurBarre);
  if (oui) document.body.classList.add('barre-revelee');
  else minuteurBarre = setTimeout(() => {
    if (!$('menubar').matches(':hover') && !menuOuvert && !dockVisible()) document.body.classList.remove('barre-revelee');
  }, 600);
}
$('bord-haut').onmouseenter = () => revelerBarre(true);
$('menubar').onmouseleave = () => revelerBarre(false);
new MutationObserver(() => revelerBarre(dockVisible())).observe($('dock'), { attributes: true, attributeFilter: ['class'] });
const fermerMenuAvant = fermerMenu;
fermerMenu = function (rendre) { fermerMenuAvant(rendre); if (document.body.classList.contains('barre-revelee')) revelerBarre(false); };

// Raccourcis (Ctrl+W, Ctrl+N, Ctrl+R... ne sont pas utilisables : Chrome les garde pour lui, Ctrl+R rechargerait la page)
document.addEventListener('keydown', e => {
  if (!e.ctrlKey || e.altKey) return;
  const k = e.key.toLowerCase();
  if (k === 'm' && fenActive) { e.preventDefault(); reduireApp(fenActive); }
});
// majBarre() est appelé à la fin d'explorateur.js (les menus utilisent ses emplacements)
