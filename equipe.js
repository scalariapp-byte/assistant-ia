// ---------- Journal › « Équipe d'IA » : éditeur façon n8n (canevas, nœuds reliés, chat + journal en bas) ; moteur : equipe.py ----------
(() => {
  const ech = t => String(t ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const md = t => (typeof markdown === 'function' ? markdown(t) : `<p>${ech(t).replace(/\n/g, '<br>')}</p>`);
  const post = c => fetch('/api/equipe', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(c) }).then(r => r.json()).catch(() => ({ erreur: 'serveur injoignable' }));
  const N = 90;                                   // taille d'un nœud (coordonnées du canevas)
  const O = 64;                                   // taille d'un nœud outil
  const lit = (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } };
  let hf = { res: null, repo: '', versions: null, attente: '' };
  let depSel = '';
  let L = null, E = null, vue = 'editeur', sel = '', selO = '', pal = null, brSel = -1, lienSel = -1, minuteur = null, conns = null, aSuppr = '', ficheDe = null, etape = -1, geste = null;
  let V = lit('eq-vue', null), D = lit('eq-decl', null), chatCache = lit('eq-chat-cache', false);

  const IC = {
    chat: '<svg viewBox="0 0 24 24" class="eq-ic"><path d="M3 5.5A2.5 2.5 0 0 1 5.5 3h9A2.5 2.5 0 0 1 17 5.5v5a2.5 2.5 0 0 1-2.5 2.5H9l-4 3v-3h0A2.5 2.5 0 0 1 3 10.5z"/><path d="M20 9.5a1.5 1.5 0 0 1 1 1.4v5.6a2 2 0 0 1-2 2v2.5l-3.2-2.5H12a2 2 0 0 1-2-2"/></svg>',
    robot: '<svg viewBox="0 0 24 24" class="eq-ic"><rect x="4" y="8" width="16" height="11.5" rx="3.5"/><path d="M12 4.5V8M9 13.2v1.2M15 13.2v1.2M2 13v3M22 13v3"/><circle cx="12" cy="3.5" r="1.2"/></svg>',
    claude: '<svg viewBox="0 0 24 24" class="eq-ic"><path d="M12 2.5v19M2.5 12h19M5.3 5.3l13.4 13.4M18.7 5.3 5.3 18.7"/></svg>',
    eclair: '<svg viewBox="0 0 24 24"><path d="M13.5 2 4 14h7l-1.5 8L19 10h-7z"/></svg>',
    ok: '<svg viewBox="0 0 24 24"><path d="m5 12.5 4.5 4.5L19 7.5"/></svg>',
    poub: '<svg viewBox="0 0 24 24"><path d="M4 7h16M9 7V4.5h6V7M6.5 7l1 13h9l1-13M10 11v5.5M14 11v5.5"/></svg>',
    ajuster: '<svg viewBox="0 0 24 24"><path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/></svg>',
    plus: '<svg viewBox="0 0 24 24"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m15.5 15.5 5 5M10.5 7.5v6M7.5 10.5h6"/></svg>',
    moins: '<svg viewBox="0 0 24 24"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m15.5 15.5 5 5M7.5 10.5h6"/></svg>',
    ranger: '<svg viewBox="0 0 24 24"><rect x="3" y="4" width="6" height="6" rx="1.5"/><rect x="15" y="4" width="6" height="6" rx="1.5"/><rect x="15" y="14" width="6" height="6" rx="1.5"/><path d="M9 7h6M18 10v4"/></svg>',
    envoi: '<svg viewBox="0 0 24 24"><path d="M4 12 20 4l-4 16-4-7z"/><path d="m12 13 8-9"/></svg>',
    fiole: '<svg viewBox="0 0 24 24"><path d="M9 3h6M10 3v6L4.5 18.5A1.7 1.7 0 0 0 6 21h12a1.7 1.7 0 0 0 1.5-2.5L14 9V3M7 15h10"/></svg>',
    bulle: '<svg viewBox="0 0 24 24"><path d="M4 5h16v11H9l-5 4z"/></svg>',
    stop: '<svg viewBox="0 0 24 24"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>',
    globe: '<svg viewBox="0 0 24 24" class="eq-ic"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.7 3.8 5.7 3.8 9s-1.3 6.3-3.8 9c-2.5-2.7-3.8-5.7-3.8-9S9.5 5.7 12 3z"/></svg>',
    site: '<svg viewBox="0 0 24 24" class="eq-ic"><rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="M3 9h18M6.5 6.5h.01M9 6.5h.01"/></svg>',
    prise: '<svg viewBox="0 0 24 24" class="eq-ic"><path d="M9 3v5M15 3v5M6 8h12v3a6 6 0 0 1-12 0zM12 17v4"/></svg>',
    cube: '<svg viewBox="0 0 24 24" class="eq-ic"><path d="M12 2.8 20 7.3v9.4l-8 4.5-8-4.5V7.3z"/><path d="M4 7.3l8 4.5 8-4.5M12 11.8v9.4"/></svg>',
    oeil: '<svg viewBox="0 0 24 24" class="eq-ic"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/><path d="M19 19l3 3"/></svg>',
    fenetre: '<svg viewBox="0 0 24 24" class="eq-ic"><rect x="3" y="4" width="18" height="15" rx="2"/><path d="M3 8.5h18M8 21h8"/></svg>',
    cle: '<svg viewBox="0 0 24 24"><path d="M15 4a5 5 0 0 0-4.6 6.9L3.5 17.8a1.8 1.8 0 0 0 2.6 2.6l6.9-6.9A5 5 0 0 0 20 9l-3 1-2-2 1-3z"/></svg>',
    equipe: '<svg viewBox="0 0 24 24"><circle cx="6" cy="6" r="3"/><circle cx="18" cy="6" r="3"/><circle cx="12" cy="18" r="3"/><path d="M8.5 7.5l2.5 8M15.5 7.5l-2.5 8M9 6h6"/></svg>',
  };
  const ROLES = [
    ['Chercheur d\'idées', 'Propose 5 idées courtes et originales, une par ligne.'],
    ['Planificateur', 'Découpe la mission en étapes claires et numérotées.'],
    ['Critique', 'Relis ce que les autres ont proposé : dis ce qui ne va pas et comment l\'améliorer.'],
    ['Juge', 'Choisis la meilleure proposition et explique pourquoi en 2 phrases.'],
    ['Rédacteur', 'Écris le résultat final propre et complet, en français simple.'],
  ];
  const EXEMPLES = ['Crée-moi un truc populaire', 'Trouve une idée d\'appli et écris son plan', 'Écris une histoire courte drôle', 'Fais un plan de vidéo YouTube'];

  const STYLE = `<style id="eq-css">
  .eq{--fond:#161618;--canevas:#1d1d20;--carte:#2a2a2f;--bord:#3a3a41;--txt:#e8e8ec;--doux:#9a9aa5;--corail:#ff6d5a;--vert:#30d158;--violet:#8b7bff;
    height:100%;min-height:600px;display:flex;flex-direction:column;border-radius:14px;overflow:hidden;background:var(--fond);border:1px solid #2c2c31;color:var(--txt);font-size:13px}
  .eq button,.eq select,.eq input,.eq textarea{font:inherit;color:inherit}
  .eq [hidden]{display:none!important}
  .eq button{cursor:pointer}.eq select option{background:#1c1c1e}
  .eq svg{display:block}
  .eq-top{flex:none;display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:12px;padding:10px 14px;border-bottom:1px solid #2c2c31;background:#1a1a1d}
  .eq-titre{display:flex;align-items:center;gap:10px;min-width:0}.eq-titre b{font-size:15px;white-space:nowrap}
  .eq-logo{width:28px;height:28px;border-radius:8px;display:grid;place-items:center;background:linear-gradient(135deg,#7c5cff,#d97757)}.eq-logo svg{width:16px;height:16px;fill:none;stroke:#fff;stroke-width:2}
  .eq-tag{font-size:11px;padding:2px 8px;border-radius:6px;background:#2c2c33;color:var(--doux)}
  .eq-onglets{display:flex;gap:2px;padding:3px;border-radius:10px;background:#242428;border:1px solid #303036}
  .eq-onglets button{border:0;background:none;padding:5px 14px;border-radius:7px;font-size:12.5px;color:var(--doux)}.eq-onglets button.on{background:#38383f;color:var(--txt)}
  .eq-onglets i{font-style:normal;margin-left:5px;font-size:11px;padding:0 6px;border-radius:8px;background:#45454d}
  .eq-moteur{display:flex;align-items:center;gap:8px;font-size:12px;color:var(--doux);background:none;border:0;padding:4px 8px;border-radius:8px}.eq-moteur:hover{background:#26262b}
  .eq-moteur i{width:30px;height:17px;border-radius:9px;background:#45454d;position:relative;flex:none}.eq-moteur i::after{content:'';position:absolute;top:2px;left:2px;width:13px;height:13px;border-radius:50%;background:#fff;transition:.2s}
  .eq-moteur.ok{color:var(--vert)}.eq-moteur.ok i{background:var(--vert)}.eq-moteur.ok i::after{left:15px}.eq-moteur.att{color:#ff9f0a}
  .eq-vue{flex:1;min-height:0;display:flex;flex-direction:column}.eq-vue[hidden]{display:none}
  .eq-c{position:relative;flex:1;min-height:260px;overflow:hidden;background-color:var(--canevas);background-image:radial-gradient(circle,rgba(255,255,255,.13) 1px,transparent 1.2px);touch-action:none;cursor:grab}
  .eq-c.pan{cursor:grabbing}
  .eq-monde{position:absolute;left:0;top:0;transform-origin:0 0}
  .eq-svg{position:absolute;left:-3000px;top:-3000px;width:6000px;height:6000px;overflow:visible;pointer-events:none}
  .eq-svg path.l{fill:none;stroke:#5c5c66;stroke-width:2}.eq-svg path.l.actif{stroke:#4fd17a}.eq-svg path.l.sel{stroke:var(--corail);stroke-width:2.6}
  .eq-svg path.l.tmp{stroke:var(--violet);stroke-dasharray:6 5}
  .eq-svg path.h{fill:none;stroke:transparent;stroke-width:calc(26px / var(--z,1));pointer-events:stroke;cursor:pointer}.eq-svg path.h:hover+path.l{stroke:var(--corail);stroke-width:3;opacity:.75}
  .eq-svg text{font-size:11px;fill:#b9b9c4;paint-order:stroke;stroke:var(--canevas);stroke-width:4px;text-anchor:middle}
  .eq-svg circle.pt{fill:#5c5c66}.eq-svg circle.pt.actif{fill:#4fd17a}
  .eq-n{position:absolute;width:${N}px;user-select:none;cursor:pointer}
  .eq-boite{position:relative;width:${N}px;height:${N}px;border-radius:14px;background:var(--carte);border:2px solid var(--bord);display:grid;place-items:center;box-shadow:0 6px 18px rgba(0,0,0,.35);transition:border-color .2s,box-shadow .2s}
  .eq-n:hover .eq-boite{border-color:#5a5a64}
  .eq-n.decl .eq-boite{border-radius:${N / 2}px 14px 14px ${N / 2}px}
  .eq-n.fait .eq-boite{border-color:#3fb96a}.eq-n.sel .eq-boite{border-color:var(--violet);box-shadow:0 0 0 4px rgba(139,123,255,.25),0 6px 18px rgba(0,0,0,.35)}
  .eq-n.parle .eq-boite{border-color:#ff9f0a;animation:eqlueur 1.2s ease-in-out infinite alternate}
  @keyframes eqlueur{from{box-shadow:0 0 0 0 rgba(255,159,10,.0),0 6px 18px rgba(0,0,0,.35)}to{box-shadow:0 0 0 7px rgba(255,159,10,.22),0 6px 18px rgba(0,0,0,.35)}}
  .eq-ic{width:40px;height:40px;fill:none;stroke:var(--c,#d6d6de);stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
  .eq-lib{position:absolute;top:${N + 8}px;left:50%;transform:translateX(-50%);width:170px;text-align:center;pointer-events:none}
  .eq-lib b{display:block;font-size:13px;font-weight:600;line-height:1.25}
  .eq-lib small{display:block;font-size:11px;color:var(--doux);margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.eq-lib small.eq-arole{color:#ff9f0a}
  .eq-in,.eq-out{position:absolute;top:50%;z-index:2}
  .eq-in{left:-6px;width:8px;height:18px;margin-top:-9px;border-radius:2px;background:#6b6b75}
  .eq-out{right:-11px;width:20px;height:20px;margin-top:-10px;border-radius:50%;background:#55555f;border:3px solid var(--canevas);cursor:crosshair;transition:transform .15s,background .15s,box-shadow .15s}
  .eq-out::after{content:'';position:absolute;inset:-10px;border-radius:50%}
  .eq-n:hover .eq-out{background:#8b7bff}
  .eq-out:hover{transform:scale(1.3);background:var(--violet);box-shadow:0 0 0 6px rgba(139,123,255,.25)}
  .eq-c.fil .eq-n:not(.decl) .eq-boite{border-style:dashed}
  .eq-c.fil .eq-n.cible .eq-boite{border-color:var(--violet);border-style:solid;box-shadow:0 0 0 6px rgba(139,123,255,.3)}
  .eq-c.fil .eq-n.cible .eq-in{background:var(--violet);transform:scale(1.4)}
  .eq-n.pause .eq-boite{opacity:.45}
  .eq-n.seule .eq-boite{border-style:dashed;border-color:#ffcc4d}.eq-n.seule .eq-out,.eq-n.seule .eq-in{display:none}
  .eq-seule{display:inline-block;margin-top:3px;font-size:10px;font-weight:700;padding:1px 7px;border-radius:6px;color:#ffcc4d;background:rgba(255,204,77,.12)}
  .eq-fils{display:flex;flex-direction:column;gap:8px;padding:10px 12px;border-radius:10px;background:#1d1d21;border:1px solid #303036;font-size:12.5px}
  .eq-fils .eq-puces button i{font-style:normal;margin-left:6px;opacity:.6}
  .eq-fils-l{display:flex;gap:6px;align-items:center;flex-wrap:wrap}.eq-fils-l select{flex:1;min-width:120px}
  .eq-case{display:flex;gap:9px;align-items:flex-start;cursor:pointer}.eq-case input{margin-top:2px;accent-color:#ffcc4d}.eq-case small{display:block;color:var(--doux);font-size:11.5px;line-height:1.45}
  .eq-num{position:absolute;top:5px;left:7px;font-style:normal;font-size:10.5px;font-weight:700;color:var(--doux)}
  .eq-ok{position:absolute;right:5px;bottom:4px;display:flex;align-items:center;gap:1px;font-size:10.5px;font-weight:700;color:var(--vert)}.eq-ok svg{width:15px;height:15px;fill:none;stroke:var(--vert);stroke-width:3}
  .eq-eclair{position:absolute;left:-26px;top:50%;margin-top:-10px}.eq-eclair svg{width:18px;height:20px;fill:var(--corail)}
  .eq-tourne{position:absolute;right:6px;bottom:6px;width:13px;height:13px;border-radius:50%;border:2px solid rgba(255,159,10,.3);border-top-color:#ff9f0a;animation:eqtour .8s linear infinite}@keyframes eqtour{to{transform:rotate(1turn)}}
  .eq-stub{position:absolute;display:flex;align-items:center;height:24px}.eq-stub i{width:34px;height:2px;background:#5c5c66}
  .eq-stub button{width:24px;height:24px;padding:0;border-radius:6px;border:1.5px solid #6b6b75;background:var(--canevas);color:#c9c9d2;font-size:16px;line-height:1;display:grid;place-items:center}
  .eq-stub button:hover{border-color:var(--corail);color:var(--corail)}
  .eq-stub span{margin-left:8px;font-size:12px;color:var(--doux);white-space:nowrap}
  .eq-poub{position:absolute;width:30px;height:30px;padding:0;border-radius:8px;border:1px solid #6a2f2a;background:#3a1f1d;display:grid;place-items:center}.eq-poub svg{width:16px;fill:none;stroke:#ff8577;stroke-width:1.8}
  .eq-poub:hover{background:#c4312a}.eq-poub:hover svg{stroke:#fff}
  .eq-conseil{position:absolute;left:14px;top:14px;max-width:min(420px,60%);display:flex;gap:10px;align-items:flex-start;padding:10px 14px;border-radius:12px;background:rgba(36,36,41,.92);border:1px solid #34343b;font-size:12.5px;line-height:1.45;backdrop-filter:blur(6px);box-shadow:0 6px 20px rgba(0,0,0,.3)}
  .eq-conseil b{color:var(--corail);white-space:nowrap}.eq-conseil kbd{font:inherit;font-size:11px;padding:1px 6px;border-radius:5px;background:#3a3a42}
  .eq-ajout{position:absolute;right:14px;top:14px;width:42px;height:42px;border-radius:10px;border:1px solid #4a4a52;background:#26262b;display:grid;place-items:center;font-size:24px;line-height:1;padding:0}.eq-ajout:hover{border-color:var(--corail);color:var(--corail)}
  .eq-outils-g{position:absolute;left:14px;bottom:14px;display:flex;gap:8px;align-items:center}
  .eq-outils-g button{width:38px;height:38px;padding:0;border-radius:9px;border:1px solid #4a4a52;background:#26262b;display:grid;place-items:center}.eq-outils-g button:hover{border-color:#7a7a85}
  .eq-outils-g svg{width:19px;height:19px;fill:none;stroke:#d6d6de;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
  .eq-outils-g span{font-size:11.5px;color:var(--doux);min-width:40px}
  .eq-centre{position:absolute;left:50%;bottom:14px;transform:translateX(-50%);display:flex;gap:10px}
  .eq-centre button{display:flex;align-items:center;gap:8px;height:40px;padding:0 18px;border-radius:9px;border:1px solid #4a4a52;background:#26262b;font-size:13.5px;white-space:nowrap}
  .eq-centre svg{width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:2;stroke-linejoin:round}
  .eq-centre .eq-go{background:var(--corail);border-color:var(--corail);color:#fff;font-weight:600}.eq-centre .eq-go:hover{filter:brightness(1.08)}.eq-centre .eq-go:disabled{opacity:.6;cursor:default}
  .eq-centre .eq-arr{background:#d8352a;border-color:#d8352a;color:#fff}.eq-centre .eq-arr svg{fill:#fff;stroke:none}
  .eq-panneau{position:absolute;right:0;top:0;bottom:0;width:340px;max-width:85%;display:flex;flex-direction:column;background:#202024;border-left:1px solid #34343b;box-shadow:-10px 0 30px rgba(0,0,0,.35);cursor:default;animation:eqpan .18s ease-out}
  @keyframes eqpan{from{transform:translateX(30px);opacity:0}}
  .eq-panneau[hidden]{display:none}
  .eq-p-tete{display:flex;align-items:center;gap:10px;padding:14px;border-bottom:1px solid #303036}.eq-p-tete .eq-ic{width:26px;height:26px}
  .eq-p-ic{width:40px;height:40px;border-radius:10px;background:var(--carte);border:1px solid var(--bord);display:grid;place-items:center;flex:none}
  .eq-p-tete div{flex:1;min-width:0}.eq-p-tete b{display:block;font-size:14.5px}.eq-p-tete small{color:var(--doux);font-size:11.5px}
  .eq-x{width:30px;height:30px;border-radius:8px;border:0;background:none;font-size:20px;color:var(--doux)}.eq-x:hover{background:#303036;color:var(--txt)}
  .eq-p-corps{flex:1;overflow-y:auto;padding:14px;display:flex;flex-direction:column;gap:14px}
  .eq-p-corps label{display:flex;flex-direction:column;gap:6px;font-size:12px;font-weight:600;color:#c5c5ce}
  .eq-p-corps label small{font-weight:400;color:var(--doux)}
  .eq-p-corps input,.eq-p-corps select,.eq-p-corps textarea,.eq-reg select{border-radius:8px;border:1px solid #3c3c44;background:#17171a;padding:8px 10px;font-size:13px;font-weight:400;outline:none}
  .eq-p-corps input:focus,.eq-p-corps select:focus,.eq-p-corps textarea:focus{border-color:var(--violet)}
  .eq-p-corps textarea{min-height:96px;resize:vertical;line-height:1.45}
  .eq-puces{display:flex;flex-wrap:wrap;gap:6px}.eq-puces button{border-radius:14px;border:1px solid #3c3c44;background:#26262b;padding:4px 11px;font-size:11.5px;color:#cfcfd8}.eq-puces button:hover{border-color:var(--corail);color:var(--corail)}
  .eq-sous{font-size:11px;color:var(--doux);text-transform:uppercase;letter-spacing:.04em;font-weight:600}
  .eq-outils{display:flex;flex-direction:column;gap:6px;font-size:12.5px}.eq-outils label{flex-direction:row;align-items:center;gap:8px;font-weight:400}
  .eq-derniere{font-size:12.5px;line-height:1.5;padding:10px 12px;border-radius:10px;background:#18181b;border:1px solid #303036;max-height:180px;overflow-y:auto}.eq-derniere p{margin:4px 0}
  .eq-p-pied{display:flex;gap:8px;padding:12px 14px;border-top:1px solid #303036}
  .eq-btn{height:34px;padding:0 14px;border-radius:8px;border:1px solid #45454d;background:#2a2a2f;font-size:13px}.eq-btn:hover{border-color:#6a6a74}
  .eq-btn.fort{background:var(--corail);border-color:var(--corail);color:#fff;font-weight:600}.eq-btn.rouge{color:#ff8577;border-color:#5a2c28;background:none;margin-left:auto}.eq-btn.rouge:hover{background:#c4312a;color:#fff}
  .eq-btn:disabled{opacity:.5;cursor:default}
  .eq-bas{flex:none;height:clamp(210px,40%,330px);display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.15fr);border-top:1px solid #2f2f35;background:#1a1a1d}.eq-bas[hidden]{display:none}
  .eq-bas>section{display:flex;flex-direction:column;min-height:0;min-width:0}.eq-chat{border-right:1px solid #2f2f35}
  .eq-b-tete{flex:none;display:flex;align-items:center;gap:10px;padding:10px 16px;border-bottom:1px solid #2a2a30;font-size:13.5px}.eq-b-tete small{color:var(--doux);font-size:12px}
  .eq-badge{font-size:11px;padding:2px 8px;border-radius:6px;background:#2c2c33;color:var(--doux)}.eq-badge.cours{background:rgba(255,159,10,.15);color:#ffb340}.eq-badge.fini{background:rgba(48,209,88,.13);color:#4fd17a}.eq-badge.q{background:rgba(255,214,10,.14);color:#ffd60a}.eq-badge.err{background:rgba(255,69,58,.14);color:#ff6961}
  .eq-fil{flex:1;overflow-y:auto;padding:12px 16px;display:flex;flex-direction:column;gap:10px}
  .eq-bienv{margin:auto 0;text-align:center;color:var(--doux);font-size:12.5px;line-height:1.5;display:flex;flex-direction:column;gap:10px;align-items:center}.eq-bienv b{color:var(--txt);font-size:13.5px}
  .eq-m{max-width:92%;line-height:1.5}.eq-m p{margin:3px 0}.eq-m ul,.eq-m ol{margin:4px 0;padding-left:20px}
  .eq-m.toi{align-self:flex-end;padding:8px 12px;border-radius:12px 12px 3px 12px;background:#2f3b57}
  .eq-m.ia>b{display:flex;align-items:center;gap:6px;font-size:12px;color:var(--c,#d6d6de);margin-bottom:2px}.eq-m.ia>b .eq-ic{width:15px;height:15px;stroke-width:2.2}
  .eq-m.ia>div{padding:8px 12px;border-radius:3px 12px 12px 12px;background:#26262b}
  .eq-m.err>div{background:rgba(255,69,58,.12);color:#ff8a80}
  .eq-q{padding:10px 12px;border-radius:12px;background:rgba(255,214,10,.08);border:1px solid rgba(255,214,10,.3);display:flex;flex-direction:column;gap:8px}.eq-q b{color:#ffd60a;font-size:12px}
  .eq-q div{display:flex;gap:8px;align-items:center;font-size:12px;color:var(--doux)}
  .eq-tape{display:flex;align-items:center;gap:8px;color:var(--doux);font-size:12.5px}.eq-tape i{display:flex;gap:3px}.eq-tape i::before,.eq-tape i::after,.eq-tape i span{content:'';width:6px;height:6px;border-radius:50%;background:#ff9f0a;animation:eqpt 1s infinite alternate}
  .eq-tape i span{animation-delay:.2s}.eq-tape i::after{animation-delay:.4s}@keyframes eqpt{to{opacity:.2}}
  .eq-saisie{flex:none;margin:0 12px;display:flex;align-items:flex-end;gap:6px;padding:6px 6px 6px 12px;border-radius:12px;border:1px solid #3c3c44;background:#141416}.eq-saisie:focus-within{border-color:var(--violet)}
  .eq-saisie textarea{flex:1;border:0;background:none;outline:none;resize:none;max-height:110px;padding:6px 0;font-size:13px;line-height:1.4}
  .eq-envoi{flex:none;width:34px;height:34px;border-radius:9px;border:0;background:var(--corail);display:grid;place-items:center;padding:0}.eq-envoi svg{width:17px;fill:none;stroke:#fff;stroke-width:2;stroke-linejoin:round}.eq-envoi:disabled{background:#3a3a42;cursor:default}
  .eq-reg{flex:none;display:flex;gap:14px;flex-wrap:wrap;padding:8px 14px 12px;font-size:11.5px;color:var(--doux)}.eq-reg label{display:flex;align-items:center;gap:6px}.eq-reg select{padding:3px 6px;font-size:11.5px}
  .eq-log-c{flex:1;min-height:0;display:grid;grid-template-columns:minmax(150px,230px) 1fr}
  .eq-etapes{overflow-y:auto;padding:8px;border-right:1px solid #2a2a30;display:flex;flex-direction:column;gap:2px}
  .eq-et{display:flex;align-items:center;gap:8px;width:100%;text-align:left;border:0;background:none;padding:7px 8px;border-radius:7px;font-size:12.5px}.eq-et:hover{background:#26262b}.eq-et.on{background:#2f2f37}
  .eq-et .eq-ic{width:16px;height:16px;stroke-width:2.2;flex:none}.eq-et span{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.eq-et small{color:var(--doux);font-size:11px}
  .eq-et.racine{font-weight:600}.eq-et.enfant{padding-left:24px;position:relative}.eq-et.enfant::before{content:'';position:absolute;left:14px;top:0;bottom:0;border-left:1px solid #3a3a42}
  .eq-detail{overflow-y:auto;padding:14px 16px;display:flex;flex-direction:column;gap:10px;min-width:0}
  .eq-detail h4{margin:0;display:flex;align-items:center;gap:8px;font-size:14px}.eq-detail h4 .eq-ic{width:18px;height:18px}
  .eq-meta{font-size:12px;color:var(--doux)}
  .eq-sec{border:1px solid #2f2f35;border-radius:10px;background:#18181b}.eq-sec summary{cursor:pointer;padding:8px 12px;font-size:12.5px;font-weight:600}.eq-sec>div{padding:0 12px 10px;font-size:12.5px;line-height:1.5}.eq-sec p{margin:4px 0}
  .eq-vide{margin:auto;text-align:center;color:var(--doux);font-size:12.5px;padding:20px;line-height:1.5}
  .eq-ias{flex:1;overflow-y:auto;padding:20px 24px;display:flex;flex-direction:column;gap:16px}
  .eq-ias h3{margin:0;font-size:16px}.eq-ias>p{margin:-8px 0 0;color:var(--doux)}
  .eq-etat{font-size:12.5px;padding:10px 14px;border-radius:10px;background:rgba(255,159,10,.1);border:1px solid rgba(255,159,10,.3);display:flex;gap:10px;align-items:center;flex-wrap:wrap}.eq-etat.ok{background:rgba(48,209,88,.08);border-color:rgba(48,209,88,.3)}
  .eq-cat{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:10px}
  .eq-ia{display:flex;gap:12px;padding:14px;border-radius:12px;background:#222226;border:1px solid #303036}.eq-ia.oui{border-color:rgba(48,209,88,.4)}
  .eq-ia .eq-p-ic .eq-ic{width:24px;height:24px}.eq-ia>div:last-child{flex:1;min-width:0;display:flex;flex-direction:column;gap:3px}
  .eq-ia b{font-size:13.5px}.eq-ia span{font-size:12px;color:var(--doux);flex:1}.eq-ia .eq-l{display:flex;align-items:center;justify-content:space-between;gap:6px;margin-top:6px}.eq-ia small{color:var(--doux);font-size:11.5px}
  .eq-barre{height:6px;border-radius:3px;background:#34343b;overflow:hidden}.eq-barre i{display:block;height:100%;background:linear-gradient(90deg,#7c5cff,#ff6d5a)}
  .eq-hf{display:flex;flex-direction:column;gap:10px;padding-top:16px;border-top:1px solid #2c2c31}.eq-hf h3{margin:0;font-size:16px}.eq-hf>p{margin:0;color:var(--doux)}
  .eq-hf #eq-hf-q{flex:1;min-width:260px;width:auto}
  .eq-hf-liste{display:flex;flex-direction:column;gap:6px}.eq-hf-liste button{display:flex;align-items:center;gap:12px;text-align:left;padding:10px 12px;border-radius:10px;border:1px solid #303036;background:#1c1c1f}
  .eq-hf-liste button:hover{border-color:var(--corail)}.eq-hf-liste .eq-p-ic{width:36px;height:36px}.eq-hf-liste .eq-ic{width:20px;height:20px}.eq-hf-liste span{flex:1;min-width:0}.eq-hf-liste .eq-p-ic{flex:none;width:36px;height:36px;border-radius:10px}
  .eq-hf-liste b{display:block;font-size:13px}.eq-hf-liste small{display:block;color:var(--doux);font-size:11.5px}.eq-hf-liste i{font-style:normal;font-size:12px;color:var(--doux)}
  .eq-hf-tete{display:flex;align-items:center;gap:12px;flex-wrap:wrap}.eq-hf-tete a{color:#5aa9ff;font-size:12px}
  .eq-autre{display:flex;gap:8px;align-items:center;font-size:12.5px;color:var(--doux);flex-wrap:wrap}.eq-autre input{width:220px;border-radius:8px;border:1px solid #3c3c44;background:#17171a;padding:7px 10px}
  .eq-lib b,.eq-lib small{width:max-content;max-width:170px;margin-left:auto;margin-right:auto;padding:0 4px;border-radius:4px;background:var(--canevas)}
  .eq-port{position:absolute;left:50%;bottom:-7px;width:12px;height:12px;margin-left:-6px;transform:rotate(45deg);background:#6b6b75;border:2px solid var(--canevas);cursor:crosshair;z-index:2;transition:background .15s}
  .eq-port:hover{background:var(--violet)}
  .eq-n.coupe .eq-boite{opacity:.45;border-style:dashed}
  .eq-o{position:absolute;width:${O}px;user-select:none;cursor:pointer}
  .eq-rond{position:relative;width:${O}px;height:${O}px;border-radius:50%;background:var(--carte);border:2px solid var(--bord);display:grid;place-items:center;box-shadow:0 5px 14px rgba(0,0,0,.35)}
  .eq-o .eq-ic{width:28px;height:28px}.eq-o:hover .eq-rond{border-color:#5a5a64}.eq-o.sel .eq-rond{border-color:var(--violet);box-shadow:0 0 0 4px rgba(139,123,255,.25)}
  .eq-o.coupe .eq-rond{opacity:.4;border-style:dashed}.eq-o.seul .eq-rond{border-color:#8a6a2a}
  .eq-o .eq-port{top:-7px;bottom:auto}.eq-o .eq-lib{top:${O + 8}px}
  .eq-svg path.o{fill:none;stroke:#6b6b75;stroke-width:1.6;stroke-dasharray:5 4}.eq-svg path.o.sel{stroke:var(--corail)}.eq-svg path.o.coupe{opacity:.35}
  .eq-svg path.ho{fill:none;stroke:transparent;stroke-width:calc(24px / var(--z,1));pointer-events:stroke;cursor:pointer}.eq-svg path.ho:hover+path.o{stroke:var(--corail)}
  .eq-droite{justify-self:end;display:flex;gap:6px;align-items:center}
  .eq-net{display:flex;align-items:center;gap:8px;font-size:12px;border:0;background:none;padding:4px 8px;border-radius:8px;color:#ffb340}.eq-net:hover{background:#26262b}
  .eq-net i{width:30px;height:17px;border-radius:9px;background:#45454d;position:relative}.eq-net i::after{content:'';position:absolute;top:2px;left:2px;width:13px;height:13px;border-radius:50%;background:#fff;transition:.2s}
  .eq-net.on{color:#5aa9ff}.eq-net.on i{background:#0a84ff}.eq-net.on i::after{left:15px}
  .eq-hl{position:absolute;right:14px;bottom:14px;font-size:12px;padding:6px 12px;border-radius:9px;background:rgba(255,159,10,.12);border:1px solid rgba(255,159,10,.35);color:#ffb340}
  .eq-pal{display:flex;flex-direction:column;gap:6px}.eq-pal button{display:flex;align-items:center;gap:12px;text-align:left;padding:10px 12px;border-radius:10px;border:1px solid #303036;background:#1a1a1d}
  .eq-pal button:hover{border-color:var(--corail);background:#232327}.eq-pal .eq-p-ic{width:38px;height:38px}.eq-pal .eq-ic{width:22px;height:22px}
  .eq-pal b{display:block;font-size:13px}.eq-pal small{display:block;color:var(--doux);font-size:11.5px;font-weight:400;margin-top:1px}
  .eq-puces.outs button{display:flex;align-items:center;gap:6px}.eq-puces.outs .eq-ic{width:14px;height:14px;stroke-width:2.2}
  .eq-alerte{font-size:12px;padding:8px 10px;border-radius:8px;background:rgba(255,159,10,.1);border:1px solid rgba(255,159,10,.3);color:#ffc266;line-height:1.4}
  .eq-aide-p{margin:0;font-size:12px;color:var(--doux);line-height:1.5}
  .eq-m.outil{align-self:flex-start;display:flex;align-items:center;gap:6px;font-size:11.5px;color:var(--doux);padding:0 4px}.eq-m.outil svg,.eq-et.outil svg,.eq-detail h4>svg:not(.eq-ic){width:13px;height:13px;fill:none;stroke:currentColor;stroke-width:2;flex:none}
  .eq-et.outil{padding-left:40px;font-size:11.5px;color:var(--doux)}

  .eq-ias{min-height:0;padding:22px 28px 40px;gap:22px}
  .eq-sect{display:flex;flex-direction:column;gap:12px}.eq-sect>h3{margin:0;font-size:16px;display:flex;align-items:center;gap:10px}.eq-sect>p{margin:-6px 0 0;color:var(--doux);font-size:12.5px;line-height:1.5}
  .eq-pc{display:flex;align-items:center;gap:16px;flex-wrap:wrap;padding:16px 18px;border-radius:16px;background:linear-gradient(135deg,rgba(124,92,255,.16),rgba(255,109,90,.1));border:1px solid rgba(139,123,255,.28)}
  .eq-pc>span{width:44px;height:44px;border-radius:13px;display:grid;place-items:center;background:linear-gradient(135deg,#7c5cff,#ff6d5a);flex:none}.eq-pc>span svg{width:22px;height:22px;fill:none;stroke:#fff;stroke-width:1.8}
  .eq-pc b{display:block;font-size:14px}.eq-pc small{color:var(--doux);font-size:12px;line-height:1.5}.eq-pc .eq-chips{margin-left:auto;display:flex;gap:6px;flex-wrap:wrap}
  .eq-chip{font-size:11.5px;padding:4px 10px;border-radius:20px;background:rgba(0,0,0,.3);border:1px solid rgba(255,255,255,.1);white-space:nowrap}
  .eq-k-grille{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:12px}
  .eq-k{position:relative;display:flex;flex-direction:column;gap:10px;padding:16px;border-radius:16px;background:#202024;border:1px solid #303036;transition:border-color .15s,transform .15s}
  .eq-k:hover{border-color:#46464f;transform:translateY(-2px)}.eq-k.oui{border-color:rgba(48,209,88,.35);background:linear-gradient(180deg,rgba(48,209,88,.06),#202024 60%)}
  .eq-k-h{display:flex;align-items:center;gap:12px;min-width:0}
  .eq-k-ic{width:42px;height:42px;border-radius:12px;flex:none;display:grid;place-items:center;background:color-mix(in srgb,var(--c) 22%,#1a1a1d);border:1px solid color-mix(in srgb,var(--c) 45%,transparent);color:var(--c)}.eq-k-ic .eq-ic{width:22px;height:22px}
  .eq-k-h>div{min-width:0}.eq-k-h b{display:block;font-size:13.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.eq-k-h small{font-size:11.5px;color:var(--doux)}
  .eq-k p{margin:0;font-size:12px;line-height:1.5;color:var(--doux);flex:1}
  .eq-k-b{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.eq-k-b .eq-btn{margin-left:auto}.eq-k-b small{font-size:11.5px;color:var(--doux)}
  .eq-cons{align-self:flex-start;display:inline-flex;align-items:center;gap:6px;font-size:11px;font-weight:600;padding:3px 9px;border-radius:20px}
  .eq-cons::before{content:'';width:6px;height:6px;border-radius:50%;background:currentColor}
  .eq-cons.v{color:#30d158;background:rgba(48,209,88,.12)}.eq-cons.o{color:#ff9f0a;background:rgba(255,159,10,.12)}.eq-cons.r{color:#ff6961;background:rgba(255,69,58,.12)}
  .eq-dl{display:flex;flex-direction:column;gap:8px;padding:14px;border-radius:16px;background:#1d1d21;border:1px solid rgba(124,92,255,.35);box-shadow:0 10px 30px rgba(0,0,0,.25)}
  .eq-dl h3{margin:0 0 2px;font-size:14px;display:flex;align-items:center;gap:8px}.eq-dl h3 i{width:8px;height:8px;border-radius:50%;background:#7c5cff;animation:eqpouls 1.2s infinite}
  @keyframes eqpouls{50%{opacity:.3}}
  .eq-dl-l{display:grid;grid-template-columns:1fr auto;gap:4px 12px;align-items:center;padding:10px 12px;border-radius:12px;background:#25252a}
  .eq-dl-l b{font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.eq-dl-l .eq-barre{grid-column:1/-1;height:8px}.eq-dl-l small{font-size:11.5px;color:var(--doux)}.eq-dl-l small.d{text-align:right}
  .eq-dl-l .eq-btn{grid-row:1;grid-column:2}
  .eq-barre i{transition:width .6s}
  .eq-pil{display:flex;align-items:center;gap:7px;font-size:12px;border:1px solid rgba(124,92,255,.45);background:rgba(124,92,255,.14);color:#c9bfff;padding:4px 10px;border-radius:20px}.eq-pil[hidden]{display:none}
  .eq-pil i{width:7px;height:7px;border-radius:50%;background:#8b7bff;animation:eqpouls 1.2s infinite}
  .eq-plus{align-self:center;margin-top:4px}
  .eq-rap{display:inline-block;font-size:10px;font-weight:700;padding:1px 6px;border-radius:6px;color:#30d158;background:rgba(48,209,88,.14)}
  .eq-mem{display:flex;flex-direction:column;gap:10px;padding:16px 18px;border-radius:16px;background:#1d1d21;border:1px solid #303036}
  .eq-mem-h{display:flex;align-items:center;gap:12px;flex-wrap:wrap}.eq-mem-h b{font-size:14px}.eq-mem-h small{color:var(--doux);font-size:12px}.eq-mem-h .eq-net{margin-left:auto}
  .eq-mem p{margin:0;font-size:12px;line-height:1.55;color:var(--doux)}.eq-mem-l{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.eq-mem-l small{color:var(--doux);font-size:12px}
  .eq-hf-liste button{transition:border-color .15s,background .15s}.eq-hf-liste button:hover{background:#232327}
  .eq-hf-liste .eq-cons{margin-top:4px}
  .eq-gr{display:flex;flex-direction:column;gap:12px;padding:18px;border-radius:18px;background:#202024;border:1px solid #303036;transition:transform .15s,border-color .15s}.eq-gr:hover{transform:translateY(-2px);border-color:var(--c)}
  .eq-gr-h{display:flex;align-items:center;gap:12px}.eq-gr-h>span{width:44px;height:44px;border-radius:13px;display:grid;place-items:center;background:linear-gradient(135deg,var(--c),color-mix(in srgb,var(--c) 40%,#7c5cff));flex:none}
  .eq-gr-h>span svg{width:22px;height:22px;fill:none;stroke:#fff;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}.eq-gr-h b{display:block;font-size:14.5px}.eq-gr-h small{font-size:12px;color:var(--doux)}
  .eq-gr-ch{display:flex;align-items:center;flex-wrap:wrap;gap:6px}.eq-gr-ch span{font-size:11.5px;padding:4px 9px;border-radius:8px;background:#2a2a30;border:1px solid #36363d}.eq-gr-ch em{font-style:normal;color:var(--doux);font-size:12px}
  .eq-gr-ch span.o{border-style:dashed;color:#ffcc4d}
  .eq-onglets button{white-space:nowrap}@media(max-width:1450px){.eq-top{display:flex;flex-wrap:wrap}.eq-droite{margin-left:auto}.eq-onglets{order:3;flex:1 0 100%;overflow-x:auto;box-sizing:border-box}.eq-onglets button{flex:1 0 auto}}
  #eq-av{position:absolute;left:50%;top:12px;transform:translateX(-50%);width:min(420px,60%);padding:9px 14px 11px;border-radius:12px;background:#1a1a1df2;border:1px solid var(--corail);display:grid;grid-template-columns:auto 1fr;gap:2px 10px;align-items:baseline;z-index:3;pointer-events:none}#eq-av b{font-size:17px;font-variant-numeric:tabular-nums}#eq-av span{font-size:12px;color:var(--doux);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#eq-av p{grid-column:1/-1;margin:4px 0 0;height:7px;border-radius:5px;background:#0d0d0f;overflow:hidden}#eq-av i{display:block;height:100%;border-radius:5px;background:linear-gradient(90deg,var(--corail),var(--violet));transition:width .8s}
  .eq-gr.ici{border-color:var(--c)}.eq-gr textarea,.eq-vite input{width:100%;box-sizing:border-box;background:#17171a;border:1px solid #3a3a41;border-radius:10px;padding:9px 11px;font-size:13px;resize:none;outline:none}.eq-gr textarea:focus,.eq-vite input:focus{border-color:var(--corail)}
  .eq-gr-b{display:flex;gap:8px;flex-wrap:wrap}.eq-vite{display:flex;gap:8px}.eq-vite input{flex:1;min-width:0}.eq-vite .eq-btn{flex:none}
  .eq-mien{display:flex;align-items:center;gap:10px;padding:10px 14px;border-radius:12px;background:#202024;border:1px solid #303036}.eq-mien.ici{border-color:var(--vert)}.eq-mien>div{flex:1;min-width:0}.eq-mien b{display:block;font-size:13.5px}.eq-mien small{color:var(--doux);font-size:12px}.eq-mien .eq-btn.rouge{margin-left:0}
  .eq-gr p{margin:0;font-size:12.5px;line-height:1.5;color:var(--doux);flex:1}.eq-gr .eq-btn{align-self:flex-start}
  .eq-am{position:fixed;inset:0;z-index:50;display:grid;place-items:center;background:rgba(0,0,0,.55);backdrop-filter:blur(4px)}.eq-am[hidden]{display:none}
  .eq-am>div{width:min(560px,92vw);display:flex;flex-direction:column;gap:12px;padding:22px;border-radius:20px;background:#1c1c20;border:1px solid #34343b;box-shadow:0 30px 80px rgba(0,0,0,.5)}
  .eq-am h3{margin:0;font-size:17px;display:flex;align-items:center;gap:10px}.eq-am h3 span{width:34px;height:34px;border-radius:10px;display:grid;place-items:center;background:linear-gradient(135deg,#d97757,#7c5cff)}
  .eq-am h3 svg{width:18px;height:18px;fill:none;stroke:#fff;stroke-width:2}
  .eq-am p{margin:0;font-size:12.5px;line-height:1.5;color:var(--doux)}
  .eq-am textarea{min-height:110px;resize:vertical;border-radius:12px;border:1px solid #3c3c44;background:#141417;color:var(--txt);padding:12px;font:inherit;font-size:13px}
  .eq-am-bas{display:flex;gap:8px;justify-content:flex-end;flex-wrap:wrap}
  .eq-am-et{font-size:12.5px;padding:10px 12px;border-radius:12px;background:#25252a;white-space:pre-wrap;line-height:1.5;max-height:200px;overflow:auto}
  .eq-am-et.en{border:1px solid rgba(124,92,255,.4)}.eq-am-et.ok{border:1px solid rgba(48,209,88,.4)}.eq-am-et.ko{border:1px solid rgba(255,69,58,.4)}
  .eq-amb{display:flex;align-items:center;gap:7px;font-size:12px;padding:5px 11px;border-radius:9px;border:0;color:#fff;background:linear-gradient(135deg,#d97757,#7c5cff)}.eq-amb svg{width:14px;height:14px;fill:none;stroke:#fff;stroke-width:2}
  .eq-amb.en{animation:eqpouls 1.4s infinite}

  .eq-top{background:linear-gradient(180deg,#1d1d21,#19191c);box-shadow:0 1px 0 rgba(255,255,255,.03)}
  .eq-logo{box-shadow:0 4px 14px rgba(124,92,255,.35)}
  .eq-c{background-color:#1a1a1e;background-image:radial-gradient(circle,rgba(255,255,255,.11) 1px,transparent 1.3px),radial-gradient(1200px 500px at 20% -10%,rgba(124,92,255,.10),transparent 60%),radial-gradient(900px 500px at 100% 110%,rgba(255,109,90,.08),transparent 60%)}
  .eq-boite{border-radius:18px;background:linear-gradient(160deg,#34343b,#26262b 60%);border:1.5px solid #44444d;box-shadow:0 10px 26px rgba(0,0,0,.45),inset 0 1px 0 rgba(255,255,255,.06)}
  .eq-boite::after{content:'';position:absolute;inset:-1.5px;border-radius:inherit;padding:1.5px;background:linear-gradient(140deg,color-mix(in srgb,var(--c,#8b7bff) 70%,transparent),transparent 55%);-webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;mask-composite:exclude;pointer-events:none;opacity:.8}
  .eq-n:hover .eq-boite{transform:translateY(-2px);transition:transform .15s,border-color .2s,box-shadow .2s}
  .eq-rond{background:linear-gradient(160deg,#34343b,#26262b);border:1.5px solid #44444d;box-shadow:0 8px 20px rgba(0,0,0,.45),inset 0 1px 0 rgba(255,255,255,.06)}
  .eq-centre .eq-go{background:linear-gradient(135deg,#ff6d5a,#ff3d77);border:0;box-shadow:0 8px 22px rgba(255,77,100,.35)}
  .eq-bas{background:#18181b}
  .eq-bl{position:fixed;right:18px;bottom:18px;z-index:60;width:340px;border-radius:14px;overflow:hidden;background:#17171b;border:1px solid #34343c;box-shadow:0 12px 40px #0009}
  .eq-bl.petit{width:180px}
  #eq-ce-c label{display:flex;flex-direction:column;gap:5px;font-size:12px;font-weight:600;color:#c5c5ce}
  #eq-ce-c input,#eq-ce-c select{border-radius:8px;border:1px solid #3c3c44;background:#17171a;color:#eee;padding:8px 10px;font-size:13px;font-weight:400;outline:none;font-family:inherit}
  #eq-ce-c input::placeholder{color:#777}#eq-ce-c select option{background:#17171a;color:#eee}
  #eq-ce-c input:focus,#eq-ce-c select:focus{border-color:#6c6cff}
  #eq-ce-c label select{width:100%;box-sizing:border-box}#eq-ce-c label{padding-left:1px}
  #fen-journal:has(#eq-bl:not(.petit)) .eq-ias{padding-bottom:310px}
  .eq-graphe{position:relative;height:480px;border-radius:16px;overflow:hidden;background:radial-gradient(ellipse at 50% 45%,#16161d 0%,#060608 75%);border:1px solid #26262d;margin:6px 0 4px}
  .eq-graphe canvas{display:block;width:100%;height:100%;cursor:grab}.eq-graphe canvas.tient{cursor:grabbing}
  .eq-gr-info{position:absolute;left:12px;bottom:12px;right:12px;max-width:560px;padding:10px 12px;border-radius:12px;background:#000c;border:1px solid #333;font-size:12.5px;color:#eee;display:flex;gap:10px;align-items:center}
  .eq-gr-info small{color:#999}.eq-gr-aide{position:absolute;right:12px;top:10px;font-size:11px;color:#777}
  .eq-bl-tab{position:fixed;right:18px;bottom:18px;z-index:60;display:flex;align-items:center;gap:7px;padding:8px 14px;border-radius:20px;background:#202026;border:1px solid #34343c;color:#ddd;font-size:12px;cursor:pointer;box-shadow:0 6px 20px #0008}
  .eq-es{position:fixed;right:18px;bottom:18px;z-index:62;width:min(560px,calc(100vw - 36px));height:min(470px,70vh);display:flex;flex-direction:column;border-radius:14px;overflow:hidden;background:#17171b;border:1px solid #34343c;box-shadow:0 12px 40px #000a;color:#ddd}
  .eq-es.grand{inset:24px;width:auto;height:auto}.eq-es.bouge iframe{pointer-events:none}.eq-es .eq-bl-h i,.eq-es-tab.eq-bl-tab i{background:#ffb340}
  .eq-es .eq-bl-h b{flex:none}.eq-es select{flex:1;min-width:0;background:#17171b;color:#ddd;border:1px solid #34343c;border-radius:6px;font:inherit;font-size:12px;padding:3px 6px}
  .eq-es-f{display:flex;gap:4px;padding:6px 10px;overflow-x:auto;flex:none}.eq-es-f:empty{display:none}.eq-es-f button{flex:none;background:none;border:0;color:#aaa;font:inherit;font-size:12px;padding:3px 9px;border-radius:6px;cursor:pointer}.eq-es-f button.on,.eq-es-f button:hover{background:#ffffff18;color:#fff}
  .eq-es-v{flex:1;min-height:0;display:flex}.eq-es-v iframe{flex:1;border:0;background:#fff}.eq-es-v pre{flex:1;margin:0;padding:12px;overflow:auto;font-size:12px;background:#111114;user-select:text}.eq-es-v p{margin:auto;padding:20px;max-width:320px;text-align:center;font-size:13px;color:#aaa}
  .eq-es-b{display:flex;align-items:center;gap:8px;padding:8px 10px;background:#202026}.eq-es-b small{flex:1;font-size:12px;color:#aaa}
  .eq-es-tab.eq-bl-tab{bottom:62px}
  .eq-bl-tab:hover{background:#2a2a31;color:#fff}.eq-bl-tab i{width:8px;height:8px;border-radius:50%;background:#f5792a}
  .eq-bl-h{display:flex;align-items:center;gap:6px;padding:7px 10px;font-size:12px;color:#ddd;background:#202026;cursor:move}
  .eq-bl-h b{flex:1;font-weight:600}.eq-bl-h i{width:8px;height:8px;border-radius:50%;background:#f5792a}
  .eq-bl-h button{background:none;border:0;color:#aaa;cursor:pointer;font-size:12px;padding:2px 5px;border-radius:6px}.eq-bl-h button:hover{background:#ffffff14;color:#fff}
  .eq-bl img{display:block;width:100%;background:#3a3a3a}
  .eq-act{position:fixed;right:372px;bottom:18px;z-index:61;width:460px;height:min(620px,72vh);display:flex;flex-direction:column;border-radius:14px;overflow:hidden;background:#111114;border:1px solid #34343c;box-shadow:0 12px 40px #000a}
  .eq-act.petit{height:220px}
  .eq-act .eq-bl-h i{background:#5ad17a;animation:eqpouls 1.4s infinite}@keyframes eqpouls{50%{opacity:.25}}
  .eq-act-l{flex:1;overflow:auto;padding:8px 10px 14px;display:flex;flex-direction:column;gap:8px;font-size:12.5px;color:#ddd}
  .eq-act-e{border-radius:10px;padding:8px 10px;background:#1b1b20;border-left:3px solid #555}
  .eq-act-e header{display:flex;gap:8px;align-items:baseline;font-weight:600;color:#fff;margin-bottom:4px}.eq-act-e header small{margin-left:auto;font-weight:400;color:#777}
  .eq-act-e pre{margin:4px 0 0;padding:8px;border-radius:8px;background:#0b0b0d;color:#cfe3ff;font:11.5px/1.45 Consolas,monospace;white-space:pre-wrap;word-break:break-word;max-height:260px;overflow:auto}
  .eq-act-e p{margin:2px 0;white-space:pre-wrap;word-break:break-word;color:#ccc}
  .eq-act-e .res{color:#9a9aa5;font-size:11.5px}.eq-act-e .res.err{color:#ff8a80}
  .eq-act-e img{display:block;max-width:100%;max-height:340px;margin-top:6px;border-radius:8px;cursor:zoom-in}
  .eq-act-e.pense{border-color:#9aa0ff}.eq-act-e.outil{border-color:#f5792a}.eq-act-e.yeux{border-color:#5ad1ff}.eq-act-e.etape{border-color:#fff;background:#22222a}.eq-act-e.note{border-color:#5ad17a;background:#15261a}
  .eq-act-vide{color:#777;text-align:center;margin:auto;padding:20px}
  .eq-act-tab{right:190px}.eq-act-tab i{background:#5ad17a}
  .eq-ref{display:flex;gap:10px;align-items:center}.eq-ref img{width:84px;height:64px;object-fit:cover;border-radius:8px;border:1px solid #333}
  </style>`;

  // ---------- petites aides ----------
  const modeleNom = m => m === 'claude' ? 'Claude (en ligne)' : String(m || '').replace(/:latest$/, '');
  const installee = n => (E.modeles || []).some(m => m.nom === n || m.nom === n + ':latest' || m.nom.split(':')[0] === n);
  const COUL = [['claude', '#e08a68'], ['llama', '#5b9bff'], ['qwen', '#a48bff'], ['mistral', '#ff9a4d'], ['gemma', '#3cc9ad'], ['deepseek', '#6c86ff'], ['phi', '#5fcf6f']];
  const couleur = m => (COUL.find(([k]) => String(m || '').startsWith(k)) || [0, '#c9c9d2'])[1];
  const icone = m => m === 'claude' ? IC.claude : IC.robot;
  const TOUT = {
    web: { t: 'Internet', ic: 'globe', c: '#5aa9ff', d: 'Chercher sur Internet et lire des pages.' },
    site: { t: 'Site internet', ic: 'site', c: '#3cc9ad', d: 'Lire un site précis, et seulement lui.' },
    connecteur: { t: 'Compte connecté', ic: 'prise', c: '#e08a68', d: 'Gmail, Google Drive, Notion… (avec Claude seulement).' },
    appli: { t: 'Appli du PC', ic: 'cube', c: '#ff6b6b', d: 'Piloter une appli de ton PC.' },
  };
  const APPLIS = { solidworks: ['SolidWorks', 'cube', 'Voir le document ouvert, ouvrir un fichier, lire et changer une cote, masse, propriétés, reconstruire, exporter en PDF / STEP / STL / DXF.'], programmes: ['Programmes du PC', 'fenetre', 'Ouvrir un programme, un fichier ou un dossier du PC.'], navigateur: ['Navigateur des IA', 'globe', 'L\'IA utilise un navigateur à part où tu t\'es connecté toi-même (Gmail, Agenda, Drive, YouTube, tes sites…) : elle lit les pages en texte, clique, remplit, sans Claude et sans capture d\'écran.'], blender: ['Blender', 'cube', 'Ouvrir Blender, voir les objets de la scène, créer et modifier en Python, faire un rendu, exporter (STL, OBJ, GLB, FBX…), enregistrer.'], essai: ['Dossier d\'essai', 'fenetre', 'L\'IA crée de vrais fichiers dans un dossier à part (C:\\Projets\\essais) et les teste. Tu vois l\'aperçu dans l\'app. Rien n\'est installé ni lancé sur ton PC.'], testeur: ['Tester une appli', 'oeil', 'L\'IA utilise l\'appli comme un humain : appuie sur les boutons, remplit les champs, tape des touches, fait défiler, puis te fait un rapport des bugs. Marche sur une fenêtre du PC ou sur le téléphone branché en USB.'] };
  const EN_LIGNE = ['web', 'site', 'connecteur'];
  const lesOutils = () => E.equipe.outils || [];
  const parO = id => lesOutils().find(o => o.id === id);
  const outilsDe = id => (E.equipe.branches || []).filter(b => b[1] === id).map(b => parO(b[0])).filter(Boolean);
  const icO = o => IC[o.type === 'appli' ? (APPLIS[o.appli]?.[1] || 'cube') : TOUT[o.type].ic];
  const nomO = o => o.nom || (o.type === 'appli' && o.appli === 'testeur' ? 'Tester : ' + (o.cible || 'à choisir') : o.type === 'appli' ? APPLIS[o.appli]?.[0] || 'Appli' : o.type === 'site' && o.url ? o.url.replace(/^https?:\/\/(www\.)?/, '').replace(/\/$/, '') : o.type === 'connecteur' && o.connecteur ? o.connecteur.replace(/^claude\.ai /, '') : TOUT[o.type].t);
  const coupe = o => E.equipe.hors_ligne && EN_LIGNE.includes(o.type);
  const agents = () => E.equipe.agents;
  const parId = id => agents().find(a => a.id === id);
  const parNom = n => agents().find(a => a.nom === n);
  const tourne = () => ['en cours', 'question'].includes(E.mission.etat);
  const comptes = () => { const n = {}; (E.mission.messages || []).forEach(m => { if (!m.outil) n[m.de] = (n[m.de] || 0) + 1; }); return n; };
  const heure = t => t ? new Date(t * 1000).toLocaleTimeString('fr-FR') : '';
  const duree = ms => ms == null ? '' : ms < 1000 ? ms + ' ms' : ms < 60000 ? (ms / 1000).toFixed(1).replace('.', ',') + ' s' : Math.floor(ms / 60000) + ' min ' + Math.round(ms % 60000 / 1000) + ' s';
  const decl = () => {                            // le nœud de départ « Quand tu écris une mission »
    if (D) return D;
    const ag = agents(); if (!ag.length) return { x: 60, y: 120 };
    return { x: Math.min(...ag.map(a => a.x)) - 230, y: Math.round(ag.reduce((s, a) => s + a.y, 0) / ag.length) };
  };
  const racines = () => { const entrants = new Set(E.equipe.liens.map(l => l[1])), sd = E.equipe.sans_depart || []; return agents().filter(a => !entrants.has(a.id) && !sd.includes(a.id)); };
  const enPause = a => (E.equipe.sans_depart || []).includes(a.id) && !E.equipe.liens.some(l => l[1] === a.id);

  // ---------- canevas ----------
  function noeuds() {
    const ag = agents(), M = E.mission, ordre = E.ordre || [], n = comptes(), d = decl();
    const sorties = new Set(E.equipe.liens.map(l => l[0]));
    let h = `<div class="eq-n decl${(M.messages || []).length ? ' fait' : ''}" data-n="decl" style="left:${d.x}px;top:${d.y}px"><div class="eq-boite"><span class="eq-eclair">${IC.eclair}</span>${IC.chat}<i class="eq-out" data-out="decl"></i>${(M.messages || []).length ? `<span class="eq-ok">${IC.ok}</span>` : ''}</div><div class="eq-lib"><b>Quand tu écris une mission</b><small>dans le chat, en bas</small></div></div>`;
    if (!ag.length) h += `<div class="eq-stub" data-stubde="decl" style="left:${d.x + N + 8}px;top:${d.y + N / 2 - 12}px"><i></i><button data-stub="decl" title="Ajouter une IA">+</button><span>Ajoute ta première IA</span></div>`;
    for (const a of ag) {
      const c = n[a.nom] || 0, parle = M.qui === a.nom && M.etat === 'en cours';
      h += `<div class="eq-n${enPause(a) ? ' pause' : ''}${a.seule ? ' seule' : ''}${sel === a.id ? ' sel' : ''}${parle ? ' parle' : c ? ' fait' : ''}${a.modele === 'claude' && E.equipe.hors_ligne ? ' coupe' : ''}" data-n="${ech(a.id)}" style="left:${a.x}px;top:${a.y}px" title="Clique pour régler, glisse pour déplacer">
        <div class="eq-boite" style="--c:${couleur(a.modele)}"><i class="eq-in"></i>${icone(a.modele)}<i class="eq-out" data-out="${ech(a.id)}" title="Tire vers une autre IA pour les relier"></i><i class="eq-port" data-outport="${ech(a.id)}" title="Clique ou tire pour lui donner un outil"></i><em class="eq-num">${ordre.indexOf(a.id) + 1}</em>${parle ? '<span class="eq-tourne"></span>' : c ? `<span class="eq-ok">${IC.ok}${c > 1 ? c : ''}</span>` : ''}</div>
        <div class="eq-lib"><b>${ech(a.nom)}</b><small>${ech(a.modele === 'claude' && E.equipe.hors_ligne ? 'Claude : coupé (hors ligne)' : modeleNom(a.modele) + (a.modele !== 'claude' && a.yeux ? ' + yeux ' + modeleNom(a.yeux) : ''))}</small>${a.role ? '' : '<small class="eq-arole">pas encore de travail</small>'}${a.seule ? '<span class="eq-seule">indépendante</span>' : ''}${enPause(a) ? '<span class="eq-seule" style="color:#9a9aa5;background:#2a2a30">ne reçoit pas la mission</span>' : ''}</div></div>`;
      if (!sorties.has(a.id) && !a.seule) h += `<div class="eq-stub" data-stubde="${ech(a.id)}" style="left:${a.x + N + 8}px;top:${a.y + N / 2 - 12}px"><i></i><button data-stub="${ech(a.id)}" title="Ajouter une IA après celle-ci">+</button></div>`;
    }
    for (const o of lesOutils()) {
      const br = (E.equipe.branches || []).filter(b => b[0] === o.id).length;
      h += `<div class="eq-o${selO === o.id ? ' sel' : ''}${coupe(o) ? ' coupe' : ''}${br ? '' : ' seul'}" data-o="${ech(o.id)}" style="left:${o.x}px;top:${o.y}px" title="Clique pour régler, glisse pour déplacer"><div class="eq-rond" style="--c:${TOUT[o.type].c}"><i class="eq-port" data-oport="${ech(o.id)}" title="Tire vers une IA pour la brancher"></i>${icO(o)}</div><div class="eq-lib"><b>${ech(nomO(o))}</b><small>${coupe(o) ? 'coupé (hors ligne)' : br ? TOUT[o.type].t : 'branché sur aucune IA'}</small></div></div>`;
    }
    return h;
  }
  const arc = (x1, y1, x2, y2) => { const c = Math.max(60, Math.abs(x2 - x1) / 2); return `M${x1},${y1} C${x1 + c},${y1} ${x2 - c},${y2} ${x2},${y2}`; };
  function liens() {
    const svg = L.querySelector('#eq-svg'), extra = L.querySelector('#eq-extra'); if (!svg) return;
    const n = comptes(), d = decl(), M = E.mission;
    let h = '', x = '';
    const trait = (x1, y1, x2, y2, actif, etiq, i, dep) => {
      const p = arc(x1, y1, x2, y2), mx = (x1 + x2) / 2, my = (y1 + y2) / 2, choisi = dep ? depSel === dep : i != null && i === lienSel;
      h += `${i != null ? `<path class="h" data-lien="${i}" d="${p}"/>` : dep ? `<path class="h" data-dep="${ech(dep)}" d="${p}"/>` : ''}<path class="l${actif ? ' actif' : ''}${choisi ? ' sel' : ''}" d="${p}"/><circle class="pt${actif ? ' actif' : ''}" cx="${x2}" cy="${y2}" r="0"/>`;
      if (etiq) h += `<text x="${mx}" y="${my - 8}">${ech(etiq)}</text>`;
      if (choisi) x += `<button class="eq-poub" ${dep ? `data-poubdep="${ech(dep)}"` : `data-poub="${i}"`} style="left:${mx - 15}px;top:${my - 15}px" title="Couper ce fil (ou touche Suppr)">${IC.poub}</button>`;
    };
    const lancee = (M.messages || []).length > 0;
    racines().forEach(a => trait(d.x + N + 2, d.y + N / 2, a.x - 6, a.y + N / 2, lancee, lancee ? 'mission' : '', null, a.id));
    E.equipe.liens.forEach(([de, vers], i) => {
      const A = parId(de), B = parId(vers); if (!A || !B) return;
      const c = n[A.nom] || 0;
      trait(A.x + N + 2, A.y + N / 2, B.x - 6, B.y + N / 2, c > 0, c ? `${c} message${c > 1 ? 's' : ''}` : '', i);
    });
    (E.equipe.branches || []).forEach(([oid, aid], i) => {
      const o = parO(oid), a = parId(aid); if (!o || !a) return;
      const x1 = a.x + N / 2, y1 = a.y + N + 6, x2 = o.x + O / 2, y2 = o.y - 6, c = Math.max(40, Math.abs(y2 - y1) / 2);
      const p = `M${x1},${y1} C${x1},${y1 + c} ${x2},${y2 - c} ${x2},${y2}`;
      h += `<path class="ho" data-branche="${i}" d="${p}"/><path class="o${i === brSel ? ' sel' : ''}${coupe(o) ? ' coupe' : ''}" d="${p}"/>`;
      if (i === brSel) x += `<button class="eq-poub" data-deb="${i}" style="left:${(x1 + x2) / 2 - 15}px;top:${(y1 + y2) / 2 - 15}px" title="Débrancher cet outil">${IC.poub}</button>`;
    });
    svg.innerHTML = `<g transform="translate(3000,3000)">${h}<path id="eq-tmp" class="l tmp" d=""/></g>`;
    svg.setAttribute('viewBox', '0 0 6000 6000');
    extra.innerHTML = x;
  }
  function dessinerCanevas(force) {
    const z = L.querySelector('#eq-noeuds'); if (!z || geste) return;
    const h = noeuds();
    if (force || z.dataset.h !== h) { z.innerHTML = h; z.dataset.h = h; }
    liens(); conseil();
  }
  function appliquer() {
    const m = L.querySelector('#eq-monde'), c = L.querySelector('#eq-c'); if (!m || !V) return;
    m.style.transform = `translate(${V.x}px,${V.y}px) scale(${V.k})`;
    m.style.setProperty('--z', V.k);   // fils toujours faciles à cliquer, même dézoomé
    c.style.backgroundSize = `${22 * V.k}px ${22 * V.k}px`; c.style.backgroundPosition = `${V.x}px ${V.y}px`;
    L.querySelector('#eq-zoom').textContent = Math.round(V.k * 100) + ' %';
    localStorage.setItem('eq-vue', JSON.stringify(V));
  }
  function ajuster() {
    const c = L.querySelector('#eq-c'); if (!c || !c.clientWidth) return;
    const pts = [decl(), ...agents(), ...lesOutils()];
    const x0 = Math.min(...pts.map(p => p.x)) - 40, y0 = Math.min(...pts.map(p => p.y)) - 20, x1 = Math.max(...pts.map(p => p.x)) + N + 80, y1 = Math.max(...pts.map(p => p.y)) + N + 60;
    const k = Math.max(.35, Math.min(1.15, (c.clientWidth - 80) / (x1 - x0), (c.clientHeight - 150) / (y1 - y0)));
    V = { k, x: (c.clientWidth - (x1 - x0) * k) / 2 - x0 * k, y: (c.clientHeight - 60 - (y1 - y0) * k) / 2 - y0 * k + 10 };
    appliquer();
  }
  function zoomer(f, cx, cy) {
    const c = L.querySelector('#eq-c'), r = c.getBoundingClientRect();
    const px = cx == null ? r.width / 2 : cx - r.left, py = cy == null ? r.height / 2 : cy - r.top;
    const k = Math.max(.3, Math.min(2, V.k * f));
    V = { k, x: px - (px - V.x) * k / V.k, y: py - (py - V.y) * k / V.k }; appliquer();
  }
  const monde = (cx, cy) => { const r = L.querySelector('#eq-c').getBoundingClientRect(); return { x: (cx - r.left - V.x) / V.k, y: (cy - r.top - V.y) / V.k }; };
  async function ranger() {                       // met les IA en colonnes, dans l'ordre des flèches
    const niv = {}, ordre = E.ordre || [];
    for (const id of ordre) niv[id] = Math.max(0, ...E.equipe.liens.filter(l => l[1] === id && niv[l[0]] != null).map(l => niv[l[0]] + 1));
    const col = {}; ordre.forEach(id => (col[niv[id]] ||= []).push(id));
    const haut = Math.max(1, ...Object.values(col).map(c => c.length));
    D = { x: 0, y: (haut - 1) * 85 }; localStorage.setItem('eq-decl', JSON.stringify(D));
    for (const [n, ids] of Object.entries(col)) for (const [i, id] of ids.entries()) {
      const a = parId(id), x = 240 + n * 230, y = D.y + (i - (ids.length - 1) / 2) * (lesOutils().length ? 320 : 170);
      a.x = x; a.y = Math.round(y); await post({ action: 'placer', id, x: a.x, y: a.y });
    }
    const fait = new Set();
    for (const a of agents()) {
      const os = outilsDe(a.id).filter(o => !fait.has(o.id));
      for (const [i, o] of os.entries()) { fait.add(o.id); o.x = Math.round(a.x + N / 2 - O / 2 + (i - (os.length - 1) / 2) * 100); o.y = a.y + 200; await post({ action: 'placer_outil', id: o.id, x: o.x, y: o.y }); }
    }
    dessinerCanevas(true); ajuster();
  }

  function conseil() {
    const z = L.querySelector('#eq-conseil'); if (!z) return;
    const ag = agents(), M = E.mission;
    let t;
    if (!E.ollama.installe && !ag.length) t = '<b>Étape 0</b><span>Va dans l\'onglet <kbd>IA installées</kbd> pour installer le moteur des IA gratuites (1 clic). Sinon tu peux utiliser Claude.</span>';
    else if (!ag.length) t = '<b>Étape 1</b><span>Touche le <kbd>+</kbd> à droite du nœud de départ pour ajouter ta première IA.</span>';
    else if (ag.some(a => !a.role)) t = '<b>Étape 2</b><span>Clique une IA marquée « pas encore de travail » pour lui dire quoi faire.</span>';
    else if (ag.length === 1) t = '<b>Astuce</b><span>Une équipe, c\'est mieux à plusieurs : touche le <kbd>+</kbd> après ton IA pour en ajouter une qui travaille après elle.</span>';
    else if (E.equipe.hors_ligne && ag.some(a => a.modele === 'claude') && !tourne()) t = '<b>Hors ligne</b><span>Claude et les outils Internet sont coupés (en pointillés). Les IA locales travaillent seules sur ton PC.</span>';
    else if (!(M.messages || []).length) t = '<b>Étape 3</b><span>Écris ta mission dans le chat en bas, puis <kbd>Entrée</kbd>. Elles parleront dans l\'ordre des flèches (le numéro sur chaque IA).</span>';
    else if (tourne()) t = `<b>En cours</b><span>${M.qui ? ech(M.qui) + ' travaille (en orange). ' : ''}Les flèches vertes montrent le chemin déjà parcouru.</span>`;
    else t = '<b>Astuce</b><span>Clique le losange sous une IA pour lui donner un outil (Internet, un site, un compte, SolidWorks…). Tire le rond à droite pour relier deux IA.</span>';
    if (z.dataset.h !== t) { z.innerHTML = t; z.dataset.h = t; }
  }

  // ---------- panneau de réglage d'une IA ----------
  function panneau() {
    const z = L.querySelector('#eq-panneau'); if (!z) return;
    const a = parId(sel), o = parO(selO);
    const cle = pal ? 'p' + JSON.stringify(pal) : o ? 'o' + o.id : a ? 'a' + a.id : null;
    if (!cle) { z.hidden = true; z.innerHTML = ''; ficheDe = null; return; }
    if (ficheDe === cle && z.innerHTML) { if (a && !o && !pal) { derniere(a); outilsAgent(a); } return; }   // ne pas effacer ce qui est en train d'être tapé
    ficheDe = cle; z.hidden = false;
    if (pal) return palette(z);
    if (o) return panneauOutil(z, o);
    const choix = ['claude', ...(E.modeles || []).map(m => m.nom)];
    if (!choix.includes(a.modele)) choix.push(a.modele);
    z.innerHTML = `<div class="eq-p-tete"><span class="eq-p-ic" style="--c:${couleur(a.modele)}">${icone(a.modele)}</span><div><b>${ech(a.nom)}</b><small>IA n° ${(E.ordre || []).indexOf(a.id) + 1} de l'équipe</small></div><button class="eq-x" data-a="fermer" title="Fermer">×</button></div>
      <div class="eq-p-corps">
        <label>Nom<input id="eq-f-nom" value="${ech(a.nom)}"></label>
        <label>Quelle IA<select id="eq-f-mod">${choix.map(m => `<option value="${ech(m)}"${m === a.modele ? ' selected' : ''}>${ech(modeleNom(m))}</option>`).join('')}</select><small>Les IA gratuites s'installent dans l'onglet « IA installées ». Claude est en ligne.</small></label>
        <div id="eq-f-duo"${a.modele === 'claude' ? ' hidden' : ''}><label>Ses yeux (pour regarder les images)<select id="eq-f-yeux"><option value="">Automatique : la plus grosse IA qui voit, seulement si besoin</option>${(visions || []).map(n => `<option value="${ech(n)}"${a.yeux === n ? ' selected' : ''}>${ech(modeleNom(n))}</option>`).join('')}</select><small>Si cette IA ne voit pas les images, ses yeux regardent à sa place : les deux forment une seule IA, chacune sert quand on en a besoin.</small></label>
        <label>Aides en même temps<select id="eq-f-aides">${[1, 2, 3].map(n => `<option value="${n}"${(a.aides || 3) === n ? ' selected' : ''}>${n === 1 ? '1 : elle fait tout seule' : n + ' : elle découpe le travail en ' + n + ' morceaux faits en même temps'}</option>`).join('')}</select><small>Elle se divise en petites aides qui travaillent en parallèle (environ 1,8 fois plus rapide à 3).</small></label></div>
        <label>Son travail<textarea id="eq-f-role" placeholder="Dis-lui ce qu'elle doit faire, comme à une personne.">${ech(a.role)}</textarea></label>
        <div><div class="eq-sous" style="margin-bottom:6px">Idées de travail</div><div class="eq-puces">${ROLES.map(([n], i) => `<button data-role="${i}">${ech(n)}</button>`).join('')}</div></div>
        ${filsAgent(a)}
        <div id="eq-f-outils"></div>
        <div id="eq-f-der"></div>
      </div>
      <div class="eq-p-pied"><button class="eq-btn fort" data-a="enregistrer">Enregistrer</button><button class="eq-btn rouge" data-a="retirer">Retirer</button></div>`;
    outilsAgent(a); derniere(a);
    z.querySelector('#eq-f-mod').onchange = () => { outilsAgent(a); z.querySelector('#eq-f-duo').hidden = z.querySelector('#eq-f-mod').value === 'claude'; };
  }
  function majFils() { const z = L.querySelector('.eq-fils'), a = parId(sel); if (z && a) z.outerHTML = filsAgent(a); }
  function filsAgent(a) {
    const ag = agents(), nom = id => ech(parId(id)?.nom || '?'), li = E.equipe.liens;
    const entre = li.map((l, i) => [l, i]).filter(([l]) => l[1] === a.id), sort = li.map((l, i) => [l, i]).filter(([l]) => l[0] === a.id);
    const autres = ag.filter(x => x.id !== a.id && !li.some(l => (l[0] === a.id && l[1] === x.id) || (l[1] === a.id && l[0] === x.id)));
    return `<div class="eq-fils"><div class="eq-sous">Fils</div>
      <label class="eq-case"><input type="checkbox" id="eq-f-seule"${a.seule ? ' checked' : ''}><span><b>IA indépendante</b><small>Elle travaille seule sur la mission : elle ne lit pas les autres IA et les autres ne lisent pas son travail.</small></span></label>
      ${enPause(a) ? `<div class="eq-fils-l"><small style="color:var(--doux);flex:1">Elle ne reçoit pas la mission.</small><button class="eq-btn" data-a="relier-depart">Relier au départ</button></div>` : ''}
      ${a.seule ? '' : `<div><small style="color:var(--doux)">Elle lit le travail de :</small><div class="eq-puces" style="margin-top:4px">${entre.map(([l, i]) => `<button data-delier="${i}" title="Couper ce fil">${nom(l[0])}<i>×</i></button>`).join('') || `<small style="color:var(--doux)">${ag.length > 1 ? 'aucun fil : elle lit toute la discussion' : 'personne'}</small>`}</div></div>
      <div><small style="color:var(--doux)">Son travail va vers :</small><div class="eq-puces" style="margin-top:4px">${sort.map(([l, i]) => `<button data-delier="${i}" title="Couper ce fil">${nom(l[1])}<i>×</i></button>`).join('') || '<small style="color:var(--doux)">personne</small>'}</div></div>
      ${autres.length ? `<div class="eq-fils-l"><select id="eq-f-vers">${autres.map(x => `<option value="${ech(x.id)}">${ech(x.nom)}</option>`).join('')}</select><button class="eq-btn" data-a="fil-vers">Relier vers</button><button class="eq-btn" data-a="fil-de">Recevoir de</button></div>` : ''}
      <small style="color:var(--doux)">Astuce : tu peux aussi tirer le rond à droite d'une IA jusqu'à une autre IA.</small>`}</div>`;
  }
  function outilsAgent(a) {
    const z = L.querySelector('#eq-f-outils'); if (!z) return;
    const os = outilsDe(a.id), local = (L.querySelector('#eq-f-mod')?.value || a.modele) !== 'claude', al = [];
    if (local && os.some(o => o.type === 'connecteur')) al.push('Les comptes connectés ne marchent qu\'avec Claude : choisis Claude dans « Quelle IA », ou enlève ce compte.');
    if (local && os.length) al.push('Toutes les IA locales ne savent pas utiliser des outils : flint-1.1 (la meilleure ici), llama3.1 et qwen oui, deepseek-r1 non.');
    if (!local && E.equipe.hors_ligne) al.push('Mode hors ligne : Claude est coupé, il passera son tour.');
    const h = `<div class="eq-sous" style="margin-bottom:6px">Ce qu'elle peut utiliser</div>
      <div class="eq-puces outs">${os.map(o => `<button data-sel-o="${ech(o.id)}" style="--c:${TOUT[o.type].c}" title="Régler cet outil">${icO(o)}${ech(nomO(o))}</button>`).join('')}<button data-a="palette-outil">+ Ajouter un outil</button></div>
      ${os.length ? '' : '<small style="color:var(--doux);display:block;margin-top:6px">Aucun outil : elle réfléchit seulement avec ce qu\'elle sait, sans Internet.</small>'}
      ${al.map(t => `<div class="eq-alerte" style="margin-top:8px">${t}</div>`).join('')}`;
    if (z.dataset.h !== h) { z.innerHTML = h; z.dataset.h = h; }
  }
  function palette(z) {
    const p = pal, pour = parId(p.pour);
    const item = (k, ic, c, t, d) => `<button data-pal="${k}"><span class="eq-p-ic" style="--c:${c}">${IC[ic]}</span><span><b>${t}</b><small>${d}</small></span></button>`;
    const locales = (E.modeles || []).map(m => modeleNom(m.nom));
    z.innerHTML = `<div class="eq-p-tete"><div><b>${pour ? 'Un outil pour ' + ech(pour.nom) : p.apres ? 'Ajouter une IA après' : 'Ajouter'}</b><small>${pour ? 'Ce que cette IA pourra utiliser' : 'Choisis ce que tu veux mettre sur le canevas'}</small></div><button class="eq-x" data-a="fermer">×</button></div>
      <div class="eq-p-corps">
      ${!p.pour ? `<div class="eq-sous">Une IA</div><div class="eq-pal">${item('locale', 'robot', '#5b9bff', 'IA gratuite sur ce PC', locales.length ? 'Sans Internet : ' + ech(locales.slice(0, 3).join(', ')) + (locales.length > 3 ? '…' : '') : 'Installe-en une dans « IA installées »')}${item('claude', 'claude', '#e08a68', 'Claude', 'La plus forte, en ligne. Peut utiliser tes comptes connectés.')}</div>` : ''}
      ${!p.apres ? `<div class="eq-sous">Un outil${pour ? '' : ' (à brancher ensuite sous une IA)'}</div><div class="eq-pal">${item('web', 'globe', TOUT.web.c, 'Internet', TOUT.web.d)}${item('site', 'site', TOUT.site.c, 'Site internet', TOUT.site.d)}${item('connecteur', 'prise', TOUT.connecteur.c, 'Compte connecté', TOUT.connecteur.d)}${item('solidworks', 'cube', TOUT.appli.c, 'SolidWorks', 'Lire et modifier tes pièces, exporter en PDF, STEP, STL… Marche avec Claude et avec les IA du PC.')}${item('programmes', 'fenetre', '#c9c9d2', 'Programmes du PC', APPLIS.programmes[2])}${item('navigateur', 'globe', '#4caf7a', 'Navigateur des IA', 'Google, Gmail, tes sites : l\'IA s\'en sert là où tu es connecté. Sans Claude.')}${item('blender', 'cube', '#f5792a', 'Blender', 'Créer et modifier des objets 3D, rendu, export STL…')}${item('essai', 'fenetre', '#ffb340', 'Dossier d\'essai', 'L\'IA crée de vrais fichiers, tu vois l\'aperçu. Rien n\'est installé.')}${item('testeur', 'oeil', '#5ad1ff', 'Tester une appli', 'L\'IA utilise l\'appli comme un humain et te fait un rapport des bugs.')}</div>
        ${E.equipe.hors_ligne ? '<div class="eq-alerte">Mode hors ligne : Internet, les sites et les comptes restent coupés tant que tu ne rallumes pas Internet en haut.</div>' : ''}` : ''}
      </div>`;
  }
  async function chargerConns() { if (!conns) { conns = await fetch('/api/connecteurs').then(r => r.json()).catch(() => []); if (!Array.isArray(conns)) conns = []; } }
  function panneauOutil(z, o) {
    const T = TOUT[o.type], br = (E.equipe.branches || []).map((b, i) => [b, i]).filter(([b]) => b[0] === o.id);
    let corps = '';
    if (o.type === 'web') corps = '<p class="eq-aide-p">L\'IA branchée peut chercher sur Internet et lire les pages qu\'elle trouve. Sans cet outil, elle ne va jamais sur Internet.</p>';
    if (o.type === 'site') corps = `<label>Nom<input id="eq-o-nom" value="${ech(o.nom)}" placeholder="ex. Ma boutique"></label><label>Adresse du site<input id="eq-o-url" value="${ech(o.url)}" placeholder="ex. www.exemple.fr"></label><p class="eq-aide-p">L'IA ne pourra lire que ce site, rien d'autre sur Internet. Pour un site où il faut un compte (Gmail, Drive…), prends plutôt un « Compte connecté » avec Claude.</p>`;
    if (o.type === 'connecteur') corps = '<label>Quel compte<select id="eq-o-conn"><option value="">Lecture…</option></select></label><button class="eq-btn" data-a="connecter">+ Connecter un nouveau compte</button><p class="eq-aide-p">Les comptes se connectent dans « Skills et connecteurs » (Gmail, Google Drive, Notion…). Seul Claude peut s\'en servir.</p>';
    if (o.type === 'appli' && o.appli === 'testeur') corps = `<input type="hidden" id="eq-o-appli" value="testeur"><label>Quelle appli tester<input id="eq-o-cible" list="eq-o-fen" value="${ech(o.cible || '')}" placeholder="titre de la fenêtre, telephone ou ecran"><datalist id="eq-o-fen"><option value="telephone">Téléphone branché en USB</option><option value="ecran">Tout l'écran</option></datalist></label>
      <label>Comment l'IA voit l'appli<select id="eq-o-mode"><option value="texte"${o.mode !== 'image' ? ' selected' : ''}>Par le texte : rapide, marche avec toutes les IA</option><option value="image"${o.mode === 'image' ? ' selected' : ''}>Par des captures d'écran : lent, IA qui voient (Holo, Claude)</option></select><small>Par le texte, l'IA lit la liste des boutons, champs et textes de l'appli et agit par leur numéro. Si une appli ne se décrit pas à Windows (la liste est vide), passe en captures d'écran.</small></label>
      <p class="eq-aide-p">Écris un morceau du titre de la fenêtre de l'appli (elle doit être ouverte), ou « telephone » pour le téléphone branché en USB, ou « ecran ». La liste propose les fenêtres ouvertes.</p>
      <p class="eq-aide-p">${APPLIS.testeur[2]}</p>`;
    else if (o.type === 'appli' && o.appli === 'blender') corps = `<input type="hidden" id="eq-o-appli" value="blender"><input type="hidden" id="eq-o-image" value="${ech(o.image || '')}">
      <p class="eq-aide-p">${APPLIS.blender[2]} Blender travaille caché : tu vois l'aperçu dans une petite fenêtre en bas à droite.</p>
      <label>Image à modéliser en 3D (facultatif)<div class="eq-ref">${o.image ? `<img src="/api/equipe/ref?c=${encodeURIComponent(o.image)}" onerror="this.remove()">` : ''}<button class="eq-btn" data-a="bl-image">${o.image ? 'Changer l\'image' : 'Choisir une image'}</button>${o.image ? '<button class="eq-btn" data-a="bl-sans">Retirer</button>' : ''}</div></label>
      <label>Mesure de référence<input id="eq-o-mesure" value="${ech(o.mesure || '')}" placeholder="ex. la porte fait 2 m de haut, la roue 60 cm"><small>Une taille connue d'une partie de l'image : l'IA calcule tout le reste à partir d'elle.</small></label>
      <label>IA qui regarde l'image<select id="eq-o-voyeur"><option value="">Automatique (la plus grosse qui voit)</option>${(visions || []).map(n => `<option value="${ech(n)}"${o.voyeur === n ? ' selected' : ''}>${ech(n)}</option>`).join('')}</select><small>Si l'IA branchée ne voit pas les images (ex. Qwen3-Coder), celle-ci regarde à sa place et lui décrit les mesures.</small></label>
      <p class="eq-aide-p">Avec une image, l'IA mesure chaque partie en pixels, calcule les vraies tailles avec ta mesure, imagine l'arrière et ce qui est caché, construit, puis compare son modèle à la photo et corrige.</p>`;
    else if (o.type === 'appli' && o.appli === 'navigateur') corps = `<input type="hidden" id="eq-o-appli" value="navigateur"><p class="eq-aide-p">${APPLIS.navigateur[2]}</p>
      <button class="eq-btn fort" data-a="nav-ouvrir">Ouvrir le navigateur des IA pour me connecter</button>
      <p class="eq-aide-p">Connecte-toi une fois à tes comptes dans cette fenêtre (c'est un Chrome à part, séparé du tien). Ils y restent connectés : les IA s'en servent ensuite. Tes mots de passe, c'est toi qui les tapes, jamais l'IA.</p>`;
    else if (o.type === 'appli' && o.appli === 'essai') corps = `<input type="hidden" id="eq-o-appli" value="essai"><p class="eq-aide-p">${APPLIS.essai[2]}</p><p class="eq-aide-p">Chaque mission a son dossier. Pour modifier un essai, clique sur « Demander un changement » dans la fenêtre Essai.</p>`;
    else if (o.type === 'appli') corps = `<label>Quelle appli<select id="eq-o-appli">${Object.entries(APPLIS).map(([k, v]) => `<option value="${k}"${o.appli === k ? ' selected' : ''}>${v[0]}</option>`).join('')}</select></label><p class="eq-aide-p" id="eq-o-desc">${APPLIS[o.appli]?.[2] || ''}</p><p class="eq-aide-p">Exemple de mission : « Ouvre C:\\Pièces\\support.sldprt, donne sa masse et exporte-la en STEP ».</p>`;
    z.innerHTML = `<div class="eq-p-tete"><span class="eq-p-ic" style="--c:${T.c}">${icO(o)}</span><div><b>${ech(nomO(o))}</b><small>${T.t}${coupe(o) ? ' · coupé (hors ligne)' : ''}</small></div><button class="eq-x" data-a="fermer">×</button></div>
      <div class="eq-p-corps">${corps}
        <div><div class="eq-sous" style="margin-bottom:6px">Branché sur</div><div class="eq-puces outs">${br.map(([b, i]) => `<button data-deb="${i}" title="Débrancher">${ech(parId(b[1])?.nom || '?')} ×</button>`).join('') || '<small style="color:var(--doux)">Aucune IA. Tire le losange au-dessus de l\'outil vers une IA.</small>'}</div></div>
      </div>
      <div class="eq-p-pied">${o.type === 'web' ? '' : '<button class="eq-btn fort" data-a="enreg-outil">Enregistrer</button>'}<button class="eq-btn rouge" data-a="retirer-outil">Retirer</button></div>`;
    if (o.type === 'connecteur') chargerConns().then(() => {
      const s = z.querySelector('#eq-o-conn'); if (!s) return;
      const ok = conns.filter(c => c.etat === 'connecté');
      s.innerHTML = (ok.length ? '' : '<option value="">Aucun compte connecté</option>') + ok.map(c => `<option value="${ech(c.nom)}"${c.nom === o.connecteur ? ' selected' : ''}>${ech(c.nom.replace(/^claude\.ai /, ''))}</option>`).join('');
    });
    if (z.querySelector('#eq-o-fen')) post({ action: 'fenetres' }).then(r => { const d = z.querySelector('#eq-o-fen'); if (d && r.fenetres) d.insertAdjacentHTML('beforeend', r.fenetres.map(f => `<option value="${ech(f)}"></option>`).join('')); });
    const sa = z.querySelector('#eq-o-appli'); if (sa && sa.tagName === 'SELECT') sa.onchange = () => { z.querySelector('#eq-o-desc').textContent = APPLIS[sa.value][2]; };
  }
  function derniere(a) {
    const z = L.querySelector('#eq-f-der'); if (!z) return;
    const m = [...(E.mission.messages || [])].reverse().find(x => x.de === a.nom);
    const h = m ? `<div class="eq-sous" style="margin-bottom:6px">Sa dernière réponse</div><div class="eq-derniere">${md(m.texte)}</div>` : '';
    if (z.dataset.h !== h) { z.innerHTML = h; z.dataset.h = h; }
  }
  // ---------- bas : chat + journal ----------
  function avance() {
    let z = L.querySelector('#eq-av'); const a = E.avance;
    if (!z) { L.querySelector('#eq-c').insertAdjacentHTML('beforeend', '<div id="eq-av" hidden><b></b><span></span><p><i></i></p></div>'); z = L.querySelector('#eq-av'); }
    z.hidden = !a; if (!a) return;
    z.querySelector('b').textContent = a.pct + ' %'; z.querySelector('span').textContent = a.detail; z.querySelector('i').style.width = a.pct + '%';
  }
  function chat() {
    avance();
    const z = L.querySelector('#eq-fil'); if (!z) return;
    const M = E.mission, msgs = M.messages || [];
    const b = L.querySelector('#eq-badge'), et = { 'en cours': ['cours', 'en cours'], question: ['q', 'question pour toi'], fini: ['fini', 'terminée'], 'arrêté': ['', 'arrêtée'], erreur: ['err', 'erreur'] }[M.etat];
    b.className = 'eq-badge ' + (et ? et[0] : ''); b.textContent = et ? 'Mission ' + et[1] : 'Prête';
    b.hidden = !et && !agents().length;
    const t = L.querySelector('#eq-texte'), env = L.querySelector('[data-a="envoyer"]');
    t.placeholder = M.etat === 'question' ? 'Ta réponse…' : M.etat === 'en cours' ? 'L\'équipe travaille…' : 'Écris une mission… même très vague';
    env.disabled = M.etat === 'en cours';
    let h = msgs.map(m => {
      if (m.de === 'Toi') return `<div class="eq-m toi">${md(m.texte)}</div>`;
      if (m.outil) return `<div class="eq-m outil">${IC.cle}<span><b>${ech(m.de)}</b> · ${ech(m.texte)}</span></div>`;
      const a = parNom(m.de), mod = m.modele || a?.modele;
      return `<div class="eq-m ia${m.de === 'Erreur' ? ' err' : ''}" style="--c:${couleur(mod)}"><b>${m.de === 'Erreur' ? '' : icone(mod)}${ech(m.de)}</b><div>${md(m.texte)}</div></div>`;
    }).join('');
    if (!msgs.length) h = `<div class="eq-bienv"><b>Donne une mission à ton équipe</b><span>Tes IA vont en parler à tour de rôle, dans l'ordre des flèches.<br>Essaie un exemple :</span><div class="eq-puces" style="justify-content:center">${EXEMPLES.map(x => `<button data-ex="${ech(x)}">${ech(x)}</button>`).join('')}</div></div>`;
    if (M.etat === 'question') h += `<div class="eq-q"><b>Question pour toi</b>${md(M.question)}<div>Réponds dans la case en bas, ou <button class="eq-btn" data-a="libre">Fais comme tu veux</button></div></div>`;
    if (M.etat === 'en cours') h += `<div class="eq-tape"><i><span></span></i>${E.avance?.detail ? ech(E.avance.detail) + '…' : M.qui ? ech(M.qui) + ' réfléchit…' : 'Démarrage…'}</div>`;
    if (z.dataset.h === h) return;
    const enBas = z.scrollHeight - z.scrollTop - z.clientHeight < 60;
    z.innerHTML = h; z.dataset.h = h;
    if (enBas || !z.dataset.vu) z.scrollTop = 1e9; z.dataset.vu = 1;
  }
  function journal() {
    const zl = L.querySelector('#eq-etapes'), zd = L.querySelector('#eq-detail'); if (!zl) return;
    const M = E.mission, msgs = M.messages || [];
    const etapes = msgs.map((m, i) => ({ ...m, i })).filter(m => m.de !== 'Toi');
    if (!msgs.length) {
      const h = '<div class="eq-vide">Le journal se remplit pendant la mission :<br>chaque IA, ce qu\'elle a répondu et le temps qu\'elle a mis.</div>';
      if (zl.dataset.h !== h) { zl.innerHTML = ''; zl.dataset.h = h; zd.innerHTML = h; zd.dataset.h = h; zl.style.display = 'none'; }
      return;
    }
    zl.style.display = '';
    if (etape >= 0 && !etapes.some(s => s.i === etape)) etape = -1;
    const fins = etapes.filter(s => !s.outil), cur = etape >= 0 ? etape : (fins.length ? fins[fins.length - 1].i : 0);
    let hl = `<button class="eq-et racine${cur === 0 ? ' on' : ''}" data-et="0"><span style="--c:var(--corail)">${IC.chat.replace('eq-ic', 'eq-ic" style="stroke:var(--corail)')}</span><span>Mission</span><small>${heure(msgs[0].t)}</small></button>`;
    hl += etapes.map(s => s.outil ? `<button class="eq-et outil${cur === s.i ? ' on' : ''}" data-et="${s.i}">${IC.cle}<span>${ech(s.texte)}</span></button>` : `<button class="eq-et enfant${cur === s.i ? ' on' : ''}" data-et="${s.i}" style="--c:${couleur(s.modele || parNom(s.de)?.modele)}">${s.de === 'Erreur' ? '' : icone(s.modele || parNom(s.de)?.modele)}<span>${ech(s.de)}</span><small>${duree(s.ms)}</small></button>`).join('');
    if (M.etat === 'en cours' && M.qui) hl += `<div class="eq-et enfant" style="--c:${couleur(parNom(M.qui)?.modele)}"><span class="eq-tourne" style="position:static;flex:none"></span><span>${ech(M.qui)}</span><small>${duree(Math.round((Date.now() / 1000 - (M.depuis || Date.now() / 1000)) * 1000))}</small></div>`;
    if (zl.dataset.h !== hl) { zl.innerHTML = hl; zl.dataset.h = hl; }
    const m = msgs[cur]; if (!m) return;
    let hd;
    if (m.outil) hd = `<h4>${IC.cle}Outil utilisé par ${ech(m.de)}</h4><div class="eq-meta">${heure(m.t)}</div><details class="eq-sec" open><summary>Appel</summary><div>${ech(m.texte)}</div></details>`;
    else if (m.de === 'Toi') hd = `<h4>${IC.chat.replace('eq-ic', 'eq-ic" style="stroke:var(--corail)')}Mission envoyée</h4><div class="eq-meta">${heure(m.t)} · ${etapes.length} réponse${etapes.length > 1 ? 's' : ''} d'IA</div><details class="eq-sec" open><summary>Ce que tu as demandé</summary><div>${md(m.texte)}</div></details>`;
    else {
      const a = parNom(m.de), mod = m.modele || a?.modele;
      hd = `<h4 style="--c:${couleur(mod)}">${m.de === 'Erreur' ? '' : icone(mod)}${ech(m.de)}</h4><div class="eq-meta">${[duree(m.ms), m.t ? 'commencé à ' + heure(m.t) : '', mod ? modeleNom(mod) : ''].filter(Boolean).join(' · ')}</div>
        ${a ? `<details class="eq-sec"><summary>Entrée</summary><div><p><b>Son travail :</b> ${ech(a.role || 'aider')}</p><p>Elle a lu ${m.lu ?? m.i} message${(m.lu ?? m.i) > 1 ? 's' : ''} : la mission${(m.lu ?? m.i) > 1 ? ' et les réponses des IA d\'avant' : ''}.</p></div></details>` : ''}
        <details class="eq-sec" open><summary>Sortie</summary><div>${md(m.texte)}</div></details>`;
    }
    if (zd.dataset.h !== hd) { zd.innerHTML = hd; zd.dataset.h = hd; }
  }

  // ---------- « conseillée pour ton PC ? » : taille en mémoire et nombre de paramètres actifs ----------
  function conseil(nom, go) {
    const pc = E.pc || {}, ram = pc.ram || 16, n = String(nom).toLowerCase();
    const tot = +(n.match(/(\d+(?:\.\d+)?)b(?![a-z])/) || n.match(/(\d+(?:\.\d+)?)b/) || [])[1] || 0;
    const act = +(n.match(/[-_:]a(\d+(?:\.\d+)?)b/) || [])[1] || 0;
    if (!go) go = tot ? tot * 0.62 : 0;
    const actifs = act || tot || (go ? go * 1.5 : 0);
    if (!go && !actifs) return '';
    if (go > ram * 0.72) return '<span class="eq-cons r">Trop grosse pour ton PC</span>';
    const gpu = pc.gpu_utile;
    if (actifs <= (gpu ? 14 : 4.5)) return '<span class="eq-cons v">Conseillée : rapide sur ton PC</span>';
    if (actifs <= (gpu ? 30 : 9)) return '<span class="eq-cons v">Conseillée pour ton PC</span>';
    if (actifs <= (gpu ? 40 : 16)) return '<span class="eq-cons o">Marche, mais un peu lente</span>';
    return '<span class="eq-cons o">Très lente sur ton PC</span>';
  }
  const goDe = t => { const m = String(t || '').replace(',', '.').match(/(\d+(?:\.\d+)?)/); return m ? +m[1] : 0; };
  const mo = n => n >= 1e9 ? (n / 1e9).toFixed(1).replace('.', ',') + ' Go' : Math.round(n / 1e6) + ' Mo';
  function progres(nom, t) {
    if (/^échec/.test(t.status)) return `<small style="color:#ff6961;flex:1">${ech(t.status)}</small><button class="eq-btn" data-annul="${ech(nom)}">Retirer</button>${t.morceaux ? '' : `<button class="eq-btn fort" data-inst="${ech(nom)}">Réessayer</button>`}`;
    const reste = t.vitesse > 0 && t.total ? Math.max(0, (t.total - t.fait) / t.vitesse) : 0;
    const dur = reste > 3600 ? Math.floor(reste / 3600) + ' h ' + Math.round(reste % 3600 / 60) + ' min' : reste > 60 ? Math.round(reste / 60) + ' min' : reste ? Math.round(reste) + ' s' : '';
    return `<div style="flex:1;min-width:0;display:flex;flex-direction:column;gap:5px"><div class="eq-barre"><i style="width:${t.pct}%"></i></div>
      <small>${t.total ? `${t.pct} % · ${mo(t.fait)} sur ${mo(t.total)}${t.vitesse ? ' · ' + mo(t.vitesse) + '/s' : ''}${dur ? ' · reste ' + dur : ''}` : ech(t.status || 'préparation…')}</small></div>
      <button class="eq-btn" data-annul="${ech(nom)}">Annuler</button>`;
  }
  function blocDL() {
    const tl = Object.entries(E.telechargements || {});
    if (!tl.length) return '';
    return `<div class="eq-dl"><h3><i></i>Téléchargements en cours</h3>${tl.map(([n, t]) => `<div class="eq-dl-l"><b>${ech(n)}</b><span></span><div style="grid-column:1/-1;display:flex;align-items:center;gap:10px">${progres(n, t)}</div></div>`).join('')}</div>`;
  }

  // ---------- onglet « IA installées » ----------
  function carteK(nom, titre, sous, desc, go, ic, rec) {
    const o = E.ollama, t = (E.telechargements || {})[nom], oui = installee(nom), cons = conseil(nom, go);
    const bas = t ? progres(nom, t)
      : oui ? (aSuppr === nom ? `<small>Sûr ?</small><button class="eq-btn rouge" data-desinst="${ech(nom)}">Oui, désinstaller</button>` : `<small style="color:var(--vert)">✓ Installée</small><button class="eq-btn" data-desinst="${ech(nom)}">Désinstaller</button>`)
      : `<button class="eq-btn${rec ? ' fort' : ''}" data-inst="${ech(nom)}"${o.lance && !/eq-cons r/.test(cons) ? '' : ' disabled'}${o.lance ? '' : ' title="Le moteur doit être prêt"'}>Installer</button>`;
    return `<div class="eq-k${oui ? ' oui' : ''}"><div class="eq-k-h"><span class="eq-k-ic" style="--c:${ic || couleur(nom)}">${IC.robot}</span><div><b title="${ech(nom)}">${ech(titre)}</b><small>${ech(sous)}</small></div></div>
      ${cons}${desc ? `<p>${ech(desc)}</p>` : ''}<div class="eq-k-b">${bas}</div></div>`;
  }
  function blocIA() {
    const o = E.ollama, tl = E.telechargements || {}, pc = E.pc || {};
    const etat = !o.installe ? `<div class="eq-etat">${o.installation ? ech(o.installation) : 'Le moteur des IA gratuites (Ollama) n\'est pas installé.'}${o.installation ? '' : '<button class="eq-btn fort" data-a="installer_ollama">Installer le moteur (1 clic)</button>'}</div>`
      : !o.lance ? `<div class="eq-etat">Le moteur des IA démarre… <button class="eq-btn" data-a="demarrer">Relancer</button></div>` : '';
    const nb = (E.modeles || []).length;
    const pcH = `<div class="eq-pc"><span><svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/></svg></span>
      <div><b>Ton PC</b><small>${pc.gpu_utile ? 'Ta carte graphique accélère les IA.' : 'Les IA tournent sur le processeur (ta carte graphique n\'est pas prise en charge).'} Les plus rapides sont celles avec peu de « paramètres actifs » (ex. 40B-A2B).</small></div>
      <div class="eq-chips"><span class="eq-chip">${pc.ram || '?'} Go de mémoire</span><span class="eq-chip">${ech((pc.cpu || 'processeur').replace(/ \d+-Core Processor/, ''))}</span>${pc.gpu ? `<span class="eq-chip">${ech(pc.gpu)}</span>` : ''}<span class="eq-chip" style="color:${o.lance ? 'var(--vert)' : '#ff9f0a'}">${o.lance ? `Moteur prêt · ${nb} IA` : 'Moteur arrêté'}</span></div></div>`;
    const mes = (E.modeles || []).map(m => carteK(m.nom, m.nom.replace(/^hf\.co\//, ''), m.taille + ' Go · installée', E.catalogue.find(c => c.nom === m.nom || c.nom === m.nom.split(':')[0])?.desc || '', m.taille));
    const cat = E.catalogue.filter(c => !installee(c.nom)).map((c, i) => carteK(c.nom, c.nom, c.taille, c.desc, goDe(c.taille), '', i === 0));
    const enCours = Object.keys(tl).filter(n => !E.catalogue.some(c => c.nom === n) && !installee(n));
    const me = E.memoire || { ia: [], libre: 0, eco: true }, pris = me.ia.reduce((t, m) => t + m.go, 0);
    const memH = `<div class="eq-mem"><div class="eq-mem-h"><b>Mémoire</b><small>${me.libre} Go libres sur ${pc.ram || '?'} Go</small>
        <button class="eq-net${me.eco ? ' on' : ''}" data-a="eco" title="Économie de mémoire"><span>Économie de mémoire</span><i></i></button></div>
      <div class="eq-barre"><i style="width:${pc.ram ? Math.min(100, (1 - me.libre / pc.ram) * 100) : 0}%"></i></div>
      <p>${me.eco ? 'Activée : pendant une mission, une seule grosse IA chargée à la fois. ' : 'Coupée : pendant une mission, les IA restent chargées ensemble, plus rapide mais plus gourmand. '}Quand une mission est finie, toutes les IA sortent de la mémoire : quand tu ne t\'en sers pas, elles ne prennent rien. Dans tous les cas, l'IA ne charge que les parties de son fichier qu'elle lit vraiment : une IA comme flint-1.1 (256 « experts », 8 utilisés par mot) ne prend au début qu'une partie de ses 24 Go.</p>
      <div class="eq-mem-l">${me.ia.length ? me.ia.map(m => `<span class="eq-chip">${ech(m.nom)} · ${m.go} Go réservés</span>`).join('') + '<button class="eq-btn" data-a="liberer">Libérer la mémoire</button>' : '<small>Aucune IA en mémoire pour l\'instant.</small>'}</div></div>`;
    return `${pcH}${memH}${etat}${blocDL()}
      <section class="eq-sect"><h3>Mes IA <span class="eq-chip">${nb}</span></h3><p>Gratuites, elles tournent sans internet. Choisis-les dans le réglage de chaque IA de l'équipe.</p>
        <div class="eq-k-grille">${mes.join('') || '<p class="eq-aide-p">Aucune pour l\'instant : installe-en une ci-dessous.</p>'}</div></section>
      ${cat.length ? `<section class="eq-sect"><h3>À installer</h3><p>Une sélection qui marche bien. Le badge te dit si elle va tourner correctement sur ton PC.</p><div class="eq-k-grille">${cat.join('')}</div></section>` : ''}
      ${enCours.length ? '' : ''}`;
  }
  async function hfVersions(repo) {
    hf.attente = 'Lecture des versions…'; hf.versions = null; hf.repo = repo; blocHF();
    const r = await post({ action: 'hf_fichiers', repo });
    hf.attente = r.erreur || ''; hf.repo = r.repo || repo; hf.versions = r.erreur ? [] : r.versions; blocHF();
  }
  function blocHF() {
    const z = L.querySelector('#eq-hf-r'); if (!z || !E) return;
    const dlz = L.querySelector('#eq-dl-hf'); if (dlz) { const d = hf.res || hf.versions ? blocDL() : ''; if (dlz.dataset.h !== d) { dlz.innerHTML = d; dlz.dataset.h = d; } }
    const lance = E.ollama.lance, tl = E.telechargements || {}, chiffre = n => n >= 1e6 ? (n / 1e6).toFixed(1).replace('.', ',') + ' M' : n >= 1e3 ? Math.round(n / 1e3) + ' k' : n;
    let h = hf.attente ? `<p class="eq-aide-p" style="margin:8px 0">${ech(hf.attente)}</p>` : '';
    if (hf.versions) {
      const rec = hf.versions.find(v => /^(UD-)?Q4_K_M$/i.test(v.quant)) || hf.versions.find(v => /Q4/i.test(v.quant));
      h += `<div class="eq-hf-tete"><button class="eq-btn" data-a="hf-retour">← Retour</button><b>${ech(hf.repo)}</b><a href="https://huggingface.co/${ech(hf.repo)}" target="_blank" rel="noopener">voir la page</a></div>
        <p class="eq-aide-p">Plus le fichier est gros, plus l'IA est précise mais lente. Q4_K_M est le bon compromis. Avec tes ${(E.pc || {}).ram || 64} Go, reste sous ~${Math.round(((E.pc || {}).ram || 64) * 0.72)} Go.</p>
        <div class="eq-k-grille">${hf.versions.map(v => {
          const k = carteK(v.nom, v.quant + (v === rec ? ' · recommandée' : ''), v.taille + ' Go' + (v.morceaux > 1 ? ` · ${v.morceaux} morceaux` : ''), (v === rec ? 'Le meilleur équilibre qualité / vitesse. ' : '') + (v.morceaux > 1 ? 'En plusieurs morceaux : l\'appli les télécharge et les recolle pour Ollama.' : ''), v.taille, '#ffcc4d', v === rec);
          return v.morceaux > 1 ? k.replace(`data-inst="${ech(v.nom)}"`, `data-morceaux="${ech(v.quant)}"`) : k;
        }).join('') || '<p class="eq-aide-p">Aucun fichier GGUF dans ce dépôt : Ollama ne peut pas le lancer. Cherche le même nom avec « GGUF ».</p>'}</div>`;
    } else if (hf.res) {
      h += hf.res.length ? `<div class="eq-hf-liste">${hf.res.map(m => `<button data-hf-repo="${ech(m.id)}"><span class="eq-p-ic" style="--c:#ffcc4d">${IC.robot}</span><span><b>${ech(m.id.split('/')[1])}</b><small>par ${ech(m.id.split('/')[0])} · ${chiffre(m.telechargements)} téléchargements · ${chiffre(m.likes)} j'aime${m.type === 'image-text-to-text' ? ' · voit les images' : ''}</small>${conseil(m.id, 0)}</span><i>Voir les versions →</i></button>`).join('')}</div>
          ${hf.res.length >= (hf.limite || 20) ? `<button class="eq-btn eq-plus" data-a="hf-plus">Voir plus de résultats</button>` : `<p class="eq-aide-p" style="text-align:center">${hf.res.length} résultats, c'est tout.</p>`}`
        : '<p class="eq-aide-p">Rien trouvé. Essaie un autre mot (en anglais souvent : mistral, qwen, llama, gemma…).</p>';
    }
    if (z.dataset.h !== h) { z.innerHTML = h; z.dataset.h = h; }
  }
  // une équipe = des IA [nom, travail, 0 la meilleure | 1 petite et rapide | 2 spécialiste du code] et leurs outils [type, n° de l'IA]
  const GROUPES = [
    { nom: 'Réponse rapide', c: '#ffd60a', ic: '<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>', desc: 'Une seule petite IA, pour une question simple. La plus rapide de toutes.', ex: 'Donne-moi 5 idées de repas pour ce soir',
      mots: /idee|rapide|question|traduis|nom pour/,
      ia: [['Assistant', 'Réponds directement et clairement à la demande.', 1]], outils: [] },
    { nom: 'Recherche sur Internet', c: '#3d8bff', ic: '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>', desc: 'Une IA cherche sur le web, une autre écrit une réponse claire, une dernière vérifie les sources.', ex: 'Quels sont les meilleurs filaments pour une pièce en extérieur ?',
      mots: /cherche|recherche|internet|actualite|info|prix|date|source/,
      ia: [['Chercheur', 'Cherche sur Internet les informations utiles pour la mission. Donne les faits trouvés avec leurs sources (liens).', 0], ['Rédacteur', 'À partir des recherches, écris une réponse claire et bien organisée, en français simple.', 1], ['Vérificateur', 'Vérifie que la réponse est juste et que chaque affirmation vient d\'une source. Corrige ce qui ne va pas et donne la version finale.', 0]], outils: [['web', 0]] },
    { nom: 'Comparer avant d\'acheter', c: '#34c8ff', ic: '<path d="M3 4h2l2.5 11h10L20 7H6"/><circle cx="9" cy="19" r="1.4"/><circle cx="16" cy="19" r="1.4"/>', desc: 'Une IA cherche les modèles et les prix, une autre fait un tableau et dit lequel prendre.', ex: 'Compare 3 imprimantes 3D à moins de 300 euros',
      mots: /acheter|comparer|compare|achat|meilleur|budget|euros/,
      ia: [['Chercheur', 'Cherche sur Internet 3 à 5 produits qui répondent à la demande : nom exact, prix vu, points forts, défauts, lien.', 0], ['Comparateur', 'Fais un tableau des produits trouvés, puis dis lequel prendre et pourquoi en 2 phrases. N\'invente aucun prix.', 0]], outils: [['web', 0]] },
    { nom: 'Résumer un site', c: '#00c2a8', ic: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M7 13h10M7 16h6"/>', desc: 'Une IA lit la page web que tu lui donnes, une autre en fait un résumé en 5 points.', ex: 'Résume cette page : https://…',
      mots: /resume|resumer|https|lien|page web|article de/,
      ia: [['Lecteur', 'Lis la ou les pages web citées dans la mission et relève tout ce qui est important.', 0], ['Résumeur', 'Fais un résumé en 5 points courts, puis une phrase de conclusion.', 1]], outils: [['web', 0]] },
    { nom: 'Corriger un bug', c: '#ff9f0a', ic: '<circle cx="10" cy="10" r="6"/><path d="m15 15 5 5M8 10l1.5 1.5L12.5 8.5"/>', desc: 'Colle ton code et le message d\'erreur : une IA trouve la cause, l\'autre donne le code réparé.', ex: 'Voici mon code et l\'erreur : …',
      mots: /bug|erreur|plante|marche pas|fonctionne pas|corrige|repare|debug/,
      ia: [['Enquêteur', 'Trouve la cause du problème dans le code donné. Explique-la en mots simples et dis quelle ligne changer.', 2], ['Réparateur', 'Donne le code réparé complet, puis la liste courte de ce que tu as changé.', 2]], outils: [] },
    { nom: 'Développeur', c: '#ffb340', ic: '<path d="m8 8-4 4 4 4M16 8l4 4-4 4M14 4l-4 16"/>', desc: 'Un architecte découpe le travail, un codeur écrit le code, un testeur cherche les bugs. Tu vois le résultat dans une fenêtre, rien n\'est installé.', ex: 'Écris une page web avec un minuteur et un bouton pause',
      mots: /code|programme|script|site web|python|javascript|kotlin|html|appli qui|extension/,
      ia: [['Architecte', 'Découpe le besoin en étapes techniques et choisis les outils.', 1], ['Codeur', 'Écris le code complet, commenté en français.', 2], ['Testeur', 'Cherche les bugs et les cas oubliés dans le code, puis corrige-les.', 2]], outils: [['essai', [1, 2]]] },
    { nom: 'Tester une appli', c: '#ff6482', ic: '<circle cx="10" cy="10" r="6"/><path d="m15 15 5 5M8 10l1.5 1.5L12.5 8.5"/>', desc: 'Une IA utilise une fenêtre de ton PC comme un humain et cherche les bugs, l\'autre écrit le rapport. Choisis la fenêtre à tester avant de lancer.', ex: 'Teste tous les boutons et dis-moi ce qui ne marche pas',
      mots: /teste|tester|essaie l'appli/, regler: 1,
      ia: [['Testeur', 'Teste l\'appli comme un humain : chaque bouton, chaque champ, les cas bizarres. Note ce qui ne marche pas.', 2], ['Rapport', 'Écris la liste des bugs du plus grave au moins grave : où, comment le refaire, comment le corriger.', 1]], outils: [['testeur', 0]] },
    { nom: 'Modèle 3D (Blender)', c: '#ff7a45', ic: '<path d="M12 2 3 7v10l9 5 9-5V7z"/><path d="M3 7l9 5 9-5M12 12v10"/>', desc: 'Une IA construit ton objet dans Blender et exporte le fichier, une autre contrôle les mesures.', ex: 'Un support de téléphone pour bureau, 8 cm de large',
      mots: /blender|3d|stl|modelise|imprimer|objet|support|boite/,
      ia: [['Modeleur', 'Construis l\'objet demandé dans Blender, aux bonnes mesures, vérifie-le avec l\'aperçu, puis enregistre-le et exporte-le en STL.', 2], ['Contrôleur', 'Relis le travail : les mesures correspondent-elles à la demande ? Est-ce imprimable en 3D ? Dis ce qu\'il reste à changer.', 1]], outils: [['blender', 0]] },
    { nom: 'Ingénieur SolidWorks', c: '#ff6d5a', ic: '<path d="M12 2 3 7v10l9 5 9-5V7z"/><path d="M3 7l9 5 9-5M12 12v10"/>', desc: 'Une IA ouvre et modifie tes pièces SolidWorks (cotes, masse, export), une autre contrôle le résultat. Ouvre SolidWorks avant.', ex: 'Ouvre ma pièce et passe le diamètre à 12 mm',
      mots: /solidworks|sldprt|cote|piece|assemblage|masse/,
      ia: [['Concepteur', 'Utilise SolidWorks pour faire la mission : ouvre la pièce, lis les cotes, modifie-les, calcule la masse, exporte si demandé.', 0], ['Contrôleur', 'Relis ce qu\'a fait le concepteur. Vérifie les valeurs et dis clairement ce qui a changé sur la pièce.', 1]], outils: [['solidworks', 0]] },
    { nom: 'Vidéo YouTube', c: '#ff453a', ic: '<rect x="3" y="5" width="18" height="14" rx="3"/><path d="m10 9 5 3-5 3z"/>', desc: 'Une IA trouve l\'angle et l\'accroche, une autre écrit le script, une dernière fait le titre et la description.', ex: 'Une vidéo de 5 minutes sur ma télécommande de robot',
      mots: /video|youtube|script|miniature|chaine|short/,
      ia: [['Idées', 'Propose l\'angle de la vidéo, une accroche pour les 10 premières secondes et le plan.', 1], ['Scénariste', 'Écris le script complet : ce qu\'on dit et ce qu\'on montre à l\'écran, dans un ton naturel.', 0], ['Titres', 'Donne 5 titres courts, la description, 10 mots-clés et une idée de miniature.', 1]], outils: [] },
    { nom: 'Écrire un texte', c: '#30d158', ic: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13 7 4 4"/>', desc: 'Un plan, un premier jet, puis une relecture : pour un article, un mail important ou une annonce.', ex: 'Un mail poli pour demander un remboursement',
      mots: /ecris|ecrire|mail|lettre|article|texte|histoire|annonce|redige/,
      ia: [['Planificateur', 'Fais le plan du texte : titre, parties, idées clés de chaque partie.', 1], ['Rédacteur', 'Écris le texte complet en suivant le plan, avec un ton vivant et des phrases courtes.', 0], ['Correcteur', 'Corrige les fautes, rends le texte plus fluide et donne la version finale.', 1]], outils: [] },
    { nom: 'Expliquer simplement', c: '#64d2ff', ic: '<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z"/>', desc: 'Une IA explique le sujet, une autre le rend facile à comprendre avec un exemple de tous les jours.', ex: 'C\'est quoi une adresse IP ?',
      mots: /explique|c'est quoi|comprendre|comment marche|pourquoi|apprendre|cours/,
      ia: [['Professeur', 'Explique le sujet de façon juste et complète, étape par étape.', 0], ['Simplificateur', 'Réécris l\'explication avec des mots très simples, un exemple de la vie de tous les jours et 3 points à retenir.', 1]], outils: [] },
    { nom: 'Organiser un projet', c: '#bf8bff', ic: '<path d="M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01"/>', desc: 'Une IA fait la liste des étapes, une autre cherche ce qui manque, une dernière donne le plan final.', ex: 'Je veux refaire mon bureau avec 200 euros',
      mots: /projet|organise|organiser|plan|planning|etapes|preparer|planifier/,
      ia: [['Planificateur', 'Découpe la mission en étapes claires et numérotées, avec le temps et le matériel de chaque étape.', 0], ['Critique', 'Cherche ce qui manque, ce qui est risqué et ce qu\'on peut simplifier.', 1], ['Plan final', 'Donne le plan final corrigé : les étapes dans l\'ordre et la première chose à faire aujourd\'hui.', 0]], outils: [] },
    { nom: 'Débat et décision', c: '#c06cff', ic: '<path d="M4 5h10v7H8l-4 3z"/><path d="M20 9h-3v6h-4l-3 3h10z"/>', desc: 'Une IA défend le pour, une autre le contre, un juge tranche. Pratique pour choisir entre deux options.', ex: 'Je garde mon RX 580 ou je change de carte graphique ?',
      mots: /ou bien|choisir|decider|pour ou contre|hesite|vaut mieux|avis/,
      ia: [['Pour', 'Donne les meilleurs arguments POUR l\'idée de la mission.', 1], ['Contre', 'Donne les meilleurs arguments CONTRE, en répondant aux arguments pour.', 1], ['Juge', 'Pèse les deux côtés et donne une décision claire avec la raison principale.', 0]], outils: [] },
  ];
  function petiteIA() {
    const m = E.modeles || [], g = modeleConseille();
    const p = m.filter(x => x.nom !== g && x.taille && x.taille < 5.5).sort((a, b) => a.taille - b.taille);
    return (p.find(x => /qwen3|qwen2\.5|llama3\.2|gemma|phi/.test(x.nom)) || p[0])?.nom || g;
  }
  function modeleConseille() {
    const m = (E.modeles || []).map(x => x.nom);
    return m.find(n => /flint/.test(n)) || m.find(n => /qwen|llama3\.1|mistral/.test(n)) || m[0] || 'claude';
  }
  function codeIA() { const m = (E.modeles || []).map(x => x.nom); return m.find(n => /coder/i.test(n)) || modeleConseille(); }
  // rôle léger : la petite IA, sauf si la grosse de l'équipe (déjà en mémoire) écrit au moins aussi vite sur ce PC
  const modeleDe = (genre, g) => {
    const m = [modeleConseille, petiteIA, codeIA][genre](), gros = genre === 1 && g.ia.find(a => a[2] !== 1);
    if (!gros) return m;
    const b = modeleDe(gros[2], g), v = E.vitesses || {};
    return v[b] && v[m] && v[b] >= v[m] ? b : m;
  };
  const nomOutil = t => t === 'web' ? 'Internet' : APPLIS[t]?.[0] || t;
  const simple = t => t.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
  function equipePour(texte) {                    // l'équipe qui correspond le mieux à la demande
    const t = simple(texte); let mieux = null, note = 0;
    GROUPES.forEach((g, i) => { const n = new Set(t.match(new RegExp(g.mots.source, 'g')) || []).size; if (n > note) { note = n; mieux = i; } });
    return mieux ?? (t.length < 60 ? 0 : GROUPES.findIndex(g => g.nom === 'Organiser un projet'));
  }
  function blocGroupes() {
    const mes = E.equipes || [], ici = E.equipe.groupe;
    return `<section class="eq-sect"><h3>Dis ce que tu veux faire</h3><p>L'appli choisit l'équipe qui convient et la lance tout de suite.</p>
        <div class="eq-vite"><input id="eq-vite" placeholder="ex. cherche les meilleurs filaments pour l'extérieur"><button class="eq-btn fort" data-vite="1">Choisir et lancer</button></div><small id="eq-vite-d" class="eq-aide-p"></small></section>
      <section class="eq-sect"><h3>Mes équipes <span class="eq-chip">${mes.length}</span></h3><p>Garde l'équipe de l'éditeur sous un nom pour la retrouver. Une équipe faite à la main est gardée toute seule avant d'être remplacée.</p>
        <div class="eq-vite"><input id="eq-garder" maxlength="60" placeholder="Nom de l'équipe actuelle"><button class="eq-btn" data-garder="1">Garder l'équipe actuelle</button></div>
        ${mes.map(x => `<div class="eq-mien${x.nom === ici ? ' ici' : ''}"><div><b>${ech(x.nom)}</b><small>${x.ia.map(ech).join(' → ')}</small></div><button class="eq-btn" data-reprendre="${ech(x.nom)}"${x.nom === ici ? ' disabled' : ''}>${x.nom === ici ? 'En place' : 'Utiliser'}</button><button class="eq-btn rouge" data-oublier="${ech(x.nom)}">Oublier</button></div>`).join('')}</section>
      <section class="eq-sect"><h3>Équipes prêtes <span class="eq-chip">${GROUPES.length}</span></h3><p>Écris ta mission dans une carte et lance. Chaque IA est déjà réglée : la plus forte fait le gros du travail, la spécialiste du code écrit le code, et l'appli prend la plus rapide sur ton PC pour le reste.</p>
      <div class="eq-k-grille" style="grid-template-columns:repeat(auto-fill,minmax(300px,1fr))">${GROUPES.map((g, i) => `<div class="eq-gr${g.nom === ici ? ' ici' : ''}" style="--c:${g.c}">
        <div class="eq-gr-h"><span><svg viewBox="0 0 24 24">${g.ic}</svg></span><div><b>${ech(g.nom)}</b><small>${g.ia.length} IA${g.outils.length ? ' · avec ' + g.outils.map(o => nomOutil(o[0])).join(', ') : ''}</small></div></div>
        <div class="eq-gr-ch">${g.ia.map(a => `<span title="${ech(modeleNom(modeleDe(a[2], g)))}">${ech(a[0])}${a[2] === 1 && modeleDe(1, g) === petiteIA() ? ' <b class="eq-rap">rapide</b>' : ''}</span>`).join('<em>→</em>')}</div>
        <p>${ech(g.desc)}</p>
        ${g.regler ? '' : `<textarea rows="2" data-mission="${i}" placeholder="ex. ${ech(g.ex)}"></textarea>`}
        <div class="eq-gr-b">${g.regler ? '' : `<button class="eq-btn fort" data-partir="${i}">Lancer</button>`}<button class="eq-btn${g.regler ? ' fort' : ''}" data-groupe="${i}">${g.regler ? 'Préparer dans l\'éditeur' : 'Voir dans l\'éditeur'}</button></div></div>`).join('')}</div></section>`;
  }
  async function appliquerGroupe(i, texte) {
    const g = GROUPES[i], d = decl();
    if (tourne()) return alert('Une mission tourne déjà : attends la fin ou arrête-la.');
    if (!(E.modeles || []).length) return alert('Le moteur des IA n\'est pas prêt ou aucune IA n\'est installée (onglet IA installées).');
    const x0 = d.x + 230, y0 = d.y - 20;
    const r = await post({ action: 'appliquer_groupe', nom: g.nom,
      agents: g.ia.map(([nom, role, genre], k) => ({ nom, role, modele: modeleDe(genre, g), x: x0 + k * 240, y: y0 })),
      liens: g.ia.slice(1).map((_, k) => [k, k + 1]),
      outils: g.outils.map(([t, pour], k) => ({ type: t === 'web' ? 'web' : 'appli', appli: t === 'web' ? '' : t, nom: '', pour, x: x0 + (Array.isArray(pour) ? pour[0] : pour) * 240 + N / 2 - O / 2 + k * 100, y: y0 + 200 })) });
    if (r.erreur) return alert(r.erreur);
    await versEditeur();
    if (texte) envoyer(texte);
    else { const t = L.querySelector('#eq-texte'); t.placeholder = 'ex. ' + g.ex; t.focus(); }
  }
  async function versEditeur() { await charger(); sel = ''; selO = ''; pal = null; V = null; L.querySelector('[data-vue="editeur"]').click(); }
  async function clicGroupes(b) {                 // boutons de l'onglet Équipes
    if (b.dataset.partir) { const t = L.querySelector(`[data-mission="${b.dataset.partir}"]`); if (!t.value.trim()) return t.focus(); return appliquerGroupe(+b.dataset.partir, t.value.trim()); }
    if (b.dataset.vite) { const t = L.querySelector('#eq-vite'); if (!t.value.trim()) return t.focus(); const i = equipePour(t.value); return appliquerGroupe(i, GROUPES[i].regler ? '' : t.value.trim()); }
    if (b.dataset.garder) { const t = L.querySelector('#eq-garder'); if (!t.value.trim()) return t.focus(); await agir({ action: 'equipe_garder', nom: t.value.trim() }); return; }
    if (b.dataset.reprendre) { const r = await post({ action: 'equipe_reprendre', nom: b.dataset.reprendre }); if (r.erreur) return alert(r.erreur); return versEditeur(); }
    if (b.dataset.oublier) { if (confirm(`Oublier l'équipe « ${b.dataset.oublier} » ?`)) await agir({ action: 'equipe_oublier', nom: b.dataset.oublier }); }
  }

  // ---------- « Améliore cette page » ----------
  function blocAmeliore() {
    const z = L.querySelector('#eq-am'); if (!z || !E) return;
    const m = E.amelioration || {}, bt = L.querySelector('#eq-amb');
    if (bt) { bt.classList.toggle('en', m.etat === 'en cours'); bt.querySelector('span').textContent = m.etat === 'en cours' ? 'Amélioration en cours…' : 'Améliore cette page'; }
    const dur = m.debut ? Math.round(((m.fin || Date.now() / 1000) - m.debut)) : 0;
    const et = !m.etat ? '' : m.etat === 'en cours' ? `<div class="eq-am-et en">Claude modifie la page… (${dur} s)\n« ${ech(m.texte)} »</div>`
      : m.etat === 'fini' ? `<div class="eq-am-et ok">${ech(m.resultat || 'C\'est fait.')}</div>`
      : m.etat === 'rien' ? `<div class="eq-am-et">Rien n'a changé.\n${ech(m.resultat)}</div>`
      : `<div class="eq-am-et ko">${ech(m.resultat)}</div>`;
    const h = `${et}<div class="eq-am-bas">${['fini', 'rien'].includes(m.etat) ? '<button class="eq-btn" data-a="am-annuler">Annuler ce changement</button>' : ''}${m.etat === 'fini' ? '<button class="eq-btn fort" data-a="am-recharger">Voir le résultat</button>' : ''}<button class="eq-btn" data-a="am-fermer">Fermer</button>${m.etat === 'en cours' ? '' : '<button class="eq-btn fort" data-a="am-go">Améliorer</button>'}</div>`;
    const c = z.querySelector('#eq-am-c'); if (c.dataset.h !== h) { c.innerHTML = h; c.dataset.h = h; }
  }

  function haut() {
    const pil = L.querySelector('#eq-pil'), ntl = Object.keys(E.telechargements || {}).length;
    if (pil) { pil.hidden = !ntl; pil.innerHTML = `<i></i>${ntl} téléchargement${ntl > 1 ? 's' : ''}`; }
    blocAmeliore();
    const o = E.ollama, m = L.querySelector('#eq-moteur'), nb = (E.modeles || []).length;
    m.className = 'eq-moteur ' + (o.lance ? 'ok' : o.installe ? 'att' : '');
    m.innerHTML = `<span>${E.mission.pause ? 'En pause : ' + ech(E.mission.pause) : o.lance ? 'Moteur actif' : o.installe ? 'Moteur en démarrage' : 'Moteur non installé'}</span><i></i>`;
    L.querySelector('#eq-nb').textContent = nb || '';
    L.querySelector('#eq-nb').hidden = !nb;
    const hl = !!E.equipe.hors_ligne, net = L.querySelector('#eq-net');
    net.className = 'eq-net' + (hl ? '' : ' on'); net.innerHTML = `<span>${hl ? 'Hors ligne' : 'Internet autorisé'}</span><i></i>`;
    L.querySelector('#eq-hl').hidden = !hl;
    const go = L.querySelector('[data-a="lancer"]'), arr = L.querySelector('[data-a="arreter"]');
    go.disabled = tourne(); arr.hidden = !tourne();
  }

  function dessiner() {
    if (!E) { const z = L.querySelector('#eq-conseil'); if (z) z.innerHTML = '<b>Oups</b><span>Serveur injoignable.</span>'; return; }
    haut();
    if (vue === 'ia') { const z = L.querySelector('#eq-ias-c'), h = blocIA(); if (z.dataset.h !== h) { z.innerHTML = h; z.dataset.h = h; } blocHF(); return; }
    if (vue === 'cerveau') { const z = L.querySelector('#eq-ce-c'); if (!cer) { cer = []; post({ action: 'cerveau' }).then(r => { cer = r.lecons || []; dessiner(); }); }
      if (!eco || (E.ecole?.actif && Date.now() - (eco.t || 0) > 15000)) { eco = eco || { exemples: [], file: [], historique: [] }; eco.t = Date.now(); post({ action: 'ecole_x' }).then(r => { if (r.exemples) { eco = r; eco.t = Date.now(); post({ action: 'cerveau' }).then(q => { cer = q.lecons || cer; dessiner(); }); } }); } const h = blocCerveau(); if (z.dataset.h !== h) { z.innerHTML = h; z.dataset.h = h; } grapheMaj(); return; }
    if (vue === 'suivi') return window.suiviDessiner?.(L.querySelector('#eq-su-c'), post);
    if (vue === 'jeu') return window.jeuDessiner?.(L.querySelector('#eq-jeu-c'), post);
    if (vue === 'groupes') { const z = L.querySelector('#eq-gr-c'), h = blocGroupes(); if (z.dataset.h !== h) { z.innerHTML = h; z.dataset.h = h; } return; }
    dessinerCanevas(); panneau(); chat(); journal(); fenBlender(); fenEssai();
    if (!V) ajuster();
  }
  async function charger() { E = await fetch('/api/equipe').then(r => r.json()).catch(() => null); }
  async function boucle() {
    clearTimeout(minuteur);
    const fen = document.getElementById('fen-journal');
    if (!L || !L.querySelector('.eq') || (fen && !fen.classList.contains('ouvert'))) return;
    await charger(); if (!L.querySelector('.eq')) return; dessiner(); fenActions();
    const vite = E && (tourne() || Object.keys(E.telechargements || {}).length || E.ollama.installation || !E.ollama.lance || E.amelioration?.etat === 'en cours' || E.ecole?.actif);
    minuteur = setTimeout(boucle, vite ? 1200 : 6000);
  }
  let cer = null;
  const SUJETS = { general: 'Pour tout', vitesse: 'Aller plus vite', blender: 'Blender', testeur: 'Tester une appli', navigateur: 'Navigateur des IA', web: 'Internet', site: 'Sites', solidworks: 'SolidWorks', programmes: 'Programmes du PC', connecteur: 'Comptes connectés' };
  // ---------- le cerveau dessiné comme une carte de connaissances ----------
  let G = null;
  const MOTS_VIDES = new Set('dans pour avec sans plus cette leurs elles toujours jamais faire utilise utiliser chaque entre avant après aussi comme quand'.split(' '));
  const motsDe = t => new Set((String(t).toLowerCase().match(/[a-zàâçéèêëîïôûùüÿœ_]{5,}/g) || []).filter(m => !MOTS_VIDES.has(m)));
  function grapheMaj() {
    const place = L.querySelector('#eq-graphe-place'); if (!place) return;
    if (!G) G = creerGraphe();
    if (G.boite.parentNode !== place) { place.append(G.boite); G.taille(); }
    G.donnees(cer || [], (eco || {}).exemples || []);
  }
  function creerGraphe() {
    const boite = document.createElement('div'); boite.style.cssText = 'position:absolute;inset:0';
    const cv = document.createElement('canvas'), ctx = cv.getContext('2d'), info = document.createElement('div');
    info.className = 'eq-gr-info'; info.hidden = true;
    boite.innerHTML = '<div class="eq-gr-aide">molette : zoom · glisser : déplacer · clic : détails</div>';
    boite.prepend(cv); boite.append(info);
    const N = new Map(), imgs = {};
    let liens = [], vue = { x: 0, y: 0, z: 1 }, W = 800, H = 480, chaleur = 1, survol = null, choisi = null, prise = null, anim = 0;
    const couleurs = { general: '#9aa0ff', blender: '#f5792a', testeur: '#5ad1ff', navigateur: '#4caf7a', web: '#4caf7a', site: '#4caf7a', solidworks: '#ffb340', programmes: '#c9c9d2' };
    function taille() { const r = boite.getBoundingClientRect(); W = r.width || 800; H = r.height || 480; const d = devicePixelRatio || 1; cv.width = W * d; cv.height = H * d; ctx.setTransform(d, 0, 0, d, 0, 0); reveil(); }
    function noeud(id, o, pres) {
      let n = N.get(id);
      if (!n) { const p = pres ? N.get(pres) : null, a = Math.random() * 6.28, d = p ? 40 + Math.random() * 40 : 0; n = { id, x: (p ? p.x : 0) + Math.cos(a) * d, y: (p ? p.y : 0) + Math.sin(a) * d, vx: 0, vy: 0 }; N.set(id, n); }
      Object.assign(n, o, { vu: true }); return n;
    }
    function donnees(lecons, exemples) {
      N.forEach(n => { n.vu = false; });
      const L2 = [];
      noeud('centre', { type: 'centre', label: 'Cerveau', r: 16, c: '#ffffff' });
      const sujets = new Set(['general', ...lecons.map(x => x.sujet), ...(exemples.length ? ['blender'] : [])]);
      sujets.forEach(s => { noeud('s:' + s, { type: 'sujet', label: SUJETS[s] || s, r: 10, c: couleurs[s] || '#bbb' }, 'centre'); L2.push(['centre', 's:' + s, 140]); });
      const mots = [];
      lecons.forEach(x => { const n = noeud('l:' + x.id, { type: 'lecon', label: x.texte, r: 3.5 + Math.min(x.fois || 1, 5) * 0.8, c: couleurs[x.sujet] || '#ddd', data: x }, 's:' + x.sujet); L2.push(['s:' + x.sujet, n.id, 70]); mots.push([n.id, motsDe(x.texte)]); });
      exemples.forEach(e => {
        const n = noeud('e:' + e.id, { type: 'exemple', label: e.etiquette, r: 17, c: '#f5792a', data: e }, 's:blender'); L2.push(['s:blender', n.id, 90]);
        mots.push([n.id, motsDe(e.etiquette + ' ' + e.etiquette)]);
        if (!imgs[e.id]) { const i = new Image(); i.onload = () => reveil(0.2); i.src = img(e.dossier + '\\photo.png'); imgs[e.id] = i; }
      });
      for (let i = 0; i < mots.length; i++) {             // fils entre leçons qui parlent des mêmes choses
        let k = 0;
        for (let j = i + 1; j < mots.length && k < 3; j++) { let c = 0; mots[i][1].forEach(m => { if (mots[j][1].has(m)) c++; }); if (c >= 2) { L2.push([mots[i][0], mots[j][0], 60, 1]); k++; } }
      }
      [...N.keys()].forEach(k => { if (!N.get(k).vu) N.delete(k); });
      const avant = liens.length; liens = L2.filter(l => N.has(l[0]) && N.has(l[1]));
      if (choisi && !N.has(choisi.id)) { choisi = null; info.hidden = true; }
      if (liens.length !== avant) reveil();
    }
    function reveil(t = 1) { chaleur = Math.max(chaleur, t); if (!anim) anim = requestAnimationFrame(pas); }
    function pas() {
      anim = 0; if (!boite.isConnected) return;
      const ns = [...N.values()];
      if (chaleur > 0.01) {
        for (let i = 0; i < ns.length; i++) for (let j = i + 1; j < ns.length; j++) {
          const a = ns[i], b = ns[j]; let dx = a.x - b.x, dy = a.y - b.y, d2 = dx * dx + dy * dy + 0.01;
          if (d2 > 160000) continue; const f = 1100 * (1 + (a.r + b.r) / 14) / d2, d = Math.sqrt(d2); dx /= d; dy /= d;
          a.vx += dx * f; a.vy += dy * f; b.vx -= dx * f; b.vy -= dy * f;
        }
        liens.forEach(([p, q, lg, faible]) => { const a = N.get(p), b = N.get(q); const dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1, f = (d - lg) * (faible ? 0.004 : 0.02); a.vx += dx / d * f; a.vy += dy / d * f; b.vx -= dx / d * f; b.vy -= dy / d * f; });
        ns.forEach(n => { if (n.id === 'centre') { n.x *= 0.9; n.y *= 0.9; n.vx = n.vy = 0; return; } if (prise && prise.n === n) return; n.vx -= n.x * 0.0008; n.vy -= n.y * 0.0008; n.vx *= 0.82; n.vy *= 0.82; n.x += n.vx * chaleur; n.y += n.vy * chaleur; });
        chaleur *= 0.985;
      }
      dessin(ns);
      if (chaleur > 0.01 || prise) anim = requestAnimationFrame(pas);
    }
    const ecran = n => [(n.x - vue.x) * vue.z + W / 2, (n.y - vue.y) * vue.z + H / 2];
    function dessin(ns) {
      ctx.clearRect(0, 0, W, H);
      for (let i = 0; i < 60; i++) { const x = (i * 137.5 % 1) * W, y = ((i * 71.3) % 97) / 97 * H; ctx.fillStyle = 'rgba(255,255,255,' + (0.04 + (i % 5) * 0.02) + ')'; ctx.fillRect((i * 211) % W, y, 1.2, 1.2); }
      ctx.lineWidth = 1;
      liens.forEach(([p, q, , faible]) => { const a = ecran(N.get(p)), b = ecran(N.get(q)), lie = survol && (survol.id === p || survol.id === q);
        ctx.strokeStyle = lie ? 'rgba(255,255,255,0.75)' : faible ? 'rgba(255,255,255,0.10)' : 'rgba(255,255,255,0.22)'; ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke(); });
      ns.forEach(n => {
        const [x, y] = ecran(n), r = n.r * Math.max(0.6, Math.min(vue.z, 2)), act = n === survol || n === choisi;
        if (n.type === 'exemple' && imgs[n.data.id]?.complete && imgs[n.data.id].naturalWidth) {
          const s = r * 2.2; ctx.save(); ctx.shadowColor = '#f5792a'; ctx.shadowBlur = act ? 18 : 8;
          ctx.fillStyle = '#fff'; ctx.fillRect(x - s / 2 - 2, y - s * 0.375 - 2, s + 4, s * 0.75 + 4); ctx.restore();
          ctx.drawImage(imgs[n.data.id], x - s / 2, y - s * 0.375, s, s * 0.75);
        } else {
          ctx.save(); ctx.shadowColor = n.c; ctx.shadowBlur = n.type === 'centre' ? 30 : act ? 16 : n.type === 'sujet' ? 12 : 4;
          ctx.fillStyle = n.type === 'lecon' ? (act ? '#fff' : n.c) : n.c; ctx.beginPath(); ctx.arc(x, y, r, 0, 6.29); ctx.fill(); ctx.restore();
        }
        const montre = true;
        if (montre) {
          const t = n.type === 'lecon' && !act ? n.label.slice(0, 26) + (n.label.length > 26 ? '…' : '') : n.type === 'lecon' ? n.label.slice(0, 60) + (n.label.length > 60 ? '…' : '') : n.label;
          ctx.font = (n.type === 'centre' || n.type === 'sujet' ? '600 ' : '') + (n.type === 'centre' ? 14 : n.type === 'sujet' ? 12.5 : act ? 11.5 : 9.5) + 'px system-ui,sans-serif';
          ctx.textAlign = 'center'; ctx.fillStyle = n.type === 'lecon' ? 'rgba(235,235,240,.85)' : '#fff';
          ctx.fillText(t, x, y + r + (n.type === 'exemple' ? 4 : 0) + 13);
        }
      });
    }
    function sous(ev) {
      const b = cv.getBoundingClientRect(), mx = ev.clientX - b.left, my = ev.clientY - b.top; let best = null, bd = 1e9;
      N.forEach(n => { const [x, y] = ecran(n), d = Math.hypot(x - mx, y - my), lim = Math.max(8, n.r * Math.max(0.6, Math.min(vue.z, 2)) * (n.type === 'exemple' ? 1.3 : 1) + 4); if (d < lim && d < bd) { bd = d; best = n; } });
      return best;
    }
    function details(n) {
      choisi = n; if (!n || n.type === 'centre') { info.hidden = true; return; }
      const x = n.data;
      info.innerHTML = n.type === 'lecon' ? `<span style="flex:1">${ech(x.texte)}<br><small>${ech(SUJETS[x.sujet] || x.sujet)} · ${x.source === 'toi' ? 'ajoutée par toi' : 'apprise par ' + ech(modeleNom(x.source))} · ${x.date}${x.fois > 1 ? ' · confirmée ' + x.fois + ' fois' : ''}</small></span><button class="eq-btn rouge" data-ce-sup="${ech(x.id)}">Retirer</button>`
        : n.type === 'exemple' ? `<span style="flex:1"><b>${ech(x.etiquette)}</b> (modèle 3D)<br><small>${(x.infos?.ensemble || []).map(v => v.toFixed(2)).join(' x ')} m · ${x.essais || 0} essais${x.meilleur ? ' · meilleure note ' + x.meilleur + '/100' : ''}</small></span>`
        : `<span><b>${ech(n.label)}</b><br><small>${liens.filter(l => l[0] === n.id).length} leçons et modèles</small></span>`;
      info.hidden = false; reveil(0.05);
    }
    cv.onwheel = ev => { ev.preventDefault(); const f = ev.deltaY < 0 ? 1.15 : 1 / 1.15; vue.z = Math.max(0.3, Math.min(4, vue.z * f)); reveil(0.02); };
    cv.onpointerdown = ev => { const n = sous(ev); prise = { n, x: ev.clientX, y: ev.clientY, vx: vue.x, vy: vue.y, bouge: false }; cv.setPointerCapture(ev.pointerId); cv.classList.add('tient'); reveil(0.3); };
    cv.onpointermove = ev => {
      if (prise) { const dx = ev.clientX - prise.x, dy = ev.clientY - prise.y; if (Math.abs(dx) + Math.abs(dy) > 3) prise.bouge = true;
        if (prise.n) { prise.n.x += dx / vue.z; prise.n.y += dy / vue.z; prise.x = ev.clientX; prise.y = ev.clientY; reveil(0.3); } else { vue.x = prise.vx - dx / vue.z; vue.y = prise.vy - dy / vue.z; reveil(0.02); } return; }
      const n = sous(ev); if (n !== survol) { survol = n; reveil(0.02); }
    };
    cv.onpointerup = ev => { cv.classList.remove('tient'); if (prise && !prise.bouge) details(prise.n); prise = null; };
    cv.onpointerleave = () => { survol = null; reveil(0.02); };
    addEventListener('resize', () => { if (boite.isConnected) taille(); });
    return { boite, donnees, taille };
  }
  let eco = null;
  const img = c => `/api/equipe/ref?c=${encodeURIComponent(c)}`;
  function courbe(h) {                              // notes des exercices dans le temps
    if (h.length < 2) return '';
    const w = 520, H = 90, pts = h.map((x, i) => `${(i / (h.length - 1) * w).toFixed(1)},${(H - x.note / 100 * H).toFixed(1)}`).join(' ');
    return `<svg viewBox="0 0 ${w} ${H}" style="width:100%;height:90px;background:#16161a;border-radius:10px"><polyline points="${pts}" fill="none" stroke="#5ad17a" stroke-width="2"/></svg>`;
  }
  const defEcole = mods => mods.find(m => /qwen3-vl.*instruct/.test(m)) || mods.find(m => /qwen3-vl/.test(m)) || mods.find(m => (visions || []).includes(m) && !/4b|2b/.test(m)) || mods.find(m => /coder/i.test(m)) || mods[0];
  function blocEcole() {
    const s = E.ecole || {}, x = eco || { exemples: [], file: [], historique: [] }, h = x.historique || [];
    const moy = l => l.length ? Math.round(l.reduce((t, y) => t + y.note, 0) / l.length) : 0;
    const debut = moy(h.slice(0, 5)), fin = moy(h.slice(-5));
    const mods = (E.modeles || []).map(m => m.nom);
    return `<div class="eq-mem" style="margin-top:12px"><div class="eq-mem-h"><b>École : entraînement tout seul</b>${s.actif ? '<span class="eq-chip" style="background:#1f4d2a">en cours</span>' : ''}</div>
      <p>Une seule IA fait tout : elle regarde l'image, dessine son guide de formes et modélise (choisis une IA qui « voit les images », c'est plus rapide que de passer par des petits yeux). Donne-lui des modèles 3D : elle s'entraîne à les refaire depuis leur photo, le programme compare son essai au vrai modèle (taille et forme de face, de trois-quarts et de côté) et lui donne une note. Elle tire des leçons de ses écarts et garde le code de ses meilleurs essais, qu'elle réutilise dans tes vraies missions. Les images de la file passent en premier : elle les modélise seule et enregistre chaque résultat. Tu peux la laisser tourner la nuit.</p>
      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
        <label style="flex:1;min-width:200px">Son cerveau<select id="eq-ec-mod" onchange="document.getElementById('eq-ec-yeux-l').style.display = this.selectedOptions[0].dataset.voit ? 'none' : ''">${mods.map(m => `<option value="${ech(m)}"${(visions || []).includes(m) ? ' data-voit="1"' : ''}${(s.modele ? s.modele === m : m === defEcole(mods)) ? ' selected' : ''}>${ech(modeleNom(m))}${(visions || []).includes(m) ? ' (voit les images)' : ''}</option>`).join('')}</select></label>
        <label style="flex:1;min-width:200px${(visions || []).includes(s.modele || defEcole(mods)) ? ';display:none' : ''}" id="eq-ec-yeux-l">Ses yeux (son cerveau ne voit pas)<select id="eq-ec-yeux"><option value="">Automatique</option>${(visions || []).map(n => `<option value="${ech(n)}"${s.yeux === n ? ' selected' : ''}>${ech(modeleNom(n))}</option>`).join('')}</select></label>
        ${s.actif ? '<button class="eq-btn rouge" data-a="ec-stop">Arrêter</button>' : '<button class="eq-btn fort" data-a="ec-go">Démarrer l\'entraînement</button>'}</div>
      ${s.actif || s.etape ? `<div class="eq-aide-p">${ech(s.item || '')}${s.item ? ' · ' : ''}${ech(s.etape || '')}</div>` : ''}
      ${h.length ? `<div><b>Progrès</b> <small style="color:var(--doux)">${h.length} exercices · note moyenne au début ${debut}/100, maintenant ${fin}/100 · dernier : ${h[h.length - 1].note}/100 en ${Math.round(h[h.length - 1].duree / 60)} min</small>${courbe(h)}</div>` : ''}
      <div class="eq-mem-h" style="margin-top:6px"><b>Bibliothèque 3D</b><span class="eq-chip">${x.exemples.length}</span><button class="eq-btn" data-a="ec-3d">+ Ajouter des modèles 3D</button></div>
      <small style="color:var(--doux)">obj, stl, glb, gltf, fbx, blend, ply, usd. Donne-leur un nom clair (chaise, maison, voiture…) : l'IA s'en sert quand une mission en parle.</small>
      <div class="eq-k-grille">${x.exemples.map(e => `<div class="eq-k" style="padding:10px"><img src="${img(e.dossier + '\\photo.png')}" style="width:100%;border-radius:8px;aspect-ratio:4/3;object-fit:cover"><b>${ech(e.etiquette)}</b><small>${(e.infos?.ensemble || []).map(v => v.toFixed(2)).join(' x ')} m · ${e.essais || 0} essais${e.meilleur ? ' · meilleure note ' + e.meilleur : ''}</small><div style="display:flex;gap:6px"><button class="eq-btn" data-ec-nom="${e.id}">Renommer</button><button class="eq-btn rouge" data-ec-sup="${e.id}">Retirer</button></div></div>`).join('')}</div>
      <div class="eq-mem-h" style="margin-top:6px"><b>Images à modéliser seule</b><span class="eq-chip">${x.file.filter(i => i.etat === 'en attente').length} en attente</span></div>
      <div style="display:flex;gap:8px;flex-wrap:wrap"><input id="eq-ec-mesure" style="flex:1;min-width:220px" placeholder="Mesure de référence (facultatif), ex. la porte fait 2 m"><button class="eq-btn" data-a="ec-img">+ Ajouter des images</button></div>
      ${x.file.slice(-12).reverse().map(i => `<div style="display:flex;gap:10px;align-items:center"><img src="${img(i.image)}" style="width:64px;height:48px;object-fit:cover;border-radius:6px"><span style="flex:1">${ech(i.nom)}<br><small style="color:var(--doux)">${ech(i.etat)}${i.etat === 'fait' ? ' : ' + ech(i.resultat) : i.etat === 'erreur' ? ' : ' + ech(i.resultat) : ''}</small></span><button class="eq-btn rouge" data-ec-ret="${i.id}">Retirer</button></div>`).join('')}
    </div>`;
  }
  async function ecole(c) { const r = await post(c); if (r.erreur) alert(r.erreur); if (r.exemples) eco = r; await charger(); dessiner(); }
  function choisirFichiers(accept, multiple, f) {
    const i = document.createElement('input'); i.type = 'file'; i.accept = accept; i.multiple = multiple;
    i.onchange = () => [...i.files].forEach(x => { const r = new FileReader(); r.onload = () => f(x, r.result); r.readAsDataURL(x); });
    i.click();
  }
  function blocCerveau() {
    const par = {}; (cer || []).forEach(x => (par[x.sujet] = par[x.sujet] || []).push(x));
    const src = x => x.source === 'toi' ? 'ajoutée par toi' : 'apprise par ' + modeleNom(x.source);
    return `<section class="eq-sect"><h3>Cerveau des IA <span class="eq-chip">${(cer || []).length} leçons</span></h3>
      <p>Les IA notent ici ce qu'elles apprennent : à la fin d'une mission où elles se sont trompées, elles écrivent comment ne plus refaire l'erreur, et elles peuvent noter une astuce qui a marché. Avant chaque mission, chaque IA relit les leçons qui concernent son travail. C'est du texte : ça ne prend pas de mémoire en plus. Une leçon fausse ? Retire-la.</p>
      <div id="eq-graphe-place" class="eq-graphe"></div>
      <div class="eq-mem"><div class="eq-mem-h"><b>Ajouter une leçon toi-même</b></div>
        <div style="display:flex;gap:8px;flex-wrap:wrap"><select id="eq-ce-sujet">${Object.entries(SUJETS).map(([k, v]) => `<option value="${k}">${v}</option>`).join('')}</select><input id="eq-ce-texte" style="flex:1;min-width:240px" placeholder="ex. Dans Blender, toujours poser l'objet sur le sol (z = 0)"><button class="eq-btn fort" data-a="ce-ajouter">Ajouter</button></div></div>
      ${blocEcole()}
      ${Object.keys(par).length ? Object.entries(par).map(([k, l]) => `<h3 style="margin-top:14px">${ech(SUJETS[k] || k)}</h3>${l.map(x => `<div class="eq-mem" style="flex-direction:row;align-items:center;gap:10px;padding:10px 14px"><span style="flex:1">${ech(x.texte)}<br><small style="color:var(--doux)">${src(x)} · ${x.date}${x.fois > 1 ? ' · confirmée ' + x.fois + ' fois' : ''}</small></span><button class="eq-btn rouge" data-ce-sup="${ech(x.id)}">Retirer</button></div>`).join('')}`).join('') : '<p class="eq-aide-p">Aucune leçon pour l\'instant : elles arrivent avec les missions.</p>'}</section>`;
  }
  let visions = null, blMaj = -1, blPetit = false, blFerme = 0;
  post({ action: 'vision' }).then(r => { visions = r.modeles || []; });
  function fenBlender() {                         // petite fenêtre : ce que fait Blender (caché)
    const b = E.blender || {}; let f = document.getElementById('eq-bl'), t = document.getElementById('eq-bl-tab');
    const utile = b.actif || b.maj || (E.equipe.outils || []).some(o => o.appli === 'blender');
    if (!b.actif || !b.maj || blFerme) {               // fenêtre cachée ou Blender fermé : un petit bouton pour la rouvrir
      if (f) f.remove();
      if (!utile) { if (t) t.remove(); return; }
      if (!t) {
        t = document.createElement('button'); t.id = 'eq-bl-tab'; t.className = 'eq-bl-tab';
        (document.getElementById('fen-journal') || document.body).append(t);
        t.onclick = async () => { blFerme = 0; t.remove(); if (!(E.blender || {}).actif) { t.textContent = 'Démarrage…'; await post({ action: 'blender_demarrer' }); } await charger(); fenBlender(); };
      }
      t.innerHTML = '<i></i>' + (b.actif ? 'Voir Blender' : 'Démarrer Blender');
      return;
    }
    if (t) t.remove();
    if (!f) {
      f = document.createElement('div'); f.id = 'eq-bl'; f.className = 'eq-bl';
      f.innerHTML = `<div class="eq-bl-h"><i></i><b>Blender</b><button data-bl="voir" title="Ouvrir une copie dans le vrai Blender">Ouvrir</button><button data-bl="taille" title="Plus petit / plus grand">▭</button><button data-bl="masquer" title="Cacher (un bouton « Voir Blender » permet de la rouvrir)">✕</button><button data-bl="fermer" title="Fermer Blender (libère la mémoire)">Fermer</button></div><img alt="">`;
      (document.getElementById('fen-journal') || document.body).append(f);
      f.onclick = async e => { const k = e.target.dataset.bl; if (!k) return;
        if (k === 'voir') post({ action: 'blender_voir' });
        if (k === 'taille') { blPetit = !blPetit; f.classList.toggle('petit', blPetit); }
        if (k === 'masquer') { blFerme = 1; f.remove(); fenBlender(); }
        if (k === 'fermer') { await post({ action: 'blender_fermer' }); f.remove(); await charger(); fenBlender(); } };
      const h = f.querySelector('.eq-bl-h');
      h.onpointerdown = e => { if (e.target.dataset.bl) return; const r = f.getBoundingClientRect(), dx = e.clientX - r.left, dy = e.clientY - r.top;
        const mv = ev => { f.style.left = (ev.clientX - dx) + 'px'; f.style.top = (ev.clientY - dy) + 'px'; f.style.right = f.style.bottom = 'auto'; };
        addEventListener('pointermove', mv); addEventListener('pointerup', () => removeEventListener('pointermove', mv), { once: true }); };
      blMaj = -1;
    }
    if (blMaj !== b.maj) { blMaj = b.maj; f.querySelector('img').src = '/api/equipe/apercu?t=' + b.maj; }
  }
  // ---------- dossier d'essai : ce que l'équipe a créé, avec l'aperçu ----------
  let esOuvert = false, esVu = null, esMaj = -1, esDossier = '', esFic = '', esGrand = false;
  function fenEssai() {
    const s = E.essai || {}; let f = document.getElementById('eq-es'), t = document.getElementById('eq-es-tab');
    const fen = document.getElementById('fen-journal') || document.body, n = (s.fichiers || []).length;
    if (!L || !L.querySelector('.eq') || !(n || (E.equipe.outils || []).some(o => o.appli === 'essai'))) { f?.remove(); t?.remove(); return; }
    if (esVu === null) esVu = n ? s.dossier : '';
    if (n && s.dossier !== esVu) { esVu = s.dossier; esOuvert = true; }      // premier fichier d'un nouvel essai : la fenêtre s'ouvre seule
    if (!esOuvert) {
      f?.remove();
      if (!t) { t = document.createElement('button'); t.id = 'eq-es-tab'; t.className = 'eq-bl-tab eq-es-tab'; fen.append(t); t.onclick = () => { esOuvert = true; fenEssai(); }; }
      const h = '<i></i>Voir l\'essai' + (n ? ` (${n} fichier${n > 1 ? 's' : ''})` : ''); if (t.dataset.v !== h) { t.innerHTML = h; t.dataset.v = h; }
      return;
    }
    t?.remove();
    if (!f) {
      f = document.createElement('div'); f.id = 'eq-es'; f.className = 'eq-es' + (esGrand ? ' grand' : '');
      f.innerHTML = `<div class="eq-bl-h"><i></i><b>Essai</b><select title="Choisir un essai"></select><button data-es="recharger" title="Reprendre la page depuis le début">Relancer</button><button data-es="taille">${esGrand ? 'Réduire' : 'Agrandir'}</button><button data-es="fermer" title="Cacher">✕</button></div>
        <div class="eq-es-f"></div><div class="eq-es-v"></div>
        <div class="eq-es-b"><small></small><button class="eq-btn" data-es="dossier">Ouvrir le dossier</button><button class="eq-btn fort" data-es="corriger"></button></div>`;
      fen.append(f); esMaj = -1;
      f.onclick = async e => {
        const b = e.target.closest('button'); if (!b) return;
        if (b.dataset.esf) { esFic = b.dataset.esf; esMaj = -1; return fenEssai(); }
        const k = b.dataset.es;
        if (k === 'fermer') { esOuvert = false; fenEssai(); }
        if (k === 'taille') { esGrand = !esGrand; f.classList.toggle('grand', esGrand); f.style.cssText = ''; b.textContent = esGrand ? 'Réduire' : 'Agrandir'; }
        if (k === 'recharger') { esMaj = -1; fenEssai(); }
        if (k === 'dossier') { const r = await post({ action: 'essai_dossier' }); if (r.erreur) alert(r.erreur); }
        if (k === 'corriger') {
          const r = await post({ action: 'essai_corriger', oui: !(E.essai || {}).corriger }); if (r.erreur) return alert(r.erreur);
          E.essai = r.essai; fenEssai();
          if (r.essai.corriger) { if (esGrand) f.querySelector('[data-es=taille]').click(); const q = L.querySelector('#eq-texte'); if (q) { q.placeholder = 'Que faut-il changer ? ex. mets le fond en bleu et agrandis les boutons'; q.focus(); } }
        }
      };
      f.querySelector('select').onchange = async e => { const r = await post({ action: 'essai_choisir', nom: e.target.value }); if (r.erreur) return alert(r.erreur); E.essai = r.essai; esVu = r.essai.dossier; esMaj = -1; fenEssai(); };
      f.querySelector('.eq-bl-h').onpointerdown = e => { if (esGrand || e.target.closest('button,select')) return; const r = f.getBoundingClientRect(), dx = e.clientX - r.left, dy = e.clientY - r.top;
        f.classList.add('bouge');                  // sinon la page de l'aperçu avale la souris
        const mv = ev => { f.style.left = (ev.clientX - dx) + 'px'; f.style.top = (ev.clientY - dy) + 'px'; f.style.right = f.style.bottom = 'auto'; };
        addEventListener('pointermove', mv); addEventListener('pointerup', () => { removeEventListener('pointermove', mv); f.classList.remove('bouge'); }, { once: true }); };
    }
    const sel = f.querySelector('select'), ops = (s.essais || []).map(x => `<option${x === s.dossier ? ' selected' : ''}>${ech(x)}</option>`).join('');
    if (sel.dataset.v !== ops) { sel.innerHTML = ops; sel.dataset.v = ops; } sel.style.visibility = ops ? '' : 'hidden';
    f.querySelector('[data-es=corriger]').textContent = s.corriger ? 'Annuler le changement' : 'Demander un changement';
    f.querySelector('.eq-es-b small').textContent = s.corriger ? 'Écris ce qu\'il faut changer dans la mission, puis envoie.' : (s.programmes || []).length ? 'Contient un programme : il n\'a pas été lancé.' : 'Rien n\'est installé sur ton PC.';
    if (esMaj === s.maj && esDossier === s.dossier) return;
    if (esDossier !== s.dossier || !(s.fichiers || []).some(x => x.nom === esFic)) esFic = s.fichiers?.[0]?.nom || '';
    esMaj = s.maj; esDossier = s.dossier;
    f.querySelector('.eq-es-f').innerHTML = (s.fichiers || []).map(x => `<button data-esf="${ech(x.nom)}"${x.nom === esFic ? ' class="on"' : ''}>${ech(x.nom)}</button>`).join('');
    const v = f.querySelector('.eq-es-v');
    if (!esFic) { v.innerHTML = '<p>Rien pour l\'instant. Lance une mission : les fichiers que l\'équipe crée apparaîtront ici.</p>'; return; }
    const url = '/api/equipe/essai/' + s.dossier + '/' + esFic.split('/').map(encodeURIComponent).join('/');
    if (/\.html?$/i.test(esFic)) { const i = document.createElement('iframe'); i.setAttribute('sandbox', 'allow-scripts allow-modals allow-forms'); i.src = url + '?t=' + Date.now(); v.replaceChildren(i); }
    else { const p = document.createElement('pre'); v.replaceChildren(p); fetch(url).then(r => r.text()).then(x => { p.textContent = x; }); }
  }
  // ---------- fenêtre « Ce que fait l'IA » : chaque action en direct ----------
  let actOuvert = 0, actPetit = false, actDernier = 0, actFil = [], actCharge = false;
  const NOMS_OUTILS = { essai_ecrire: 'Écrit un fichier dans le dossier d\'essai', essai_remplacer: 'Corrige un fichier', essai_lire: 'Relit un fichier', essai_liste: 'Regarde le dossier d\'essai', essai_tester: 'Teste la page', blender_python: 'Lance du code dans Blender', blender_apercu: 'Regarde son modèle', image_reference: 'Regarde l\'image de départ',
    image_reperer: 'Pose des repères sur l\'image', image_forme: 'Trace une forme sur l\'image', image_echelle: 'Calcule l\'échelle', image_formes: 'Vérifie les formes tracées',
    blender_rendu: 'Fait un rendu', blender_exporter: 'Exporte le modèle', blender_enregistrer: 'Enregistre', blender_etat: 'Regarde la scène', blender_ouvrir: 'Ouvre Blender',
    guide_formes: 'Dessine le guide de modélisation', retenir: 'Note une leçon dans le cerveau', diviser: 'Partage le travail entre ses aides', blender_parties: 'Fait construire les parties par ses aides' };
  const hh = t => new Date(t * 1000).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
  function actHtml(x) {
    const tete = (t, q) => `<header>${t}${q ? ` <span style="font-weight:400;color:#999">${ech(modeleNom(q))}</span>` : ''}<small>${hh(x.t)}</small></header>`;
    const im = x.image ? `<img src="data:image/png;base64,${x.image}" alt="">` : '';
    if (x.genre === 'pense') return `<div class="eq-act-e pense">${tete('Réfléchit', x.qui)}<p>${ech(x.texte)}</p></div>`;
    if (x.genre === 'yeux') return `<div class="eq-act-e yeux">${tete('Ses yeux regardent l\'image', x.qui)}<p>${ech(x.texte)}</p></div>`;
    if (x.genre === 'guide') return `<div class="eq-act-e etape" style="border-color:#f5792a">${tete('Guide de modélisation')}${im.replace('max-height:220px', '')}</div>`;
    if (x.genre === 'etape') return `<div class="eq-act-e etape">${tete(ech(x.texte))}${im}</div>`;
    if (x.genre === 'note') return `<div class="eq-act-e note">${tete(ech(x.texte))}${(x.ecarts || []).map(e => `<p>· ${ech(e)}</p>`).join('')}</div>`;
    const a = x.args || {}, code = a.code, autres = Object.entries(a).filter(([k]) => k !== 'code');
    const err = /^(Erreur|ATTENTION)/.test(x.res || '');
    return `<div class="eq-act-e outil">${tete(ech(NOMS_OUTILS[x.outil] || x.outil), x.qui)}
      ${autres.map(([k, v]) => `<p><span style="color:#888">${ech(k)} :</span> ${ech(v)}</p>`).join('')}
      ${code ? `<pre>${ech(code)}</pre>` : ''}
      ${x.res && x.res !== 'fait' ? `<p class="res${err ? ' err' : ''}">→ ${ech(x.res.length > 600 ? x.res.slice(0, 600) + '…' : x.res)}</p>` : x.res === 'fait' ? '<p class="res">→ fait</p>' : ''}${im}</div>`;
  }
  async function fenActions() {
    let f = document.getElementById('eq-act'), t = document.getElementById('eq-act-tab');
    const fen = document.getElementById('fen-journal') || document.body;
    if (!L || !L.querySelector('.eq')) { f?.remove(); t?.remove(); return; }
    if (!actOuvert) {
      f?.remove();
      if (!t) { t = document.createElement('button'); t.id = 'eq-act-tab'; t.className = 'eq-bl-tab eq-act-tab'; t.innerHTML = '<i></i>Voir ce que fait l\'IA'; fen.append(t);
        t.onclick = () => { actOuvert = 1; t.remove(); fenActions(); }; }
      return;
    }
    t?.remove();
    if (!f) {
      f = document.createElement('div'); f.id = 'eq-act'; f.className = 'eq-act' + (actPetit ? ' petit' : '');
      f.innerHTML = `<div class="eq-bl-h"><i></i><b>Ce que fait l'IA, en direct</b><button data-ac="haut" title="Revenir à la dernière action">↓ Dernière</button><button data-ac="vider" title="Effacer ce qui est affiché">Effacer</button><button data-ac="taille" title="Plus petit / plus grand">▭</button><button data-ac="fermer" title="Cacher">✕</button></div><div class="eq-act-l"><div class="eq-act-vide">Rien pour l'instant. Lance une mission ou l'entraînement : chaque action de l'IA s'affichera ici, avec le code qu'elle écrit, ce que ses yeux voient et les images.</div></div>`;
      fen.append(f);
      const l = f.querySelector('.eq-act-l');
      f.onclick = e => { const k = e.target.dataset.ac;
        if (e.target.tagName === 'IMG' && e.target.closest('.eq-act-e')) { const w = open(); if (w) w.document.write(`<body style="margin:0;background:#111"><img src="${e.target.src}" style="max-width:100%">`); return; }
        if (k === 'fermer') { actOuvert = 0; f.remove(); fenActions(); }
        if (k === 'taille') { actPetit = !actPetit; f.classList.toggle('petit', actPetit); }
        if (k === 'vider') { actFil = []; l.innerHTML = '<div class="eq-act-vide">Effacé. Les prochaines actions s\'afficheront ici.</div>'; }
        if (k === 'haut') l.scrollTop = l.scrollHeight; };
      const h = f.querySelector('.eq-bl-h');
      h.onpointerdown = e => { if (e.target.dataset.ac) return; const r = f.getBoundingClientRect(), dx = e.clientX - r.left, dy = e.clientY - r.top;
        const mv = ev => { f.style.left = (ev.clientX - dx) + 'px'; f.style.top = (ev.clientY - dy) + 'px'; f.style.right = f.style.bottom = 'auto'; };
        addEventListener('pointermove', mv); addEventListener('pointerup', () => removeEventListener('pointermove', mv), { once: true }); };
      actDernier = Math.max(0, actDernier - 40); actFil = [];
    }
    if (actCharge) return; actCharge = true;
    try {
      const r = await post({ action: 'fil', depuis: actDernier }); const nv = (r.fil || []).filter(x => !actFil.some(y => y.n === x.n));
      if (r.dernier < actDernier) actDernier = 0;
      if (nv.length) {
        const l = f.querySelector('.eq-act-l'), enBas = l.scrollHeight - l.scrollTop - l.clientHeight < 60;
        l.querySelector('.eq-act-vide')?.remove();
        nv.forEach(x => { actFil.push(x); l.insertAdjacentHTML('beforeend', actHtml(x)); });
        while (l.children.length > 120) l.firstElementChild.remove();
        actDernier = Math.max(actDernier, ...nv.map(x => x.n));
        if (enBas) l.scrollTop = l.scrollHeight;
      }
      f.querySelector('.eq-bl-h i').style.animation = (tourne() || E.ecole?.actif) ? '' : 'none';
    } finally { actCharge = false; }
  }
  async function agir(c) { const r = await post(c); if (r.erreur) alert(r.erreur); await charger(); dessiner(); return r; }

  async function nouvelleIA(apres, pos, modele) {     // ajoute une IA (après « apres » si donné) et ouvre son réglage
    const src = apres === 'decl' ? decl() : parId(apres), ag = agents();
    const p = pos || (src ? { x: src.x + 230, y: src.y + (apres !== 'decl' && E.equipe.liens.some(l => l[0] === apres) ? 170 : 0) }
      : ag.length ? { x: Math.max(...ag.map(x => x.x)) + 230, y: Math.min(...ag.map(x => x.y)) } : { x: decl().x + 230, y: decl().y });
    const r = await post({ action: 'ajouter', nom: `IA ${ag.length + 1}`, modele: modele || (E.modeles || [])[0]?.nom || 'claude', role: '' });
    if (r.erreur) return alert(r.erreur);
    await charger();
    const nv = agents()[agents().length - 1]; if (!nv) return;
    await post({ action: 'placer', id: nv.id, x: Math.max(0, Math.round(p.x)), y: Math.max(0, Math.round(p.y)) });
    if (apres && apres !== 'decl') await post({ action: 'lier', de: apres, a: nv.id });
    await charger(); sel = nv.id; selO = ''; pal = null; ficheDe = null; dessiner();
    setTimeout(() => L.querySelector('#eq-f-role')?.focus(), 50);
  }
  async function nouvelOutil(type, extra, pour, pos) {
    const a = parId(pour);
    let p = pos;
    if (!p && a) p = { x: a.x + N / 2 - O / 2 + outilsDe(a.id).length * 100, y: a.y + 200 };
    if (!p) { const pts = [decl(), ...agents(), ...lesOutils()]; p = { x: Math.min(...pts.map(q => q.x)) + 230, y: Math.max(...pts.map(q => q.y)) + 200 }; }
    const r = await post({ action: 'ajouter_outil', type, ...extra, pour: pour || '', x: Math.round(p.x), y: Math.round(p.y) });
    if (r.erreur) return alert(r.erreur);
    await charger(); pal = null; ficheDe = null;
    if (['site', 'connecteur'].includes(type) || extra.appli === 'testeur' || !a) { sel = ''; selO = r.id; } else { sel = a.id; selO = ''; }
    dessiner();
    setTimeout(() => L.querySelector('#eq-o-url')?.focus(), 50);
  }
  const rien = () => { sel = ''; selO = ''; pal = null; lienSel = -1; brSel = -1; depSel = ''; ficheDe = null; };
  async function envoyer(texte) {
    const t = L.querySelector('#eq-texte'), M = E.mission;
    texte = (texte ?? t.value).trim();
    if (M.etat === 'question') { t.value = ''; await agir({ action: 'repondre', texte }); return boucle(); }
    if (M.etat === 'en cours') return;
    if (!agents().length) { alert('Ajoute d\'abord au moins une IA : touche le + à droite du nœud de départ.'); return; }
    if (!texte) return t.focus();
    t.value = ''; t.style.height = '';
    const r = await agir({ action: 'lancer', texte, mode: L.querySelector('#eq-mode').value, tours: +L.querySelector('#eq-tours').value });
    etape = -1; if (!r.erreur) boucle();
  }

  function brancher() {
    const Z = L.querySelector('.eq'), C = L.querySelector('#eq-c');
    Z.addEventListener('keydown', e => {
      e.stopPropagation();
      if (e.target.id === 'eq-texte' && e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); envoyer(); }
      if (e.target.id === 'eq-vite' && e.key === 'Enter') Z.querySelector('[data-vite]')?.click();
      if (e.target.dataset.mission && e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); Z.querySelector(`[data-partir="${e.target.dataset.mission}"]`)?.click(); }
      if (e.target.id === 'eq-hf-q' && e.key === 'Enter') Z.querySelector('[data-a="hf-chercher"]')?.click();
      if (e.target.id === 'eq-autre' && e.key === 'Enter') Z.querySelector('[data-a="autre"]')?.click();
    });
    Z.addEventListener('input', e => { e.stopPropagation(); if (e.target.id === 'eq-vite') L.querySelector('#eq-vite-d').textContent = e.target.value.trim().length > 3 ? 'Équipe choisie : ' + GROUPES[equipePour(e.target.value)].nom : ''; if (e.target.id === 'eq-texte') { e.target.style.height = ''; e.target.style.height = Math.min(110, e.target.scrollHeight) + 'px'; } });
    Z.addEventListener('change', e => { if (e.target.id === 'eq-mode' || e.target.id === 'eq-tours') localStorage.setItem(e.target.id, e.target.value); });
    if (!window.eqTouches) { window.eqTouches = 1; addEventListener('keydown', e => {   // Suppr : enlève la flèche choisie (branché une seule fois)
      if (!L || !L.querySelector('.eq') || /INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName)) return;
      if ((e.key === 'Delete' || e.key === 'Backspace') && lienSel >= 0) { const i = lienSel; lienSel = -1; agir({ action: 'delier', i }); }
      if ((e.key === 'Delete' || e.key === 'Backspace') && depSel) { const id = depSel; depSel = ''; agir({ action: 'couper_depart', id }); }
      if ((e.key === 'Delete' || e.key === 'Backspace') && brSel >= 0) { const i = brSel; brSel = -1; agir({ action: 'debrancher', i }); }
      if (e.key === 'Delete' && sel && vue === 'editeur') { const x = parId(sel); if (x && confirm(`Supprimer « ${x.nom} » de l'équipe ?`)) agir({ action: 'retirer', id: x.id }).then(() => { sel = ''; dessiner(); }); }
      if (e.key === 'Delete' && selO && vue === 'editeur') { const o = parO(selO); if (o && confirm(`Supprimer l'outil « ${nomO(o)} » ?`)) agir({ action: 'retirer_outil', id: o.id }).then(() => { selO = ''; dessiner(); }); }
      if (e.key === 'Escape' && (sel || selO || pal || lienSel >= 0 || brSel >= 0 || depSel)) { rien(); dessiner(); }
    }); }
    Z.onclick = async e => {
      e.stopPropagation();
      const b = e.target.closest('button'); if (!b) return;
      if (b.dataset.vue) { vue = b.dataset.vue; Z.querySelectorAll('.eq-onglets button').forEach(x => x.classList.toggle('on', x === b)); Z.querySelectorAll('[data-vue-c]').forEach(x => { x.hidden = x.dataset.vueC !== vue; }); if (vue === 'editeur') { dessinerCanevas(true); ficheDe = null; } return dessiner(); }
      if (b.dataset.partir || b.dataset.vite || b.dataset.garder || b.dataset.reprendre || b.dataset.oublier) return clicGroupes(b);
      if (b.dataset.ex) { L.querySelector('#eq-texte').value = b.dataset.ex; return L.querySelector('#eq-texte').focus(); }
      if (b.dataset.role) { const [n, r] = ROLES[+b.dataset.role], nom = L.querySelector('#eq-f-nom'); L.querySelector('#eq-f-role').value = r; if (/^IA \d+$/.test(nom.value.trim())) nom.value = n; return; }
      if (b.dataset.stub) { rien(); pal = { apres: b.dataset.stub }; return dessiner(); }
      if (b.dataset.pal) {
        const k = b.dataset.pal, p = pal; rien();
        if (k === 'locale' || k === 'claude') return nouvelleIA(p.apres || null, p.pos, k === 'claude' ? 'claude' : (E.modeles || [])[0]?.nom || 'claude');
        const appli = ['solidworks', 'programmes', 'testeur', 'navigateur', 'blender', 'essai'].includes(k);
        return nouvelOutil(appli ? 'appli' : k, { appli: appli ? k : '' }, p.pour, p.pos);
      }
      if (b.dataset.a === 'ec-go') return ecole({ action: 'ecole_demarrer', modele: L.querySelector('#eq-ec-mod').value, yeux: L.querySelector('#eq-ec-yeux').value });
      if (b.dataset.a === 'ec-stop') return ecole({ action: 'ecole_arreter' });
      if (b.dataset.a === 'ec-3d') return choisirFichiers('.obj,.stl,.glb,.gltf,.fbx,.blend,.ply,.usd,.usdz', true, async (x, d) => {
        const et = prompt(`Nom de l'objet « ${x.name} » (chaise, maison…) :`, x.name.replace(/\.[^.]+$/, '').replace(/[_\-.]+/g, ' ')); if (et === null) return;
        b.textContent = 'Analyse dans Blender…'; await ecole({ action: 'ecole_importer', nom: x.name, donnees: d, etiquette: et }); });
      if (b.dataset.a === 'ec-img') { const m = L.querySelector('#eq-ec-mesure').value; return choisirFichiers('image/*', true, (x, d) => ecole({ action: 'ecole_image', nom: x.name, donnees: d, mesure: m })); }
      if (b.dataset.ecSup) { if (confirm('Retirer ce modèle de la bibliothèque ?')) return ecole({ action: 'ecole_supprimer', id: b.dataset.ecSup }); return; }
      if (b.dataset.ecNom) { const et = prompt('Nouveau nom :'); if (et) return ecole({ action: 'ecole_renommer', id: b.dataset.ecNom, etiquette: et }); return; }
      if (b.dataset.ecRet) return ecole({ action: 'ecole_retirer_image', id: b.dataset.ecRet });
      if (b.dataset.ceSup) { const r = await post({ action: 'cerveau_supprimer', id: b.dataset.ceSup }); cer = r.lecons || cer; return dessiner(); }
      if (b.dataset.a === 'ce-ajouter') { const t = L.querySelector('#eq-ce-texte').value.trim(); if (!t) return; const r = await post({ action: 'cerveau_ajouter', texte: t, sujet: L.querySelector('#eq-ce-sujet').value }); if (r.erreur) return alert(r.erreur); cer = r.lecons; return dessiner(); }
      if (b.dataset.a === 'nav-ouvrir') return agir({ action: 'navigateur_ouvrir' });
      if (b.dataset.a === 'bl-sans') { const o = parO(selO); return agir({ action: 'modifier_outil', ...o, image: '' }); }
      if (b.dataset.a === 'bl-image') {
        const o = parO(selO), f = document.createElement('input'); f.type = 'file'; f.accept = 'image/*';
        f.onchange = () => { const x = f.files[0]; if (!x) return; const r = new FileReader();
          r.onload = async () => { const res = await post({ action: 'blender_image', nom: x.name, donnees: r.result }); if (res.erreur) return alert(res.erreur);
            agir({ action: 'modifier_outil', ...o, mesure: L.querySelector('#eq-o-mesure')?.value ?? o.mesure, voyeur: L.querySelector('#eq-o-voyeur')?.value ?? o.voyeur, image: res.chemin }); };
          r.readAsDataURL(x); };
        return f.click();
      }
      if (b.dataset.selO) { rien(); selO = b.dataset.selO; return dessiner(); }
      if (b.dataset.deb) { const i = +b.dataset.deb; brSel = -1; ficheDe = null; return agir({ action: 'debrancher', i }); }
      if (b.dataset.poubdep) { const id = b.dataset.poubdep; depSel = ''; return agir({ action: 'couper_depart', id }); }
      if (b.dataset.poub) { const i = +b.dataset.poub; lienSel = -1; return agir({ action: 'delier', i }); }
      if (b.dataset.et) { etape = +b.dataset.et; return journal(); }
      if (b.dataset.hfRepo) return hfVersions(b.dataset.hfRepo);
      if (b.dataset.inst) { aSuppr = ''; return agir({ action: 'installer', nom: b.dataset.inst }).then(boucle); }
      if (b.dataset.annul) { b.disabled = true; b.textContent = 'Annulation…'; return agir({ action: 'annuler_telechargement', nom: b.dataset.annul }).then(boucle); }
      if (b.dataset.morceaux) { b.disabled = true; b.textContent = 'Démarrage…'; return agir({ action: 'installer_morceaux', repo: hf.repo, quant: b.dataset.morceaux }).then(boucle); }
      if (b.dataset.delier) { await agir({ action: 'delier', i: +b.dataset.delier }); return majFils(); }
      if (b.dataset.groupe) return appliquerGroupe(+b.dataset.groupe);
      if (b.dataset.desinst) { if (aSuppr !== b.dataset.desinst) { aSuppr = b.dataset.desinst; return dessiner(); } aSuppr = ''; b.textContent = 'Désinstallation…'; return agir({ action: 'desinstaller', nom: b.dataset.desinst }); }
      const a = b.dataset.a; if (!a) return;
      if (a === 'moteur') return Z.querySelector('[data-vue="ia"]').click();
      if (a === 'installer_ollama') { b.disabled = true; b.textContent = 'Installation…'; await agir({ action: 'installer_ollama' }); return boucle(); }
      if (a === 'demarrer') return agir({ action: 'demarrer' });
      if (a === 'hf-chercher') {
        const q = L.querySelector('#eq-hf-q').value.trim(); if (!q) return L.querySelector('#eq-hf-q').focus();
        if (/huggingface\.co\/|hf\.co\/|^[\w.-]+\/[\w.-]+$/.test(q)) return hfVersions(q);
        hf = { res: null, repo: '', versions: null, attente: 'Recherche sur Hugging Face…', q, limite: 30 }; blocHF();
        const r = await post({ action: 'hf_chercher', texte: q, limite: 30 });
        hf = { res: r.erreur ? [] : r.modeles, repo: '', versions: null, attente: r.erreur || '', q, limite: 30 }; return blocHF();
      }
      if (a === 'hf-plus') {
        b.disabled = true; b.textContent = 'Chargement…';
        const lim = (hf.limite || 30) + 40, r = await post({ action: 'hf_chercher', texte: hf.q, limite: lim });
        if (!r.erreur) { hf.res = r.modeles; hf.limite = lim; } return blocHF();
      }
      if (a === 'hf-retour') { hf.repo = ''; hf.versions = null; return blocHF(); }
      if (a === 'autre') { const n = L.querySelector('#eq-autre').value.trim(); if (n) { await agir({ action: 'installer', nom: n }); boucle(); } return; }
      if (a === 'palette') { rien(); pal = {}; return dessiner(); }
      if (a === 'eco') return agir({ action: 'eco_ram', valeur: !(E.memoire || {}).eco });
      if (a === 'liberer') { b.disabled = true; b.textContent = 'Libération…'; return agir({ action: 'liberer' }); }
      if (a === 'fil-vers' || a === 'fil-de') { const x = L.querySelector('#eq-f-vers').value; await agir(a === 'fil-vers' ? { action: 'lier', de: sel, a: x } : { action: 'lier', de: x, a: sel }); return majFils(); }
      if (a === 'relier-depart') { await agir({ action: 'relier_depart', id: sel }); return majFils(); }
      if (a === 'pil') return Z.querySelector('[data-vue="ia"]').click();
      if (a === 'ameliore') { L.querySelector('#eq-am').hidden = false; blocAmeliore(); return L.querySelector('#eq-am-t').focus(); }
      if (a === 'am-fermer') { L.querySelector('#eq-am').hidden = true; return; }
      if (a === 'am-go') { const t = L.querySelector('#eq-am-t').value.trim(); if (!t) return L.querySelector('#eq-am-t').focus(); await agir({ action: 'ameliorer', texte: t }); L.querySelector('#eq-am-t').value = ''; return boucle(); }
      if (a === 'am-annuler') { await agir({ action: 'annuler_amelioration' }); return location.reload(); }
      if (a === 'am-recharger') return location.reload();
      if (a === 'palette-outil') { const id = sel; rien(); pal = { pour: id }; return dessiner(); }
      if (a === 'internet') { const hl = !E.equipe.hors_ligne; ficheDe = null; await agir({ action: 'hors_ligne', valeur: hl }); return dessinerCanevas(true); }
      if (a === 'connecter') return document.querySelector('#jo-cote [data-pj="skills"]')?.click();
      if (a === 'retirer-outil') { const o = parO(selO); if (o && confirm(`Retirer l'outil « ${nomO(o)} » ?`)) { await agir({ action: 'retirer_outil', id: selO }); rien(); dessiner(); } return; }
      if (a === 'enreg-outil') {
        const o = parO(selO); if (!o) return;
        const v = id => L.querySelector(id)?.value;
        b.textContent = 'Enregistré ✓'; ficheDe = null;
        return agir({ action: 'modifier_outil', id: o.id, nom: v('#eq-o-nom') ?? o.nom, url: v('#eq-o-url') ?? o.url, connecteur: v('#eq-o-conn') ?? o.connecteur, appli: v('#eq-o-appli') ?? o.appli, cible: v('#eq-o-cible') ?? o.cible, mode: v('#eq-o-mode') ?? o.mode, image: v('#eq-o-image') ?? o.image, mesure: v('#eq-o-mesure') ?? o.mesure, voyeur: v('#eq-o-voyeur') ?? o.voyeur });
      }
      if (a === 'ajuster') return ajuster();
      if (a === 'zplus') return zoomer(1.2);
      if (a === 'zmoins') return zoomer(1 / 1.2);
      if (a === 'ranger') return ranger();
      if (a === 'chat') { const bas = L.querySelector('#eq-bas'); bas.hidden = !bas.hidden; chatCache = bas.hidden; localStorage.setItem('eq-chat-cache', chatCache); b.lastChild.textContent = bas.hidden ? ' Afficher le chat' : ' Masquer le chat'; return; }
      if (a === 'lancer') { const bas = L.querySelector('#eq-bas'); if (bas.hidden) L.querySelector('[data-a="chat"]').click(); return L.querySelector('#eq-texte').value.trim() ? envoyer() : L.querySelector('#eq-texte').focus(); }
      if (a === 'envoyer') return envoyer();
      if (a === 'libre') return envoyer('');
      if (a === 'arreter') return agir({ action: 'arreter' });
      if (a === 'fermer') { rien(); return dessiner(); }
      if (a === 'retirer') { const x = parId(sel); if (x && confirm(`Retirer « ${x.nom} » de l'équipe ?`)) { await agir({ action: 'retirer', id: sel }); sel = ''; dessiner(); } return; }
      if (a === 'enregistrer') {
        b.textContent = 'Enregistré ✓'; ficheDe = null;
        await agir({ action: 'modifier', id: sel, nom: L.querySelector('#eq-f-nom').value, role: L.querySelector('#eq-f-role').value, modele: L.querySelector('#eq-f-mod').value, seule: L.querySelector('#eq-f-seule')?.checked, yeux: L.querySelector('#eq-f-yeux')?.value ?? parId(sel)?.yeux, aides: +(L.querySelector('#eq-f-aides')?.value || parId(sel)?.aides || 3) });
        return;
      }
    };

    // Canevas : glisser le fond = se déplacer, molette = zoom, glisser une IA = la déplacer, tirer depuis son rond = la relier
    C.addEventListener('wheel', e => { e.preventDefault(); e.stopPropagation(); zoomer(Math.exp(-e.deltaY / 500), e.clientX, e.clientY); }, { passive: false });
    C.addEventListener('pointerdown', e => {
      if (e.button || e.target.closest('button,.eq-panneau,.eq-conseil')) return;
      const out = e.target.closest('.eq-out'), n = e.target.closest('.eq-n'), lien = e.target.closest('[data-lien]'), dep = e.target.closest('[data-dep]');
      if (dep) { rien(); depSel = dep.dataset.dep; panneau(); dessinerCanevas(); return; }
      const port = e.target.closest('.eq-port'), on = e.target.closest('.eq-o'), br = e.target.closest('[data-branche]');
      if (lien) { rien(); lienSel = +lien.dataset.lien; panneau(); dessinerCanevas(); return; }
      if (br) { rien(); brSel = +br.dataset.branche; panneau(); dessinerCanevas(); return; }
      const p0 = { x: e.clientX, y: e.clientY };
      if (port) geste = { type: 'branche', agent: port.dataset.outport, outil: port.dataset.oport, p0 };
      else if (out) geste = { type: 'lien', de: out.dataset.out, p0 };
      else if (on) { const t = parO(on.dataset.o); geste = { type: 'outil', id: t.id, n: on, p0, o: { x: t.x, y: t.y } }; }
      else if (n) { const id = n.dataset.n, o = id === 'decl' ? decl() : parId(id); geste = { type: 'noeud', id, n, p0, o: { x: o.x, y: o.y } }; }
      else { geste = { type: 'pan', p0, v: { ...V } }; C.classList.add('pan'); }
      C.setPointerCapture(e.pointerId);
    });
    C.addEventListener('pointermove', e => {
      const g = geste; if (!g) return;
      const dx = e.clientX - g.p0.x, dy = e.clientY - g.p0.y;
      if (!g.bouge && Math.hypot(dx, dy) < 4) return; g.bouge = true;
      if (g.type === 'pan') { V = { ...g.v, x: g.v.x + dx, y: g.v.y + dy }; return appliquer(); }
      if (g.type === 'noeud') {
        const x = Math.round((g.o.x + dx / V.k) / 10) * 10, y = Math.round((g.o.y + dy / V.k) / 10) * 10;
        if (g.id === 'decl') D = { x, y }; else { const a = parId(g.id); a.x = Math.max(0, x); a.y = Math.max(0, y); }
        const o = g.id === 'decl' ? D : parId(g.id);
        g.n.style.left = o.x + 'px'; g.n.style.top = o.y + 'px';
        const s = L.querySelector(`[data-stubde="${CSS.escape(g.id)}"]`); if (s) { s.style.left = o.x + N + 8 + 'px'; s.style.top = o.y + N / 2 - 12 + 'px'; }
        return liens();
      }
      if (g.type === 'outil') {
        const t = parO(g.id); t.x = Math.round((g.o.x + dx / V.k) / 10) * 10; t.y = Math.round((g.o.y + dy / V.k) / 10) * 10;
        g.n.style.left = t.x + 'px'; g.n.style.top = t.y + 'px'; return liens();
      }
      if (g.type === 'branche') {
        const p = monde(e.clientX, e.clientY), a = parId(g.agent), o = parO(g.outil);
        const [x1, y1] = a ? [a.x + N / 2, a.y + N + 6] : [o.x + O / 2, o.y - 6], c = Math.max(30, Math.abs(p.y - y1) / 2) * (a ? 1 : -1);
        return L.querySelector('#eq-tmp').setAttribute('d', `M${x1},${y1} C${x1},${y1 + c} ${p.x},${p.y - c} ${p.x},${p.y}`);
      }
      if (g.type === 'lien') {
        const src = g.de === 'decl' ? decl() : parId(g.de), p = monde(e.clientX, e.clientY);
        L.querySelector('#eq-tmp').setAttribute('d', arc(src.x + N + 2, src.y + N / 2, p.x, p.y));
        C.classList.add('fil');
        const ci = document.elementFromPoint(e.clientX, e.clientY)?.closest('.eq-n');
        C.querySelectorAll('.eq-n.cible').forEach(x => x !== ci && x.classList.remove('cible'));
        if (ci && ci.dataset.n !== g.de && ci.dataset.n !== 'decl') ci.classList.add('cible');
      }
    });
    const fin = async e => {
      const g = geste; geste = null; C.classList.remove('pan'); if (!g) return;
      if (g.type === 'pan') { if (!g.bouge && (sel || selO || pal || lienSel >= 0 || brSel >= 0 || depSel)) { rien(); dessiner(); } return; }
      if (g.type === 'outil') {
        if (g.bouge) { const t = parO(g.id); await post({ action: 'placer_outil', id: g.id, x: t.x, y: t.y }); return dessinerCanevas(true); }
        rien(); selO = g.id; return dessiner();
      }
      if (g.type === 'branche') {
        L.querySelector('#eq-tmp')?.setAttribute('d', '');
        if (!g.bouge) { rien(); if (g.agent) pal = { pour: g.agent }; else selO = g.outil; return dessiner(); }
        const sous = document.elementFromPoint(e.clientX, e.clientY);
        if (g.agent) {
          const o = sous?.closest('.eq-o')?.dataset.o;
          if (o) return agir({ action: 'brancher', outil: o, agent: g.agent });
          if (C.contains(sous) && !sous.closest('.eq-n,button,.eq-panneau')) { const p = monde(e.clientX, e.clientY); rien(); pal = { pour: g.agent, pos: { x: p.x - O / 2, y: p.y } }; return dessiner(); }
          return;
        }
        const n = sous?.closest('.eq-n')?.dataset.n;
        if (n && n !== 'decl') return agir({ action: 'brancher', outil: g.outil, agent: n });
        return;
      }
      if (g.type === 'noeud') {
        if (g.bouge) {
          if (g.id === 'decl') localStorage.setItem('eq-decl', JSON.stringify(D));
          else { const a = parId(g.id); await post({ action: 'placer', id: g.id, x: a.x, y: a.y }); }
          return dessinerCanevas(true);
        }
        if (g.id === 'decl') { if (L.querySelector('#eq-bas').hidden) L.querySelector('[data-a="chat"]').click(); return L.querySelector('#eq-texte').focus(); }
        const avant = sel; rien(); sel = avant === g.id ? '' : g.id; return dessiner();
      }
      if (g.type === 'lien') {
        L.querySelector('#eq-tmp')?.setAttribute('d', '');
        C.classList.remove('fil'); C.querySelectorAll('.eq-n.cible').forEach(x => x.classList.remove('cible'));
        if (!g.bouge) return;
        const cible = document.elementFromPoint(e.clientX, e.clientY)?.closest('.eq-n');
        const vers = cible?.dataset.n;
        if (vers && vers !== 'decl' && vers !== g.de) { if (g.de === 'decl') return agir({ action: 'relier_depart', id: vers }); return agir({ action: 'lier', de: g.de, a: vers }).then(majFils); }
        if (!cible && C.contains(document.elementFromPoint(e.clientX, e.clientY))) { const p = monde(e.clientX, e.clientY); return nouvelleIA(g.de, { x: p.x + 8, y: p.y - N / 2 }); }
      }
    };
    C.addEventListener('pointerup', fin); C.addEventListener('pointercancel', fin);
    new ResizeObserver(() => { if (V && L.querySelector('#eq-c')) appliquer(); }).observe(C);
  }

  window.equipeDessiner = async l => {
    L = l;
    if (!document.getElementById('eq-css')) document.head.insertAdjacentHTML('beforeend', STYLE);
    if (!L.querySelector('.eq')) {
      const mode = localStorage.getItem('eq-mode') || 'questions', tours = localStorage.getItem('eq-tours') || '1';
      L.innerHTML = `<div class="eq">
        <header class="eq-top"><div class="eq-titre"><span class="eq-logo">${IC.equipe}</span><b>Équipe d'IA</b><span class="eq-tag">sur ce PC</span></div>
          <nav class="eq-onglets"><button class="${vue === 'editeur' ? 'on' : ''}" data-vue="editeur">Éditeur</button><button class="${vue === 'ia' ? 'on' : ''}" data-vue="ia">IA installées<i id="eq-nb" hidden></i></button><button class="${vue === 'groupes' ? 'on' : ''}" data-vue="groupes">Équipes</button><button class="${vue === 'cerveau' ? 'on' : ''}" data-vue="cerveau">Cerveau</button><button class="${vue === 'suivi' ? 'on' : ''}" data-vue="suivi">Suivi et réglages</button><button class="${vue === 'jeu' ? 'on' : ''}" data-vue="jeu">Mode jeu</button></nav>
          <div class="eq-droite"><button class="eq-pil" id="eq-pil" data-a="pil" hidden title="Voir les téléchargements"></button><button class="eq-amb" id="eq-amb" data-a="ameliore" title="Demande à Claude de modifier cette page"><svg viewBox="0 0 24 24"><path d="m5 19 9-9M14 4l1.2 2.8L18 8l-2.8 1.2L14 12l-1.2-2.8L10 8l2.8-1.2zM19 13l.7 1.3L21 15l-1.3.7L19 17l-.7-1.3L17 15l1.3-.7z"/></svg><span>Améliore cette page</span></button><button class="eq-net" id="eq-net" data-a="internet" title="Couper ou rendre Internet à toute l'équipe"></button><button class="eq-moteur" id="eq-moteur" data-a="moteur" title="Voir les IA installées"></button></div></header>
        <div class="eq-vue" data-vue-c="editeur"${vue === 'editeur' ? '' : ' hidden'}>
          <div class="eq-c" id="eq-c">
            <div class="eq-monde" id="eq-monde"><svg class="eq-svg" id="eq-svg"></svg><div id="eq-noeuds"></div><div id="eq-extra"></div></div>
            <div class="eq-conseil" id="eq-conseil"></div>
            <button class="eq-ajout" data-a="palette" title="Ajouter une IA ou un outil">+</button>
            <div class="eq-hl" id="eq-hl" hidden>Hors ligne : tout reste sur ce PC</div>
            <div class="eq-outils-g"><button data-a="ajuster" title="Tout voir">${IC.ajuster}</button><button data-a="zplus" title="Zoomer">${IC.plus}</button><button data-a="zmoins" title="Dézoomer">${IC.moins}</button><button data-a="ranger" title="Ranger les IA en colonnes">${IC.ranger}</button><span id="eq-zoom"></span></div>
            <div class="eq-centre"><button class="eq-go" data-a="lancer">${IC.fiole} Lancer la mission</button><button data-a="chat">${IC.bulle}<span>${chatCache ? ' Afficher le chat' : ' Masquer le chat'}</span></button><button class="eq-arr" data-a="arreter" hidden title="Arrêter la mission">${IC.stop} Arrêter</button></div>
            <aside class="eq-panneau" id="eq-panneau" hidden></aside>
          </div>
          <div class="eq-bas" id="eq-bas"${chatCache ? ' hidden' : ''}>
            <section class="eq-chat"><div class="eq-b-tete"><b>Chat</b><span class="eq-badge" id="eq-badge"></span></div>
              <div class="eq-fil" id="eq-fil"></div>
              <div class="eq-saisie"><textarea id="eq-texte" rows="1"></textarea><button class="eq-envoi" data-a="envoyer" title="Envoyer (Entrée)">${IC.envoi}</button></div>
              <div class="eq-reg"><label>Si c'est vague <select id="eq-mode"><option value="questions"${mode === 'questions' ? ' selected' : ''}>elles me posent des questions</option><option value="seules"${mode === 'seules' ? ' selected' : ''}>elles décident seules</option></select></label>
                <label>Chaque IA parle <select id="eq-tours">${[1, 2, 3, 4, 5].map(n => `<option value="${n}"${String(n) === tours ? ' selected' : ''}>${n} fois</option>`).join('')}</select></label></div></section>
            <section><div class="eq-b-tete"><b>Journal</b><small>étapes de la mission</small></div><div class="eq-log-c"><div class="eq-etapes" id="eq-etapes"></div><div class="eq-detail" id="eq-detail"></div></div></section>
          </div>
        </div>
        <div class="eq-vue" data-vue-c="groupes"${vue === 'groupes' ? '' : ' hidden'}><div class="eq-ias"><div id="eq-gr-c" style="display:contents"></div></div></div>
        <div class="eq-vue" data-vue-c="cerveau"${vue === 'cerveau' ? '' : ' hidden'}><div class="eq-ias"><div id="eq-ce-c" style="display:contents"></div></div></div>
        <div class="eq-vue" data-vue-c="suivi"${vue === 'suivi' ? '' : ' hidden'}><div class="eq-ias" id="eq-su-c"></div></div>
        <div class="eq-vue" data-vue-c="jeu"${vue === 'jeu' ? '' : ' hidden'}><div class="eq-ias" id="eq-jeu-c"></div></div>
        <div class="eq-vue" data-vue-c="ia"${vue === 'ia' ? '' : ' hidden'}><div class="eq-ias" id="eq-ias"><div id="eq-ias-c" style="display:contents"></div>
          <div class="eq-hf"><h3>Télécharger une IA depuis Hugging Face</h3><p>Des milliers d'IA gratuites. Cherche un nom (ex. mistral, qwen, gemma, llama…) ou colle le lien d'une page Hugging Face.</p>
            <div class="eq-autre"><input id="eq-hf-q" placeholder="ex. mistral français, ou https://huggingface.co/auteur/modele"><button class="eq-btn fort" data-a="hf-chercher">Chercher</button></div>
            <div id="eq-dl-hf"></div><div id="eq-hf-r"></div>
            <div class="eq-autre" style="margin-top:8px">Ou une IA d'ollama.com/library : <input id="eq-autre" placeholder="ex. llama3.1:8b"><button class="eq-btn" data-a="autre">Installer</button></div></div></div></div>
        <div class="eq-am" id="eq-am" hidden><div><h3><span><svg viewBox="0 0 24 24"><path d="m5 19 9-9M14 4l1.2 2.8L18 8l-2.8 1.2L14 12l-1.2-2.8L10 8l2.8-1.2z"/></svg></span>Améliore cette page</h3>
          <p>Dis ce que tu veux changer sur cette page (couleurs, boutons, disposition, nouvelle fonction…). Claude modifie la page tout seul, puis tu peux voir le résultat ou annuler.</p>
          <textarea id="eq-am-t" placeholder="ex. mets les IA en bleu, agrandis le chat, ajoute un bouton pour tout effacer…"></textarea><div id="eq-am-c"></div></div></div>
      </div>`;
      brancher();
      if (V) appliquer();
    }
    await boucle();
  };
})();
