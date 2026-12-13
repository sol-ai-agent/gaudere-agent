# GAUDERE — Sol / M4 : passerelle vérifiée Core + Agent vers build intégré

13 décembre 2026. **SOURCE-ONLY, sans CI, sans exécution Podman et sans accès à la production.**

## Objectif

Préparer le véritable job intégré Core + Agent de M4 en réutilisant les deux
contrats déjà éprouvés : export de sources M2 et compilation/tests isolés M3.
Le nouveau programme `scripts/m4-integrated-pair-source.py` est une
**porte hors réseau et lecture seule**, pas un job, un exécuteur ou une autorisation.

Un workflow Agent isolé qui exécute seulement ses tests Python ne prouve pas
la compatibilité de la paire avec Core. À l'inverse, la preuve historique
M3 (64/64 tests) concerne **une paire candidate précise** ; les deux
`main` Forgejo actuels ne forment pas encore cette paire.

## Contrat exact

Entrées : deux racines de dépôts Git indépendants sur leur branche locale
`main`, deux SHA40 explicites, optionnellement un répertoire privé
contenant l'export M2 `source-snapshot.json`, `core-src.tar`,
`agent-src.tar`.

Étapes strictement locales :

1. Utiliser **sans modification** `m4-main-source-gate.py` pour contrôler
   les deux `HEAD` exacts, la branche `main`, les worktrees propres,
   et le `gaudere.ref` suivi par Agent égal au SHA de Core.
2. Sans snapshot, renvoyer `MAIN_PAIR_MATCHES_SNAPSHOT_REQUIRED_CI_BLOCKED`.
   Ce statut **ne prétend pas** que les sources ont été exportées ou testées.
3. Avec snapshot, appeler le validateur M3 existant :
   propriété/mode 0700 du dossier, schéma, empreintes et tailles des TAR,
   entrées sûres et fichiers réguliers uniquement, `gaudere.ref` suivi dans
   le TAR et refus de toute affirmation de GO dans le manifeste.
4. **Nouveau contrôle essentiel** : vérifier les deux SHA commit et tree,
   puis recalculer les SHA256 des `git archive --format=tar SHA40` depuis
   les commits locaux exacts et les comparer aux TAR. Une personne pouvant
   modifier un TAR **et son manifeste simultanément** ne peut donc pas
   faire accepter une autre arborescence comme le même commit sans que
   le hash issu de Git ne diverge.
5. Retourner `MAIN_PAIR_ARCHIVES_MATCH_LOCAL_GIT_CI_BLOCKED` seulement
   si l'ensemble est cohérent. Tous les drapeaux `forgejo_remote_verified`,
   `runtime_build_executed`, `image_available_on_runner_verified`,
   `job_isolation_verified`, `ci_go_authoritative` et
   `ci_activation_approved` demeurent **false**.

Aucune clé, URL privée, information d'authentification, chemin de fichier
privé ou sortie `git` d'erreur n'est exposée dans les diagnostics publics.

## Séquence prévue, non exécutée ici

Les étapes ci-dessous ne constituent **pas** une autorisation de les lancer
sur le runner. Elles sont le contrat technique à qualifier avec Max.

1. Un responsable autorisé fournit deux clones `main` à partir de Forgejo
   avec un accès Core lecture seule strictement dimensionné. Les SHAs de
   leurs HEAD distants sont **vérifiés séparément via canal SSH épinglé**.
   Le job futur ne doit jamais pouvoir pousser, et aucun secret n'est
   intégré à un dépôt ou à un log.
2. Sur un workspace isolé non privilégié, lancer le gate M4 sans snapshot.
   S'il retourne NOGO, ne **pas** exporter ni compiler.
3. Sur répertoire privé existant et vide, produire la paire avec
   `scripts/m2-source-snapshot.py` ; ne diffuser ni les TAR ni le manifest
   privés vers OVH ou Drive.
4. Relancer le gate M4 **avec** `--snapshot-dir` et vérifier que les deux
   archives représentent exactement les commits annoncés.
5. Après attestation OCI et runner par Max, lancer
   `scripts/m3-offline-build.py --run` **dans un conteneur entièrement
   isolé, sans réseau, sans socket Podman/SSH, sources en lecture seule**.
   Ce script construit puis teste Core et Agent successivement, en prefix
   de build privé et état synthétique. Le simple succès des vérifications
   de sources ne remplace jamais la compilation, les tests ni l'analyse ABI.
6. Rattacher la preuve datée des SHAs, de l'image complète, du build,
   des tests et des résultats ABI avant toute éventuelle promotion. Le
   GO CI de l'opérateur reste **distinct**.

Exemple de vérification **sans action destructive** :

```sh
python3 scripts/m4-integrated-pair-source.py \
  --core /atelier/core-main --agent /atelier/agent-main \
  --core-sha SHA40_CORE --agent-sha SHA40_AGENT

python3 scripts/m4-integrated-pair-source.py \
  --core /atelier/core-main --agent /atelier/agent-main \
  --core-sha SHA40_CORE --agent-sha SHA40_AGENT \
  --snapshot-dir /atelier/snapshots-prives-0700
```

## Essais et limites

18 tests synthétiques `tests/m4-integrated-pair-source-test.py` couvrent
la paire exacte, un vrai export M2 minimal, la modification des TAR avec
**mise à jour frauduleuse du SHA256 dans le JSON**, la divergence des
`tree`, la source sale, les branches non `main`, le mauvais pin, les
dossiers non privés ou liés et d'autres variantes négatives.

Ce contrôle prouve uniquement la **correspondance avec des objets Git
locaux**. Il ne prouve pas que le registre distant, le runner, le manifeste
OCI, les secrets ou les permissions sont conformes. La source locale
pourrait elle-même être différente des HEAD distants ; Max/Sol doivent
attester ces HEADs **séparément**. Un scénario M4 réel est toujours NOGO
tant qu'Agent/main épingle Core `1316cf68…` alors que Core/main est
`19eae2a…`.

**Aucun push `main`, aucune installation ni exécution sur runner, aucune CI.**
