"""Le navigateur des IA : un Chrome à part (son propre profil), où tu te connectes toi-même une fois à Google, tes sites…
Les IA (locales ou Claude) le pilotent par le protocole de débogage de Chrome, en lisant la page en texte :
liste numérotée des liens, boutons et champs, puis cliquer / écrire par numéro. Aucune capture d'écran."""
import json
import os
import subprocess
import time
import urllib.request

import websocket

PORT = 9223
PROFIL = os.path.expandvars(r"%LOCALAPPDATA%\AssistantIA\navigateur-ia")
CHROMES = [os.path.expandvars(p) for p in (r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
                                            r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
                                            r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe")]
_id = [0]


def _onglets():
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=2) as r:
        return [t for t in json.load(r) if t.get("type") == "page" and not t.get("url", "").startswith("devtools://")]


def ouvert():
    try:
        _onglets()
        return True
    except OSError:
        return False


def ouvrir(url="https://www.google.com"):
    """Ouvre le navigateur des IA (pour te connecter à tes comptes, ou pour qu'une IA travaille)."""
    if ouvert():
        if url:
            aller(url)
        return "Le navigateur des IA est ouvert."
    chrome = next((c for c in CHROMES if os.path.isfile(c)), None)
    if not chrome:
        raise RuntimeError("Google Chrome n'est pas installé")
    os.makedirs(PROFIL, exist_ok=True)
    subprocess.Popen([chrome, f"--user-data-dir={PROFIL}", f"--remote-debugging-port={PORT}", "--remote-debugging-address=127.0.0.1",
                      "--no-first-run", "--no-default-browser-check", url or "about:blank"])
    for _ in range(40):
        time.sleep(0.25)
        if ouvert():
            return "Le navigateur des IA est ouvert."
    raise RuntimeError("le navigateur ne répond pas")


def _cdp(methode, params=None, attendre_page=False):
    if not ouvert():
        ouvrir("")
    o = _onglets()
    if not o:
        raise RuntimeError("aucun onglet ouvert")
    ws = websocket.create_connection(o[0]["webSocketDebuggerUrl"], timeout=30, suppress_origin=True)
    try:
        _id[0] += 1
        ws.send(json.dumps({"id": _id[0], "method": methode, "params": params or {}}))
        while True:
            m = json.loads(ws.recv())
            if m.get("id") == _id[0]:
                if "error" in m:
                    raise RuntimeError(m["error"].get("message", "erreur du navigateur"))
                return m.get("result", {})
    finally:
        ws.close()


def _js(code):
    r = _cdp("Runtime.evaluate", {"expression": code, "returnByValue": True, "awaitPromise": True})
    if r.get("exceptionDetails"):
        raise RuntimeError(r["exceptionDetails"].get("exception", {}).get("description", "erreur JavaScript")[:300])
    return r.get("result", {}).get("value")


def _charge(maxi=15):
    for _ in range(int(maxi * 4)):
        time.sleep(0.25)
        try:
            if _js("document.readyState") == "complete":
                break
        except (RuntimeError, OSError, websocket.WebSocketException):
            continue
    time.sleep(0.8)                                  # pages qui se construisent après le chargement (Gmail…)


LIRE = r"""(() => {
  const vis = e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 2 && r.height > 2 && s.visibility !== 'hidden' && s.display !== 'none' && r.bottom > -50 && r.top < innerHeight + 2000; };
  document.querySelectorAll('[data-ia-n]').forEach(e => e.removeAttribute('data-ia-n'));
  const sel = 'a[href],button,input:not([type=hidden]),textarea,select,[role=button],[role=link],[role=checkbox],[role=tab],[role=menuitem],[role=option],[contenteditable=true],[onclick]';
  const els = [...document.querySelectorAll(sel)].filter(vis).slice(0, 160), out = [];
  els.forEach((e, i) => {
    e.setAttribute('data-ia-n', i + 1);
    const t = e.tagName.toLowerCase(), role = e.getAttribute('role');
    let sorte = t === 'a' || role === 'link' ? 'lien' : t === 'select' ? 'liste' : (t === 'input' && /checkbox|radio/.test(e.type)) || role === 'checkbox' ? 'case' :
      t === 'input' || t === 'textarea' || e.isContentEditable ? 'champ' : role === 'tab' ? 'onglet' : 'bouton';
    let nom = (e.getAttribute('aria-label') || e.innerText || e.value || e.placeholder || e.title || e.alt || e.name || '').trim().replace(/\s+/g, ' ').slice(0, 70);
    if (t === 'input' && /password/.test(e.type)) { sorte = 'champ mot de passe'; nom = e.placeholder || 'mot de passe'; }
    let x = `[${i + 1}] ${sorte}` + (nom ? ` « ${nom} »` : '');
    if (sorte === 'champ' && t !== 'input' || (t === 'input' && !/password|checkbox|radio|submit|button/.test(e.type))) x += e.value ? ` contient « ${String(e.value).slice(0, 60)} »` : (e.placeholder ? '' : ' vide');
    if (sorte === 'case') x += (e.checked || e.getAttribute('aria-checked') === 'true') ? ' coché' : ' pas coché';
    if (e.disabled) x += ' (grisé)';
    if (document.activeElement === e) x += ' (curseur ici)';
    out.push(x);
  });
  const opts = new Set([...document.querySelectorAll('option')].map(o => o.text.trim()));
  const texte = (document.body ? document.body.innerText : '').split('\n').filter(l => !opts.has(l.trim())).join('\n').replace(/\n\s*\n(\s*\n)+/g, '\n\n').trim();
  return { titre: document.title, url: location.href, texte: texte.slice(0, 5000) + (texte.length > 5000 ? '\n[…suite : fais défiler]' : ''), elements: out };
})()"""


def lire():
    """Titre, adresse, texte de la page et liste numérotée des liens, boutons et champs."""
    r = _js(LIRE) or {}
    return (f"Page « {r.get('titre', '')} » ({r.get('url', '')})\n\nTexte :\n{r.get('texte', '')}\n\n"
            f"Éléments :\n" + ("\n".join(r.get("elements", [])) or "(aucun)"))


def aller(url):
    url = str(url).strip()
    if not url.startswith(("http://", "https://", "about:")):
        url = "https://" + url
    _cdp("Page.navigate", {"url": url})
    _charge()
    return lire()


def _el(n):
    ok = _js(f"""(() => {{ const e = document.querySelector('[data-ia-n="{int(n)}"]'); if (!e) return false;
      e.scrollIntoView({{block: 'center'}}); return true; }})()""")
    if not ok:
        raise RuntimeError("numéro inconnu sur cette page : relis la page avec « page_lire »")


def cliquer(numero):
    _el(numero)
    avant = _js("location.href")
    _js(f"""(() => {{ const e = document.querySelector('[data-ia-n="{int(numero)}"]'); e.focus();
      for (const t of ['pointerdown','mousedown','pointerup','mouseup']) e.dispatchEvent(new MouseEvent(t, {{bubbles: true}})); e.click(); }})()""")
    time.sleep(0.6)
    if _js("location.href") != avant:
        _charge()
    else:
        time.sleep(0.6)
    return f"Cliqué sur [{numero}].\n\n" + lire()


def ecrire(numero, texte):
    _el(numero)
    sorte = _js(f"""(() => {{ const e = document.querySelector('[data-ia-n="{int(numero)}"]'); e.focus();
      if (e.type === 'password') return 'mdp';
      if (e.isContentEditable) {{ document.execCommand('selectAll'); document.execCommand('delete'); return 'ok'; }}
      if ('value' in e) {{ e.select && e.select(); const p = Object.getPrototypeOf(e), d = Object.getOwnPropertyDescriptor(p, 'value');
        d && d.set ? d.set.call(e, '') : e.value = ''; e.dispatchEvent(new Event('input', {{bubbles: true}})); return 'ok'; }}
      return 'non'; }})()""")
    if sorte == "mdp":
        raise RuntimeError("c'est un champ de mot de passe : c'est à l'utilisateur de se connecter lui-même dans le navigateur des IA")
    if sorte == "non":
        raise RuntimeError(f"[{numero}] n'est pas un champ où écrire")
    if texte:
        _cdp("Input.insertText", {"text": str(texte)})
    _js(f"""document.querySelector('[data-ia-n="{int(numero)}"]')?.dispatchEvent(new Event('change', {{bubbles: true}}))""")
    time.sleep(0.4)
    return f"Écrit « {str(texte)[:60]} » dans [{numero}].\n\n" + lire()


TOUCHES = {"entree": ("Enter", 13), "echap": ("Escape", 27), "tab": ("Tab", 9), "retour": ("Backspace", 8), "effacer": ("Backspace", 8),
           "haut": ("ArrowUp", 38), "bas": ("ArrowDown", 40), "gauche": ("ArrowLeft", 37), "droite": ("ArrowRight", 39), "suppr": ("Delete", 46),
           "espace": (" ", 32)}


def touche(nom):
    n = str(nom).lower().replace("é", "e").strip()
    if n not in TOUCHES:
        raise RuntimeError("touches possibles : " + ", ".join(TOUCHES))
    k, code = TOUCHES[n]
    avant = _js("location.href")
    for t in ("keyDown", "keyUp"):
        p = {"type": t, "key": k, "windowsVirtualKeyCode": code, "nativeVirtualKeyCode": code}
        if n == "entree" and t == "keyDown":
            p["text"] = "\r"
        _cdp("Input.dispatchKeyEvent", p)
    time.sleep(0.8)
    if _js("location.href") != avant:
        _charge()
    return f"Touche {n} appuyée.\n\n" + lire()


def defiler(direction):
    bas = str(direction).lower().startswith("b")
    _js(f"scrollBy(0, {700 if bas else -700})")
    time.sleep(0.5)
    return lire()


def retour():
    _js("history.back()")
    _charge()
    return lire()
