# GAUDERE — M2 : provenance des SHA sur Forgejo main — 13 décembre 2026

**Mission** : `SOL-M2-FORGEJO-TRACE`.
**Statut de la tâche** : vérification réelle en cours ; ce rapport est une preuve d'audit, **pas** une validation d'intégration ni un GO M4.

## Sources de vérité et contrôle

Observation du 13 décembre 2026, effectuée depuis `host.gaudere.san`, en lecture seule, via SSH Forgejo sur port 2222, avec contrôle préalable de l'empreinte RSA du serveur. Aucun appel de `git push` sur `main`.

| Référence | SHA observé |
|---|---|
| Forgejo `gaudere/gaudere`, `refs/heads/main` | `19eae2a06ce14a2045efb809ff525092315bcfbc` |
| Forgejo `gaudere/gaudere-agent`, `refs/heads/main` | `4bd5929dfa1076cfc8f2d21067fc499d684069c8` |
| Fichier suivi `gaudere.ref` dans le commit Agent main identifié ci-dessus (contrôle `git show` sur le clone local) | `1316cf68db93e4c91a7bd79fbd289b8f382f8659` |
| Branche de revue de Sol `sol/m4-static-policy-review-20261213` | `13a439ca995d892dfd9cf5d9deb1e3386c98a3c0` |

## Résultat

**NOGO M4 — divergence de provenance.** `gaudere-agent/main` trace le commit Core `1316cf68...`, **différent** du vrai `gaudere/main` `19eae2a...` observé à distance.

Ce constat **ne remet pas en cause** la preuve M2 de compatibilité technique de la paire candidate utilisée par M3, ni les tests M3 hors production Core 11/11 + Agent 53/53. La paire candidate testée, les branches `main` canoniques et les conditions d'ouverture de la CI sont **trois périmètres distincts**.

En particulier, la preuve M3 offline ne garantit pas que les deux `main` de Forgejo reproduisent aujourd'hui cette paire.

## Travaux restants avant M4

1. Revoir la provenance du SHA Agent candidat de M2/M3, les modifications nécessaires et leur relation exacte au `main` Agent canonique ; ne pas assimiler un autre worktree à `main`.
2. Préparer une promotion coordonnée des sources sur les branches `main` avec responsabilité explicite et tests sur paire exacte.
3. Repasser la porte `scripts/m4-main-source-gate.py` sur deux `main` réels, propres et aux SHA attendus, après une nouvelle vérification distante.
4. Qualifier séparément isolation du runner, scopes/tokens, image/toolchain du job, provenance des dépendances et accord explicite de l'opérateur sur la CI.

**Aucune promotion vers `main`, aucun changement de `gaudere.ref`, aucune CI activée.**

## Workgraph

Le 13 décembre 2026 à **19:33:40 UTC**, l'API Workgraph a accepté un `start` sur `SOL-M2-FORGEJO-TRACE` avec l'identité HTTP Basic `sol`; retour `in_progress`, puis lecture `status` confirmant l'état et un nouveau `revision`. Le client privé `/workspace/bin/workgraph-sol` a été exécuté sans afficher les identifiants.

**Limite de responsabilité** : les trois clients techniques partagent encore le même UID du MCP, et l'identité Basic du script prouve le compte OVH présenté, non l'identité conversationnelle à l'origine de l'appel. La séparation forte demeure un chantier Max post-migration.

Ce rapport est une preuve technique d'observation et de diagnostic. Sa publication en branche de revue ne confère **aucun GO**.
