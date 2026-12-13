# GAUDERE — Sol / M4 : verrou local des sources `main` (13 décembre 2026)

**SOURCE-ONLY, offline, lecture seule. Pas de push, pas de CI, pas de GO ni d'intervention sur la machine Fedora physique.**

## Pourquoi une nouvelle porte M4 ?

La tâche **M2 « Paire Core/Agent candidate pour M3 » est terminée** : Core `19eae2a...` et Agent `722aaa7...` ont été compilés/testés dans l'atelier Fedora45 isolé (64/64 PASS). Le M2 minimal `c2fcbb1...` a passé 10/10 tests source, mais **n'est pas** le SHA Agent du build 64/64.

Le workflow **M4 sur `push/main`** nécessite en plus une paire de sources **réellement cohérente dans les deux branches main**. Le 13 décembre 2026 :

- Core `main` : `19eae2a06ce14a2045efb809ff525092315bcfbc`.
- Agent `main` : `4bd5929dfa1076cfc8f2d21067fc499d684069c8`.
- Le `gaudere.ref` versionné de ce dernier est `1316cf68db93e4c91a7bd79fbd289b8f382f8659`, incompatible avec Core `main`.

**C'est un prérequis nouveau de M4, pas une réouverture de la paire candidate M2.** Avant un vrai job, Sol+Max doivent examiner la promotion des commits sources convenus et vérifier les nouveaux HEAD sur Forgejo sans activer Actions.

## Contrôle exécutable

`scripts/m4-main-source-gate.py` accepte les deux chemins de worktrees `main` et leurs deux SHA attendus explicitement fournis. En lecture seule sans réseau, il exige :

1. deux dépôts distincts et existants, sans lien symbolique au chemin final ;
2. une branche locale `main` sur chacun (pas de feature/detached HEAD) ;
3. SHA HEAD exacts, sans pull ni référence implicite ;
4. deux worktrees propres ;
5. `gaudere.ref` **versionné** de l'Agent égal au SHA de Core.

Si tout correspond, son résultat est `MAIN_SOURCE_PAIR_MATCHES_CI_ACTIVATION_BLOCKED` : il ne déclare JAMAIS l'activation possible sur cette seule preuve. Les champs `forgejo_remote_verified=false`, `runner_qualified=false`, `ci_go_recorded=false` restent obligatoirement faux.

Exemple de commande, **à n'utiliser qu'avec les SHA d'une future paire `main` acceptée** :

```sh
python3 scripts/m4-main-source-gate.py \
  --core /chemin/clone-main/gaudere \
  --agent /chemin/clone-main/gaudere-agent \
  --core-sha SHA40_CORE_APPROUVE \
  --agent-sha SHA40_AGENT_APPROUVE
```

## Validation

- 14 tests synthétiques `tests/m4-main-source-gate-test.py` PASS : paire exacte, pin divergeant, SHA erronés, HEAD détaché, branches secondaires, changements non commités, nouveau fichier, lien symbolique, dépôt absent, SHA invalide, pin manquant.
- Sur la VM, la paire `main` actuelle doit rendre **NOGO** sans aucune mutation, la branche candidate M2 passant le prévol M2 antérieur mais **pas** cette porte main-only.
- Le contrôle Forgejo M4 antérieur reste indépendant : 20 tests de source-only static-policy PASS, mais `SOURCE_POLICY_PASS_ACTIVATION_BLOCKED`.

## Conditions toujours ouvertes

- Vérifier les références distantes `main` via SSH épinglée et conserver la traçabilité du choix d'intégration.
- Max : audit réel du runner, label, périmètre, isolation Podman, configuration et scopes de tokens, sans divulgation de secrets.
- Image OCI accessible au runner **par digest vérifié**, action checkout par commit immuable ; documenter les RPM et l'usage éventuel du réseau.
- Avant première activation CI : **GO spécifique opérateur M4**, séparé des GO M2/M3 et de toute autorisation de production.

L'outil **n'effectue aucun** des contrôles externes ou actions mutatives ci-dessus.
