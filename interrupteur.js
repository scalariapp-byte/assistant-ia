// Interrupteur des IA (interrupteur.py) : bouton en haut, à côté de GitHub / Téléphone.
// Éteindre = un clic. Rallumer = fenêtre de sécurité de Windows (code PIN ou mot de passe du PC).
(() => {
  const STYLE = 'pointer-events:auto;position:relative;z-index:2;display:inline-flex;align-items:center;gap:6px;margin-left:8px;padding:4px 10px;border-radius:20px;font:inherit;font-size:12px;font-weight:500;cursor:pointer;vertical-align:middle;color:inherit';
  const ICONE = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M12 3v9"/><path d="M6.3 7.3a8 8 0 1 0 11.4 0"/></svg>';
  let eteintes = null, occupe = false, minuteur = 0;

  const appeler = (corps) => fetch('/api/interrupteur', corps ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corps) } : {})
    .then(r => r.json()).catch(() => ({ erreur: 'serveur injoignable' }));

  function dessiner(b, texte) {
    const off = eteintes === true;
    b.style.cssText = STYLE + (off
      ? ';border:1px solid #ff453a;background:rgba(255,69,58,.22);color:#ff6961'
      : ';border:1px solid rgba(255,255,255,.15);background:rgba(255,255,255,.07)');
    b.innerHTML = ICONE + (texte || (off ? 'IA éteintes' : 'IA allumées'))
      + `<i style="width:7px;height:7px;border-radius:50%;background:${off ? '#ff453a' : '#30d158'}"></i>`;
    b.title = off ? 'Les IA sont éteintes. Clic pour les rallumer (Windows te demandera ton code PIN ou ton mot de passe).'
                  : 'Clic pour éteindre tout de suite toutes les IA de l\'Assistant IA.';
    document.body.classList.toggle('ia-eteintes', off);
  }

  async function maj() {
    clearTimeout(minuteur);
    const ancre = document.getElementById('jo-tel-w') || document.getElementById('jo-github');
    if (!ancre) { minuteur = setTimeout(maj, 1000); return; }
    let b = document.getElementById('jo-ia');
    if (!b) {
      ancre.insertAdjacentHTML('afterend', '<button id="jo-ia"></button>');
      b = document.getElementById('jo-ia');
      b.onclick = clic;
    }
    if (!occupe) {
      const e = await appeler();
      if (typeof e.eteintes === 'boolean') eteintes = e.eteintes;
      dessiner(b);
    }
    if (!document.hidden) minuteur = setTimeout(maj, 10000);
  }

  async function clic(ev) {
    ev.stopPropagation();
    if (occupe) return;
    const b = document.getElementById('jo-ia');
    occupe = true;
    try {
      if (!eteintes) {
        dessiner(b, 'Arrêt des IA…');
        const r = await appeler({ action: 'eteindre' });
        if (r.erreur) alert('Erreur : ' + r.erreur); else eteintes = true;
      } else {
        dessiner(b, 'Regarde la fenêtre de Windows…');
        const r = await appeler({ action: 'rallumer' });
        if (r.erreur) alert(r.erreur); else eteintes = r.eteintes;
      }
    } finally {
      occupe = false;
      dessiner(b);
    }
  }

  document.addEventListener('visibilitychange', () => { if (!document.hidden) maj(); });
  setTimeout(maj, 1300);
})();
