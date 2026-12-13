// Progression des IA en haut de toutes les pages (progres.py), même quand c'est Claude qui les lance.
(() => {
  let minuteur = 0;
  async function maj() {
    clearTimeout(minuteur);
    const p = await fetch('/api/progres').then(r => r.json()).catch(() => ({}));
    const ancre = document.getElementById('jo-ia') || document.getElementById('jo-github');
    let b = document.getElementById('jo-progres');
    if (!p.detail || !ancre) b?.remove();
    else {
      if (!b) {
        b = document.createElement('button'); b.id = 'jo-progres';
        b.onclick = e => { e.stopPropagation(); [...document.querySelectorAll('button')].find(x => /^Équipe d.IA$/.test(x.textContent.trim()))?.click(); };
        b.title = 'Voir l\'équipe d\'IA';
        ancre.after(b);
      }
      const c = p.fini ? '48,209,88' : '124,92,255';
      b.style.cssText = `pointer-events:auto;position:relative;z-index:2;display:inline-flex;align-items:center;gap:7px;margin-left:8px;padding:4px 12px;border-radius:20px;font:inherit;font-size:12px;font-weight:500;cursor:pointer;vertical-align:middle;color:inherit;max-width:360px;border:1px solid rgba(${c},.7);background:linear-gradient(90deg,rgba(${c},.5) ${p.pct}%,rgba(255,255,255,.06) ${p.pct}%)`;
      const t = document.createElement('span'); t.style.cssText = 'white-space:nowrap;overflow:hidden;text-overflow:ellipsis';
      t.textContent = p.detail + (p.qui ? ' · lancé par ' + p.qui : '');
      const n = document.createElement('b'); n.textContent = p.pct + ' %'; n.style.cssText = 'white-space:nowrap;font-variant-numeric:tabular-nums';
      b.replaceChildren(n, t);
    }
    if (!document.hidden) minuteur = setTimeout(maj, p.detail && !p.fini ? 2000 : 5000);
  }
  document.addEventListener('visibilitychange', () => { if (!document.hidden) maj(); });
  setTimeout(maj, 1800);
})();
