<div align="center">

<img src="assistant-1024.png" width="110" alt="Logo Assistant IA">

# Assistant IA

**Le tableau de bord de tes projets avec Claude Code et des IA locales, sur Windows.**

[Essayer l'aperçu](https://scalariapp-byte.github.io/demo/) · [Télécharger](https://github.com/scalariapp-byte/assistant-ia/releases/latest) · [Installer](#installation) · [Fonctions](#fonctions)

</div>

![Aperçu d'Assistant IA](docs/apercu.png)

## Ce que ça fait

Assistant IA réunit au même endroit tes projets, leur journal (réalisations et soucis réglés), tes conversations avec Claude Code et une équipe d'IA qui tourne sur ton PC. Tout reste sur ton ordinateur : l'appli est un petit serveur local (`127.0.0.1`) ouvert dans une fenêtre Chrome.

## Fonctions

| | |
|---|---|
| **Projets et journal** | Chaque projet a son objectif, ses branches, ses réalisations, ses soucis réglés et une carte visuelle. |
| **En direct** | Suis Claude Code pendant qu'il travaille : demandes, fichiers modifiés, tokens consommés. |
| **Équipe d'IA** | Des IA locales (Ollama) à qui tu donnes chacune un rôle. Un interrupteur les coupe toutes, et seul le mot de passe du PC peut les rallumer. |
| **GitHub** | Connexion en un clic (code à copier), envoi d'un projet sur GitHub, liens vers les fichiers de chaque étape. |
| **Skills et connecteurs** | Installe et range les skills et serveurs MCP de Claude Code. |
| **Téléphone Android** | Installe et gère des APK sur un téléphone branché en USB. |
| **Tokens** | Consommation du jour et de la semaine, avec conseils pour en dépenser moins. |

## Installation

Windows 10 ou 11, avec **winget** (déjà présent sur Windows 11).

**Le plus simple** : télécharge **[Assistant-IA.zip](https://github.com/scalariapp-byte/assistant-ia/releases/latest/download/Assistant-IA.zip)**, décompresse-le où tu veux, puis double-clique sur **Installer Assistant IA.cmd**.

Ou avec Git :

```powershell
git clone https://github.com/scalariapp-byte/assistant-ia.git
cd assistant-ia
powershell -ExecutionPolicy Bypass -File installer.ps1
```

L'installateur ajoute ce qui manque, puis crée le raccourci **Assistant IA** sur le Bureau :

| Logiciel | Pourquoi |
|---|---|
| Python 3.12 + modules (`requirements.txt`) | Le moteur de l'appli |
| Google Chrome | La fenêtre de l'appli |
| Claude Code | Le travail sur tes projets |
| Git et GitHub CLI | L'envoi des projets sur GitHub |
| Node.js | Certains outils de Claude Code |

Avec `-Tout`, il ajoute aussi **Ollama** (IA locales), les **outils Android** (adb) et **Blender** (3D).

Ensuite, ouvre un terminal et tape `claude` une fois pour connecter ton compte Claude, puis connecte GitHub avec le bouton en haut de l'appli.

## Tes données

Le journal, les projets et les conversations sont rangés dans `journal/`, sur ton PC uniquement. Ce dossier n'est jamais envoyé sur GitHub (voir `.gitignore`).

Option : pour partager le journal entre deux PC via un serveur SSH (un Raspberry Pi par exemple), règle la variable d'environnement `ASSISTANT_PI` (`utilisateur@adresse`).

## Licence

MIT : tu peux utiliser, modifier et partager le code librement (voir [LICENSE](LICENSE)).

## Auteur

Fait par **MyBlackWhite** · [tous mes projets](https://scalariapp-byte.github.io/)
