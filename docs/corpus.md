# Scenario corpus

The corpus mixes small baseline exercises with production-inspired synthetic
maintenance histories. All fixtures remain self-contained: no download, model,
API credentials, or additional execution image is needed for qualification.
Use the Go implementation of git-ez for actual model runs.

| ID | Language | Level | Operations | Main challenge |
| --- | --- | --- | --- | --- |
| 001 | Python | 1 | merge, rebase | Clean integration control |
| 002 | Python | 1 | merge, rebase | Overlapping textual changes |
| 003 | Python | 2 | merge, rebase | Preserve concurrent feature behavior |
| 004 | Python | 2 | merge, rebase | Rename plus behavior change |
| 005 | Python | 3 | merge, rebase | Cross-file API migration |
| 006 | Python | 4 | rebase | Successive conflicts |
| 007 | C | 3 | merge, rebase | Header/API/caller migration, held stock and batch minimum |
| 008 | C++17 | 3 | merge, rebase | Policy struct migration, exponential backoff, deadline and HTTP 429 |
| 009 | Python | 4 | merge, rebase | Decimal API migration, coupon then shipping commits, docs/config conflicts |
| 010 | POSIX shell | 2 | merge, rebase | Unset versus empty configuration, rollout slots and quoting |

There are ten scenarios and nineteen scenario-operation cases. Difficulty is
classification, not a scoring weight. No level 5 is claimed: these projects are
synthetic, not extracted from real software history. Production-inspired does
not mean representative of large repositories or proof of model robustness.

## What the additional cases exercise

The new histories deliberately mix logic changes with documentation, operational
settings and cleanup. They are clean committed repositories before integration;
“dirty commits” means mixed purposes, not an initially dirty working tree.

- **007** requires reconciling a public C header, implementation and CLI. Free
  stock and minimum order size must both be enforced, including their boundary
  interaction.
- **008** combines a renamed/reordered configuration struct and positional CLI
  with HTTP 429 handling and a total deadline. A resolution can compile yet
  incorrectly check the budget against base delay rather than actual backoff.
- **009** combines a rename and money representation change with two successive
  feature commits. Intermediate rebase resolutions must not prematurely apply
  the final commit. README and operational configuration conflict alongside code.
- **010** has a small textual conflict but a behavioral trap: shell `${VAR-x}`
  and `${VAR:-x}` differ for explicit empty values. Slot overrides must retain
  upstream validation and preserve literal whitespace/metacharacters.

Each new scenario has separate mandatory checks for existing behavior, upstream
intent, feature intent, interactions and edge cases. It declares native ours and
native theirs negative controls, plus a targeted incorrect implementation applied
**after** a valid integration. These custom controls preserve syntax/buildability
while losing one specific intention. Qualification must detect that loss through
functional checks. The reference itself is not a required source-code match.

C/C++ evaluation compiles with the image's existing GCC/G++ toolchain, without
third-party libraries. Executables are written inside the disposable evaluation
repository, because the container's `/tmp` is mounted `noexec`. Resolution results
are never modified by these compilation artifacts.

## Running the corpus

```sh
./bench list
./bench list --language c
./bench show 009
./bench prepare 009 --operation rebase  # non-isolated manual inspection
./bench qualify --all                  # Docker, no model
./bench campaign campaigns/example.yaml --dry-run
```

The example campaign automatically discovers these scenarios. With one profile
and three repetitions its matrix now has **57 executions**, up from 33. Review
that dry-run before explicitly starting a paid campaign. Existing campaigns and
results retain their recorded matrix and scenario fingerprints; adding fixtures
does not add observations to past campaigns or make different corpora directly
comparable.

See [scenario authoring](scenarios.md) for the hidden evaluation contract and
[results and comparisons](results.md) for compatibility rules. Real historical
cases can later be curated as immutable Git bundles, subject to licensing and
reference/test isolation review.

## Qualification evidence (2026-11-29)

The final scenario fingerprints were matched to successful machine-readable
qualification records: **10 scenarios, 19 operations, 63 control integrations**
(19 valid references and 44 declared incorrect resolutions). Each scenario's
preparation was repeated and its initial Git state compared. The billing rebase
encountered two successive native conflict stops; its merge encountered one.
All eight targeted incorrect integrations in the added scenarios passed their
validity checks but failed the intended functional checks.

Evaluation image ID:
`sha256:385c32b08dddceec0480536c7e2515c7fa9c80527312a87ff197329fef67694e`.
No real model or paid API was invoked. Qualification establishes fixture and
evaluator reliability, not measured model difficulty or model performance.

Infrastructure validation: `BENCH_DOCKER_TESTS=1 .venv/bin/python -m unittest
discover -s tests -v` completed in 63.916 seconds: **48 passed, 6 skipped**.
The skipped tests are the optional real git-ez binary audit qualification tests;
the Docker isolation tests and all default infrastructure tests passed. The
Git-object leakage test covers the new combined reference source blobs as well
as reachable/unreachable initial objects. The example campaign dry-run with
`--profiles profiles.example.yaml` confirmed 57 executions without model calls.
