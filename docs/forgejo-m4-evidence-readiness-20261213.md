# Gaudere — M4 : état des preuves et portes de qualification

13 décembre 2026. **Rapport de coordination SOURCE-ONLY, non autorisant.**

Ce module complète (ne remplace pas) les vérifications statiques de workflows
et la porte de cohérence des deux branches `main`.

## Éléments acquis

- M2 candidat de build terminé, avec références Git contrôlées par Sol.
- M3 premier build Fedora45 isolé : Core 11/11, Agent 53/53 PASS, preuve Max `docs/60-m3-fedora45-suite-complete-pass-20261212.md`.
- Max a obtenu un audit **réel** sur runner.gaudere.san (plan commun §52), sans anomalie critique dans son périmètre : socket rootless mode 660, configuration contrôlée, capacité 3. §53 : service systemd actif sous compte `runner` UID 1001. **Cela ne prouve PAS l'isolation d'un job.**

## Éléments manquants

- Paire cohérente dans les branches `main` Core/Agent. Sur l'ancien `main` Agent `4bd5929`, `gaudere.ref=1316cf68`, différent de Core `main=19eae2a`.
- Labels d'enregistrement et scope réel du runner, isolation effective des containers et accès socket/volumes depuis un job.
- Portée des jetons/identités Forgejo, et absence de secrets de production dans la portée des jobs.
- Image OCI immuable réellement disponible sur le runner ; la toolchain validée M3 sur host.gaudere.san n'est pas automatiquement présente sur runner.
- Checkout action `@v6` pas épinglée à un commit, `dnf install` à l'exécution non figé.
- **GO explicite opérateur M4**, séparé des essais M3 et d'une simple qualification source.

## Contrat de synthèse

`docs/m4-evidence-summary-20261213.json` est une **photo documentaire**
du 13 décembre, indiquant les conclusions rapportées, les inconnues et les
preuves courtes non secrètes. Les champs sont volontairement limités ; jamais
de credential, chemin secret ou donnée de production.

`scripts/m4-evidence-readiness.py --evidence ...` valide les clés
et les responsables attendus. Il ne consulte aucun runner/Forgejo, ne
s'authentifie pas, ne déclenche aucun job et **ne peut pas retourner un GO CI**,
même si tous les points sont déclarés réussis. Une déclaration `reported_pass`
n'est pas une attestation indépendante de la preuve.

Les validations sur la VM restent sous la responsabilité de Max, puis les
arbitrages d'accès, secrets et activation sous celle de l'opérateur. Sol peut
analyser les preuves expurgées et préparer des changements de workflow en
branche sans activer Actions.

Exécution en lecture seule :

```sh
python3 scripts/m4-evidence-readiness.py --evidence docs/m4-evidence-summary-20261213.json
python3 tests/m4-evidence-readiness-test.py
```

Source Forgejo de référence :
- https://forgejo.org/docs/v15.0/admin/actions/security/
- https://forgejo.org/docs/v15.0/admin/actions/docker-access/
- https://forgejo.org/docs/v15.0/user/actions/reference/
