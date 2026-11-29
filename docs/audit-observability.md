# Audit observations and metrics

Supported contract: git-ez-go **public execution summary v1**, inside outer audit
schema **4**, at `<common Git directory>/ez/runs/<execution-id>/run.json`, field
`execution_summary`. The verbatim schema and source commit/SHA-256 are vendored
under `schemas/vendor/git-ez/`. See [schema provenance](../schemas/vendor/git-ez/README.md).
The benchmark remains a black-box executable consumer. It does not parse terminal
text or reconstruct metrics from private events, session records or proposal data.

## Attribution, retention and confidentiality

Every run prepares a fresh standalone repository. Immediately before the native
git-ez invocation, the runner resolves the common Git directory with native Git
and snapshots existing run directory names. After execution it imports only an
unambiguously new directory, requiring directory ID, outer ID and public execution
ID to agree. An existing directory is never reused, even if rewritten. Multiple
new candidates are ambiguous; no newest-timestamp heuristic is used. Discovery
occurs while the managed repository remains exclusive. Resolution containers are
removed on exit; all persistent evidence is on the repository bind mount and is
collected before the workspace/repository is moved or removed.

Detailed audit evidence follows the existing `journals/ez/runs/ID/` retention
policy. UTF-8 files remain byte-identical when sanitization changes nothing;
known credentials and common authorization forms are redacted where present,
including retained repository copies. Binary audit files remain omitted, with an
explicit marker. The importer never mounts benchmark sources, hidden tests or
result directories into resolution. Directory traversal uses no-follow,
descriptor-relative reads, rejects symlinks/hard links/devices/FIFOs, and bounds
collection (64 MiB/file, 256 MiB/tree, 10,000 files). Rejected or unreadable evidence
produces a collection/discovery observation, not a fabricated model failure.

Only documented summary fields are copied into public reporting. The schema
allows future optional fields, but those are ignored, including arbitrary nested
provider/custom metadata and exception text. Invalid-input diagnostics do not
echo rejected private values. Detailed `run.json` is **confidential local evidence**,
not a public report; it can contain source, prompts and responses. Keep it ignored
and inspect before sharing. Docker and exact credential scans retain their
[existing limits](architecture.md), including encoded-secret detection limits.
Audits on shared writable storage are observations, not authenticated proof.

## Observation states

| State | Meaning |
| --- | --- |
| `valid` | Finalized v1 summary, public schema validated, IDs consistent |
| `missing` | No new audit; no internal metric value is inferred |
| `legacy` | Finalized older schema-4 audit without public summary |
| `incomplete` | New directory lacks run.json, or audit lacks finalized evidence |
| `invalid` | Malformed JSON/schema, inconsistent IDs or invalid metric semantics |
| `unsupported` | Unsupported outer/public version |
| `ambiguous` | Several newly created candidate runs, none selected |
| `discovery_error` | Common directory/snapshot/enumeration cannot be trusted |
| `collection_error` | Unsafe/unreadable/oversized evidence or retention failure |

Native clean, rerere-only or native continuation operations and early admission
failures can legitimately have no retained audit. Missing audit does **not** mean
zero LLM usage, zero billing, success or model failure. The benchmark still records
external duration/exit status, evaluates the repository and includes the run in
all planned reliability denominators. Legacy `status: running` is not proof of a
live process. A finalized summary can still contain partial usage observations.

## Result structure and availability

`resolution.audit` contains observation state, outer/public versions, schema
provenance, import diagnostics, relative evidence paths and an allowlisted
`summary`. The normalized `summary` retains the public structure; there is no
second detailed event store. Optional result extensions preserve benchmark result
schema version 1 and historical records remain readable without migration.

Counters are complete only for their documented observation boundary. Token
fields retain `{status, value, calls}` independently:

- `complete`: all observed model actions contributed; known zero is preserved.
- `partial`: a known **subtotal**, never a full execution total.
- `unavailable`: null, including missing/invalid/unsupported audit evidence.
- `not_applicable`: null, used for a ratio whose complete denominator is zero.

Input and output may be complete while reasoning/cache fields are unavailable.
Failed actions can consume tokens that Genkit does not deliver. Even complete
observation is not a guarantee of complete provider billing. Provider total tokens
are not recalculated. Cached input and cache writes are already included in input;
separate reasoning follows upstream conventions and must not be added again.
Native zero model actions yield known-zero token aggregates **only when a valid
summary explicitly reports them**; audit absence never establishes those zeros.

Configured provider/model/context/output settings and observed Genkit action
identities remain separate. Action names do not verify a routed backend model.
Temperature, seed, endpoint and arbitrary native request options are not in the
public summary; the benchmark retains its own selected public profile settings.

## Definitions and mapping

All source paths below are relative to `execution_summary`.

| Benchmark metric | Public field | Observation/availability | Aggregate policy and limits |
| --- | --- | --- | --- |
| Metadata | `execution_id`, versions, `operation`, `model`, `llm.models` | Valid retained invocation; configured vs observed identities distinct | Context only; no routed-backend inference |
| Conflict encounters/files | `conflicts.encountered`, `.files` | Observed unmerged-index stops; paths count again at later stops | Complete observations; not all native/rerere conflicts |
| Confirmed/unresolved encounters | `conflicts.resolved_by_llm`, `.unresolved` | Verified advancement/completion, not proposal acceptance | Complete distributions; no exact manual/rerere inference |
| Other origins | `conflicts.resolved_by_rerere`, `.resolved_by_other` | Public status/value/calls retained; currently unavailable | No zero imputation |
| Resolution entries | `resolution.attempts`, `.initial_attempts` | Actual resolver entries | Per-execution distributions; no reconstruction from tool turns |
| Retry/revision transitions | `resolution.automatic_retries`, `.user_requested_revisions`, `.validation_driven_revisions` | Requested transitions may not yield another entry; automatic/validation overlap | Separate distributions, never sum into attempts/provider retries |
| Proposal counters | `resolution.accepted_proposals`, `.rejected_proposals`, `.invalid_proposals` | Documented admission/review/decision boundaries | Separate distributions; not independent correctness |
| Configured checks | `validation.*` | Started executable checks and mutually exclusive outcomes | Complete per-execution distributions; hidden tests stay separate |
| Decision validation | `decision_validation.*` | Narrow rationale/confidence validation | Not all safety guards or language correctness |
| Generation entries | `llm.generation_calls` | Explicit top-level generation entries | Complete observed counts; not nested calls |
| Model invocations/failed | `llm.model_calls`, `.failed_model_calls` | Genkit observed actions including nested/compression/failed calls | Complete distributions; not provider HTTP requests |
| Successful model actions | `llm.model_calls - llm.failed_model_calls` | Subset subtraction within same complete boundary | Derived complete count |
| Input/output/total tokens | `llm.usage.{input_tokens,output_tokens,total_tokens}` | Field-specific status/value/calls | Complete-only totals/distributions; partial subtotals separately |
| Reasoning/cached/cache-write tokens | `llm.usage.{reasoning_tokens,cached_input_tokens,cache_write_tokens}` | Independent coverage; no double counting | Same complete-only policy for each field |
| Provider cost | `llm.cost` | Pinned contract: unavailable amount/currency/source | No pricing estimates, billing inference, monetary cap or zero-local-cost claim |
| HTTP requests/provider retries | No public source | Unavailable | No alias to model invocations or validation retries |
| Invocation seconds | `timing.duration_ms / 1000` | Application dispatch to controlled finalization | Separate complete-only distribution |
| Cumulative model seconds | `llm.duration_ms / 1000` | Sum of action spans; may exceed wall time | Separate distribution; never subtract to estimate Git duration |
| Benchmark wall seconds | External process `duration` | Docker invocation and process boundary | Available independently of audit |
| Evaluation seconds | Hidden evaluation process `duration` | Independent offline test process; Git inspection/setup excluded | Separate observed distribution |

The legacy `resolution.metrics` slots remain readable: conflict encounters and
complete input/output totals are populated when established. Ambiguous legacy
`llm_requests` and `retries` stay null rather than changing meanings. Reports use
the richer per-field coverage under `summary.observability.metrics`.

## Outcomes and conflicting evidence

External timeout and Docker/cleanup failure retain precedence. For a failed
process, a validated summary with consistent exit/operation evidence refines the
origin: provider, resolution, Git, configuration, validation, interruption,
internal or unknown. Existing primary categories are reused: provider ->
PROVIDER_ERROR, configuration/internal -> INFRASTRUCTURE_ERROR, other failed
invocations -> RESOLUTION_FAILED with separate structured origin counts. Unknown
remains unknown; stderr text is never matched. Internal audit status/outcome is
preserved separately from the process and independent Git/functional evaluation.

A successful exit still requires all mandatory Git and functional checks. A
completed integration followed by a failed configured check is a resolution
failure, with independently passing Git checks and possibly passing hidden tests.
An invalid/missing audit never makes an otherwise correct integration fail.
Consistency diagnostics preserve disagreements in exit, operation, configured provider/model, claimed
completion and independently checked Git state. External observations win for
benchmark classification; inconsistent attribution is conservatively unknown.
Hard termination does not fabricate a final application outcome.

## Aggregates and comparisons

Human-readable and JSON reports retain all planned/completed/missing outcomes,
end-to-end and evaluable-functional denominators, and verified Git integration
completion. Structured failure counts distinguish native Git, provider and other
origins even when they share a primary result category.

Every metric exposes complete/partial/unavailable/not-applicable counts over the
full **planned** population. Statistics include n, mean, median, range and
population standard deviation. Token distributions and sums use complete records
only. Partial subtotals are separate. Successful and failed complete populations
are both included and split by final benchmark SUCCESS vs other status, so failed
executions' consumed resources do not disappear.

Per-execution ratios are computed only from complete numerator/denominator
observations: attempts/observed-conflict, model-invocations/observed-conflict and
model-invocations/attempt. Zero denominators are not applicable. Ratio statistics
are distributions of per-execution ratios, not a weighted pooled rate. Per-run
attempt/model-call counts already provide the per-execution efficiency population.

Comparisons keep existing scenario, initial state/config/version, evaluation,
engine, operation, environment and relevant profile compatibility checks. Metric
pairs additionally require matching supported public semantics/provenance and
complete values on both sides. Pairing uses the same repetition within each
scenario-operation, with one profile per campaign side; missing repetitions never
shift later matches. Multiple profiles per side remain supported for grouped
campaign reports, but paired efficiency is withheld as ambiguous. Audit coverage
and schema differences are reported separately from quality compatibility and do
not become evidence of model quality. Native-only executions can still pair for
external timing/quality without internal usage. Small samples imply no automatic
winner or significance claim.

## Inspection and historical reimport

```sh
./bench report RUN_ID --json
./bench report CAMPAIGN_ID --group-by model
# Inspect confidential evidence locally; do not publish it wholesale:
cat results/RUN_ID/journals/ez/runs/EXECUTION_ID/run.json
# Offline import only, no process/model/evaluation execution:
./bench import-audit RUN_ID
# Independent functional re-evaluation, still no model calls:
./bench evaluate RUN_ID
```

Reimport creates `audit-imports/audit-*/audit.json` and updates a latest pointer,
leaving original evidence, resolution metadata and every previous evaluation
record untouched. Reports derive a current classification and retain
`original_status` rather than editing past evaluation outcomes. Original recorded
attribution is reused when available. Historical evidence without a snapshot must
have exactly one candidate; multiple retained runs remain ambiguous. Missing
older audit fields remain unavailable. There is no migration database or separate
migration framework. New summaries never require the git-ez source checkout.

See [first real campaign procedure](first-audit-campaign.md) and the
[implementation report](audit-integration-report.md) for qualification and examples.
