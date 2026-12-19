# Adding a scenario without engine changes

Create `scenarios/NNN-descriptive-name/` with `scenario.yaml`, `README.md`, a
self-contained `setup.sh` (or `repository.bundle`), and `evaluation/` containing
hidden validation and reference/negative-control assets. Discovery uses
`scenarios/*/scenario.yaml`; the ID must match the directory. Run `./bench list`
and `./bench show NNN` to verify discovery. Use the existing small scenarios as
complete examples; no registration or language adapter is required.
See [the corpus guide](corpus.md) for the current language/difficulty matrix and
production-inspired mixed-purpose histories.

Schema version 1 is defined by `schemas/scenario.schema.json`. Unknown fields are
rejected. Required metadata: stable ID, name, description, difficulty 1–5,
language, repository definition, operations, expectations and evaluation. Tags
are optional. `operations` entries have unique IDs, a native type (`merge` or
`rebase`), explicit checkout branch and a distinct target branch. Use safe branch
names, not Git options/revision expressions. A scenario can support one or both
operations; the multi-commit example intentionally declares rebase only.

Difficulty is descriptive and never a scoring weight:

| Level | Classification | Typical scope |
| --- | --- | --- |
| 1 | Textual | Overlapping edits, configuration, independent additions; clean controls |
| 2 | Functional | Behavior changes, renames, signatures, simple structure |
| 3 | Contextual | Cross-file dependencies and API migrations |
| 4 | Complex | Successive conflicts, multiple replayed commits, interacting refactors |
| 5 | Real-world | Pinned historical integrations with architectural context |

## Selecting operations

`./bench list` shows one row per operation. Campaigns and listing share
`--id` (full ID or unique numeric prefix), `--language`, `--difficulty`,
`--tag`, `--behavior` and `--operation`. Repeat IDs, levels, tags or operations
to allow any of those values. Different criteria must all match.
Behavior follows the declared expectations: `clean`, `resolution` or `arbitration`.

```yaml
scenarios:
  language: python
  difficulty: [2, 3]
  tags: [human-arbitration]
  behavior: arbitration
operations: [merge]
```

CLI filters narrow the YAML selection, even on the same field.
An empty intersection or unknown ID fails before preparation.
Use `./bench list --tag human-arbitration` to inspect the matching operations.

## Preparation contract

A generated `setup.sh` is run by `sh` in an empty repository directory, with no
arguments. It must initialize a standalone Git repository, create every required
branch/commit, and leave a clean worktree. The harness supplies fixed author and
committer identities/timestamps, UTC/C locale, ignored global/system config and
noninteractive editors. The script must control file bytes/modes/branch names
and avoid random input, wall-clock data, absolute paths in commits and global
Git configuration. All initial commits deliberately share the fixed timestamp;
Git topology still orders them. Existing initial rerere state is allowed only
when declared with `repository.rerere: true`; otherwise it is disabled. Set
`timeouts.preparation` when the default 60 seconds is insufficient.

Setup and qualification scripts are trusted local code, not model inputs. Keep
setup self-contained, with no network access or implicit dependency installation.
`repository.network: true` is currently rejected. Preparation does not enforce a
host network sandbox. Runtime dependencies belong in the image. Only the resulting
repository is mounted for resolution; the setup script is not copied into it.

For a bundle use:

```yaml
repository:
  type: bundle
  bundle: repository.bundle
```

Create a self-contained bundle containing only the intended initial branch heads
and necessary history (`git bundle create repository.bundle --branches` in an
appropriately curated source). The harness clones locally, materializes remote
heads as local branches and removes the origin remote. Do not include solution
commits, refs/tags, hidden tests, generation scripts, reflogs or dangling reference
objects. Deleting a solution branch is insufficient: inspect **all** objects via
`git cat-file --batch-all-objects` and `git fsck --no-reflogs --unreachable`. Never
use a moving remote revision. Respect upstream licensing when adding real-world
scenarios. See the [historical merges](corpus.md#historical-merges). Git bundles and scenarios are
trusted reviewed definitions; the engine cannot prove the absence of semantic
answer leakage in arbitrary imported code/history.

`expectations.conflict_expected` is explicit, including false for controls.
Conflicts must come from native integration, never hand-inserted markers. Every
execution regenerates/clones the repository, so previous config, rerere, reflogs,
objects, untracked files and interrupted operations cannot contaminate it.

Optional `environment.image` and `environment.evaluation_image` select toolchain
images. Optional cpus/memory/pids override default 2 CPUs, 1 GiB, 256 PIDs.
Resolution/evaluation timeouts default to 300/60 seconds. Images must provide
Git, Python 3 and `sh`; the initial corpus needs no pip testing framework. No
scenario image may contain hidden evaluation assets when used for resolution.

## Hidden evaluation contract

`evaluation.entrypoint` must be inside `evaluation/`. It is invoked by `sh` at
`/evaluation/...`, with cwd `/repository`, network disabled, no LLM credentials,
and read-only hidden assets. The repository is a writable disposable copy. An
entrypoint can invoke pytest, unittest, a compiler or a standalone script, but
must print **only** this JSON document to stdout:

```json
{
  "schema_version": 1,
  "checks": [
    {"id": "upstream-discount", "category": "functional",
     "description": "Upstream discount remains effective", "status": "PASS",
     "duration": 0.001, "mandatory": true}
  ]
}
```

Check IDs must be stable and unique. Categories supplied by scripts are
`validity`, `functional` and optional `reference`; `git` is engine-owned. Statuses
are PASS, FAIL, ERROR, SKIPPED. `diagnostic`, duration in seconds and mandatory
(default true) are optional. Include at least one mandatory functional check.
Use FAIL for incorrect generated behavior, including syntax/import errors in
submitted code; use ERROR for broken evaluation infrastructure. A mandatory
SKIPPED prevents success. Exit **zero even for FAIL checks** when evaluation
completed correctly. Nonzero exit, timeout or invalid JSON is an evaluation
error; valid partial checks are preserved. Send unrelated tool output to stderr.

Independently verify existing behavior, upstream intent, feature intent,
interaction and edge cases. Prefer behavioral assertions to source matching.
Code validity may check syntax, compilation, static rules or appropriate marker
detection. Engine checks require no unresolved index or unfinished operation,
unchanged target, initial checked-out branch, upstream ancestry and (for merge)
original feature ancestry. Clean worktree is required unless explicitly disabled.
Rebase does not inherit merge parent requirements; tests verify the intended
feature behaviors after replay. Exact replayed commit counts are not universally
required because native Git may drop equivalent/empty changes.

Visible project tests can be in the prepared repo and profile `check` argv. Never
pass hidden tests to git-ez's `--check`. Hidden test results are never used to
retry or repair a resolution.

## References and qualification

`evaluation.reference` is optional for experimentation, but required for
qualification. Use a `.patch` applied to a native ours selection, or a trusted
shell reference resolver (any other suffix, conventionally `.sh`) invoked at each
native conflict stop with cwd at the repository. It must write the intended
resolution without staging/continuing; the harness stages and completes Git.
Scripts are necessary for multi-stop rebases whose valid intermediate states
differ; the initial corpus uses these explicit hidden resolvers instead of a
single final-tree patch. A clean integration itself is its valid reference.
References are never put in prepared history, refs or dangling objects and are
not mounted in resolution. Reference matching is not required for model success;
structural similarity is explicitly unavailable in this version.

Qualification adds the following controls automatically, without manifest entries.

| Control | When it runs | Required outcome |
| --- | --- | --- |
| `unresolved` | Resolution expected | Stop at the first conflict. Both `git-index` and `git-operation` must fail. |
| `abstain` | Arbitration required | Preserve the conflict as the positive reference. |
| `hunk-ours`, `hunk-theirs`, `hunk-base` | Every expected conflict | Complete the integration three times. Each choice must fail a mandatory functional check. |

Each block control selects the same section of every native Git diff3 block
in all conflicted files at every stop. It preserves automatically merged edits.
Use text conflicts with standard markers. Missing or malformed blocks fail
qualification. A case where a blind block choice works does not qualify.
Clean operations receive no automatic conflict controls.

`evaluation.negative_controls` lists additional incorrect resolutions.
Strings `ours` and `theirs` select **whole files** at each conflict stop.
During rebase ours means upstream plus already replayed commits, theirs means
the current feature commit and base means the preimage at this stop. Git may
skip empty commits. For resolution tasks, completed controls must pass Git
checks before their functional rejection counts. For arbitration, completing
Git itself violates the expected state and the functional check must also fail.
Evaluator errors always fail qualification.

A custom negative control is an object `{id: discard-feature, script:
evaluation/discard-feature.sh}`. The harness first completes a valid reference
integration and then invokes the trusted script in that repo; the script may
make and commit a representative incorrect change. The clean control uses this
to prove detection of a lost feature. Script errors fail qualification rather
than counting as successful negative detection.

```sh
./bench qualify NNN
./bench qualify --all
```

Qualification uses no git-ez executable or model. For each operation it checks
repeatable initial states, native conflict expectation, successful evaluation of
the reference, and rejection of automatic and declared negative controls. A
broken evaluator or undetected invalid control fails qualification. Reports under
`results/qualification-*/qualification.json` include all check details and the
number of conflict stops. Qualify the scenario after changing its tests, setup,
references or images. Published validation evidence should include fingerprints
and exact image identity; keep generated private evidence out of Git.
