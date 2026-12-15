"""Les mesures de pc.py pour Linux et Android (Termux), lues dans /proc : mêmes fonctions, sans Windows.

lancer.py le met à la place de pc.py quand l'appli ne tourne pas sous Windows.
Ce qui n'existe pas hors de Windows (priorités « économie », fenêtre au premier plan) répond sans rien faire.
"""
import os

NORMALE, BASSE, REPOS = 0, 10, 19          # valeurs « nice » équivalentes
_cpu = [0, 0, 0.0]


def memoire():
    """Go de mémoire : (libre, total)."""
    v = {}
    try:
        with open("/proc/meminfo") as f:
            for l in f:
                k, _, reste = l.partition(":")
                v[k] = int(reste.split()[0]) * 1024
    except (OSError, ValueError, IndexError):
        return 0.0, 0.0
    libre = v.get("MemAvailable", v.get("MemFree", 0))
    return round(libre / 2**30, 1), round(v.get("MemTotal", 0) / 2**30, 1)


def processeur():
    """Occupation du processeur en %, depuis le dernier appel (0 si Android cache /proc/stat)."""
    try:
        with open("/proc/stat") as f:
            n = [int(x) for x in f.readline().split()[1:]]
    except (OSError, ValueError):
        return 0
    repos, total = n[3] + (n[4] if len(n) > 4 else 0), sum(n)
    if total - _cpu[1] > 20:
        _cpu[2] = max(0.0, min(100.0, 100 * (1 - (repos - _cpu[0]) / (total - _cpu[1]))))
        _cpu[0], _cpu[1] = repos, total
    return round(_cpu[2])


def processus():
    """Programmes visibles : [(pid, parent, nom)] (sur Android, seulement ceux de Termux)."""
    l = []
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:
                with open(f"/proc/{p}/stat") as f:
                    s = f.read()
                nom = s[s.index("(") + 1:s.rindex(")")]
                l.append((int(p), int(s[s.rindex(")") + 2:].split()[1]), nom))
            except (OSError, ValueError):
                pass
    return l


def infos(pid):
    """Chemin, heure de naissance et mémoire (Mo) d'un programme. None s'il est protégé ou fermé."""
    try:
        chemin = os.readlink(f"/proc/{pid}/exe")
        with open(f"/proc/{pid}/stat") as f:
            ne = int(f.read().rsplit(")", 1)[1].split()[19])
        with open(f"/proc/{pid}/statm") as f:
            mo = round(int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 2**20)
        return {"chemin": chemin, "ne": ne, "mo": mo}
    except (OSError, ValueError, IndexError):
        return None


def lire_priorite(pid):
    try:
        return [os.getpriority(os.PRIO_PROCESS, pid), 0, 0]
    except OSError:
        return None


def mettre_priorite(pid, classe, controle=0, etat=0):
    try:
        os.setpriority(os.PRIO_PROCESS, pid, classe)
        return True
    except OSError:
        return False


def rendre_memoire(pid):
    return False


def premier_plan():
    return 0, False
