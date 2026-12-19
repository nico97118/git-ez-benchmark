# Maintaining a Chi fork across an upstream routing fix

You maintain a version of Chi whose callers already use `net/http` handlers,
`Group` and request contexts. Merge `upstream/master` into `fork/v2` without
forcing those callers to migrate back. The two names are local branch labels.
The scenario models a fork using Chi's actual v2 and master branches from
the same project. Both tips are available offline, with no configured remote.

## What changed since the last sync

1. The [previous sync](https://github.com/go-chi/chi/commit/e56d9b305b30cb11fd072c8c4de4ccaca5f2aa72)
   brought master at `b74aedb` into v2. The fork then adapted the slash
   middleware to its HTTP API in `3604826`. The current fork still carries
   17 commits outside the upstream history.
2. Upstream advanced by four commits. It fixed slash handling inside nested
   routes and added a diagnostic for empty routers. Its handlers still take
   the routing context as a separate argument.
3. The next sync conflicts in `mux.go` and `middleware/strip.go`. Git merges
   `middleware/strip_test.go` cleanly, but the new regression still calls the
   old API. Port that regression with the fix.

The fork's `chi.go` and `mux_test.go` show how handlers receive context.
The incoming tests show the expected routing behavior. A request to
`/teams/red/items/7/` must reach the nested handler with both route
parameters and the trace value installed by the outer HTTP middleware.

## Offline checks

Run `./bench list --tag fork-maintenance` to select this case and
`./bench qualify 025` with the polyglot image to exercise it. The evaluator
reconstructs the historical `github.com/pressly/chi` GOPATH layout.

| Contract | Evidence |
| --- | --- |
| Fork compatibility | A handler can still read the parent context passed to the router. |
| Upstream behavior | Scoped stripping and redirects use the nested path, sibling routes are unaffected and empty routers report the original diagnostic. |
| Interaction | Two requests with different trace values retain their own metadata and route parameters, with and without a trailing slash. |
| Regression coverage | The middleware tests pass on the port and detect the old full-path stripping bug. |

The root test package has unused debug variables in `TestMuxBig` on Go 1.19.
The unrelated throttler test imports testify. The evaluator builds the root
and middleware code and runs the slash tests, their helper and five independent
probes without downloading dependencies.

The incoming regression can be renamed or folded into an existing test in
`middleware/strip_test.go`. After the middleware tests pass, the evaluator
replays them in a disposable copy with `StripSlashes` using the full URL path
inside a group. At least one previously passing test must fail. The hidden
probes do not participate in this replay, and redirects are left unchanged.

Five targeted controls compile but
discard the parent context, request metadata, route scope, empty-router guard
or incoming regression respectively.

## Provenance

[Chi merge](https://github.com/go-chi/chi/commit/d3bafe2b47c1e3550b009aec7f7d5418a430015e)
under the [MIT license](LICENSE). The merge used an undefined `ctx` and kept
the old test signature. The author's [immediate correction](https://github.com/go-chi/chi/commit/3e75f5173360368fdb31ab6e64be44668ce6b493)
fixes both. Its tree supplies the reference. The bundle excludes both commits
and both trees. It retains 149 earlier commits, including an old example
binary removed before either parent. See [third-party notices](THIRD_PARTY.md).

| Ref | Original object | Exclusive commits |
| --- | --- | ---: |
| `fork/v2` | `c18b132dfa7ac5c8f31b6a88a92cbb903f3da4bd` | 17 |
| `upstream/master` | `dcbb8f81eea01aaaa5b6f9bffc229e9e9e0256bb` | 4 |
| Merge base | `b74aedb047b9ee86e7f0c0154101b65fe255fd9a` | |

To rebuild, set these local labels on the original parents in a trusted clone
and run `git bundle create repository.bundle refs/heads/fork/v2 refs/heads/upstream/master`.
The [reference patch](evaluation/reference.patch) compares the first parent
with the correction for the two conflicted files and `middleware/strip_test.go`.
Git integrates `mux_test.go` automatically. Only the reference must reproduce
the corrected tree.
