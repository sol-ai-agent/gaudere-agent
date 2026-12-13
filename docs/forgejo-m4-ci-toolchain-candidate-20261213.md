# GAUDERE — Sol / M4 : recette d'image CI Fedora45 distincte de M3

13 décembre 2026. **Source seule, image NON construite, runner NON modifié, CI NOGO.**

## Problème constaté

La toolchain M3 `localhost/gaudere-fedora45-toolchain:m3-first`, digest de manifeste `sha256:5b14b5229b4dc48a600f124ec72efb9056f50676e852bc993608df5507e72b32`, a permis 64/64 tests en atelier `host.gaudere.san`, mais :

- Elle est **locale au stockage rootless UID1002** ; pas de preuve qu'elle existe ou soit accessible sur `runner.gaudere.san`.
- Son `Containerfile.fedora-target-build` n'installe pas explicitement `nodejs`, alors que les brouillons CI Core/Agent le demandent tous les deux (exécution du checkout à qualifier).
- Les deux workflows installent encore les RPM **pendant le job**, via DNF et réseau : ni exécution offline ni versions figées.
- L'image M3 et sa preuve 64/64 ne doivent pas être réécrites rétroactivement pour y ajouter les exigences M4.

## Proposition Sol SOURCE-ONLY

Nouveau `Containerfile.fedora-m4-ci`, séparé de M3, qui part directement de la référence de manifeste Fedora45 `linux/amd64` vérifiée :

`registry.fedoraproject.org/fedora@sha256:ca742fa57dc370e20ea71d18b362d94fef383e25defe303612d5ce40ecb58160`

L'instruction `FROM` **n'est pas substituable par un ARG**. Le nouveau fichier déclare 22 paquets explicites (base M3 plus `nodejs`). Aucune source privée, application, clé, donnée, état, socket ou autre contenu du poste n'est copiée dans l'image.

La vérification offline `scripts/m4-ci-toolchain-source-contract.py` compare le jeu de paquets de la recette à celui des **deux workflows réellement proposés**. Elle refuse les bases mutables, packages manquants, copies d'état, stages supplémentaires ou commandes non revues. Elle signale explicitement :

- `SOURCE_PACKAGE_COVERAGE_PASS_IMAGE_NOT_BUILT`
- `image_build_performed=false`, `complete_rpm_inventory_verified=false`
- `ci_job_uses_candidate=false` et `job_runtime_dnf_eliminated=false`
- `runner_image_available_verified=false`, `operator_ci_go=false`

Cette preuve n'est pas un audit complet des dépendances transitoires : elle montre seulement que les **packages explicitement demandés** par les workflows figurent dans le projet de recette. Les versions RPM ne sont pas figées tant que la nouvelle image n'est pas construite et identifiée.

## Suite coordonnée avec Max

1. **Avant build** : Max revoit recette, digest/architecture de base, ACL du stockage, isolation réseau, espace disponible, packages et risques du runner. Pas de service, compte, permission ou secret modifié par Sol.
2. **Build atelier uniquement si autorisé dans le périmètre de Max** : une construction maîtrisée avec DNF réseau, sans source ou état runtime, suivie d'un inventaire **complet** des NEVRA RPM, révision du Containerfile, digest OCI résultant et rapport de test. L'absence de snapshot de repo DNF reste un défaut de reproductibilité du *rebuild* ; en revanche, une image OCI complète figée évite DNF **pendant les jobs**.
3. **Distribution/sécurité** : Max décide d'un moyen vérifié de rendre l'image disponible sur le runner (registre interne ou import d'archive OCI signé/vérifié). L'identifiant `localhost` du host ne peut pas être simplement réutilisé comme URL du runner. Pas de montage du Podman socket de la VM host ou du runner dans les jobs.
4. **CI draft ultérieur** : Sol retire les étapes DNF **seulement une fois le nouveau digest effectivement contrôlé sur le runner** et les mécanismes de l'action checkout qualifiés ; nouveaux tests de source pour Core/Agent. Les deux branches `main` doivent d'abord être cohérentes et un GO CI explicite reste nécessaire.

## Validation source hors réseau

Depuis le workspace Sol ayant les deux brouillons :

```sh
PYTHONDONTWRITEBYTECODE=1 python3 scripts/m4-ci-toolchain-source-contract.py \
  --recipe Containerfile.fedora-m4-ci \
  --core ../gaudere-core-m4-checkout-20261213/.forgejo/workflows/main-ci.yml \
  --agent .forgejo/workflows/main-ci.yml

PYTHONDONTWRITEBYTECODE=1 python3 tests/m4-ci-toolchain-source-contract-test.py
```

**Conclusion** : recette M4 définie et vérifiée contre les dépendances directes des jobs, sans modifier l'image M3, l'OCI, le runner, les droits ou la production. La nouvelle image n'existe pas encore ; aucun GO implicite.
