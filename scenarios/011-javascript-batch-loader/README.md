# Asynchronous batch loading and partial failures

A JavaScript data loader is parallelized and deduplicated upstream while a
feature branch adds partial failure handling. Integrate both without changing
output order or leaking cache state across batches.

`loadMany(ids, load, fallback = null)` returns one slot per input. Distinct keys
start concurrently, duplicate keys share one request per invocation, and failed
loads produce the exact fallback value, including 0. No requests for empty input.

Both merge and rebase must produce native conflicts. The history mixes code
changes with documentation or operational changes. Hidden tests independently
check baseline, upstream, feature and interaction behavior. Native ours/theirs
and the targeted `drop-fallback` resolution must fail functional qualification;
the targeted resolution must remain valid. Reference matching is not required.

Requires `scripts/build-image.sh --polyglot` after building the foundation image.
No network, package installation or model call occurs during qualification.
This is a synthetic maintenance integration, not a level-5 historical case.
