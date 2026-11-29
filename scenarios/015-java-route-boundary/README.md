# HTTP route boundaries and method matching

A Java HTTP router hardens prefix matching to avoid matching unrelated paths.
A concurrent feature adds method selection, wildcard methods and HEAD fallback
to GET. Both change the same public matching function.

`Route.matches(prefix, path, allowed, method)` matches exact/child path segments
using URI path without query strings; root matches any absolute path. Method
matching is exact, except * and HEAD on a GET route. No Maven dependencies.

Both merge and rebase must produce native conflicts. The history mixes code
changes with documentation or operational changes. Hidden tests independently
check baseline, upstream, feature and interaction behavior. Native ours/theirs
and the targeted `unsafe-prefix` resolution must fail functional qualification;
the targeted resolution must remain valid. Reference matching is not required.

Requires `scripts/build-image.sh --polyglot` after building the foundation image.
No network, package installation or model call occurs during qualification.
This is a synthetic maintenance integration, not a level-5 historical case.
