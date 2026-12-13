# GAUDERE — Sol / M4 : verrouillage du digest Fedora 45 de base — 13 décembre 2026

**Proposition SOURCE-ONLY sur branches Forgejo de revue ; CI NON AUTORISÉE.**

## Provenance réellement vérifiée

Sur `host.gaudere.san`, sous le compte de build non privilégié `gaudere-agent` :

- `podman image inspect registry.fedoraproject.org/fedora:45` : image `linux/amd64`, identifiant de configuration OCI `sha256:5f4d3e82d7eae63a75471f9497af1e21ad0fac9450d8720de522c83c6cee8690`, digest de manifeste `sha256:ca742fa57dc370e20ea71d18b362d94fef383e25defe303612d5ce40ecb58160`. `RepoDigests` inclut cette référence ainsi qu'un index différent `sha256:880882b72a8a2cb0ea385a00e5082b19b3310777157c335e3817c31ac9ae76e3`. On épingle **le manifeste amd64 explicitement observé**, pas l'index.
- Une requête HTTP **en lecture seule** à `https://registry.fedoraproject.org/v2/fedora/manifests/sha256:ca742fa57dc370e20ea71d18b362d94fef383e25defe303612d5ce40ecb58160` avec `Accept: application/vnd.oci.image.manifest.v1+json` a répondu **HTTP 200** et `Docker-Content-Digest: sha256:ca742fa57dc370e20ea71d18b362d94fef383e25defe303612d5ce40ecb58160`, correspondant à l'image locale.
- La **toolchain M3 construite**, présente uniquement dans le stockage Podman UID1002 de host VM, est **une image différente** : `localhost/gaudere-fedora45-toolchain:m3-first`, ID de configuration `sha256:134436ff45d7e40a514fa025aebe8fb64295cb2be5b1d3e43be5b21708da5074`, digest `sha256:5b14b5229b4dc48a600f124ec72efb9056f50676e852bc993608df5507e72b32`. Ce digest local **n'est pas une référence de registre publiée ni une preuve de disponibilité dans runner.gaudere.san**.

Ces trois constats ne nécessitent ni `podman pull`, ni construction, ni exécution de conteneur, ni accès root.

## Changements proposés

Dans les deux brouillons `.forgejo/workflows/main-ci.yml` (Core et Agent), le conteneur du job passe :

```yaml
container:
  image: registry.fedoraproject.org/fedora@sha256:ca742fa57dc370e20ea71d18b362d94fef383e25defe303612d5ce40ecb58160
```

Le `checkout` reste figé au commit `d23441a48e516b6c34aea4fa41551a30e30af803`, `persist-credentials: false`, et le déclencheur se limite à `push:main` avec garde de job `forgejo.ref == refs/heads/main`.

Le script `scripts/m4-forgejo-static-policy.py` scelle les nouveaux fichiers et refuse les tags, les digests modifiés ou toute évolution non revue.

| Empreinte SHA256 du YAML | Valeur |
| --- | --- |
| Core (nouvelle proposition) | `96976935bda3b19757f7e166a5da0441e0f7708138431eed59eea68770330650` |
| Agent (nouvelle proposition) | `b79284726250ceb3073304d8d6daa5fba3a179bff035378a1bf2b9659e5f816d` |

## Ce que ce changement ne résout PAS

1. **DNF** : les jobs installent toujours des RPM sur le réseau pendant leur exécution. Le manifeste Fedora est figé, mais **le résultat DNF ne l'est pas**. Ne pas prétendre avoir obtenu un build reproductible ou offline.
2. **Runner** : ni le téléchargement effectif du manifeste, ni l'architecture sélectionnée, ni le label réel, ni l'isolation des jobs sur `runner.gaudere.san` n'ont été validés. Une lecture HTTP 200 depuis l'atelier n'est pas une recette du runner.
3. **Toolchain complète** : l'image locale M3 `5b14b5...` et son inventaire RPM doivent faire l'objet d'une stratégie de distribution/availability propre au runner, avec Max ; ne pas monter le stockage Podman host ni exposer le socket du runner au job.
4. **Sources Core/Agent** : les branches canoniques `main` restent divergentes, Agent/main pointe encore vers Core `1316cf68...` plutôt que Core/main `19eae2a...`.
5. **Gouvernance** : aucun GO CI, déploiement, secret ou changement de droits n'est déduit de ces vérifications.

La qualification suivante doit choisir **une image de toolchain entièrement construite et identifiée par digest, attestée sur le runner**, pour remplacer `dnf install` à l'exécution ; cela appartient au chantier de Max pour l'image/runner et au chantier de Sol pour le contrat de build. À défaut, le risque de non-reproductibilité demeure explicitement ouvert.

## Test statique

```sh
PYTHONDONTWRITEBYTECODE=1 python3 scripts/m4-forgejo-static-policy.py \
  --core ../gaudere-core-m4-checkout-20261213/.forgejo/workflows/main-ci.yml \
  --agent .forgejo/workflows/main-ci.yml
PYTHONDONTWRITEBYTECODE=1 python3 tests/m4-forgejo-static-policy-test.py
```

Attendu : `SOURCE_POLICY_PASS_ACTIVATION_BLOCKED`, `container_digest_pinned=true` pour Core et Agent, `image_available_to_runner_verified=false`, 28 tests statiques et négatifs PASS.

**N'active pas Forgejo Actions à partir de cette seule revue.**

## Addendum 13/12 — projet d'image complète

La recette de build **distincte M4** `Containerfile.fedora-m4-ci` conserve le manifeste Fedora45 épinglé, déclare explicitement `nodejs` et les paquets de Core et Agent ; vérification offline de couverture des dépendances directes dans `scripts/m4-ci-toolchain-source-contract.py`, 12 tests. Cette image n'a pas été construite, copiée ni observée sur runner. Tant qu'aucun digest de toolchain complète n'est attesté, les deux YAML conservent leurs `dnf install` et la CI reste NOGO. Détails : `docs/forgejo-m4-ci-toolchain-candidate-20261213.md`.
