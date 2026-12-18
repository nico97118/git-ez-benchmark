# Contributing

This is a small experimental benchmark for git-ez-go. Focus changes on useful
conflict cases, trustworthy evaluation, reproducibility and readable reports.
It is run from a source checkout, not installed as a standalone pip command.

## Local checks

```sh
scripts/bootstrap.sh
.venv/bin/python -m unittest discover -s tests -v
./bench list
./bench run --campaign campaigns/example.yaml --profile local-qwen --profiles profiles.example.yaml --dry-run
```

Set `BENCH_CHROME` to a Chrome or Chromium executable to run the offline
comparison test. CI enables it with `google-chrome`. A temporary browser
profile loads the generated HTML and checks the displayed results against
Python before and after filtering, including reset and empty selections.
No browser driver or JavaScript package installation is required.

The default suite uses no real model, credentials or Docker daemon. Docker and
actual-binary cases are explicitly skipped unless enabled. To check container
isolation and qualify the complete corpus:

```sh
scripts/build-image.sh
scripts/build-image.sh --polyglot
BENCH_DOCKER_TESTS=1 BENCH_POLYGLOT_TESTS=1 \
  .venv/bin/python -m unittest discover -s tests -v
./bench qualify --all
```

The optional `BENCH_AUDIT_BINARY=/absolute/path/to/linux/git-ez` enables actual
binary tests against scripted local endpoints, not real models. See
[the audit guide](docs/audit-observability.md) for the pinned contract.

GitHub Actions runs the default suite on pushes and pull requests. Run the same
workflow manually to additionally build both images, run Docker tests and qualify
all scenarios. No workflow needs provider secrets or invokes a real model.

## Scenarios and changes

Follow [scenario authoring](docs/scenarios.md). New folders are discovered
automatically. Keep setup self-contained and deterministic, hidden evaluation
assets outside the prepared repository, and checks focused on behavior. Include
a valid reference and meaningful incorrect controls, then qualify every supported
operation. Review all Git objects when importing a bundle and record its provenance
and licensing. Added toolchains belong in an explicit image.

For code changes, run relevant tests and the full default suite before submission;
run Docker checks when execution or isolation changes. Describe the behavior
changed and the checks actually run, including skips. Keep generated workspaces,
local profiles, binaries, credentials and results out of commits. Update user docs
when commands or evaluation semantics change.

For bug reports, include the command, relevant versions, outcome and a minimal
sanitized diagnostic. Do not attach raw credentials or private repositories.
For published measurements, follow [the methodology](docs/methodology.md).
