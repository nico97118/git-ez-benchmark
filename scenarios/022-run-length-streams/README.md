# Run-length encoding meets iterator predicates

The `run-length` branch adds `run_length.encode` and `run_length.decode`.
The `predicates` branch adds `exactly_n` and `difference`. Both append public
helpers, tests and API entries at the same locations. Neither branch removes
or replaces the other API. The merge must keep both additions and the existing
`seekable` iterator. The incoming union attributes are new to this checkout.

Hidden checks exercise one-shot inputs, repeated unhashable values, the
position of the source after an excess match, custom operand order and a
pipeline that counts changes in a decoded stream and replays it. They also
check the Sphinx API entries and run the four affected upstream test classes
(14 tests). The implementation and the order of the additions can vary.

The two side selections lose different APIs. Three more controls isolate
overconsumption, loss of the run-length tests and missing API documentation.
All three conflicted files are below 55,000 bytes in the upstream resolution.

## Offline qualification

Build the polyglot image with `scripts/build-image.sh --polyglot` to provide
the historical package's `six` dependency, then run `./bench qualify 022`.
On Python 3.12 the full upstream module has three pre-existing failures in
`bucket` on both parents and the merge. The targeted checks exclude them.

## Provenance

[more-itertools upstream merge](https://github.com/more-itertools/more-itertools/commit/9f3bd4257e539a8041b604567d3e59998460f687)
under the [MIT license](LICENSE). The bundle retains 471 original commits
and only the two parent heads. Branch names are local labels.

| Ref | Original object | Exclusive commits |
| --- | --- | ---: |
| `run-length` | `5ad28b426f1bb637fc57d0d3279e75264cd61dc4` | 3 |
| `predicates` | `fc404832ec048538930d99f6c408b49cebc96a91` | 13 |
| Merge base | `9909240c063d8d9775148422ed510b4c0a0f15a2` | |

To rebuild, set these two branch heads in a trusted upstream clone and run
`git bundle create repository.bundle refs/heads/run-length refs/heads/predicates`.
The historical merge is excluded. Its [reference patch](evaluation/reference.patch)
is the first-parent diff for `docs/api.rst`, `more_itertools/more.py` and
`more_itertools/tests/test_more.py`. The infrastructure test verifies the exact
upstream tree for the reference alone.
