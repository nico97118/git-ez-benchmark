# Comparing experiments

Start with the [two-launch walkthrough](../README.md#from-two-launches-to-one-comparison)
to configure profiles, preview a selection and find the IDs printed by each run.

Open the generated `comparison.html` offline. Scope filters recompute the
summary. Investigation filters only narrow the matrix. Select an operation
to inspect repetitions. The default destination is the current directory.
Use `--output PATH` to change it and `--force` to replace an existing file.
Source reports are protected. With `--json`, only JSON is written to stdout.

Tables identify launches by model. Repeated names use the full model ID,
profile, binary version or input position to distinguish them. Expand
**Experiments and configuration differences** for the exact report IDs.

Use at least two independent launches. Mix local IDs and portable report paths.

```sh
./bench compare run-A ../another/report.json
./bench compare run-A ../another/report.json --json > comparison.json
```

Comparison reads schema 2 reports without Docker, the catalog or retained
repositories. Keep older exports for individual inspection. A reevaluation
represents its original launch, so choose just one of them per comparison.
Changing the model, binary or resolution settings is allowed. Inspect the
differences before attributing an effect to any single change.

Comparison JSON v1 lists experiments in input order. The same positions index
summary entries, operation samples and exclusion reasons. Operations must have
matching Git inputs, expectations and evaluation conditions, with at least one
completed repetition everywhere. Missing operations, unknown images, changed
identities and unfinished operations are explained separately. Empty overlap
is an error. Reclassification uses the newest report (then report ID).
Reevaluation refreshes difficulty, language and tags for replayed scenarios
while retaining the original Git problem and expectations.

Success is the mean of per-operation success rates. Technical failures count
as completed, interruptions affect coverage only. Divergences compare observed
proportions without significance claims. Diagnostic counts use failures of the
same kind as denominator. Usage totals include failures and separate partial
values. Efficiency averages successful observations within each operation,
then weights operations equally, using shared measured successes per metric.
P95 uses nearest rank. Reevaluations reuse original resolution usage and
measure evaluation time anew.

## Reading the evidence

- Match by scenario and operation. Repetitions are independent samples.
  For example, 1/1 and 2/5 give 70% success across two operations, even
  though three of six attempts succeeded. Always check completion counts.
- Compare model, provider, binary, settings, network, resolution image and
  limits before interpreting differences. Keep original profiles private.
  The functional digest includes the initial Git state, operation, expectations,
  evaluation revision, entrypoint, mounted evaluation tree, image and limits.
  The stricter resume fingerprint also includes catalog documentation.
- A successful abstention can leave Git unintegrated. Inspect unsafe resolutions,
  false abstentions and technical failures separately. A check appearing twice
  in one repetition counts once. Diagnostics distinguish category, check ID and
  status (FAIL, ERROR or SKIPPED). Frequencies stay within one operation and
  failure kind, since test IDs are local to a scenario. Open a repetition to
  inspect Git, proposals, validation, model usage and the raw JSON.
  An absent failure category has no diagnostic rate. A single sample says nothing about stability.
- Treat partial token totals as lower bounds. No complete observation means
  unavailable, even when other measurements exist.
