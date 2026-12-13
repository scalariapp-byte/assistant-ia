"""Petites mesures et réglages Windows, sans rien installer : mémoire, processeur, programmes ouverts, priorités."""
import ctypes
import os
from ctypes import wintypes as w

_k, _u = ctypes.windll.kernel32, ctypes.windll.user32
NORMALE, BASSE, REPOS = 0x20, 0x4000, 0x40
_LIRE, _REGLER, _QUOTA = 0x1000, 0x0200, 0x0100


class _Memoire(ctypes.Structure):
    _fields_ = [("l", w.DWORD), ("charge", w.DWORD)] + [(n, ctypes.c_ulonglong) for n in ("total", "libre", "ptotal", "plibre", "v", "w", "x")]


class _Proc(ctypes.Structure):
    _fields_ = [("taille", w.DWORD), ("u", w.DWORD), ("pid", w.DWORD), ("heap", ctypes.c_size_t), ("mod", w.DWORD),
                ("fils", w.DWORD), ("parent", w.DWORD), ("prio", w.LONG), ("drap", w.DWORD), ("nom", w.WCHAR * 260)]


class _Usage(ctypes.Structure):
    _fields_ = [("cb", w.DWORD), ("fautes", w.DWORD)] + [(n, ctypes.c_size_t) for n in ("maxi", "ram", "a", "b", "c", "d", "e", "f")]


class _Energie(ctypes.Structure):
    _fields_ = [("version", w.ULONG), ("controle", w.ULONG), ("etat", w.ULONG)]


class _Ecran(ctypes.Structure):
    _fields_ = [("cb", w.DWORD), ("tout", w.RECT), ("travail", w.RECT), ("drap", w.DWORD)]


for _f, _r, _a in ((_k.OpenProcess, w.HANDLE, [w.DWORD, w.BOOL, w.DWORD]), (_k.CloseHandle, w.BOOL, [w.HANDLE]),
                   (_k.CreateToolhelp32Snapshot, w.HANDLE, [w.DWORD, w.DWORD]),
                   (_k.Process32FirstW, w.BOOL, [w.HANDLE, ctypes.POINTER(_Proc)]), (_k.Process32NextW, w.BOOL, [w.HANDLE, ctypes.POINTER(_Proc)]),
                   (_k.QueryFullProcessImageNameW, w.BOOL, [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]),
                   (_k.GetProcessTimes, w.BOOL, [w.HANDLE] + [ctypes.POINTER(w.FILETIME)] * 4),
                   (_k.GetPriorityClass, w.DWORD, [w.HANDLE]), (_k.SetPriorityClass, w.BOOL, [w.HANDLE, w.DWORD]),
                   (_k.GetProcessInformation, w.BOOL, [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]),
                   (_k.SetProcessInformation, w.BOOL, [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]),
                   (_k.K32GetProcessMemoryInfo, w.BOOL, [w.HANDLE, ctypes.POINTER(_Usage), w.DWORD]),
                   (_k.K32EmptyWorkingSet, w.BOOL, [w.HANDLE]),
                   (_u.GetForegroundWindow, w.HWND, []), (_u.GetWindowThreadProcessId, w.DWORD, [w.HWND, ctypes.POINTER(w.DWORD)]),
                   (_u.MonitorFromWindow, w.HANDLE, [w.HWND, w.DWORD]), (_u.GetMonitorInfoW, w.BOOL, [w.HANDLE, ctypes.POINTER(_Ecran)]),
                   (_u.GetWindowRect, w.BOOL, [w.HWND, ctypes.POINTER(w.RECT)]), (_u.GetClassNameW, ctypes.c_int, [w.HWND, w.LPWSTR, ctypes.c_int]),
                   (_u.GetWindowLongW, w.LONG, [w.HWND, ctypes.c_int])):
    _f.restype, _f.argtypes = _r, _a


def memoire():
    """Go de mémoire : (libre, total)."""
    m = _Memoire()
    m.l = ctypes.sizeof(m)
    _k.GlobalMemoryStatusEx(ctypes.byref(m))
    return round(m.libre / 2**30, 1), round(m.total / 2**30, 1)


_cpu = [0, 0, 0.0]


def processeur():
    """Occupation du processeur en %, depuis le dernier appel."""
    a, b, c = w.FILETIME(), w.FILETIME(), w.FILETIME()
    _k.GetSystemTimes(ctypes.byref(a), ctypes.byref(b), ctypes.byref(c))
    n = [(x.dwHighDateTime << 32) + x.dwLowDateTime for x in (a, b, c)]
    repos, total = n[0], n[1] + n[2]
    if total - _cpu[1] > 2_000_000:                # au moins 0,2 s de temps processeur entre deux mesures
        _cpu[2] = max(0.0, min(100.0, 100 * (1 - (repos - _cpu[0]) / (total - _cpu[1]))))
        _cpu[0], _cpu[1] = repos, total
    return round(_cpu[2])


def processus():
    """Tous les programmes : [(pid, parent, nom)]."""
    s = _k.CreateToolhelp32Snapshot(2, 0)
    p, l = _Proc(), []
    p.taille = ctypes.sizeof(p)
    ok = _k.Process32FirstW(s, ctypes.byref(p))
    while ok:
        l.append((p.pid, p.parent, p.nom))
        ok = _k.Process32NextW(s, ctypes.byref(p))
    _k.CloseHandle(s)
    return l


class _Ouvrir:
    def __init__(self, pid, droits):
        self.h = _k.OpenProcess(droits, False, pid)

    def __enter__(self):
        return self.h

    def __exit__(self, *_):
        if self.h:
            _k.CloseHandle(self.h)


def infos(pid):
    """Chemin, heure de naissance et mémoire (Mo) d'un programme. None s'il est protégé ou fermé."""
    with _Ouvrir(pid, _LIRE) as h:
        if not h:
            return None
        t, n = ctypes.create_unicode_buffer(1024), w.DWORD(1024)
        if not _k.QueryFullProcessImageNameW(h, 0, t, ctypes.byref(n)):
            return None
        f = [w.FILETIME() for _ in range(4)]
        _k.GetProcessTimes(h, *[ctypes.byref(x) for x in f])
        if (f[1].dwHighDateTime << 32) + f[1].dwLowDateTime:      # déjà terminé
            return None
        m = _Usage()
        m.cb = ctypes.sizeof(m)
        _k.K32GetProcessMemoryInfo(h, ctypes.byref(m), m.cb)
        return {"chemin": t.value, "ne": (f[0].dwHighDateTime << 32) + f[0].dwLowDateTime, "mo": round(m.ram / 2**20)}


def lire_priorite(pid):
    with _Ouvrir(pid, _LIRE) as h:
        if not h:
            return None
        e = _Energie(1, 0, 0)
        if not _k.GetProcessInformation(h, 4, ctypes.byref(e), ctypes.sizeof(e)):
            e = _Energie(1, 0, 0)
        return [_k.GetPriorityClass(h), e.controle, e.etat]


def mettre_priorite(pid, classe, controle=0, etat=0):
    with _Ouvrir(pid, _LIRE | _REGLER) as h:
        if not h:
            return False
        ok = bool(_k.SetPriorityClass(h, classe))
        e = _Energie(1, controle, etat)
        _k.SetProcessInformation(h, 4, ctypes.byref(e), ctypes.sizeof(e))
        return ok


def rendre_memoire(pid):
    """Le programme rend la mémoire dont il ne se sert pas (il la reprend tout seul s'il en a besoin)."""
    with _Ouvrir(pid, _LIRE | _QUOTA) as h:
        return bool(h and _k.K32EmptyWorkingSet(h))


def premier_plan():
    """Le programme que tu utilises : (pid, plein écran ?)."""
    f = _u.GetForegroundWindow()
    if not f:
        return 0, False
    p = w.DWORD()
    _u.GetWindowThreadProcessId(f, ctypes.byref(p))
    c = ctypes.create_unicode_buffer(64)
    _u.GetClassNameW(f, c, 64)
    if c.value in ("Progman", "WorkerW", "Shell_TrayWnd"):        # le bureau
        return p.value, False
    if _u.GetWindowLongW(f, -16) & 0xC00000 == 0xC00000:          # barre de titre : fenêtre normale, même agrandie
        return p.value, False
    r, e = w.RECT(), _Ecran()
    e.cb = ctypes.sizeof(e)
    _u.GetWindowRect(f, ctypes.byref(r))
    _u.GetMonitorInfoW(_u.MonitorFromWindow(f, 2), ctypes.byref(e))
    t = e.tout
    return p.value, r.left <= t.left and r.top <= t.top and r.right >= t.right and r.bottom >= t.bottom
