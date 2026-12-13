// ---------- Boutique d'applis (façon App Store du Mac) ----------
// Barre de gauche : recherche (mots français, ou lien collé : GitHub, Debian, Flathub...) et rayons (Découvrir, Créer,
// Travailler, Jouer, Développer, Catégories, GitHub, Mes applis). Chaque appli a sa fiche (captures, description...).
// Obtenir : téléchargement et installation tout seuls (serveur : boutique.py), puis l'appli arrive dans le dock.
// Lien direct vers une fiche : adresse de l'accueil + #app=<clé> (ex. #app=gimp, #app=gh:auteur/projet).
(() => {
  const C = $('bo-corps'), Q = $('bo-recherche'), Z = $('bo-zoom');
  const ic = d => `<svg viewBox="0 0 24 24"><path d="${d}"/></svg>`;
  const NAV = [
    ['decouvrir', 'Découvrir', 'M12 2l2.9 6.9L22 9.6l-5.4 4.9L18.2 22 12 18.3 5.8 22l1.6-7.5L2 9.6l7.1-.7z'],
    ['creer', 'Créer', 'M20.7 5.6l-2.3-2.3a1 1 0 0 0-1.4 0L7 13.3V17h3.7l10-10a1 1 0 0 0 0-1.4zM4 19h16v2H4z'],
    ['travailler', 'Travailler', 'M10 3h4a2 2 0 0 1 2 2v1h4a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4V5a2 2 0 0 1 2-2zm0 3h4V5h-4z'],
    ['jouer', 'Jouer', 'M7 7h10a5 5 0 0 1 0 10c-1.6 0-2.6-1-3.3-2h-3.4C9.6 16 8.6 17 7 17A5 5 0 0 1 7 7zm-.5 3v1.5H5v1h1.5V14h1v-1.5H9v-1H7.5V10zm9.5.2a1 1 0 1 0 0 2 1 1 0 0 0 0-2zm-2 1.8a1 1 0 1 0 0 2 1 1 0 0 0 0-2z'],
    ['developper', 'Développer', 'M8.7 16.6L4.1 12l4.6-4.6L7.3 6l-6 6 6 6zm6.6 0l4.6-4.6-4.6-4.6L16.7 6l6 6-6 6z'],
    ['mac', 'Comme sur Mac', 'M3 4h18a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1zm1 2v9h16V6zM1 19h22v1.5H1z'],
    ['categories', 'Catégories', 'M4 4h7v7H4zm9 0h7v7h-7zM4 13h7v7H4zm9 0h7v7h-7z'],
    ['github', 'GitHub', 'M12 2a10 10 0 0 0-3.2 19.5c.5.1.7-.2.7-.5v-1.7c-2.8.6-3.4-1.3-3.4-1.3-.4-1.1-1.1-1.4-1.1-1.4-.9-.6.1-.6.1-.6 1 .1 1.5 1 1.5 1 .9 1.5 2.3 1.1 2.9.8.1-.6.4-1.1.6-1.3-2.2-.3-4.6-1.1-4.6-5a3.9 3.9 0 0 1 1-2.7c-.1-.3-.4-1.3.1-2.7 0 0 .8-.3 2.8 1a9.6 9.6 0 0 1 5 0c1.9-1.3 2.8-1 2.8-1 .5 1.4.2 2.4.1 2.7a3.9 3.9 0 0 1 1 2.7c0 3.9-2.4 4.7-4.6 5 .4.3.7.9.7 1.9V21c0 .3.2.6.7.5A10 10 0 0 0 12 2z'],
    ['mes', 'Mes applis', 'M12 3v10.2l3.6-3.6L17 11l-5 5-5-5 1.4-1.4 3.6 3.6V3zM5 18h14v2H5z'],
  ];
  const TITRES = { creer: ['Créer', 'Dessin, photo, musique et vidéo'], travailler: ['Travailler', 'Textes, tableaux, présentations et agenda'],
    jouer: ['Jouer', 'Des jeux pour tous les âges'], developper: ['Développer', 'Pour écrire du code et créer des logiciels'],
    mac: ['Comme sur Mac', 'Les applis du Mac, refaites pour Linux'] };
  const CATS = [['Graphisme', 'Graphics', '#ff6b6b,#c0392b'], ['Photo', 'Photography', '#f7b733,#fc4a1a'], ['Musique', 'Audio', '#ff5f9e,#a1268f'],
    ['Vidéo', 'Video', '#7f5af0,#3a1c71'], ['Jeux', 'Game', '#43e97b,#11998e'], ['Bureautique', 'Office', '#4facfe,#1565c0'],
    ['Internet', 'Network', '#36d1dc,#5b86e5'], ['Éducation', 'Education', '#f093fb,#f5576c'], ['Science', 'Science', '#30cfd0,#330867'],
    ['Développement', 'Development', '#8e9eab,#3a4750'], ['Utilitaires', 'Utility', '#a8e063,#56ab2f'], ['Système', 'System', '#757f9a,#2c3e50']];

  const items = {};                 // clé -> appli (un seul objet par appli, partagé par toutes les vues)
  const esc = s => echapper(String(s == null ? '' : s));
  const reg = a => (items[a.cle] = Object.assign(items[a.cle] || {}, a));
  let rayon = 'decouvrir', vue = 'decouvrir', jeton = 0, minuteur = null, suivi = null, fiche = null;
  let page = null;                  // ce qui est affiché (pour redessiner) : {type, titre, sous, apps, gh, ghErr, ...}

  $('bo-nav').innerHTML = NAV.map(([k, t, d]) => `<button class="bo-nav" data-r="${k}">${ic(d)}<span>${t}</span>${k === 'mes' ? '<i id="bo-nb" hidden></i>' : ''}</button>`).join('');
  const marquer = r => $('bo-nav').querySelectorAll('.bo-nav').forEach(b => b.classList.toggle('actif', b.dataset.r === r));
  $('bo-nav').onclick = e => { const b = e.target.closest('.bo-nav'); if (b) { Q.value = ''; aller(b.dataset.r); } };

  window.ouvrirBoutique = () => {
    fermerMenu(false); cacherDock();
    montrerFen('fen-boutique');
    if (!page) aller('decouvrir');
  };
  $('app-boutique').onclick = () => fenActive === 'fen-boutique' ? cacherFen('fen-boutique') : ouvrirBoutique();

  Q.addEventListener('input', () => { clearTimeout(minuteur); minuteur = setTimeout(() => chercher(Q.value.trim()), 300); });
  Q.addEventListener('keydown', e => { if (e.key === 'Enter') { clearTimeout(minuteur); chercher(Q.value.trim()); } });

  // ---------- Navigation ----------
  function aller(r) {
    rayon = r; marquer(r); C.scrollTop = 0;
    if (r === 'decouvrir') return montrerDecouvrir();
    if (r === 'categories') { vue = 'categories'; page = { type: 'categories' }; return dessiner(); }
    if (r === 'github') return montrerListe({ titre: 'GitHub', sous: 'Des applis populaires publiées sur GitHub', gh: '' });
    if (r === 'mes') return montrerMes();
    if (TITRES[r]) return montrerListe({ titre: TITRES[r][0], sous: TITRES[r][1], url: '/api/boutique/rayon?c=' + r });
  }

  function chercher(q) {
    if (!q) return aller(rayon === 'fiche' ? 'decouvrir' : rayon);
    if (/^(https?:\/\/|www\.)|github\.com\/|packages\.debian\.org|flathub\.org|apps\.(gnome|kde)\.org/i.test(q)) return suivreLien(q);
    marquer(null);
    montrerListe({ titre: 'Résultats pour « ' + q + ' »', url: '/api/boutique/chercher?q=' + encodeURIComponent(q), gh: q, ghApres: 700 });
  }

  // Liste d'applis (rayon, catégorie, recherche), avec ou sans partie GitHub
  async function montrerListe(p) {
    const j = ++jeton;
    vue = 'liste'; page = Object.assign({ type: 'liste', apps: p.url ? null : [], ghApps: p.gh != null ? null : undefined }, p);
    dessiner();
    if (p.url) {
      const r = await api(p.url);
      if (j !== jeton) return;
      page.apps = (r || []).map(reg); dessiner();
    }
    if (p.gh != null) {
      await new Promise(ok => setTimeout(ok, p.ghApres || 0));     // GitHub limite les recherches : on attend la fin de la saisie
      if (j !== jeton) return;
      const r = await api('/api/boutique/github?q=' + encodeURIComponent(p.gh));
      if (j !== jeton) return;
      page.ghApps = ((r && r.apps) || []).map(reg); page.ghErr = (r && r.erreur) || (r ? '' : 'GitHub ne répond pas.');
      dessiner();
    }
  }

  async function montrerDecouvrir() {
    const j = ++jeton;
    vue = 'decouvrir';
    if (!page || page.type !== 'decouvrir') page = { type: 'decouvrir' };
    dessiner();
    const r = await api('/api/boutique/decouvrir');
    if (j !== jeton || !r) return;
    page.cartes = (r.cartes || []).map(c => Object.assign(reg(c), { etiquette: c.etiquette, titre: c.titre, texte: c.texte, image: c.image }));
    page.top = (r.top || []).map(reg);
    dessiner();
    const g = await api('/api/boutique/github?q=');
    if (j !== jeton || !g) return;
    page.gh = (g.apps || []).slice(0, 6).map(reg); dessiner();
  }

  async function montrerMes() {
    const j = ++jeton;
    vue = 'mes'; if (!page || page.type !== 'mes') page = { type: 'mes' };
    dessiner();
    const m = await api('/api/boutique/mes-applis');
    if (j !== jeton || !m) return;
    page.boutique = (m.boutique || []).map(reg); page.systeme = (m.systeme || []).map(reg);
    dessiner();
  }

  async function suivreLien(u) {
    const j = ++jeton;
    marquer(null); vue = 'liste'; page = { type: 'message', texte: 'Ouverture du lien…' }; dessiner();
    const r = await api('/api/boutique/lien?u=' + encodeURIComponent(u));
    if (j !== jeton) return;
    if (r && r.cle) return ouvrirFiche(r.cle);
    page = { type: 'message', texte: 'Ce lien ne mène pas à une appli connue. Colle le lien d\'un projet GitHub (github.com/…), d\'une page Debian, Flathub, GNOME ou KDE.' };
    dessiner();
  }

  // ---------- Dessin ----------
  function icone(a) {
    if (a.icone_url) return `<img src="${esc(a.icone_url)}"${a.source === 'github' && !a.installe ? ' class="av"' : ''} alt="">`;
    if (a.icone) return `<img src="/icone-catalogue?v=${encodeURIComponent(a.icone)}" alt="">`;
    return `<b>${esc((a.nom || '?').charAt(0).toUpperCase())}</b>`;
  }
  function bouton(a, dansFiche) {
    const e = a.etat;
    if (e && e.etat === 'installation') return `<div class="bo-prog" title="${esc(e.msg)}"><div style="width:${e.pct}%"></div><span>${esc(e.msg)} ${e.pct} %</span></div>`;
    if (a.installe) return `<button class="bo-ouvrir" data-c="${esc(a.cle)}">Ouvrir</button>` + (dansFiche ? `<button class="bo-desinst" data-c="${esc(a.cle)}">Désinstaller</button>` : '');
    const err = e && e.etat === 'erreur' ? `<div class="bo-err">${esc(e.msg)}</div>` : '';
    if (a.source === 'github' && a.installable === undefined) return `<button class="bo-voir" data-c="${esc(a.cle)}">Voir</button>`;
    if (a.installable === false) return `<span class="bo-non">Pas de version à installer sur Linux</span>`;
    return `<button class="bo-obtenir" data-c="${esc(a.cle)}">Obtenir</button>` + err;
  }
  const carte = a => `<div class="bo-app" data-c="${esc(a.cle)}">
      <div class="bo-ic">${icone(a)}</div>
      <div class="bo-txt"><div class="bo-nom">${esc(a.nom)}${a.source === 'github' ? '<span class="bo-gh">GitHub</span>' : ''}</div><div class="bo-res">${esc(a.resume)}</div></div>
      <div class="bo-act" data-act="${esc(a.cle)}">${bouton(a)}</div></div>`;
  const grille = l => `<div class="bo-grille">${l.map(carte).join('')}</div>`;
  const attente = t => `<div class="bo-vide">${t}</div>`;

  function dessiner() {
    if (vue === 'fiche') return dessinerFiche();
    const p = page; if (!p) return;
    let h = '';
    if (p.type === 'message') h = attente(esc(p.texte));
    else if (p.type === 'decouvrir') {
      h = '<h1>Découvrir</h1>';
      if (!p.cartes) h += attente('Chargement…');
      else {
        const [u, ...autres] = p.cartes;
        if (u) h += `<div class="bo-une" data-c="${esc(u.cle)}" style="background-image:url('${esc(u.image)}')"><div>
            <span class="bo-etq">${esc(u.etiquette)}</span><h2>${esc(u.titre)}</h2><p>${esc(u.texte)}</p><span class="bo-plus">Voir ${esc(u.nom)} ›</span></div></div>`;
        h += `<div class="bo-duo">${autres.map(c => `<div class="bo-carte" data-c="${esc(c.cle)}"><div>
            <span class="bo-etq">${esc(c.etiquette)}</span><h2>${esc(c.titre)}</h2><p>${esc(c.texte)}</p><span class="bo-plus">Voir ${esc(c.nom)} ›</span></div>
            <div class="bo-gic">${icone(c)}</div></div>`).join('')}</div>`;
        h += '<h3>Les incontournables</h3>' + grille(p.top || []);
        h += '<h3>Populaires sur GitHub</h3>' + (p.gh ? grille(p.gh) : attente('Chargement…'));
      }
    } else if (p.type === 'categories') {
      h = '<h1>Catégories</h1><div class="bo-tuiles">' + CATS.map(([t, k, c]) =>
        `<button class="bo-tuile" data-cat="${k}" data-t="${t}" style="background:linear-gradient(135deg,${c})">${t}</button>`).join('') + '</div>';
    } else if (p.type === 'mes') {
      h = '<h1>Mes applis</h1>';
      if (!p.boutique) h += attente('Chargement…');
      else { const tous = [...p.boutique, ...p.systeme]; h += `<div class="bo-sous">${tous.length} applis installées sur le PC</div>` + grille(tous); }
    } else {
      h = `<h1>${esc(p.titre)}</h1>` + (p.sous ? `<div class="bo-sous">${esc(p.sous)}</div>` : '');
      if (p.url) h += p.apps === null ? attente('Chargement…') : p.apps.length ? grille(p.apps)
        : attente('Aucune appli trouvée dans le catalogue. Essaie avec d\'autres mots (ex. « dessin », « musique », « jeu »).');
      if (p.ghApps !== undefined) {
        if (p.url) h += '<h3>Sur GitHub</h3>';
        h += p.ghApps === null ? attente('Recherche sur GitHub…') : p.ghApps.length ? grille(p.ghApps) : attente(esc(p.ghErr || 'Rien trouvé sur GitHub.'));
      }
    }
    const haut = C.scrollTop;
    C.innerHTML = h;
    C.scrollTop = haut;
    majNombre();
  }

  // ---------- Fiche de présentation ----------
  let avant = null;                  // vue à retrouver avec « Retour »
  async function ouvrirFiche(cle) {
    if (vue !== 'fiche') avant = { vue, page, rayon, haut: C.scrollTop };
    const j = ++jeton;
    vue = 'fiche'; fiche = null;
    C.innerHTML = '<button class="bo-retour">‹ Retour</button>' + attente('Chargement de la fiche…');
    C.scrollTop = 0;
    const f = await api('/api/boutique/fiche?c=' + encodeURIComponent(cle));
    if (j !== jeton) return;
    if (!f || f.erreur) { C.innerHTML = `<button class="bo-retour">‹ Retour</button>${attente(esc((f && f.erreur) || 'Appli introuvable.'))}`; return; }
    fiche = reg(f);
    dessinerFiche();
  }
  function dessinerFiche() {
    const f = fiche; if (!f) return;
    const info = (t, v) => v ? `<div><small>${t}</small><span title="${esc(v)}">${esc(v)}</span></div>` : '';
    C.innerHTML = `<button class="bo-retour">‹ Retour</button>
      <div class="bo-fh"><div class="bo-gic">${icone(f)}</div>
        <div><h2>${esc(f.nom)}</h2><div class="bo-fres">${esc(f.resume)}</div><div class="bo-dev">${esc(f.dev)}</div>
        <div class="bo-act bo-fact" data-act="${esc(f.cle)}" data-fiche="1">${bouton(f, true)}</div></div></div>
      <div class="bo-infos">${info('Source', f.source === 'github' ? 'GitHub' : 'Debian')}${info('Version', f.ver)}${info('Taille', f.taille)}
        ${info('Licence', f.lic)}${f.etoiles ? info('Étoiles', f.etoiles.toLocaleString('fr-FR')) : ''}${f.type ? info('Format', f.type === 'deb' ? 'Paquet .deb' : 'AppImage') : ''}</div>
      ${(f.shots || []).length ? `<div class="bo-shots">${f.shots.map(u => `<img src="${esc(u)}" alt="" loading="lazy" referrerpolicy="no-referrer">`).join('')}</div>`
        : '<div class="bo-vide" style="padding:6px 0 14px">Pas de capture d\'écran pour cette appli.</div>'}
      <div class="bo-desc">${esc(f.desc || f.resume)}</div>
      ${f.site ? `<div class="bo-site">${esc(f.site)}</div>` : ''}`;
  }
  function retour() {
    if (!avant) return aller('decouvrir');
    vue = avant.vue; page = avant.page; rayon = avant.rayon; marquer(rayon);
    if (vue === 'mes') return montrerMes();
    dessiner(); C.scrollTop = avant.haut || 0;
  }
  C.addEventListener('error', e => { if (e.target.matches && e.target.matches('.bo-shots img')) e.target.remove(); }, true);
  Z.onclick = () => Z.classList.remove('ouvert');

  // ---------- Clics ----------
  C.onclick = async e => {
    if (e.target.closest('.bo-retour')) return retour();
    const tuile = e.target.closest('.bo-tuile');
    if (tuile) return montrerListe({ titre: tuile.dataset.t, url: '/api/boutique/rayon?c=' + encodeURIComponent('cat:' + tuile.dataset.cat) });
    const img = e.target.closest('.bo-shots img');
    if (img) { Z.querySelector('img').src = img.src; Z.classList.add('ouvert'); return; }
    const b = e.target.closest('button');
    const zone = e.target.closest('.bo-app, .bo-une, .bo-carte');
    if (!b) { if (zone) ouvrirFiche(zone.dataset.c); return; }
    const a = items[b.dataset.c]; if (!a) return;
    if (b.classList.contains('bo-voir')) return ouvrirFiche(a.cle);
    if (b.classList.contains('bo-obtenir')) {
      a.etat = { etat: 'installation', pct: 0, msg: 'Préparation' }; majBoutons();
      const r = await api('/api/boutique/installer?v=' + encodeURIComponent(a.cle), true);
      if (!r || !r.ok) { a.etat = { etat: 'erreur', msg: 'Installation impossible.' }; majBoutons(); return; }
      suivre();
    } else if (b.classList.contains('bo-ouvrir')) {
      fermerMenu(false);
      await api('/api/boutique/ouvrir?v=' + encodeURIComponent(a.cle), true);
      setTimeout(majInstallees, 5000);
    } else if (b.classList.contains('bo-desinst')) {
      if (!confirm('Désinstaller « ' + a.nom + ' » ?')) return;
      a.etat = { etat: 'installation', pct: 0, msg: 'Désinstallation' }; majBoutons();
      const ent = ((await api('/api/apps-installees')) || []).find(x => (x.repo && 'gh:' + x.repo === a.cle) || x.pkg === a.cle);
      if (ent) await api('/api/fermer-app?v=' + encodeURIComponent(ent.classe), true);
      await api('/api/boutique/desinstaller?v=' + encodeURIComponent(a.cle), true);
      majInstallees();                     // elle quitte le dock tout de suite
      suivre();
    }
  };

  // Met à jour seulement les boutons (pas toute la page : pas de saut ni de clignotement des images)
  function majBoutons() {
    C.querySelectorAll('[data-act]').forEach(el => { const a = items[el.dataset.act]; if (a) el.innerHTML = bouton(a, !!el.dataset.fiche); });
  }
  async function majNombre() {
    const n = ((await api('/api/apps-installees')) || []).filter(a => a.dock !== false).length;
    const el = $('bo-nb'); if (el) { el.textContent = n; el.hidden = !n; }
  }

  // Avancement des installations (toutes les 0,7 s tant qu'il y en a une)
  async function suivre() {
    clearTimeout(suivi);
    const etats = await api('/api/boutique/etats') || {};
    let encore = false, fini = false;
    Object.values(items).forEach(a => {
      const e = etats[a.cle];
      if (!e) return;
      if (e.etat === 'installation') encore = true;
      if (e.etat === 'fini' && a.etat && a.etat.etat === 'installation') { fini = true; a.installe = e.msg === 'Installée'; }
      a.etat = e.etat === 'fini' ? null : e;
    });
    majBoutons();
    if (fini) { majInstallees(); majNombre(); if (vue === 'mes') montrerMes(); }
    if (encore) suivi = setTimeout(suivre, 700);
  }

  // ---------- Lien direct vers une fiche : …/#app=gh:auteur/projet ou #app=paquet ----------
  function lienAdresse() {
    const m = location.hash.match(/^#app=(.+)$/);
    if (!m) return;
    history.replaceState(null, '', location.pathname);
    fermerMenu(false); cacherDock(); montrerFen('fen-boutique');
    if (!page) page = { type: 'decouvrir' };
    ouvrirFiche(decodeURIComponent(m[1]));
  }
  addEventListener('hashchange', lienAdresse);
  lienAdresse();

  // ---------- Applis installées par la Boutique : dans le dock ----------
  window.majInstallees = async () => {
    const apps = await api('/api/apps-installees');
    if (!Array.isArray(apps)) return;
    const z = $('dock-installees');
    z.innerHTML = '';
    apps.filter(a => a.dock !== false).forEach(a => {
      const b = document.createElement('button');
      b.className = 'app installee'; b.id = 'app-' + a.classe; b.dataset.lancer = a.id; b.dataset.pkg = a.pkg; b.title = a.nom;
      b.innerHTML = '<span class="ic"><img alt="" draggable="false"><b></b></span><span class="nom"></span><span class="point"></span>';
      b.querySelector('.nom').textContent = a.nom;
      b.querySelector('b').textContent = a.nom.charAt(0).toUpperCase();
      const im = b.querySelector('img');
      im.onload = () => b.classList.add('a-icone');
      im.src = '/icone-app?v=' + encodeURIComponent(a.id);
      b.onclick = () => { fermerMenu(false); cacherDock(); api('/api/lancer?v=' + encodeURIComponent(a.id), true); setTimeout(majInstallees, 5000); };
      z.append(b);
    });
    if (window.majPoints) majPoints();
  };
  majInstallees();
})();
