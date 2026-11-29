# Grouped storage and model comparison implementation

Implemented on 2026-11-29. The benchmark now groups executions by corpus reference
and exact git-ez displayed version/binary SHA-256, then generates one JSON/HTML
comparison of every eligible model/configuration in that group.

## Decisions and boundaries

`benchmark/storage.py` handles canonical identities, preflight, nested persistence
and bounded result lookup. `benchmark/migration.py` imports legacy evidence using
local Git definition history and verified copies. `benchmark/comparison.py`
aggregates the persisted group; `benchmark/html_report.py` renders the same data
as standalone HTML. Existing outcome classification and availability-aware audit
metrics are reused. There is no new provider client, database or service.

Provider and model are distinct. Two models selected through OpenRouter remain
separate; variants of one model are distinct configurations. Aliases and credential
variable names do not define a configuration. Corpus-wide timeout/tool budgets,
resources, images, initial states and relevant execution/evaluation source revisions
belong to the reference. Report styling does not change that identity.

A comparative launch plans the entire corpus for every profile. Deliberate subsets
and individual debugging runs remain inspectable but do not contribute global
comparison KPI. Interrupted full plans keep their missing slots. The first
implementation accepts one executable identity per campaign; version experiments
use separate launches/groups. Cross-group comparisons are refused.

The report binds evaluations to the scenario/tests/evaluator reference instead of
following an unrelated newer evaluation. Regeneration is offline and replaces only
derived report files. Raw resolutions, native repositories and evaluation history
are preserved. Source revision exposure in git-ez-go was explicitly dropped in
favor of the displayed version and binary SHA; git-ez-go was not modified.

## Validation

Final-head command:

```sh
BENCH_DOCKER_TESTS=1 BENCH_POLYGLOT_TESTS=1 \
BENCH_AUDIT_BINARY="$PWD/local/audit-qualification/bin/git-ez-linux-arm64" \
.venv/bin/python -m unittest discover -s tests -v
```

**69 tests passed, no skips, 205.143 seconds.** The real git-ez binary was exercised
only against a scripted local endpoint. No real LLM or paid provider was called.

Coverage includes immutable identities, shared-limit checks, nested ID lookup,
macOS `/var` versus `/private/var` path aliases, path/symlink rejection, copy
verification, idempotent migration, original metadata retention, partial-run
classification, non-overwriting historical evaluations, multi-model/configuration
aggregation, missing denominators, unknown metrics, HTML escaping, offline stable
JSON/HTML generation, Docker mount isolation, credential sanitization and timeouts.

The multi-model renderer was checked in a real browser using a deterministic
fixture with two model identifiers through OpenRouter, three configurations,
a functional failure and a missing execution. At 1440 and 390 pixels, document
width equaled viewport width; wide tables scroll within their own sections. Model
identifiers appear as primary labels; service and configuration IDs are secondary.
An unavailable token/cost metric remains ND. This fixture is not model-quality data.

`git diff --check` passed. Scenario source files were unchanged during storage/report
implementation; the previously qualified 17-scenario corpus remains separate from
this infrastructure validation.

## Applied historical migration

The complete retained OpenRouter campaign was matched to its historical six-scenario
corpus using immutable Git blobs and stored fingerprints. It was copied and verified
before its original flat directories were removed. Its **11 runs remain SUCCESS**
in the regenerated group report, with no reference mismatches. The earlier single
run was matched to the same reference as an explicit partial experiment, preserving
its evidence while excluding it from global comparison KPI.

Under the user-approved cleanup policy, **4 unclassifiable legacy campaign directories
and 37 unclassifiable legacy run directories** were removed. All 12 retained real-model
runs were preserved. Original metadata/campaign JSON bytes and migration provenance
are kept with imported results. Receipts are under ignored `results/migrations/`.
Qualification records, unrelated artifacts and unrecognized directories were not
cleanup targets. Migration and regeneration made zero model requests.

The real report currently shows one measured model (`openai/gpt-6.1-sol`), not an
invented multi-model comparison. Additional real models require explicit future
campaign invocations.

## Operation and remaining limitations

See [grouped storage and comparison workflow](comparisons.md) for commands and
schemas. In short, use `./bench groups`, then `./bench report GROUP_RELATIVE_PATH`.
Reports are generated in their group; custom output destinations remain deferred.

Preflight regenerates the corpus before model calls and adds startup work. Definition
history must be available to reconstruct legacy corpus inventories. Binaries and
image versions are pinned by observed identities, but existing image/dependency
reproducibility limitations remain. Remote model IDs do not prove immutable backend
weights. Different sample sizes are descriptive; there is no weighted quality score
or statistical winner. Docker is not absolute adversarial-code protection. Execution
is sequential; concurrent group writers are unsupported, and each derived output
file is atomically published independently.
