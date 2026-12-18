# Storage and model comparisons

Run models independently, then generate one comparison for all the models and
configurations with the same benchmark reference. OpenRouter is an access
service: two different model identifiers selected through OpenRouter remain two
separate models in every table, chart and scenario matrix.

## Workflow

```sh
scripts/build-image.sh
scripts/build-image.sh --polyglot
# Configure Linux binaries and model IDs in the ignored profiles.local.yaml.
./bench campaign campaigns/example.yaml --dry-run
./bench campaign campaigns/example.yaml
./bench groups
./bench report CORPUS_PATH/GIT_EZ_GROUP
```

`groups` prints relative paths under `results/`. Use that complete relative path
with `report`: the same executable group name can occur under different corpus
references. A group report writes `report.json` and standalone `report.html` in
the group directory. `--json` also prints the document to stdout. Generation is
completely offline: it invokes neither Docker, a model nor an evaluator.

Use a separate invocation or multiple profiles for more models. A campaign must
use a single git-ez version/binary and shared execution limits across profiles.
To test another git-ez binary, launch a separate campaign; it receives another
group and is never compared across that boundary. Three repetitions over the
current corpus produce 99 runs per profile. Two profiles require an explicit
higher execution limit (198 runs), for example `--max-executions 198`.

## Layout and identities

```text
results/
  corpus-<reference-hash>/
    corpus.json
    git-ez-<displayed-version>-<binary-hash>/
      group.json
      campaigns/
        campaign-<timestamp-id>/
          campaign.json
          summary.json
          runs/
            run-<timestamp-id>/
              metadata.json
              resolution.json
              repository/
              evaluations/
              journals/
      report.json
      report.html
```

Names use hash prefixes; manifest identities use complete SHA-256 values and
collisions or modified manifests are rejected. Schemas live in
`schemas/corpus.schema.json`, `group.schema.json` and `comparison.schema.json`.

The reference contains the entire discovered corpus, operations, scenario and
evaluation fingerprints, deterministic initial Git states, shared limits, actual
resolution/evaluation image identities, architecture and Git versions. It also
includes explicit versioned execution/evaluation contracts and the evaluation
schema fingerprint. Engine source hashes remain provenance in each run; comments
and formatting do not change experiment identity. The preparing host Git version
is provenance too; container Git versions remain part of the reference. Thus
changing a timeout, tool budget, image, test or execution semantics creates a
new reference; changing chart styling does not.

The second key is the exact displayed git-ez version plus binary SHA-256. The
benchmark does not infer the commit or cleanliness of a binary from a checkout.
Two builds of one commit may occupy different groups. git-ez-go is unchanged.

A configuration uses the exact model identifier, provider, public endpoint,
model settings and network mode. Namespace prefixes in model identifiers are
preserved. Model settings such as temperature/context distinguish configurations;
alias names, executable paths and credential variable names do not. Agent turn
and tool-call budgets and visible checks belong to the shared reference.
With a visible check, set `settings.validationAttempts` consistently across
profiles or omit it everywhere to use the selected binary's default.
Reports for execution contracts before v4 keep this setting in the model
configuration, so those comparisons can include different retry budgets.
Secrets never belong in any identity or published report. APIs with the same
protocol are not assumed to serve the same model.

## Coverage, failures and repetitions

Only campaigns whose immutable plan covers **every scenario-operation pair for
every profile** contribute to the comparison KPI. `bench run` and deliberately
filtered campaigns remain inspectable but are listed as partial experiments.
An interrupted full campaign remains eligible: its missing planned executions
stay in the denominator. Nothing is retried or removed to improve success rates.

Repeated launches of an identical configuration accumulate observations without
double counting run IDs. Repetition indices are local to their campaign; they
are not paired across unrelated launches. Sample counts and coverage remain
visible; unequal sample sizes are not statistical proof of model superiority.

The report has four views:

1. Model/configuration summary with end-to-end and evaluable-functional rates.
2. Case matrix and difficulty/language summaries, with clean controls separate.
3. Median durations, variability and available usage metrics, with sample counts.
4. Run details, failed checks and links/paths to retained evidence.

Unknown values display as ND, never invented zero. Partial token subtotals stay
separate from complete totals. Costs are only displayed if supplied reliably.
All-run durations and successful-run durations are separate: a fast failure is
not evidence of faster successful resolution. Successful subsets can cover
different cases, so their medians are descriptive. There is no weighted score.

Reports select evaluations matching the run's scenario, tests and evaluator
revision. A later re-evaluation using modified tests cannot silently replace
results in the old reference. Raw evaluations and audit imports remain append-only;
derived group reports may be regenerated atomically. JSON records identify their
input campaign/run fingerprints and include the same data used by HTML.

## Finding individual results

```sh
./bench report RUN_ID --json
./bench report CAMPAIGN_ID --group-by model
./bench evaluate RUN_ID
./bench import-audit RUN_ID
```

IDs and safe relative paths work after migration. Lookup traverses only managed
layout levels, never retained repository contents; symlinks, parent traversal,
escaping paths and ambiguous IDs are rejected. An early single-run preflight
failure whose executable cannot be identified is retained under
`results/unclassified/` as an infrastructure error.

The old two-campaign `compare` command remains available for detailed pair
diagnostics within one group. Use `report GROUP_PATH` for the new N-model
comparison. Cross-group comparisons and direct legacy CLI comparisons are refused.

## Migrating existing results

```sh
./bench migrate-results                  # preview only, no changes
./bench migrate-results --apply          # verified copies; sources retained
./bench migrate-results --apply --prune  # finish import and remove unclassifiable legacy runs
```

Historical corpus inventories are reconstructed from immutable local Git blobs,
without checking out or executing historical scripts. A full campaign is imported
only if its complete inventory, scenario/evaluation fingerprints, initial states,
executable and execution conditions can be established consistently. A standalone
run can join exactly one proven corpus by matching its case, binary and execution
conditions, but is explicitly marked partial; its original full corpus is not
invented.

Copies are verified before original paths can be removed. Original metadata and
campaign documents are preserved byte-for-byte alongside migration provenance.
A repeated import verifies the receipt instead of overwriting results. With
`--prune`, unclassifiable recognized benchmark run/campaign directories are deleted
under the user-approved cleanup policy. Qualification reports, other artifacts,
unrecognized files and symlink directories are not cleanup targets. Receipts are
stored in `results/migrations/`. No migration invokes a model.

## Current limitations

Model identifiers describe what was requested. The benchmark cannot prove which
weights a remote service served or detect an unannounced model update. Automatic
routing/model aliases therefore need careful interpretation; they are not a
verified identity of undisclosed backend weights. Provider errors stay distinct
from model resolution failures and remain in reliability denominators.

Corpus preflight regenerates the initial repositories and inspects local images
once per invocation, adding offline startup work. Runtime never downloads images.
The image/dependency limitations documented in the corpus guide still apply.
The current backend is sequential; concurrent writers to one group are not a
supported execution mode. The first report version has no custom output directory,
web service, database, remote fetching or cross-group override.


Corpus schema 2 uses behavioral contract versions in `benchmark/contracts.py`.
Changes to preparation, isolation, git-ez invocation or observation semantics must
increment `EXECUTION_VERSION`; changes to check interpretation must increment
`EVALUATION_VERSION`. Scenario/test content, evaluation schemas, pinned images
and common limits remain independently fingerprinted. Source hashes are recorded
for diagnosis, not used as a substitute for this versioning discipline.
Schema 1 historical groups remain readable under their original identities;
no historical groups are merged or relabelled automatically.
