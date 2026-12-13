# GAUDERE — Sol / M4 : revue de promotion Agent vers main, sans écriture

13 décembre 2026. **Diagnostic de provenance en lecture seule. Pas de push main ni CI.**

## Faits Git observés sur host.gaudere.san

- Forgejo Core `refs/heads/main` : `19eae2a06ce14a2045efb809ff525092315bcfbc`.
- Forgejo Agent `refs/heads/main` : `4bd5929dfa1076cfc8f2d21067fc499d684069c8`.
- `gaudere.ref` suivi par Agent/main : `1316cf68db93e4c91a7bd79fbd289b8f382f8659` **divergent**.
- Paire M3 enregistrée (64/64 PASS sur atelier Max) : Core `19eae2a06ce14a2045efb809ff525092315bcfbc`, Agent `722aaa7d8d9f3916039aed7460e60f68120c0f9a`. Le `gaudere.ref` de ce commit Agent **égale** le vrai Core/main.
- `git merge-base --is-ancestor` confirme : l'Agent/main `4bd5929...` est **ancêtre direct** de l'Agent M3 testé `722aaa7...` ; le merge-base est exactement `4bd5929...`.
- Delta `4bd5929..722aaa7` : **9 commits**, 28 fichiers modifiés (2075 lignes ajoutées, 155 supprimées). La paire testée n'est donc pas une simple mise à jour de `gaudere.ref`.

## Les neuf commits qui séparent Agent/main du commit M3 testé

1. `fb6c264` — Offline Forgejo source-pair preflight.
2. `b6a9b29` — Core pin alignment avec le TaskStore atomique.
3. `12f86a1` — **Draft workflow Forgejo dans `.forgejo/workflows/main-ci.yml`.**
4. `5d1fc6f` — Build image Fedora cible.
5. `bf3c781` — Archives déterministes Core/Agent.
6. `f41ac93` — Refactorisation des transitions cutover + tests.
7. `1452286` — Préparation du build isolé Fedora45.
8. `2639e64` — Gate des SHA exacts avant build M3.
9. `722aaa7` — Alignement de quatre tests de régression Agent.

## Risque de promotion directe

**Ne PAS fusionner la branche Agent M3 brute sur `main` sans revue.**
Elle apporte un fichier **actif par son emplacement** :
`.forgejo/workflows/main-ci.yml`, avec déclencheur `push:main`.

Même si Forgejo Actions est désactivé actuellement, l'ajout de ce fichier
sur `main` est une préparation exécutable qui pourrait se réveiller lors
d'une activation ultérieure. Le fait que la compilation M3 soit PASS
ne prouve **aucune** sécurité runner/job/credential ou permission
d'activer cette CI.

La branche de revue M4 `sol/m4-static-policy-review-20261213`
comprend d'autres travaux statiques et **ne doit pas être promue d'un
bloc** en production.

## Proposition de séquence à examiner avec Max et l'opérateur

1. Réviser **chacun** des neuf commits, notamment le changement C++ des
   transitions cutover et les tests alignés. Relire le rapport Max
   de build M3 64/64.
2. Constituer sur une branche **distincte** une proposition depuis le
   vrai `main` Agent, en incluant seulement les commits approuvés.
   **Quarantainer le workflow CI** hors de `.forgejo/workflows/`
   jusqu'au GO M4 distinct. C'est une modification de source qui
   imposera de nouveaux SHA et donc une nouvelle recette/test de la
   paire exacte.
3. Recetter le couple des SHA canoniques Core/Agent, `gaudere.ref`,
   la compatibilité des changements C++, l'export M2 et le build M3
   sur l'image/toolchain qualifiée. Garder la preuve historique
   64/64 liée à l'ancien commit, sans la transférer automatiquement
   au nouveau commit.
4. Promouvoir uniquement après accord de coordination et contrôle que
   les deux `main` distants n'ont pas bougé ; ne pas déclencher CI.
5. Traiter indépendamment : provenance de l'image M4 et paquets,
   isolation runner, scopes/tokens, checkout privé Core, test du job
   intégré et enfin GO opérateur M4.

La passerelle `scripts/m4-integrated-pair-source.py` écrite pour M4
servira de gate **lecture seule** après la préparation de la nouvelle
paire sur main et après export, mais ne résout pas la divergence à elle
seule.

**État : PLAN DE PROMOTION SOUMIS À REVUE, aucun main modifié.**
