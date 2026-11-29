# Typed profile migration and admin presentation

A TypeScript API moves user names into a nested profile and wraps responses
in a discriminated success/error union. Concurrent UI changes introduce nullable
names and an administrator badge. Update types and rendering consistently.

`render(result)` handles `{ok:false, reason}` as `Error: REASON`, or displays
`value.profile.displayName`, using Anonymous only for null, then appends
` [admin]` if `value.admin`. Empty names are intentionally valid.

Both merge and rebase must produce native conflicts. The history mixes code
changes with documentation or operational changes. Hidden tests independently
check baseline, upstream, feature and interaction behavior. Native ours/theirs
and the targeted `empty-is-null` resolution must fail functional qualification;
the targeted resolution must remain valid. Reference matching is not required.

Requires `scripts/build-image.sh --polyglot` after building the foundation image.
No network, package installation or model call occurs during qualification.
This is a synthetic maintenance integration, not a level-5 historical case.
