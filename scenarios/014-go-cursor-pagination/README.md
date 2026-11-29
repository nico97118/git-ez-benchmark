# Cursor pagination and archived item filtering

A Go repository introduces stable cursor pagination while a feature branch
filters archived records. The page limit must apply to visible records after
both cursor selection and filtering, and callers must retain their input slice.

`List(items, after, limit, includeArchived)` returns items ordered by ascending
ID, exclusively after the cursor. Nonpositive limits return an empty page.
No Go modules or network dependencies are required.

Both merge and rebase must produce native conflicts. The history mixes code
changes with documentation or operational changes. Hidden tests independently
check baseline, upstream, feature and interaction behavior. Native ours/theirs
and the targeted `drop-archive-filter` resolution must fail functional qualification;
the targeted resolution must remain valid. Reference matching is not required.

Requires `scripts/build-image.sh --polyglot` after building the foundation image.
No network, package installation or model call occurs during qualification.
This is a synthetic maintenance integration, not a level-5 historical case.
