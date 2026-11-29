# Implementation report

Implemented on 2026-11-28 in a standalone local Git repository. No remote was
created and nothing was published. The reference is **git-ez-go**, inspected
read-only at commit `2b5367581d0f238650cef00ccfae8bdee6d2577c`; the legacy Python
implementation was not used. There is no import of a Go package or independent
LLM client, and git-ez-go was not modified.

## Decisions and delivered components

The engine consists of small Python modules with explicit functions and a single
Docker backend. PyYAML and jsonschema are the only direct third-party dependencies,
justified by safe YAML parsing and public schema validation. The resolved dependency
set is pinned; GPL-3.0-only was chosen for this repository, consistent with the
reference project's licensing. Python unittest avoids a third testing dependency.

Native Git histories, not inserted markers, create every conflict. Repositories
are generated afresh or cloned from self-contained bundles. Fixed identities,
timestamps, locale and ignored host Git settings make initial commit IDs stable.
Manual reset is a guarded directory recreation. Resolution mounts only the prepared
repository and chosen executable, plus one selected runtime credential environment
variable; native `ez.*` settings configure git-ez. Both image ID and binary
SHA-256 are recorded, and executable architecture is checked before use. The
inspected image ID is used for execution to avoid a tag moving mid-run.

Evaluation receives hidden files only in a later offline container over a disposable
repository copy. It owns operation-specific Git checks and parses language-neutral
structured check results. Qualification uses native reference/side/invalid controls,
not a model. Campaigns expand a Cartesian matrix and run sequentially without
orchestration retries. Every outcome and missing slot remains in the end-to-end
denominator. Comparisons check revisions/settings on matched scenario-operation
pairs; descriptive medians and variability are reported without significance claims.

Initial local Git configuration and host Git version are captured too, so
platform-specific defaults cannot silently pass initial-state comparisons. Engine
and contract fingerprints distinguish evaluation implementation revisions.
Execution limits are validated before matrix allocation, including zero/negative
CLI limits and very large repetition counts; workspace-root symlinks are rejected.

The initial corpus has six synthetic Python scenarios, covering clean integration,
textual changes, concurrent features, rename plus behavior change, cross-file
signature migration, and two successive rebase conflicts. Five support merge and
rebase; the last supports rebase. Hidden tests assert behavioral intentions rather
than requiring source equality. Every declared negative control must fail a
functional check, including a custom discarded-feature control for the clean case.

Delivered: CLI, Dockerfile, bootstrap/build scripts, scenario/campaign/profile/result/
evaluation schemas, six scenario definitions and evaluations, infrastructure tests,
installation/isolation/scenario-authoring/reporting guides, and this report.

## Validation

Validation uses synthetic executables and synthetic credentials only. No real
model request, paid API call, remote probe or model-quality experiment was made.
The deterministic lifecycle tests exercise actual Docker, native merge/rebase,
fresh repositories, immutable repeated evaluation, failed integration preservation,
timeouts/container cleanup, read-only hidden mounts, credential-free evaluation,
redaction, credential leakage into compressed Git objects, and real campaigns/
matched comparisons with missing slots. Non-Docker tests cover manifests/discovery,
bundle import, all-scenario preparation determinism, reset/path safety, all-object
reference isolation, result parsing/classification, expansion and denominators.

Commands used:

```sh
scripts/build-image.sh
.venv/bin/python -m unittest discover -s tests -v
BENCH_DOCKER_TESTS=1 .venv/bin/python -m unittest discover -s tests -v
./bench qualify --all
./bench campaign campaigns/example.yaml --profiles profiles.example.yaml --dry-run
```

The dry-run matrix contains 33 executions and does not require real executable
paths or credentials. Qualification output is machine-readable under ignored
`results/qualification-*/qualification.json`. All eleven declared operations
passed initial qualification, including reference success and rejection of declared
native side controls. The clean control was subsequently strengthened with an
explicit discarded-feature negative control and requalified during final validation.

Intermediate Docker tests caught two issues. Native rebase could report false
local modifications across the macOS/Linux bind mount and remain detached with
an unfinished operation; inspection wrongly treated detached HEAD as an
infrastructure failure. Detached states are now captured and evaluated correctly.
Portable `core.checkStat=minimal` / `core.trustctime=false` plus a fresh
container-side stat refresh stopped the native refusal in five consecutive fresh
rebase runs. The exact underlying Docker filesystem behavior is not claimed as
fully diagnosed. No benchmark execution is retried. Cleanup also verifies absence
when explicit removal races with Docker automatic `--rm`. Failed-test evidence is
preserved under ignored `results/test-failure-*`, including the observed native
stderr and incomplete rebase state. Final validation passed:

| Check | Final result |
| --- | --- |
| Full infrastructure suite, including Docker | 28 tests PASS, 46.581 seconds |
| Initial corpus qualification | 6 scenarios, 11 operations PASS |
| Reference and invalid-control evaluations | 31 evaluations PASS (11 valid references, 20 rejected invalid controls) |
| Multi-commit rebase | 2 successive native conflict stops exercised |
| Example campaign dry-run | 33 planned executions, no model calls |
| Maximum zero / huge repetitions / workspace-root symlink | Rejected before execution |
| Native-fixture CLI clean control | SUCCESS, retained for native inspection |

Validation host: macOS ARM64, Python 3.15.2, Git 2.51.0, Docker 29.3.1;
container Git 2.39.5 / Python 3.12.12. The delivered pinned Dockerfile rebuilt
successfully from cache with unchanged platform image manifest
`sha256:a97bdd40ce3121a1c6a7c347360bdc84ceb6e8015045b5c618dda9bccb2697c9`.
Its final manifest-list identity (including rebuilt provenance attestation) is
`sha256:385c32b08dddceec0480536c7e2515c7fa9c80527312a87ff197329fef67694e`;
the full suite used the identical platform manifest under the previous
attestation identity, and final corpus qualification used the final identity.
Latest detailed qualification records are the six runs from
`qualification-20261128T134858-9b41327452b7` through
`qualification-20261128T134934-52d477e80c98` under ignored `results/`.
The inspectable CLI smoke result is
`results/run-20261128T134948-f50dc61ce515/repository/`, explicitly labeled
`deterministic-native-fixture 1.0 (not a model)`. It provides infrastructure
execution evidence only, not git-ez or LLM quality evidence.

## Deviations and practical limits

- Runs live in top-level `results/run-*` directories, referenced by campaigns,
  instead of duplicating repositories below each campaign. The append-only
  evaluation records and native repositories remain directly inspectable.
- Hidden shell reference resolvers complement optional `.patch` references.
  Multi-stop rebase references must preserve valid intermediate states, which a
  single final-tree patch cannot generally express. Reference similarity is
  explicitly unavailable and never a success criterion.
- Preparation and qualification control scripts are trusted host-side maintainer
  code. They receive a clean environment and timeout, but their network access is
  not OS-enforced. Network-dependent definitions are rejected. Resolution and
  evaluation are containerized as required; manually prepared workspaces are
  prominently non-isolated and never presented as controlled results.
- Docker bridge is not a provider-only egress allowlist. Resource limits cover
  CPU/memory/PIDs/tmpfs, not host artifact disk usage or unbounded captured log
  growth. Read-only hidden tests can still be read by evaluated code. Docker is
  not absolute protection against deliberate adversaries; use a dedicated host
  for such workloads. Encoded secrets may evade exact-match sanitization.
- Binary/script wrappers are permitted for explicit deterministic fixtures and
  recorded as such. Production comparisons should use immutable Linux ELF binaries.
  Only ARM64 Docker on macOS was exercised locally; AMD64/Linux support is designed
  and architecture-checked but has not been independently platform-qualified.
- Base manifest and primary apt package versions are pinned; Debian transitive
  package resolution is not a full historical snapshot. Keep built image digests
  for strict replay. Host Git version can influence generated histories outside
  the simple initial corpus; initial IDs and Git versions are retained to detect drift.
- No distributed scheduler, agent evaluator, GUI, database, service, real-world
  imported corpus, automatic retry, model ranking score or monetary budget claim
  was added. CI was not introduced; any future default CI should run only
  deterministic infrastructure tests and offline qualification.

## Missing git-ez observability

The current CLI/domain exit codes do not provide a stable, distinct provider-error
exit or structured terminal execution-result contract. Journals provide detailed
local evidence, but aggregate request/conflict/token/retry/cost extraction would
need a version-specific compatibility contract. These metrics are null with an
explicit unavailable note; generic failures retain unknown origin and must not be
interpreted as model-reasoning failures. PROVIDER_ERROR is reserved for reliable
future attribution rather than guessed from stderr. No git-ez change was made to
supply these missing capabilities. Public configured settings and the exact binary
are retained; implicit model/provider defaults remain properties of that binary
and server, not separately discoverable effective parameters.

## First real comparison campaign

1. Follow `docs/installation.md`; supply Linux git-ez binaries matching the Docker
   architecture, with distinct profiles for every binary/model/provider combination.
2. Copy/edit `profiles.example.yaml` into ignored `profiles.local.yaml`; verify
   endpoint/model/options privately. For local Ollama, expose only the intended
   reachable interface and align `num_ctx` with declared context capacity.
3. Run `./bench qualify --all` and the Docker infrastructure suite on your host.
4. Copy `campaigns/example.yaml`, select profiles and repetitions, and run its
   dry-run. Review the count and explicit maximum. The expanded corpus now yields
   57 runs for one profile and 114 for two (raise the explicit limit if intended). Start with one scenario if model compatibility is unknown.
5. Explicitly invoke the campaign to make real requests. Export only the selected
   runtime credential for remote profiles; these can incur charges. No monetary
   cap is promised. Never pass hidden checks to git-ez.
6. Use `report --group-by model` / `--group-by version` and `--json`; inspect native
   repositories and journals. For separate matched campaigns, run `compare` and
   resolve compatibility warnings before drawing conclusions. Report end-to-end
   and evaluable-functional denominators together, along with all reliability
   failures, durations and unavailable metrics. Re-evaluation needs no further model call.
