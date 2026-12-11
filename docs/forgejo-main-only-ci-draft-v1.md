# Forgejo main-only CI — source-only draft (Max + Sol review)

11/12/2026. **NOT ACTIVATED. NOT PUSHED.** This draft is not proof of any
runner being online, a successful CI job, or artifact compatibility.

## Rule

GitHub repositories `gaudere`, `gaudere-agent`, `gaudere-portal`,
`gaudere-infra` are passive main-only mirrors; GitHub Actions disabled
per operator. The only approved CI trigger is a Forgejo `push` to `main`
(including the publication of a merged branch). Branch pushes, PR,
schedules, dispatch and provider calls must not execute CI. No automatic
Fedora or OVH deployment.

## Two draft workflows

- Core: `gaudere/.forgejo/workflows/main-ci.yml`: one Fedora 45 container
  job builds and runs Core `make check`, no deploy.
- Agent: `gaudere-agent/.forgejo/workflows/main-ci.yml`: one Fedora 45
  container job runs **offline** Python tests for M2 source-pair and ELF
  ABI evidence. It does NOT run the full Agent C++ integration suite or
  compile Agent and Core together. No deploy.
- Both define exactly `on.push.branches: [main]`, plus
  `if: forgejo.ref == 'refs/heads/main'`, to explicitly restrict jobs
  to main only; no other events. They use a Forgejo-hosted checkout
  action and `persist-credentials: false`.
- Both use the **proposed** `runs-on: gaudere-fedora45` label, which is
  intentionally not assumed to be configured. Max must verify its
  existence and safe mapping to the intended local rootless Podman
  runner, together with the OCI storage graphroot, SELinux, network and
  volume isolation. The runner must not mount production state/secrets.
- Fedora 45 is the currently observed physical host target, not a
  permanent pin. Replace it when Fedora upgrades, after a preview
  build/test and an explicit version/digest review. Production distro
  is not updated by CI.
- The full Agent build depends on Core revision
  `19eae2a06ce14a2045efb809ff525092315bcfbc`, now explicitly
  recorded in the unpushed Agent `gaudere.ref` change. Forgejo's
  automatic workflow token is repo-scoped, so a private Core checkout
  from an Agent job needs its own **approved** read-only cross-repo
  mechanism. Do not copy tokens into Git, Drive, or logs.

## Admin validation gate, before any push of these files

1. Max verifies that only `.forgejo/workflows` are selected when that
   directory exists, and the 94 historical Agent `.github/workflows`
   files are **not executed**, using the current Forgejo v15.0 release
   and actual server configuration.
2. Admin reads real runner online state, labels, scope, capacity, and
   container executor isolation. Record only non-sensitive evidence.
3. Match `gaudere-fedora45` to an approved runner label or replace it
   with the real local label. Verify the Fedora 45 image provenance,
   action checkout compatibility and outbound network requirements.
4. Verify M0/M1 build storage rootless configuration on
   `host.gaudere.san`; runner.gaudere.san is a **different VM**.
   A successful build on runner does not itself configure host VM
   storage or prove compatibility on the physical Fedora target.
5. Protect a full main push with checks that every workflow only
   listens to `push/main` and that no legacy workflow is loaded.
   CI jobs must not access the current TaskStore, B10 or production
   Fedora state. `FORGEJO_TOKEN` is created automatically and may
   carry write permissions, so use trusted `main` only and never
   print env/secrets.
6. On the next real feature commit after an approved GO, capture one
   Forgejo run ID, host/label, SHA, job result and evidence of the
   absence of any GitHub Actions run at that SHA. Confirm main mirror
   SHA equality. Tests on worker branches and PRs must **not run**.

## Offline local checks already run

The two files were checked by a restricted static audit for one
`on.push.branches: main` trigger and absent alternative triggers,
`if` guard and non-persistent checkout. This is not a full YAML parser
and not a Forgejo CI runtime test.

Existing source-only M2 pair preflight: 10/10 tests PASS in workspace;
Fedora ABI preflight: 10/10 PASS; full Fedora image/runner tests are
**pending**.

Official reference:
https://forgejo.org/docs/v15.0/user/actions/basic-concepts/
https://forgejo.org/docs/v15.0/user/actions/reference/
