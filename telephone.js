// Assistant IA sur téléphone : menu en tiroir, et l'Équipe d'IA retirée (ajouté par lancer.py seulement sur Android).
(() => {
  document.body.classList.add('telephone');
  const barre = document.querySelector('#fen-journal .jo-barre'), cote = document.getElementById('jo-cote');
  if (!barre || !cote) return;
  const ouvrir = oui => document.body.classList.toggle('tel-menu-ouvert', oui);
  barre.insertAdjacentHTML('afterbegin', '<button id="tel-menu" aria-label="Menu"><svg viewBox="0 0 24 24"><path d="M4 7h16M4 12h16M4 17h16"/></svg></button>');
  document.body.insertAdjacentHTML('beforeend', '<div id="tel-voile"></div>');
  document.getElementById('tel-menu').onclick = () => ouvrir(!document.body.classList.contains('tel-menu-ouvert'));
  document.getElementById('tel-voile').onclick = () => ouvrir(false);
  // Compte Claude et GitHub : dans la barre, à droite (la bande de titre est masquée). GitHub vient se placer juste après .jo-cpt.
  const cpt = document.querySelector('#fen-journal .titre-fen .jo-cpt');
  if (cpt) {
    barre.appendChild(cpt);
    // Le menu du compte s'ouvre en plein écran : un bouton ✕ pour le refermer (placé juste après lui, hors de son contenu redessiné)
    const menu = document.getElementById('jo-menu-comptes');
    if (menu) {
      menu.insertAdjacentHTML('afterend', '<button id="tel-fermer-menu" aria-label="Fermer">✕</button>');
      document.getElementById('tel-fermer-menu').onclick = () => { menu.hidden = true; };
    }
  }
  cote.addEventListener('click', e => { if (e.target.closest('[data-id],[data-sous],[data-pj]:not([data-pj="plus"])')) ouvrir(false); });

  // Le texte d'accueil ne parle plus de l'équipe d'IA ; on ne revient jamais sur la page « Équipe »
  const retoucher = () => {
    document.querySelectorAll('.ac-hero p').forEach(p => {
      if (p.textContent.includes("équipe d'IA")) p.textContent = p.textContent.replace(", ton équipe d'IA et Claude", ' et Claude');
    });
  };
  new MutationObserver(retoucher).observe(document.getElementById('jo-liste') || document.body, { childList: true, subtree: true });
  retoucher();
})();
