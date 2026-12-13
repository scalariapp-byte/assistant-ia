// ---------- Journal › « Accueil » : page d'accueil de l'Assistant IA + en-tête de « Paramètres » (Tokens, Optimisations) ----------
(() => {
  const ech = t => String(t ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const nb = n => n >= 1e9 ? (n / 1e9).toFixed(1).replace('.', ',') + ' G' : n >= 1e6 ? (n / 1e6).toFixed(1).replace('.', ',') + ' M' : n >= 1e3 ? Math.round(n / 1e3) + ' k' : String(n);
  const TEINTES = [['#ff7a59', '#ff3d77'], ['#7c5cff', '#3d8bff'], ['#00c2a8', '#3d8bff'], ['#ffb340', '#ff6d5a'], ['#c06cff', '#ff5ca8'], ['#38d39f', '#00a3ff']];
  const ICONES = {
    equipe: '<circle cx="6" cy="6" r="3"/><circle cx="18" cy="6" r="3"/><circle cx="12" cy="18" r="3"/><path d="M8.5 7.5l2.5 8M15.5 7.5l-2.5 8M9 6h6"/>',
    direct: '<circle cx="12" cy="12" r="4"/><path d="M5.6 5.6a9 9 0 0 0 0 12.8M18.4 5.6a9 9 0 0 1 0 12.8"/>',
    skills: '<path d="M12 2l2.4 7.4H22l-6.2 4.5 2.4 7.4L12 16.8l-6.2 4.5 2.4-7.4L2 9.4h7.6z"/>',
    claude: '<path d="M12 2.5v19M2.5 12h19M5.3 5.3l13.4 13.4M18.7 5.3 5.3 18.7"/>',
    tel: '<rect x="7" y="2" width="10" height="20" rx="2"/><path d="M11 18h2"/>',
    param: '<path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12"/><circle cx="16" cy="6" r="2"/><circle cx="10" cy="12" r="2"/><circle cx="18" cy="18" r="2"/>',
    nouveau: '<path d="M12 5v14M5 12h14"/>',
    liste: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
    fleche: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  };
  const svg = (k, c = '') => `<svg viewBox="0 0 24 24" class="ac-svg ${c}">${ICONES[k]}</svg>`;

  const STYLE = `<style id="ac-css">
  #jo-cote .jc-bas{margin-top:auto !important}
  #jo-cote .jc-tous[data-pj="accueil"]{margin-bottom:2px}
  .ac{max-width:1180px;margin:0 auto;padding:4px 4px 40px;display:flex;flex-direction:column;gap:26px;color:inherit}
  .ac-svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round;flex:none}
  .ac-hero{position:relative;overflow:hidden;border-radius:24px;padding:38px 40px 34px;background:#121216;border:1px solid rgba(255,255,255,.07);isolation:isolate}
  .ac-hero::before,.ac-hero::after{content:'';position:absolute;z-index:-1;border-radius:50%;filter:blur(60px);opacity:.55;animation:acflotte 14s ease-in-out infinite alternate}
  .ac-hero::before{width:420px;height:420px;left:-120px;top:-200px;background:radial-gradient(circle,#ff6d5a,transparent 65%)}
  .ac-hero::after{width:520px;height:520px;right:-160px;top:-160px;background:radial-gradient(circle,#7c5cff,transparent 65%);animation-delay:-7s}
  @keyframes acflotte{to{transform:translate(60px,40px) scale(1.12)}}
  .ac-grille{position:absolute;inset:0;z-index:-1;background-image:radial-gradient(circle,rgba(255,255,255,.09) 1px,transparent 1.2px);background-size:22px 22px;mask-image:linear-gradient(180deg,#000,transparent 85%)}
  .ac-date{font-size:12.5px;letter-spacing:.08em;text-transform:uppercase;color:rgba(255,255,255,.55)}
  .ac-hero h1{margin:10px 0 6px;font-size:38px;line-height:1.1;font-weight:750;letter-spacing:-.02em;color:#fff}
  .ac-hero h1 span{background:linear-gradient(90deg,#ff8a65,#ff5c8a 45%,#9b7bff);-webkit-background-clip:text;background-clip:text;color:transparent}
  .ac-hero p{margin:0;max-width:620px;font-size:15px;line-height:1.55;color:rgba(255,255,255,.72)}
  .ac-actions{display:flex;flex-wrap:wrap;gap:10px;margin-top:24px}
  .ac-actions button{display:flex;align-items:center;gap:9px;height:42px;padding:0 18px;border-radius:12px;font:inherit;font-size:13.5px;font-weight:600;cursor:pointer;color:#fff;border:1px solid rgba(255,255,255,.14);background:rgba(255,255,255,.07);backdrop-filter:blur(8px);transition:transform .15s,background .15s}
  .ac-actions button:hover{transform:translateY(-1px);background:rgba(255,255,255,.13)}
  .ac-actions button.fort{border:0;background:linear-gradient(135deg,#ff6d5a,#ff3d77);box-shadow:0 8px 24px rgba(255,77,100,.35)}
  .ac-etats{position:absolute;right:28px;top:26px;display:flex;flex-direction:column;gap:6px;align-items:flex-end}
  .ac-pastille{display:flex;align-items:center;gap:7px;font-size:12px;padding:5px 11px;border-radius:20px;background:rgba(0,0,0,.35);border:1px solid rgba(255,255,255,.09);color:rgba(255,255,255,.8);cursor:pointer}
  .ac-pastille i{width:7px;height:7px;border-radius:50%;background:#8e8e93}.ac-pastille i.ok{background:#30d158;box-shadow:0 0 8px #30d158}.ac-pastille i.att{background:#ff9f0a}
  .ac-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px}
  .ac-stat{position:relative;overflow:hidden;padding:18px 18px 16px;border-radius:18px;background:rgba(127,127,127,.07);border:1px solid rgba(127,127,127,.14)}
  .ac-stat small{display:flex;align-items:center;gap:7px;font-size:12px;color:rgba(160,160,170,1)}.ac-stat small .ac-svg{width:15px;height:15px;color:var(--c)}
  .ac-stat b{display:block;margin-top:8px;font-size:30px;font-weight:750;letter-spacing:-.02em;font-variant-numeric:tabular-nums}
  .ac-stat em{font-style:normal;font-size:12px;color:rgba(160,160,170,1)}
  .ac-stat svg.ac-courbe{position:absolute;right:0;bottom:0;width:58%;height:56px;opacity:.9}
  .ac-titre{display:flex;align-items:baseline;gap:12px;margin:0 0 -12px}.ac-titre h2{margin:0;font-size:17px;font-weight:700}.ac-titre button{margin-left:auto;border:0;background:none;color:#ff8a65;font:inherit;font-size:12.5px;cursor:pointer}
  .ac-projets{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px}
  .ac-pj{position:relative;display:flex;flex-direction:column;gap:10px;text-align:left;padding:18px;border-radius:18px;cursor:pointer;font:inherit;color:inherit;background:rgba(127,127,127,.06);border:1px solid rgba(127,127,127,.14);transition:transform .18s,border-color .18s,box-shadow .18s}
  .ac-pj:hover{transform:translateY(-3px);border-color:rgba(255,138,101,.45);box-shadow:0 14px 30px rgba(0,0,0,.3)}
  .ac-pj-haut{display:flex;align-items:center;gap:12px}.ac-pj-l{width:42px;height:42px;border-radius:13px;display:grid;place-items:center;font-weight:800;font-size:18px;color:#fff;background:linear-gradient(135deg,var(--a),var(--b));box-shadow:0 6px 16px color-mix(in srgb,var(--b) 40%,transparent);flex:none}
  .ac-pj-haut div{min-width:0}.ac-pj-haut b{display:block;font-size:15px}.ac-pj-haut small{font-size:11.5px;color:rgba(160,160,170,1)}
  .ac-pj p{margin:0;font-size:12.5px;line-height:1.5;color:rgba(170,170,180,1);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
  .ac-pj-der{font-size:12px;padding:8px 10px;border-radius:10px;background:rgba(127,127,127,.08);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .ac-pj-der i{font-style:normal;color:rgba(160,160,170,1)}
  .ac-pj-barre{height:4px;border-radius:2px;background:rgba(127,127,127,.15);overflow:hidden}.ac-pj-barre i{display:block;height:100%;background:linear-gradient(90deg,var(--a),var(--b))}
  .ac-bas{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:22px}
  @media (max-width:900px){.ac-bas{grid-template-columns:1fr}.ac-etats{position:static;align-items:flex-start;margin-bottom:14px}}
  .ac-raccourcis{display:grid;grid-template-columns:repeat(2,1fr);gap:10px;margin-top:14px}
  .ac-rac{display:flex;align-items:center;gap:13px;padding:14px;border-radius:16px;cursor:pointer;text-align:left;font:inherit;color:inherit;background:rgba(127,127,127,.06);border:1px solid rgba(127,127,127,.14);transition:background .15s,border-color .15s}
  .ac-rac:hover{background:rgba(127,127,127,.12);border-color:rgba(127,127,127,.3)}
  .ac-rac>span:first-child{width:40px;height:40px;border-radius:12px;display:grid;place-items:center;color:#fff;background:linear-gradient(135deg,var(--a),var(--b));flex:none}
  .ac-rac b{display:block;font-size:13.5px}.ac-rac small{display:block;font-size:11.5px;color:rgba(160,160,170,1);margin-top:2px;line-height:1.35}
  .ac-fil{margin-top:14px;display:flex;flex-direction:column;border-radius:18px;background:rgba(127,127,127,.05);border:1px solid rgba(127,127,127,.14);padding:6px}
  .ac-ev{display:flex;gap:12px;align-items:flex-start;padding:10px 12px;border-radius:12px;cursor:pointer;text-align:left;border:0;background:none;font:inherit;color:inherit}.ac-ev:hover{background:rgba(127,127,127,.09)}
  .ac-ev>i{width:9px;height:9px;border-radius:50%;margin-top:5px;flex:none;background:var(--c);box-shadow:0 0 0 4px color-mix(in srgb,var(--c) 18%,transparent)}
  .ac-ev div{flex:1;min-width:0}.ac-ev b{display:block;font-size:13px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.ac-ev small{font-size:11.5px;color:rgba(160,160,170,1)}
  .ac-ev em{font-style:normal;font-size:11px;color:rgba(160,160,170,1);white-space:nowrap}
  .ac-ent{animation:acent .5s cubic-bezier(.2,.8,.2,1) both}@keyframes acent{from{opacity:0;transform:translateY(10px)}}
  .pa-tete{display:flex;align-items:center;gap:16px;flex-wrap:wrap;margin:2px 0 16px;padding-bottom:14px;border-bottom:1px solid rgba(127,127,127,.16)}
  .pa-tete h2{margin:0;font-size:19px;display:flex;align-items:center;gap:10px}.pa-tete h2 span{width:32px;height:32px;border-radius:10px;display:grid;place-items:center;color:#fff;background:linear-gradient(135deg,#7c5cff,#d97757)}
  .pa-onglets{display:flex;gap:2px;padding:3px;border-radius:11px;background:rgba(127,127,127,.1)}
  .pa-onglets button{border:0;background:none;font:inherit;font-size:13px;color:inherit;opacity:.7;padding:6px 14px;border-radius:8px;cursor:pointer}.pa-onglets button.on{opacity:1;background:rgba(127,127,127,.22)}
  /* tout l'accueil tient sur un écran, sans défiler */
  .ac{gap:14px;padding-bottom:8px;max-width:1400px}
  .ac-hero{padding:22px 30px 20px}.ac-hero h1{font-size:30px;margin:6px 0 4px}.ac-hero p{font-size:13.5px;line-height:1.45}.ac-actions{margin-top:14px}
  .ac-stat{padding:12px 16px 10px}.ac-stat svg.ac-courbe{height:40px}
  .ac-titre{margin:0 0 -6px}
  .ac-projets{grid-template-columns:repeat(4,minmax(0,1fr))}.ac-pj{padding:14px;gap:7px}
  .ac-raccourcis{grid-template-columns:repeat(3,1fr);gap:8px;margin-top:10px}.ac-rac{padding:10px}.ac-rac small{display:none}
  .ac-fil{margin-top:10px;padding:4px}.ac-ev{padding:7px 10px}
  @media (max-width:1100px){.ac-projets{grid-template-columns:repeat(2,minmax(0,1fr))}}
  </style>`;

  if (!document.getElementById('ac-css')) document.head.insertAdjacentHTML('beforeend', STYLE);   // barre de gauche dès le départ
  const quand = d => {
    if (!d) return '';
    const t = new Date(String(d).replace(' ', 'T')), s = (Date.now() - t) / 1000;
    if (isNaN(s)) return '';
    if (s < 3600) return 'il y a ' + Math.max(1, Math.round(s / 60)) + ' min';
    if (s < 86400) return 'il y a ' + Math.round(s / 3600) + ' h';
    if (s < 172800) return 'hier';
    if (s < 604800) return 'il y a ' + Math.round(s / 86400) + ' jours';
    return t.toLocaleDateString('fr-FR', { day: 'numeric', month: 'short' });
  };
  const COULEUR_TYPE = { realisation: '#30d158', bug: '#ff453a', image: '#5aa9ff', encours: '#ff9f0a' };
  const NOM_TYPE = { realisation: 'Réalisation', bug: 'Souci réglé', image: 'Image', encours: 'En cours' };
  const courbe = (vals, c) => {
    if (!vals.length || !Math.max(...vals)) return '';
    const m = Math.max(...vals), w = 100, h = 40, pas = w / Math.max(1, vals.length - 1);
    const pts = vals.map((v, i) => [i * pas, h - 4 - (v / m) * (h - 8)]);
    const d = pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ',' + p[1].toFixed(1)).join('');
    return `<svg class="ac-courbe" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none"><defs><linearGradient id="acg" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="${c}" stop-opacity=".35"/><stop offset="1" stop-color="${c}" stop-opacity="0"/></linearGradient></defs><path d="${d}L${w},${h}L0,${h}Z" fill="url(#acg)"/><path d="${d}" fill="none" stroke="${c}" stroke-width="1.6" vector-effect="non-scaling-stroke"/></svg>`;
  };

  let extra = { eq: null, tk: null }, demande = 0;
  window.accueilDessiner = async (L, liste) => {
    if (!document.getElementById('ac-css')) document.head.insertAdjacentHTML('beforeend', STYLE);
    const n = ++demande;
    rendre(L, liste || []);
    const [eq, tk] = await Promise.all([fetch('/api/equipe').then(r => r.json()).catch(() => null), fetch('/api/tokens').then(r => r.json()).catch(() => null)]);
    if (n !== demande || !window.joPage || joPage() !== '__accueil') return;
    extra = { eq, tk }; rendre(L, liste || []);
  };

  function rendre(L, liste) {
    const h = new Date().getHours(), salut = h < 5 ? 'Bonne nuit' : h < 12 ? 'Bonjour' : h < 18 ? 'Bon après-midi' : 'Bonsoir';
    const date = new Date().toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
    const fiches = liste.flatMap(p => (p.fiches || []).map(f => ({ ...f, projet: p })));
    const derniere = p => (p.fiches || []).reduce((m, f) => (f.date || '') > (m?.date || '') ? f : m, null);
    const recents = [...liste].sort((a, b) => (derniere(b)?.date || b.date || '').localeCompare(derniere(a)?.date || a.date || '')).slice(0, 4);
    const maxF = Math.max(1, ...liste.map(p => (p.fiches || []).length));
    const conv = liste.reduce((s, p) => s + (p.conv || []).length, 0);
    const { eq, tk } = extra, nbIA = eq?.modeles?.length ?? '–', moteur = eq ? (eq.ollama.lance ? 'ok' : eq.ollama.installe ? 'att' : '') : '';
    const jours = (tk?.jours || []).slice(-14).map(j => j.poids || 0);
    const semaine = fiches.filter(f => (Date.now() - new Date(String(f.date).replace(' ', 'T'))) / 864e5 < 7).length;
    const evts = [...fiches].sort((a, b) => (b.date || '').localeCompare(a.date || '')).slice(0, 4);
    const teinte = i => TEINTES[i % TEINTES.length];
    const RAC = [
      ['equipe', 'Équipe d’IA', 'Fais travailler plusieurs IA ensemble', 1],
      ['direct', 'En direct', 'Ce que Claude fait en ce moment', 0],
      ['skills', 'Skills et connecteurs', 'Gmail, Drive, outils de Claude', 3],
      ['claude', 'Réglages de Claude', 'Modèle, comptes, préférences', 4],
      ['tel', 'Applis du téléphone', 'Installer et gérer les APK', 2],
      ['param', 'Paramètres', 'Tokens consommés, optimisations', 5],
    ];
    const html = `<div class="ac">
      <section class="ac-hero ac-ent"><div class="ac-grille"></div>
        <div class="ac-etats">
          <span class="ac-pastille" data-ac="equipe"><i class="${moteur}"></i>IA locales : ${moteur === 'ok' ? nbIA + ' prêtes' : moteur === 'att' ? 'démarrage…' : 'moteur arrêté'}</span>
          ${eq ? `<span class="ac-pastille" data-ac="equipe"><i class="${eq.equipe?.hors_ligne ? 'att' : 'ok'}"></i>${eq.equipe?.hors_ligne ? 'Équipe hors ligne' : 'Internet autorisé'}</span>` : ''}
        </div>
        <div class="ac-date">${ech(date)}</div>
        <h1>${salut}, <span>on construit quoi aujourd'hui ?</span></h1>
        <p>Tes ${liste.length} projets, ton équipe d'IA et Claude, tout au même endroit. Reprends un projet, lance une mission, ou commence quelque chose de nouveau.</p>
        <div class="ac-actions"><button class="fort" data-ac="nouveau">${svg('nouveau')}Nouveau projet</button><button data-ac="equipe">${svg('equipe')}Équipe d'IA</button><button data-ac="direct">${svg('direct')}En direct</button><button data-ac="liste">${svg('liste')}Tous les projets</button></div>
      </section>
      <section class="ac-stats">
        ${[['Projets', liste.length, `${liste.filter(p => (p.fiches || []).length).length} avec un journal`, '#ff7a59', 'liste', ''],
           ['Fiches du journal', nb(fiches.length), `+${semaine} cette semaine`, '#30d158', 'skills', ''],
           ['Conversations', conv, 'avec Claude', '#5aa9ff', 'direct', ''],
           ['Tokens aujourd\'hui', tk ? nb(tk.aujourdhui?.poids || 0) : '–', tk ? nb(tk.semaine?.poids || 0) + ' sur 7 jours' : 'chargement…', '#9b7bff', 'param', courbe(jours, '#9b7bff')]]
          .map(([t, v, e, c, ic, extraSvg], i) => `<div class="ac-stat ac-ent" style="--c:${c};animation-delay:${.05 + i * .05}s"><small>${svg(ic)}${t}</small><b>${v}</b><em>${e}</em>${extraSvg}</div>`).join('')}
      </section>
      <div class="ac-titre"><h2>Reprendre où tu en étais</h2><button data-ac="liste">Tous les projets →</button></div>
      <section class="ac-projets">${recents.map((p, i) => {
        const d = derniere(p), [a, b] = teinte(liste.indexOf(p));
        return `<button class="ac-pj ac-ent" data-ac-pj="${ech(p.id)}" style="--a:${a};--b:${b};animation-delay:${.1 + i * .05}s">
          <div class="ac-pj-haut"><span class="ac-pj-l">${ech((p.nom || '?')[0].toUpperCase())}</span><div><b>${ech(p.nom)}</b><small>${(p.fiches || []).length} fiches · ${ech(quand(d?.date) || p.choix?.Type || '')}</small></div></div>
          <p>${ech(p.objectif || '')}</p>
          ${d ? `<div class="ac-pj-der"><i>Dernière fiche :</i> ${ech(d.titre)}</div>` : ''}
          <div class="ac-pj-barre"><i style="width:${Math.max(6, (p.fiches || []).length / maxF * 100)}%"></i></div></button>`;
      }).join('')}</section>
      <div class="ac-bas">
        <section><div class="ac-titre" style="margin:0"><h2>Raccourcis</h2></div>
          <div class="ac-raccourcis">${RAC.map(([k, t, d, ti]) => { const [a, b] = teinte(ti); return `<button class="ac-rac" data-ac="${k}" style="--a:${a};--b:${b}"><span>${svg(k)}</span><span><b>${t}</b><small>${d}</small></span></button>`; }).join('')}</div></section>
        <section><div class="ac-titre" style="margin:0"><h2>Activité récente</h2></div>
          <div class="ac-fil">${evts.map(f => `<button class="ac-ev" data-ac-pj="${ech(f.projet.id)}" style="--c:${COULEUR_TYPE[f.type] || '#8e8e93'}"><i></i><div><b>${ech(f.titre)}</b><small>${ech(f.projet.nom)} · ${NOM_TYPE[f.type] || 'Note'}</small></div><em>${ech(quand(f.date))}</em></button>`).join('') || '<div class="ac-ev"><div><small>Rien pour l\'instant.</small></div></div>'}</div></section>
      </div>
    </div>`;
    if (L.dataset.ac !== html || !L.querySelector(':scope > .ac')) {
      const premier = !L.querySelector('.ac');
      L.innerHTML = html; L.dataset.ac = html;
      if (!premier) L.querySelectorAll('.ac-ent').forEach(e => e.classList.remove('ac-ent'));
    }
    if (!L.acBranche) {
      L.acBranche = true;
      L.addEventListener('click', e => {
        if (!L.querySelector('.ac')) return;
        const pj = e.target.closest('[data-ac-pj]'), b = e.target.closest('[data-ac]');
        if (pj) return joAller('projet', pj.dataset.acPj);
        if (b) return joAller(b.dataset.ac === 'param' ? (localStorage.getItem('pa-onglet') || 'tokens') : b.dataset.ac);
      });
    }
  }

  // ---------- Paramètres : un en-tête avec onglets au-dessus de « Tokens consommés » et « Optimisations » ----------
  function entete() {
    const L = document.getElementById('jo-liste'); if (!L || !window.joPage) return;
    const p = joPage(); if (!['__tokens', '__optim'].includes(p)) return;
    if (!document.getElementById('ac-css')) document.head.insertAdjacentHTML('beforeend', STYLE);
    const t = L.firstElementChild;
    if (t && t.classList.contains('pa-tete') && t.dataset.p === p) return;
    if (t && t.classList.contains('pa-tete')) t.remove();
    L.insertAdjacentHTML('afterbegin', `<div class="pa-tete" data-p="${p}"><h2><span>${svg('param')}</span>Paramètres</h2><div class="pa-onglets"><button data-pa="tokens" class="${p === '__tokens' ? 'on' : ''}">Tokens consommés</button><button data-pa="optim" class="${p === '__optim' ? 'on' : ''}">Optimisations</button></div></div>`);
  }
  const demarrer = () => {
    const L = document.getElementById('jo-liste'); if (!L || L.paBranche) return; L.paBranche = true;
    new MutationObserver(entete).observe(L, { childList: true });
    L.addEventListener('click', e => { const b = e.target.closest('[data-pa]'); if (b) { e.stopPropagation(); joAller(b.dataset.pa); } }, true);
  };
  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', demarrer); else demarrer();
})();
