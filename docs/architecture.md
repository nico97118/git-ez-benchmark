# Architecture and isolation

`scenarios.py` validates YAML against JSON Schema and discovers self-contained
directories. `workspace.py` creates new native repositories, controls Git identity,
locale, timestamps and configuration, and implements guarded manual reset.
`execution.py` invokes a selected executable through Docker and persists evidence.
`evaluation.py` owns operation-specific Git checks and the hidden-script contract.
`qualification.py` exercises deterministic references and negative controls.
`audit.py` consumes only the pinned public audit summary with safe attribution
and retention. `metrics.py` preserves availability and complete-only populations.
`campaign.py` expands a sequential matrix; `reporting.py` accounts for all outcomes.
The CLI assembles these modules without a provider client or plugin framework.

Resolution lifecycle:

1. Allocate a unique output and workspace; execute a trusted setup or import a bundle.
2. Check clean initial state and capture branch heads, HEAD, status and unfinished state.
3. Inspect the selected image, verify executable architecture and record its SHA-256/version.
4. Apply native `ez.*` public settings; supply only the selected credential by environment.
5. Run `/opt/git-ez merge TARGET --assume-yes` or `/opt/git-ez rebase TARGET --assume-yes`.
   Pass an optional visible check as one shell-quoted `--check` command.
   Git-ez checks eligible proposals before staging and owns any retries.
   Native integrations skip this check. There is no final check after integration.
6. Enforce timeout, force container cleanup, capture final Git state/diff and
   execution-specific public audit observations. Audit failures remain distinct
   from integration and evaluation failures.
7. Preserve the native repository, including failed integration state.
8. Create a new offline evaluation container over a disposable copy, with hidden files read-only.

Only the prepared repository is writable in resolution. The selected executable
is mounted read-only at `/opt/git-ez`. There is no benchmark-root, scenario,
reference, home-directory, results, other-workspace or Docker-socket mount.
Evaluation receives a copied repository and `/evaluation` read-only, and never
receives a profile, credential, executable or network access. Even post-resolution
Git inspection runs in a container, avoiding model-created Git configuration on
the host. Containers use the host UID/GID, a read-only root, writable bounded
`/tmp`, no capabilities, no privilege escalation, init, CPU/memory/PID limits and
no privileged mode. Timeouts remove the container as well as the Docker client.
Resource overrides belong in scenario `environment` (cpus, memory, pids).

Scenario generation scripts and reference/invalid-resolution qualification scripts
are **trusted maintainer code**, run locally with an allowlisted environment and
bounded process lifetime. Review them before running third-party scenarios.
Preparation has no automatic downloads; network-declared preparation is rejected.
Network absence for these trusted host scripts is a convention, not an OS-enforced
restriction. Use bundles for self-contained imported histories. Host Git settings
and hooks are excluded; initial rerere defaults to false. Imported bundles are
trusted inputs too and must be reviewed for hidden material in all objects.

`prepare` explicitly prints NON-ISOLATED and never creates a controlled result.
Reset deletes/recreates the managed manual directory; it never repairs the old
repo with Git commands. Existing automated results are not reset or overwritten.
Workspace deletion requires an immediate child of `workspaces`, a matching marker,
and a non-symlink path. Portable `core.checkStat=minimal` / `core.trustctime=false`
settings and a fresh container-side index refresh avoid host/Linux stat-cache
differences on Docker Desktop bind mounts. These apply only to newly prepared
repositories, never as a repair of a previous execution. Symlinks escaping prepared repositories and object
alternates are rejected. Every campaign execution prepares independently.

Security limits:

- Docker does not guarantee safety against kernel/container escapes. Use a
  dedicated machine for adversarial workloads. No host disk quota is enforced;
  repositories and captured logs can consume host storage/memory.
- Resolution networking defaults to bridge, which may reach LAN and host services.
  A profile can explicitly set `network: host` to use Docker's host networking
  and reach services available through the host network. Shared-container
  networking is rejected. Use a controlled named network and firewall to
  restrict egress to the provider. Evaluation runs with `network: none`, which
  can also be set in fixture profiles. The Docker daemon remains trusted.
- Read-only test mounts prevent edits, but evaluated code can read hidden tests
  while running. They are mounted only after resolution and never returned as
  feedback to the model. Evaluation scripts isolate each behavioral check but
  run in the same container/user as generated code; this is not tamper-proof
  grading of deliberately hostile programs.
- Exact runtime credentials, common authorization strings and credential-like
  dictionary fields are redacted from logs/reports and copied journals. An exact
  credential scan includes all decompressed Git objects; contaminated repository
  artifacts are withheld rather than corrupting Git history. Encoded/transformed
  secrets cannot be guaranteed detectable. Inspect artifacts before sharing.
- Public benchmark contamination is separate from local hidden-file isolation;
  publishing scenarios does not prove their absence from training corpora.

Reproducibility: deterministic histories, executable hashes, image IDs/digests,
Git/container versions, scenario/evaluation fingerprints and effective profiles
are recorded. Model server builds, hosted-model changes, machine load and remote
provider internals are not controlled. Temperature zero is not a determinism
promise. Base image manifest and Git/build-essential versions are pinned;
transitive apt dependencies still follow Debian repositories. Retain the built
image by digest for strict future comparisons; rebuilding may differ or fail
when pinned apt versions disappear. Additional toolchains require an explicit
scenario image. Both resolution/evaluation image identities are recorded.

Reference preparation lives in `benchmark/preparation.py`; result allocation and
safe lookup live in `benchmark/storage.py`. Full campaigns resolve the entire
corpus before invoking a model. Individual runs resolve only the selected
scenario-operation and use an `individual` reference scope. They cannot
contribute to global comparison KPIs, even if that reference has only one case.
Selecting an individual scenario validates its own definition without requiring
unrelated scenarios or toolchains to be usable.

`contracts.py` versions execution and evaluation behavior; complete source hashes
remain diagnostic provenance. `outcomes.py` is the single classification policy
for process facts and mandatory evaluation checks. `compatibility.py` owns group
integrity, matrix eligibility and comparison conditions for both report paths.
`comparison.py` builds the public comparison data; `html_report.py` renders its
sections with inline styling from `report_style.py`. Neither report path invokes
Docker, an evaluator or a provider.
