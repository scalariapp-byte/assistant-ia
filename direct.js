// ---------- Journal › « En direct » : ce que Claude fait, raconté en temps réel (données : /api/direct, serveur.py) ----------
// Le serveur garde les événements de chaque demande (textes, actions, résultats) ; ici on les analyse sans IA (gratuit) :
// une phrase par action, les problèmes et leurs solutions, des tableaux et des schémas. On peut aussi parler à Claude d'ici.
(() => {
  const ech = t => String(t ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const md = t => (typeof markdown === 'function' ? markdown(t) : `<p>${ech(t)}</p>`);
  const nomF = f => String(f || '').split('/').pop();
  const duree = s => { s = Math.max(0, Math.round(s)); return s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, '0')}`; };
  let L = null, vusCote = 0, quota = {}, tid = '', n = 0, evs = [], tache = null, liste = [], minuteur = null, file = [], ouverts = new Set(), envoiEnCours = false, questions = [], choix = {}, brouillon = '';

  // Catégories d'actions (= étapes du schéma)
  const CATS = {
    comprendre: { nom: 'Comprendre', ic: '🔎', c: '#0a84ff' },
    sauver: { nom: 'Sauvegarder', ic: '🛟', c: '#8e8e93' },
    modifier: { nom: 'Modifier', ic: '✏️', c: '#d97757' },
    verifier: { nom: 'Vérifier', ic: '🧪', c: '#3ecf74' },
    noter: { nom: 'Noter au journal', ic: '📒', c: '#b58cff' },
  };
  const ORDRE = ['comprendre', 'sauver', 'modifier', 'verifier', 'noter'];
  const FICH = /(?:~|\/)?[\w.\-\/~]*\w\.(?:py|js|html|css|json|sh|md|txt|conf|desktop|service|png|jpg|webp)\b/g;

  // Une action -> catégorie, phrase en français, fichiers concernés
  function decrire(o) {
    const e = o.entree || {}, nom = o.nom || '';
    if (nom === 'Read') return { cat: 'comprendre', phrase: `Je lis <code>${ech(nomF(e.file_path))}</code>${e.offset ? ` (à partir de la ligne ${e.offset})` : ''}`, fichiers: [[e.file_path, 'lu']] };
    if (nom === 'Edit') {
      const a = String(e.old_string || '').split('\n').length, b = String(e.new_string || '').split('\n').length;
      return { cat: 'modifier', phrase: `Je modifie <code>${ech(nomF(e.file_path))}</code> : ${a} ligne${a > 1 ? 's' : ''} remplacée${a > 1 ? 's' : ''} par ${b}`, fichiers: [[e.file_path, 'modifié']], diff: [e.old_string, e.new_string] };
    }
    if (nom === 'Write') { const k = String(e.content || '').split('\n').length; return { cat: 'modifier', phrase: `J'écris le fichier <code>${ech(nomF(e.file_path))}</code> (${k} lignes)`, fichiers: [[e.file_path, 'modifié']], code: e.content }; }
    if (nom === 'WebSearch') return { cat: 'comprendre', phrase: `L'app cherche sur le web à ma place (je suis en pause) : « ${ech(e.query)} »`, fichiers: [] };
    if (nom === 'WebFetch') return { cat: 'comprendre', phrase: `Je lis la page web ${ech(e.url)}`, fichiers: [] };
    if (nom === 'Bash') {
      const c = String(e.command || ''), d = e.description ? ech(e.description) : '';
      const fs = [...new Set((c.match(FICH) || []).filter(f => !/^\.\w+$/.test(f)))].slice(0, 6);
      let cat = 'comprendre', act = 'lu';
      if (/journal\.py ajoute/.test(c)) cat = 'noter';
      else if (/accueil-sauvegardes/.test(c)) { cat = 'sauver'; act = 'sauvegardé'; }
      else if (/relancer-apres|py_compile|node (-e|--check)|curl |pytest|unittest|\btest\b|python3 -c/.test(c) && !/sed -i|<<\s*'?EOF/.test(c)) { cat = 'verifier'; act = 'vérifié'; }
      else {
        // Pas de « modifié » pour les sorties jetables (/tmp, /dev/null) ni pour un script Python qui ne fait que lire
        // (le texte entre guillemets est ignoré : un « > » dans un motif grep n'est pas une écriture)
        const net = c.replace(/'[^'\n]*'|"(?:\\.|[^"\\\n])*"/g, "''").replace(/(\d|&)?>>?\s*\/(dev\/null|tmp\/)\S*/g, '');
        const pyLecture = /python3?[^\n]*<<\s*'?EOF/.test(c) && !/open\([^)]*,\s*['"][wax]b?\+?['"]|\.write(_text|_bytes)?\(|os\.(remove|rename|replace)|shutil\./.test(c);
        if (/sed -i|>\s*[\w~\/']|\btee |\bcp |\bmv |\brm |\bmkdir\b|\bchmod\b|pip install|\bapt(-get)? /.test(net) || (/<<\s*'?EOF/.test(c) && !pyLecture)) { cat = 'modifier'; act = 'modifié'; }
      }
      const phrase = d || ({ comprendre: 'Je regarde le code', sauver: 'Je fais une sauvegarde', modifier: 'Je modifie des fichiers', verifier: 'Je vérifie que ça marche', noter: "J'écris une fiche dans le journal" })[cat];
      return { cat, phrase: phrase + (fs.length ? ` <small>(${fs.map(f => `<code>${ech(nomF(f))}</code>`).join(', ')})</small>` : ''), fichiers: fs.map(f => [f, act === 'modifié' && /^\/tmp\//.test(f) ? 'lu' : act]), code: c };
    }
    return { cat: 'comprendre', phrase: `J'utilise l'outil ${ech(nom)}`, fichiers: [], code: JSON.stringify(e, null, 1) };
  }

  // Tous les événements -> étapes, problèmes / solutions, fichiers, textes de Claude
  function analyser() {
    const etapes = [], parId = {}, textes = [], problemes = [], fichiers = new Map();
    let bilan = null, annonce = '';
    for (const ev of evs) {
      if (ev.k === 'texte' && /^\s*→/.test(ev.t)) { annonce = ev.t.replace(/^\s*→\s*/, '').trim(); continue; }
      if (ev.k === 'outil') { const s = { ...decrire(ev), id: ev.id, h: ev.h, nom: ev.nom, etat: 'encours', i: etapes.length }; if (annonce) { s.phrase = `${ech(annonce)} <small>(${s.phrase})</small>`; annonce = ''; } parId[ev.id] = s; etapes.push(s); }
      else if (ev.k === 'res' && parId[ev.id]) {
        const s = parId[ev.id]; s.res = ev.r; s.hFin = ev.h;
        s.etat = (ev.err && !/\[APP\]/.test(ev.r || '')) || /Traceback \(most recent|SyntaxError|AssertionError|No such file or directory|command not found/.test(ev.r || '') ? 'erreur' : 'ok';
      }
      else if (ev.k === 'texte') { textes.push(ev); etapes.push({ texte: ev.t, h: ev.h, i: etapes.length }); }
      else if (ev.k === 'verif') etapes.push({ verif: ev, texte: ev.ok ? `✅ **Vérification auto** : \`${ev.f.split('/').pop()}\` sans erreur` : `❌ **Vérification auto** : \`${ev.f.split('/').pop()}\` — ${ev.m}`, h: ev.h, i: etapes.length });
      else if (ev.k === 'bilan') bilan = ev;
    }
    // un échec = un problème ; la solution = la prochaine action réussie du même genre (ou sur le même fichier)
    const actions = etapes.filter(s => !s.texte);
    actions.forEach((s, k) => {
      for (const [f, a] of s.fichiers) { if (!f) continue; const x = fichiers.get(f) || { lu: 0, modifie: 0, autre: new Set() }; if (a === 'lu') x.lu++; else if (a === 'modifié') x.modifie++; else x.autre.add(a); fichiers.set(f, x); }
      if (s.etat !== 'erreur') return;
      const err = (s.res || '').split('\n').find(l => /error|erreur|exception|no such|not found|denied|exit code|échec/i.test(l)) || (s.res || '').split('\n')[0] || 'Échec';
      const fs = s.fichiers.map(x => x[0]);
      const sol = actions.slice(k + 1).find(t => t.etat === 'ok' && (t.cat === s.cat || t.fichiers.some(x => fs.includes(x[0]))));
      problemes.push({ etape: s, err: err.slice(0, 220), solution: sol });
      s.probleme = problemes.length; if (sol) sol.solution = (sol.solution || []).concat(problemes.length);
    });
    // « Problème : … / Solution : … » écrits par Claude lui-même
    for (const t of textes) {
      const p = t.t.match(/Probl[èe]me\s*:\s*([^\n]+)/i), so = t.t.match(/Solution\s*:\s*([^\n]+)/i);
      // même problème que l'échec juste avant : on garde les mots de Claude au lieu d'en compter deux
      const lie = p && [...problemes].reverse().find(x => !x.dit && !x.explication && x.etape.hFin <= t.h && t.h - x.etape.hFin < 90);
      if (lie) { lie.explication = p[1]; if (so) lie.solutionTexte = so[1]; }
      else if (p) problemes.push({ dit: true, err: p[1], solutionTexte: so && so[1], h: t.h });
      else if (so) { const der = [...problemes].reverse().find(x => !x.solution && !x.solutionTexte); if (der) der.solutionTexte = so[1]; }
    }
    return { etapes, actions, textes, problemes, fichiers, bilan };
  }

  // ---------- schémas ----------
  function schemaEtapes(a, fini) {
    const compte = c => a.actions.filter(s => s.cat === c).length;
    const der = a.actions[a.actions.length - 1], courant = !fini && der ? der.cat : '';
    const vus = ORDRE.filter(c => compte(c) || c === courant);
    const noeuds = (vus.length ? vus : ['comprendre']).map(c => `<div class="dx-noeud ${c === courant ? 'actif' : compte(c) ? 'fait' : ''}" style="--c:${CATS[c].c}">
        <b>${CATS[c].ic}</b><span>${CATS[c].nom}</span><i>${compte(c)} action${compte(c) > 1 ? 's' : ''}</i></div>`);
    noeuds.push(`<div class="dx-noeud ${fini ? 'fait fin' : ''}" style="--c:#30d158"><b>${fini ? '✅' : '⏳'}</b><span>${fini ? 'Terminé' : 'Pas fini'}</span><i>${fini ? '' : 'en cours…'}</i></div>`);
    return `<div class="dx-schema">${noeuds.join('<div class="dx-fleche"></div>')}</div>`;
  }

  // ---------- le texte rédigé en direct ----------
  function resume(a, fini, ecoule) {
    const lus = [...a.fichiers].filter(([, x]) => x.lu).length, mods = [...a.fichiers].filter(([, x]) => x.modifie);
    const pb = a.problemes.length, res = a.problemes.filter(p => p.solution || p.solutionTexte).length;
    const der = a.actions[a.actions.length - 1];
    let t = fini ? `Claude a terminé en <b>${duree(ecoule)}</b>` : `Claude travaille depuis <b>${duree(ecoule)}</b>`;
    t += a.actions.length ? '.' : ', il réfléchit à ta demande.';
    if (lus) t += ` Il a lu ${lus} fichier${lus > 1 ? 's' : ''}`;
    if (mods.length) t += `${lus ? ' et en' : ' Il en'} a modifié ${mods.length} (${mods.slice(0, 4).map(([f]) => `<code>${ech(nomF(f))}</code>`).join(', ')}${mods.length > 4 ? '…' : ''})`;
    if (lus || mods.length) t += '.';
    if (pb) t += ` Il a rencontré <b class="dx-rouge">${pb} problème${pb > 1 ? 's' : ''}</b>${res ? `, dont <b class="dx-vert">${res} résolu${res > 1 ? 's' : ''}</b>` : ''}.`;
    const dit = a.textes.length ? a.textes[a.textes.length - 1].t.replace(/^\s*→\s*/, '').trim() : '';
    if (!fini && dit) t += ` <br><span class="dx-maint">Claude : « ${ech(dit.length > 220 ? dit.slice(0, 220) + '…' : dit)} »</span>`;
    if (!fini) t += der && der.etat === 'encours' ? ` <br><span class="dx-maint">En ce moment : ${der.phrase}</span>` : ` <br><span class="dx-maint">En ce moment : ${ech((tache.phase || 'réfléchit').toLowerCase())}…</span>`;
    return t;
  }

  // Ce que l'app a constaté elle-même (indépendamment de ce que Claude écrit)
  function constat(a) {
    const ouverts = a.problemes.filter(p => !p.solution && !p.solutionTexte);
    const derV = new Map(); a.etapes.filter(s => s.verif).forEach(s => derV.set(s.verif.f, s.verif));
    const ko = [...derV.values()].filter(v => !v.ok);
    const err = a.bilan && a.bilan.err;
    if (!ouverts.length && !ko.length && !err) return '';
    return `<div class="dx-alerte"><b>Constaté par l'app :</b> ${[err ? 'Claude s\'est arrêté sur une erreur' : '',
      ouverts.length ? `${ouverts.length} problème${ouverts.length > 1 ? 's' : ''} sans solution` : '',
      ...ko.map(v => `<code>${ech(nomF(v.f))}</code> a encore une erreur (${ech(v.m)})`)].filter(Boolean).join(' · ')}</div>`;
  }

  function tableFichiers(a) {
    if (!a.fichiers.size) return '';
    return `<details class="dx-bloc dx-pli" data-k="fichiers" ${ouverts.has('fichiers') ? 'open' : ''}><summary class="dx-bt">Fichiers touchés (${a.fichiers.size})</summary><table class="dx-table"><tr><th>Fichier</th><th>Lu</th><th>Modifié</th><th>Autre</th></tr>${[...a.fichiers].map(([f, x]) =>
      `<tr><td title="${ech(f)}"><code>${ech(nomF(f))}</code></td><td>${x.lu ? '✓ ' + (x.lu > 1 ? '×' + x.lu : '') : ''}</td><td>${x.modifie ? `<b class="dx-orange">✎ ×${x.modifie}</b>` : ''}</td><td>${[...x.autre].join(', ')}</td></tr>`).join('')}</table></details>`;
  }
  function tableProblemes(a) {
    if (!a.problemes.length) return '';
    return `<div class="dx-bloc"><div class="dx-bt">Problèmes et solutions</div><table class="dx-table"><tr><th>#</th><th>Problème</th><th>Solution</th><th></th></tr>${a.problemes.map((p, i) => {
      const ok = p.solution || p.solutionTexte;
      return `<tr><td>${i + 1}</td><td>${p.dit ? ech(p.err) : `${p.explication ? `<b>${ech(p.explication)}</b><br>` : ''}${p.etape.phrase}<br><small class="dx-rouge">${ech(p.err)}</small>`}</td><td>${p.solutionTexte ? ech(p.solutionTexte) : p.solution ? p.solution.phrase : '<i>pas encore</i>'}</td><td>${ok ? '<b class="dx-vert">résolu</b>' : '<b class="dx-rouge">ouvert</b>'}</td></tr>`;
    }).join('')}</table></div>`;
  }
  function tableBilan(a, ecoule) {
    const b = a.bilan || {};
    const t = [['Fichiers modifiés', [...a.fichiers].filter(([, x]) => x.modifie).length], ['Problèmes', a.problemes.length], ['Tokens écrits', b.sortie ? b.sortie.toLocaleString('fr-FR') : '—']];
    return `<div class="dx-tuiles">${t.map(([k, v]) => `<div><b>${v}</b><span>${k}</span></div>`).join('')}</div>`;
  }
  function realise(a, debut, fin) {
    const ch = new Map(), n = c => a.actions.filter(s => s.cat === c).length, pl = (k, m) => `${k} ${m}${k > 1 ? 's' : ''}`;
    const lignes = (x, y) => { const A = String(x || '').split('\n'), B = String(y || '').split('\n'); return [B.filter(l => !A.includes(l)).length, A.filter(l => !B.includes(l)).length]; };
    const mods = a.actions.filter(s => s.diff || /^J'écris le fichier/.test(s.phrase));
    for (const s of mods) {
      const f = s.fichiers[0][0], x = ch.get(f) || { p: 0, m: 0, ou: new Set() }, [p, m] = s.diff ? lignes(...s.diff) : [String(s.code || '').split('\n').length, 0];
      x.p += p; x.m += m;
      for (const o of String(s.diff ? s.diff[1] : s.code).matchAll(/(?:function|def|class)\s+([\w$]+)|^\s*([.#][\w-]+)[^{\n]*\{/gm)) if (x.ou.size < 3) x.ou.add(o[1] || o[2]);
      ch.set(f, x);
    }
    for (const s of a.actions) if (s.cat === 'modifier' && !s.diff && !/^J'écris le fichier/.test(s.phrase) && s.etat !== 'erreur')
      for (const [f, act] of s.fichiers) if (act === 'modifié' && !ch.has(f)) ch.set(f, { p: 0, m: 0, ou: new Set(), cmd: true });
    const P = [...ch.values()].reduce((t, x) => t + x.p, 0), M = [...ch.values()].reduce((t, x) => t + x.m, 0), max = Math.max(1, ...[...ch.values()].map(x => x.p + x.m));
    const lus = [...a.fichiers].filter(([, x]) => x.lu).length, pb = a.problemes.length, res = a.problemes.filter(p => p.solution || p.solutionTexte).length;
    let t = ch.size ? `<b>${pl(ch.size, 'fichier')} modifié${ch.size > 1 ? 's' : ''}</b> (<b class="dx-vert">+${P}</b> / <b class="dx-rouge">−${M}</b> lignes)` : '<b>Aucun fichier modifié</b>';
    t += lus ? ` après lecture de ${pl(lus, 'fichier')}` : '';
    const va = a.etapes.filter(s => s.verif), vk = va.filter(s => !s.verif.ok).length;
    t += n('verifier') || va.length ? `, vérifié ${n('verifier') + va.length} fois${vk ? ` (<b class="dx-rouge">${vk} en erreur</b>)` : ''}` : ', sans vérification';
    t += n('noter') ? ', noté au journal' : '';
    t += pb ? `, <b class="dx-rouge">${pl(pb, 'problème')}</b> dont <b class="dx-vert">${res} résolu${res > 1 ? 's' : ''}</b>.` : ', sans problème.';
    const barres = [...ch].map(([f, x]) => `<div><code title="${ech(f)}">${ech(nomF(f))}</code><span class="dx-chg-barre"><i class="plus" style="width:${x.p / max * 100}%"></i><i class="moins" style="width:${x.m / max * 100}%"></i></span><small>${x.cmd ? 'modifié par une commande' : `<b class="dx-vert">+${x.p}</b> <b class="dx-rouge">−${x.m}</b>`}${x.ou.size ? ' · ' + [...x.ou].map(o => `<code>${ech(o)}</code>`).join(' ') : ''}</small></div>`).join('');
    return { phrase: t, barres: barres ? `<div class="dx-rt">Fichiers changés</div><div class="dx-chg">${barres}</div>` : '' };
  }

  // Consommation de l'abonnement : 5 h et semaine, et la part prise par cette demande
  function bandeauQuota() {
    const jauge = (titre, cle) => {
      const w = quota[cle];
      if (!w) return `<div class="dx-q"><div class="dx-q-haut"><span>${titre}</span><b>–</b></div></div>`;
      const passe = w.remise && w.remise * 1000 < Date.now(), p = passe ? 0 : w.pourcent;
      const c = p >= 90 ? '#ff453a' : p >= 70 ? '#ff9f0a' : '#30d158';
      return `<div class="dx-q"><div class="dx-q-haut"><span>${titre}</span><b style="color:${c}">${p} %</b></div></div>`;
    };
    const t = tache ? ((tache.fin || tache.maintenant + (tache.fin ? 0 : Date.now() / 1000 - tache.recu)) - tache.debut) : 0;
    return `<div class="dx-q dx-chrono"><div class="dx-q-haut"><span>${!tache ? 'Temps' : tache.fin ? 'Terminé en' : 'En cours depuis'}</span></div><b>${tache ? duree(t) : '–'}</b></div>` + jauge('Limite 5 h', 'cinq_heures') + jauge('Limite semaine', 'semaine');
  }

  const QCM = [
    { k: 'But', q: 'Que veux-tu faire ?', o: ['Ajouter quelque chose', 'Corriger un problème', "Changer l'apparence", 'Changer le fonctionnement', 'Retirer quelque chose'] },
    { k: 'Endroit', q: 'Où dans l\'app ?', o: ['Le bureau', "L'Assistant IA", 'Une autre app', "Toute l'app"] },
    { k: 'Ampleur', q: 'Jusqu\'où aller ?', o: ['Le plus petit changement possible', 'Un changement complet'] },
    { k: 'Si plusieurs façons', q: 'S\'il y a plusieurs façons de faire ?', o: ['Prendre la plus simple', 'Prendre la plus complète'] }
  ];
  const flou = m => !/Précisions :/.test(m) && (m.split(/\s+/).length < 6 || /\b(ça|ca|truc|machin|chose|mieux|améliore\w*|arrange\w*|refai\w*)\b/i.test(m));
  function questionnaire() {
    if (!brouillon) return '';
    questions = QCM;
    return `<div class="dx-bloc pj-q"><div class="dx-rt">Pour être sûr de bien comprendre « ${ech(brouillon)} »</div>${questions.map((x, i) => `<h3>${ech(x.q)}</h3><div class="pj-options multi">${x.o.map(o => `<button type="button" data-qz="${i}" class="${(choix[i] || []).includes(o) ? 'coche' : ''}">${ech(o)}</button>`).join('')}</div>`).join('')}
      <button type="button" class="fort" data-qz="ok">Envoyer mes réponses</button> <button type="button" data-qz="tel">Envoyer quand même</button> <small>Autre chose à préciser ? Écris-le en bas avant d'envoyer.</small></div>`;
  }
  function dessiner() {
    if (!L || !L.querySelector('.dx')) return;
    const fil = L.querySelector('.dx-fil');
    const enBas = L.scrollHeight - L.scrollTop - L.clientHeight < 60;
    (document.querySelector('#jo-cote .dx-quota') || {}).innerHTML = bandeauQuota();
    if (!tache) { fil.innerHTML = questionnaire() || `<div class="jo-vide">${selProjet ? `Pas encore de demande sur <b>${ech(nomProjet(selProjet))}</b>. Écris à Claude ci-dessous : tu verras ici tout ce qu'il fait, en direct.` : `Choisis un projet en haut, puis écris à Claude ci-dessous : tu verras ici tout ce qu'il fait, en direct.<br><small style="opacity:.6">Sans choix, la demande part sur ${ech(localStorage.getItem('cl-projet-nom') || "Écran d'accueil")}.</small>`}</div>`; return majSaisie(); }
    const fini = !!tache.fin, fin = fini ? tache.fin : tache.maintenant + (Date.now() / 1000 - tache.recu), a = analyser();
    const cote = `<aside class="dx-cote"><div class="dx-bt">Progression</div>${schemaEtapes(a, fini)}</aside>`;
    fil.innerHTML = `<div class="dx-main"><div class="dx-bloc dx-demande"><div class="dx-bt">Ta demande · ${new Date(tache.debut * 1000).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })}</div>${ech(tache.message)}</div>
      ${fini ? '' : `<div class="dx-bloc"><div class="dx-resume">${resume(a, fini, fin - tache.debut)}</div></div>`}
      ${fini ? (r => `<div class="dx-bloc dx-cr"><div class="dx-bt">Résultat${tache.phase === 'Interrompu' ? ` (demande coupée avant la fin)${tache.session ? ' <button type="button" onclick="directReprendre()">Reprendre</button>' : ''}` : ''}</div>
        <div class="dx-rt">En bref</div><p class="dx-phr">${r.phrase}</p>${tableBilan(a, fin - tache.debut)}${constat(a)}
        ${tache.reponse ? `<div class="dx-rt">Ce que Claude a fait</div><div class="dx-rep">${md(tache.reponse)}</div>` : ''}
        ${r.barres}</div>`)(realise(a, tache.debut, fin)) : ''}
      ${file.map(m => `<div class="dx-moi attente"><div class="dx-qui">En attente — envoyé dès que Claude a fini</div>${ech(m)}</div>`).join('')}${questionnaire()}</div>${cote}`;
    if (enBas) L.scrollTop = 1e9;
    majSaisie();
  }

  function majSaisie() {
    const occupe = typeof clEnCours !== 'undefined' && clEnCours;
    const b = L && L.querySelector('.dx-envoyer'); if (!b) return;
    b.textContent = occupe && !L.querySelector('.dx-texte').value.trim() ? 'Arrêter' : 'Envoyer';
    const p = document.getElementById('dx-pastille'); if (p) p.classList.toggle('on', !!(tache && !tache.fin));
  }

  // Plusieurs conversations (projets) en même temps : une pastille par projet (la plus récente devant), les autres dans « +N »,
  // et un menu discret pour revoir les demandes plus anciennes du projet choisi. Rien d'autre à l'écran.
  let selProjet = '', selId = '';           // projet suivi ('' = toujours la dernière demande) ; demande précise ('' = la plus récente du projet)
  const VISIBLES = 6;
  const nomProjet = id => (document.querySelector(`#jo-cote [data-id="${CSS.escape(String(id))}"] .jc-nom`) || {}).textContent || id;
  const heure = s => new Date(s * 1000).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
  function parProjet() {
    const m = new Map();
    for (const x of liste) { const g = m.get(x.projet) || { projet: x.projet, taches: [] }; g.taches.push(x); m.set(x.projet, g); }
    const ordre = [...document.querySelectorAll('#jo-cote button[data-id]:not([data-sous])')].map(b => b.dataset.id);
    for (const id of ordre) if (!m.has(id)) m.set(id, { projet: id, taches: [] });
    return [...m.values()].map(g => ({ ...g, der: g.taches[g.taches.length - 1], actif: g.taches.some(x => !x.fin) }))
      .sort((A, B) => (B.actif - A.actif) || ((B.der ? B.der.debut : 0) - (A.der ? A.der.debut : 0)) || (ordre.indexOf(A.projet) - ordre.indexOf(B.projet)));
  }
  function voulu() {
    if (selId) return selId;
    if (selProjet) { const t = liste.filter(x => x.projet === selProjet).pop(); return t ? t.id : ''; }
    return '';
  }
  function dessinerConvs() {
    const z = L && L.querySelector('.dx-convs'); if (!z) return;
    const gs = parProjet();
    const puce = g => g.actif ? '<b class="dx-pt"></b>' : g.der && g.der.phase === 'Interrompu' ? '<b class="dx-pt coupe"></b>' : '';
    const chip = g => `<button type="button" data-p="${ech(g.projet)}" class="${selProjet === g.projet ? 'actif' : ''}" title="${g.der ? ech(String(g.der.message).slice(0, 200)) : 'Pas encore de demande : choisis-le puis écris à Claude'}">${puce(g)}<span>${ech(nomProjet(g.projet))}</span>${g.der ? `<small>${g.actif ? 'en cours' : heure(g.der.debut)}</small>` : ''}</button>`;
    let vis = gs.slice(0, VISIBLES), reste = gs.slice(VISIBLES);
    const choisi = reste.find(g => g.projet === selProjet);      // le projet choisi reste toujours visible
    if (choisi) { vis = vis.slice(0, VISIBLES - 1).concat(choisi); reste = gs.filter(g => !vis.includes(g)); }
    const nbActifs = gs.filter(g => g.actif).length;
    let h = `<button type="button" data-p="" class="${selProjet ? '' : 'actif'}" title="Montre toujours la dernière demande, quel que soit le projet">Tous${nbActifs > 1 ? ` <small>${nbActifs} en cours</small>` : ''}</button>`
      + vis.map(chip).join('')
      + (reste.length ? `<details class="dx-plus-p"><summary>+${reste.length}${reste.some(g => g.actif) ? ' <b class="dx-pt"></b>' : ''}</summary><div>${reste.map(chip).join('')}</div></details>` : '');
    if (selProjet) {
      const ts = liste.filter(x => x.projet === selProjet);
      if (ts.length > 1) h += `<select class="dx-hist" title="Revoir une demande plus ancienne de ce projet"><option value="">Dernière demande</option>${ts.slice(0, -1).reverse().map(x => `<option value="${ech(x.id)}"${selId === x.id ? ' selected' : ''}>${heure(x.debut)} · ${ech(String(x.message).replace(/\s+/g, ' ').slice(0, 50))}</option>`).join('')}</select>`;
    }
    const ouvert = z.querySelector('.dx-plus-p')?.open;
    if (z.dataset.h !== h) { z.innerHTML = h; z.dataset.h = h; if (ouvert && z.querySelector('.dx-plus-p')) z.querySelector('.dx-plus-p').open = true; }
  }
  function choisirConv(p, id) {
    selProjet = p; selId = id || ''; tid = voulu();
    tache = null; evs = []; n = 0;
    const z = L.querySelector('.dx-convs'); if (z) { z.dataset.h = ''; const d = z.querySelector('.dx-plus-p'); if (d) d.open = false; }
    dessinerConvs(); boucle();
    const ta = L.querySelector('.dx-texte'); if (ta) ta.placeholder = `Parler à Claude sur ${p ? nomProjet(p) : localStorage.getItem('cl-projet-nom') || "Écran d'accueil"}…`;
  }
  if (!document.getElementById('dx-convs-css')) {
    const st = document.createElement('style'); st.id = 'dx-convs-css';
    st.textContent = `.dx-convs{position:sticky;top:0;z-index:5;display:flex;gap:6px;align-items:center;flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;padding:6px 2px;margin-bottom:-6px;background:linear-gradient(var(--fond,#111) 75%,transparent)}.dx-convs:empty{display:none}.dx-convs::-webkit-scrollbar{display:none}
      .dx-convs button,.dx-plus-p>summary,.dx-hist{flex:none;border:1px solid rgba(127,127,127,.22);background:rgba(127,127,127,.09);color:inherit;border-radius:14px;padding:4px 10px;font:inherit;font-size:12px;cursor:pointer;display:flex;align-items:center;gap:6px;white-space:nowrap}
      .dx-convs button small,.dx-plus-p small{opacity:.55;font-size:11px}.dx-convs button.actif{background:var(--accent,#0a84ff);border-color:transparent;color:#fff}.dx-convs button.actif small{opacity:.8}
      .dx-plus-p{position:relative;flex:none}.dx-plus-p>summary{list-style:none}.dx-plus-p>summary::-webkit-details-marker{display:none}
      .dx-plus-p>div{position:fixed;margin-top:6px;display:flex;flex-direction:column;gap:4px;padding:6px;border-radius:12px;background:#1c1c1e;border:1px solid rgba(255,255,255,.12);box-shadow:0 10px 30px rgba(0,0,0,.45);z-index:50;max-height:50vh;overflow:auto}
      .dx-plus-p>div button{justify-content:flex-start}
      .dx-hist{margin-left:auto;max-width:260px;overflow:hidden;text-overflow:ellipsis;appearance:none;padding-right:12px}.dx-hist option{background:#1c1c1e}
      .dx-pt{width:7px;height:7px;border-radius:50%;background:#30d158;animation:dxpt 1s infinite alternate}.dx-pt.coupe{background:#ff9f0a;animation:none}@keyframes dxpt{to{opacity:.3}}
      .dx-rep{background:rgba(255,255,255,.05);border-left:3px solid #d97757;border-radius:8px;padding:6px 14px;margin:6px 0 4px;line-height:1.5}
      .dx-rep h1,.dx-rep h2,.dx-rep h3{font-size:14px;margin:10px 0 4px}.dx-rep ul,.dx-rep ol{padding-left:20px;margin:4px 0}.dx-rep li{margin:2px 0}
      .dx-sec{margin-top:6px}.dx-sec>summary{cursor:pointer;list-style:none}.dx-sec>summary::before{content:'▸ ';opacity:.6}.dx-sec[open]>summary::before{content:'▾ '}
      .dx-alerte{background:rgba(255,69,58,.12);border:1px solid rgba(255,69,58,.35);border-radius:10px;padding:8px 10px;margin:8px 0}`;
    document.head.append(st);
  }

  async function charger() {
    const v0 = voulu() || tid || (tache ? tache.id : '');
    const r = await fetch(`/api/direct?t=${encodeURIComponent(v0)}&n=${n}`).then(x => x.json()).catch(() => null);
    if (!r) return;
    liste = r.liste || []; quota = r.quota || {};
    dessinerConvs();
    if (selProjet && !voulu()) { tache = null; evs = []; n = 0; return dessiner(); }
    const der = selProjet ? voulu() : liste.length ? liste[liste.length - 1].id : '';
    if ((!tid || selProjet) && der && r.tache && r.tache.id !== der) { tache = null; evs = []; n = 0; return charger(); }   // une nouvelle demande est arrivée
    const t = r.tache;
    if (!t) { tache = null; evs = []; n = 0; return dessiner(); }
    if (!tache || t.id !== tache.id) { ouverts = new Set(); choix = {}; }
    if (!tache || t.id !== tache.id || t.n === 0) evs = [];
    const rien = tache && t.id === tache.id && !t.evs.length && t.fin === tache.fin && !file.length;
    evs = evs.concat(t.evs); n = t.total; tache = { ...t, recu: Date.now() / 1000 }; delete tache.evs;
    // file d'attente : le message suivant part dès que Claude est libre
    const occupe = typeof clEnCours !== 'undefined' && clEnCours;
    if (file.length && !occupe && !envoiEnCours && tache.fin && !clJoints.some(j => j.envoi)) envoyer(file.shift());
    if (rien && L.querySelector('.dx-resume')) { (document.querySelector('#jo-cote .dx-quota') || {}).innerHTML = bandeauQuota(); L.querySelector('.dx-resume').innerHTML = resume(analyser(), !!tache.fin, (tache.fin || tache.maintenant) - tache.debut); return majSaisie(); }
    dessiner();
  }
  async function boucle() {
    clearTimeout(minuteur);
    const fen = document.getElementById('fen-journal');
    if (!L || !L.querySelector('.dx') || !fen || !fen.classList.contains('ouvert')) return;
    await charger();
    minuteur = setTimeout(boucle, (tache && !tache.fin) || envoiEnCours || file.length ? 400 : 3000);
  }

  function envoyer(msg) {
    if (typeof clEnvoyer !== 'function') return;
    envoiEnCours = true;
    if (selProjet) {                      // projet choisi en haut : la demande part dans sa conversation, pas dans celle de la fenêtre Claude
      const t = liste.filter(x => x.projet === selProjet).pop();
      if (typeof clLibre !== 'undefined') clLibre = false;
      if (localStorage.getItem('cl-projet') !== selProjet) { localStorage.setItem('cl-projet', selProjet); localStorage.setItem('cl-projet-nom', nomProjet(selProjet)); }
      if (tache && tache.projet === selProjet && tache.session) clSession = tache.session; else if (!t) clSession = '';
      selId = '';
    }
    $('cl-texte').value = msg;            // même chemin que la fenêtre Claude : mêmes réglages, même conversation
    clEnvoyer();
    tid = '';
    setTimeout(() => { envoiEnCours = false; boucle(); }, 250);
  }

  window.directQuota = bandeauQuota;
  window.directReprendre = () => { clSession = tache.session; envoyer("Le travail précédent a été coupé avant la fin (batterie, veille ou fenêtre fermée). Reprends là où tu t'es arrêté et termine-le."); };
  window.directEnvoyer = m => (typeof clEnCours !== 'undefined' && clEnCours) || envoiEnCours ? file.push(m) : envoyer(m);

  window.directDessiner = l => {
    L = l;
    if (!L.querySelector('.dx')) {
      L.innerHTML = `<div class="dx"><div class="dx-convs"></div><div class="dx-fil"></div>
        <form class="dx-saisie"><div class="dx-joints" style="display:none"></div><button class="dx-plus" type="button" title="Joindre des fichiers">+</button><input class="dx-fichier" type="file" multiple hidden><textarea class="dx-texte" rows="1" placeholder="Parler à Claude…"></textarea><button class="dx-envoyer" type="submit">Envoyer</button></form></div>`;
      const ta = L.querySelector('.dx-texte'), f = L.querySelector('.dx-saisie');
      ta.value = sessionStorage.getItem('dx-brouillon') || '';
      ta.placeholder = `Parler à Claude sur ${localStorage.getItem('cl-projet-nom') || "Écran d'accueil"}…`;
      const auto = () => { ta.style.height = 'auto'; ta.style.height = Math.min(ta.scrollHeight, 140) + 'px'; majSaisie(); };
      ta.addEventListener('input', () => { sessionStorage.setItem('dx-brouillon', ta.value); auto(); });
      const fi = L.querySelector('.dx-fichier');
      L.querySelector('.dx-plus').onclick = () => fi.click();
      fi.onchange = () => { joindre([...fi.files]); fi.value = ''; };
      ta.addEventListener('paste', e => { const x = [...(e.clipboardData?.files || [])]; if (x.length) { e.preventDefault(); joindre(x); } });
      L.ondragover = e => e.preventDefault();
      L.ondrop = e => { if (L.querySelector('.dx') && e.dataTransfer.files.length) { e.preventDefault(); joindre([...e.dataTransfer.files]); } };
      afficherJoints();
      ta.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); f.requestSubmit(); } });
      f.addEventListener('submit', e => {
        e.preventDefault();
        const m = ta.value.trim(), occupe = typeof clEnCours !== 'undefined' && clEnCours;
        if (clJoints.some(j => j.envoi)) return;
        if (!m && !clJoints.some(j => j.chemin)) { if (occupe) api('/api/claude/arreter?v=' + clRequete, true); return; }
        ta.value = ''; sessionStorage.removeItem('dx-brouillon'); auto();
        if (flou(m)) { brouillon = m; choix = {}; return dessiner(); }
        if (occupe || envoiEnCours) { file.push(m); dessiner(); } else envoyer(m);
      });
      L.onclick = e => {
        const cv = e.target.closest('.dx-convs button[data-p]'); if (cv) { e.stopPropagation(); return choisirConv(cv.dataset.p); }
        const b = e.target.closest('[data-qz]'); if (!b) return;
        const i = b.dataset.qz, v = b.textContent, c = choix[i] || [];
        if (i !== 'ok' && i !== 'tel') { choix[i] = c.includes(v) ? c.filter(x => x !== v) : [...c, v]; return b.classList.toggle('coche'); }
        const autre = ta.value.trim(), m = brouillon; ta.value = ''; sessionStorage.removeItem('dx-brouillon'); brouillon = '';
        directEnvoyer(i === 'tel' ? m : `${m}\n\n${questions.filter((x, k) => choix[k]?.length).map(x => `- ${x.k} : ${choix[questions.indexOf(x)].join(', ')}`).join('\n')}${autre ? `\n- Autre : ${autre}` : ''}`); dessiner();
      };
      L.addEventListener('change', e => { if (e.target.classList.contains('dx-hist')) { e.stopPropagation(); choisirConv(selProjet, e.target.value); } });
      L.addEventListener('toggle', e => { const d = e.target; if (d.dataset && d.dataset.k) d.open ? ouverts.add(d.dataset.k) : ouverts.delete(d.dataset.k); }, true);
    }
    dessiner(); boucle();
  };
  // la pastille « En direct » clignote dans la barre du Journal quand Claude travaille, même sur une autre vue
  setInterval(() => {
    const p = document.getElementById('dx-pastille'); if (!p) return;
    p.classList.toggle('on', typeof clEnCours !== 'undefined' && clEnCours);
  }, 1500);
})();
