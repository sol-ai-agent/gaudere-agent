# M3 — Premier build Core/Agent depuis les archives vérifiées

**Responsable : Sol pour Core/Agent ; Max pour OCI, stockage, isolation et GO atelier.**
**État : code et tests source-only, aucun premier build Fedora 45 attesté par ce document.**

## Objectif

La chaîne Fedora 44 historique (`run-fedora44-build.sh`) clone le Core
depuis GitHub et modifie son répertoire de travail. Elle ne doit pas servir
pour le nouveau protocole. Le nouveau programme
`scripts/m3-offline-build.py` accepte exclusivement les **deux archives Git**
produites par `scripts/m2-source-snapshot.py` avec leur
`source-snapshot.json`.

Aucun `git clone`, `git pull`, téléchargement, accès provider, copie de
TaskStore ou écriture dans les clones Forgejo n'est effectué par ce programme.
Les archives contiennent du **code privé** : elles ne doivent pas être
publiées sur OVH, dans Drive partagé ou dans les journaux publics.

## Périmètre obligatoire décidé et fourni par Max

- Image Fedora 45 de toolchain construite à partir du
  `Containerfile.fedora-target-build` qualifié ; **digest réel enregistré
  par Max**, architecture et versions RPM conservées. Le simple tag Fedora45
  n'est pas une preuve de provenance.
- Exécution dans un conteneur **rootless** avec **UID non nul effectif**,
  réseau désactivé (`--network=none`), sans privilèges ni GPU, sans secrets,
  sans socket Podman/runner, sans connexion vers Fedora et sans `HOME`
  utilisateur monté. Seuls les volumes de snapshot **lecture seule** et
  scratch build **en écriture** sont disponibles, avec propriétaires UID
  cohérents et SELinux validé. Max contrôle les montages et permissions :
  ce script ne peut pas garantir l'isolement du conteneur.
- Snapshots `core-src.tar`, `agent-src.tar`,
  `source-snapshot.json` préparés et vérifiés séparément via SSH
  Forgejo épinglée ; exemple du couple source candidat au 12/12/2026 :
  Core `19eae2a06ce14a2045efb809ff525092315bcfbc`,
  Agent `f41ac9353bc0841a6344e5a0327c5c05ca46513f` (branche non-main).
- Le conteneur doit disposer de `python3`, `autoreconf`, `make`,
  `pkg-config`, `g++`, des paquets de développement SQLite, JSON,
  libcurl, libtool et de tous les outils déclarés par le projet.
- Deux répertoires **existants, distincts, non symlinks**, chacun propriétaire
  de l'UID non root avec mode 0700, ici `/workspace/snapshots` (ro)
  et `/workspace/build` (rw, **vide**). Les chemins réels et montages
  sont configurés par Max. Le précontrôle refuse les recouvrements.

## Contrôle en lecture seule (par défaut)

Depuis l'intérieur du conteneur préparé, sans déclencher le build :

```sh
python3 scripts/m3-offline-build.py \
  --snapshot-dir /workspace/snapshots \
  --work-dir /workspace/build \
  --expected-core-sha <SHA-Core-Forgejo-40-hex> \
  --expected-agent-sha <SHA-Agent-branche-Forgejo-40-hex>
```

La sortie indique `M3_SOURCE_PREFLIGHT_PASS_NO_BUILD` ou un refus. Le
prévol valide le schéma de manifeste, la taille et SHA256 de chaque archive,
le nombre de fichiers, l'absence de liens, doublons et traversées, les
DEUX SHA attendus (Core et Agent) fournis indépendamment, le SHA Git du Core et le `gaudere.ref` inclus dans **l'archive Agent**. Il
n'attribue **aucune** approbation de publication, de build ou de runtime.

## Première compilation : commande conditionnelle

Uniquement après contrôles de Max et GO technique d'essai atelier selon
le plan, avec digest de l'**image effective du conteneur** relevé hors
du script :

```sh
python3 scripts/m3-offline-build.py \
  --snapshot-dir /workspace/snapshots \
  --work-dir /workspace/build \
  --expected-core-sha <SHA-Core-Forgejo-40-hex> \
  --expected-agent-sha <SHA-Agent-branche-Forgejo-40-hex> \
  --run \
  --image-digest sha256:<64-caractères-hex-du-digest-effectif>
```

Le script vérifie la *forme* du digest fourni mais ne vérifie pas qu'il
correspond à l'image réellement exécutée. Ne jamais fabriquer de digest
fictif pour un essai réel.

Il extrait les fichiers réguliers uniquement, dans une nouvelle zone
privée de travail ; lance `autoreconf` sur chaque export **copié**
(Core, puis Agent), `configure`, `make --jobs=2 check` et
`make --jobs=2 install` vers un préfixe privé. Le `PKG_CONFIG_PATH`
du préfixe permet à l'Agent de compiler contre le Core testé.

- Journaux d'exécution uniquement dans `m3-build-private.log` sous la
  zone privée de compilation, à analyser et expurger avant toute publication.
- En cas d'échec, **STOP** sans nouvelle tentative ni suppression
  automatique, pour conserver des preuves et diagnostiquer la cause.
- Après PASS uniquement, crée `m3-build-result.json` avec SHA Core/Agent,
  digest *fourni* et indicateurs explicites
  `image_digest_verified=false`, `runtime_abi_verified=false`,
  `production_approved=false`.
- **Ni ce script ni les tests Python ne démontrent l'ABI Fedora physique**.
  Il faut ensuite le préflight ELF, des essais de reprise isolés et une
  revue technique distincte avant tout déploiement.

## Tests statiques hors conteneur

```sh
PYTHONDONTWRITEBYTECODE=1 python3 tests/m3-offline-build-test.py
```

15 cas synthétiques couvrent les empreintes, la forme des manifestes,
les liens/traversées/entrées dupliquées, le pin embarqué, le dossier de
sortie vide, la séparation des répertoires et le refus du mode `--run`
sans digest. Ces tests n'exécutent pas `autoconf`, `make`, Podman ou
des binaires Agent.

**État global : pilote M3 source-only préparé ; build Fedora45 sur la VM
encore à réaliser et qualifier par Sol + Max.**
