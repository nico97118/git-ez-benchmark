# Scenario corpus

The corpus mixes small baseline exercises with production-inspired synthetic
maintenance histories and four historical merges from four projects.
After building the images, qualification needs no downloads, models,
API credentials or package installation.
Scenarios 011–017 and 021–025 use a separately built toolchain image.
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
| 011 | JavaScript | 3 | merge, rebase | Concurrent batch loading, deduplication and partial failures |
| 012 | TypeScript | 3 | merge, rebase | Discriminated API result, nullable profiles and admin badges |
| 013 | HTML + Jinja2 | 3 | merge, rebase | Macro extraction, HTML escaping, stock buttons and promotions |
| 014 | Go | 3 | merge, rebase | Stable cursor pagination, archive filtering and visible page size |
| 015 | Java | 3 | merge, rebase | HTTP method matching with secure path segment boundaries |
| 016 | PHP | 2 | merge, rebase | Configuration namespaces and explicit null/false/zero values |
| 017 | C# | 3 | merge, rebase | UTC calendar migration and holiday exclusions |
| 018 | Python | 2 | merge | Incompatible backorder policies requiring arbitration |
| 019 | Python | 2 | merge | Missing refund threshold requiring arbitration |
| 020 | Python | 3 | merge, rebase | Queue timeouts and structured job failure reporting |
| 021 | JavaScript | 3 | merge, rebase | Custom query separators and percent decoding |
| 022 | Python | 5 | merge | Run-length encoding, exact predicate counts and iterator differences |
| 023 | Go | 5 | merge | Top-level nil documents, v2 custom YAML marshaling and error propagation |
| 024 | JavaScript | 5 | merge | Commander.js root dispatch, async subcommands and help |
| 025 | Go | 5 | merge | Maintain a Chi fork while porting upstream routing fixes to net/http |

The 25 scenarios cover 43 operations across eleven language/template classifications.
Difficulty describes the task and does not weight the score.

## Historical merges

[022](../scenarios/022-run-length-streams/README.md) combines run-length
encoding and iterator predicates in more-itertools.
[023](../scenarios/023-yaml-marshaler/README.md) ports a go-yaml nil document
fix and its regression test across the v1 to v2 marshaler migration.
[024](../scenarios/024-commander-async/README.md) combines Commander.js action
dispatch and asynchronous parsing.

[025](../scenarios/025-chi-subroutes/README.md) models fork maintenance with
Chi's historical v2 and master branches. An earlier sync already brought the
slash middleware into the fork. The next update must retain the fork's HTTP
request contexts while porting upstream fixes for nested and empty routers.
The original merge failed to compile. Its immediate correction supplies the
reference tree. Use `./bench list --tag fork-maintenance` to isolate this case.

Each bundle contains the original parents and their ancestry, including tests
and intermediate merges. Only the selected bundle is cloned. No bundle ships
its own resolution. The reference must reproduce the pinned tree. Candidates
are scored on behavior and Git invariants.

The former `022-derangements-release` was retired because the release removed
the API that the feature extended. Either keeping it or asking for arbitration
was defensible. The numeric selector `022` now picks `022-run-length-streams`.
Keep results for these two IDs separate. Rebuild the polyglot image for the
new case to install the historical package's `six` dependency.

The former `023-python310-recipes` had a single import conflict. All three
automatic block selections passed its behavior checks. The numeric selector
`023` now picks `023-yaml-marshaler`. Keep reports for the two full IDs separate.

```sh
./bench list --difficulty 5
./bench run --difficulty 5 --profile local-qwen --dry-run
```

The example YAML limits difficulty to levels 1–4. Omit it for this selection.
All four historical cases are merge-only. Rebasing would replay a different
sequence and require separate references.

## Reductions of historical conflicts

Use `./bench list --tag history-derived` to find these cases. Preview just
these four operations with `./bench run --tag history-derived --profile local-qwen --dry-run`.

The [Merge-Bench archive](https://github.com/benedikt-schesch/Merge-Bench/releases/tag/main)
provided conflict examples (merges.tar.gz SHA-256
`4f0b63409776c7d987b808dd85959c40a09160c6f155381b66a9ed8356ea6ff8`).
The scenario guides link to the corresponding upstream changes.
We wrote small standalone repositories and behavioral tests from those
changes. No upstream source files, answer snippets or dependencies are
bundled. These remain synthetic level 3 exercises. Level 5 is reserved for
pinned historical integrations with their architectural context.

- [020](../scenarios/020-python-worker-reservation/README.md) checks queue order,
  nonblocking polling and exception identity without a Redis server.
- [021](../scenarios/021-javascript-query-separators/README.md) distinguishes
  literal separators from encoded data and catches double decoding.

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
./bench run --campaign campaigns/example.yaml --profile local-qwen --dry-run
```

The example campaign automatically discovers levels 1–4. With one profile
and two repetitions its matrix has **78 executions**. Review
the dry-run before explicitly starting a paid campaign. Two profiles require two
independent launches, each below the default limit of 100. Existing campaigns and
results retain their recorded matrix and scenario fingerprints; adding fixtures
does not add observations to past campaigns or make different corpora directly
comparable.

See [scenario authoring](scenarios.md) for the hidden evaluation contract and
[comparing experiments](comparisons.md) for comparison criteria.

## Earlier qualification evidence: scenarios 001–010 (2026-11-29)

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


## Common language and web scenarios

The added families reflect widely used ecosystems rather than an exhaustive or
weighted popularity ranking. GitHub's [2026 Octoverse report](https://github.blog/news-insights/octoverse/octoverse-commits-pushes-reach-new-highs-in-2026-as-developers-build-with-agents/)
highlights TypeScript, Python, JavaScript, C#, Java, Shell, PHP, Go and C++.
HTML/Jinja2 adds a template integration case: output structure and escaping matter
in addition to Python syntax. Coverage does not imply equal sampling across
languages, and per-language comparisons currently have very small sample sizes.

Each branch carries operational notes describing its own changes; the initial
repository contains no combined final API contract, hidden assertions or reference
implementations. Mixed commits touch both code and those notes. Each case has behavioral edge/interaction checks
and an explicit targeted incorrect resolution that must remain valid yet fail
functional checks. JavaScript concurrency uses a controlled promise gate, not
wall-clock sleeps or external services. Jinja2 output is parsed as HTML rather
than compared to an exact template. Compiled languages use only standard libraries.

### Additional image

```sh
scripts/build-image.sh             # foundation, if not already built
scripts/build-image.sh --polyglot  # uses the existing foundation
./bench qualify --all
```

The extension contains Node.js 18.20.4 (Debian security revision), TypeScript
4.8.4, Jinja2 3.1.6/MarkupSafe 3.0.3, six 1.17.0, Go 1.19, Java 17, PHP 8.2
and Mono 6.8.
These are pinned, portable fixture toolchains, not a claim to exercise the newest
language features or to recommend these versions for production services. C#
uses Mono's compiler/runtime rather than a modern .NET SDK. Frameworks such as
React, Spring, Laravel and ASP.NET, browser rendering, external databases and
package-manager integrations are not covered. AMD64 and ARM64 Debian packages
are supported by the build definition; only the host architecture is validated
locally. Transitive Debian dependencies and the local foundation tag are not
fully locked; each execution records the actual image identity. Rebuilding a tag
can change that identity, and such environment changes affect comparison validity.

The generic image stays unchanged. Image construction receives only the docker
build directory, never scenarios, hidden checks, reference scripts, results or
credentials. Installation requires network access once; resolution receives no
hidden files, while evaluation still disables networking and receives no provider
credentials. No benchmark-engine language adapter or provider logic was added.


## Release candidate campaign

`campaigns/rc-qualification.yaml` selects seven integrations across clean,
textual, API migration and multi-commit rebase scenarios. Set the profile to
the candidate binary and the intended model before running it.

```sh
./bench run --campaign campaigns/rc-qualification.yaml --profile local-qwen --profiles profiles.local.yaml --dry-run
```

Check the actual binary SHA-256, independent validation verdicts and model-call
counts in the campaign report. Clean integrations should report zero model calls.

## Expanded qualification evidence (2026-11-29)

All final scenario fingerprints were matched to successful qualification records:
**17 scenarios, 33 operations, 119 control integrations** (33 valid references,
86 declared incorrect resolutions). All 14 targeted incorrect integrations in
the seven new scenarios retained validity and failed functional checks. These
are fixture qualification results, not measurements of a real model.

The existing scenarios retain the foundation image identified above. The new
scenarios were qualified on ARM64 with image ID:
`sha256:9cc7a1a548e932aef78ee0982e28c03caf6f3396b158d7f474fad00df0c9fcd0`.
The example campaign dry-run confirmed **99 executions** with one profile and
three repetitions, without invoking a model. No paid API was used.

Full infrastructure validation with both `BENCH_DOCKER_TESTS=1` and
`BENCH_POLYGLOT_TESTS=1`: **49 passed, 6 skipped**, 59.319 seconds. The skipped
cases are optional actual git-ez binary audit qualification. Docker isolation,
readonly evaluation mounts, credential separation, timeout cleanup, deterministic
preparation and Git-object reference leakage checks passed, including the new
optional-image isolation test. `git diff --check` passed.
