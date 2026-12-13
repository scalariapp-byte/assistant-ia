"""Interrupteur des IA de l'Assistant IA (Windows).

Éteindre : un clic, tout de suite. Toutes les IA lancées par l'app s'arrêtent (Claude, Ollama, école 3D),
et plus aucune ne peut démarrer : lancer.py refuse de lancer claude.exe / ollama.exe et d'appeler Ollama.
Rallumer : seulement après la fenêtre de sécurité de Windows (code PIN, mot de passe ou empreinte du PC).
Comme aucune IA ne tourne quand elles sont éteintes, aucune ne peut appuyer sur « Rallumer » à ta place.
L'état est gardé dans un fichier : il reste éteint même après un redémarrage du PC ou de l'app.
"""
import json
import os
import subprocess
import threading

# Surtout pas dans %LOCALAPPDATA% : lancé depuis l'app Claude, Windows y montre une copie privée, et l'état
# « éteint » n'était plus vu quand on rouvrait l'Assistant IA avec le raccourci du bureau.
ETAT = os.environ.get("ASSISTANT_IA_ETAT") or os.path.join(os.path.expanduser("~"), ".assistant-ia", "ia-eteintes")
PROGRAMMES_IA = {"claude", "claude.exe", "ollama", "ollama.exe", "ollama app.exe", "llama-server.exe", "ollama_llama_server.exe"}
SANS_FENETRE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_verif = threading.Lock()

# Fenêtre de sécurité Windows (Windows Hello : PIN, mot de passe ou empreinte), mise devant les autres fenêtres
HELLO = r"""
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | ? { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Wait-Op($op, [Type]$t) { $task = $asTask.MakeGenericMethod($t).Invoke($null, @($op)); $task.Wait(-1) | Out-Null; $task.Result }
$null = [Windows.Security.Credentials.UI.UserConsentVerifier, Windows.Security.Credentials.UI, ContentType = WindowsRuntime]
$U = [Windows.Security.Credentials.UI.UserConsentVerifier]
$dispo = Wait-Op ($U::CheckAvailabilityAsync()) ([Windows.Security.Credentials.UI.UserConsentVerifierAvailability])
if ("$dispo" -ne 'Available') { "INDISPONIBLE:$dispo"; exit }
Wait-Op ($U::RequestVerificationAsync('Rallumer les IA de l''Assistant IA')) ([Windows.Security.Credentials.UI.UserConsentVerificationResult])
"""


def eteintes():
    return os.path.exists(ETAT)


def est_programme_ia(args):
    """Vrai si la commande lance une IA (pour la bloquer quand elles sont éteintes)."""
    if isinstance(args, (list, tuple)):
        prog = str(args[0]) if args else ""
    else:
        s = str(args).strip()
        prog = s if os.path.exists(s) else s[1:].split('"')[0] if s.startswith('"') else s.split(" ")[0]
    return os.path.basename(prog).lower() in PROGRAMMES_IA


def _processus():
    """(pid, parent, nom) de tous les programmes du PC."""
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "Get-CimInstance Win32_Process | % { \"$($_.ProcessId)`t$($_.ParentProcessId)`t$($_.Name)\" }"],
                       capture_output=True, text=True, timeout=30, creationflags=SANS_FENETRE)
    liste = []
    for l in r.stdout.splitlines():
        p = l.split("\t")
        if len(p) == 3 and p[0].isdigit() and p[1].isdigit():
            liste.append((int(p[0]), int(p[1]), p[2].lower()))
    return liste


def _arreter_tout():
    """Arrête Ollama (toutes ses instances) et les Claude lancés par l'app (jamais un Claude ouvert ailleurs)."""
    try:
        procs = _processus()
    except (OSError, subprocess.TimeoutExpired):
        return []
    enfants = {}
    for pid, parent, _ in procs:
        enfants.setdefault(parent, []).append(pid)
    a_moi, pile = set(), [os.getpid()]
    while pile:
        for e in enfants.get(pile.pop(), []):
            if e not in a_moi:
                a_moi.add(e)
                pile.append(e)
    cibles = [(pid, nom) for pid, _, nom in procs
              if nom.startswith("ollama") or nom in PROGRAMMES_IA and pid in a_moi]
    for pid, _ in cibles:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True, creationflags=SANS_FENETRE)
    return sorted({nom for _, nom in cibles})


def eteindre():
    os.makedirs(os.path.dirname(ETAT), exist_ok=True)
    with open(ETAT, "w", encoding="utf-8") as f:
        f.write("Les IA de l'Assistant IA sont éteintes. Pour les rallumer : bouton dans l'app (mot de passe du PC).\n")
    for nom in ("equipe", "entrainement"):          # missions et école 3D : arrêt demandé
        try:
            m = __import__(nom)
            m._stop.set()
        except (ImportError, AttributeError):
            pass
    return {"ok": True, "eteintes": True, "arretes": _arreter_tout()}


def rallumer():
    if not eteintes():
        return {"ok": True, "eteintes": False}
    if not _verif.acquire(blocking=False):
        return {"erreur": "la fenêtre de Windows est déjà ouverte"}
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-STA", "-Command", HELLO], capture_output=True, text=True,
                           timeout=300, creationflags=SANS_FENETRE)
        res = (r.stdout or "").strip().splitlines()[-1:] or [r.stderr.strip()[:200]]
        res = res[0]
    except subprocess.TimeoutExpired:
        return {"erreur": "temps dépassé, les IA restent éteintes"}
    finally:
        _verif.release()
    if res == "Verified":
        try:
            os.remove(ETAT)
        except FileNotFoundError:
            pass
        return {"ok": True, "eteintes": False}
    if res.startswith("INDISPONIBLE"):
        return {"erreur": "Windows Hello n'est pas prêt (" + res.split(":", 1)[1] + ") : configure un code PIN dans Paramètres > Comptes > Options de connexion"}
    return {"erreur": "pas confirmé (" + res + "), les IA restent éteintes"}


def route(methode, corps):
    if methode == "GET":
        return {"eteintes": eteintes()}
    a = (corps or {}).get("action")
    if a == "eteindre":
        return eteindre()
    if a == "rallumer":
        return rallumer()
    return {"erreur": "action inconnue"}


if __name__ == "__main__":
    print(json.dumps({"eteintes": eteintes()}))
