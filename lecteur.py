"""Tester une appli « par le texte » : pas de capture d'écran. L'IA reçoit la liste des boutons, champs et textes
de l'appli (accessibilité de Windows, ou « uiautomator » sur le téléphone) et agit par leur numéro. Rapide, et
marche avec toutes les IA, même celles qui ne voient pas les images."""
import re
import time
import xml.etree.ElementTree as ET

import testeur

GARDES = {"ButtonControl": "bouton", "EditControl": "champ", "CheckBoxControl": "case à cocher", "RadioButtonControl": "choix",
          "ComboBoxControl": "liste déroulante", "ListItemControl": "élément de liste", "MenuItemControl": "menu",
          "TabItemControl": "onglet", "HyperlinkControl": "lien", "TextControl": "texte", "DocumentControl": "zone de texte",
          "SliderControl": "curseur", "SpinnerControl": "compteur", "TreeItemControl": "élément", "DataItemControl": "case",
          "SplitButtonControl": "bouton", "MenuBarControl": None, "TitleBarControl": None, "ScrollBarControl": None}
MAX = 150
_cache = {}                                          # numéro -> contrôle (dans le même programme)


def _pc_liste():
    import uiautomation as auto
    testeur._fenetre()                               # met la fenêtre au premier plan, retient sa poignée
    h = testeur._etat().get("hwnd")
    if not h:
        raise RuntimeError("choisis une fenêtre à tester (pas « ecran ») pour le mode texte")
    racine = auto.ControlFromHandle(h)
    sortie, chemins = [], []

    def parcourir(c, chemin, prof):
        if len(sortie) >= MAX or prof > 25:
            return
        try:
            enfants = c.GetChildren()
        except Exception:
            return
        for i, e in enumerate(enfants):
            try:
                t = e.ControlTypeName
                if t in GARDES and GARDES[t] is None:
                    continue
                if e.IsOffscreen and t != "EditControl":
                    parcourir(e, chemin + [i], prof + 1)
                    continue
                nom = (e.Name or "").strip()
                if t in GARDES and (nom or t in ("EditControl", "ComboBoxControl", "CheckBoxControl", "SliderControl")):
                    sortie.append(e)
                    chemins.append(chemin + [i])
                if t not in ("ButtonControl", "HyperlinkControl", "TextControl"):
                    parcourir(e, chemin + [i], prof + 1)
            except Exception:
                continue
    parcourir(racine, [], 0)
    return racine, sortie, chemins


def _decrire(n, e):
    t = e.ControlTypeName
    nom = (e.Name or "").strip().replace("\n", " ")[:80]
    bits = [f"[{n}] {GARDES.get(t, t.replace('Control', '').lower())}"]
    if nom:
        bits.append(f"« {nom} »")
    try:
        if t in ("EditControl", "ComboBoxControl", "DocumentControl"):
            v = e.GetPattern(10002)
            if v:
                bits.append(f"contient « {v.Value[:80]} »" if v.Value else "vide")
        if t in ("CheckBoxControl", "RadioButtonControl"):
            p = e.GetPattern(10015)
            if p:
                bits.append("coché" if p.ToggleState == 1 else "pas coché")
        if not e.IsEnabled:
            bits.append("(grisé)")
        if e.HasKeyboardFocus:
            bits.append("(curseur ici)")
    except Exception:
        pass
    return " ".join(bits)


def _tel_liste():
    testeur._adb("shell", "uiautomator", "dump", "/sdcard/assistant-ui.xml")
    xml = testeur._adb("exec-out", "cat", "/sdcard/assistant-ui.xml")
    xml = xml[xml.find("<"):]
    sortie = []
    for nd in ET.fromstring(xml).iter("node"):
        a = nd.attrib
        texte, desc = a.get("text", "").strip(), a.get("content-desc", "").strip()
        classe = a.get("class", "").rsplit(".", 1)[-1]
        cliquable = a.get("clickable") == "true" or a.get("checkable") == "true"
        champ = "EditText" in classe
        if not (texte or desc or champ or (cliquable and a.get("resource-id"))):
            continue
        m = re.findall(r"\d+", a.get("bounds", ""))
        if len(m) != 4:
            continue
        x1, y1, x2, y2 = map(int, m)
        if x2 <= x1 or y2 <= y1:
            continue
        sorte = "champ" if champ else "case à cocher" if a.get("checkable") == "true" else "bouton" if cliquable else "texte"
        bits = [sorte]
        if texte or desc:
            bits.append(f"« {(texte or desc)[:80]} »")
        if champ and not texte:
            bits.append("vide")
        if a.get("checkable") == "true":
            bits.append("coché" if a.get("checked") == "true" else "pas coché")
        if a.get("enabled") == "false":
            bits.append("(grisé)")
        if a.get("focused") == "true":
            bits.append("(curseur ici)")
        sortie.append((" ".join(bits), ((x1 + x2) // 2, (y1 + y2) // 2)))
        if len(sortie) >= MAX:
            break
    return sortie


def voir():
    """La liste numérotée de ce qu'il y a dans l'appli."""
    if testeur._telephone():
        l = _tel_liste()
        testeur._garder(elements=[c for _, c in l])
        return "Écran du téléphone :\n" + ("\n".join(f"[{i + 1}] {d}" for i, (d, _) in enumerate(l)) or "(rien de lisible)")
    racine, l, chemins = _pc_liste()
    _cache.clear()
    _cache.update({i + 1: e for i, e in enumerate(l)})
    testeur._garder(elements=chemins)
    return f"Fenêtre « {racine.Name} » :\n" + ("\n".join(_decrire(i + 1, e) for i, e in enumerate(l)) or "(rien de lisible : cette appli ne se décrit pas à Windows)")


def _element(n):
    n = int(n)
    els = testeur._etat().get("elements") or []
    if not 1 <= n <= len(els):
        raise RuntimeError("numéro inconnu : regarde d'abord avec « voir »")
    if testeur._telephone():
        return els[n - 1]
    if n in _cache:
        return _cache[n]
    import uiautomation as auto                       # autre programme (Claude) : on retrouve l'élément par son chemin
    testeur._fenetre()
    c = auto.ControlFromHandle(testeur._etat()["hwnd"])
    for i in els[n - 1]:
        c = c.GetChildren()[i]
    return c


def _apres(msg):
    time.sleep(0.6)
    return msg + "\n\nMaintenant :\n" + voir()


def appuyer(numero):
    e = _element(numero)
    if testeur._telephone():
        testeur._adb("shell", "input", "tap", str(e[0]), str(e[1]))
        return _apres(f"Appuyé sur [{numero}].")
    testeur._fenetre()
    for pid, fait in ((10000, lambda p: p.Invoke()), (10015, lambda p: p.Toggle()), (10010, lambda p: p.Select()),
                      (10005, lambda p: p.Expand() if p.ExpandCollapseState == 0 else p.Collapse())):
        try:
            p = e.GetPattern(pid)
            if p:
                fait(p)
                return _apres(f"Appuyé sur [{numero}].")
        except Exception:
            continue
    e.Click(simulateMove=False)
    return _apres(f"Cliqué sur [{numero}].")


def ecrire(numero, texte):
    e, texte = _element(numero), str(texte)
    if testeur._telephone():
        testeur._adb("shell", "input", "tap", str(e[0]), str(e[1]))
        testeur._adb("shell", "input", "keyevent", "KEYCODE_MOVE_END", *["67"] * 40)
        if texte:
            testeur.taper(texte)
        return _apres(f"Écrit « {texte[:60]} » dans [{numero}].")
    if e.ControlTypeName not in ("EditControl", "ComboBoxControl", "DocumentControl", "SpinnerControl"):
        raise RuntimeError(f"[{numero}] n'est pas un champ où écrire : regarde la liste et choisis un « champ »")
    testeur._fenetre()
    try:
        p = e.GetPattern(10002)
        if p and not p.IsReadOnly:
            p.SetValue(texte)
            return _apres(f"Écrit « {texte[:60]} » dans [{numero}].")
    except Exception:
        pass
    e.SetFocus()
    testeur.U.keybd_event(0x11, 0, 0, 0); testeur.U.keybd_event(0x41, 0, 0, 0)       # Ctrl+A puis on tape
    testeur.U.keybd_event(0x41, 0, 2, 0); testeur.U.keybd_event(0x11, 0, 2, 0)
    testeur.taper(texte)
    return _apres(f"Écrit « {texte[:60]} » dans [{numero}].")


def appuyer_touche(nom):
    return _apres(testeur.touche(nom))


def faire_defiler(direction):
    return _apres(testeur.defiler(direction))
