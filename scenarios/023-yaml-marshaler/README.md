# Top-level nulls across go-yaml's Marshaler migration

The `marshaler-v2` branch replaces `Getter.GetYAML` with `Marshaler.MarshalYAML`.
The `nil-document` branch fixes a panic when marshaling a top-level nil on v1.
Git stops in both `encode.go` and `encode_test.go`. The v2 interface contract
in `yaml.go` and the tests on both sides specify the behavior.

A nil document must produce `null` before reflection tries to inspect an
invalid value. A custom marshaler can also return nil. Its error, if any,
must reach the caller unchanged. The incoming regression belongs in the
v2 encoder suite. Choosing v2 alone loses the guard. Choosing v1 or the
common base brings back the removed getter API.

## Offline checks

Run `./bench qualify 023` with the polyglot image. Five independent Go tests
exercise nulls, zero values, replacement values, callback counts, error
identity, ordered maps and Unicode. Four additional controls compile but
handle nil only at the root, swallow errors, bypass custom marshaling or drop
the incoming regression. A root-only fix passes the historical table while a
nil value inside an ordered map still panics.

The historical suite depends on `gopkg.in/check.v1`. The evaluator runs the
candidate's `marshalTests` table with Go's standard testing package instead.
It checks that the table retains the nil case and uses the v2 package.
In the temporary test adapter only, the embedded fixture type `inlineC` is
exported as `InlineC` so Go 1.19 exposes its field to reflection. The expected
YAML, implementation and checkout stay unchanged. No dependency download or
reference-tree comparison is needed to evaluate a candidate.

## Provenance

[go-yaml merge b6b591a](https://github.com/go-yaml/yaml/commit/b6b591a3c0ec0452719f4d4555a3e084fd9f12fb)
from 23 September 2014. The bundle preserves the original 145 ancestor
commits, including the early C sources, and only the two parent refs.
See the upstream [LGPLv3 license with linking exception](LICENSE) and
[libyaml notice](LICENSE.libyaml). The historical vendored libyaml tree
also retains its license and build tool notices.

| Ref | Original object | Exclusive commits |
| --- | --- | ---: |
| `marshaler-v2` | `de3643d77b438c6f0f69f350c437639a300b5e73` | 12 |
| `nil-document` | `5206f6dd03423b3a5462a2a4286a4efae8abe347` | 1 |
| Merge base | `fc7f19eff1782a0beae3065097c776183e7d01d0` | |

To rebuild in a trusted clone, set the two local branches to those parents,
then run `git bundle create repository.bundle refs/heads/marshaler-v2 refs/heads/nil-document`.
The [reference patch](evaluation/reference.patch) is the upstream diff from
the first parent to the merge for the two conflicted files. Only this
reference must reproduce tree `3a324939e78e7ed5e6a6ea8eacd5d17938452265`.
