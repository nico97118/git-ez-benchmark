# Derangements meet the 10.6 release

The feature branch split one permutation API into four, revised duplicate
handling and repeatedly fixed tests and exports. The release updated Python
typing, reformatted code and repaired strict counted sampling. The upstream
.gitattributes union driver combines more.py without asking Git to mark
it unresolved. Inspect that result alongside the conflicts in more.pyi and
tests/test_more.py.

The hidden probes distinguish positions from values and check multiplicity,
strict sampling and public stub exports. The targeted control drops one
stub export while leaving the runtime untouched.

## Provenance

[more-itertools upstream merge](https://github.com/more-itertools/more-itertools/commit/990789286d698c8e23a5c199dc97be4be8c9108d)
under the [MIT license](LICENSE). The bundle retains 1902 original commits
and only two branch heads. The branch names are local labels.

| Ref | Original object | Exclusive commits |
| --- | --- | ---: |
| `feature` | `4d35fecab36928e3a5cf31e90b6c12eaafbedbed` | 17 |
| `release` | `1681cea3cd8fd1bfce41ac5db3987ae919d51b84` | 23 |
| Merge base | `f36c88fe03688fa442154ef14f429bcfa4c38525` | |

To rebuild from a trusted upstream clone containing both parents, use a
fresh bare repository with only these two refs and run
`git bundle create repository.bundle refs/heads/feature refs/heads/release`.
The historical merge is excluded. Its [reference patch](evaluation/reference.patch)
is the first-parent diff for `more_itertools/more.py` and `more_itertools/more.pyi`.
Qualification replays the merge. The infrastructure test verifies the exact
reference tree. Candidate resolutions are judged by behavior and Git invariants,
without requiring the historical text or running the full upstream test suite.
