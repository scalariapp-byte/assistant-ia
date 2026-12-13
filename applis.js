// ---------- Launchpad, Photos, disques branchés dans Fichiers, Réparation (Réglages) ----------
(() => {
  // ===== Launchpad : toutes les applis (dock + celles du PC), en grand, avec recherche =====
  const LP = $('launchpad'), G = $('lp-grille'), LQ = $('lp-cherche');
  let lpApps = [];
  async function ouvrirLaunchpad() {
    fermerMenu(false); cacherDock();
    const dock = [...document.querySelectorAll('#dock .app')].filter(b => b.id !== 'app-launchpad' && b.querySelector('.nom'));
    lpApps = dock.map(b => ({ nom: b.querySelector('.nom').textContent, ic: '<span class="' + b.className.replace(/\b(actif|lance|rebond|ouvert)\b/g, '') + ' lp-clone">' + ((b.querySelector('.ic') || {}).outerHTML || '') + '</span>', bouton: b }));
    const noms = new Set(lpApps.map(a => a.nom.toLowerCase()));
    const pc = (await api('/api/launchpad')) || [];
    pc.filter(a => !noms.has(a.nom.toLowerCase())).sort((a, b) => a.nom.localeCompare(b.nom, 'fr'))
      .forEach(a => lpApps.push({ nom: a.nom, ic: a.icone ? `<img src="/icone-pc?v=${encodeURIComponent(a.id)}" alt="">` : '', pc: a.id }));
    LQ.value = ''; dessinerLP();
    LP.classList.add('ouvert'); requestAnimationFrame(() => LP.classList.add('vu'));
    setTimeout(() => LQ.focus({ preventScroll: true }), 60);
  }
  function fermerLaunchpad() { LP.classList.remove('vu'); setTimeout(() => LP.classList.remove('ouvert'), 180); }
  function dessinerLP() {
    const q = LQ.value.trim().toLowerCase();
    G.innerHTML = lpApps.map((a, i) => (!q || a.nom.toLowerCase().includes(q)) ?
      `<button class="lp-app" data-i="${i}"><div class="lp-ic">${a.ic || echapper(a.nom.charAt(0).toUpperCase())}</div><span class="lp-nom">${echapper(a.nom)}</span></button>` : '').join('');
  }
  $('app-launchpad').onclick = () => LP.classList.contains('ouvert') ? fermerLaunchpad() : ouvrirLaunchpad();
  LQ.oninput = dessinerLP;
  LQ.onkeydown = e => {
    if (e.key === 'Escape') fermerLaunchpad();
    if (e.key === 'Enter') { const b = G.querySelector('.lp-app'); if (b) b.click(); }
  };
  LP.onclick = e => {
    const b = e.target.closest('.lp-app');
    if (!b) { if (e.target !== LQ) fermerLaunchpad(); return; }
    const a = lpApps[+b.dataset.i];
    fermerLaunchpad();
    if (a.bouton) a.bouton.click(); else api('/api/lancer-pc?v=' + encodeURIComponent(a.pc), true);
  };
  window.ouvrirLaunchpad = ouvrirLaunchpad;
  // Touche Windows (la page reçoit F2) pendant que les Applis sont ouvertes : on les ferme
  window.addEventListener('keydown', e => {
    if (e.key !== 'F2' || !LP.classList.contains('ouvert')) return;
    e.preventDefault(); e.stopImmediatePropagation(); fermerLaunchpad();
  }, true);

  // ===== Placement de chaque appli à l'ouverture (clic droit sur l'icône du dock) =====
  let PLACE = {};
  api('/api/placements').then(p => { if (p) PLACE = p; });
  const cleDe = a => a.dataset.site || a.dataset.app || a.id.replace(/^app-/, '');
  const MODES = [['auto', 'Auto'], ['gauche', 'Moitié gauche'], ['droite', 'Moitié droite'], ['centre', 'Centré'], ['remplir', "Remplir l'écran"], ['plein', 'Plein écran']];
  const icMode = n => n === 'auto' ? 'Auto' : n === 'plein' ? 'Plein' : n === 'centre'
    ? '<svg width="26" height="18" viewBox="0 0 26 18"><rect x=".5" y=".5" width="25" height="17" rx="3" fill="none" stroke="currentColor"/><rect x="6" y="4" width="14" height="10" rx="1.5" fill="currentColor"/></svg>'
    : iconeVert(n);
  let cleMenu = '';
  function dessinerPlace() {
    const actuel = PLACE[cleMenu] || 'auto';
    $('ma-place').innerHTML = MODES.map(([n, t]) => `<button class="mv-ic${n === 'auto' || n === 'plein' ? ' mv-txt' : ''}${n === actuel ? ' choisi' : ''}" data-p="${n}" title="${t}">${icMode(n)}</button>`).join('');
  }
  $('dock').addEventListener('contextmenu', e => {
    const a = e.target.closest('#dock .app');
    if (!a) return;
    cleMenu = cleDe(a);
    const sans = a.id === 'app-launchpad';
    $('ma-place').style.display = $('ma-place').previousElementSibling.style.display = $('ma-place').previousElementSibling.previousElementSibling.style.display = sans ? 'none' : '';
    dessinerPlace();
  });
  $('ma-place').onclick = async e => {
    const b = e.target.closest('[data-p]'); if (!b) return;
    e.stopPropagation();
    const p = await api('/api/placements?v=' + encodeURIComponent(cleMenu + ':' + b.dataset.p), true);
    if (p) PLACE = p;
    dessinerPlace();
  };
  // Réglages › Applications : disposition de chaque appli du dock (même choix que le clic droit)
  function dessinerDispos() {
    $('re-dispo-liste').innerHTML = [...document.querySelectorAll('#dock .app')].filter(a => a.id !== 'app-launchpad').map(a => {
      const k = cleDe(a), nom = a.querySelector('.nom')?.textContent || a.title || k;
      return `<div class="re-ligne"><label>${echapper(nom)}</label><select data-dispo="${echapper(k)}">${MODES.map(([n, t]) =>
        `<option value="${n}"${(PLACE[k] || 'auto') === n ? ' selected' : ''}>${t}</option>`).join('')}</select></div>`; }).join('');
  }
  document.querySelector('.re-lieu[data-page="applis"]').addEventListener('click', dessinerDispos);
  $('re-dispo-liste').addEventListener('change', async e => {
    const s = e.target.closest('[data-dispo]'); if (!s) return;
    const p = await api('/api/placements?v=' + encodeURIComponent(s.dataset.dispo + ':' + s.value), true);
    if (p) PLACE = p;
  });
  // Fenêtres de l'accueil (Fichiers, Photos, Réglages…) : même placement quand elles s'ouvrent
  const ZONE = { gauche: [0, 0, .5, 1], droite: [.5, 0, .5, 1], centre: [.15, .08, .7, .84], remplir: [0, 0, 1, 1] };
  const montrerFenAvant = montrerFen;
  montrerFen = function (id, ...r) {
    const neuve = !$(id).classList.contains('ouvert');
    montrerFenAvant(id, ...r);
    const b = neuve && FENETRES[id] && $(FENETRES[id].app), m = b && PLACE[cleDe(b)];
    if (!m || id === 'fen-claude') return;
    if (m === 'plein') { if (!$(id).classList.contains('plein')) agrandir(id); }
    else placer(id, ...ZONE[m]);
  };

  // ===== Appareil photo : webcam du Lenovo, photos dans ~/Images/Appareil photo =====
  let caFlux = null;
  const caMsg = t => { $('ca-msg').textContent = t || ''; };
  window.arreterCamera = () => { if (caFlux) caFlux.getTracks().forEach(t => t.stop()); caFlux = null; $('ca-video').srcObject = null; };
  window.ouvrirCamera = async () => {
    fermerMenu(false); cacherDock(); montrerFen('fen-camera');
    if (caFlux) return;
    caMsg('Allumage de la caméra…');
    try {
      caFlux = await navigator.mediaDevices.getUserMedia({ video: { width: { ideal: 1280 }, height: { ideal: 720 } }, audio: false });
      $('ca-video').srcObject = caFlux; caMsg('');
    } catch (e) { caMsg('Caméra indisponible (' + (e.name || e) + ')'); }
  };
  $('app-camera').onclick = () => fenActive === 'fen-camera' ? (arreterCamera(), cacherFen('fen-camera')) : ouvrirCamera();
  // --- Amélioration sans IA : aperçu corrigé en direct (filtre CSS) et photo traitée (moyenne de 6 images,
  //     niveaux automatiques, lumière, couleurs, netteté). Réglage gardé dans localStorage.
  let caAmeliore = localStorage.getItem('ca-ameliore') !== 'non';
  const caBouton = () => { const b = $('ca-ameliore'); b.textContent = 'Amélioration : ' + (caAmeliore ? 'oui' : 'non'); b.classList.toggle('on', caAmeliore); };
  caBouton();
  $('ca-ameliore').onclick = () => { caAmeliore = !caAmeliore; localStorage.setItem('ca-ameliore', caAmeliore ? 'oui' : 'non'); caBouton(); caRegler(); };
  const caPetit = document.createElement('canvas'); caPetit.width = 64; caPetit.height = 36;
  function caMesure(src) {             // niveaux de gris : 2e et 98e centiles, moyenne
    const x = caPetit.getContext('2d', { willReadFrequently: true }); x.drawImage(src, 0, 0, 64, 36);
    const d = x.getImageData(0, 0, 64, 36).data, h = new Uint32Array(256); let n = 0, s = 0;
    for (let i = 0; i < d.length; i += 4) { const l = (d[i] * 77 + d[i + 1] * 150 + d[i + 2] * 29) >> 8; h[l]++; n++; s += l; }
    let a = 0, lo = 0, hi = 255;
    for (let i = 0; i < 256; i++) { a += h[i]; if (a <= n * .02) lo = i; if (a < n * .98) hi = i; }
    return { lo, hi: Math.max(hi, lo + 30), moy: s / n };
  }
  function caRegler() {
    const v = $('ca-video');
    if (!caAmeliore || !caFlux || !v.videoWidth) { v.style.filter = ''; return; }
    const m = caMesure(v), c = Math.min(1.8, 230 / (m.hi - m.lo)), moy = (m.moy - m.lo) * c;
    const b = Math.max(.85, Math.min(1.7, 120 / Math.max(moy, 1)));
    v.style.filter = `contrast(${c.toFixed(2)}) brightness(${b.toFixed(2)}) saturate(1.15)`;
  }
  setInterval(() => { if (fenActive === 'fen-camera') caRegler(); }, 700);

  function caTraiter(frames, w, h) {
    const n = w * h, somme = new Float32Array(n * 3);
    for (const d of frames) for (let i = 0, j = 0; i < n * 4; i += 4, j += 3) { somme[j] += d[i]; somme[j + 1] += d[i + 1]; somme[j + 2] += d[i + 2]; }
    const k = 1 / frames.length, hist = new Uint32Array(256);
    for (let j = 0; j < n * 3; j += 3) { somme[j] *= k; somme[j + 1] *= k; somme[j + 2] *= k; hist[(somme[j] * .3 + somme[j + 1] * .59 + somme[j + 2] * .11) | 0]++; }
    let a = 0, lo = 0, hi = 255, s = 0;
    for (let i = 0; i < 256; i++) { a += hist[i]; s += i * hist[i]; if (a <= n * .01) lo = i; if (a < n * .99) hi = i; }
    hi = Math.max(hi, lo + 40);
    const moy = (s / n - lo) / (hi - lo), gamma = Math.max(.55, Math.min(1.3, Math.log(.47) / Math.log(Math.max(.05, Math.min(.95, moy)))));
    const lut = new Float32Array(256);
    for (let i = 0; i < 256; i++) lut[i] = 255 * Math.pow(Math.max(0, Math.min(1, (i - lo) / (hi - lo))), gamma);
    const img = new Float32Array(n * 3);
    for (let j = 0; j < n * 3; j += 3) {
      const r = lut[somme[j] | 0], g = lut[somme[j + 1] | 0], b = lut[somme[j + 2] | 0], l = r * .3 + g * .59 + b * .11;
      img[j] = l + (r - l) * 1.15; img[j + 1] = l + (g - l) * 1.15; img[j + 2] = l + (b - l) * 1.15;   // couleurs un peu plus vives
    }
    const out = new Uint8ClampedArray(n * 4), f = 0.7;   // netteté : masque flou 3x3
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const p = (y * w + x) * 3, o = (y * w + x) * 4;
      if (x === 0 || y === 0 || x === w - 1 || y === h - 1) { out[o] = img[p]; out[o + 1] = img[p + 1]; out[o + 2] = img[p + 2]; out[o + 3] = 255; continue; }
      for (let c = 0; c < 3; c++) {
        const q = p + c, flou = (img[q - 3] + img[q + 3] + img[q - w * 3] + img[q + w * 3] + 4 * img[q]
          + img[q - w * 3 - 3] + img[q - w * 3 + 3] + img[q + w * 3 - 3] + img[q + w * 3 + 3]) / 12;
        out[o + c] = img[q] + f * (img[q] - flou);
      }
      out[o + 3] = 255;
    }
    return new ImageData(out, w, h);
  }

  async function prendrePhoto() {
    const v = $('ca-video'); if (!caFlux || !v.videoWidth) return;
    const c = document.createElement('canvas'); c.width = v.videoWidth; c.height = v.videoHeight;
    const x = c.getContext('2d', { willReadFrequently: true }); x.translate(c.width, 0); x.scale(-1, 1);   // comme dans un miroir
    const f = $('ca-flash'); f.classList.add('on'); setTimeout(() => f.classList.remove('on'), 60);
    if (caAmeliore) {
      $('ca-info').textContent = 'Amélioration…';
      const frames = [];
      for (let i = 0; i < 6; i++) { x.drawImage(v, 0, 0); frames.push(x.getImageData(0, 0, c.width, c.height).data); await new Promise(r => setTimeout(r, 45)); }
      x.setTransform(1, 0, 0, 1, 0, 0);
      x.putImageData(caTraiter(frames, c.width, c.height), 0, 0);
    } else x.drawImage(v, 0, 0);
    const jpeg = c.toDataURL('image/jpeg', 0.92); $('ca-mini').src = jpeg;
    try {
      const r = await (await fetch('/api/camera', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ jpeg }) })).json();
      $('ca-info').textContent = r.ok ? 'Enregistrée dans Images' : (r.erreur || 'Erreur');
    } catch (e) { $('ca-info').textContent = 'Erreur d\'enregistrement'; }
  }
  $('ca-declencheur').onclick = prendrePhoto;
  $('ca-mini').onclick = () => { arreterCamera(); cacherFen('fen-camera', true); ouvrirPhotos(); };
  document.addEventListener('keydown', e => {
    if (fenActive === 'fen-camera' && (e.key === ' ' || e.key === 'Enter') && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) { e.preventDefault(); prendrePhoto(); }
  });

  // ===== Photos : toutes les photos du Lenovo, du Pi 5 et des clés / cartes SD =====
  const PC = $('ph-corps'), PV = $('ph-voir');
  let phSrc = 'tout', phListe = [], phVue = -1, phObs = null, phMax = 0;
  const MOIS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'];
  window.ouvrirPhotos = () => { fermerMenu(false); cacherDock(); montrerFen('fen-photos'); chargerPhotos(phSrc); };
  $('app-photos').onclick = () => fenActive === 'fen-photos' ? cacherFen('fen-photos') : ouvrirPhotos();
  async function chargerPhotos(src) {
    phSrc = src;
    PC.innerHTML = '<div class="bo-vide">Recherche des photos…' + (src === 'tout' || src === 'pi' ? ' (le Pi 5 peut prendre quelques secondes)' : '') + '</div>';
    const r = await api('/api/galerie?src=' + encodeURIComponent(src));
    if (phSrc !== src || !r) return;
    $('ph-cote').innerHTML = '<small>PHOTOS</small>' + [{ id: 'tout', nom: 'Photothèque' }, ...r.sources].map(s =>
      `<button class="ph-src${s.id === src ? ' actif' : ''}" data-s="${echapper(s.id)}">${echapper(s.nom)}</button>`).join('');
    phListe = r.photos || []; phMax = 0;
    PC.innerHTML = phListe.length ? '' : '<div class="bo-vide">Aucune photo ici.</div>';
    plusDePhotos();
  }
  function plusDePhotos() {                   // par paquets de 400 (des milliers de photos restent fluides)
    if (phObs) phObs.disconnect();
    phObs = new IntersectionObserver(es => es.forEach(e => {
      if (!e.isIntersecting) return;
      const d = e.target; phObs.unobserve(d);
      if (d.dataset.plus) return plusDePhotos();
      d.style.backgroundImage = `url('/miniature?c=${encodeURIComponent(phListe[d.dataset.i].c)}')`;
    }), { root: PC, rootMargin: '300px' });
    PC.querySelector('[data-plus]')?.remove();
    const fin = Math.min(phListe.length, phMax + 400);
    let h = '', mois = phMax ? moisDe(phListe[phMax - 1]) : '';
    for (let i = phMax; i < fin; i++) {
      const m = moisDe(phListe[i]);
      if (m !== mois) { if (i > phMax || phMax) h += '</div>'; h += `<h2>${m}</h2><div class="ph-grille">`; mois = m; }
      else if (i === phMax) h += '<div class="ph-grille">';
      h += `<div data-i="${i}"${phListe[i].v ? ' class="v"' : ''}></div>`;
    }
    h += '</div>';
    if (fin < phListe.length) h += '<div data-plus="1" style="height:40px"></div>';
    PC.insertAdjacentHTML('beforeend', h);
    phMax = fin;
    PC.querySelectorAll('.ph-grille div:not([style]), [data-plus]').forEach(d => phObs.observe(d));
  }
  const moisDe = p => { const d = new Date(p.d * 1000); return MOIS[d.getMonth()] + ' ' + d.getFullYear(); };
  $('ph-cote').onclick = e => { const b = e.target.closest('.ph-src'); if (b) chargerPhotos(b.dataset.s); };
  PC.onclick = e => { const d = e.target.closest('.ph-grille div'); if (d) voir(+d.dataset.i); };
  function voir(i) {
    if (i < 0 || i >= phListe.length) return;
    phVue = i; const p = phListe[i], u = '/fs/fichier?chemin=' + encodeURIComponent(p.c);
    $('ph-media').innerHTML = p.v ? `<video src="${u}" controls autoplay></video>` : `<img src="${u}" alt="">`;
    $('ph-nom').textContent = p.c.replace('/home/lenovo/', '').replace('/mnt/pi5/', 'Pi 5 › ') + ' · ' + new Date(p.d * 1000).toLocaleDateString('fr-FR');
    PV.classList.add('ouvert');
  }
  const fermerVoir = () => { PV.classList.remove('ouvert'); $('ph-media').innerHTML = ''; };
  $('ph-prec').onclick = () => voir(phVue - 1);
  $('ph-suiv').onclick = () => voir(phVue + 1);
  $('ph-fermer').onclick = fermerVoir;
  document.addEventListener('keydown', e => {
    if (!PV.classList.contains('ouvert')) return;
    if (e.key === 'ArrowLeft') voir(phVue - 1); else if (e.key === 'ArrowRight') voir(phVue + 1); else if (e.key === 'Escape') fermerVoir(); else return;
    e.preventDefault(); e.stopImmediatePropagation();
  }, true);

  // ===== Fichiers : clés USB, cartes SD / micro SD et disques branchés =====
  const zone = document.createElement('div'); zone.id = 'ex-appareils';
  $('ex-cote').append(zone);
  const go = n => n >= 1e9 ? (n / 1e9).toFixed(0) + ' Go' : (n / 1e6).toFixed(0) + ' Mo';
  async function majAppareils() {
    const d = await api('/api/disques');
    if (!Array.isArray(d)) return;
    const h = d.length ? '<div class="ex-groupe">Appareils branchés</div>' + d.map(x =>
      `<button class="ex-lieu" data-chemin="${echapper(x.chemin)}" title="${go(x.libre)} libres sur ${go(x.total)}">${picto('disque')}<span>${echapper(x.nom)}</span>` +
      `<b class="ex-ejecter" data-ej="${echapper(x.chemin)}" title="Éjecter" style="margin-left:auto;padding:0 4px;opacity:.7">⏏</b></button>`).join('') : '';
    if (zone.innerHTML !== h) zone.innerHTML = h;
  }
  zone.onclick = async e => {
    const ej = e.target.closest('[data-ej]');
    if (ej) {
      e.stopPropagation();
      const r = await api('/api/disques/ejecter?v=' + encodeURIComponent(ej.dataset.ej), true);
      if (r && r.ok && typeof exChemin !== 'undefined' && exChemin.startsWith(ej.dataset.ej)) exAller(PERSO);
      if (!(r && r.ok)) alert('Impossible d\'éjecter : un fichier est peut-être encore ouvert.');
      return majAppareils();
    }
    const b = e.target.closest('.ex-lieu'); if (b) exAller(b.dataset.chemin);
  };
  setInterval(() => { if ($('fen-fichiers').classList.contains('ouvert')) majAppareils(); }, 3000);
  majAppareils();

  // ===== Réglages > Réparation =====
  async function histo() {
    const r = await api('/api/reparations');
    const l = (r && r.lignes) || [];
    $('re-histo').innerHTML = '<div class="re-ligne"><label>Réparations faites toutes seules</label></div>' +
      (l.length ? l.slice().reverse().map(x => `<div class="re-ligne"><label><small>${echapper(x)}</small></label></div>`).join('')
        : '<div class="re-ligne"><label><small>Rien à réparer pour l\'instant.</small></label></div>');
  }
  $('re-analyser').onclick = async () => {
    const b = $('re-analyser'); b.disabled = true; b.textContent = 'Analyse…';
    $('re-analyse').innerHTML = '<div class="re-ligne"><label><small>Vérification en cours (jusqu\'à une minute)…</small></label></div>';
    const r = await api('/api/reparer', true);
    b.disabled = false; b.textContent = 'Analyser';
    const SIG = { ok: ['✓', '#30d158', 'OK'], repare: ['✓', '#ff9f0a', 'Réparé'], probleme: ['✕', '#ff453a', 'Problème'] };
    $('re-analyse').innerHTML = (Array.isArray(r) ? r : []).map(x => { const s = SIG[x.etat] || SIG.probleme;
      return `<div class="re-ligne"><label>${echapper(x.nom)}${x.detail ? `<small>${echapper(x.detail)}</small>` : ''}</label><b style="color:${s[1]}">${s[0]} ${s[2]}</b></div>`; }).join('')
      || '<div class="re-ligne"><label>L\'analyse n\'a pas répondu.</label></div>';
    histo();
  };
  document.querySelector('.re-lieu[data-page="reparation"]').addEventListener('click', histo);

  // ===== Téléphone Android branché : choisir quoi en faire (tel.py) =====
  const tp = document.createElement('div'); tp.id = 'tel-choix';
  tp.style.cssText = 'position:fixed;right:16px;top:34px;z-index:9000;width:300px;padding:14px;border-radius:16px;display:none;' +
    'background:rgba(30,30,34,.92);backdrop-filter:blur(20px);color:#fff;font:13px system-ui;box-shadow:0 10px 40px rgba(0,0,0,.5)';
  document.body.append(tp);
  const CHOIX = [['charge', '🔋', 'Charger seulement'], ['internet', '🌐', 'Utiliser l’internet du téléphone'],
    ['ecran', '📱', 'Afficher et piloter le téléphone'], ['fichiers', '📂', 'Fichiers du téléphone'], ['calcul', '⚡', 'Utiliser la puissance du téléphone']];
  // Bouton 📱 dans la barre du haut : toujours visible (estompé sans téléphone) ; la fenêtre ne s'ouvre qu'au clic
  const tb = document.createElement('button'); tb.className = 'mb'; tb.id = 'mb-tel'; tb.title = 'Téléphone'; tb.textContent = '📱';
  tb.style.opacity = '.5'; $('menubar').insertBefore(tb, $('mb-bt'));
  tb.onclick = async e => { e.stopPropagation();
    if (tp.style.display === 'block') return tp.style.display = 'none';
    telAfficher(await api('/api/tel') || {}); };
  // Mode « puissance du téléphone » : le navigateur du dock devient le Chrome du téléphone (sinon Falkon)
  function telNavigateur(p) {
    const app = $('app-chrome'); if (!app || app.dataset.chromium === String(!!p)) return;
    app.dataset.chromium = String(!!p);
    app.querySelector('img').src = p ? 'chrome.webp' : 'falkon.png';
    app.querySelector('.nom').textContent = p ? 'Chrome' : 'Falkon';
  }
  let telVu = '';
  function telAfficher(t, msg) {
    tp.innerHTML = `<b style="font-size:14px">📱 ${echapper(t.modele || 'Téléphone')}</b>${t.batterie != null ? ` · ${t.charge ? '⚡' : '🔋'} ${t.batterie} %` : ''}` +
      `<span data-x style="float:right;cursor:pointer;opacity:.6">✕</span>` +
      (t.etat === 'aucun' || !t.etat ? '<p>Aucun téléphone branché.<br><small>Branche-le avec le câble USB : les choix apparaîtront ici.</small></p>'
        : t.etat === 'autoriser' ? '<p>Sur le téléphone, accepte « Autoriser le débogage USB » (coche « Toujours »).<br><small>Rien ne s’affiche ? Paramètres › Options pour les développeurs › Débogage USB.</small></p>'
        : CHOIX.map(([k, i, n]) => `<button data-m="${k}" style="display:block;width:100%;margin-top:6px;padding:8px 10px;border:0;border-radius:10px;background:rgba(255,255,255,.1);color:#fff;text-align:left;cursor:pointer">${i} ${n}${k === 'ecran' && !t.ecran ? ' <small>(à installer)</small>' : ''}</button>`).join('')) +
      (msg ? `<p style="margin:10px 0 0;opacity:.85">${echapper(msg)}</p>` : '') +
      (t.etat === 'pret' ? '<div style="margin-top:12px;font-weight:600">Applis du téléphone <small style="opacity:.6;font-weight:400">(jeux, WhatsApp…)</small></div>' +
        '<div id="tel-applis" style="max-height:260px;overflow:auto;margin-top:4px"><small style="opacity:.6">Chargement…</small></div>' : '');
    tp.style.display = 'block';
    if (t.etat === 'pret') api('/api/tel/applis').then(l => {
      const z = $('tel-applis'); if (!z) return;
      z.innerHTML = (l || []).map(a => `<button data-m="appli:${echapper(a.paquet)}" style="display:block;width:100%;margin-top:4px;padding:6px 10px;border:0;border-radius:8px;background:rgba(255,255,255,${a.perso ? '.1' : '.05'});color:#fff;text-align:left;cursor:pointer">${echapper(a.nom)}</button>`).join('')
        || '<small style="opacity:.6">Liste impossible à lire.</small>';
    });
  }
  // WhatsApp du téléphone dans le dock tant que le téléphone est branché
  let waB = null;
  function telWhatsapp(oui) {
    if (oui && !waB) {
      waB = document.createElement('button'); waB.className = 'app'; waB.id = 'app-tel-whatsapp'; waB.title = 'WhatsApp (téléphone)';
      waB.innerHTML = '<img alt="" src="data:image/svg+xml,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#25d366"/><path d="M32 13a19 19 0 0 0-16.4 28.6L13 51l9.7-2.5A19 19 0 1 0 32 13z" fill="#fff"/><path d="M25 22c-1 0-2.5 1.3-2.5 3.6 0 5 6.6 12.6 13.6 14.3 2.6.6 4.4-1 4.6-2.4.1-.7-.2-1-1-1.4l-3.3-1.6c-.7-.3-1.1 0-1.5.5l-1.1 1.4c-2.4-1-4.6-3.2-5.6-5.6l1.3-1.2c.5-.4.6-.9.4-1.5l-1.5-3.4c-.3-.6-.6-.8-1.2-.8z" fill="#25d366"/></svg>') + '"><span class="nom">WhatsApp</span><span class="point"></span>';
      waB.onclick = () => api('/api/tel?v=' + encodeURIComponent('appli:com.whatsapp'), true);
      $('app-chrome').after(waB);
    } else if (!oui && waB) { waB.remove(); waB = null; }
    if (oui && !telB) {
      telB = document.createElement('button'); telB.className = 'app'; telB.id = 'app-telephone'; telB.title = 'Applis du téléphone';
      telB.innerHTML = '<img alt="" src="data:image/svg+xml,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#3a7bfd"/><rect x="21" y="10" width="22" height="44" rx="4" fill="#fff"/><rect x="24" y="15" width="16" height="31" rx="1" fill="#3a7bfd"/><circle cx="32" cy="50" r="1.8" fill="#3a7bfd"/></svg>') + '"><span class="nom">Téléphone</span><span class="point"></span>';
      telB.onclick = async e => {
        e.stopPropagation();
        if (tg.style.display === 'grid') return tg.style.display = 'none';
        tg.style.display = 'grid'; tg.innerHTML = '<small style="opacity:.6">Chargement…</small>';
        const l = await api('/api/tel/applis') || [];
        tg.innerHTML = l.map(a => `<button data-p="${echapper(a.paquet)}" style="display:flex;flex-direction:column;align-items:center;gap:6px;border:0;background:none;color:#fff;cursor:pointer;font:12px system-ui"><span style="position:relative;width:56px;height:56px;border-radius:22%;background:linear-gradient(160deg,#5c5c68,#26262e);display:flex;align-items:center;justify-content:center;font-size:24px">${echapper(a.nom.charAt(0).toUpperCase())}<img alt="" src="/icone-tel?v=${encodeURIComponent(a.paquet)}" onerror="this.remove()" style="position:absolute;inset:0;width:100%;height:100%;border-radius:22%"></span><span style="max-width:88px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${echapper(a.nom)}</span></button>`).join('')
          || '<small style="opacity:.6">Liste impossible à lire.</small>';
      };
      waB.after(telB);
    } else if (!oui && telB) { telB.remove(); telB = null; tg.style.display = 'none'; }
  }
  let telB = null;
  const tg = document.createElement('div');
  tg.style.cssText = 'position:fixed;left:50%;bottom:110px;transform:translateX(-50%);z-index:9000;width:min(760px,90vw);max-height:60vh;overflow:auto;padding:18px;border-radius:20px;display:none;' +
    'grid-template-columns:repeat(auto-fill,minmax(92px,1fr));gap:16px;background:rgba(30,30,34,.92);backdrop-filter:blur(20px);box-shadow:0 10px 40px rgba(0,0,0,.5)';
  document.body.append(tg);
  tg.onclick = e => { const b = e.target.closest('[data-p]'); if (!b) return; tg.style.display = 'none'; api('/api/tel?v=' + encodeURIComponent('appli:' + b.dataset.p), true); };
  document.addEventListener('click', e => { if (!tg.contains(e.target)) tg.style.display = 'none'; });
  tp.onclick = async e => {
    if (e.target.closest('[data-x]')) return tp.style.display = 'none';
    const b = e.target.closest('[data-m]'); if (!b) return;
    b.disabled = true;
    const r = await api('/api/tel?v=' + b.dataset.m, true) || { erreur: 'Pas de réponse.' };
    telAfficher(await api('/api/tel') || {}, r.ok || r.erreur);
  };
  setInterval(async () => {
    const t = await api('/api/tel'); if (!t) return;
    const cle = t.etat === 'aucun' ? '' : t.serie + t.etat;
    tb.style.opacity = cle ? '1' : '.5';
    telNavigateur(cle && t.puissance);
    telWhatsapp(t.etat === 'pret');
    if (cle !== telVu && tp.style.display === 'block') telAfficher(t);
    telVu = cle;
  }, 4000);
})();
