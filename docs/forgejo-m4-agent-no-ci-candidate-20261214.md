# GAUDERE — Sol / M4 : candidat Agent sans workflow CI (14/12/2026)

**SOURCE-ONLY sur branche de revue. Pas de push main, aucune CI activée, aucun conteneur lancé.**

## Références Forgejo observées et candidat

| Élément | Commit |
|---|---|
| Core Forgejo main | `19eae2a06ce14a2045efb809ff525092315bcfbc` |
| Agent Forgejo main | `4bd5929dfa1076cfc8f2d21067fc499d684069c8` |
| Agent historique testé M3 | `722aaa7d8d9f3916039aed7460e60f68120c0f9a` |
| **Nouveau candidat Agent sans CI** | `ac8e7e643b3da429f0f7d16c35238642243942d2` |

La branche de proposition est `sol/m4-agent-integration-no-ci-20261214` et
son parent direct est **le vrai Agent/main** `4bd5929...`.

Pour éviter d'intégrer furtivement la CI, le delta des neuf commits
`main..722aaa7` a été reconstruit **en un seul commit sur une nouvelle
branche**, en excluant explicitement
`.forgejo/workflows/main-ci.yml`. Comparaison Git
`git diff 722aaa7... ac8e7e6...` : **un seul fichier supprimé**, le
workflow. Le contenu des **autres chemins Git** correspond au
candidat M3 historiquement testé. Aucun autre fichier de workflow
n'est suivi dans la proposition.

Le `gaudere.ref` suivi du nouveau candidat vaut
`19eae2a06ce14a2045efb809ff525092315bcfbc`, la référence Core
canonique.

## Premières vérifications réelles (lecture seule / archives privées)

À partir de clones Forgejo propres, exécutés sous l'UID non privilégié
`gaudere-agent` sur l'atelier `host.gaudere.san` :

- Contrat M2 `m2-source-pair-preflight.py` : **SOURCE_PAIR_MATCHES**.
  Cela vérifie la paire Core/main + Agent/branche, PAS encore
  deux branches `main` cohérentes.
- Export M2 sur volume build-work privé : **PASS**, 55 fichiers Core et
  694 fichiers Agent, soit **749 fichiers suivis**, TAR et manifeste
  protégés dans un répertoire `0700`.
- Précontrôle M3 `m3-offline-build.py` sans `--run` : **PASS**,
  `build_performed=false`. Aucune compilation ou exécution OCI nouvelle
  n'a été effectuée dans cette étape.
- Comparaison de sources avec le commit M3 historique : tout identique
  **sauf le workflow supprimé**. Cela ne vaut pas une nouvelle preuve
  d'exécution des 64 tests M3 sur le nouveau SHA.

## Nouvelle porte de sûreté

`scripts/m4-agent-no-ci-gate.py` est une vérification offline/read-only
qui exige explicitement :

1. Core sur `main`, HEAD au SHA40 attendu, worktree propre ;
2. Agent sur une **branche non-main**, HEAD exact, propre, un seul commit
   depuis le vrai Agent/main attendu ;
3. `gaudere.ref` de la paire correspondant au Core/main, y compris dans
   le commit Agent historiquement testé ;
4. **absence de tout fichier suivi** dans `.forgejo/workflows/` ;
5. historique M3 testé descendant de la référence Agent/main ;
6. seule différence Git entre les deux arbres : **suppression**
   de `.forgejo/workflows/main-ci.yml`.

Le succès retourne
`CANDIDATE_QUARANTINED_SOURCE_ONLY_NOT_PROMOTED` et laisse **false**
tous les indicateurs build récent, validation distante par cet outil,
promotion main, transfert de preuve historique et GO CI.

**17 tests synthétiques** incluent des refus pour workflow réintroduit,
autre workflow, commits supplémentaires, code différent, pin divergent,
worktree sale, mauvaise branche, parent ou commit SHA et chemins symlinks.

## Points toujours bloquants

- **Candidat différent du commit M3 testé** : rerun complet Core/Agent
  sur environnement isolé contrôlé, puis revue Sol/Max avant promotion.
  Le prévol de sources ne suffit pas.
- **Label runner** : Max a rapporté le 13/12 un runner Forgejo
  d'organisation `gaudere-ci-org-01` au label `gaudere-ci`, alors que
  les brouillons CI de Sol déclarent `gaudere-fedora45`. Ne PAS
  élargir ni relabeliser le runner sans audit de portée, isolation jobs
  et sockets ; une proposition de correction du YAML sera à revoir.
- **Image complète M4** : aucun digest de toolchain entièrement
  construit et attesté disponible sur le runner ; DNF au runtime reste
  non figé.
- **Identités/autorisation** : accès Core privé en lecture seule depuis
  un futur job, scopes, secrets, isolation Podman, label effectif et GO
  opérateur restent à qualifier. Aucune permission n'a été modifiée.
- **Deux main distincts** : la branche Core/main et la branche
  Agent/main sont toujours incohérentes jusqu'à une promotion validée.

**Décision : proposition de sources à examiner, pas une demande de GO
automatique. Aucun push main, aucune CI ou GitHub Actions.**
