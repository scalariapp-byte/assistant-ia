"""IA de Hugging Face en plusieurs morceaux (fichiers GGUF « -00001-of-0000N ») : Ollama ne sait pas les télécharger.
On lit l'en-tête de chaque morceau, on écrit UN seul fichier GGUF en recollant les données au fil du téléchargement
(sans garder les morceaux sur le disque), puis on l'installe avec « ollama create »."""
import os
import re
import struct
import subprocess
import tempfile
import urllib.request

import outils_ia

ALIGN_CLE = b"general.alignment"


def _url(repo, chemin):
    return f"https://huggingface.co/{repo}/resolve/main/{urllib.request.quote(chemin)}"


def _lire_plage(url, debut, fin):
    req = urllib.request.Request(url, headers={"User-Agent": outils_ia.UA, "Range": f"bytes={debut}-{fin}"})
    with urllib.request.urlopen(req, timeout=60, context=outils_ia.CTX) as r:
        return r.read()


class _Court(Exception):
    pass


class _Lecteur:
    def __init__(self, b):
        self.b, self.p = b, 0

    def prendre(self, n):
        if self.p + n > len(self.b):
            raise _Court
        v = self.b[self.p:self.p + n]
        self.p += n
        return v

    def u32(self):
        return struct.unpack("<I", self.prendre(4))[0]

    def u64(self):
        return struct.unpack("<Q", self.prendre(8))[0]

    def chaine(self):
        return self.prendre(self.u64())

    def valeur(self, t):
        tailles = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}
        if t in tailles:
            return self.prendre(tailles[t])
        if t == 8:
            return self.chaine()
        if t == 9:
            st, n = self.u32(), self.u64()
            if st in tailles:
                return self.prendre(tailles[st] * n)
            for _ in range(n):
                self.valeur(st)
            return None
        raise ValueError(f"type GGUF inconnu {t}")


def _entete(b):
    """Découpe l'en-tête d'un GGUF : clés (octets bruts), infos des tenseurs, début des données."""
    r = _Lecteur(b)
    if r.prendre(4) != b"GGUF":
        raise ValueError("ce n'est pas un fichier GGUF")
    version = r.u32()
    if version < 2:
        raise ValueError("GGUF trop ancien")
    n_t, n_kv = r.u64(), r.u64()
    cles, align = [], 32
    for _ in range(n_kv):
        d = r.p
        cle = r.chaine()
        t = r.u32()
        v = r.valeur(t)
        cles.append((cle, b[d:r.p]))
        if cle == ALIGN_CLE and t == 4:
            align = struct.unpack("<I", v)[0]
    tenseurs = []
    for _ in range(n_t):
        d = r.p
        r.chaine()
        nd = r.u32()
        r.prendre(8 * nd + 4)
        avant = b[d:r.p]
        off = r.u64()
        tenseurs.append((avant, off))
    fin = r.p
    return {"version": version, "cles": cles, "tenseurs": tenseurs, "align": align,
            "donnees": (fin + align - 1) // align * align}


def _entete_distant(url):
    n = 4 << 20
    while True:
        b = _lire_plage(url, 0, n - 1)
        try:
            return _entete(b)
        except _Court:
            if len(b) < n:
                raise ValueError("fichier GGUF incomplet")
            n *= 4
            if n > 512 << 20:
                raise ValueError("en-tête GGUF trop grand")


def assembler(repo, morceaux, sortie, progres, arret):
    """morceaux : [(chemin, taille)] dans l'ordre. progres(fait, total, etape). arret() -> True pour annuler."""
    entetes = []
    for i, (chemin, _) in enumerate(morceaux):
        progres(0, 0, f"lecture du morceau {i + 1}/{len(morceaux)}…")
        entetes.append(_entete_distant(_url(repo, chemin)))
    e0, align = entetes[0], entetes[0]["align"]
    cles = [brut for cle, brut in e0["cles"] if not cle.startswith(b"split.")]
    # place de chaque morceau dans le fichier final (données de chaque morceau mises bout à bout, alignées)
    bases, base = [], 0
    for (chemin, taille), e in zip(morceaux, entetes):
        bases.append(base)
        long = taille - e["donnees"]
        base += (long + align - 1) // align * align
    infos = [avant + struct.pack("<Q", bases[i] + off) for i, e in enumerate(entetes) for avant, off in e["tenseurs"]]
    tete = b"GGUF" + struct.pack("<IQQ", e0["version"], len(infos), len(cles)) + b"".join(cles) + b"".join(infos)
    tete += b"\0" * ((-len(tete)) % align)
    total, fait = base, 0
    with open(sortie, "wb") as f:
        f.write(tete)
        for i, ((chemin, taille), e) in enumerate(zip(morceaux, entetes)):
            etape = f"morceau {i + 1}/{len(morceaux)}"
            req = urllib.request.Request(_url(repo, chemin), headers={"User-Agent": outils_ia.UA, "Range": f"bytes={e['donnees']}-"})
            ecrit = 0
            with urllib.request.urlopen(req, timeout=60, context=outils_ia.CTX) as r:
                while True:
                    if arret():
                        raise InterruptedError
                    bloc = r.read(8 << 20)
                    if not bloc:
                        break
                    f.write(bloc)
                    ecrit += len(bloc)
                    fait += len(bloc)
                    progres(fait, total, etape)
            if ecrit != taille - e["donnees"]:
                raise ValueError(f"morceau {i + 1} incomplet")
            pad = (-ecrit) % align
            f.write(b"\0" * pad)
            fait += pad


def installer(ollama, nom, fichier, sansfen=0):
    dossier = os.path.dirname(fichier)
    mf = os.path.join(dossier, "Modelfile")
    with open(mf, "w", encoding="utf-8") as f:
        f.write(f'FROM "{fichier}"\n')
    r = subprocess.run([ollama, "create", nom, "-f", mf], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", creationflags=sansfen, cwd=dossier)
    if r.returncode:
        raise ValueError("ollama create : " + (r.stderr or r.stdout).strip()[-200:])


def dossier_temp():
    d = os.path.join(tempfile.gettempdir(), "assistant-ia-gguf")
    os.makedirs(d, exist_ok=True)
    return d


def nom_local(repo, quant):
    base = re.sub(r"(?i)[-_.]?gguf$", "", repo.split("/")[1]).lower()
    base = re.sub(r"[^a-z0-9._-]+", "-", base).strip("-.")
    return f"{base}:{quant.lower()}"
