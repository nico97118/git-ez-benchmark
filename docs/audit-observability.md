# Audit observations and metrics

The benchmark imports the public `execution_summary` v1 from the compact
`<Git directory>/ez/audits/<execution-id>/report.json` report (schema v2). Git-ez
writes this report for native-only operations as well as assisted operations.
Detailed schema-4 audit evidence, when available, lives alongside it.
The verbatim summary schema and its source commit/SHA-256 are vendored under
`schemas/vendor/git-ez/`. See [schema provenance](../schemas/vendor/git-ez/README.md).
The benchmark remains a black-box executable consumer. It does not parse terminal
text or reconstruct metrics from private events, session records or proposal data.

## Attribution, retention and confidentiality

Every run prepares a fresh standalone repository. Immediately before the native
git-ez invocation, the runner resolves the administrative Git directory with native Git
and snapshots existing audit directory names. After execution it imports only an
unambiguously new directory, requiring the directory ID to match the public execution ID. An existing directory is never reused, even if rewritten. Multiple
new candidates are ambiguous; no newest-timestamp heuristic is used. Discovery
occurs while the managed repository remains exclusive. Resolution containers are
removed on exit; all persistent evidence is on the repository bind mount and is
collected before the workspace/repository is moved or removed.

Detailed audit evidence follows the existing `journals/ez/audits/ID/` retention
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
| `valid` | Finalized v2 report with a valid v1 summary and matching IDs |
| `missing` | No new audit; no internal metric value is inferred |
| `incomplete` | New directory lacks its finalized report.json |
| `invalid` | Malformed JSON/schema, inconsistent IDs or invalid metric semantics |
| `unsupported` | Unsupported outer/public version |
| `ambiguous` | Several newly created candidate runs, none selected |
| `discovery_error` | Git directory/snapshot/enumeration cannot be trusted |
| `collection_error` | Unsafe/unreadable/oversized evidence or retention failure |

A native-only report can establish zero model calls. If Git-ez cannot publish
a report, the benchmark keeps model metrics unavailable. It still records
external duration and exit status, evaluates the repository and includes the run
in reliability denominators. A finalized report can contain partial usage
observations.

## Result structure and availability

`resolution.audit` contains observation state, outer/public versions, schema
provenance, import diagnostics, relative evidence paths and an allowlisted
`summary`. The normalized `summary` retains the public structure; there is no
second detailed event store. The portable report retains the audit state and structured measurements.
The raw summary remains in the local case directory.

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
| Configured checks | `validation.*` | Started proposal checks before staging and their outcomes | Complete per-execution distributions; hidden tests stay separate |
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

## Outcomes and conflicting evidence

External timeout and Docker/cleanup failure retain precedence. For a failed
process, a validated summary with consistent exit/operation evidence refines the
origin: provider, resolution, Git, configuration, validation, interruption,
internal or unknown. Existing primary categories are reused: provider ->
PROVIDER_ERROR, configuration/internal -> INFRASTRUCTURE_ERROR, other failed
invocations -> RESOLUTION_FAILED with separate structured origin counts. An explicit
`budget` failure category yields `budget_exhausted`. For an otherwise unknown
failure, `probable_model_budget_exhaustion` identifies the pattern observed with
git-ez v0.3.1. A single unsuccessful attempt and generation reported exactly
one failed model call and one call beyond the configured `agentMaxTurns`.
The rejected request counts in the summary. Reaching the limit alone is
insufficient. Multiple attempts, missing limits and other unknowns remain
unclassified. No stderr or private session data is used. Reevaluation applies
the same rules with the original limits, leaving the original report intact. Internal audit status/outcome is
preserved separately from the process and independent Git/functional evaluation.

A failed proposal check can lead to an incremental correction. A run with
one failed check followed by a passing check can still succeed. When the retry
budget is exhausted, git-ez stops before staging and reports a validation
failure (`RESOLUTION_FAILED`). Native integrations and arbitration without a
proposal run zero checks. A successful integration still has to pass the
benchmark's independent Git and hidden checks.
An invalid/missing audit never makes an otherwise correct integration fail.
Consistency diagnostics preserve disagreements in exit, operation, configured provider/model, claimed
completion and independently checked Git state. External observations win for
benchmark classification; inconsistent attribution is conservatively unknown.
Hard termination does not fabricate a final application outcome.

## Coverage and inspection

Each case exposes its measurements in `metrics`. The report summarizes attempts,
model calls, input and output tokens, wall time and evaluation time under
`summary.usage`. Coverage distinguishes unknown and partial measurements.
Complete samples have their own sum and distribution. The partial subtotal
is separate. Missing audit evidence does not establish zero usage.

```sh
./bench report RUN_ID --json
./bench import-audit RUN_ID case-00001
./bench evaluate RUN_ID
```

Reimport appends an observation to the selected case's `audit-imports/`.
It preserves prior evidence and reports. Multiple candidates without unique
attribution remain ambiguous. See the [smoke campaign](first-audit-campaign.md).
