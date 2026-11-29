# Audit metrics integration report

Implemented 2026-11-29 on **feature/audit-metrics-integration**, based on benchmark
`main` at `a85239c`. The implementation commit is recorded below by the delivery
documentation follow-up. No merge, push, remote creation or real model campaign
is part of this delivery.

## Authoritative source and qualification identity

| Item | Pinned value |
| --- | --- |
| Source repository | https://github.com/nico97118/git-ez-go |
| Inspected main commit | `c96500756e4aa3454798c4fb6423c32593a80e52` |
| Public artifact | `<common Git directory>/ez/runs/ID/run.json`, `execution_summary` |
| Outer / public versions | 4 / 1 |
| Schema source | `docs/audit/execution-summary-v1.schema.json` at that commit |
| Vendored schema SHA-256 | `8c2944ce21de95ff8759a0cde610c678c3da622b3dfdcba93a4ed0757cf070d3` |
| Qualified executable SHA-256 | `cec8e2998d43d0175cc228e59f28cad7aa1990825df37335ce976df256c76d17` |
| Qualified target | Linux ARM64, CGO disabled |
| Linked version | `git-ez 0.1.0-audit-c965007` |
| Build toolchain | Go 1.27.4, darwin/arm64 host |
| Docker image | `git-ez-benchmark:1` |
| Image identity | `sha256:385c32b08dddceec0480536c7e2515c7fa9c80527312a87ff197329fef67694e` |
| Container Git | 2.39.5 |

Main was fetched into an isolated temporary bare clone and that exact commit
exported to a temporary source directory. The schema, documentation, summary
implementation, existing journal discovery, provider tests, audit qualification
script and build script were inspected there. Schema bytes were compared against
`git show COMMIT:PATH`. Its native data/retention semantics, not the historical
implementation report, define this integration. The existing production checkout
was neither switched nor modified. No legacy Python git-ez code was used.

Compilation reused the pinned source's **existing** `scripts/build.py`, including
its all-package build and linked-module evidence, with `--target linux/arm64` and
`--version 0.1.0-audit-c965007`. Source and schema come from the same commit.
The binary hash in build evidence was checked against the executed file. Private
build evidence is under ignored `local/audit-qualification/{build,provenance}.json`.
No new production build system or Go package dependency was introduced.

## Initial architecture assessment and decisions

The existing runner already supplied exclusive fresh repositories, a selected
Linux executable, native `ez.*` profiles, external process duration/exit/timeout,
Git-state capture, retained journals and independent hidden evaluation. Its
journals were copied without execution-specific attribution, internal metrics
were null, and provider failure attribution was unavailable. Reporting already
had planned/missing denominators, grouping and revision compatibility checks.

Those mechanisms were retained. The focused additions are:

- `audit.py`: native common-directory snapshot, safe new-run discovery/retention,
  vendored public schema validation, allowlisted normalized summary, observation
  states/diagnostics, and an offline append-only historical import.
- `metrics.py`: public metric mapping, field-specific coverage, complete-only
  statistics, structured failure origin, independent integration completion and
  compatible repetition-paired resource comparisons.
- Runner: snapshot immediately before execution; import after container cleanup
  while the persistent repository bind mount still exists; preserve observations
  before moving the repository. No git-ez arguments, provider behavior or hidden
  test feedback were changed. Collection errors cannot fail a valid integration.
- Evaluation/reporting: retain external process/application/Git/functional/audit
  observations separately; refine nonzero exit classification only from reliable
  structured evidence; keep consistency diagnostics and original outcomes.
- CLI: `import-audit RUN_ID` appends an import without invoking a binary, Docker,
  model or evaluation. Reporting uses its latest pointer without altering history.
- Schemas: optional `resolution.audit` in result v1 and a normalized audit
  observation schema. The original public schema is vendored verbatim with
  provenance. Existing profiles, campaign schemas and functional scenarios/tests
  remain unchanged; `campaigns/audit-smoke.yaml` plans one functional merge.

There is no new provider client, event reconstruction, terminal-text parser,
database, service, scheduler, pricing table, score or ranking. The original
Docker isolation boundary and credential controls are retained. No production
Python dependency was added.

## Public metric mapping and availability

The complete mapping table is in
[Audit observations and metrics](audit-observability.md#definitions-and-mapping),
including source fields, observation semantics, availability, aggregation and
limitations for every supported family. Important boundaries:

- Encounter/file counts describe observed unmerged-index stops. Repeated files
  at a later stop count again. Exact rerere/manual/native conflict totals remain
  unavailable. Assisted completion is not credited merely for acceptance.
- Resolver entries, requested retry/revision transitions and proposal counters
  remain separate; overlapping automatic/validation revisions are never summed.
- Configured executable checks and narrow decision validation remain distinct
  from independent hidden validity/functional checks.
- Top-level generation and observed Genkit actions are distinct, neither an
  exact provider HTTP request counter. Failed action usage may be lost upstream.
- Token status/value/contributing-calls are preserved per field; zero is not
  null. Complete distributions exclude partial subtotals, which are shown
  separately. Provider total tokens are never recomputed, and cache/reasoning
  categories are never added a second time.
- Configured model IDs/capacity differ from observed action IDs; no routed backend
  identity, temperature/seed or effective server configuration is inferred.
- Wall time, application invocation time, cumulative model time and evaluation
  process time remain separate. Model spans may overlap and exceed wall time;
  subtraction is not used to invent Git execution time.
- Provider cost/currency/source, HTTP requests and provider retry counts remain
  unavailable. Local endpoints do not establish zero billing or a hard budget.

Metrics expose complete/partial/unavailable/not-applicable coverage across all
planned runs. Complete-only distributions include both successful and failed
benchmark outcomes, with separate complete subsets; partial resource consumption
is still retained as a subtotal. Medians/means/range/population variability always
include sample counts. Derived efficiency ratios use complete numerator and
nonzero complete denominator per execution, with their own coverage.

## Classification and comparison

Primary categories remain compatible. A consistent public provider failure now
becomes PROVIDER_ERROR; configuration/internal attribution maps to
INFRASTRUCTURE_ERROR. Resolution, native Git, configured validation, interruption
and unknown failed invocations use RESOLUTION_FAILED with distinct structured
origin counts. External timeout/Docker cleanup failures retain precedence. A
successful exit still requires independently verified Git completion and passing
mandatory functional checks. A failed post-integration check may coexist with
passing Git/hidden checks. Missing/invalid audit evidence never turns correctness
into a model failure. Unknown causes are not guessed from stderr.

Disagreements in reported exit/operation/completion/configured model and external evidence remain
explicit diagnostics; raw application outcome is preserved. Existing historical
evaluations are never edited. A current report can refine attribution after an
append-only import and retains `original_status` for traceability.

Comparisons preserve the existing scenario, initial Git/config/version,
evaluation, engine, operation, image and relevant profile compatibility checks.
Paired internal metrics additionally require compatible supported audit semantics
and complete values on both sides. Pairing uses repetition slots within each
scenario-operation; missing repetitions never shift later matches. Several
profiles per side withhold ambiguous pair metrics rather than select one.
Coverage differences remain visible, including complete-vs-partial token fields.
Audit availability is not a model-quality verdict and does not remove reliability
failures from denominators. No significance or winning-model conclusion is made.

## Deterministic and Docker qualification

Final combined command:

```sh
BENCH_DOCKER_TESTS=1 \
BENCH_AUDIT_BINARY="$PWD/local/audit-qualification/bin/git-ez-linux-arm64" \
.venv/bin/python -m unittest discover -s tests -v
```

**PASS: 54 tests, no skips, 95.466 seconds.** This includes all existing
infrastructure/Docker regressions, 19 new focused audit/metric tests, an additional
Docker collection-failure regression, and six actual-binary qualification cases.
Earlier deterministic-only and Docker-only runs passed as well. No failing result
was hidden behind a retry, and no benchmark execution has an orchestration retry.

Coverage includes all observation states, stale/ambiguous IDs, schema/semantic
validation, known zero and per-field partial coverage, unknown fields, bounds,
symlinks/hard links/special files, credential redaction, retained raw copies,
failed-execution resources, mismatched exits, native-only no-audit success,
complete-only distributions, zero denominators, matched missing repetitions and
historical append-only reimport. Existing tests confirm hidden evaluation mount
isolation, no evaluator credentials, timeout cleanup, deterministic repositories,
functional evaluation independence and confidential Git-object withholding.

Actual binary qualification used a small standard-library scripted HTTP endpoint
adapted from the pinned git-ez-go test protocol, not a model/client or an event
emulator. It supplies deterministic tool calls/usage to the real executable:

| Case | Observed result |
| --- | --- |
| Clean native merge | SUCCESS, missing audit, 0 fixture requests; benchmark usage unavailable |
| Assisted merge | SUCCESS, valid v1 summary, 1 resolver entry / 3 model actions / 30 complete input tokens |
| Failed assistance | PROVIDER_ERROR, valid summary, 2 observed actions / 1 failed action / partial input subtotal 10 from 1 action |
| Missing verified resolution | RESOLUTION_FAILED, valid summary; independent Git/functional checks fail |
| Multi-stop rebase | SUCCESS, one invocation audit with 2 encounters / 2 confirmed assisted stops / 2 resolver entries / 6 model actions |
| Mixed campaign | 4/4 completed, 3 SUCCESS + 1 PROVIDER_ERROR; 2 valid audits + 2 legitimate missing audits; input coverage 1 complete / 1 partial / 2 unavailable |

Nine actual-binary benchmark executions were performed by those six cases (the
campaign contains four). All received independent hidden evaluation and persisted
native repositories. All summary schemas/executable identities trace to the same
pinned source revision. These are deterministic integration observations, **not
real-model quality or production billing evidence**. Real model requests and paid
requests were both **zero**. AMD64/native Linux host behavior was not independently
qualified; the exercised environment was macOS ARM64 with Linux ARM64 Docker.

Detailed retained qualification:
`results/audit-qualification-20261129T034840-2ab843c8852c/qualification.json`.
Mixed campaign: `campaign-20261129T034840-b1dc09c91a1b`.
The multi-stop successful run is `run-20261129T034901-cb0f59c63711`.
A CLI `import-audit` on that run verified that resolution JSON, original metadata
and evaluation pointer hashes stayed unchanged. All actual-binary metadata passed
the result schema; copied run.json bytes matched retained repository originals.
Schema bytes were verified against the pinned Git object. `git diff --check`
passed, scenario/hidden-test files were unchanged, and git-ez-go remained clean.

Representative [terminal report](examples/audit-report.txt) and
[JSON excerpt](examples/audit-report.json) show fixture results and coverage.
The first real one-execution smoke dry-run passed without a model call.

## Compatibility, security and limitations

Existing result schema version 1 remains readable. Old binaries and native-only
runs retain unavailable internal metrics, external duration and independent
outcomes. The importer never needs a git-ez-go checkout/network schema service.
Historical imports append a versioned record, reusing original attribution when
available; several candidates without an original snapshot remain ambiguous.
No original audit or evaluation is overwritten.

Public reports ignore extra audit fields. Detailed audit evidence remains local,
ignored and confidential; exact credentials are sanitized according to existing
policy, which does not guarantee detection of encoded secrets. No-follow reads
reject unrelated host paths, links and special files. Collection bounds are
explicit and failures diagnostic. Source/model-generated code remains subject
to Docker's documented limits, shared writable audits are not authenticated
proof, and provider networking remains bridge networking rather than a host/domain
allowlist. Optional qualification briefly exposes a synthetic HTTP fixture on a
host interface reachable by Docker; it has no credentials or upstream client.
Trusted preparation/reference scripts still run on the host as before.

No substantial architectural deviation was needed. The small extra CLI import
command reuses the existing append-only result policy, not a migration framework.
Original evidence is byte-preserved only where confidentiality sanitization makes
no changes; existing binary-artifact omission is retained. Container resources
are cleaned first while the audit-bearing repository mount remains available,
and collection precedes moving/removing that persistent workspace. Conflicting
or incomplete evidence is never converted into invented final metrics.

Current public limitations remain intentional: missing native/early audits,
non-exhaustive native conflict observations, unavailable exact rerere/manual
origins, HTTP/provider retries, backend identity, per-model usage breakdown,
zero-vs-absent upstream token ambiguity, lost failed-call usage, and unsupported
billing metadata. Explicit request options/seeds remain in the benchmark profile,
not in the public audit. No git-ez change was requested to expand persistence or
observability. No corpus extension, weighted score, real campaign, merge or
publication was performed.

## First real comparison and schema updates

Follow [First real model smoke campaign](first-audit-campaign.md) for exact build,
profile, Ollama connectivity, one-run dry-run/invocation, artifact inspection,
eleven-run initial corpus and matched local/OpenRouter comparison commands.
`campaigns/audit-smoke.yaml` is prepared but **not executed against a real model**.
Remote invocations require explicit maintainer authorization; credentials belong
only in the selected runtime environment, and no monetary cap is promised.

For future schemas, follow the vendored README: inspect a pinned upstream main
revision, replace the public schema verbatim, record commit/fingerprint, update
allowlisted semantics/fixtures, and qualify the matching binary. Unsupported
public versions and malformed metrics remain explicit unavailable observations.
