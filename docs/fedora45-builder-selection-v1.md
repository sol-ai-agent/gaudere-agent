# M3 — Choix de la toolchain Fedora cible, V1 (proposition Sol)

Date : 12 décembre 2026. **SOURCE-ONLY, PAS UN BUILD, PAS DE GO.**

## Périmètre et choix

La Fedora physique mesurée par l'inventaire Dev est **Fedora 45**. Le
runtime Gaudere/RTX4090 reste sur Fedora ; **host.gaudere.san** (AlmaLinux
10.3) est l'atelier non productif : images de build et tests en conteneur
Fedora pour éviter de lier le projet à la glibc de la VM AlmaLinux.

| Candidat | Preuve | Décision proposée |
| --- | --- | --- |
| `gaudere-fedora44-build:44` (SHA 11a15dbf...) | Image historique avec toolchain, constat Dev | Référence comparative seulement ; Fedora 44 ne cible plus le système physique 45 |
| `gaudere-fedora44-build:44-host/pr136/pr137` (SHA db0b99a5...) | Un autre ID sous trois tags, constat Dev | Ne pas copier des tags redondants vers la VM ; reconstruire |
| `gaudere-max-offline-cpp:fedora44-v1` | Image CPU d'outillage Max, contenu exact à qualifier | À comparer par Max/Dev uniquement si dépendance utile absente de la liste de base |
| `Containerfile.fedora-target-build` (NOUVEAU) | Spécification minimale de toolchain Fedora 45 dans Agent | Candidat de référence pour une image neuve sur VM, après GO atelier, évaluation sécurité et image digest réelle |

Les images historiques peuvent partager des couches avec le runtime actif.
**Aucune des observations ci-dessus n'autorise leur suppression.**

## Principes de construction

- Nouveau fichier `Containerfile.fedora-target-build`, paramètre
  `FEDORA_BASE_IMAGE`, aperçu par défaut `registry.fedoraproject.org/fedora:45`.
  La chaîne de build QUALIFIÉE doit fournir la référence de base sous
  `@sha256:<digest>` **vérifiée indépendamment**. Ce défaut par tag ne
  vaut PAS attestation de reproductibilité.
- Seuls des paquets de construction Fedora (Autotools, g++, sqlite, curl,
  json-devel, binutils, Python, etc.) sont installés ; aucun Core/Agent ni
  état d'exécution n'est copié/embarqué. Pas de `git clone` dans le Dockerfile.
- Les sources sont deux clones **Forgejo** propres, sur les chemins VM
  approuvés par Max. Le Core doit être le SHA exact du `gaudere.ref` Agent.
  L'actuel pin préparé en commit local Agent 7728113 est
  `19eae2a06ce14a2045efb809ff525092315bcfbc`, après correction de
  l'interface TaskStore. **Non publié/qualifié en production.**
- Avant tout test : préflight `scripts/m2-source-pair-preflight.py`
  sur les clones, vérification distante SSH épinglée et validation
  des parents/périmètres/permissions de Max.
- Exécuter l'image avec **seulement les deux arborescences sources en
  lecture seule et un volume de travail synthétique**. Ne jamais monter
  `$HOME`, `.ssh`, les sockets du runner, `TaskStore` de Fedora,
  volumes B10, secrets, GPU ou répertoires UID1001. Aucun `--privileged`.
  Vérifier la compatibilité effective de cette politique avec le runner
  et la configuration Podman : ce document ne l'affirme pas.
- Si l'image est construite avec un accès au dépôt RPM, enregistrer les
  versions exactes des paquets `rpm -qa`, le digest de l'image
  **construite**, le digest de son image Fedora de base, les versions
  du compilateur et les deux SHA Git. Une même base OCI n'implique pas
  des paquets DNF identiques plusieurs semaines plus tard.
- Construire Core+Agent hors du répertoire source en copiant un export
  traçable des fichiers suivis ; lancer `make check` sur états
  synthétiques et conserver statut, logs expurgés et SHA artefact.
  Le script ABI existant (`fedora-runtime-abi-preflight.py`)
  constate les exigences ELF mais pas la compatibilité réelle.
- Ne pas considérer M3 fini avant exécution sur VM, analyse ABI,
  comparaison cible et revue Max/Sol. Aucun déploiement Fedora ni
  nettoyage des anciennes images.

## Dépendances

- **M1-STORAGE** validé (11/12) : Podman UID1002 sur LV containers 116 Gio.
- **M1-WRAPPER** non installé au relevé direct Sol du 12/12 ; script 36
  préparé par Max, à faire installer/valider par Max et l'opérateur.
- **M2-PATHS** : script 37 préparé par Max ; chemins sources/artefacts
  absents ; GO/installation distincts.
- **M2-PAIR** : pin Core explicite et préflight locaux, tests complets
  pas encore faits, Forgejo source-main à qualifier.
- **M4-CI** : NOGO activation tant que labels et isolation du runner ne
  sont pas attestés ; les fichiers `.forgejo/workflows` ne sont que drafts.

## Tests statiques inclus

`tests/fedora-target-build-contract-test.py` contrôle les invariants de
structure de ce Containerfile. Cette suite ne démarre pas Podman, n'installe
aucun paquet et ne remplace ni revue de sécurité ni essais sur Fedora.

**État : M3 DESIGN EN REVUE, aucune image créée ni pull effectué.**
