# Python 3.10 migration meets the 10.8 release

Support for older Python versions was being removed across modules, tests
and stubs. Meanwhile a release changed how tail handles objects that define
a length method but raise TypeError when called. Its version, documentation
and reshape edits arrive together. A merge that passes ordinary list examples
can resurrect removed public APIs or lose the streaming fallback.

The hidden probes check both behaviors, sliding windows, grouping, transposition
and reshaping. The targeted control truncates ragged rows silently.

## Provenance

[more-itertools upstream merge](https://github.com/more-itertools/more-itertools/commit/a734e4c87fd077191dbb1a81a41d3b0346ed48f6)
under the [MIT license](LICENSE). The bundle retains 2162 original commits
and only two branch heads. The branch names are local labels.

| Ref | Original object | Exclusive commits |
| --- | --- | ---: |
| `migration` | `c2dd3e483d53bf4f6692c5d2315eaecc5516599e` | 10 |
| `release` | `8c1a6ef241b51ff055e89219f050ccf4f15f37f6` | 11 |
| Merge base | `0b34b647a42ed950a35ceee43b8806e8a159f696` | |

To rebuild from a trusted upstream clone containing both parents, use a
fresh bare repository with only these two refs and run
`git bundle create repository.bundle refs/heads/migration refs/heads/release`.
The historical merge is excluded. Its [reference patch](evaluation/reference.patch)
is the first-parent diff for `more_itertools/recipes.py`.
Qualification replays the merge. The infrastructure test verifies the exact
reference tree. Candidate resolutions are judged by behavior and Git invariants,
without requiring the historical text or running the full upstream test suite.
