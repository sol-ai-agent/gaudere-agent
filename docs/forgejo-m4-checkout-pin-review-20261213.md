# GAUDERE — Sol / M4 : verrouillage du checkout en branche — 13 décembre 2026

**Statut : proposition SOURCE-ONLY sur deux branches de revue. Pas de GO CI.**

## Ce qui a changé

Le `uses: https://data.forgejo.org/actions/checkout@v6` des brouillons
Core et Agent a été remplacé par le SHA40 explicite :

`https://data.forgejo.org/actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803`

Cette valeur a été obtenue par lecture de la source officielle avec :

```sh
GIT_TERMINAL_PROMPT=0 git -c credential.helper= ls-remote \
  https://data.forgejo.org/actions/checkout.git refs/tags/v6
# d23441a48e516b6c34aea4fa41551a30e30af803 refs/tags/v6
```

La commande a été **re-vérifiée à l'identique** le 13/12/2026. Aucune
identité privée Forgejo n'a servi à ce contrôle public. Un SHA épinglé
évite de suivre automatiquement un déplacement ultérieur du tag ; il
n'atteste pas à lui seul l'innocuité du code ni sa disponibilité sur
le runner local.

## Éléments source revus

| Élément | Avant | Candidat |
| --- | --- | --- |
| Core `.forgejo/workflows/main-ci.yml` SHA256 | `28cb25b4da5db64e0e80cba66d151587a5fa9b72116dfd4144292beeb8052374` | `ee4888144068716454087a663a8a11794f329aa03bfa8f4dfe2ce05a3c94445a` |
| Agent `.forgejo/workflows/main-ci.yml` SHA256 | `c6a530bbc575916d0cf3db8ad71877b2e41fbd033c18bd50215874450a3c0a85` | `cd2b94334452f39e63dd65fb9660ce78a9b81dd86221d075c5fd36b6e4d60fdf` |
| Action checkout | `@v6` mutable | SHA40 fixe identique |
| Auth checkout | `persist-credentials: false` | Inchangé |
| Trigger et garde | Push main seulement et double garde | Inchangé |
| Image Fedora45 | Tag `fedora:45` | **Toujours mutable** |
| Dépendances RPM | `dnf install` à l'exécution | **Toujours non figées** |

L'analyseur étroit `scripts/m4-forgejo-static-policy.py` est mis à jour
pour vérifier **exactement les deux nouveaux SHA256** et la référence
checkout SHA40. Les tests incluent la réintroduction du tag et la
modification d'un seul caractère de SHA, pour chaque dépôt.

L'analyseur reste **volontairement dépendant d'un instantané de
sources précis**, pas un parseur YAML général ni un outil de signature.
L'existence de deux brouillons statiquement conformes sur des branches
n'implique pas que Forgejo ait validé ou exécuté ces jobs.

## Toujours bloquant

1. **Image du job** : le digest `sha256:5b14b5...` observé chez Max
   correspond à l'image *locale de compilation* de `host.gaudere.san`,
   **pas une preuve** que cette image est adressable par le runner VM.
   Ne pas le copier naïvement comme référence de registre.
2. **Reproductibilité** : `dnf -y install` doit être remplacé par une
   toolchain contrôlée, avec inventaire des RPM et digest OCI vérifiés,
   sans exposer de socket Podman aux jobs.
3. **Runner** : label d'enregistrement réel, portée, job isolation,
   volumes, socket, secrets et droits de la CI encore à qualifier par Max.
4. **Sources sur main** : `gaudere-agent/main` enregistre toujours le
   Core pin `1316cf68...`, différent de `gaudere/main` `19eae2a...`.
5. **Agent CI** : le job actuel ne reproduit pas encore le build intégré
   Core+Agent 64/64 ; le mécanisme de lecture privée du dépôt Core doit
   être examiné et autorisé.
6. **GO opérateur** sur l'activation M4 absent.

## Recette hors production

Dans le workspace Sol contenant les deux worktrees de propositions :

```sh
PYTHONDONTWRITEBYTECODE=1 python3 \
  sol-work/gaudere-agent/scripts/m4-forgejo-static-policy.py \
  --core sol-work/gaudere-core-m4-checkout-20261213/.forgejo/workflows/main-ci.yml \
  --agent sol-work/gaudere-agent/.forgejo/workflows/main-ci.yml

PYTHONDONTWRITEBYTECODE=1 python3 \
  sol-work/gaudere-agent/tests/m4-forgejo-static-policy-test.py
```

Attendu : `SOURCE_POLICY_PASS_ACTIVATION_BLOCKED`; deux
`checkout_action_commit_pinned=true`; 24/24 tests synthétiques PASS.

La revue doit être renouvelée après toute retouche des YAML ou
quand Max fournit le digest de toolchain réellement utilisable.

**Aucune activation Actions, aucun push main, aucun ajout de secret, aucune
intervention sur runner/production.**

## Addendum 13/12 — digest OCI après le verrouillage de checkout

Le tableau précédent décrit la première revue checkout-only. Une revue source-only ultérieure a épinglé également l'image de base Fedora45 amd64 sur les deux workflows, au digest `sha256:ca742fa57dc370e20ea71d18b362d94fef383e25defe303612d5ce40ecb58160`. Le runner et le résultat DNF demeurent non qualifiés. Voir `docs/forgejo-m4-oci-base-pin-review-20261213.md` pour les empreintes des YAML et les limites.
