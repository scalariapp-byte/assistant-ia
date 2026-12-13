// ---------- App Journal : les projets et une recherche (données : journal/journal.json et projets.json, via journal.py / guide.py) ----------
// Plus d'onglets : sans recherche on voit les projets ; dès qu'on tape, on voit ce que le journal trouve (projets + fiches).
(() => {
  let attenteJo = null;
  const echJo = t => String(t ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const ETOILE = '<svg class="jo-etoile" viewBox="0 0 24 24"><path d="M12 2.5c.5 4.6 2.4 7 7.5 9.5-5.1 2.5-7 4.9-7.5 9.5-.5-4.6-2.4-7-7.5-9.5 5.1-2.5 7-4.9 7.5-9.5z"/></svg>';
  const NOMS = { realisation: 'Réalisé', bug: 'Souci résolu', image: 'Image' };
  const enRecherche = () => !quiz && $('jo-recherche').value.trim() !== '';
  async function chargerJournal() {
    if (!enRecherche()) return projets();
    const q = $('jo-recherche').value.trim();
    const [r, pj] = await Promise.all([fetch(`/api/journal?q=${encodeURIComponent(q)}&type=`).then(x => x.json()).catch(() => null),
      fetch('/api/projets').then(x => x.json()).catch(() => [])]);
    if (q !== $('jo-recherche').value.trim()) return;          // on a retapé entre-temps
    if (!r) { L.innerHTML = '<div class="jo-vide">Journal indisponible</div>'; return; }
    liste = pj || [];
    r.forEach(f => fichesParId.set(f.id, { ...fichesParId.get(f.id), ...f }));
    const nq = nrm(q), projetsVus = liste.filter(x => nq.split(/\s+/).some(m => m && nrm(x.nom + ' ' + x.objectif).includes(m)));
    cote();
    L.innerHTML = `<div class="jo-entete">${ETOILE}${r.length || projetsVus.length ? `J'ai trouvé ${r.length} élément${r.length > 1 ? 's' : ''}${projetsVus.length ? ` et ${projetsVus.length} projet${projetsVus.length > 1 ? 's' : ''}` : ''} pour « ${echJo(q)} »`
        : `Rien trouvé pour « ${echJo(q)} ». Essaie avec d'autres mots.`}</div>`
      + (projetsVus.length ? `<div class="jo-titre-sec">Projets</div><div class="pj-cartes">${projetsVus.map(carteProjet).join('')}</div>` : '')
      + (r.length ? `<div class="jo-titre-sec">Dans le journal</div>` : '')
      + r.map((f, k) => `
      <div class="jo-fiche" data-fid="${f.id}" style="animation-delay:${Math.min(k, 12) * 10}ms">
        ${f.image ? `<img loading="lazy" src="/api/journal/image?f=${encodeURIComponent(f.image)}" alt="">` : ''}
        <h4>${echJo(f.titre)}</h4>
        <div class="jo-meta"><b class="${f.type}">${NOMS[f.type] || f.type}</b>${f.sous ? `<span class="jo-sous">${echJo(f.sous)}</span>` : ''}${echJo(f.date)}${f.origine ? ' · ' + (f.origine === 'claude' ? 'créée par Claude' : 'donnée par toi') : ''}${f.fichiers?.length ? ' · ' + f.fichiers.map(fichierJo).join(', ') : ''}</div>
        ${f.texte ? `<p>${echJo(f.texte)}</p>` : ''}
        ${f.ou?.length ? `<button class="jo-voir-code" title="Voir le code modifié ou créé"><svg viewBox="0 0 20 20"><path d="M7 6l-4 4 4 4M13 6l4 4-4 4"/></svg>Code : ${f.ou.map(echJo).join(', ')}</button><div class="jo-code"></div>` : ''}
      </div>`).join('');
  }
  const carteProjet = x => `<div class="pj-carte" data-id="${echJo(x.id)}"><h4>${ETOILE}${echJo(x.nom)}</h4><p>${echJo(x.objectif)}</p>
    <div class="pj-pied">${(x.fiches || []).length ? `<span>${arbreSous(x.fiches).kids.size} sous-projets</span><span>${x.fiches.length} fiches</span>` : ''}<span>${x.conv.length} conversation${x.conv.length > 1 ? 's' : ''}</span>${x.choix?.Type ? `<span>${echJo(x.choix.Type)}</span>` : ''}</div></div>`;
  // ---------- Sommaire : projet > sous-projets (« A › B » = un niveau de plus) > fiches ----------
  let vue = localStorage.getItem('jo-vue') || 'sommaire', filtre = localStorage.getItem('jo-filtre') || 'tout', zoomCarte = null;
  const devel = new Set(), fichesParId = new Map();
  let sousOuvert = '', pCourant = null;
  // Un sous-projet seul : ses fiches, avec un niveau de moins (ses propres sous-parties deviennent les sections)
  function vueDe(p) {
    if (!sousOuvert) return p;
    const fs = (p.fiches || []).filter(f => tete(f) === sousOuvert);
    return { ...p, nom: sousOuvert, objectif: `Sous-projet de « ${p.nom} » : ${pl(fs.length, 'fiche')}.`, conv: [], parent: p.nom,
      fiches: fs.map(f => ({ ...f, sous: (f.sous || '').split('›').slice(1).map(x => x.trim()).join(' › ') || 'Général' })) };
  }
  // Historique : flèches ‹ › de la barre, Alt+← / Alt+→, boutons Précédent / Suivant de la souris
  const hist = []; let hpos = -1;
  const etat = () => ({ p: projetOuvert, v: vue, s: sousOuvert, q: $('jo-recherche').value.trim() });
  const majFleches = () => { $('jo-arriere').disabled = hpos <= 0; $('jo-avant').disabled = hpos >= hist.length - 1; };
  function noter() {
    const e = etat(), c = hist[hpos];
    if (c && c.p === e.p && c.v === e.v && c.s === e.s && c.q === e.q) return majFleches();
    if (c && c.q && e.q) hist[hpos] = e;                 // pendant qu'on tape : une seule étape par recherche
    else { hist.splice(hpos + 1); hist.push(e); hpos = hist.length - 1; }
    majFleches();
  }
  function aller(d) {
    const e = hist[hpos + d]; if (!e) return;
    hpos += d; quiz = null; projetOuvert = e.p; vue = e.v; sousOuvert = e.s; $('jo-recherche').value = e.q;
    localStorage.setItem('jo-vue', vue); V.hidden = true; majFleches(); chargerJournal();
  }
  $('jo-arriere').onclick = () => aller(-1);
  $('jo-param').onclick = () => { const m = $('jo-menu-comptes'); m.hidden = false; majComptes(m, true); };
  $('jo-comptes').onclick = () => { const m = $('jo-menu-comptes'); m.hidden = !m.hidden; if (!m.hidden) majComptes(m); };
  document.addEventListener('pointerdown', e => { if (!e.target.closest('.jo-cpt')) $('jo-menu-comptes').hidden = true; }, true);
  $('jo-avant').onclick = () => aller(1);
  document.addEventListener('keydown', e => {
    if (fenActive !== 'fen-journal' || !e.altKey || (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight')) return;
    e.preventDefault(); aller(e.key === 'ArrowLeft' ? -1 : 1);
  });
  $('fen-journal').addEventListener('mouseup', e => { if (e.button === 3) aller(-1); else if (e.button === 4) aller(1); });
  // Barre latérale : les projets, et les sous-projets du projet ouvert
  // les projets les plus récents d'abord ; les autres derrière le bouton « Voir les autres »
  const PJ_MAX = 6; let tousProjets = false;
  const recent = x => (x.fiches || []).reduce((m, f) => (f.date || '') > m ? f.date : m, '') + '|' + Math.max(0, ...(x.conv || []).map(c => c.date || 0)).toString().padStart(12, '0');
  function projetsVisibles() {
    const tri = [...liste].sort((a, b) => recent(b).localeCompare(recent(a)));
    if (tousProjets) return tri;
    const l = tri.slice(0, PJ_MAX), o = tri.find(x => x.id === projetOuvert);
    return o && !l.includes(o) ? [...l, o] : l;
  }
  function cote() {
    const C = $('jo-cote');
    const onK = k => (k === 'param' ? ['__tokens', '__optim'].includes(projetOuvert) : projetOuvert === '__' + k) && !quiz && !enRecherche() ? ' on' : '';
    const bouton = ([k, t, d]) => `<button class="jc-tous${onK(k)}" data-pj="${k}"><svg class="jo-etoile" viewBox="0 0 24 24">${d}</svg><span class="jc-nom">${t}</span>${k === 'direct' ? '<i class="dx-pastille" id="dx-pastille"></i>' : ''}</button>`;
    C.innerHTML = bouton(['accueil', 'Accueil', '<path d="M3 11.5 12 4l9 7.5V20a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z"/>'])
      + `<button class="jc-tous${!projetOuvert && !quiz && !enRecherche() ? ' on' : ''}" data-pj="liste">${ETOILE}<span class="jc-nom">Tous les projets</span></button>`
      + [['direct', 'En direct', '<circle cx="12" cy="12" r="4"/><path d="M5.6 5.6a9 9 0 0 0 0 12.8l1.4-1.4a7 7 0 0 1 0-10zM18.4 5.6 17 7a7 7 0 0 1 0 10l1.4 1.4a9 9 0 0 0 0-12.8z"/>'],
        ['equipe', 'Équipe d’IA', '<circle cx="6" cy="6" r="3"/><circle cx="18" cy="6" r="3"/><circle cx="12" cy="18" r="3"/><path d="M8.5 7.5l2.5 8M15.5 7.5l-2.5 8M9 6h6"/>'],
        ['skills', 'Skills et connecteurs', '<path d="M12 2l2.4 7.4H22l-6.2 4.5 2.4 7.4L12 16.8l-6.2 4.5 2.4-7.4L2 9.4h7.6z"/>'],
        ['claude', 'Réglages de Claude', '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1M2 12h3M19 12h3M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1"/>'],
        ['param', 'Paramètres', '<path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0"/><circle cx="16" cy="6" r="2"/><circle cx="10" cy="12" r="2"/><circle cx="18" cy="18" r="2"/>']].map(bouton).join('')
      + `<div class="jc-titre">Projets</div>`
      + projetsVisibles().map(x => {
        const ouvert = x.id === projetOuvert, ks = ouvert ? enfants(arbreSous(x.fiches || [])) : [];
        return `<button class="jc-p${ouvert && !sousOuvert && !enRecherche() ? ' on' : ''}" data-id="${echJo(x.id)}"><span class="jc-ic">${echJo((x.nom || '?')[0].toUpperCase())}</span><span class="jc-nom">${echJo(x.nom)}</span><i>${(x.fiches || []).length || ''}</i></button>`
          + (ks.length ? `<div class="jc-sous">${ks.map((n, i) => `<button class="${sousOuvert === n.nom && !enRecherche() ? 'on' : ''}" data-p="${echJo(x.id)}" data-sous="${echJo(n.nom)}" style="--c:${TEINTES[i % TEINTES.length]}" title="${echJo(n.nom)}"><b></b><span>${echJo(n.nom)}</span><i>${toutes(n).length}</i></button>`).join('')}</div>` : '');
      }).join('') + (liste.length > PJ_MAX ? `<button class="jc-p jc-plus" data-pj="plus"><span class="jc-ic">${tousProjets ? '−' : '＋'}</span><span class="jc-nom">${tousProjets ? 'Moins de projets' : `Voir les ${liste.length - PJ_MAX} autres projets`}</span></button>` : '') + `<button class="jc-p jc-nouveau${quiz ? ' on' : ''}" data-pj="nouveau"><span class="jc-ic">＋</span><span class="jc-nom">Nouveau projet</span></button>`
      + (projetOuvert === '__direct' && !enRecherche() && window.directQuota ? `<div class="dx-quota">${directQuota()}</div>` : '')
      + `<button class="jc-tous jc-bas${onK('tel')}" data-pj="tel"><svg class="jo-etoile" viewBox="0 0 24 24"><rect x="7" y="2" width="10" height="20" rx="2"/><path d="M11 18h2"/></svg><span class="jc-nom">Applis du téléphone</span></button>`;
  }
  $('jo-cote').addEventListener('click', e => {
    const b = e.target.closest('[data-id],[data-sous],[data-pj]'); if (!b) return;
    if (b.dataset.pj === 'plus') { tousProjets = !tousProjets; cote(); return; }
    quiz = null; $('jo-recherche').value = ''; V.hidden = true;
    if (b.dataset.pj === 'nouveau') quiz = { pas: [0], rep: {} };
    else if (b.dataset.pj === 'liste') { projetOuvert = ''; sousOuvert = ''; }
    else if (b.dataset.pj === 'tokens') { projetOuvert = '__tokens'; sousOuvert = ''; }
    else if (b.dataset.pj === 'param') { projetOuvert = '__' + (localStorage.getItem('pa-onglet') || 'tokens'); sousOuvert = ''; }
    else if (b.dataset.pj === 'accueil') { projetOuvert = '__accueil'; sousOuvert = ''; }
    else if (['direct', 'claude', 'skills', 'equipe', 'tel', 'optim'].includes(b.dataset.pj)) { projetOuvert = '__' + b.dataset.pj; sousOuvert = ''; }
    else if (b.dataset.sous) { projetOuvert = b.dataset.p; sousOuvert = b.dataset.sous; }
    else { projetOuvert = b.dataset.id; sousOuvert = ''; }
    noter(); projets(); L.scrollTop = 0;
  });
  const FILTRES = [['tout', 'Tout'], ['realisation', 'Réalisations'], ['bug', 'Soucis'], ['image', 'Images']];
  const filtres = p => { const fs = p.fiches || []; return `<div class="sp-filtres">${FILTRES.map(([k, t]) => `<button data-pj="f-${k}" class="${filtre === k ? 'on' : ''}">${t}<i>${k === 'tout' ? fs.length : fs.filter(f => f.type === k).length}</i></button>`).join('')}</div>`; };
  const parDate = (a, b) => (a.date || '').localeCompare(b.date || '') || a.id - b.id;
  function galerieGroupes(p) {
    const g = new Map();
    for (const f of (p?.fiches || []).filter(f => f.type === 'image' && f.image).sort(parDate)) { const k = f.sous || 'Divers'; if (!g.has(k)) g.set(k, []); g.get(k).push(f); }
    return [...g.entries()].sort((a, b) => a[0].localeCompare(b[0], 'fr'));
  }
  const imagesDe = p => galerieGroupes(p).flatMap(([, l]) => l.map(f => f.id));
  const tete = f => (f.sous || 'Divers').split('›')[0].trim();
  const memeBranche = (p, f) => (p?.fiches || []).filter(x => (x.type === 'image') === (f.type === 'image') && tete(x) === tete(f)).sort(parDate).map(x => x.id);
  function galerie(p) {
    const gr = galerieGroupes(p);
    if (!gr.length) return `<div class="jo-vide">Pas encore d'image dans ce projet.</div>`;
    return gr.map(([nom, l], i) => `<div class="ga-groupe" style="animation-delay:${Math.min(i, 10) * 40}ms"><h5>${echJo(nom)}<i>${l.length}</i></h5><div class="ga-grille">${l.map(f =>
      `<button class="ga-img" data-img="${f.id}" title="${echJo(f.titre)}"><img loading="lazy" src="/api/journal/image?f=${encodeURIComponent(f.image)}" alt=""><span>${echJo(f.titre)}</span>${f.origine === 'utilisateur' ? '<em>de toi</em>' : ''}</button>`).join('')}</div></div>`).join('');
  }
  // Visionneuse : une fiche en grand (image, texte), précédente / suivante au doigt, aux flèches ou avec les boutons
  const V = document.createElement('div');
  V.className = 'jo-visio'; V.hidden = true;
  V.innerHTML = `<div class="jv-fond" data-jv="fermer"></div><div class="jv-boite"><button class="jv-x" data-jv="fermer" title="Fermer">✕</button>
    <button class="jv-nav g" data-jv="-1" title="Précédente">‹</button><button class="jv-nav d" data-jv="1" title="Suivante">›</button><div class="jv-corps"></div></div>`;
  $('fen-journal').appendChild(V);
  let jvListe = [], jvI = 0, jvX = null, jvGlisse = false;
  function voirFiche(id, l) {
    jvListe = l?.includes(id) ? l : [id]; jvI = jvListe.indexOf(id); afficherVisio();
  }
  function afficherVisio() {
    const f = fichesParId.get(jvListe[jvI]); if (!f) return;
    V.querySelector('.jv-corps').innerHTML = `${f.image ? `<div class="jv-img"><img src="/api/journal/image?f=${encodeURIComponent(f.image)}" alt=""></div>` : ''}
      <div class="jv-txt"><div class="jo-meta"><b class="${f.type}">${NOMS[f.type] || f.type}</b>${f.sous ? `<span class="jo-sous">${echJo(f.sous)}</span>` : ''}${dateFr(f.date)}${f.origine ? ' · ' + (f.origine === 'claude' ? 'faite par Claude' : 'donnée par toi') : ''}${jvListe.length > 1 ? ` · ${jvI + 1} / ${jvListe.length}` : ''}</div>
      <h3>${echJo(f.titre)}</h3>${f.texte ? `<p>${echJo(f.texte)}</p>` : ''}</div>`;
    V.classList.toggle('sans-img', !f.image);
    V.querySelectorAll('.jv-nav').forEach(b => b.hidden = jvListe.length < 2);
    V.hidden = false;
  }
  const jvAller = d => { jvI = (jvI + d + jvListe.length) % jvListe.length; afficherVisio(); };
  V.addEventListener('click', e => {
    if (jvGlisse) { jvGlisse = false; return; }
    const a = e.target.closest('[data-jv]')?.dataset.jv; if (!a) return;
    a === 'fermer' ? V.hidden = true : jvAller(+a);
  });
  V.addEventListener('pointerdown', e => { jvX = e.clientX; });
  V.addEventListener('pointerup', e => {
    if (jvX !== null && Math.abs(e.clientX - jvX) > 60 && jvListe.length > 1) { jvGlisse = true; jvAller(e.clientX < jvX ? 1 : -1); }
    jvX = null;
  });
  document.addEventListener('keydown', e => {
    if (V.hidden) return;
    if (e.key === 'Escape') { V.hidden = true; e.stopPropagation(); e.preventDefault(); }
    else if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') { jvAller(e.key === 'ArrowRight' ? 1 : -1); e.preventDefault(); }
  }, true);
  const ouverts = new Set(JSON.parse(localStorage.getItem('jo-ouverts') || '[]'));
  const TEINTES = ['#d97757', '#b58cff', '#3ecf74', '#0a84ff', '#ff9f0a', '#ff6482', '#64d2ff', '#e8c547', '#8e8cf8', '#4fd1b5'];
  const dateFr = d => d ? new Date(d + 'T12:00').toLocaleDateString('fr-FR', { day: 'numeric', month: 'short' }) : '';
  const pl = (n, m) => `${n} ${m}${n > 1 ? 's' : ''}`;
  function arbreSous(fs) {
    const r = { kids: new Map(), fiches: [] };
    for (const f of fs) {
      let n = r, cle = '';
      for (const m of (f.sous || 'Divers').split('›').map(x => x.trim()).filter(Boolean)) {
        cle += (cle ? ' › ' : '') + m;
        if (!n.kids.has(m)) n.kids.set(m, { nom: m, cle, kids: new Map(), fiches: [] });
        n = n.kids.get(m);
      }
      n.fiches.push(f);
    }
    return r;
  }
  const toutes = n => [...n.fiches, ...[...n.kids.values()].flatMap(toutes)];
  const enfants = n => [...n.kids.values()].sort((a, b) => a.nom.localeCompare(b.nom, 'fr'));
  const ficheSommaire = f => `<div class="jo-fiche sp-f ${f.type}" data-fid="${f.id}"><div class="sp-f-l"><i class="sp-pt"></i><h4>${echJo(f.titre)}</h4><span class="sp-date">${dateFr(f.date)}</span></div>
    <div class="sp-f-corps">${f.image ? `<img loading="lazy" src="/api/journal/image?f=${encodeURIComponent(f.image)}" alt="">` : ''}${f.texte ? `<p>${echJo(f.texte)}</p>` : ''}
      <div class="jo-meta"><b class="${f.type}">${NOMS[f.type] || f.type}</b>fiche ${f.id}${f.fichiers?.length ? ' · ' + f.fichiers.map(fichierJo).join(', ') : ''}</div>
      ${f.code ? `<button class="jo-voir-code" title="Voir le code modifié ou créé"><svg viewBox="0 0 20 20"><path d="M7 6l-4 4 4 4M13 6l4 4-4 4"/></svg>Voir le code</button><div class="jo-code"></div>` : ''}</div></div>`;
  function section(n, i, niv, force) {
    const fs = toutes(n), nr = fs.filter(f => f.type === 'realisation').length, nb = fs.filter(f => f.type === 'bug').length;
    const der = fs.map(f => f.date || '').sort().pop();
    return `<details class="sp niv${Math.min(niv, 1)}" data-cle="${echJo(n.cle)}" style="--c:${TEINTES[i % TEINTES.length]}"${force || ouverts.has(n.cle) || filtre !== 'tout' ? ' open' : ''}>
      <summary>${niv ? '' : `<span class="sp-ic">${echJo(n.nom[0])}</span>`}<span class="sp-nom"><b>${echJo(n.nom)}</b><small>${pl(nr, 'réalisation')} · ${nb} souci${nb > 1 ? 's' : ''} réglé${nb > 1 ? 's' : ''}${der ? ' · ' + dateFr(der) : ''}</small></span>
        <span class="sp-jauge" title="vert : réalisations, rouge : soucis">${nr ? `<i class="r" style="flex:${nr}"></i>` : ''}${nb ? `<i class="b" style="flex:${nb}"></i>` : ''}</span><span class="sp-chev"></span></summary>
      <div class="sp-corps">${enfants(n).map(k => section(k, i, niv + 1)).join('')}${n.fiches.sort((a, b) => (a.date || '').localeCompare(b.date || '') || a.id - b.id).map(ficheSommaire).join('')}</div></details>`;
  }
  function sommaire(p) {
    const fs = (p.fiches || []).filter(f => filtre === 'tout' || f.type === filtre);
    if (!fs.length && filtre !== 'tout') return `<div class="jo-vide">Rien de ce type dans ce projet.</div>`;
    if (!fs.length) return `<div class="jo-vide">Pas encore de fiche dans ce projet : elles arrivent quand Claude travaille dessus.</div>`
      + p.conv.map(c => `<div class="sp-conv">${echJo(c.titre)}</div>`).join('');
    const ks = enfants(arbreSous(fs));
    return ks.map((n, i) => section(n, i, 0, ks.length === 1)).join('');
  }
  function entete(p) {
    const fs = p.fiches || [], n = t => fs.filter(f => f.type === t).length;
    return `<div class="pj-hero"><div class="pj-hero-txt"><small>${p.parent ? `<a data-id="${echJo(p.id)}">${echJo(p.parent)}</a> › sous-projet` : 'Projet'}</small><h2>${echJo(p.nom)}</h2><p>${echJo(p.objectif)}</p></div>${p.parent ? '' : `<div class="pj-depot"><div class="pj-depot-l"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>
      <div><small>Dossier sur ce PC</small><a data-pj="dossier-ouvrir" title="Ouvrir ce dossier">${echJo(p.dossier || 'non indiqué : touche Modifier')}</a></div>
      <button data-pj="dossier-ouvrir">Ouvrir</button><button data-pj="dossier-modif">Modifier</button></div>
      <div class="pj-depot-l" id="gh-zone"><svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2a10 10 0 0 0-3.2 19.5c.5.1.7-.2.7-.5v-1.7c-2.8.6-3.4-1.3-3.4-1.3-.4-1.2-1.1-1.5-1.1-1.5-.9-.6.1-.6.1-.6 1 .1 1.5 1 1.5 1 .9 1.5 2.3 1.1 2.9.8.1-.6.3-1.1.6-1.3-2.2-.3-4.6-1.1-4.6-5 0-1.1.4-2 1-2.7-.1-.3-.4-1.3.1-2.7 0 0 .8-.3 2.8 1a9.6 9.6 0 0 1 5 0c1.9-1.3 2.8-1 2.8-1 .5 1.4.2 2.4.1 2.7.6.7 1 1.6 1 2.7 0 3.9-2.3 4.7-4.6 5 .4.3.7.9.7 1.9V21c0 .3.2.6.7.5A10 10 0 0 0 12 2z"/></svg><div><small>GitHub</small><span>Vérification…</span></div></div>
      <div id="gh-panneau"></div></div>${(setTimeout(() => window.majGithub && majGithub(p), 0), '')}`}
      <div class="pj-stats"><span><b>${arbreSous(fs).kids.size}</b><i>sous-projets</i></span><span><b>${n('realisation')}</b><i>réalisations</i></span>
      <span><b>${n('bug')}</b><i>soucis réglés</i></span><span><b>${n('image')}</b><i>images</i></span>${p.parent ? '' : `<span><b>${p.conv.length}</b><i>conversations</i></span><span><b>${[[p.duree / 86400, 'j'], [p.duree % 86400 / 3600, 'h'], [p.duree % 3600 / 60, 'min']].map(([v, u]) => [Math.floor(v || 0), u]).filter(x => x[0]).map(x => x.join(' ')).join(' ') || '0 min'}</b><i>de travail de Claude</i></span>`}</div></div>`;
  }
  $('jo-liste').addEventListener('toggle', e => {
    const d = e.target; if (!d.classList?.contains('sp')) return;
    d.open ? ouverts.add(d.dataset.cle) : ouverts.delete(d.dataset.cle);
    localStorage.setItem('jo-ouverts', JSON.stringify([...ouverts]));
  }, true);
  // ---------- Projets : objectif principal + questionnaire + diagramme (données : journal/projets.json, via guide.py) ----------
  let projetOuvert = '__accueil', liste = [], quiz = null;
  // Accueil et autres pages : aller quelque part dans le journal depuis un autre fichier (accueil.js)
  window.joAller = (k, id) => {
    quiz = k === 'nouveau' ? { pas: [0], rep: {} } : null; $('jo-recherche').value = ''; V.hidden = true;
    projetOuvert = k === 'projet' ? id : k === 'liste' || k === 'nouveau' ? '' : '__' + k; sousOuvert = '';
    if (['tokens', 'optim'].includes(k)) localStorage.setItem('pa-onglet', k);
    noter(); projets(); L.scrollTop = 0;
  };
  window.joPage = () => projetOuvert;
  const L = $('jo-liste');
  // hauteur visible de la liste : la colonne « Progression » d'En direct ne doit pas dépasser la fenêtre
  if (window.ResizeObserver) new ResizeObserver(() => L.style.setProperty('--jo-h', L.clientHeight + 'px')).observe(L);
  const envoyerPj = corps => fetch('/api/projets', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corps) }).then(x => x.json()).catch(() => ({ erreur: 'serveur' }));
  // Questionnaire : chaque question peut dépendre des réponses d'avant (si) ; les langages dépendent du type choisi
  const VISUEL = ['Site web', 'Application web', 'Application mobile', 'Logiciel pour PC', 'Jeu', 'Extension de navigateur'];
  const QUESTIONS = [
    // n = niveau : 1 toujours, 2 projet moyen ou gros, 3 gros projet seulement ; m = QCM à plusieurs réponses
    { k: 'Type', q: 'Que veux-tu créer ?', o: ['Site web|quelques pages, blog, portfolio, boutique', 'Application web|s\'utilise dans le navigateur', 'Application mobile|Android, iPhone',
      'Logiciel pour PC|une fenêtre sur l\'ordinateur', 'Jeu', 'Script / automatisation|une tâche faite toute seule', 'Bot|Discord, Telegram…', 'Extension de navigateur|pour Chrome', 'API / serveur|des données pour d\'autres programmes'] },
    { k: 'Taille', q: 'Quelle taille de projet ?', o: ['Petit|un essai, quelques heures — environ 15 questions', 'Moyen|quelques jours — environ 30 questions', 'Gros|un vrai projet complet — environ 45 questions'] },
    { k: 'Pour qui', q: 'Pour qui est-ce ?', o: ['Moi seulement', 'Ma famille / mes amis', 'Un client', 'Tout le monde (public)'] },
    { k: 'Problème', q: 'Ça sert surtout à quoi ?', o: ['Gagner du temps|automatiser une corvée', 'S\'amuser', 'Apprendre à coder', 'Montrer / vendre quelque chose', 'Ranger / suivre des infos', 'Communiquer avec des gens'] },
    { k: 'Ressemble à', q: 'Ça ressemble à quelque chose qui existe ?', o: ['Rien de connu|idée nouvelle', 'Une app connue, en plus simple', 'Une app connue, avec mes idées en plus', 'Un vieux projet à refaire'] },
    { k: 'Utilisateurs', n: 2, si: r => r['Pour qui'] !== 'Moi seulement', q: 'Combien de personnes vont l\'utiliser ?', o: ['Moins de 10', '10 à 100', '100 à 1 000', 'Plus de 1 000'] },
    { k: 'Âge', n: 2, si: r => r['Pour qui'] !== 'Moi seulement', q: 'Quel âge ont les utilisateurs ?', o: ['Enfants', 'Ados', 'Adultes', 'Personnes âgées', 'Tous'] },
    { k: 'Fréquence', n: 2, q: 'On s\'en sert souvent ?', o: ['Une fois de temps en temps', 'Chaque semaine', 'Chaque jour', 'Tout le temps ouvert'] },
    { k: 'Priorité', n: 2, q: 'Le plus important ?', o: ['Que ça marche vite', 'Que ce soit beau', 'Que ce soit solide', 'Que ce soit simple à modifier'] },
    { k: 'Délai', n: 2, q: 'Pour quand ?', o: ['Aujourd\'hui', 'Cette semaine', 'Ce mois-ci', 'Pas pressé'] },
    { k: 'Budget', n: 3, q: 'Budget pour les services ?', o: ['Gratuit uniquement', 'Petit budget', 'Pas de limite'] },
    { k: 'Niveau', q: 'Ton niveau en code ?', o: ['Débutant|Claude explique tout simplement', 'Je me débrouille|explications courtes', 'À l\'aise|du code, peu de blabla'] },
    { k: 'Genre', si: r => r.Type === 'Site web', q: 'Quel genre de site ?', o: ['Vitrine', 'Blog', 'Portfolio', 'Boutique en ligne'] },
    { k: 'Téléphones', si: r => r.Type === 'Application mobile', q: 'Pour quels téléphones ?', o: ['Android', 'iPhone', 'Les deux'] },
    { k: 'Système', si: r => r.Type === 'Logiciel pour PC', q: 'Pour quel système ?', o: ['Linux', 'Windows', 'Mac', 'Tous'] },
    { k: 'Jeu', si: r => r.Type === 'Jeu', q: 'En 2D ou en 3D ?', o: ['2D', '3D'] },
    { k: 'Joue sur', si: r => r.Type === 'Jeu', q: 'Où se joue-t-il ?', o: ['Navigateur', 'PC', 'Téléphone'] },
    { k: 'Bot pour', si: r => r.Type === 'Bot', q: 'Sur quelle messagerie ?', o: ['Discord', 'Telegram', 'WhatsApp', 'Autre'] },
    { k: 'Genre de jeu', n: 2, si: r => r.Type === 'Jeu', q: 'Quel genre de jeu ?', o: ['Plateforme', 'Puzzle / réflexion', 'Course', 'Tir', 'Aventure / RPG', 'Stratégie', 'Arcade', 'Cartes / plateau'] },
    { k: 'Langages', q: 'Quel langage / quels outils ?', o: r => {
      const t = r.Type, j = { '2D': { Navigateur: ['JavaScript (Canvas)|le plus simple, rien à installer', 'Phaser (JavaScript)'], PC: ['Godot (GDScript)|gratuit, très complet', 'Python (Pygame)|simple pour débuter', 'LÖVE (Lua)', 'Unity (C#)'], Téléphone: ['Godot (GDScript)', 'Unity (C#)', 'Flutter (Flame)'] },
        '3D': { Navigateur: ['Three.js (JavaScript)', 'Babylon.js (JavaScript)'], PC: ['Godot (GDScript)', 'Unity (C#)', 'Unreal (C++)|très lourd'], Téléphone: ['Godot (GDScript)', 'Unity (C#)'] } };
      const m = { Android: ['Kotlin|natif Android'], iPhone: ['Swift|natif iPhone, il faut un Mac'], 'Les deux': [] }[r['Téléphones']] || [];
      const pc = { Windows: ['C# (.NET)|natif Windows'], Mac: ['Swift|natif Mac'] }[r['Système']] || [];
      return ({
        'Site web': ['HTML/CSS/JavaScript|simple, sans outil, conseillé', 'Astro|site rapide, pages en Markdown', 'Hugo|blog très rapide', 'WordPress (PHP)|tout fait, avec administration', 'Next.js (React)']
          .concat(r.Genre === 'Boutique en ligne' ? ['WooCommerce (WordPress)', 'Shopify|payant, tout fait'] : []),
        'Application web': ['Python (Flask/FastAPI) + HTML/JS|comme ton accueil, conseillé', 'React + Node.js', 'Vue + Node.js', 'Svelte (SvelteKit)', 'Next.js (React, tout-en-un)', 'Django (Python, tout-en-un)', 'PHP (Laravel)', 'Go + HTML'],
        'Application mobile': [...m, 'Flutter (Dart)|une seule fois pour Android et iPhone', 'React Native (JavaScript)', 'PWA (HTML/JS)|appli web installable, la plus simple'],
        'Logiciel pour PC': ['Python (GTK / PyQt / Tkinter)|conseillé sur Linux', ...pc, 'Electron (JavaScript)', 'Tauri (Rust + JavaScript)|léger', 'C++ (Qt)', 'Java (JavaFX)'],
        'Jeu': (j[r.Jeu] || j['2D'])[r['Joue sur']] || [],
        'Script / automatisation': ['Python|conseillé', 'Bash|commandes Linux', 'Node.js (JavaScript)'],
        'Bot': ['Python|conseillé', 'Node.js (JavaScript)'],
        'Extension de navigateur': ['JavaScript', 'TypeScript'],
        'API / serveur': ['Python (FastAPI)|conseillé', 'Python (Flask)', 'Node.js (Express)', 'Go', 'PHP', 'Rust (Axum)'],
      }[t] || []).concat(['Laisse Claude choisir|le plus adapté']);
    } },
    { k: 'Tourne sur', si: r => ['Site web', 'Application web', 'API / serveur', 'Bot', 'Script / automatisation'].includes(r.Type), q: 'Où ça va tourner ?', o: ['Ce PC', 'Le Raspberry Pi', 'En ligne (hébergeur)', 'Je ne sais pas encore'] },
    { k: 'Données', si: r => ['Application web', 'Application mobile', 'Logiciel pour PC', 'API / serveur', 'Bot'].includes(r.Type) || r.Genre === 'Boutique en ligne',
      q: 'Faut-il garder des données ?', o: ['Non', 'Oui, simple (fichier JSON)', 'Oui, base SQLite|sur la machine', 'Oui, base en ligne|PostgreSQL, Supabase…'] },
    { k: 'Comptes', n: 2, si: r => ['Application web', 'Application mobile'].includes(r.Type) || r.Genre === 'Boutique en ligne', q: 'Des comptes utilisateurs (connexion) ?', o: ['Non', 'Oui, un seul (moi)', 'Oui, plusieurs personnes', 'Oui, avec des rôles (admin…)'] },
    { k: 'Sécurité', n: 3, si: r => !['Jeu', 'Script / automatisation'].includes(r.Type), q: 'Niveau de sécurité ?', o: ['Normal', 'Renforcé|mots de passe chiffrés, protections, HTTPS'] },
    { k: 'Performance', n: 3, q: 'La vitesse, c\'est important ?', o: ['Pas trop', 'Doit être rapide', 'Doit marcher sur une petite machine (Pi)'] },
    { k: 'Mise en ligne', n: 3, si: r => ['Site web', 'Application web', 'API / serveur'].includes(r.Type), q: 'Mise en ligne ?', o: ['Pas besoin', 'Gratuite|GitHub Pages, Netlify…', 'Avec mon nom de domaine'] },
    { k: 'Fonctions', m: 1, q: 'Qu\'est-ce que ça doit faire ? (plusieurs réponses)', o: r => ({
      'Site web': ['Formulaire de contact', 'Galerie photos', 'Articles / blog', 'Recherche', 'Plusieurs langues', 'Carte (plan)', 'Paiement', 'Lettre d\'info (newsletter)'],
      'Jeu': ['Score / meilleurs scores', 'Plusieurs niveaux', 'Sauvegarde de la partie', 'Multijoueur', 'Musique et sons', 'Menu et options', 'Boutique dans le jeu', 'Succès / trophées'],
      'Script / automatisation': ['Se lance tout seul (horaire)', 'Lit / range des fichiers', 'Envoie des mails ou messages', 'Va chercher des infos sur des sites', 'Fait un rapport', 'Surveille quelque chose'],
      'Bot': ['Commandes (/aide…)', 'Messages automatiques', 'Modération', 'Mini-jeux', 'Rappels', 'Répond avec une IA'],
      'Extension de navigateur': ['Bouton dans la barre', 'Modifie les pages', 'Bloque des choses', 'Garde des notes', 'Raccourcis clavier'],
      'API / serveur': ['Lire / ajouter / modifier / supprimer des données', 'Connexion (jetons)', 'Envoi de fichiers', 'Webhooks', 'Documentation automatique'],
    }[r.Type] || ['Connexion / comptes', 'Notifications', 'Recherche', 'Tableau de bord / graphiques', 'Envoi de fichiers / photos', 'Messagerie / chat', 'Marche sans internet', 'Export PDF / Excel', 'Paiement', 'Calendrier']) },
    { k: 'Pages', n: 2, si: r => VISUEL.includes(r.Type), q: 'Combien de pages / écrans ?', o: ['Un seul', '2 à 5', '6 à 15', 'Plus de 15'] },
    { k: 'Style', si: r => VISUEL.includes(r.Type), q: 'Quel style ?', o: ['Façon Mac', 'Moderne sombre', 'Clair et simple', 'Coloré', 'Rétro / pixel', 'Futuriste / robot', 'Peu importe'] },
    { k: 'Couleurs', n: 2, m: 1, si: r => VISUEL.includes(r.Type), q: 'Quelles couleurs ? (plusieurs réponses)', o: ['Bleu', 'Vert', 'Rouge', 'Violet', 'Orange', 'Jaune', 'Noir / gris', 'Pastel', 'Peu importe'] },
    { k: 'Mode sombre', n: 2, si: r => VISUEL.includes(r.Type), q: 'Mode clair ou sombre ?', o: ['Clair', 'Sombre', 'Les deux|bouton pour changer', 'Suit le système'] },
    { k: 'Police', n: 3, si: r => VISUEL.includes(r.Type), q: 'Quelle police d\'écriture ?', o: ['Système (comme Mac)', 'Arrondie', 'Classique (avec empattements)', 'Machine à écrire', 'Peu importe'] },
    { k: 'Coins', n: 3, si: r => VISUEL.includes(r.Type), q: 'Les coins des boutons et cadres ?', o: ['Bien arrondis', 'Un peu arrondis', 'Carrés'] },
    { k: 'Animations', n: 2, si: r => VISUEL.includes(r.Type), q: 'Des animations ?', o: ['Aucune', 'Discrètes|fondus, survols', 'Beaucoup|effets partout'] },
    { k: 'Icônes', n: 3, si: r => VISUEL.includes(r.Type), q: 'Quelles icônes ?', o: ['Lignes fines', 'Pleines', 'Emojis', 'Aucune'] },
    { k: 'Écrans', n: 2, m: 1, si: r => VISUEL.includes(r.Type) && r.Type !== 'Application mobile', q: 'Sur quels écrans ? (plusieurs réponses)', o: ['Ordinateur', 'Téléphone', 'Tablette', 'Écran tactile'] },
    { k: 'Langue', n: 2, si: r => r.Type !== 'Script / automatisation' && r.Type !== 'API / serveur', q: 'Dans quelle langue ?', o: ['Français', 'Anglais', 'Plusieurs langues'] },
    { k: 'Accessibilité', n: 3, si: r => VISUEL.includes(r.Type), q: 'Accessibilité ?', o: ['Pas besoin', 'Oui|gros textes, contrastes, lecteur d\'écran'] },
    { k: 'Navigation', n: 2, si: r => VISUEL.includes(r.Type), q: 'Comment on passe d\'un écran à l\'autre ?', o: ['Menu en haut', 'Barre sur le côté', 'Onglets en bas|comme sur téléphone', 'Un seul écran qui défile', 'Laisse Claude choisir'] },
    { k: 'Contenus', n: 2, si: r => VISUEL.includes(r.Type), q: 'Les textes et images ?', o: ['Je les fournis', 'Claude met des exemples à remplacer', 'Claude les écrit / les crée', 'Ils viennent d\'internet (automatique)'] },
    { k: 'Logo', n: 3, si: r => VISUEL.includes(r.Type), q: 'Un logo ?', o: ['J\'en ai déjà un', 'Claude en dessine un simple', 'Pas besoin'] },
    { k: 'Ton', n: 2, si: r => r.Type !== 'Script / automatisation' && r.Type !== 'API / serveur', q: 'Le ton des textes ?', o: ['Tutoiement, détendu', 'Vouvoiement, sérieux', 'Drôle', 'Très court, sans blabla'] },
    { k: 'Hors connexion', n: 2, si: r => !['Site web', 'API / serveur', 'Bot'].includes(r.Type), q: 'Doit marcher sans internet ?', o: ['Oui', 'Non', 'En partie'] },
    { k: 'Notifications', n: 3, si: r => ['Application web', 'Application mobile', 'Logiciel pour PC'].includes(r.Type), q: 'Des notifications / rappels ?', o: ['Non', 'Dans l\'app seulement', 'Sur le bureau / le téléphone', 'Par mail'] },
    { k: 'Sauvegardes', n: 3, si: r => r.Données && r.Données !== 'Non', q: 'Sauvegarder les données ?', o: ['Pas besoin', 'Copie automatique chaque jour', 'Bouton exporter / importer'] },
    { k: 'Statistiques', n: 3, si: r => ['Site web', 'Application web', 'Application mobile'].includes(r.Type), q: 'Voir qui l\'utilise (statistiques) ?', o: ['Non', 'Oui, simple et sans pistage', 'Oui, détaillé'] },
    { k: 'Plus tard', n: 2, q: 'Le projet va grandir ensuite ?', o: ['Non, c\'est fini une fois fait', 'Un peu, quelques ajouts', 'Beaucoup, il faut prévoir large'] },
    { k: 'À éviter', m: 1, q: 'Qu\'est-ce qu\'il NE faut PAS ? (plusieurs réponses)', o: ['Trop de boutons', 'Publicités', 'Créer un compte', 'Services payants', 'Installation compliquée', 'Envoyer mes données en ligne', 'Rien de spécial'] },
    { k: 'Validation', q: 'Comment on sait que c\'est réussi ?', o: ['Ça marche du premier coup', 'C\'est beau et agréable', 'Mes utilisateurs l\'adoptent', 'Ça tient sans bugs dans la durée'] },
    { k: 'Première étape', n: 2, q: 'Par quoi commencer ?', o: ['Une maquette à regarder|pour valider le look', 'Le cœur du programme|ce qui fait marcher le reste', 'Tout d\'un coup'] },
    { k: 'Commentaires', n: 2, q: 'Commentaires dans le code ?', o: ['En français', 'En anglais', 'Le moins possible'] },
    { k: 'Noms dans le code', n: 3, q: 'Noms des variables et fonctions ?', o: ['En français', 'En anglais'] },
    { k: 'Versions', n: 2, q: 'Garder l\'historique des versions ?', o: ['Oui, avec Git|on peut revenir en arrière', 'Oui, Git + GitHub|copie en ligne', 'Non'] },
    { k: 'Tests', n: 3, q: 'Des tests automatiques ?', o: ['Non', 'Quelques-uns', 'Beaucoup|plus solide, plus long'] },
  ];
  const NIV = { Petit: 1, Moyen: 2, Gros: 3 };
  const ok = (Q, r) => (Q.n || 1) <= (NIV[r.Taille] || 2) && (!Q.si || Q.si(r));
  const suivante = (i, r) => { while (i < QUESTIONS.length && !ok(QUESTIONS[i], r)) i++; return i; };
  // Nouveau projet par la discussion : une petite IA du PC pose les questions (projet_ia.py), puis remplit la fiche.
  // Le questionnaire d'avant reste disponible (bouton « Questionnaire »).
  const IA_BONJOUR = 'Salut ! Dis-moi ce que tu veux créer, avec tes mots. Je te poserai quelques questions pour bien comprendre, puis je préparerai le projet.';
  const iaPost = corps => fetch('/api/nouveau-projet', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corps) })
    .then(x => x.json()).catch(() => ({ erreur: 'serveur injoignable' }));
  function dessinerDiscussion() {
    const q = quiz, d = q.ia = q.ia || { msgs: [], brouillon: '', attente: '', erreur: '' };
    const bulle = (moi, texte, gris) => `<div style="align-self:${moi ? 'flex-end' : 'flex-start'};max-width:80%;padding:9px 13px;border-radius:16px;white-space:pre-wrap;line-height:1.45;font-size:14px;background:${moi ? 'rgba(124,92,255,.30)' : 'rgba(127,127,127,.16)'}${gris ? ';opacity:.6' : ''}">${echJo(texte)}</div>`;
    const dit = d.msgs.some(m => m.role === 'user'), gele = d.attente ? ' disabled' : '';
    L.innerHTML = `<div class="pj-q pj-fin" id="pj-ia"><h3>Raconte ton projet</h3><div class="pj-etape">Une petite IA de ton PC te pose les questions (gratuit, rien ne part sur internet).</div>
      <div id="pj-ia-fil" style="display:flex;flex-direction:column;gap:8px;margin:14px 0;max-height:52vh;overflow-y:auto">${bulle(false, IA_BONJOUR)}${d.msgs.map(m => bulle(m.role === 'user', m.content)).join('')}${d.attente ? bulle(false, d.attente, true) : ''}</div>
      ${d.erreur ? `<div style="color:#ff6961;font-size:13px;margin-bottom:8px">${echJo(d.erreur)} <button data-ia="encore">Réessayer</button></div>` : ''}
      <textarea id="pj-ia-texte" rows="2" maxlength="2000" placeholder="${dit ? 'Ta réponse…' : 'ex. une appli pour suivre mes impressions 3D'}"${gele}>${echJo(d.brouillon)}</textarea>
      <button data-ia="annuler">Annuler</button> <button data-ia="questionnaire"${gele}>Questionnaire</button> <button data-ia="envoyer"${gele}>Envoyer</button>${dit ? ` <button class="fort" data-ia="finir"${gele}>Créer le projet</button>` : ''}</div>`;
    const Z = $('pj-ia'), ta = $('pj-ia-texte'), fil = $('pj-ia-fil');
    fil.scrollTop = fil.scrollHeight;
    const revoir = () => { if (quiz === q && q.ia) dessinerDiscussion(); };
    const demander = async () => {
      d.erreur = ''; d.suite = demander; d.attente = d.msgs.length > 1 ? 'Réfléchit…' : 'Réfléchit… (la première réponse peut prendre 40 secondes)'; revoir();
      const r = await iaPost({ action: 'parler', messages: d.msgs });
      d.attente = '';
      if (r.erreur) d.erreur = r.erreur; else d.msgs.push({ role: 'assistant', content: r.texte });
      revoir();
    };
    const finir = async () => {
      d.erreur = ''; d.suite = finir; d.attente = 'Je prépare la fiche du projet…'; revoir();
      const cles = QUESTIONS.filter(x => (x.n || 1) === 1 && !['Taille', 'Ressemble à', 'Niveau', 'Validation', 'Problème'].includes(x.k))   // ceux-là, la petite IA les inventait
        .map(x => ({ k: x.k, q: x.q, o: typeof x.o === 'function' ? undefined : x.o.map(y => y.split('|')[0]) }));
      const r = await iaPost({ action: 'resumer', messages: d.msgs, cles });
      d.attente = '';
      if (quiz !== q) return;
      if (r.erreur) { d.erreur = r.erreur; return revoir(); }
      const rep = r.choix || {};
      q.rep = Object.fromEntries(QUESTIONS.filter(x => rep[x.k] && (!x.si || x.si(rep))).map(x => [x.k, rep[x.k]]));
      q.nom = r.nom; q.but = r.objectif; q.pas = [QUESTIONS.length]; q.mode = 'fiche';
      dessinerQuiz();
    };
    const envoyer = () => {
      const v = ta.value.trim(); if (!v || d.attente) return;
      d.msgs.push({ role: 'user', content: v }); d.brouillon = ''; demander();
    };
    ta.oninput = e => { e.stopPropagation(); d.brouillon = ta.value; };
    ta.onkeydown = e => { e.stopPropagation(); if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); envoyer(); } };
    Z.onclick = e => {
      const a = e.target.closest('[data-ia]')?.dataset.ia; if (!a) return; e.stopPropagation();
      if (a === 'envoyer') envoyer();
      else if (a === 'finir') { if (ta.value.trim()) { d.msgs.push({ role: 'user', content: ta.value.trim() }); d.brouillon = ''; } finir(); }
      else if (a === 'encore') (d.suite || demander)();
      else if (a === 'questionnaire') { q.mode = 'questions'; dessinerQuiz(); }
      else if (a === 'annuler') { quiz = null; projets(); }
    };
    if (!d.attente) ta.focus();
  }
  function dessinerQuiz() {
    if (!quiz.mode) return dessinerDiscussion();
    const { pas, rep } = quiz, i = pas[pas.length - 1], retour = `<button data-pj="retour">← Retour</button>`;
    if (i >= QUESTIONS.length) {
      L.innerHTML = `<div class="pj-fin pj-q"><h3>Dernière étape</h3><div class="pj-choix" style="justify-content:flex-start">${Object.entries(rep).map(([k, v]) => quiz.mode === 'fiche' ? `<i data-oter="${echJo(k)}" title="Clic pour retirer cette réponse" style="cursor:pointer">${echJo(k)} : ${echJo(v)} ✕</i>` : `<i>${echJo(k)} : ${echJo(v)}</i>`).join('')}</div>${quiz.mode === 'fiche' ? '<div class="pj-etape" style="margin-top:6px">Vérifie la fiche : touche une réponse fausse pour la retirer, et corrige le nom ou l\'objectif.</div>' : ''}<br>
        <label>Nom du projet<input id="pj-nom" maxlength="60" placeholder="ex. Site de ma boutique" value="${echJo(quiz.nom || '')}"></label>
        <label>Objectif principal<textarea id="pj-but" rows="3" maxlength="400" placeholder="En une ou deux phrases : à quoi ça sert, pour qui ?">${echJo(quiz.but || '')}</textarea></label>
        ${retour} <button class="fort" data-pj="creer">Créer le projet</button></div>`;
      L.querySelectorAll('[data-oter]').forEach(x => x.onclick = e => { e.stopPropagation(); delete quiz.rep[x.dataset.oter]; quiz.nom = $('pj-nom').value; quiz.but = $('pj-but').value; dessinerQuiz(); });
      return $('pj-nom').focus();
    }
    const Q = QUESTIONS[i], o = typeof Q.o === 'function' ? Q.o(rep) : Q.o;
    const total = pas.length + QUESTIONS.slice(i + 1).filter(q => ok(q, rep)).length;     // estimation (dépend des réponses)
    L.innerHTML = `<div class="pj-q"><div class="pj-etape">Question ${pas.length} / ${total}<span class="pj-barre"><i style="width:${Math.round(pas.length / total * 100)}%"></i></span></div><h3>${echJo(Q.q)}</h3>
      <div class="pj-options${Q.m ? ' multi' : ''}">${o.map(x => { const [t, d] = x.split('|'); return `<button data-rep="${echJo(t)}">${echJo(t)}${d ? `<small>${echJo(d)}</small>` : ''}</button>`; }).join('')}</div>
      ${pas.length > 1 ? retour : `<button data-pj="annuler">Annuler</button>`} <button data-pj="passer">Passer</button>${Q.m ? ' <button class="fort" data-pj="valider">Valider</button>' : ''}</div>`;
  }
  // ---------- Vue « Tokens » : ce que Claude Code a consommé, calculé tout seul par tokens.py (/api/tokens) ----------
  const TK_TYPES = [['lecture', 'Cache relu', '#64d2ff', 0.1], ['ecriture', 'Cache écrit', '#b58cff', 1.25], ['entree', 'Entrée neuve', '#e8c547', 1], ['sortie', 'Réponse écrite', '#d97757', 5]];
  const tkN = n => { n = +n || 0; for (const [s, d] of [['G', 1e9], ['M', 1e6], ['k', 1e3]]) if (Math.abs(n) >= d) return (n / d).toFixed(n / d >= 100 ? 0 : 1).replace('.', ',') + ' ' + s; return String(Math.round(n)); };
  const tkJour = j => new Date(j + 'T12:00').toLocaleDateString('fr-FR', { day: 'numeric', month: 'short' });
  const tkPoidsType = (t, k) => (t[k] || 0) * TK_TYPES.find(x => x[0] === k)[3];
  // barres empilées (une par jour / heure), hauteur = poids, couleurs = part de chaque type
  function tkBarres(items, etiq, W = 640, H = 190) {
    const max = Math.max(1, ...items.map(t => t.poids)), n = items.length, bw = (W - 40) / n, g = 34;
    let s = '';
    for (let i = 0; i <= 4; i++) { const y = 10 + (H - 40) * (1 - i / 4); s += `<line x1="${g}" x2="${W}" y1="${y}" y2="${y}" class="tk-grille"/><text x="${g - 5}" y="${y + 3}" class="tk-ax" text-anchor="end">${tkN(max * i / 4)}</text>`; }
    items.forEach((t, i) => {
      let y = H - 30; const x = g + i * bw + bw * .15, w = bw * .7;
      for (const [k, nom, c] of TK_TYPES) {
        const h = tkPoidsType(t, k) / max * (H - 40); if (h <= 0) continue; y -= h;
        s += `<rect x="${x}" y="${y}" width="${w}" height="${Math.max(h, .5)}" fill="${c}" rx="${Math.min(3, w / 4)}"><title>${etiq(t)} · ${nom} : ${tkN(t[k])} tokens (poids ${tkN(tkPoidsType(t, k))})</title></rect>`;
      }
      if (n <= 16 || i % Math.ceil(n / 12) === 0) s += `<text x="${x + w / 2}" y="${H - 14}" class="tk-ax" text-anchor="middle">${etiq(t, true)}</text>`;
    });
    return `<svg viewBox="0 0 ${W} ${H}" class="tk-svg">${s}</svg>`;
  }
  // historique : chaque conversation, groupée par jour, avec la part du quota qu'elle a prise
  // (mesurée par l'app quand elle est connue, sinon estimée ≈ d'après son poids dans la semaine)
  function tkHistorique(r) {
    const qs = (r.quota.semaine || {}).pourcent, sem = r.semaine.poids || 1, il7 = Date.now() / 1000 - 7 * 86400;
    const pc = (v, est) => v == null ? '–' : `${est ? '≈' : ''}${v.toFixed(3).replace('.', ',')} %`;
    let jour = '', h = '';
    for (const c of r.conversations.filter(c => !c.essai)) {
      const d = new Date(c.debut * 1000), j = d.toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long' });
      if (j !== jour) { jour = j; h += `<tr class="tk-jour"><td colspan="5">${j}</td></tr>`; }
      const recent = c.fin > il7, est = c.quota.semaine == null && recent && qs != null;
      h += `<tr title="${echJo(c.titre)}"><td><span>${echJo(c.titre)}</span><small>${d.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })}${c.projet ? ' · ' + echJo(c.projet) : ''} · ${echJo(c.modele)}</small></td>
        <td><b>${pc(c.quota.semaine ?? (est ? c.poids / sem * qs : null), est)}</b></td><td>${pc(c.quota.cinq_heures)}</td><td>${recent ? pc(c.poids / sem * 100) : '–'}</td><td>${tkN(c.poids)}</td></tr>`;
    }
    return `<div class="tk-bloc"><div class="tk-bt">Historique des conversations</div><div class="tk-bx"><b>% semaine</b> et <b>% 5 h</b> : part de ta limite prise par la conversation (≈ = estimée d'après son poids). <b>Part</b> : sa part des tokens des 7 derniers jours.</div>
      <div class="tk-histo"><table class="tk-table"><tr><th>Conversation</th><th>% semaine</th><th>% 5 h</th><th>Part</th><th>Poids</th></tr>${h}</table></div></div>`;
  }
  // courbe : tokens relus par étape, conversation après conversation (plus c'est bas, plus c'est économe)
  function tkCourbe(convs, W = 640, H = 190) {
    const c = convs.filter(x => x.appels >= 2 && !x.essai).slice(0, 30).reverse();
    if (c.length < 2) return '<div class="jo-vide">Pas encore assez de conversations</div>';
    const max = Math.max(...c.map(x => x.par_appel)) * 1.1, g = 34, px = i => g + 10 + i * (W - g - 20) / (c.length - 1), py = v => 10 + (H - 40) * (1 - v / max);
    let s = '';
    for (let i = 0; i <= 4; i++) { const y = py(max * i / 4); s += `<line x1="${g}" x2="${W}" y1="${y}" y2="${y}" class="tk-grille"/><text x="${g - 5}" y="${y + 3}" class="tk-ax" text-anchor="end">${tkN(max * i / 4)}</text>`; }
    const pts = c.map((x, i) => `${px(i)},${py(x.par_appel)}`);
    s += `<defs><linearGradient id="tk-deg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#7c5cff" stop-opacity=".35"/><stop offset="1" stop-color="#7c5cff" stop-opacity="0"/></linearGradient></defs>`
      + `<polygon points="${px(0)},${H - 30} ${pts.join(' ')} ${px(c.length - 1)},${H - 30}" fill="url(#tk-deg)"/>`
      + `<polyline points="${pts.join(' ')}" fill="none" stroke="#b58cff" stroke-width="2.2" stroke-linejoin="round"/>`;
    c.forEach((x, i) => { s += `<circle cx="${px(i)}" cy="${py(x.par_appel)}" r="3.6" fill="${x.modele.startsWith('Haiku') ? '#3ecf74' : x.modele.startsWith('Sonnet') ? '#0a84ff' : '#d97757'}"><title>${echJo(x.titre)}\n${new Date(x.debut * 1000).toLocaleString('fr-FR', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })} · ${x.modele}\n${tkN(x.par_appel)} tokens relus par étape · ${x.appels} étapes</title></circle>`; });
    s += `<text x="${px(0)}" y="${H - 12}" class="tk-ax">plus ancienne</text><text x="${px(c.length - 1)}" y="${H - 12}" class="tk-ax" text-anchor="end">plus récente</text>`;
    return `<svg viewBox="0 0 ${W} ${H}" class="tk-svg">${s}</svg>`;
  }
  // anneau : où part le poids (réponse écrite, cache...)
  function tkAnneau(t) {
    const parts = TK_TYPES.map(([k, nom, c]) => ({ nom, c, v: tkPoidsType(t, k), brut: t[k] })), tot = parts.reduce((a, p) => a + p.v, 0) || 1;
    let a0 = -Math.PI / 2, s = '';
    for (const p of parts) {
      const a1 = a0 + p.v / tot * Math.PI * 2; if (p.v <= 0) continue;
      const arc = (r, a) => `${80 + r * Math.cos(a)},${80 + r * Math.sin(a)}`, big = a1 - a0 > Math.PI ? 1 : 0;
      s += `<path d="M${arc(70, a0)} A70,70 0 ${big} 1 ${arc(70, a1 - .0001)} L${arc(44, a1 - .0001)} A44,44 0 ${big} 0 ${arc(44, a0)}Z" fill="${p.c}"><title>${p.nom} : ${Math.round(p.v / tot * 100)} % du poids</title></path>`;
      a0 = a1;
    }
    return `<div class="tk-anneau"><svg viewBox="0 0 160 160">${s}<text x="80" y="78" text-anchor="middle" class="tk-gros">${tkN(t.poids || tot)}</text><text x="80" y="95" text-anchor="middle" class="tk-ax">poids total</text></svg>
      <div class="tk-legende">${parts.map(p => `<div><b style="background:${p.c}"></b><span>${p.nom}</span><i>${Math.round(p.v / tot * 100)} %</i><small>${tkN(p.brut)} tokens</small></div>`).join('')}</div></div>`;
  }
  const tkListe = (items, cle = 'nom') => { const max = Math.max(1, ...items.map(x => x.poids)); return items.map((x, i) => `<div class="tk-ligne"><span>${echJo(x[cle])}</span><div class="tk-jauge"><b style="width:${x.poids / max * 100}%;background:${TEINTES[i % TEINTES.length]}"></b></div><i>${tkN(x.poids)}</i></div>`).join(''); };
  // Onglet « Designs » : l'IA intégrée à Chrome (Gemini Nano, sur le PC) crée des designs, sans compte ni connexion à l'app
  async function dessinerDesigns() {
    $('jo-compte').textContent = '';
    const etat = typeof LanguageModel === 'undefined' ? 'absente' : await LanguageModel.availability().catch(() => 'unavailable');
    const ETATS = { available: ['prête', '#3ecf74'], downloadable: ['à télécharger (une seule fois, plusieurs Go, au premier design)', '#ff9f0a'], downloading: ['téléchargement en cours…', '#ff9f0a'],
      unavailable: ['pas disponible sur ce PC (matériel trop ancien pour l\'IA de Chrome)', '#ff453a'], absente: ['pas encore activée : elle le sera au prochain démarrage de l\'accueil', '#ff9f0a'] };
    const [txt, c] = ETATS[etat] || [etat, '#ff9f0a'];
    const ex = ['Une carte météo sombre avec une icône soleil', 'Un bouton bleu arrondi avec une ombre douce', 'Un logo SVG de renard minimaliste', 'Une palette de 5 couleurs automne'];
    L.innerHTML = `<div class="tk"><div class="tk-bloc tk-aide"><div class="tk-bt">Designs avec l'IA de Chrome</div>
      <p>L'IA intégrée à Chrome tourne sur le PC lui-même : pas de compte, pas de connexion, pas de tokens Claude. Décris ce que tu veux : bouton, carte, page, logo, palette…</p>
      <p>État : <b style="color:${c}">${txt}</b></p><p>${ex.map(q => `<button class="jo-q" data-q="${echJo(q)}">${echJo(q)}</button>`).join(' ')}</p></div>
      <form class="dx-saisie dz-f"><textarea class="dx-texte" rows="2" placeholder="Décris le design…"></textarea><button class="dx-envoyer" type="submit">Créer</button></form>
      <div class="tk-bloc dz-res" hidden><div class="tk-bt dz-t">Aperçu</div><iframe class="dz-ap" sandbox="" style="width:100%;height:380px;border:0;border-radius:10px;background:#fff"></iframe>
      <details><summary>Voir le code</summary><pre class="dx-cmd dz-code" style="max-height:260px;overflow:auto"></pre></details></div></div>`;
    const ta = L.querySelector('.dx-texte'), res = L.querySelector('.dz-res'), t = L.querySelector('.dz-t');
    let sess = null;
    const creer = async q => {
      q = q.trim(); if (!q) return;
      if (etat === 'absente' || etat === 'unavailable') { res.hidden = false; t.textContent = 'Impossible : l\'IA de Chrome est ' + txt; return; }
      res.hidden = false; t.textContent = 'L\'IA de Chrome dessine…';
      try {
        sess = sess || await LanguageModel.create({
          initialPrompts: [{ role: 'system', content: 'You are a web designer. Answer ONLY with one complete HTML document with embedded CSS (and inline SVG if useful). No explanation, no markdown. Visible texts in French.' }],
          monitor: m => m.addEventListener('downloadprogress', e => { t.textContent = `Téléchargement de l'IA de Chrome : ${Math.round(e.loaded * 100)} %`; }) });
        let html = '';
        for await (const morceau of sess.promptStreaming(q)) { html += morceau; t.textContent = `L'IA de Chrome dessine… (${html.length} caractères)`; }
        html = html.replace(/^\s*```(?:html)?\s*/i, '').replace(/```\s*$/, '');
        L.querySelector('.dz-ap').srcdoc = html; L.querySelector('.dz-code').textContent = html; t.textContent = q;
      } catch (e) { t.textContent = 'Erreur de l\'IA de Chrome : ' + (e.message || e); }
    };
    L.querySelectorAll('.jo-q').forEach(b => b.onclick = () => { ta.value = b.dataset.q; creer(b.dataset.q); });
    ta.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); creer(ta.value); } });
    L.querySelector('.dz-f').onsubmit = e => { e.preventDefault(); creer(ta.value); };
  }

  // Onglet « Réglages de Claude » : modèle, effort, permissions, économies, outils, comptes (les mêmes que dans la fenêtre Claude)
  // GitHub : compte connecté (gh), envoi du projet (l'app choisit les bons fichiers : .gitignore protecteur, secrets bloqués)
  const GH_CSS = `<style id="gh-css">.pj-depot{order:3;flex-basis:100%;display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:8px}.pj-depot #gh-panneau{grid-column:1/-1}.pj-depot #gh-panneau:empty{display:none}
    .pj-depot-l{display:flex;align-items:center;gap:10px;padding:8px 12px;min-width:0;border-radius:12px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.1)}
    .pj-depot-l>svg{width:20px;height:20px;flex:none;opacity:.8}.pj-depot-l>div{flex:1;min-width:0}.pj-depot-l small{display:block;font-size:11px;opacity:.6}
    .pj-depot-l a,.pj-depot-l span{font-size:13px;font-family:ui-monospace,Consolas,monospace;cursor:pointer;word-break:break-all}.pj-depot-l span{font-family:inherit;cursor:default}
    .pj-depot button,#gh-panneau button{border:1px solid rgba(255,255,255,.15);background:rgba(255,255,255,.08);color:inherit;border-radius:9px;padding:5px 11px;font:inherit;font-size:12.5px;cursor:pointer;white-space:nowrap}
    .pj-depot button.fort{background:linear-gradient(135deg,#7c5cff,#d97757);border-color:transparent;color:#fff}
    #gh-panneau:not(:empty){padding:14px;border-radius:12px;background:rgba(255,255,255,.05);border:1px solid rgba(124,92,255,.35);font-size:13px}
    #gh-panneau ul{max-height:180px;overflow:auto;margin:6px 0;padding-left:18px;font-family:ui-monospace,Consolas,monospace;font-size:11.5px;opacity:.8}
    #gh-panneau input[type=text]{background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.12);color:inherit;border-radius:8px;padding:6px 9px;font:inherit;width:100%;box-sizing:border-box;margin:4px 0 8px}
    #gh-panneau .gh-l{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:6px}</style>`;
  window.fichierJo = x => /^https:\/\/github\.com\//.test(x) ? `<a data-gh-lien="1" href="${echJo(x)}" title="Ouvrir sur GitHub" style="color:#a99bff">${echJo(decodeURIComponent(x.split('/').pop()))}</a>` : echJo(x);      // fichier d'un dépôt GitHub : lien cliquable
  const ghPost = c => fetch('/api/github', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(c) }).then(x => x.json()).catch(() => ({ erreur: 'serveur injoignable' }));
  window.majGithub = async p => {
    window.projetCourant = p;
    if (!document.getElementById('gh-css')) document.head.insertAdjacentHTML('beforeend', GH_CSS);
    const z = document.getElementById('gh-zone'); if (!z) return;
    const t = z.querySelector('div'), e = await fetch('/api/github').then(x => x.json()).catch(() => ({}));
    const b = (k, n, f) => `<button data-gh="${k}"${f ? ' class="fort"' : ''}>${n}</button>`;
    z.querySelectorAll('button').forEach(x => x.remove());
    if (!e.gh) t.innerHTML = '<small>GitHub</small><span>GitHub CLI absent sur ce PC</span>';
    else if (!e.compte) t.innerHTML = '<small>GitHub</small><span>Pas connecté (bouton GitHub en haut)</span>';
    else { t.innerHTML = `<small>GitHub · compte ${echJo(e.compte)}</small>${p.github ? `<a data-gh-lien="1" href="https://github.com/${echJo(p.github)}" target="_blank" rel="noopener">github.com/${echJo(p.github)}</a>` : '<span>Pas encore envoyé</span>'}`;
      z.insertAdjacentHTML('beforeend', b('preparer', 'Envoyer sur GitHub', 1)); }
    z.onclick = async ev => {
      const k = ev.target.closest('[data-gh]')?.dataset.gh; if (!k) return; ev.stopPropagation();
      const P = document.getElementById('gh-panneau');
      if (k === 'connecter') { document.getElementById('jo-github')?.click(); return;
        await ghPost({ action: 'connecter' }); P.innerHTML = 'Une fenêtre s\'ouvre : appuie sur Entrée, copie le code affiché, puis valide-le dans le navigateur. Ensuite <button data-gh2="recheck">J\'ai fini</button>';
        P.onclick = ev2 => { if (ev2.target.dataset.gh2) { ev2.stopPropagation(); P.innerHTML = ''; majGithub(p); } }; }
      else if (k === 'deconnecter') { if (confirm('Déconnecter le compte GitHub de ce PC ?')) { await ghPost({ action: 'deconnecter' }); majGithub(p); ghHaut(); } }
      else if (k === 'preparer') {
        P.innerHTML = 'L\'assistant regarde quels fichiers envoyer…';
        const r = await ghPost({ action: 'preparer', id: p.id });
        if (r.erreur) { P.innerHTML = echJo(r.erreur); return; }
        P.innerHTML = `<b>${r.total} fichier(s) partiront</b> (${r.changes} nouveau(x) ou modifié(s)).
          ${r.alerte.length ? `<p style="color:#ff453a">Bloqué : des fichiers secrets sont déjà suivis par git (${r.alerte.map(echJo).join(', ')}).</p>` : ''}
          <ul>${r.fichiers.slice(0, 200).map(f => `<li>${echJo(f)}</li>`).join('')}${r.total > 200 ? `<li>… et ${r.total - 200} autres</li>` : ''}</ul>
          ${r.exclus.length ? `<small style="opacity:.7">Gardés sur le PC (secrets, clés) : ${r.exclus.map(echJo).join(', ')}</small><br>` : ''}
          ${r.gros.length ? `<small style="opacity:.7">Trop gros pour GitHub, gardés sur le PC : ${r.gros.map(echJo).join(', ')}</small><br>` : ''}
          <small style="opacity:.7">Les fichiers de compilation, clés et mots de passe ne partent jamais (liste dans le .gitignore du projet).</small>
          <div style="margin-top:8px"><small>Dépôt GitHub</small><input type="text" id="gh-depot" value="${echJo(r.depot)}"><small>Ce qui a changé (facultatif)</small><input type="text" id="gh-msg" placeholder="ex. ajout de la carte"></div>
          <div class="gh-l"><label><input type="checkbox" id="gh-prive" checked> Dépôt privé (si nouveau)</label><button data-gh2="go" class="fort"${r.alerte.length ? ' disabled' : ''}>Envoyer</button><button data-gh2="annuler">Annuler</button></div>`;
        P.oninput = P.onkeydown = ev2 => ev2.stopPropagation();
        P.onclick = async ev2 => {
          const k2 = ev2.target.dataset.gh2; if (!k2) return; ev2.stopPropagation();
          if (k2 === 'annuler') { P.innerHTML = ''; return; }
          ev2.target.textContent = 'Envoi…'; ev2.target.disabled = true;
          const x = await ghPost({ action: 'envoyer', id: p.id, depot: $('gh-depot').value, message: $('gh-msg').value, prive: $('gh-prive').checked });
          if (x.erreur) { P.insertAdjacentHTML('beforeend', `<p style="color:#ff453a">${echJo(x.erreur)}</p>`); ev2.target.textContent = 'Envoyer'; ev2.target.disabled = false; }
          else { p.github = x.url.replace('https://github.com/', ''); P.innerHTML = `Envoyé : <a data-gh-lien="1" href="${echJo(x.url)}" target="_blank" rel="noopener">${echJo(x.url)}</a>`; majGithub(p); }
        };
      }
    };
  };
  const OP_CSS = `<style>.op{max-width:1000px;margin:0 auto;display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:12px;padding:4px 2px 30px}
    .op .op-hero,.op .op-note{grid-column:1/-1}.op-hero{display:flex;gap:14px;align-items:center;padding:16px 20px;border-radius:18px;background:linear-gradient(135deg,rgba(255,214,10,.16),rgba(217,119,87,.18));border:1px solid rgba(255,255,255,.08)}
    .op-hero i{flex:none;width:44px;height:44px;border-radius:14px;display:grid;place-items:center;background:linear-gradient(135deg,#ffd60a,#d97757);font-style:normal;font-size:21px}.op-hero h2{margin:0;font-size:19px}.op-hero p{margin:2px 0 0;opacity:.7;font-size:13px}
    .op .tk-bloc{margin:0!important;padding:14px 16px!important;border-radius:16px!important;background:rgba(255,255,255,.04)!important;border:1px solid rgba(255,255,255,.08)!important}
    .op .tk-bt{font-size:14px!important;margin:0 0 8px!important;font-weight:600}.op .tk-bt small{opacity:.5;font-weight:400;font-size:11.5px}
    .op .tk-bloc p{position:relative;margin:0!important;padding:5px 0 5px 20px;font-size:12.5px!important;line-height:1.45;opacity:.85;border-top:1px solid rgba(255,255,255,.05)}.op .tk-bt+p{border-top:0}
    .op .tk-bloc:not(.op-note) p:before{content:"✓";position:absolute;left:2px;top:5px;color:#30d158;font-size:11px}.op .tk-bloc p b{color:#fff;font-weight:600}
    .op .op-note{background:rgba(10,132,255,.08)!important;border-color:rgba(10,132,255,.25)!important}.op .op-note p{padding-left:0}</style>`;
  // Applis du téléphone (USB) : grille d'icônes, on coche, on supprime ; les applis système se remettent
  let telSerie = '', telSys = false, telChoix = new Set(), telFiltre = '', telT = 0;
  const TEL_CSS = `<style id="tel-css">.tel{display:flex;flex-direction:column;gap:14px;max-width:1100px;margin:0 auto;padding:4px 2px 90px}
    .tel-hero{display:flex;gap:14px;align-items:center;padding:16px 20px;border-radius:18px;background:linear-gradient(135deg,rgba(48,209,88,.18),rgba(10,132,255,.16));border:1px solid rgba(255,255,255,.08)}
    .tel-hero i{flex:none;width:44px;height:44px;border-radius:14px;display:grid;place-items:center;background:linear-gradient(135deg,#30d158,#0a84ff);font-style:normal;font-size:22px;color:#fff}
    .tel-hero h2{margin:0;font-size:19px}.tel-hero p{margin:2px 0 0;opacity:.7;font-size:13px}
    .tel-barre{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.tel-barre input[type=search]{flex:1;min-width:220px;background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.12);color:inherit;border-radius:12px;padding:9px 13px;font:inherit}
    .tel-seg{display:inline-flex;padding:3px;border-radius:11px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.08)}.tel-seg button{border:0;background:none;color:inherit;opacity:.65;padding:6px 12px;border-radius:8px;font:inherit;font-size:12.5px;cursor:pointer}.tel-seg button.on{opacity:1;background:rgba(255,255,255,.15)}
    .tel-grille{display:grid;grid-template-columns:repeat(auto-fill,minmax(112px,1fr));gap:10px}
    .tel-app{position:relative;display:flex;flex-direction:column;align-items:center;gap:7px;padding:14px 8px 10px;border-radius:16px;background:rgba(255,255,255,.04);border:2px solid transparent;cursor:pointer;text-align:center;transition:.12s;user-select:none}
    .tel-app:hover{background:rgba(255,255,255,.08)}.tel-app.on{border-color:#ff453a;background:rgba(255,69,58,.12)}.tel-app.bloque{opacity:.4;cursor:not-allowed}
    .tel-app img,.tel-app .tel-ini{width:52px;height:52px;border-radius:14px;object-fit:cover}.tel-app .tel-ini{display:grid;place-items:center;font-size:22px;font-weight:600;color:#fff}
    .tel-app b{font-size:12.5px;font-weight:500;line-height:1.25;max-height:2.5em;overflow:hidden;word-break:break-word}.tel-app small{font-size:10px;opacity:.45;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
    .tel-app .tel-coche{position:absolute;top:7px;right:7px;width:20px;height:20px;border-radius:50%;background:#ff453a;color:#fff;font-size:12px;display:none;place-items:center}.tel-app.on .tel-coche{display:grid}
    .tel-bas{position:sticky;bottom:10px;display:flex;gap:10px;align-items:center;justify-content:space-between;padding:12px 16px;border-radius:16px;background:rgba(30,30,32,.95);border:1px solid rgba(255,255,255,.12);box-shadow:0 10px 30px rgba(0,0,0,.4)}
    .tel-btn{border:1px solid rgba(255,255,255,.14);background:rgba(255,255,255,.07);color:inherit;border-radius:10px;padding:8px 14px;font:inherit;font-size:13px;cursor:pointer}.tel-btn.rouge{background:#ff453a;border-color:transparent;color:#fff;font-weight:600}
    .tel-vide{padding:30px;text-align:center;opacity:.7;border:1px dashed rgba(255,255,255,.15);border-radius:16px;line-height:1.6}
    .tel-alerte{padding:10px 14px;border-radius:12px;background:rgba(255,159,10,.12);border:1px solid rgba(255,159,10,.35);font-size:12.5px}
    .tel-retirees{border-radius:16px;background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.08)}.tel-retirees>summary{cursor:pointer;padding:12px 16px;font-size:13.5px;font-weight:500;list-style:none}.tel-retirees>summary::-webkit-details-marker{display:none}.tel-retirees summary small{opacity:.55;font-weight:400;margin-left:6px}
    .tel-liste{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:6px;padding:0 12px 12px}.tel-ligne{display:flex;align-items:center;gap:10px;padding:7px 9px;border-radius:12px;background:rgba(255,255,255,.04)}
    .tel-ligne img{width:30px;height:30px;border-radius:9px;flex:none}.tel-ligne span{flex:1;font-size:12.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.tel-ligne button{border:1px solid rgba(255,255,255,.14);background:rgba(255,255,255,.07);color:inherit;border-radius:8px;padding:4px 10px;font:inherit;font-size:12px;cursor:pointer}
    .tel-suppr{display:flex;flex-wrap:wrap;gap:6px}.tel-suppr button{border:1px solid rgba(255,255,255,.14);background:rgba(255,255,255,.05);color:inherit;border-radius:20px;padding:5px 12px;font:inherit;font-size:12px;cursor:pointer}</style>`;
  const TEL_DEFAUT = 'data:image/svg+xml;base64,' + btoa('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 108 108"><rect width="108" height="108" fill="#3ddc84"/><g stroke="#fff" stroke-opacity=".35" stroke-width=".8">' + [12,24,36,48,60,72,84,96].map(v => `<path d="M${v} 0V108M0 ${v}H108"/>`).join('') + '</g><path d="M30 74h48v34H30z" fill="#000" fill-opacity=".08"/><path d="M31 72a23 23 0 0 1 46 0z" fill="#fff"/><path d="M40 49l-5-9M68 49l5-9" stroke="#fff" stroke-width="2.4" stroke-linecap="round"/><circle cx="44" cy="61" r="2.8" fill="#21a35c"/><circle cx="64" cy="61" r="2.8" fill="#21a35c"/></svg>');
  const telCouleur = t => `hsl(${[...t].reduce((a, c) => a + c.charCodeAt(0), 0) % 360} 55% 45%)`;
  async function dessinerTel(silencieux) {
    if (!document.getElementById('tel-css')) document.head.insertAdjacentHTML('beforeend', TEL_CSS);
    $('jo-compte').textContent = '';
    clearTimeout(telT);
    const hero = `<div class="tel-hero"><i>📱</i><div><h2>Applis du téléphone</h2><p>Branche ton téléphone en USB, touche les applis à enlever, puis « Supprimer ».</p></div></div>`;
    if (!silencieux && !L.querySelector('.tel')) L.innerHTML = `<div class="tk"><div class="tel">${hero}</div></div>`;
    const ap = (await api('/api/applis-tel')) || {};
    const liste = Array.isArray(ap.appareils) ? ap.appareils : [];
    if (projetOuvert !== '__tel') return;
    const deckVu = localStorage.getItem('tel-deck') === '1', caches = liste.filter(a => a.deck && !deckVu);
    const prets = liste.filter(a => a.etat === 'device' && (deckVu || !a.deck));
    if (!prets.length) {
      L.innerHTML = `<div class="tk"><div class="tel">${hero}<div class="tel-vide">${ap.appareils && ap.appareils.erreur ? echJo(ap.appareils.erreur) : liste.some(a => a.etat === 'unauthorized')
        ? '<b>Regarde ton téléphone</b> : accepte « Autoriser le débogage USB » (coche « Toujours autoriser »).'
        : (caches.length ? `Seul le téléphone du Deck (${echJo(caches[0].modele)}) est branché, il est caché. <a href="#" data-tel="deck">L'afficher</a><br><br>` : '') + '<b>Aucun téléphone branché.</b><br>1. Branche-le en USB.<br>2. Sur le téléphone : Paramètres › À propos › touche 7 fois « Numéro de build » (ou « Version MIUI »).<br>3. Paramètres › Options pour les développeurs › active « Débogage USB ».'}</div>
        <div style="text-align:center"><button class="tel-btn" data-tel="re">Réessayer</button></div></div></div>`;
      L.querySelector('[data-tel="re"]').onclick = () => dessinerTel();
      const dk = L.querySelector('[data-tel="deck"]'); if (dk) dk.onclick = e => { e.preventDefault(); localStorage.setItem('tel-deck', '1'); dessinerTel(); };
      telT = setTimeout(() => projetOuvert === '__tel' && dessinerTel(true), 4000);
      return;
    }
    if (!prets.some(a => a.serie === telSerie)) { telSerie = prets[0].serie; telChoix.clear(); }
    const r = (await api(`/api/applis-tel?serie=${encodeURIComponent(telSerie)}${telSys ? '&systeme=1' : ''}`)) || {};
    if (projetOuvert !== '__tel') return;
    if (r.erreur) { L.innerHTML = `<div class="tk"><div class="tel">${hero}<div class="tel-vide">${echJo(r.erreur)}</div></div></div>`; return; }
    const f = telFiltre.toLowerCase(), apps = r.apps.filter(a => !f || (a.nom + ' ' + a.pkg).toLowerCase().includes(f));
    const garderFocus = document.activeElement && document.activeElement.id === 'tel-q';
    L.innerHTML = `<div class="tk"><div class="tel">${hero}
      <div class="tel-barre">${prets.length > 1 ? `<select id="tel-app" class="tel-btn">${prets.map(a => `<option value="${echJo(a.serie)}"${a.serie === telSerie ? ' selected' : ''}>${echJo(a.modele)}</option>`).join('')}</select>` : `<span class="tel-btn" style="cursor:default">📱 ${echJo(prets[0].modele)}</span>`}
        <input type="search" id="tel-q" placeholder="Rechercher une appli" value="${echJo(telFiltre)}">
        ${prets.some(a => a.deck) ? '<button class="tel-btn" data-tel="cacher-deck" title="Le téléphone du Deck ne sera plus montré">Cacher le téléphone du Deck</button>' : ''}
        <div class="tel-seg"><button data-sys="0" class="${telSys ? '' : 'on'}">Mes applis</button><button data-sys="1" class="${telSys ? 'on' : ''}">Applis du système</button></div></div>
      ${telSys ? '<div class="tel-alerte">Composants cachés du téléphone (sans icône sur l’écran d’accueil). Celles grisées sont indispensables et ne peuvent pas être enlevées. Les autres sont seulement retirées pour toi : tu peux les remettre plus bas, ou elles reviennent si le téléphone est remis à zéro.</div>' : ''}
      ${r.en_cours ? `<small style="opacity:.6">Lecture des noms et icônes… (${r.en_cours} restantes, une seule fois)</small>` : ''}
      ${apps.length ? `<div class="tel-grille">${apps.map(a => `<div class="tel-app${telChoix.has(a.pkg) ? ' on' : ''}${a.indispensable ? ' bloque' : ''}" data-pkg="${echJo(a.pkg)}" title="${echJo(a.indispensable ? 'Indispensable au téléphone' : a.pkg)}">
        <span class="tel-coche">✓</span>${a.icone ? `<img src="${a.icone}" alt="">` : `<img src="${TEL_DEFAUT}" alt="">`}<b>${echJo(a.nom)}</b><small>${echJo(a.pkg)}</small></div>`).join('')}</div>`
        : `<div class="tel-vide">${r.apps.length ? 'Aucune appli ne correspond.' : 'Aucune appli installée par toi.'}</div>`}
      ${r.supprimees.length ? `<details class="tel-retirees"><summary>Applis du fabricant retirées <small>${r.supprimees.length} · touche « Remettre » pour la récupérer</small></summary><div class="tel-liste">${r.supprimees.map(a => `<div class="tel-ligne" title="${echJo(a.pkg)}"><img src="${a.icone || TEL_DEFAUT}" alt=""><span>${echJo(a.nom)}</span><button data-remettre="${echJo(a.pkg)}">Remettre</button></div>`).join('')}</div></details>` : ''}
      ${telChoix.size ? `<div class="tel-bas"><span><b>${telChoix.size}</b> appli(s) choisie(s)</span><span><button class="tel-btn" data-tel="vider">Tout décocher</button> <button class="tel-btn rouge" data-tel="suppr">Supprimer</button></span></div>` : ''}
    </div></div>`;
    if (garderFocus) { const i = $('tel-q'); i.focus(); i.setSelectionRange(i.value.length, i.value.length); }
    const Z = L.querySelector('.tel');
    Z.oninput = e => { e.stopPropagation(); if (e.target.id === 'tel-q') { telFiltre = e.target.value; clearTimeout(Z._t); Z._t = setTimeout(() => dessinerTel(true), 200); } };
    Z.onkeydown = e => e.stopPropagation();
    Z.onchange = e => { if (e.target.id === 'tel-app') { telSerie = e.target.value; telChoix.clear(); dessinerTel(); } };
    Z.onclick = async e => {
      const c = e.target.closest('.tel-app,[data-sys],[data-tel],[data-remettre]'); if (!c) return; e.stopPropagation();
      if (c.dataset.pkg) { if (c.classList.contains('bloque')) return; telChoix.has(c.dataset.pkg) ? telChoix.delete(c.dataset.pkg) : telChoix.add(c.dataset.pkg); return dessinerTel(true); }
      if (c.dataset.sys !== undefined) { telSys = c.dataset.sys === '1'; telChoix.clear(); return dessinerTel(); }
      if (c.dataset.remettre) { c.textContent = '…'; const x = await fetch('/api/applis-tel', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ action: 'remettre', serie: telSerie, pkg: c.dataset.remettre }) }).then(x => x.json()).catch(() => ({ erreur: 'serveur injoignable' })); if (x.erreur) alert(x.erreur); return dessinerTel(true); }
      if (c.dataset.tel === 'cacher-deck') { localStorage.setItem('tel-deck', '0'); telSerie = ''; telChoix.clear(); return dessinerTel(); }
      if (c.dataset.tel === 'vider') { telChoix.clear(); return dessinerTel(true); }
      if (c.dataset.tel === 'suppr') {
        const noms = r.apps.filter(a => telChoix.has(a.pkg)).map(a => a.nom);
        if (!c.dataset.ok) { c.dataset.ok = '1'; c.textContent = `Oui, supprimer ${noms.length > 1 ? noms.length + ' applis' : noms[0]}`; c.style.background = '#c4312a'; return; }
        c.textContent = 'Suppression…'; c.disabled = true;
        const x = await fetch('/api/applis-tel', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ action: 'supprimer', serie: telSerie, pkgs: [...telChoix], systeme: telSys }) }).then(x => x.json()).catch(() => ({ erreur: 'serveur injoignable' }));
        const rates = (x.resultats || []).filter(y => !y.ok);
        telChoix.clear();
        if (x.erreur || rates.length) alert(x.erreur || 'Pas supprimées :\n' + rates.map(y => `${y.pkg} : ${y.msg}`).join('\n'));
        return dessinerTel();
      }
    };
    if (r.en_cours) telT = setTimeout(() => projetOuvert === '__tel' && !telChoix.size && dessinerTel(true), 3000);
  }
  // Bouton Téléphone en haut de l'app (à côté de GitHub) : voir le téléphone branché, installer l'APK du projet ouvert, gérer ses applis
  const TEL_ICONE = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><rect x="7" y="2" width="10" height="20" rx="2"/><path d="M11 18h2"/></svg>';
  const HAUT_BTN = 'pointer-events:auto;position:relative;z-index:2;display:inline-flex;align-items:center;gap:6px;margin-left:8px;padding:4px 10px;border-radius:20px;border:1px solid rgba(255,255,255,.15);background:rgba(255,255,255,.07);color:inherit;font:inherit;font-size:12px;font-weight:500;cursor:pointer;vertical-align:middle';
  let telHaut = [], telHautT = 0;
  const estAndroid = p => p && !p.parent && /apk|android/i.test(JSON.stringify(p.choix || {}));
  async function telHautMaj() {
    clearTimeout(telHautT);
    const g = document.getElementById('jo-github'); if (!g) { telHautT = setTimeout(telHautMaj, 1000); return; }
    let b = document.getElementById('jo-tel');
    if (!b) { g.insertAdjacentHTML('afterend', `<span id="jo-tel-w" style="position:relative;display:inline-block;pointer-events:auto"><button id="jo-tel" style="${HAUT_BTN}"></button><div id="jo-tel-menu" hidden></div></span>`); b = document.getElementById('jo-tel');
      b.onclick = ev => { ev.stopPropagation(); const m = document.getElementById('jo-tel-menu'); m.hidden = !m.hidden; if (!m.hidden) { telMenu(); telHautMaj(); } }; }
    const ap = ((await fetch('/api/applis-tel').then(x => x.json()).catch(() => ({}))).appareils);
    const p = window.projetCourant;
    telHaut = (Array.isArray(ap) ? ap : []).filter(a => a.etat !== 'device' || !a.deck || (p && p.id === 'deck') || localStorage.getItem('tel-deck') === '1');
    const ok = telHaut.filter(a => a.etat === 'device');
    const pt = `<i style="width:7px;height:7px;border-radius:50%;background:${ok.length ? '#30d158' : telHaut.length ? '#ff9f0a' : 'rgba(255,255,255,.3)'}"></i>`;
    b.innerHTML = TEL_ICONE + (ok.length === 1 ? echJo(ok[0].modele) : ok.length ? ok.length + ' téléphones' : 'Téléphone') + pt;
    b.title = ok.length ? 'Téléphone branché' : 'Aucun téléphone branché (USB + débogage USB)';
    const m = document.getElementById('jo-tel-menu'); if (m && !m.hidden && !m.contains(document.activeElement)) telMenu();
    if (!document.hidden) telHautT = setTimeout(telHautMaj, 10000);
  }
  function telMenu(msg) {
    const m = document.getElementById('jo-tel-menu'); if (!m) return;
    const ok = telHaut.filter(a => a.etat === 'device'), p = window.projetCourant, choisi = (document.getElementById('tp-serie') || {}).value;
    m.style.cssText = 'position:absolute;top:calc(100% + 8px);left:50%;transform:translateX(-50%);z-index:9999;width:300px;padding:14px;border-radius:14px;background:#1c1c1e;color:#fff;border:1px solid rgba(255,255,255,.12);box-shadow:0 12px 40px rgba(0,0,0,.5);text-align:left;font-size:13px;font-weight:400;line-height:1.45';
    const B = (k, t, fort) => `<button data-tm="${k}" style="display:block;width:100%;margin-top:8px;padding:7px 10px;border-radius:9px;font:inherit;font-size:12.5px;cursor:pointer;color:#fff;border:1px solid ${fort ? 'transparent' : 'rgba(255,255,255,.15)'};background:${fort ? 'linear-gradient(135deg,#7c5cff,#d97757)' : 'rgba(255,255,255,.07)'}">${t}</button>`;
    m.innerHTML = (ok.length
      ? `<b>${ok.length > 1 ? 'Téléphones branchés' : echJo(ok[0].modele)}</b>${ok.length > 1 ? `<select id="tp-serie" style="display:block;width:100%;margin-top:6px;background:#2c2c2e;color:#fff;border:1px solid rgba(255,255,255,.15);border-radius:8px;padding:5px">${ok.map(a => `<option value="${echJo(a.serie)}"${a.serie === choisi ? ' selected' : ''}>${echJo(a.modele)}</option>`).join('')}</select>` : '<div style="opacity:.6;font-size:12px">Branché en USB, prêt</div>'}`
        + (estAndroid(p) ? B('installer', `Installer ${echJo(p.nom)} sur le téléphone`, 1) : '<div style="opacity:.55;font-size:12px;margin-top:8px">Ouvre un projet Android pour pouvoir l\'installer.</div>')
      : telHaut.some(a => a.etat === 'unauthorized') ? '<b>Regarde ton téléphone</b><div style="opacity:.75;font-size:12px">Accepte « Autoriser le débogage USB » (coche « Toujours autoriser »).</div>'
      : '<b>Aucun téléphone branché</b><div style="opacity:.7;font-size:12px">Branche-le en USB et active le « Débogage USB » dans les options pour les développeurs.</div>')
      + (msg ? `<div style="margin-top:8px;font-size:12px">${msg}</div>` : '')
      + B('applis', 'Gérer les applis du téléphone') + B('re', 'Actualiser');
    m.onclick = async e => {
      e.stopPropagation(); const k = e.target.closest('[data-tm]')?.dataset.tm; if (!k) return;
      if (k === 're') return telHautMaj();
      if (k === 'applis') { m.hidden = true; document.querySelector('[data-pj="tel"]')?.click(); return; }
      e.target.textContent = 'Installation…'; e.target.disabled = true;
      const x = await fetch('/api/applis-tel', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ action: 'installer', projet: p.id, serie: (document.getElementById('tp-serie') || {}).value || ok[0].serie }) }).then(x => x.json()).catch(() => ({ erreur: 'serveur injoignable' }));
      telMenu(x.erreur ? `<b style="color:#ff453a">${echJo(x.erreur)}</b>` : `<span style="color:#30d158">✓ ${echJo(x.apk)} installé</span>`);
    };
    m.onchange = m.onkeydown = e => e.stopPropagation();
  }
  document.addEventListener('pointerdown', e => { const m = document.getElementById('jo-tel-menu'); if (m && !e.target.closest('#jo-tel-w')) m.hidden = true; }, true);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) telHautMaj(); });
  setTimeout(telHautMaj, 1200);
  // Bouton GitHub en haut de l'app, à côté du compte Claude : connecter / voir / déconnecter le compte
  const GH_ICONE = '<svg viewBox="0 0 24 24" width="15" height="15" fill="currentColor"><path d="M12 2a10 10 0 0 0-3.2 19.5c.5.1.7-.2.7-.5v-1.7c-2.8.6-3.4-1.3-3.4-1.3-.4-1.2-1.1-1.5-1.1-1.5-.9-.6.1-.6.1-.6 1 .1 1.5 1 1.5 1 .9 1.5 2.3 1.1 2.9.8.1-.6.3-1.1.6-1.3-2.2-.3-4.6-1.1-4.6-5 0-1.1.4-2 1-2.7-.1-.3-.4-1.3.1-2.7 0 0 .8-.3 2.8 1a9.6 9.6 0 0 1 5 0c1.9-1.3 2.8-1 2.8-1 .5 1.4.2 2.4.1 2.7.6.7 1 1.6 1 2.7 0 3.9-2.3 4.7-4.6 5 .4.3.7.9.7 1.9V21c0 .3.2.6.7.5A10 10 0 0 0 12 2z"/></svg>';
  let ghFerme = false;
  function ghCode(r) {      // la fenêtre du code, en grand, toujours devant
      document.getElementById('gh-code')?.remove();
    document.body.insertAdjacentHTML('beforeend', `<div id="gh-code" style="position:fixed;inset:0;z-index:99999;display:grid;place-items:center;background:rgba(0,0,0,.55)">
      <div style="background:#1c1c1e;color:#fff;border:1px solid rgba(255,255,255,.12);border-radius:18px;padding:30px 36px;max-width:560px;text-align:center;font-size:14px;line-height:1.5">
      <div style="font-size:16px;font-weight:600;margin-bottom:6px">Connecter GitHub</div>La page GitHub s'est ouverte dans ton navigateur. Colle-y ce code (il est déjà copié) puis valide :
      <div style="font:700 54px ui-monospace,Consolas,monospace;letter-spacing:3px;margin:14px 0;user-select:all">${echJo(r.code)}</div><button id="gh-copier" style="font-size:16px;font-weight:600;padding:10px 26px;margin-bottom:12px;border:0;border-radius:10px;background:#7c5cff;color:#fff;cursor:pointer">Copier le code</button><br>
      <small style="opacity:.6">Cette fenêtre se ferme toute seule une fois connecté.</small><div style="margin-top:14px;display:flex;gap:12px;justify-content:center;align-items:center">
      <a data-gh-lien="1" href="${echJo(r.url)}" target="_blank" rel="noopener" style="color:#a99bff">Rouvrir la page GitHub</a><button id="gh-code-x" style="border:1px solid rgba(255,255,255,.2);background:none;color:inherit;border-radius:8px;padding:4px 12px">Fermer</button></div></div></div>`);
    const cp = document.getElementById('gh-copier'); cp.onclick = async () => { try { await navigator.clipboard.writeText(r.code); } catch (e) { const t = document.createElement('textarea'); t.value = r.code; document.body.append(t); t.select(); document.execCommand('copy'); t.remove(); } cp.textContent = 'Copié !'; cp.style.background = '#30d158'; setTimeout(() => { cp.textContent = 'Copier le code'; cp.style.background = '#7c5cff'; }, 2000); };
    document.getElementById('gh-code-x').onclick = () => { document.getElementById('gh-code').remove(); ghFerme = true; };
  }
  async function ghHaut(attendre) {
    const cpt = document.querySelector('.jo-cpt'); if (!cpt) return;
    let b = document.getElementById('jo-github');
    if (!b) { cpt.insertAdjacentHTML('afterend', `<button id="jo-github" style="${HAUT_BTN}"></button>`); b = document.getElementById('jo-github'); }
    const e = await fetch('/api/github').then(x => x.json()).catch(() => ({}));
    b.dataset.compte = e.compte || ''; b.dataset.code = e.attente && e.code ? e.code : '';
    b.style.display = e.gh ? 'inline-flex' : 'none';
    b.innerHTML = GH_ICONE + (e.compte ? echJo(e.compte) + '<i style="width:7px;height:7px;border-radius:50%;background:#30d158"></i>' : (e.attente && e.code ? 'Code : <b>' + echJo(e.code) + '</b><span style="margin-left:6px;padding:2px 8px;border-radius:6px;background:#7c5cff;color:#fff;font-size:11px;font-weight:600">Copier</span>' : attendre ? 'Connexion en cours…' : 'Connecter GitHub'));
    if (e.attente && e.code && !e.compte) { if (!document.getElementById('gh-code') && !ghFerme) ghCode(e); if (!attendre) { attendre = 1; } }      // le code reste visible, même après un rechargement de la page
    b.title = e.compte ? `Compte GitHub connecté : ${e.compte} (clic pour déconnecter)` : 'Connecter ton compte GitHub';
    if (attendre && !e.compte && !e.attente) { document.getElementById('gh-code')?.remove(); b.innerHTML = GH_ICONE + 'Connecter GitHub'; attendre = 0; }      // Chrome fermé sans se connecter
    if (attendre && !e.compte) setTimeout(() => ghHaut(attendre < 60 ? attendre + 1 : 0), 3000);
    if (e.compte && attendre) { document.getElementById('gh-code')?.remove(); if (window.projetCourant) majGithub(window.projetCourant); }
    b.onclick = async ev => {
      ev.stopPropagation();
      if (b.dataset.compte) { if (confirm(`Compte GitHub connecté : ${b.dataset.compte}.\nLe déconnecter de ce PC ?`)) { await ghPost({ action: 'deconnecter' }); ghHaut(); } return; }
      if (b.dataset.code) { navigator.clipboard?.writeText(b.dataset.code).catch(() => {}); ghFerme = false; ghCode({ code: b.dataset.code, url: 'https://github.com/login/device' }); const x = b.querySelector('span'); if (x) { x.textContent = 'Copié !'; x.style.background = '#30d158'; } return; }      // code en attente : un clic le copie et remontre la fenêtre
      b.innerHTML = GH_ICONE + 'Ouverture de GitHub…';
      ghFerme = false; const r = await ghPost({ action: 'connecter' }); if (r.erreur) { ghHaut(); return alert(r.erreur); }
      navigator.clipboard?.writeText(r.code).catch(() => {});      // le code est vraiment copié : Ctrl+V sur la page GitHub
      ghCode(r);
      ghHaut(1);
    };
  }
  setTimeout(() => ghHaut(), 800);
  setInterval(async () => {      // un code GitHub demandé d'ailleurs (Claude, un droit en plus) : il s'affiche ici en grand
    if (document.hidden || document.getElementById('gh-code') || ghFerme) return;
    const e = await fetch('/api/github?vite=1').then(x => x.json()).catch(() => ({}));
    if (e.attente && e.code) { ghCode(e); ghHaut(1); }
  }, 4000);
  document.addEventListener('click', ev => { const l = ev.target.closest('a[data-gh-lien]'); if (!l) return; ev.preventDefault(); ev.stopPropagation(); ghPost({ action: 'ouvrir', url: l.href }); }, true);
  // Skills de Claude : présentation, mes skills (recherche), groupes conseillés, GitHub, création ; puis connecteurs
  let skOnglet = 'mes', skFiltre = '', skQ = '', skRepos = null, skRepo = '', skDansRepo = null;
  const skJ = async u => { try { return await (await fetch(u)).json(); } catch (e) { return null; } };
  const skPost = async (u, c) => { try { return await (await fetch(u, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(c) })).json(); } catch (e) { return { erreur: 'serveur injoignable' }; } };
  const SK_CSS = `<style>
    .sk-page{display:flex;flex-direction:column;gap:18px;padding:4px 2px}
    .sk-hero{display:flex;gap:16px;align-items:center;padding:18px 20px;border-radius:18px;background:linear-gradient(135deg,rgba(124,92,255,.22),rgba(217,119,87,.14));border:1px solid rgba(255,255,255,.08)}
    .sk-hero i{flex:none;width:46px;height:46px;border-radius:14px;display:grid;place-items:center;background:linear-gradient(135deg,#7c5cff,#d97757);font-style:normal;font-size:22px;color:#fff}
    .sk-hero h2{margin:0 0 3px;font-size:19px}.sk-hero p{margin:0;opacity:.75;font-size:13px;line-height:1.45}
    .sk-barre{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
    .sk-seg{display:inline-flex;padding:3px;border-radius:12px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.08)}
    .sk-seg button{border:0;background:none;color:inherit;opacity:.7;padding:7px 14px;border-radius:9px;font:inherit;font-size:13px;cursor:pointer}
    .sk-seg button.on{opacity:1;background:rgba(255,255,255,.14);box-shadow:0 1px 3px rgba(0,0,0,.3)}
    .sk-cherche{flex:1;min-width:240px;display:flex;align-items:center;gap:8px;padding:0 6px 0 12px;border-radius:12px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.1)}
    .sk-cherche svg{width:15px;height:15px;opacity:.55;flex:none}.sk-cherche input{flex:1;background:none;border:0;outline:0;color:inherit;font:inherit;padding:9px 0}
    .sk-btn{border:1px solid rgba(255,255,255,.14);background:rgba(255,255,255,.07);color:inherit;border-radius:10px;padding:7px 13px;font:inherit;font-size:12.5px;cursor:pointer;white-space:nowrap}
    .sk-btn:hover{background:rgba(255,255,255,.13)}.sk-btn.fort{background:linear-gradient(135deg,#7c5cff,#d97757);border-color:transparent;color:#fff}
    .sk-grille{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:12px}
    .sk-carte{position:relative;display:flex;flex-direction:column;gap:7px;padding:14px 15px;border-radius:16px;background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.08);transition:.15s}
    .sk-carte:hover{background:rgba(255,255,255,.07);border-color:rgba(255,255,255,.16)}
    .sk-carte h4{margin:0;font-size:14px;display:flex;align-items:center;gap:8px;cursor:pointer}.sk-carte h4 b{width:26px;height:26px;border-radius:8px;display:grid;place-items:center;font-size:12px;background:rgba(124,92,255,.3);flex:none}
    .sk-carte p{margin:0;font-size:12.5px;opacity:.7;line-height:1.4;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
    .sk-pied{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-top:auto;padding-top:6px}.sk-pied .sk-btn{padding:4px 9px;font-size:11.5px}.sk-pied>span{flex:0 0 auto}.sk-pied .sk-inter{margin-left:auto}
    .sk-page,.tel,.rg,.op{font-family:-apple-system,"Segoe UI Variable Text","Segoe UI",system-ui,sans-serif}
    .sk-inter{position:relative;width:38px;height:22px;flex:none}.sk-inter input{opacity:0;width:0;height:0}
    .sk-inter i{position:absolute;inset:0;border-radius:11px;background:rgba(255,255,255,.18);transition:.2s;cursor:pointer}
    .sk-inter i:before{content:"";position:absolute;width:18px;height:18px;left:2px;top:2px;border-radius:50%;background:#fff;transition:.2s}
    .sk-inter input:checked+i{background:#30d158}.sk-inter input:checked+i:before{transform:translateX(16px)}
    .sk-badge{font-size:11px;padding:2px 8px;border-radius:20px;background:rgba(48,209,88,.15);color:#30d158}
    .sk-badge.off{background:rgba(255,255,255,.08);color:inherit;opacity:.6}
    .sk-groupe{padding:16px;border-radius:16px;background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.08)}
    .sk-groupe h3{margin:0 0 2px;font-size:15px}.sk-groupe>p{margin:0 0 10px;font-size:12.5px;opacity:.7}
    .sk-chips{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:12px}.sk-chip{border:1px solid rgba(255,255,255,.14);background:rgba(255,255,255,.05);color:inherit;border-radius:20px;padding:5px 12px;font:inherit;font-size:12.5px;cursor:pointer}
    .sk-chip.ok{border-color:rgba(48,209,88,.5);color:#30d158}
    .sk-vide{padding:26px;text-align:center;opacity:.6;font-size:13px;border:1px dashed rgba(255,255,255,.15);border-radius:16px}
    .sk-form{display:grid;gap:10px;max-width:720px}.sk-form label{font-size:12px;opacity:.7}
    .sk-form input,.sk-form textarea,.cn-form input{width:100%;box-sizing:border-box;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.12);color:inherit;border-radius:10px;padding:9px 11px;font:inherit}
    #sk-detail:not(:empty){padding:18px;border-radius:16px;background:rgba(255,255,255,.05);border:1px solid rgba(124,92,255,.35)}
    #sk-detail h3{margin:0 0 4px}#sk-detail pre{white-space:pre-wrap;max-height:320px;overflow:auto;font-size:12px;opacity:.85;background:rgba(0,0,0,.3);padding:12px;border-radius:10px;margin:10px 0}
    .cn-carte{display:flex;align-items:center;gap:12px;padding:12px 14px;border-radius:14px;background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.08)}
    .cn-point{width:9px;height:9px;border-radius:50%;flex:none;background:#ff453a;box-shadow:0 0 8px #ff453a}.cn-point.ok{background:#30d158;box-shadow:0 0 8px #30d158}.cn-point.auth{background:#ff9f0a;box-shadow:0 0 8px #ff9f0a}
    .cn-carte div{flex:1;min-width:0}.cn-carte b{font-size:13.5px}.cn-carte small{display:block;opacity:.55;font-size:11.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .cn-form{display:flex;gap:8px;flex-wrap:wrap}.cn-form input{flex:1;min-width:180px;width:auto}</style>`;
  const LOUPE = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>';
  function skDetail(s, actions) {
    const d = document.getElementById('sk-detail'); if (!d) return;
    d.innerHTML = s.erreur ? `<small>${echJo(s.erreur)}</small>` : `<h3>${echJo(s.nom)}</h3>${s.repo ? `<small style="opacity:.6">${echJo(s.repo)}</small>` : ''}
      <p style="margin:8px 0 0;opacity:.85">${echJo(s.description || '(pas de description)')}</p><pre>${echJo((s.texte || '').slice(0, 6000))}</pre><div class="sk-barre">${actions}</div>`;
    d.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }
  async function dessinerSkills() {
    const B = document.getElementById('rc-skills'); if (!B) return;
    const ong = [['mes', 'Mes skills'], ['groupes', 'Groupes conseillés'], ['github', 'GitHub'], ['nouveau', 'Créer']];
    let corps = '', l = [];
    const ini = n => echJo((n || '?').charAt(0).toUpperCase());
    if (skOnglet === 'mes') {
      l = (await skJ('/api/skills')) || [];
      const f = skFiltre.toLowerCase(), vus = l.filter(s => !f || (s.nom + ' ' + s.description).toLowerCase().includes(f));
      const act = l.filter(s => s.actif).length;
      corps = `<div class="sk-barre"><label class="sk-cherche">${LOUPE}<input id="sk-filtre" placeholder="Rechercher un skill (dans les miens, ou sur GitHub)" value="${echJo(skFiltre)}"></label><button class="sk-btn" data-sk-gh="1">Chercher sur GitHub</button></div>
        <div style="font-size:12.5px;opacity:.65">${l.length} skill(s) · ${act} activé(s)</div>` +
        (vus.length ? `<div class="sk-grille">${vus.map(s => `<div class="sk-carte"><h4 data-sk-voir="${echJo(s.nom)}"><b>${ini(s.nom)}</b>${echJo(s.nom)}</h4><p>${echJo(s.description)}</p>
          <div class="sk-pied"><span class="sk-badge${s.actif ? '' : ' off'}">${s.actif ? 'Activé' : 'Désactivé'}</span><button class="sk-btn" data-sk-modif="${echJo(s.nom)}">Modifier</button><button class="sk-btn" data-sk-suppr="${echJo(s.nom)}">Supprimer</button>
          <label class="sk-inter" title="Activer / désactiver"><input type="checkbox" data-sk-actif="${echJo(s.nom)}"${s.actif ? ' checked' : ''}><i></i></label></div></div>`).join('')}</div>`
          : `<div class="sk-vide">${l.length ? 'Aucun skill ne correspond. Appuie sur Entrée pour chercher sur GitHub.' : 'Aucun skill pour l\'instant : regarde les groupes conseillés.'}</div>`);
    } else if (skOnglet === 'groupes') {
      const g = await skJ('/api/skills/groupes');
      corps = !Array.isArray(g) ? '<div class="sk-vide">Groupes indisponibles (GitHub injoignable ?)</div>' : `<div style="font-size:12.5px;opacity:.65">Skills officiels d'Anthropic, rangés par usage. Touche un skill pour lire sa présentation.</div><div class="sk-grille">` +
        g.map((x, i) => `<div class="sk-groupe"><h3>${echJo(x.nom)}</h3><p>${echJo(x.resume)}</p><div class="sk-chips">${x.skills.map(s =>
          `<button class="sk-chip${s.installe ? ' ok' : ''}" data-sk-ap="${echJo(s.repo)}|${echJo(s.chemin)}">${s.installe ? '✓ ' : ''}${echJo(s.nom)}</button>`).join('')}</div>
          <button class="sk-btn fort" data-sk-groupe="${i}">${x.skills.every(s => s.installe) ? 'Déjà installé' : 'Installer le groupe'}</button></div>`).join('') + '</div>';
      B._groupes = g;
    } else if (skOnglet === 'github') {
      corps = `<div class="sk-barre"><label class="sk-cherche">${LOUPE}<input id="sk-q" placeholder="Que doit savoir faire le skill ? (ex. excel, seo, tests)" value="${echJo(skQ)}"></label><button data-sk-chercher="1" class="sk-btn fort">Chercher</button></div>`;
      if (skDansRepo) corps += `<div class="sk-barre"><button class="sk-btn" data-sk-retour="1">‹ Retour</button><b>${echJo(skRepo)}</b><small style="opacity:.6">${skDansRepo.length || 0} skill(s)</small></div>` +
        (skDansRepo.erreur ? `<div class="sk-vide">${echJo(skDansRepo.erreur)}</div>` : `<div class="sk-grille">${skDansRepo.map(s => `<div class="sk-carte"><h4 data-sk-ap="${echJo(s.repo)}|${echJo(s.chemin)}"><b>${ini(s.nom)}</b>${echJo(s.nom)}</h4><p>${echJo(s.chemin)}</p>
          <div class="sk-pied"><span>${s.installe ? '<span class="sk-badge">Installé</span>' : ''}</span><button class="sk-btn" data-sk-ap="${echJo(s.repo)}|${echJo(s.chemin)}">Voir</button></div></div>`).join('')}</div>`);
      else if (skRepos) corps += skRepos.erreur ? `<div class="sk-vide">${echJo(skRepos.erreur)}</div>` : skRepos.length ? `<div class="sk-grille">${skRepos.map(r => `<div class="sk-carte"><h4 data-sk-repo="${echJo(r.repo)}"><b>${ini(r.repo.split('/')[1])}</b>${echJo(r.repo.split('/')[1] || r.repo)}</h4>
          <p>${echJo(r.description)}</p><div class="sk-pied"><span style="font-size:12px;opacity:.6">${r.etoiles !== '' ? '★ ' + r.etoiles + ' · ' : ''}${echJo(r.repo.split('/')[0])}</span><button class="sk-btn" data-sk-repo="${echJo(r.repo)}">Ouvrir</button></div></div>`).join('')}</div>` : '<div class="sk-vide">Aucun skill Claude trouvé pour cette recherche.</div>';
      else corps += '<div class="sk-vide">Cherche des skills pour Claude publiés sur GitHub (seuls les dépôts de skills Claude sont montrés).</div>';
    } else {
      corps = `<div class="sk-form"><label>Nom</label><input id="sk-nom" placeholder="ex. resume-reunion"><label>Quand l'utiliser</label><input id="sk-desc" placeholder="ex. quand je demande le résumé d'une réunion">
        <label>Instructions pour Claude</label><textarea id="sk-texte" rows="8"></textarea><div class="sk-barre"><button class="sk-btn fort" data-sk-enr="1">Enregistrer le skill</button><span id="sk-msg" style="opacity:.8"></span></div></div>`;
    }
    B.innerHTML = SK_CSS + `<div class="sk-page"><div class="sk-hero"><i>✦</i><div><h2>Skills</h2><p>Un skill est une fiche d'instructions que Claude lit tout seul quand ta demande correspond à sa description.
      Seuls les skills activés sont vus par Claude ; avec au moins un skill activé, chaque message coûte environ 6 700 tokens de plus.</p></div></div>
      <div class="sk-seg">${ong.map(([k, n]) => `<button data-sk-onglet="${k}" class="${skOnglet === k ? 'on' : ''}">${n}</button>`).join('')}</div>${corps}<div id="sk-detail"></div></div>`;
    const ap = async v => { const [repo, chemin] = v.split('|'); skDetail({ nom: 'Chargement…' }, '');
      const s = await skJ(`/api/skills/apercu?repo=${encodeURIComponent(repo)}&chemin=${encodeURIComponent(chemin)}`) || { erreur: 'aperçu indisponible' };
      skDetail(s, s.erreur ? '' : `<button class="sk-btn fort" data-sk-installer="${echJo(repo)}|${echJo(chemin)}">Installer ce skill</button><a data-gh-lien="1" class="sk-btn" href="https://github.com/${echJo(repo)}/blob/HEAD/${echJo(chemin)}" target="_blank" rel="noopener">Voir sur GitHub</a>`); };
    B.oninput = e => { e.stopPropagation(); if (e.target.id === 'sk-filtre') { skFiltre = e.target.value; clearTimeout(B._t); B._t = setTimeout(async () => { await dessinerSkills(); const i = document.getElementById('sk-filtre'); i.focus(); i.setSelectionRange(i.value.length, i.value.length); }, 250); } };
    B.onkeydown = e => { e.stopPropagation(); if (e.key !== 'Enter') return; if (e.target.id === 'sk-q') B.querySelector('[data-sk-chercher]').click(); if (e.target.id === 'sk-filtre' && !B.querySelector('[data-sk-voir]')) B.querySelector('[data-sk-gh]').click(); };
    B.onchange = async e => { e.stopPropagation(); const n = e.target.dataset.skActif; if (n) { await skPost('/api/skills', { action: 'basculer', nom: n }); dessinerSkills(); } };
    B.onclick = async e => {
      const b = e.target.closest('button,h4[data-sk-voir],h4[data-sk-ap],h4[data-sk-repo]'); if (!b) return; e.stopPropagation();
      const d = b.dataset;
      if (d.skOnglet) { skOnglet = d.skOnglet; dessinerSkills(); }
      else if (d.skVoir) { const s = l.find(x => x.nom === d.skVoir); if (s) skDetail(s, `<button class="sk-btn" data-sk-modif="${echJo(s.nom)}">Modifier</button>`); }
      else if (d.skModif) { const s = l.find(x => x.nom === d.skModif); skOnglet = 'nouveau'; await dessinerSkills(); if (s) { $('sk-nom').value = s.nom; $('sk-desc').value = s.description; $('sk-texte').value = s.texte; $('sk-texte').focus(); } }
      else if (d.skSuppr) { if (confirm(`Supprimer le skill « ${d.skSuppr} » ? (il va dans la corbeille des skills, récupérable)`)) { await skPost('/api/skills', { action: 'supprimer', nom: d.skSuppr }); dessinerSkills(); } }
      else if (d.skEnr) { const r = await skPost('/api/skills', { action: 'enregistrer', nom: $('sk-nom').value, description: $('sk-desc').value, texte: $('sk-texte').value }); if (r.erreur) $('sk-msg').textContent = r.erreur; else { skOnglet = 'mes'; dessinerSkills(); } }
      else if (d.skAp) ap(d.skAp);
      else if (d.skInstaller) { b.textContent = 'Installation…'; const [repo, chemin] = d.skInstaller.split('|'); const r = await skPost('/api/skills', { action: 'installer', repo, chemin }); b.textContent = r.erreur ? r.erreur : '✓ Installé'; if (!r.erreur && skDansRepo) skDansRepo = await skJ('/api/skills/explorer?repo=' + encodeURIComponent(skRepo)); }
      else if (d.skGroupe !== undefined) { const g = B._groupes[+d.skGroupe]; b.textContent = 'Installation…';
        for (const s of g.skills.filter(s => !s.installe)) await skPost('/api/skills', { action: 'installer', repo: s.repo, chemin: s.chemin });
        dessinerSkills(); }
      else if (d.skGh) { skOnglet = 'github'; skQ = skFiltre; skDansRepo = null; skRepos = [{ repo: 'Recherche…/…', etoiles: '', description: '' }]; dessinerSkills(); skRepos = await skJ('/api/skills/github?q=' + encodeURIComponent(skQ)) || { erreur: 'GitHub injoignable' }; dessinerSkills(); }
      else if (d.skChercher) { skQ = $('sk-q').value; skDansRepo = null; skRepos = [{ repo: 'Recherche…/…', etoiles: '', description: '' }]; dessinerSkills(); skRepos = await skJ('/api/skills/github?q=' + encodeURIComponent(skQ)) || { erreur: 'GitHub injoignable' }; dessinerSkills(); }
      else if (d.skRepo) { skRepo = d.skRepo; skDansRepo = await skJ('/api/skills/explorer?repo=' + encodeURIComponent(skRepo)) || { erreur: 'dépôt illisible' }; dessinerSkills(); }
      else if (d.skRetour) { skDansRepo = null; dessinerSkills(); }
    };
  }
  async function dessinerConnecteurs(maj) {
    const B = document.getElementById('rc-connecteurs'); if (!B) return;
    const tete = `<div class="sk-page"><div class="sk-hero"><i>⇄</i><div><h2>Connecteurs</h2><p>Les outils extérieurs que Claude peut utiliser (serveurs MCP). Ceux qui commencent par « claude.ai » viennent de ton compte claude.ai et se gèrent là-bas. En mode Économie, l'Assistant IA les coupe pour tes demandes.</p></div></div>`;
    if (!B.innerHTML || maj) B.innerHTML = SK_CSS + tete + '<div class="sk-vide">Vérification des connecteurs…</div></div>';
    const l = await skJ('/api/connecteurs' + (maj ? '?maj=1' : ''));
    B.innerHTML = SK_CSS + tete + (!Array.isArray(l) ? `<div class="sk-vide">${echJo((l && l.erreur) || 'liste indisponible')}</div>` : `<div class="sk-grille">${l.map(c => `<div class="cn-carte"><span class="cn-point${c.etat === 'connecté' ? ' ok' : c.etat === 'à autoriser' ? ' auth' : ''}" title="${echJo(c.detail || c.etat)}"></span>
      <div><b>${echJo(c.nom.replace(/^claude\.ai /, ''))}</b><small>${c.claudeai ? 'claude.ai · ' : ''}${echJo(c.etat)} · ${echJo(c.cible)}</small></div>${c.claudeai ? '' : `<button class="sk-btn" data-cn-retirer="${echJo(c.nom)}">Retirer</button>`}</div>`).join('')}</div>`) +
      `<div class="cn-form"><input id="cn-nom" placeholder="Nom (ex. sentry)"><input id="cn-url" placeholder="Adresse du serveur MCP (https://…)"><button class="sk-btn fort" data-cn-ajouter="1">Ajouter</button><button class="sk-btn" data-cn-maj="1">Revérifier</button></div><span id="cn-msg" style="font-size:12.5px;opacity:.8"></span></div>`;
    B.oninput = B.onkeydown = e => e.stopPropagation();
    B.onclick = async e => {
      const b = e.target.closest('button'); if (!b) return; e.stopPropagation();
      if (b.dataset.cnMaj) dessinerConnecteurs(true);
      else if (b.dataset.cnRetirer && confirm(`Retirer le connecteur « ${b.dataset.cnRetirer} » ?`)) { const r = await skPost('/api/connecteurs', { action: 'retirer', nom: b.dataset.cnRetirer }); if (r.erreur) $('cn-msg').textContent = r.erreur; else dessinerConnecteurs(true); }
      else if (b.dataset.cnAjouter) { const r = await skPost('/api/connecteurs', { action: 'ajouter', nom: $('cn-nom').value, url: $('cn-url').value }); if (r.erreur) $('cn-msg').textContent = r.erreur; else dessinerConnecteurs(true); }
    };
  }
  function dessinerReglagesClaude() {
    $('jo-compte').textContent = '';
    const R = window.clReglages;
    if (!R) { L.innerHTML = '<div class="jo-vide">Réglages indisponibles</div>'; return; }
    if (!document.getElementById('rc-css')) {
      const st = document.createElement('style'); st.id = 'rc-css';
      st.textContent = `.rc-choix{display:flex;flex-wrap:wrap;gap:6px;margin-top:4px}.rc-choix button{border:1px solid rgba(255,255,255,.14);background:rgba(255,255,255,.06);color:inherit;border-radius:10px;padding:6px 10px;font-size:12.5px;cursor:pointer;text-align:left}
        .rc-choix button.on{background:var(--accent,#0a84ff);border-color:transparent;color:#fff}.rc-choix button small{display:block;opacity:.7;font-size:11px}
        .rc-l{display:flex;align-items:center;gap:10px;padding:7px 0;border-top:1px solid rgba(255,255,255,.06)}.rc-l:first-of-type{border-top:0}.rc-l span{flex:1}.rc-l small{display:block;opacity:.65}
        .rc-outils{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:2px 14px}`;
      document.head.append(st);
    }
    const modele = $('cl-modele').value, mode = $('cl-mode').value, outils = R.outils();
    if (!document.getElementById('rg-css')) {
      const st = document.createElement('style'); st.id = 'rg-css';
      st.textContent = `.rg{display:flex;flex-direction:column;gap:14px;max-width:900px;margin:0 auto;padding:4px 2px 30px}
        .rg-hero{display:flex;gap:14px;align-items:center;padding:16px 20px;border-radius:18px;background:linear-gradient(135deg,rgba(217,119,87,.22),rgba(124,92,255,.16));border:1px solid rgba(255,255,255,.08)}
        .rg-hero i{flex:none;width:44px;height:44px;border-radius:14px;display:grid;place-items:center;background:linear-gradient(135deg,#d97757,#7c5cff);font-style:normal;font-size:21px;color:#fff}
        .rg-hero h2{margin:0;font-size:19px}.rg-hero p{margin:2px 0 0;opacity:.7;font-size:13px}
        .rg-carte{border-radius:16px;background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.08);overflow:hidden}
        .rg-carte>h3{margin:0;padding:12px 16px 4px;font-size:11.5px;letter-spacing:.06em;text-transform:uppercase;opacity:.55;font-weight:600}
        .rg-ligne{display:flex;flex-wrap:wrap;align-items:center;gap:10px 14px;padding:11px 16px;border-top:1px solid rgba(255,255,255,.06)}.rg-carte>h3+.rg-ligne{border-top:0}
        .rg-ligne>div{flex:1 1 260px;min-width:0}
        .rg .tk-comptes{display:flex;flex-wrap:wrap;gap:6px;flex:0 1 auto!important}.rg .tk-comptes button{border:1px solid rgba(255,255,255,.14);background:rgba(255,255,255,.07);color:inherit;border-radius:20px;padding:6px 13px;font:inherit;font-size:12.5px;cursor:pointer}
        .rg .tk-comptes button.on{background:rgba(48,209,88,.16);border-color:rgba(48,209,88,.5);color:#30d158}.rg .tk-comptes button.on:before{content:"● ";font-size:10px}.rg-ligne b{display:block;font-size:13.5px;font-weight:500}.rg-ligne small{display:block;opacity:.6;font-size:12px;line-height:1.4;margin-top:1px}
        .rg-sel{position:relative;flex:none;min-width:230px}.rg-sel select{appearance:none;-webkit-appearance:none;width:100%;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.14);color:inherit;border-radius:10px;padding:8px 34px 8px 12px;font:inherit;font-size:13px;cursor:pointer}
        .rg-sel select:hover{background:rgba(255,255,255,.12)}.rg-sel select option,.rg-sel select optgroup{background:#1c1c1e;color:#fff}
        .rg-sel:after{content:"";position:absolute;right:13px;top:50%;width:7px;height:7px;border-right:2px solid currentColor;border-bottom:2px solid currentColor;transform:translateY(-70%) rotate(45deg);opacity:.6;pointer-events:none}
        .rg-fiche{display:flex;gap:18px;flex-wrap:wrap;padding:0 16px 12px;font-size:12px}.rg-fiche span{opacity:.75}.rg-fiche em{font-style:normal;color:#d97757;letter-spacing:1px}
        .rg-inter{position:relative;width:42px;height:24px;flex:none}.rg-inter input{opacity:0;width:0;height:0;position:absolute}
        .rg-inter i{position:absolute;inset:0;border-radius:12px;background:rgba(255,255,255,.18);transition:.2s;cursor:pointer}
        .rg-inter i:before{content:"";position:absolute;width:20px;height:20px;left:2px;top:2px;border-radius:50%;background:#fff;transition:.2s;box-shadow:0 1px 3px rgba(0,0,0,.3)}
        .rg-inter input:checked+i{background:#30d158}.rg-inter input:checked+i:before{transform:translateX(18px)}
        .rg-seg{display:inline-flex;flex-wrap:wrap;max-width:100%;padding:3px;border-radius:11px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.08)}
        .rg-seg button{white-space:nowrap;border:0;background:none;color:inherit;opacity:.65;padding:5px 8px;border-radius:8px;font:inherit;font-size:12.5px;cursor:pointer}.rg-seg button.on{opacity:1;background:rgba(255,255,255,.15)}
        details.rg-carte>summary{list-style:none;cursor:pointer;display:flex;align-items:center;gap:10px;padding:13px 16px;font-size:13.5px;font-weight:500}
        details.rg-carte>summary::-webkit-details-marker{display:none}details.rg-carte>summary:after{content:"";margin-left:auto;width:7px;height:7px;border-right:2px solid currentColor;border-bottom:2px solid currentColor;transform:rotate(-45deg);opacity:.5;transition:.2s}
        details.rg-carte[open]>summary:after{transform:rotate(45deg)}details.rg-carte>summary small{opacity:.55;font-weight:400;font-size:12px}
        .rg-outils{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr))}.rg-outils .rg-ligne{border-top:1px solid rgba(255,255,255,.06)}
        .rg-btn{border:1px solid rgba(255,255,255,.14);background:rgba(255,255,255,.07);color:inherit;border-radius:10px;padding:7px 13px;font:inherit;font-size:12.5px;cursor:pointer;margin:10px 16px 14px}
        .rg-apropos{padding:0 16px 14px;font-size:12.5px}.rg-apropos>.tk-bt{display:none}.rg-apropos .tk-bloc{padding:10px 12px!important;margin:0 0 8px!important;border-radius:12px}
        .rg-apropos .tk-bt{font-size:13px!important;margin-bottom:4px!important}.rg-apropos p{font-size:12.5px!important;margin:3px 0!important;line-height:1.45}
        .rg-apropos .ap-et{padding:7px 10px}.rg-apropos .ap-et small{font-size:12px}.rg-apropos .ap-tuiles b{font-size:16px}.rg-apropos .ap-tuiles div{padding:8px 10px}`;
      document.head.append(st);
    }
    const etoiles = (n, max = 5) => '★'.repeat(n) + '☆'.repeat(max - n);
    const m0 = R.MODELES.find(m => m.v === modele) || R.MODELES[0];
    const e0 = R.EFFORTS.find(e => e.v === R.effort) || R.EFFORTS[0];
    const mo0 = R.MODES.find(m => m.v === mode) || R.MODES[0];
    const recents = R.MODELES.filter(m => !/^(Ancien|Vieil|Le plus ancien|Première|Ancienne)/.test(m.d)), anciens = R.MODELES.filter(m => !recents.includes(m));
    const opt = (m, sel) => `<option value="${echJo(m.v)}"${m.v === sel ? ' selected' : ''}>${echJo(m.n + (m.badge ? ' · ' + m.badge : ''))}</option>`;
    const inter = (cle, n, d, defautOn) => { const on = defautOn ? localStorage.getItem(cle) !== '0' : localStorage.getItem(cle) === '1';
      return `<label class="rg-ligne"><div><b>${n}</b><small>${d}</small></div><span class="rg-inter"><input type="checkbox" data-cle="${cle}"${on ? ' checked' : ''}><i></i></span></label>`; };
    L.innerHTML = `<div class="tk tk-compact"><div class="rg">
      <div class="rg-hero"><i>✦</i><div><h2>Réglages de Claude</h2><p>Le modèle, sa réflexion, ce qu'il peut faire seul et ce qu'il consomme.</p></div></div>
      <div class="rg-carte"><h3>Compte</h3><div class="rg-ligne"><div><b>Compte Claude</b><small>Celui qui travaille et dont le quota est utilisé.</small></div><div class="tk-comptes"></div></div></div>
      <div class="rg-carte"><h3>Intelligence</h3>
        <div class="rg-ligne"><div><b>Modèle</b><small>${echJo(m0.d)}</small></div><label class="rg-sel"><select data-sel="cl-modele">
          <optgroup label="Actuels">${recents.map(m => opt(m, modele)).join('')}</optgroup>${anciens.length ? `<optgroup label="Anciens">${anciens.map(m => opt(m, modele)).join('')}</optgroup>` : ''}</select></label></div>
        ${m0.p ? `<div class="rg-fiche"><span>Puissance <em>${etoiles(m0.p)}</em></span><span>Vitesse <em>${'⚡'.repeat(m0.x)}</em></span><span>Coût <em>${'$'.repeat(m0.c)}</em></span>${m0.prix ? `<span>${echJo(m0.prix)} par million de tokens (entrée / sortie)</span>` : ''}</div>` : ''}
        <div class="rg-ligne"><div><b>Réflexion</b><small>${echJo(e0.d)}</small></div><div class="rg-seg">${R.EFFORTS.map(e => `<button data-effort="${echJo(e.v)}" class="${e.v === R.effort ? 'on' : ''}" title="${echJo(e.d)}">${echJo(e.n)}</button>`).join('')}</div></div>
        <div class="rg-ligne"><div><b>Ce que Claude peut faire sans demander</b><small>${echJo(mo0.d)}</small></div><label class="rg-sel"><select data-sel="cl-mode">${R.MODES.map(m => `<option value="${echJo(m.v)}"${m.v === mode ? ' selected' : ''}>${echJo(m.n)}</option>`).join('')}</select></label></div>
      </div>
      <div class="rg-carte"><h3>Économies de tokens</h3>
        ${inter('cl-unique', 'Une demande à la fois', 'Claude repart de zéro à chaque demande (il retrouve tout dans le journal). Le moins de tokens.', true)}
        ${inter('cl-eco', 'Mode Économie', 'Outils choisis seulement, connecteurs et mémoire auto coupés.', true)}
        ${inter('cl-auto-compact', 'Compacter tout seul', 'Résume la conversation quand elle devient trop longue.', true)}
        ${inter('cl-competences', 'Compétences (PDF, Word, PowerPoint…)', 'Ajoute ~6 700 tokens à chaque message.', false)}
        ${inter('cl-bavard', 'Claude explique ce qu\'il fait', 'Sinon c\'est l\'app qui raconte (gratuit) dans En direct.', false)}</div>
      <details class="rg-carte"${window.rgOutilsOuvert ? ' open' : ''} data-rg="outils"><summary>Outils de Claude <small>${outils.length} activés · chaque outil ajoute sa notice à chaque message</small></summary>
        <div class="rg-outils">${R.OUTILS.map(([k, n, d]) => `<label class="rg-ligne"><div><b>${echJo(n)}</b><small>${echJo(d)}</small></div><span class="rg-inter"><input type="checkbox" data-outil="${k}"${outils.includes(k) ? ' checked' : ''}><i></i></span></label>`).join('')}</div>
        <button class="rg-btn" data-defaut="1">Remettre les outils par défaut</button></details>
      <details class="rg-carte"><summary>Comment ça marche <small>le but de l'app et ses économies</small></summary><div class="rg-apropos">${dessinerApropos()}</div></details>
    </div></div>`;
    const Z = L.querySelector('.tk-compact');
    Z.querySelector('[data-rg="outils"]').ontoggle = e => { window.rgOutilsOuvert = e.target.open; };
    Z.onclick = e => {
      const b = e.target.closest('button'); if (!b) return;
      if (b.dataset.effort !== undefined) R.effort = b.dataset.effort;
      else if (b.dataset.defaut) localStorage.setItem('cl-outils', JSON.stringify(R.OUTILS_DEFAUT));
      else return;
      dessinerReglagesClaude();
    };
    Z.onchange = e => {
      const c = e.target;
      if (c.dataset.sel) { R.choisir(c.dataset.sel, c.value); return dessinerReglagesClaude(); }
      if (c.dataset.cle) localStorage.setItem(c.dataset.cle, c.checked ? '1' : '0');
      if (c.dataset.outil) { localStorage.setItem('cl-outils', JSON.stringify([...L.querySelectorAll('[data-outil]')].filter(x => x.checked).map(x => x.dataset.outil))); dessinerReglagesClaude(); }
    };
    majComptes();
  }

  // Onglet « Comment ça marche » : le but de l'app, son fonctionnement, ses économies de tokens
  function dessinerApropos() {
    const etape = (n, t, d) => `<div class="ap-et"><b>${n}</b><div><strong>${t}</strong><small>${d}</small></div></div>`;
    const bloc = (t, ps) => `<div class="tk-bloc tk-aide"><div class="tk-bt">${t}</div>${ps.map(p => `<p>${p}</p>`).join('')}</div>`;
    const apTuile = (n, d, actif, reglage) => `<div class="${actif ? '' : 'ap-coupe'}"><b>${n}</b><span>${d}</span><em>${actif ? '✓ actif' : '✕ coupé'} · selon tes réglages : ${reglage}</em></div>`;
    if (!document.getElementById('ap-css2')) {
      const st = document.createElement('style'); st.id = 'ap-css2';
      st.textContent = `.ap-tuiles em{display:block;font-style:normal;font-size:11px;margin-top:4px;color:#3ecf74}.ap-tuiles .ap-coupe b{color:#8e8e93}.ap-tuiles .ap-coupe em{color:#ff9f0a}.ap-note{font-size:12.5px;opacity:.85}`;
      document.head.append(st);
    }
    if (!document.getElementById('ap-css')) {
      const st = document.createElement('style'); st.id = 'ap-css';
      st.textContent = `.ap-flux{display:flex;flex-direction:column;gap:8px;margin-top:6px}.ap-et{display:flex;gap:12px;align-items:flex-start;background:rgba(255,255,255,.05);border-radius:10px;padding:10px 12px}
        .ap-et>b{flex:none;width:26px;height:26px;border-radius:50%;background:#d97757;color:#fff;display:grid;place-items:center;font-size:13px}.ap-et strong{display:block;margin-bottom:2px}.ap-et small{opacity:.75;line-height:1.45}
        .ap-tuiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px;margin-top:6px}.ap-tuiles div{background:rgba(255,255,255,.05);border-radius:10px;padding:10px 12px}.ap-tuiles b{display:block;font-size:20px;color:#3ecf74}.ap-tuiles span{font-size:12px;opacity:.75}`;
      document.head.append(st);
    }
    return `<div class="tk-bt">Comment ça marche</div>
      ${bloc('Le but de l\'app', ['<b>Assistant IA</b> garde la mémoire de tout ce que Claude fait sur tes projets (l\'écran d\'accueil, les apps…), et te le montre clairement.',
        'Tu vois ce qui a été réalisé, les bugs et leur solution, ce que Claude fait <b>en ce moment</b>, et combien ça coûte en tokens.',
        'Elle sert aussi à Claude : au lieu de relire de longues conversations, il retrouve l\'essentiel dans le journal. Il travaille plus vite et consomme moins.'])}
      <div class="tk-bloc"><div class="tk-bt">Comment elle fonctionne</div><div class="ap-flux">
        ${etape(1, 'Tu écris ta demande', 'Dans la fenêtre Claude ou dans l\'onglet En direct. La conversation est « connectée » à l\'Assistant IA.')}
        ${etape(2, 'L\'app prépare un mémo', 'Sans IA (gratuit) : le but du projet, les dernières demandes et les fiches du journal qui parlent du même sujet sont mis en tête du message.')}
        ${etape(3, 'Claude travaille', 'Il lit, modifie et vérifie les fichiers. Chaque action arrive en direct au serveur de l\'accueil.')}
        ${etape(4, 'L\'app raconte et contrôle', 'L\'onglet En direct traduit chaque action en phrase, repère les problèmes et leurs solutions, et vérifie tout seul la syntaxe de chaque fichier modifié.')}
        ${etape(5, 'Tout est noté', 'Une fiche est écrite dans le journal (réalisation ou bug, avec les fichiers et les lignes de code). Elle est rangée dans son projet.')}
      </div></div>
      ${bloc('Les onglets', ['<b>Tous les projets</b> : les fiches de chaque projet (réalisations, bugs, images), avec recherche.',
        '<b>Tokens consommés</b> : ce que coûte chaque jour, chaque modèle, chaque conversation, et le quota 5 h / semaine.',
        '<b>En direct</b> : ce que Claude fait maintenant, puis le résultat (ce qu\'il dit avoir fait, et ce que l\'app a constaté elle-même).',
        '<b>Optimisations</b> : la liste détaillée de toutes les économies de tokens.'])}
      <div class="tk-bloc"><div class="tk-bt">Comment elle économise des tokens</div>
        <p class="ap-note">Ces économies dépendent des <b>réglages de Claude</b> (onglet Réglages de Claude) : chaque case dit si elle est active avec tes réglages actuels.</p>
        <div class="ap-tuiles">${apTuile('÷ 3', 'consignes relues dans le cache (4 538 → 1 441 tokens recalculés)', true, 'toujours, dans les conversations connectées')}
          ${apTuile('− 10 000', 'tokens par étape sans les connecteurs inutiles (18 605 → 8 126)', localStorage.getItem('cl-eco') !== '0', 'Mode Économie')}
          ${apTuile('− 6 700', 'tokens avec 5 outils au lieu d\'une vingtaine', (window.clReglages ? clReglages.outils().length : 5) <= 6, (window.clReglages ? clReglages.outils().length : 5) + ' outils activés')}
          ${apTuile('≈ 50 k', 'la conversation est compactée toute seule au-delà', localStorage.getItem('cl-auto-compact') !== '0', 'Compacter tout seul')}
          ${apTuile('1 demande', 'Claude repart de zéro à chaque demande, sans relire l\'historique', localStorage.getItem('cl-unique') !== '0', 'Une demande à la fois')}
          ${apTuile('Effort', 'moins de réflexion cachée (elle pesait ~22 % du quota)', ['low', 'medium'].includes(window.clReglages ? clReglages.effort : ''), 'effort ' + ({ low: 'faible', medium: 'moyen', high: 'élevé', xhigh: 'très élevé', max: 'max' }[window.clReglages && clReglages.effort] || 'auto'))}</div>
        <p><b>Une demande à la fois</b> : Claude repart d'une conversation neuve à chaque demande. Il ne relit pas tout l'historique, seulement le mémo et le journal.</p>
        <p><b>Le journal remplace la mémoire</b> : <code>journal.py cherche</code> retrouve en une commande ce qui a déjà été fait, au lieu de fouiller le code.</p>
        <p><b>L'app parle à la place de Claude</b> : les explications d'En direct sont faites par l'app, sans IA. Claude n'écrit presque rien entre ses actions (un token écrit coûte 5 fois plus qu'un token lu).</p>
        <p><b>Vérification automatique</b> : la syntaxe est contrôlée après chaque modification, Claude n'a pas besoin de lancer des tests.</p>
        <p><b>Le moins de lecture possible</b> : sorties de commandes plafonnées, lecture des seules lignes utiles, réponse finale courte.</p></div>
    `;
  }
  const OPTIM = [
    ['Messages envoyés à Claude (guide.py)', ['Écrits pour une IA, pas pour un humain : style télégraphique, sans politesse ni phrases inutiles.',
      '<b>Mémo du projet</b> en tête du message (&lt;guide&gt;) et pas dans les consignes système : les consignes restent identiques et sont relues dans le cache (4 538 → 1 441 tokens recalculés).',
      '<b>Mode une demande à la fois</b> : pas d\'historique, seulement les dernières demandes du projet en résumé court.',
      '<b>Fiches proches du journal</b> et <b>lignes de code déjà localisées</b> : Claude va droit au bon endroit sans chercher.',
      '<b>SILENCE</b> : aucun texte entre les actions, réponse finale en tableau (les tokens écrits coûtent 5× plus).',
      '<b>CODE MIN</b> : réutiliser l\'existant, la plus petite modification.',
      '<b>ÉCO</b> : regrouper les commandes, lire seulement les lignes utiles, ne pas relancer de tests (syntaxe vérifiée automatiquement).',
      '<b>Questions</b> : consigne courte « répondre, ne rien modifier ».']],
    ['Mode Économie (serveur.py options_claude)', ['5 outils au lieu d\'une vingtaine (Bash, Read, Edit, Write, WebSearch) : ~6 700 tokens de moins par message.',
      'Compétences (slash-commands) coupées : ~6 700 tokens de moins.',
      'Connecteurs claude.ai coupés (--strict-mcp-config) : 18 605 → 8 126 tokens par étape.',
      'Sorties plafonnées : commandes et MCP 4 000, lecture de fichier 6 000 tokens.',
      'Mémoire auto coupée (~1 100 tokens), remplacée par le journal.',
      'Consignes git coupées (-519 tokens par étape) et rappel « pas de nouvelles » coupé (évite les messages d\'avancement).',
      'Cache de 5 min en mode une demande à la fois : écriture ×1,25 au lieu de ×2.']],
    ['Compactage', ['Compactage automatique vers ~50 k tokens, même au milieu d\'une demande : le cache relu à chaque étape reste petit.',
      'Compactage avec le même modèle et les mêmes réglages que la conversation : il relit le cache au lieu de tout repayer.']],
    ['Journal et fichiers', ['journal.py : recherche rapide (index en cache, mots vides ignorés, synonymes) pour remplacer la relecture des anciennes conversations.',
      'Sauvegardes hors de ~/accueil : les recherches (grep) restent courtes.',
      'Gros JSON écrits sur plusieurs lignes : lisibles par morceaux.']],
    ['Suivi', ['Vue <b>Tokens consommés</b> : poids réel des tokens, par modèle, projet, conversation.',
      'Vue <b>En direct</b> : l\'app raconte elle-même chaque action, Claude n\'a pas à l\'écrire.',
      'Jauges de quota 5 h / semaine avec pourcentage précis par conversation.']]];
  async function dessinerTokens() {
    $('jo-compte').textContent = '';
    if (!L.querySelector('.tk')) L.innerHTML = '<div class="jo-vide">Je compte les tokens…</div>';
    const [r, q] = await Promise.all([fetch('/api/tokens').then(x => x.json()).catch(() => null), fetch('/api/claude/quota').then(x => x.json()).catch(() => null)]);
    if (projetOuvert !== '__tokens' || enRecherche()) return;
    if (!r || r.erreur) { L.innerHTML = `<div class="jo-vide">Comptage impossible${r?.erreur ? ' : ' + echJo(r.erreur) : ''}</div>`; return; }
    const carte = (titre, t, note) => `<div class="tk-carte"><div class="tk-ct">${titre}</div><div class="tk-gros">${tkN(t.poids)}</div><div class="tk-pt">poids · ${tkN(t.entree + t.ecriture + t.lecture + t.sortie)} tokens bruts</div><div class="tk-pt">${t.appels} étape${t.appels > 1 ? 's' : ''}${note || ''}</div></div>`;
    const qb = (nom, x) => x ? `<div class="tk-ligne tk-q"><span>${nom}</span><div class="tk-jauge"><b style="width:${x.pourcent}%;background:${x.pourcent >= 80 ? '#ff6482' : x.pourcent >= 50 ? '#ff9f0a' : '#3ecf74'}"></b></div><i>${x.pourcent} %</i></div>` : '';
    const i0 = r.jours.findIndex(j => j.appels), jours = r.jours.slice(Math.max(0, Math.min(r.jours.length - 7, i0 - 1, r.jours.length - 1)), r.jours.length).slice(-21), actifs = r.jours.filter(j => j.appels), dern = actifs.at(-1), prem = actifs.find(j => j.appels >= 20) || actifs[0];
    const gain = prem && dern && prem !== dern && prem.par_appel ? Math.round((1 - dern.par_appel / prem.par_appel) * 100) : null;
    const h = r.heures, hMax = h.reduce((a, x) => x.poids > a.poids ? x : a, h[0]);
    const pc = (x, n) => x ? `<b style="color:${x.pourcent >= 80 ? '#ff6482' : x.pourcent >= 50 ? '#ff9f0a' : '#3ecf74'}">${x.pourcent} %</b> ${n}` : '';
    const phrase = `Aujourd'hui, Claude a fait <b>${r.aujourdhui.appels} étape${r.aujourdhui.appels > 1 ? 's' : ''}</b> (${tkN(r.aujourdhui.poids)} tokens).` +
      (q && (q.cinq_heures || q.semaine) ? ` Quota utilisé : ${[pc(q.cinq_heures, 'des 5 heures'), pc(q.semaine, 'de la semaine')].filter(Boolean).join(' et ')}.` : '') +
      (gain > 0 ? ` Chaque étape coûte <b class="dx-vert">${gain} % de moins</b> qu'au ${tkJour(prem.jour).replace(/\.$/, '')}.` : '');
    const carteC = (titre, t) => `<div class="tk-carte"><div class="tk-ct">${titre}</div><div class="tk-gros">${tkN(t.poids)}</div><div class="tk-pt">${t.appels} étape${t.appels > 1 ? 's' : ''}</div></div>`;
    if (!document.getElementById('tk-css')) {
      const st = document.createElement('style'); st.id = 'tk-css';
      st.textContent = `.tk-compact{gap:10px}.tk-compact .tk-bloc{padding:12px 14px}.tk-resume{font-size:14px;line-height:1.5;padding:10px 14px;background:rgba(255,255,255,.05);border-radius:12px}
        .tk-trois{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:10px}.tk-trois .tk-anneau svg{max-width:120px}
        .tk-plus>summary{cursor:pointer;padding:8px 2px;opacity:.8}.tk-plus>div{display:flex;flex-direction:column;gap:10px}
        .tk-comptes{display:flex;flex-wrap:wrap;gap:6px;align-items:center;font-size:12px}.tk-comptes:empty{display:none}
        .tk-comptes button{border:1px solid rgba(255,255,255,.14);background:rgba(255,255,255,.06);color:inherit;border-radius:14px;padding:4px 10px;font-size:12px;cursor:pointer}
        .tk-comptes button.on{background:var(--accent,#0a84ff);border-color:transparent;color:#fff}`;
      document.head.append(st);
    }
    L.innerHTML = `<div class="tk tk-compact">
      <div class="tk-comptes"></div>
      <div class="tk-resume">${phrase}</div>${(() => {
        const REF = 32578, ref = '5 déc. sur le Lenovo, sans optimisation';
        const pa = t => t && t.appels ? Math.round(t.poids / t.appels) : 0;
        const eco = t => pa(t) ? Math.round((1 - pa(t) / REF) * 100) : null;
        const tuile = (n, t) => { const e = eco(t); return `<div class="tk-carte"><div class="tk-ct">${n}</div><div class="tk-gros" style="color:${e > 0 ? '#30d158' : '#ff9f0a'}">${e === null ? '–' : (e > 0 ? '−' : '+') + Math.abs(e) + ' %'}</div><div class="tk-pt">${pa(t) ? tkN(pa(t)) + ' par étape' : 'pas d\'étape'}</div></div>`; };
        return `<div class="tk-bloc"><div class="tk-bt">Tokens économisés <small>par rapport au ${ref} : ${tkN(REF)} par étape</small></div>
          <div class="tk-cartes">${tuile("Aujourd'hui", r.aujourdhui)}${tuile('7 derniers jours', r.semaine)}<div class="tk-carte"><div class="tk-ct">Sans optimisation</div><div class="tk-gros">${tkN(REF)}</div><div class="tk-pt">par étape, le ${ref}</div></div></div></div>`; })()}
      <div class="tk-cartes">${carteC("Aujourd'hui", r.aujourdhui)}${carteC('7 derniers jours', r.semaine)}${carteC('Depuis le début', r.total)}
        <div class="tk-carte"><div class="tk-ct">Quota Claude</div>${q && (q.cinq_heures || q.semaine) ? qb('5 heures', q.cinq_heures) + qb('Semaine', q.semaine) : '<div class="tk-pt">Pas encore connu</div>'}</div></div>
      <div class="tk-bloc"><div class="tk-bt">Par jour</div>${tkBarres(jours, (t, court) => court ? tkJour(t.jour).replace('.', '') : tkJour(t.jour))}
        <div class="tk-leg">${TK_TYPES.map(([, n, c, p]) => `<span><b style="background:${c}"></b>${n} <small>×${String(p).replace('.', ',')}</small></span>`).join('')}</div></div>
      <div class="tk-trois">
        <div class="tk-bloc"><div class="tk-bt">Où partent les tokens</div>${tkAnneau(r.total)}</div>
        <div class="tk-bloc"><div class="tk-bt">Par modèle</div>${tkListe(r.modeles)}</div>
        <div class="tk-bloc"><div class="tk-bt">Par projet</div>${tkListe(r.projets)}</div>
      </div>
      <details class="tk-plus" data-k="tk-plus"${dessinerTokens.plus ? ' open' : ''}><summary>Plus de détails (heures, conversations, comment lire)</summary><div>
        <div class="tk-bloc"><div class="tk-bt">Aujourd'hui, heure par heure</div>${tkBarres(h.slice(Math.max(0, h.findIndex(x => x.appels) - 1), Math.max(...h.map((x, i) => x.appels ? i + 2 : 0)) || 24), (t, court) => court ? t.heure + 'h' : t.heure + ' h', 320, 190)}</div>
        <div class="tk-bloc"><div class="tk-bt">Tokens relus à chaque étape</div><div class="tk-bx">Un point = une conversation (<b style="color:#d97757">Opus</b>, <b style="color:#0a84ff">Sonnet</b>, <b style="color:#3ecf74">Haiku</b>). Si la courbe descend, les économies marchent.</div>${tkCourbe(r.conversations)}</div>
        ${tkHistorique(r)}
        <div class="tk-bloc tk-aide"><div class="tk-bt">Comment lire</div>
          <p><b>Étape</b> : un aller-retour avec Claude. Une demande en fait souvent plusieurs.</p>
          <p><b>Tokens (poids)</b> : le total pondéré par les prix d'Anthropic, donc ce qui fait vraiment monter le quota. Relire le cache compte pour 10 %, une réponse écrite pour 500 %.</p></div>
      </div></details>
      <div class="jo-entete">${ETOILE}Calculé à partir des ${r.fichiers} transcriptions · ${new Date(r.maj * 1000).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })}<button class="tk-maj" data-tk="maj">Actualiser</button></div>
    </div>`;
    L.querySelector('.tk-plus').ontoggle = e => { dessinerTokens.plus = e.target.open; };
    majComptes();
  }
  // Comptes Claude : on passe de l'un à l'autre sans se reconnecter
  async function majComptes(z = L.querySelector('.tk-comptes'), par) {
    if (!z) return;
    const r = await api('/api/comptes'); if (!r || !z.isConnected) return;
    if (z.id === 'jo-menu-comptes') return menuComptes(z, r.comptes, par);
    z.innerHTML = (z.closest('.rg') ? '' : 'Compte Claude :') + r.comptes.map(c => `<button data-cpt="${echJo(c.id)}" class="${c.actif ? 'on' : ''}" title="${echJo(c.email)}">${echJo(c.nom || c.email)}</button>`).join('') + '<button data-cpt="+">+ Ajouter un compte</button>';
    z.onclick = async e => {
      const b = e.target.closest('[data-cpt]'); if (!b || b.classList.contains('on')) return;
      const x = await api(b.dataset.cpt === '+' ? '/api/comptes/ajouter' : '/api/comptes/basculer?v=' + encodeURIComponent(b.dataset.cpt), true);
      if (x && x.erreur) return alert(x.erreur);
      if (b.dataset.cpt === '+') return alert('Une fenêtre Terminal s\'ouvre : tape /login et connecte-toi. Le compte apparaîtra ici ensuite.');
      projetOuvert === '__claude' ? dessinerReglagesClaude() : dessinerTokens();
    };
  }
  function menuComptes(z, comptes, par) {
    const infos = {}, jour = d => new Date(d).toLocaleDateString('fr-FR', { weekday: 'short' }), date = d => d ? new Date(d).toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' }) : '—';
    const ligne = (a, b) => `<div class="jc-l"><span>${a}</span><b>${echJo(b ?? '—')}</b></div>`;
    const barre = (t, w) => w ? `<div class="jc-l"><span>${t}</span><b>${Math.round(w.utilization)} % · réinit. ${jour(w.resets_at)} ${new Date(w.resets_at).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })}</b></div><div class="jc-barre"><i style="width:${Math.min(100, w.utilization)}%"></i></div>` : '';
    const liste = () => {
      z.classList.remove('jc-grand');
      z.innerHTML = comptes.map(c => `<div class="jc-bloc"><small>${echJo(c.email)}${c.actif ? ' · actuel' : ''}</small>
        <button data-par="${echJo(c.id)}">Paramètres</button><button data-par="${echJo(c.id)}" data-o="u">Utilisation <em data-u="${echJo(c.id)}">…</em></button>
        ${c.actif ? '' : `<button data-cpt="${echJo(c.id)}">Utiliser ce compte</button>`}</div>`).join('') + '<button data-cpt="+">+ Ajouter un compte</button>';
      comptes.forEach(async c => {
        const i = infos[c.id] = infos[c.id] || await api('/api/comptes/infos?v=' + encodeURIComponent(c.id));
        const e = z.querySelector(`[data-u="${CSS.escape(c.id)}"]`), w = i && i.usage && i.usage.seven_day;
        if (e) e.textContent = w ? `${Math.round(w.utilization)} % · réinit. ${jour(w.resets_at)}` : 'indisponible';
      });
    };
    const reglages = async (id, o) => {
      const c = comptes.find(x => x.id === id), i = infos[id] = infos[id] || await api('/api/comptes/infos?v=' + encodeURIComponent(id));
      const p = (i && i.profile) || {}, a = p.account || {}, g = p.organization || {}, u = (i && i.usage) || {};
      const pages = {
        c: `<h4>Profil</h4><div class="jc-l"><span>Photo de profil</span><i class="jc-av">${echJo((a.display_name || c.email || '?')[0].toUpperCase())}</i></div>${ligne('Nom complet', a.full_name)}${ligne('Comment Claude vous appelle', a.display_name)}${ligne('E-mail', a.email || c.email)}${ligne('ID de l\'organisation', g.uuid)}${ligne('Organisation', g.name)}${ligne('Compte créé le', date(a.created_at))}`,
        f: `<h4>Facturation</h4>${ligne('Forfait', a.has_claude_max ? 'Max' : a.has_claude_pro ? 'Pro' : g.organization_type)}${ligne('Abonnement', g.subscription_status === 'active' ? 'Actif' : g.subscription_status)}${ligne('Paiement', g.billing_type === 'stripe_subscription' ? 'Abonnement par carte' : g.billing_type)}${ligne('Abonné depuis le', date(g.subscription_created_at))}${ligne('Utilisation en plus', g.has_extra_usage_enabled ? 'Activée' : 'Désactivée')}`,
        u: `<h4>Limites d'utilisation</h4>${barre('Session actuelle (5 h)', u.five_hour)}${barre('Semaine (tous modèles)', u.seven_day)}${barre('Semaine (Opus)', u.seven_day_opus)}${barre('Semaine (Sonnet)', u.seven_day_sonnet)}${u.five_hour ? '' : '<p>Indisponible pour ce compte (reconnecte-le pour actualiser).</p>'}`
      };
      z.classList.add('jc-grand');
      z.innerHTML = `<div class="jc-tete"><button data-retour>‹ Comptes</button><b>Paramètres · ${echJo(c.email)}</b><button data-fermer>✕</button></div>
        <div class="jc-corps"><nav>${[['c', 'Compte'], ['f', 'Facturation'], ['u', 'Utilisation']].map(([k, t]) => `<button data-par="${echJo(id)}" data-o="${k}" class="${k === o ? 'on' : ''}">${t}</button>`).join('')}</nav><div>${pages[o]}</div></div>`;
    };
    z.onclick = async e => {
      e.stopPropagation();
      const b = e.target.closest('button'); if (!b) return;
      if (b.dataset.par) return reglages(b.dataset.par, b.dataset.o || 'c');
      if ('retour' in b.dataset) return liste();
      if ('fermer' in b.dataset) return z.hidden = true;
      if (!b.dataset.cpt) return;
      const x = await api(b.dataset.cpt === '+' ? '/api/comptes/ajouter' : '/api/comptes/basculer?v=' + encodeURIComponent(b.dataset.cpt), true);
      if (x && x.erreur) return alert(x.erreur);
      if (b.dataset.cpt === '+') return alert('Une fenêtre Terminal s\'ouvre : tape /login et connecte-toi. Le compte apparaîtra ici ensuite.');
      z.hidden = true;
    };
    par ? reglages((comptes.find(c => c.actif) || comptes[0]).id, 'c') : liste();
  }
  L.addEventListener('click', e => { if (e.target.closest('[data-tk="maj"]')) { fetch('/api/tokens?maj=1').then(() => dessinerTokens()); } });
  async function projets() {
    if (quiz) { cote(); return dessinerQuiz(); }
    const frais = fetch('/api/projets').then(x => x.text()).catch(() => null);
    if (!projets.brut) projets.brut = await frais;
    else frais.then(t => { if (t && t !== projets.brut) { projets.brut = t; projets(); } });
    liste = projets.brut ? JSON.parse(projets.brut) : null;
    if (!liste) { L.innerHTML = '<div class="jo-vide">Projets indisponibles</div>'; return; }
    cote();
    for (const x of liste) { (x.fiches || []).forEach(f => fichesParId.set(f.id, f)); x.conv.forEach(c => (c.fiches || []).forEach(f => fichesParId.has(f.id) || fichesParId.set(f.id, f))); }
    if (enRecherche()) return;
    if (projetOuvert === '__accueil') { $('jo-compte').textContent = ''; return window.accueilDessiner && accueilDessiner(L, liste); }
    if (projetOuvert === '__tokens') return dessinerTokens();
    if (projetOuvert === '__direct') { $('jo-compte').textContent = ''; return window.directDessiner && directDessiner(L); }
    if (projetOuvert === '__claude') return dessinerReglagesClaude();
    if (projetOuvert === '__equipe') { $('jo-compte').textContent = ''; return window.equipeDessiner && equipeDessiner(L); }
    if (projetOuvert === '__tel') return dessinerTel(!!L.querySelector('.tel'));
    if (projetOuvert === '__skills') { $('jo-compte').textContent = ''; L.innerHTML = '<div class="tk"><div id="rc-skills"></div><div id="rc-connecteurs" style="margin-top:22px"></div></div>'; dessinerSkills(); dessinerConnecteurs(); return; }
    if (projetOuvert === '__optim') { $('jo-compte').textContent = ''; L.innerHTML = OP_CSS + `<div class="tk op"><div class="op-hero"><i>⚡</i><div><h2>Optimisations</h2><p>Tout ce que l'app fait pour que Claude consomme moins de tokens.</p></div></div><div class="tk-bloc tk-aide op-note"><p>Les chiffres d'économie ci-dessous dépendent des <b>réglages de Claude</b> (Mode Économie, outils, une demande à la fois, compactage, effort) : avec d'autres réglages, l'économie change ou disparaît. Voir l'onglet Réglages de Claude.</p></div>${OPTIM.map(([t, ps]) => `<div class="tk-bloc tk-aide"><div class="tk-bt">${t}</div>${ps.map(p => `<p>${p}</p>`).join('')}</div>`).join('')}</div>`; return; }
    const p0 = liste.find(x => x.id === projetOuvert);
    if (!p0) {
      $('jo-compte').textContent = '';
      L.innerHTML = `<div class="jo-entete">${ETOILE}${liste.length} projet${liste.length > 1 ? 's' : ''} · touche un projet pour voir sa carte, ou demande quelque chose au journal</div>
        <div class="pj-cartes"><div class="pj-carte nouveau" data-pj="nouveau">＋ Nouveau projet<small>quelques questions, et Claude sait quoi faire</small></div>${liste.map(carteProjet).join('')}</div>`;
      return;
    }
    const p = pCourant = vueDe(p0);
    // Claude travaille sur ce projet : la carte se redessine toute seule toutes les 4 s (la demande se range en direct)
    clearTimeout(projets.suivi);
    if (p0.conv.some(c => c.en_cours) || (p0.fiches || []).some(f => f.type === 'encours'))
      projets.suivi = setTimeout(function suivre() { if (projetOuvert === p0.id && !quiz && !enRecherche()) fetch('/api/projets').then(x => x.text()).then(t => t === projets.brut ? projets.suivi = setTimeout(suivre, 4000) : (projets.brut = t, projets())).catch(() => {}); }, 4000);
    $('jo-compte').textContent = '';
    const actif = (localStorage.getItem('cl-projet') || 'accueil') === p0.id;
    L.innerHTML = `<div class="pj-actions"><span class="pj-seg"><button data-pj="v-sommaire" class="${vue === 'sommaire' ? 'on' : ''}">Sommaire</button><button data-pj="v-carte" class="${vue === 'carte' ? 'on' : ''}">Carte</button><button data-pj="v-galerie" class="${vue === 'galerie' ? 'on' : ''}">Galerie</button></span>
      ${vue === 'sommaire' ? '<button data-pj="deplier">Tout déplier</button>' : ''}<span class="pj-espace"></span>
      <button class="fort" data-pj="claude">${actif ? '✓ Projet actif dans Claude Code' : 'Travailler dessus avec Claude'}</button>
      ${sousOuvert ? '' : `<button data-pj="partage" class="${p0.partage === false ? '' : 'on'}" title="Envoyer les fiches de ce projet à l'autre PC (via le Pi 5)">Partagé avec l'autre PC : ${p0.partage === false ? 'non' : 'oui'}</button>`}
      ${sousOuvert ? '' : `<button data-pj="ssh" class="${p0.ssh === false ? '' : 'on'}" title="Autoriser Claude à se connecter en SSH pour ce projet">SSH : ${p0.ssh === false ? 'coupé' : 'activé'}</button>`}
      <button data-pj="relier">Relier la conversation Claude ouverte</button>${p0.id !== 'accueil' && !sousOuvert ? '<button data-pj="suppr">Supprimer</button>' : ''}</div>
      ${entete(p)}${vue === 'carte' ? `<div class="ia-carte"><div class="ia-outils"><button data-zoom="fit" title="Voir toute la carte">Ajuster</button></div>${carteMentale(p)}</div>`
        : vue === 'galerie' ? `<div class="ga">${galerie(p)}</div>` : `${filtres(p)}<div class="sp-liste">${sommaire(p)}</div>`}`;
    const c = L.querySelector('.ia-plan');
    if (c) c.style.zoom = zoomCarte ?? ajuste();
  }
  // ---------- Carte du projet : le projet au centre, une branche par réalisation / conversation, ses soucis au bout ----------
  const nrm = t => String(t || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  const motsDe = f => new Set([...(f.mots || []).map(nrm), ...nrm(f.titre).split(/[^a-z0-9]+/).filter(m => m.length > 3)]);
  function branches(p) {
    if ((p.fiches || []).some(f => f.sous)) return enfants(arbreSous(p.fiches)).map((n, i) => {
      const tout = toutes(n), k = tout.filter(f => f.type !== 'image').sort(parDate), MAX = 6;
      const kids = k.length <= MAX ? k : devel.has(n.nom) ? [...k, { plus: -1 }] : [...k.slice(-MAX), { plus: k.length - MAX }];
      return { titre: n.nom, nom: n.nom, c: TEINTES[i % TEINTES.length], img: tout.length - k.length, nPb: k.filter(f => f.type === 'bug').length,
        sous: pl(k.filter(f => f.type === 'realisation').length, 'réalisation'), kids };
    });
    const br = [...p.conv].sort((a, b) => a.date - b.date).map(c => ({ titre: c.titre, sous: new Date(c.date * 1000).toLocaleString('fr-FR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }) + ' · conversation',
      kids: c.fiches || [] }));
    const libres = p.libres || [], reals = libres.filter(f => f.type === 'realisation');
    const parReal = new Map(reals.map(f => [f.id, { titre: f.titre, sous: '#' + f.id + ' · réalisation', id: f.id, kids: [] }]));
    const divers = { titre: 'Autres problèmes', sous: 'non rattachés', kids: [] }, images = { titre: 'Images', sous: 'données / créées', kids: [] };
    for (const b of libres.filter(f => f.type !== 'realisation')) {
      if (b.type === 'image') { images.kids.push(b); continue; }
      // le problème va sous la réalisation qui partage le plus de fichiers et de mots avec lui
      const mb = motsDe(b); let meilleur = null, score = 1;
      for (const r of reals) {
        const s = (r.fichiers || []).filter(x => (b.fichiers || []).includes(x)).length + [...motsDe(r)].filter(m => mb.has(m)).length * 1.5;
        if (s > score) { score = s; meilleur = r; }
      }
      (meilleur ? parReal.get(meilleur.id) : divers).kids.push(b);
    }
    return [...[...parReal.values()].reverse(), ...br, ...[divers, images].filter(x => x.kids.length)];
  }
  const ajuste = () => Math.min(1, (L.clientWidth - 40) / 1200);
  function carteMentale(p) {
    const br = branches(p), K = 30, X = { kg: 0, bg: 230, c: 490, bd: 760, kd: 1010 }, W = 190, B = 210, C = 220;
    const haut = b => Math.max(66, b.kids.length * K) + 16, cote = [[], []], h = [0, 0];
    for (const b of br) { const i = h[1] <= h[0] ? 1 : 0; cote[i].push(b); h[i] += haut(b); }   // équilibre gauche / droite
    const H = Math.max(h[0], h[1], 220) + 20, cy = H / 2, ech = t => echJo(t);
    const nb = b => b.nPb ?? b.kids.filter(k => k.type === 'bug').length;
    let svg = '', html = '';
    const courbe = (x1, y1, x2, y2, cl, coul) => { const m = (x1 + x2) / 2; svg += `<path class="${cl}"${coul ? ` style="stroke:${coul}"` : ''} d="M${x1} ${y1}C${m} ${y1} ${m} ${y2} ${x2} ${y2}"/>`; };
    cote.forEach((liste, droite) => {
      let y = (H - h[droite]) / 2;
      for (const b of liste) {
        const hb = haut(b), by = y + hb / 2, bx = droite ? X.bd : X.bg, kx = droite ? X.kd : X.kg, nPb = nb(b);
        courbe(droite ? X.c + C - 10 : X.c + 10, cy, droite ? bx : bx + B, by, 'ia-l1', b.c);
        html += `<div class="ia-n ia-b${nPb ? ' ia-err' : ''}${b.nom ? ' ia-pli' : ''}" style="left:${bx}px;top:${by - 28}px;width:${B}px${b.c ? `;--c:${b.c}` : ''}"${b.id ? ` data-fid="${b.id}"` : ''}${b.nom ? ` data-branche="${ech(b.nom)}"` : ''} title="${ech(b.titre)}">
          <em><i></i>${ech(b.sous.replace(/^#\d+ · /, ''))}${nPb ? ` · ${nPb} souci${nPb > 1 ? 's' : ''}` : ''}${b.img ? ` · ${b.img} image${b.img > 1 ? 's' : ''}` : ''}</em><b>${ech(b.titre)}</b></div>`;
        b.kids.forEach((k, j) => {
          const ky = by + (j - (b.kids.length - 1) / 2) * K;
          courbe(droite ? bx + B : bx, by, droite ? kx : kx + W, ky, k.type === 'bug' ? 'ia-l2 pb' : 'ia-l2', k.type !== 'bug' && b.c ? `color-mix(in srgb, ${b.c} 45%, transparent)` : '');
          if (k.plus) { html += `<div class="ia-n ia-k ia-plus" style="left:${kx}px;top:${ky - 12}px;width:${W}px" data-branche="${ech(b.nom)}">${k.plus > 0 ? `+ ${k.plus} autre${k.plus > 1 ? 's' : ''}` : '− replier'}</div>`; return; }
          const so = (k.sous || '').split('›').slice(1).map(x => x.trim()).pop();
          html += `<div class="ia-n ia-k ${k.type}" style="left:${kx}px;top:${ky - 12}px;width:${W}px" data-fid="${k.id}" title="${ech(k.titre)}">${k.type === 'bug' ? '◌ ' : k.type === 'image' ? '◐ ' : k.type === 'encours' ? '● ' : '✓ '}${so ? `<i class="ia-so">${ech(so)}</i>` : ''}${ech(k.titre)}</div>`;
        });
        y += hb;
      }
    });
    const tot = br.reduce((s, b) => s + nb(b), 0);
    html += `<div class="ia-n ia-c" style="left:${X.c}px;top:${cy - 70}px;width:${C}px"><em>✦ ${br.length} branche${br.length > 1 ? 's' : ''} · ${tot} souci${tot > 1 ? 's' : ''} réglé${tot > 1 ? 's' : ''}</em>
      <b>${ech(p.nom)}</b><span>${ech(p.objectif)}</span><small>touche une branche pour tout voir</small></div>`;
    const dessin = `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="${H}"><defs><linearGradient id="ia-trait" x1="0" x2="1">
      <stop offset="0" stop-color="#b58cff"/><stop offset=".5" stop-color="#e59a7c"/><stop offset="1" stop-color="#b58cff"/></linearGradient></defs>${svg}</svg>${html}`;
    const css = [...document.styleSheets].flatMap(s => { try { return [...s.cssRules]; } catch { return []; } }).map(r => r.cssText).filter(t => /ia-/.test(t) && !/ia-image|ia-img/.test(t)).join('');
    const image = `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="${H}"><foreignObject width="1200" height="${H}"><div xmlns="http://www.w3.org/1999/xhtml" class="ia-plan" style="height:${H}px;color:#ecebf5"><style>${css}*{animation:none!important;transition:none!important}</style>${dessin}</div></foreignObject></svg>`;
    return `<div class="ia-plan ia-image" style="height:${H}px"><img class="ia-img" alt="" src="data:image/svg+xml;charset=utf-8,${encodeURIComponent(image)}">${dessin}</div>`;
  }
  // Carte : on la déplace à la souris (au doigt, elle défile déjà toute seule)
  $('jo-liste').addEventListener('pointerdown', e => {
    const z = e.target.closest('.ia-carte');
    if (!z || e.pointerType !== 'mouse' || e.target.closest('.ia-n,.ia-outils')) return;
    const x0 = e.clientX, y0 = e.clientY, sl = z.scrollLeft, st = L.scrollTop;
    const bouge = ev => { z.scrollLeft = sl - (ev.clientX - x0); L.scrollTop = st - (ev.clientY - y0); };
    const fin = () => { removeEventListener('pointermove', bouge); removeEventListener('pointerup', fin); z.classList.remove('saisi'); };
    addEventListener('pointermove', bouge); addEventListener('pointerup', fin); z.classList.add('saisi');
  });
  // Carte au doigt : un doigt la déplace (l'en-tête défile avec), deux doigts zooment ; Ctrl + molette aussi
  const doigts = new Map(); let pince = null, pinceFinie = 0;
  function zoomerA(z1, cx, cy) {
    const c = L.querySelector('.ia-plan'); if (!c) return;
    const z = c.closest('.ia-carte'), z0 = +c.style.zoom || 1; z1 = Math.min(2.5, Math.max(.3, z1));
    const rz = z.getBoundingClientRect(), rl = L.getBoundingClientRect(), haut = rz.top - rl.top + L.scrollTop;
    const px = (z.scrollLeft + cx - rz.left) / z0, py = (L.scrollTop + cy - rl.top - haut) / z0;
    c.style.zoom = zoomCarte = z1;
    z.scrollLeft = px * z1 - (cx - rz.left); L.scrollTop = haut + py * z1 - (cy - rl.top);
  }
  // Fluide : déplacement groupé à chaque image (requestAnimationFrame) puis élan ; pendant le pincement, simple
  // agrandissement (transform, sans recalcul de la page) et le vrai zoom n'est appliqué qu'à la fin
  let aBouger = [0, 0], image = 0, vitesse = [0, 0], dernier = 0, elan = 0;
  const carte = () => L.querySelector('.ia-carte');
  const bougerCarte = (dx, dy) => { const z = carte(); if (z) z.scrollLeft -= dx; L.scrollTop -= dy; };
  function planifier() {
    if (image) return;
    image = requestAnimationFrame(() => { image = 0; bougerCarte(aBouger[0], aBouger[1]); aBouger = [0, 0]; });
  }
  function lancerElan() {
    cancelAnimationFrame(elan);
    const pas = () => {
      vitesse = [vitesse[0] * .94, vitesse[1] * .94];
      if (Math.abs(vitesse[0]) + Math.abs(vitesse[1]) < .3) return carte()?.classList.remove('geste');
      bougerCarte(vitesse[0], vitesse[1]); elan = requestAnimationFrame(pas);
    };
    elan = requestAnimationFrame(pas);
  }
  L.addEventListener('pointerdown', e => {
    if (e.pointerType !== 'touch' || !e.target.closest('.ia-carte')) return;
    cancelAnimationFrame(elan); vitesse = [0, 0]; carte().classList.add('geste');
    doigts.set(e.pointerId, { x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY });
    if (doigts.size === 2) {
      const [a, b] = [...doigts.values()], c = L.querySelector('.ia-plan'), r = c.getBoundingClientRect(), z0 = +c.style.zoom || 1;
      const mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2;
      pince = { d: Math.hypot(a.x - b.x, a.y - b.y) || 1, z: z0, mx, my, s: 1, tx: 0, ty: 0 };
      c.style.transformOrigin = `${(mx - r.left) / z0}px ${(my - r.top) / z0}px`;
    }
  });
  L.addEventListener('pointermove', e => {
    const d = doigts.get(e.pointerId); if (!d) return;
    const dx = e.clientX - d.x, dy = e.clientY - d.y; d.x = e.clientX; d.y = e.clientY;
    if (pince && doigts.size === 2) {
      const [a, b] = [...doigts.values()], c = L.querySelector('.ia-plan');
      pince.s = Math.min(2.5 / pince.z, Math.max(.3 / pince.z, Math.hypot(a.x - b.x, a.y - b.y) / pince.d));
      pince.tx = (a.x + b.x) / 2 - pince.mx; pince.ty = (a.y + b.y) / 2 - pince.my;
      c.style.transform = `translate(${pince.tx / pince.z}px, ${pince.ty / pince.z}px) scale(${pince.s})`;
      pinceFinie = Date.now();
    } else if (doigts.size === 1 && !pince) {
      aBouger[0] += dx; aBouger[1] += dy; planifier();
      const t = performance.now(), k = Math.min(1, (t - dernier) / 16 || 1); dernier = t;
      vitesse = [dx / k * .6 + vitesse[0] * .4, dy / k * .6 + vitesse[1] * .4];
      if (Math.abs(e.clientX - d.x0) + Math.abs(e.clientY - d.y0) > 10) pinceFinie = Date.now();
    }
  });
  const finDoigt = e => {
    if (!doigts.delete(e.pointerId)) return;
    if (pince && doigts.size < 2) {
      const c = L.querySelector('.ia-plan'), p = pince; pince = null;
      c.style.transform = ''; c.style.transformOrigin = '';
      zoomerA(p.z * p.s, p.mx, p.my); bougerCarte(p.tx, p.ty);
      doigts.forEach(d => { d.x0 = -1e4; });                   // le doigt restant ne compte plus comme un toucher
      vitesse = [0, 0];
    }
    if (!doigts.size) carte()?.classList.remove('geste');   // pas d'élan : ça s'arrête quand on lâche
  };
  // Glisser au doigt dans la liste et la colonne des projets : suit le doigt, s'arrête net au lâcher
  [L, $('jo-cote')].forEach(Z => {
    let g = null;
    Z.addEventListener('pointerdown', e => { if (e.pointerType === 'touch' && !e.target.closest('.ia-carte, input, textarea')) g = { id: e.pointerId, y: e.clientY, y0: e.clientY }; });
    Z.addEventListener('pointermove', e => {
      if (!g || e.pointerId !== g.id) return;
      Z.scrollTop -= e.clientY - g.y; g.y = e.clientY;
      if (Math.abs(e.clientY - g.y0) > 10) pinceFinie = Date.now();
    });
    const fin = e => { if (g && e.pointerId === g.id) g = null; };
    Z.addEventListener('pointerup', fin); Z.addEventListener('pointercancel', fin);
    Z.addEventListener('click', e => { if (Date.now() - pinceFinie < 350) { e.stopPropagation(); e.preventDefault(); } }, true);
  });
  L.addEventListener('pointerup', finDoigt); L.addEventListener('pointercancel', finDoigt);
  const zoomMolette = e => {
    if (!e.ctrlKey || !e.target.closest('.ia-carte')) return;
    e.preventDefault(); zoomerA((+L.querySelector('.ia-plan').style.zoom || 1) * Math.exp(-e.deltaY / 300), e.clientX, e.clientY);
  };
  addEventListener('keydown', e => { if (e.key === 'Control') L.addEventListener('wheel', zoomMolette, { passive: false }); });
  addEventListener('keyup', e => { if (e.key === 'Control') L.removeEventListener('wheel', zoomMolette); });
  L.addEventListener('click', async e => {
    if (Date.now() - pinceFinie < 350) return;            // fin d'un glissé ou d'un zoom : pas un toucher
    if (e.target.closest('.jo-fiche')) return;
    const b = e.target.closest('[data-pj],[data-id],[data-rep],[data-fiche],[data-fid],[data-branche],[data-img],[data-zoom]');
    if (!b) return;
    const a = b.dataset.pj, p = liste.find(x => x.id === projetOuvert);
    if (b.dataset.zoom) {
      const c = L.querySelector('.ia-plan'), z = +c.style.zoom || 1;
      zoomCarte = b.dataset.zoom === 'fit' ? null : Math.min(2, Math.max(.3, z * (b.dataset.zoom === '+' ? 1.25 : .8)));
      c.style.zoom = zoomCarte ?? ajuste(); return;
    }
    if (b.dataset.branche) { devel.has(b.dataset.branche) ? devel.delete(b.dataset.branche) : devel.add(b.dataset.branche); return projets(); }
    if (b.dataset.img) return voirFiche(+b.dataset.img, imagesDe(pCourant));
    if (b.dataset.fid) {
      const f = fichesParId.get(+b.dataset.fid);
      if (f?.texte !== undefined || f?.image) return voirFiche(f.id, memeBranche(pCourant, fichesParId.get(f.id) && pCourant?.fiches.find(x => x.id === f.id) || f));
      $('jo-recherche').value = b.title; noter(); return chargerJournal();
    }
    if (b.dataset.fiche) { $('jo-recherche').value = b.dataset.fiche; noter(); return chargerJournal(); }
    const Qc = quiz && QUESTIONS[quiz.pas[quiz.pas.length - 1]];
    if (b.dataset.rep && Qc?.m) return b.classList.toggle('coche');          // QCM : on coche, puis « Valider »
    if (b.dataset.rep !== undefined || a === 'passer' || a === 'valider') {
      if (a === 'valider') { const v = [...L.querySelectorAll('.pj-options .coche')].map(x => x.dataset.rep).join(', '); if (v) quiz.rep[Qc.k] = v; }
      else if (b.dataset.rep) quiz.rep[Qc.k] = b.dataset.rep;
      quiz.pas.push(suivante(quiz.pas[quiz.pas.length - 1] + 1, quiz.rep));
    } else if (b.dataset.id) { projetOuvert = b.dataset.id; sousOuvert = ''; $('jo-recherche').value = ''; }
    else if (a === 'nouveau') quiz = { pas: [0], rep: {} };
    else if (a === 'annuler') quiz = null;
    else if (a === 'retour' && quiz.mode === 'fiche') { quiz.mode = ''; quiz.pas = [0]; quiz.rep = {}; }
    else if (a === 'retour') { quiz.pas.pop(); delete quiz.rep[QUESTIONS[quiz.pas[quiz.pas.length - 1]]?.k]; }
    else if (a === 'creer') {
      const r = await envoyerPj({ action: 'creer', nom: $('pj-nom').value, objectif: $('pj-but').value, choix: quiz.rep });
      if (r.erreur) return alert(r.erreur);
      quiz = null; projetOuvert = r.id;
    } else if (a === 'liste') { projetOuvert = ''; sousOuvert = ''; }
    else if (a === 'v-sommaire' || a === 'v-carte' || a === 'v-galerie') localStorage.setItem('jo-vue', vue = a.slice(2));
    else if (a?.startsWith('f-')) localStorage.setItem('jo-filtre', filtre = a.slice(2));
    else if (a === 'deplier') {
      const ds = [...L.querySelectorAll('details.sp')], tout = ds.every(d => d.open);
      ds.forEach(d => d.open = !tout); b.textContent = tout ? 'Tout déplier' : 'Tout replier'; return;
    }
    else if (a === 'claude') return window.clProjet(p.id, p.nom), projets();
    else if (a === 'dossier-ouvrir') { const r = await envoyerPj({ action: 'ouvrir', id: p.id }); if (r && r.erreur) alert(r.erreur); return; }
    else if (a === 'dossier-modif') { const v = prompt('Emplacement des fichiers du projet', p.dossier || ''); if (v === null) return; await envoyerPj({ action: 'dossier', id: p.id, dossier: v }); }
    else if (a === 'partage') await envoyerPj({ action: 'partage', id: p.id, actif: p.partage === false });
    else if (a === 'ssh') await envoyerPj({ action: 'ssh', id: p.id, actif: p.ssh === false });
    else if (a === 'relier') {
      const s = localStorage.getItem('cl-derniere');
      if (!s) return alert('Aucune conversation Claude ouverte');
      await envoyerPj({ action: 'relier', id: p.id, session: s, titre: $('cl-titre').textContent });
    } else if (a === 'suppr') {
      if (!confirm(`Supprimer le projet « ${p.nom} » ? (ses conversations vont dans « Écran d'accueil »)`)) return;
      await envoyerPj({ action: 'supprimer', id: p.id }); projetOuvert = '';
      if (localStorage.getItem('cl-projet') === p.id) window.clProjet('accueil', "Écran d'accueil");
    }
    noter(); projets();
  });

  $('jo-liste').addEventListener('click', async e => {
    const fiche = e.target.closest('.jo-fiche');
    if (!fiche) return;
    if (e.target.closest('.jo-code')) return;               // on peut sélectionner le code sans tout replier
    if (e.target.closest('img') && fichesParId.has(+fiche.dataset.fid)) return voirFiche(+fiche.dataset.fid, imagesDe(pCourant));
    const bouton = e.target.closest('.jo-voir-code');
    if (!bouton) return fiche.classList.toggle('ouverte');
    // « Code » : les morceaux de code de cette fiche, lus maintenant dans les fichiers (numéros de ligne à jour)
    const zone = fiche.querySelector('.jo-code');
    if (zone.innerHTML) { zone.innerHTML = ''; return; }
    const r = await fetch('/api/journal/code?id=' + fiche.dataset.fid).then(x => x.json()).catch(() => []);
    zone.innerHTML = r.map(c => `<div class="jo-code-titre">${echJo(c.f)}${c.ligne ? ' — ligne ' + c.ligne : ' — repère introuvable (code déplacé ou supprimé)'}</div>` +
      (c.extrait ? `<pre>${c.extrait.split('\n').map((l, k) => `<i>${c.ligne + k}</i>${echJo(l)}`).join('\n')}</pre>` : '')).join('') || '<div class="jo-code-titre">Rien</div>';
  });
  $('jo-recherche').addEventListener('input', () => { clearTimeout(attenteJo); attenteJo = setTimeout(() => { noter(); chargerJournal(); }, 200); });
  $('jo-recherche').addEventListener('keydown', e => { if (e.key === 'Escape') { e.target.value = ''; noter(); chargerJournal(); } });
  MENUS['fen-journal'] = () => [
    { titre: 'Projets', items: [{ t: 'Tous les projets', f: () => { quiz = null; projetOuvert = ''; sousOuvert = ''; $('jo-recherche').value = ''; noter(); projets(); } },
      { t: 'Retour', f: () => aller(-1) }, { t: 'Avancer', f: () => aller(1) },
      { t: 'Nouveau projet', f: () => { $('jo-recherche').value = ''; quiz = { pas: [0], rep: {} }; projets(); } },
      { t: 'S’analyser toute seule', f: async () => { const d = (await fetch('/api/claude/analyse', { method: 'POST' }).then(x => x.json()).catch(() => ({}))).design; if (!d) return alert('L’analyse n’a pas abouti (recherche internet impossible pour le moment). Réessaie plus tard.'); $('app-claude').click(); $('cl-texte').value = 'Applique ce design et corrige ces défauts dans l’app Assistant IA (journal.js, direct.js, fen-journal dans index.html), sans faire de recherche ni de capture (l’app les a faites) :\n' + d; $('cl-envoyer').click(); } }] },
    menuFenetre(),
  ];
  window.ouvrirJournal = id => {
    fermerMenu(false); montrerFen('fen-journal');
    if (typeof id === 'string') { projetOuvert = id; sousOuvert = ''; $('jo-recherche').value = ''; }
    noter(); chargerJournal();
  };
  $('app-journal').onclick = () => fenActive === 'fen-journal' ? cacherFen('fen-journal') : ouvrirJournal();
  addEventListener('beforeunload', () => sessionStorage.setItem('jo-reprise', estOuverte('fen-journal') ? JSON.stringify([projetOuvert, sousOuvert, $('fen-journal').style.cssText, $('fen-journal').className, L.scrollTop, $('jo-recherche').value]) : ''));
  const repJo = sessionStorage.getItem('jo-reprise');
  if (repJo) { const [p, so, st, cl, sc, q] = JSON.parse(repJo); const f = $('fen-journal'); if (st) { f.style.cssText = st; f.className = cl; } ouvrirJournal(p); sousOuvert = so; $('jo-recherche').value = q || ''; chargerJournal(); setTimeout(() => L.scrollTop = sc, 600); }
})();
