# GAUDERE — Sol / M4 : audit statique des workflows Forgejo (13/12/2026)

**PÉRIMÈTRE : revue SOURCE-ONLY Core/Agent. Aucune CI activée, aucun runner exécuté, aucun push main.**

## État métier et ordre opérateur

- **M2 « paire candidate pour M3 » = TERMINÉE.** La paire Core `19eae2a...` / Agent `722aaa7...`, descendant des commits M2, a servi au build isolé M3. La branche minimale M2 Agent `sol/m2-release-candidate-20261213` (`c2fcbb1...`) passe ses 10 tests source, mais n'a pas elle-même produit les 64 tests M3.
- **La promotion de la paire vers `main` relève du prérequis CI M4 distinct.** Agent `main` (`4bd5929...`) épingle toujours Core `1316cf68...`, différent de Core `main` (`19eae2a...`). Aucune intégration `main` n'est approuvée ni réalisée.
- Les archives M3 historiques (Core 19eae2a / Agent 722aaa7) ont livré **64/64 tests PASS dans un OCI Fedora45 isolé** (rapport Max 60), mais ne prouvent ni runtime ABI, ni intégration des sources de référence, ni GO CI.
- L'audit M4 Max du runner a progressé : scripts 12/40 exécutés en lecture seule sous contrôle opérateur, service `forgejo-runner` sous UID 1001 validé. Cela **ne prouve pas** l'isolement des jobs, la portée des labels/jetons ni la sécurité du socket Podman dans les conteneurs. Label réel `gaudere-fedora45` non attesté.

## Résultat de la revue Sol (deux workflows sources)

Les workflows actuels `gaudere/.forgejo/workflows/main-ci.yml` et
`gaudere-agent/.forgejo/workflows/main-ci.yml` définissent tous les deux :

- un déclencheur strict `on.push.branches=[main]`, sans PR, dispatch, tag ou schedule;
- un garde de job `forgejo.ref == 'refs/heads/main'` et un test shell du même ref;
- un seul job avec le label **proposé** `gaudere-fedora45`;
- l'action checkout avec `persist-credentials: false` ; **revue initiale** des brouillons `@v6`, ensuite **proposition en branches de revue** d'un épinglage au commit immutable `d23441a48e516b6c34aea4fa41551a30e30af803` (voir l'addendum plus bas) ;
- un conteneur `registry.fedoraproject.org/fedora:45` et installation RPM `dnf` à l'exécution;
- des vérifications Core `make check` ou Agent Python M2 et ABI ; Agent **ne compile pas encore l'ensemble Core+Agent**.

Revue statique : **règle d'intention main-only présente**. Ni le fichier,
ni un contrôle textuel ne démontrent l'absence de toute autre source d'exécution sur le
serveur Forgejo, l'isolation du runner, la suffisance des scopes, la présence réelle
du label, ou la bonne exécution d'une action de checkout.

## Bloqueurs M4 avant GO CI

1. **Paire des sources `main` pour M4** : intégrer/revoir l'Agent et son pin Core avant CI et attester les SHA distants Forgejo ; ce prérequis est distinct de M2 (candidat fermé) et du premier build isolé M3 (64/64 PASS). Voir `docs/forgejo-m4-main-source-gate-20261213.md`.
2. **Runner Max** : exécutant autorisé pour le script40 root READ_ONLY sur VM runner ; attestation du vrai label, de la portée de l'enregistrement, de la capacité, de l'isolement Podman/rootless (absence de socket hôte exposé à jobs) et des tokens, sans divulguer secrets.
3. **Provenance OCI** : le tag Fedora45 du YAML est mutable et n'est PAS l'image de build atelier pinée par digest `sha256:5b14b5229b4dc48a600f124ec72efb9056f50676e852bc993608df5507e72b32`. L'image locale host.gaudere.san n'existe pas automatiquement sur runner.gaudere.san. Choisir et attester image/digest effectivement accessibles au runner.
4. **Dépendances externes** : les brouillons initiaux utilisaient `checkout@v6` mutable. Les propositions de revue Core+Agent épinglent désormais le commit observé du tag `v6` ; son exécution réelle sur le runner demeure non prouvée, et ces sources ne sont pas promues sur `main`. `dnf -y install` introduit réseau et versions RPM non figées ; une politique offline/reproductible ne peut pas se déduire du YAML actuel.
5. **Job Agent** : le prototype actuel teste deux scripts Python, il ne réalise pas le build intégré Core+Agent. Cela nécessite un plan de paire source privé avec autorisation d'accès *lecture seule* approuvée ; jamais de clé en dépôt ou logs.
6. **GO opérateur M4 distinct**, après prévol administrateur et recette : un push `main` doit déclencher seulement CI locale Forgejo ; branche/PR doivent rester sans job ; aucun déploiement Fedora/OVH ni GitHub Actions.

Les points 2–6 demandent revue Max/Sol et, pour les secrets, permissions,
comptes ou accès CI, **autorisation opérateur** selon gouvernance du projet.

## Outil de preuve statique sans dépendance YAML

`scripts/m4-forgejo-static-policy.py` est un détecteur conservateur
conçu pour la grammaire exacte des deux versions revues, PAS un parseur YAML complet.
Il refuse les changements de trigger, garde, label, action et image sans revue,
mais aussi **tout changement d'octets** des deux workflows revus, actuellement
les *candidats en branche* pinant checkout et l'image Fedora45 de base (Core `96976935bda3b19757f7e166a5da0441e0f7708138431eed59eea68770330650`,
Agent `b79284726250ceb3073304d8d6daa5fba3a179bff035378a1bf2b9659e5f816d`).
La revue intermédiaire checkout seul utilisait Core `ee4888144068716454087a663a8a11794f329aa03bfa8f4dfe2ce05a3c94445a` et Agent `cd2b94334452f39e63dd65fb9660ce78a9b81dd86221d075c5fd36b6e4d60fdf`.
Les brouillons de la revue initiale avaient les empreintes historiques Core `28cb25b4da5db64e0e80cba66d151587a5fa9b72116dfd4144292beeb8052374` et Agent `c6a530bbc575916d0cf3db8ad71877b2e41fbd033c18bd50215874450a3c0a85`.
Cela évite qu'un nouveau job ou une commande shell non examinée échappe au
contrôle de grammaire restreinte. Toute évolution des YAML devra être soumise
à une **nouvelle revue** avant d'actualiser ces empreintes ; leur présence
ne signe pas cryptographiquement un commit Forgejo. Les **28 tests statiques et négatifs**
sont synthétiques ; le contrôle retourne toujours
`SOURCE_POLICY_PASS_ACTIVATION_BLOCKED` même lorsque la source est conforme. Aucune commande réseau, aucun token, aucun appel Git, Podman
ou Forgejo.

Exemple depuis la copie complète, **sans déclencher de CI** :

```sh
PYTHONDONTWRITEBYTECODE=1 python3 scripts/m4-forgejo-static-policy.py \
  --core ../gaudere-core-m4-checkout-20261213/.forgejo/workflows/main-ci.yml \
  --agent .forgejo/workflows/main-ci.yml
PYTHONDONTWRITEBYTECODE=1 python3 tests/m4-forgejo-static-policy-test.py
```

Les tests synthétiques du checker ne nécessitent pas l'accès au Core privé,
un runner réel, `yaml` ni aucun secret.

**Sources externes (documentation de la version prévue)** :
- https://forgejo.org/docs/v15.0/user/actions/reference/
- https://forgejo.org/docs/v15.0/admin/actions/
- https://forgejo.org/docs/v15.0/admin/actions/security/

**Décision Sol** : statuts `SOL-M4-WORKFLOW-REVIEW = source-only en cours` et
`D-M4-CI-ACTIVE = NOGO` ; aucune modification des YAML de production à ce stade.

## Addendum 13/12 — checkout figé dans les deux propositions de revue

Depuis l'atelier connecté en lecture seule, `git ls-remote https://data.forgejo.org/actions/checkout.git refs/tags/v6` a renvoyé exactement `d23441a48e516b6c34aea4fa41551a30e30af803` (re-vérifié). Le même SHA40 remplace `@v6` pour les deux brouillons **en branches de revue seulement**, avec `persist-credentials: false` conservé.

La politique est à nouveau scellée par deux SHA256 des fichiers YAML exacts. La vérification croisée des deux propositions renvoie `SOURCE_POLICY_PASS_ACTIVATION_BLOCKED`, `checkout_action_commit_pinned=true` pour Core et Agent, mais **ne valide aucun réseau, digest OCI, job isolé, secret, accès, paire de `main` ni GO**. Voir `docs/forgejo-m4-checkout-pin-review-20261213.md`.

## Addendum 13/12 — image Fedora 45 épinglée sur les branches de revue

Les deux propositions Core et Agent utilisent désormais une référence de manifeste Fedora45 amd64 : `registry.fedoraproject.org/fedora@sha256:ca742fa57dc370e20ea71d18b362d94fef383e25defe303612d5ce40ecb58160`. L'identité locale a été observée sur la VM, et le registre a renvoyé HTTP 200 avec un en-tête `Docker-Content-Digest` identique. Ce n'est **PAS** la toolchain complète utilisée en M3. DNF reste non figé, l'accès runner non attesté et CI NOGO. Détails et nouvelles empreintes dans `docs/forgejo-m4-oci-base-pin-review-20261213.md`.
