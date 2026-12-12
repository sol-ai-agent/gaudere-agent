# Fedora VM build-to-runtime contract (source-only, v1)

Status: **design + offline ELF-evidence tool**, not a deployment mechanism.
Owner: Sol (Core/Agent); Max (Fedora/host infrastructure); Dev (MCO/portal).
Related migration plan: [Gaudere joint inventory and migration](https://docs.google.com/document/d/1d31mV3HSimZKLhdaw83CclE7yopaPnnhRb2RGNbBfcY/edit), lot L07 and L04.

## Placement

- **Fedora physical** retains the Gaudere production runtime, its mutable state and the
  RTX 4090, until a separately authorized decision changes a particular service.
- **host.gaudere.san (AlmaLinux)** hosts *isolated* source checkouts and Fedora
  OCI build containers. Its AlmaLinux host libraries are **not** the build ABI.
- **Forgejo** is the canonical source. Agent/Core commits must be recorded
  independently and compared with the relevant pinned dependency revision.
- **runner.gaudere.san** supplies CI when enabled; mere runner registration
  does not prove CI results. GitHub is a replica, not a second publishing action.
- The OVH portal may display **sanitized**, dated evidence. It is not a
  client of the private network and must never receive secrets or live DB files.

## Source graph and state ownership

```text
Agent main (--state PATH)
  -> StateLock(PATH.lock): flock(LOCK_EX|LOCK_NB)
  -> Core ActionStore / SQLite TaskStore / WakeIntentStore / BudgetStore
  -> Core work::Runtime (recover, submit, start, finish, drain)
  -> Agent WorkController -> TaskDispatcher -> TaskExecutor -> handlers
  -> external provider adapters / local model and sidecars (audit separately)
```

Core work::Runtime uses TaskStore::insert_if_absent for atomic **submission**
uniqueness. This is not a full multi-writer task scheduler:
TaskStore::find_pending_for does not atomically claim a task.
The Agent's `flock` works only for clients sharing the same lock file on a
compatible filesystem. It does not fence two copies of a database, B10 external
pollers or a future cross-host V1→V2 cutover. A production relocation must
therefore prove one owner of every mutable store and at most one executor per
work queue. Backups must account for SQLite database, WAL and SHM consistently,
and must be *restored and tested* out of production before promotion.

The version-controlled Quadlet in
`deploy/quadlet/gaudere-agent.container` uses `Network=none` and mounts
`%h/.local/share/gaudere/state` into `/var/lib/gaudere`.
This **describes source configuration only**; Max must inventory the effective
units, host mount paths, UID and running processes before any operation.

## Build protocol — future, requires technical GO for VM provisioning

1. Confirm Fedora `VERSION_ID` on the **physical** system, release/CPU
   architecture, and intended target release for a future upgrade.
   Never assume it equals the Fedora image tag found in source.
2. Select a Fedora builder based on that release, using a reviewed image and
   actual OCI digest. Rebuild/test images on Fedora security updates; pin the
   **digest of each individual build**, not Fedora's lifetime version.
3. Build from verified Forgejo commits, in isolated **non-production**
   directories on the designated VM container LV. Existing
   `Containerfile.fedora44-build` and `scripts/run-fedora44-build.sh`
   remain legacy Fedora-44-specific code; their presence proves neither
   compatibility with the current Fedora host nor VM readiness.
4. Record Core SHA, Agent SHA, Fedora release, container image digest,
   toolchain versions, `pkg-config` dependency versions and test results.
   Run Core and Agent unit/integration suites *against synthetic state*.
   Never bind-mount Fedora production state into a test container.
5. Produce versioned, immutable binary artifacts. Inspect every executable
   and shared object **without loading or executing it**, using
   `scripts/fedora-runtime-abi-preflight.py`.
6. Compare the resulting **NEEDED** libraries, symbol-version requirements,
   CPU architecture, ELF interpreter and RPATH/RUNPATH to the target
   Fedora environment. A manifest **cannot by itself prove** runtime
   compatibility or the safety of a deployment.
7. Validate in isolated Fedora-target tests (including restart/crash tests,
   no shared production state), obtain approvals, then deploy only under a
   separate explicit GO with backup, single-owner cutover and rollback.
8. For each Fedora version upgrade: prepare a separate target-version image,
   run a preview build/test, upgrade Fedora under its own maintenance plan,
   then rebuild against the *new actual release*. Keep prior manifests for
   traceability. There is **no permanent Fedora version freeze**.

## Offline ELF preflight usage

Prerequisites: Python 3 and `readelf` (binutils). This does **not** require
root, Fedora, GPU, a container engine, network access or production data.

```sh
python3 scripts/fedora-runtime-abi-preflight.py \
  --target-fedora 45 \
  --core-sha <full-40-hex-git-sha> \
  --agent-sha <full-40-hex-git-sha> \
  --image-digest sha256:<64-hex-digits> \
  /path/to/isolated/build/gaudere-agent \
  > /path/to/isolated/build/abi-evidence.json

python3 tests/fedora-runtime-abi-preflight-test.py
```

Here, 45 is only an example: provide the release **actually intended** by
the build. Obtain image digest independently from OCI tooling; the program
validates its shape but does not check it against an image registry. File
hashes are computed from the inspected artifacts. A JSON
`target.runtime_verified=false` and
`build_image.digest_verified_by_this_tool=false` are intentional safety
boundaries. It reports private binaries by filename, not absolute path.

The program uses `readelf`, **not** `ldd`, `dlopen`, `exec` or the binaries
themselves. The report lists external symbol requirements from
`.gnu.version_r`, not symbol versions provided by the binary. The report
is not a signing system, dependency resolver or deployment authorizer.
Do not place raw state, credentials or sensitive filesystem paths into
published evidence.

## M2 source-pair preflight (offline, no repository modification)

Before any Fedora build, select explicit 40-hex commit SHAs for the Core and
Agent clones and confirm a **clean**, exact source pair using:

```sh
python3 scripts/m2-source-pair-preflight.py \
  --core /path/to/clean/forgejo-core-clone \
  --agent /path/to/clean/forgejo-agent-clone \
  --core-sha <verified-core-commit-sha> \
  --agent-sha <verified-agent-commit-sha>
python3 tests/m2-source-pair-preflight-test.py
```

This preflight fails if an Agent's version-controlled `gaudere.ref` differs
from the selected Core SHA. On 11 December 2026 the Agent originally pinned
Core `1316cf68db93e4c91a7bd79fbd289b8f382f8659`, which predates the
`TaskInsertResult` / `insert_if_absent` interface used by the current Agent
unit-test doubles. The pinned source reference was therefore updated, in a
separate source-only change, to the verified Forgejo Core main commit
`19eae2a06ce14a2045efb809ff525092315bcfbc`.
This change is necessary for source compatibility but **does not** by itself
prove full compilation, Fedora ABI compatibility or deployment readiness.
Qualify the complete pinned pair inside the isolated Fedora builder before
any promotion.
The report explicitly marks Forgejo remote verification, runtime tests and
production deployment as **not proven**. Compare remotes/SHAs through an
authenticated, pinned SSH channel separately; do not assume matching local
files are identical to Forgejo canonical main.

## M2 deterministic tracked-source snapshot (offline, optional)

When Max has installed the approved source directories on the VM, produce a
repeatable **private** pair of tracked Git archives for an isolated build.
Neither repository should be exported from a working tree with changes:

```sh
# Run as the unprivileged source/build owner, never as root.
# output-dir must already exist and be EMPTY, on the approved build-work LV.
python3 scripts/m2-source-snapshot.py \
  --core /approved/path/to/clean-core-clone \
  --agent /approved/path/to/clean-agent-clone \
  --core-sha <verified-full-40-character-core-sha> \
  --agent-sha <verified-full-40-character-agent-sha> \
  --output-dir /approved/build-work/empty-snapshot-directory
python3 tests/m2-source-snapshot-test.py
```

This exporter invokes the existing M2 pair preflight and **refuses** a dirty
checkout, mismatched SHA or Agent `gaudere.ref`, tracked symlinks/submodules,
non-empty destination, or a destination under either source checkout. It
writes only tracked Git objects (`git archive`) into private source tarballs;
ignored/untracked local state is never included. SHA-256, Git commit/tree SHA,
source file counts and archive sizes are placed in
`source-snapshot.json`. Git archive is deterministic for the same commit;
the manifest is written last as a completion marker.

**Security limits:** the output contains full private source code and MUST
stay on approved restricted storage; it is **not sanitized for OVH or Drive**.
The exporter does not verify remote Forgejo provenance, OCI image identity,
Fedora test results, runtime ABI or deployment authorization: all of these
flags are set to `false`. Before use, verify commits against canonical
Forgejo independently using SSH host-key pinning and account-specific
permissions. The M2 export is not a CI or release approval.

## Open L04/L07 acceptance gaps

- Max/Dev: effective Fedora release, host UID/rootful and rootless units,
  gateway/executor, Podman images, storage graphroots, GPU users, dependencies.
- Max: reviewed source/build/artefact volume placement, UID/SELinux/quotas,
  separate durable backup and a verified isolated restore.
- Sol: inspect externally spawned model/sidecar execution and real TaskStore
  ownership boundaries; run production-compatible tests only on copied or
  synthetic state, never live state.
- Max/Sol: review release-matched OCI build orchestration before executing it.
- Dev: use provenance/status with observed timestamps for the private OVH
  inventory and migration pages; avoid false live-health claims.

**Verdict:** this source-only gate improves evidence collection for L07/CP09,
but P1 inventory remains incomplete and no production or VM intervention
is authorized by this document.
