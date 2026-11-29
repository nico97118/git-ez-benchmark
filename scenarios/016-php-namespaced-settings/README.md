# Namespaced settings and explicit null values

A PHP configuration reader begins distinguishing explicit null from missing
keys. A feature branch moves configuration into independent namespaces using
the previous null-coalescing convention. Preserve both behaviors.

`setting(config, section, key, default)` returns the section value when its key
is present, including null, false, zero or an empty string. Only absent keys
or sections use the default. No Composer dependencies.

Both merge and rebase must produce native conflicts. The history mixes code
changes with documentation or operational changes. Hidden tests independently
check baseline, upstream, feature and interaction behavior. Native ours/theirs
and the targeted `null-is-missing` resolution must fail functional qualification;
the targeted resolution must remain valid. Reference matching is not required.

Requires `scripts/build-image.sh --polyglot` after building the foundation image.
No network, package installation or model call occurs during qualification.
This is a synthetic maintenance integration, not a level-5 historical case.
