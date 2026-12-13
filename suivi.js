// Équipe d'IA › onglets « Suivi et réglages » (suivi.py) et « Mode jeu » (mode_jeu.py). Appelés par equipe.js à chaque tour de boucle.
(() => {
  const ech = t => String(t ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const heure = t => new Date(t * 1000).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
  const jour = t => new Date(t * 1000).toLocaleDateString('fr-FR', { day: '2-digit', month: '2-digit' }) + ' ' + heure(t);
  const duree = s => s < 60 ? s + ' s' : Math.floor(s / 60) + ' min ' + String(s % 60).padStart(2, '0');
  const nb = v => String(v).replace('.', ',');
  const STYLE = `<style id="su-css">
  .su-prof{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
  .su-prof button{text-align:left;padding:14px 16px;border-radius:14px;background:#202024;border:1px solid #303036}.su-prof button:hover{border-color:#6a6a74}
  .su-prof button.on{border-color:var(--corail);background:#2b2220}.su-prof b{display:block;font-size:14px;margin-bottom:3px}.su-prof small{color:var(--doux);font-size:12px;line-height:1.4}
  .su-mes{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px}
  .su-col{display:flex;flex-direction:column;gap:8px;min-width:0}.su-col h4{margin:0;font-size:12.5px;font-weight:600;color:var(--doux)}
  .su-m{padding:10px 12px;border-radius:12px;background:#202024;border:1px solid #2c2c32;min-width:0}
  .su-m span{display:flex;align-items:center;gap:6px;font-size:11.5px;color:var(--doux)}.su-m i{width:7px;height:7px;border-radius:50%;background:#55555f;flex:none}
  .su-m b{display:block;font-size:16px;margin:2px 0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.su-m small{display:block;font-size:11px;line-height:1.35;color:#7f7f8a}
  .su-m.bien i{background:var(--vert)}.su-m.attention i{background:#ff9f0a}.su-m.mal i{background:#ff453a}.su-m.attention b{color:#ffb84d}.su-m.mal b{color:#ff7a70}
  .su-regs{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:14px;align-items:start}
  .su-g{border-radius:16px;background:#1d1d21;border:1px solid #303036;padding:6px 16px}.su-g h4{margin:10px 0 4px;font-size:13.5px}
  .su-r{display:flex;align-items:center;gap:12px;padding:10px 0;border-top:1px solid #2a2a30}.su-r>div{flex:1;min-width:0}.su-r b{display:block;font-size:13px;font-weight:500}.su-r small{color:var(--doux);font-size:11.5px;line-height:1.35;display:block}
  .su-r select{flex:none;max-width:165px;height:32px;border-radius:8px;background:#2a2a2f;border:1px solid #45454d;padding:0 8px;font-size:12.5px}.su-r.change b::after{content:' ·';color:var(--corail);font-weight:800}
  .su-ev{display:flex;gap:10px;padding:8px 0;border-top:1px solid #26262b;font-size:12.5px;line-height:1.45}.su-ev:first-child{border:0}.su-ev time{color:var(--doux);flex:none;width:76px}
  .su-ev i{width:8px;height:8px;border-radius:50%;margin-top:6px;background:#5b9bff;flex:none}.su-ev.lente i,.su-ev.alerte i{background:#ff9f0a}.su-ev.ajuste i{background:var(--violet)}.su-ev.lecon i{background:var(--vert)}
  .su-2{display:grid;grid-template-columns:1fr 1fr;gap:16px;align-items:start}.su-t{width:100%;border-collapse:collapse;font-size:12.5px}.su-t th{text-align:left;font-weight:500;color:var(--doux);padding:4px 8px 6px 0}.su-t td{padding:7px 8px 7px 0;border-top:1px solid #26262b}
  .su-tete{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.su-tete .eq-btn{margin-left:auto}
  .su-inter{display:flex;align-items:center;gap:14px;padding:18px 20px;border-radius:18px;background:#202024;border:1px solid #303036}.su-inter.on{border-color:var(--vert)}.su-inter>div{flex:1}.su-inter b{font-size:15px;display:block}.su-inter small{color:var(--doux);font-size:12.5px;line-height:1.5}
  .su-sw{width:44px;height:25px;border-radius:13px;background:#45454d;border:0;position:relative;flex:none;padding:0}.su-sw::after{content:'';position:absolute;top:3px;left:3px;width:19px;height:19px;border-radius:50%;background:#fff;transition:.15s}.su-sw.on{background:var(--vert)}.su-sw.on::after{left:22px}
  .su-av{padding:16px 18px;border-radius:16px;background:#202024;border:1px solid var(--corail)}.su-av div{display:flex;align-items:baseline;gap:10px}.su-av b{font-size:15px}.su-av small{color:var(--doux);font-size:12.5px;flex:1}.su-av strong{font-size:22px;font-variant-numeric:tabular-nums}
  .su-av p{margin:10px 0 0;height:10px;border-radius:6px;background:#111113;overflow:hidden}.su-av p i{display:block;height:100%;border-radius:6px;background:linear-gradient(90deg,var(--corail),var(--violet));transition:width .8s}
  .su-cons{font-size:11px;padding:2px 8px;border-radius:8px;background:#33292a;color:#ff9d92}.su-cons.g{background:#22302a;color:#7fd99a}
  @media(max-width:1000px){.su-mes{grid-template-columns:repeat(2,1fr)}.su-2,.su-prof{grid-template-columns:1fr}}
  </style>`;
  const css = () => { if (!document.getElementById('su-css')) document.head.insertAdjacentHTML('beforeend', STYLE); };
  const poser = (z, h) => { if (z && z.dataset.h !== h) { z.innerHTML = h; z.dataset.h = h; } };
  const groupes = l => { const g = {}; l.forEach(x => (g[x.groupe] = g[x.groupe] || []).push(x)); return Object.entries(g); };

  // ---------- Suivi et réglages ----------
  const PROFILS = [['rapide', 'Rapide', 'Réponses courtes, une IA plus légère prend la suite si ça rame.'], ['equilibre', 'Équilibré', 'Le réglage de départ, bon pour presque tout.'], ['soigne', 'Soigné', 'Réponses longues et relues. Compte deux fois plus de temps.']];
  let occupe = false;

  function suivi(z, s) {
    if (!s || s.erreur || !s.mesures) return;
    if (!z.querySelector('#su-mes')) {
      z.innerHTML = `<div class="su-av" id="su-av" hidden><div><b></b><small></small><strong></strong></div><p><i></i></p></div><section class="eq-sect"><h3>Réglage en un clic</h3><div class="su-prof" id="su-prof"></div></section>
        <section class="eq-sect"><h3>Le travail des IA en direct <span class="eq-chip">25 mesures</span></h3><div class="su-mes" id="su-mes"></div></section>
        <div class="su-2"><section class="eq-mem"><div class="su-tete"><b>Ce que les IA ont remarqué</b></div><div id="su-ev"></div></section>
          <section class="eq-mem"><div class="su-tete"><b>Vitesse de tes IA</b><button class="eq-btn" data-su="banc"></button></div><div id="su-ias"></div></section></div>
        <section class="eq-sect"><div class="su-tete"><h3>Réglages des IA <span class="eq-chip">25 réglages</span></h3><button class="eq-btn" data-su="defaut">Tout remettre comme au début</button></div><p>Un changement compte dès la prochaine réponse. Un point orange marque ce que tu as changé.</p><div class="su-regs" id="su-regs"></div></section>
        <section class="eq-mem"><div class="su-tete"><b>Dernières missions</b></div><div id="su-mis"></div></section>`;
    }
    const av = z.querySelector('#su-av'), a = s.avance; av.hidden = !a;
    if (a) { av.querySelector('b').textContent = a.titre; av.querySelector('small').textContent = a.detail; av.querySelector('strong').textContent = a.pct + ' %'; av.querySelector('i').style.width = a.pct + '%'; }
    poser(z.querySelector('#su-prof'), PROFILS.map(([k, n, d]) => `<button data-su-profil="${k}" class="${s.profil === k ? 'on' : ''}"><b>${n}</b><small>${d}</small></button>`).join(''));
    poser(z.querySelector('#su-mes'), groupes(s.mesures).map(([g, l]) => `<div class="su-col"><h4>${ech(g)}</h4>${l.map(m => `<div class="su-m ${m.etat}"><span><i></i>${ech(m.nom)}</span><b title="${ech(m.valeur)}">${ech(m.valeur)}</b><small>${ech(m.aide)}</small></div>`).join('')}</div>`).join(''));
    poser(z.querySelector('#su-ev'), s.evenements.length ? s.evenements.slice(0, 12).map(e => `<div class="su-ev ${e.genre}"><i></i><time>${jour(e.t)}</time><span>${ech(e.texte)}</span></div>`).join('') : '<small style="color:var(--doux)">Rien pour l\'instant. Dès qu\'une IA se trouve lente, manque de mémoire ou s\'adapte, c\'est écrit ici.</small>');
    const b = s.banc, bt = z.querySelector('[data-su="banc"]');
    const t = b.actif ? `Arrêter l'essai (${b.fait} sur ${b.total || '?'})` : 'Essayer la vitesse';
    if (bt.textContent !== t) bt.textContent = t;
    bt.disabled = s.eteintes; bt.title = s.eteintes ? 'Les IA sont éteintes' : '';
    const tab = s.ias.length ? `<table class="su-t"><tr><th>IA</th><th>Vitesse</th><th>Démarrage</th><th>Mémoire prise</th></tr>${s.ias.map(i => `<tr><td>${ech(i.court)}${i.niveau ? ' <span class="su-cons">réponses raccourcies</span>' : ''}</td><td>${i.mots ? nb(i.mots) + ' mots/s' : 'pas essayée'}</td><td>${i.charge ? Math.round(i.charge) + ' s' : ''}</td><td>${i.ram ? nb(i.ram) + ' Go' : 'environ ' + Math.round(i.taille) + ' Go'}</td></tr>`).join('')}</table>`
      : '<small style="color:var(--doux)">Le moteur des IA est arrêté.</small>';
    poser(z.querySelector('#su-ias'), (b.actif ? `<p>Essai de ${ech(b.modele)}…</p>` : '') + tab);
    poser(z.querySelector('#su-mis'), s.missions.length ? `<table class="su-t"><tr><th>Quand</th><th>Mission</th><th>Résultat</th><th>Durée</th><th>Vitesse</th><th>Mémoire au plus bas</th><th>Ralentissements</th></tr>${s.missions.map(m => `<tr><td>${jour(m.t)}</td><td>${ech(m.texte.slice(0, 60))}</td><td>${ech(m.etat)}</td><td>${duree(m.duree)}</td><td>${m.mots ? nb(m.mots) + ' mots/s' : ''}</td><td>${m.ram_min != null ? nb(m.ram_min) + ' Go' : ''}</td><td>${m.lenteurs}</td></tr>`).join('')}</table>` : '<small style="color:var(--doux)">Aucune mission depuis la création du suivi.</small>');
    const rg = z.querySelector('#su-regs');          // pas redessiné pendant qu'une liste est ouverte
    if (!rg.contains(document.activeElement)) poser(rg, groupes(s.definitions).map(([g, l]) => `<div class="su-g"><h4>${ech(g)}</h4>${l.map(d => `<label class="su-r${s.reglages[d.cle] !== d.defaut ? ' change' : ''}"><div><b>${ech(d.nom)}</b><small>${ech(d.aide)}</small></div><select data-su-reg="${d.cle}">${d.choix.map(([v, n]) => `<option value="${v}"${v === s.reglages[d.cle] ? ' selected' : ''}>${ech(n)}</option>`).join('')}</select></label>`).join('')}</div>`).join(''));
  }

  window.suiviDessiner = async (z, post) => {
    css();
    const faire = async c => { const s = await post(c); if (s.erreur) alert(s.erreur); suivi(z, s.erreur ? await post({ action: 'suivi' }) : s); };
    if (!z.dataset.pret) {
      z.dataset.pret = 1;
      z.addEventListener('change', async e => { const k = e.target.dataset.suReg; if (!k) return; e.stopPropagation(); const v = e.target.value; e.target.blur(); await faire({ action: 'suivi_regler', cle: k, valeur: v }); });
      z.addEventListener('click', async e => {
        const b = e.target.closest('button'); if (!b) return; e.stopPropagation();
        if (b.dataset.suProfil) return faire({ action: 'suivi_profil', nom: b.dataset.suProfil });
        if (b.dataset.su === 'defaut') { if (confirm('Remettre les 25 réglages comme au début ?')) faire({ action: 'suivi_defaut' }); return; }
        if (b.dataset.su === 'banc') return faire({ action: /Arrêter/.test(b.textContent) ? 'suivi_banc_stop' : 'suivi_banc' });
      });
    }
    if (occupe) return;
    occupe = true;
    try { suivi(z, await post({ action: 'suivi' })); } finally { occupe = false; }
    clearTimeout(z.minuteur);                        // un essai ou une mission avance : on regarde plus souvent que la boucle de la page
    if (z.offsetParent && /Arrêter/.test(z.querySelector('[data-su="banc"]')?.textContent || '')) z.minuteur = setTimeout(() => window.suiviDessiner(z, post), 2000);
  };

  // ---------- Mode jeu ----------
  const sw = (on, d) => `<button class="su-sw${on ? ' on' : ''}" ${d} role="switch" aria-checked="${!!on}"></button>`;
  function jeu(z, s) {
    if (!s || s.erreur || !s.reglages) return;
    const r = s.reglages, m = s.maintenant || {}, l = s.ralentis;
    const etat = !r.actif ? 'Coupé. Active-le : il surveille tout seul, même quand l\'Assistant IA est fermé.'
      : !s.veille ? 'Démarrage…'
      : m.actif ? `En marche pour <b style="display:inline;font-size:inherit">${ech(m.nom)}</b> depuis ${heure(m.depuis)}. ${l.length ? `Au ralenti : ${l.map(ech).join(', ')}.` : ''}${m.rendu ? ` Mémoire rendue : ${nb((m.rendu / 1024).toFixed(1))} Go.` : ''}`
      : 'Il attend que tu ouvres un jeu ou un gros logiciel.';
    const opt = (k, n, d) => `<div class="su-r"><div><b>${n}</b><small>${d}</small></div>${sw(r[k], `data-jeu="${k}"`)}</div>`;
    const dm = s.demarrage;
    poser(z, `<div class="su-inter${r.actif ? ' on' : ''}"><div><b>Mode jeu</b><small>${etat}</small></div>${sw(r.actif, 'data-jeu="actif"')}</div>
      <section class="eq-sect"><h3>Ce qu'il fait</h3><p>Quand tu ouvres un jeu ou un gros logiciel, les IA se mettent en pause (jeu) et les programmes choisis plus bas passent au ralenti. Dès que tu fermes, tout reprend comme avant. Rien n'est fermé, et il ne touche jamais au jeu, à Windows, à l'antivirus, aux anti-triche, au VPN, au son, à Discord ni à Steam.</p>
        <div class="su-g">${opt('logiciels', 'Aussi pour les gros logiciels', 'SolidWorks, Blender, Fusion, Photoshop, logiciels d\'impression 3D, montage vidéo.')}${opt('memoire', 'Rendre la mémoire', 'Les programmes au ralenti rendent la mémoire qu\'ils n\'utilisent pas.')}${r.actif ? opt('demarrage', 'Démarrer avec Windows', 'Pour qu\'il marche sans ouvrir l\'Assistant IA.') : ''}</div></section>
      <div class="su-2"><section class="eq-mem"><div class="su-tete"><b>Programmes à ralentir pendant un jeu</b><small style="color:var(--doux)">${nb(s.memoire[0])} Go libres</small></div><div>${s.programmes.map(p => `<div class="su-r"><div><b>${ech(p.nom)}</b><small>${p.mo >= 1024 ? nb((p.mo / 1024).toFixed(1)) + ' Go' : p.mo + ' Mo'} de mémoire</small></div>${sw(p.ralentir, `data-jeu-p="${ech(p.cle)}"`)}</div>`).join('')}</div></section>
        <section class="eq-mem"><div class="su-tete"><b>Ce qui se lance avec Windows</b></div><p>Couper ici ne désinstalle rien : le programme s'ouvrira quand tu cliqueras dessus.</p><div>${dm.map((p, i) => `<div class="su-r"><div><b>${ech(p.nom)}</b>${p.conseil === 'couper' && p.allume ? '<span class="su-cons">inutile au démarrage</span>' : p.conseil === 'garder' ? '<span class="su-cons g">à garder si tu t\'en sers</span>' : ''}</div>${sw(p.allume, `data-jeu-d="${i}"`)}</div>`).join('')}</div></section></div>`);
    z.demarrage = dm;
  }
  window.jeuDessiner = async (z, post) => {
    css();
    const faire = async c => { const s = await post(c); if (s.erreur) alert(s.erreur); jeu(z, s.erreur ? await post({ action: 'jeu' }) : s); };
    if (!z.dataset.pret) {
      z.dataset.pret = 1;
      z.addEventListener('click', async e => {
        const b = e.target.closest('button'); if (!b) return; e.stopPropagation();
        const v = !b.classList.contains('on'); b.classList.toggle('on', v);
        if (b.dataset.jeu) return faire({ action: 'jeu_regler', cle: b.dataset.jeu, valeur: v });
        if (b.dataset.jeuP) return faire({ action: 'jeu_choix', cle: b.dataset.jeuP, valeur: v });
        if (b.dataset.jeuD) { const p = z.demarrage[+b.dataset.jeuD]; return faire({ action: 'jeu_demarrage', sous: p.sous, cle: p.cle, valeur: v }); }
      });
    }
    jeu(z, await post({ action: 'jeu' }));
  };
})();
