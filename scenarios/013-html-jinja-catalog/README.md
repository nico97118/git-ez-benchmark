# Escaped catalog templates and stock controls

A catalog template is split into reusable Jinja2 macros while HTML escaping
is enabled. A concurrent merchandising change adds stock-aware buttons and an
optional promotion banner to the original inline markup.

`render(context)` returns HTML for title, products (sku/name/stock) and promotion.
Untrusted title, product and promotion text must stay escaped. Product identity
uses data-sku, out-of-stock buttons are disabled, and empty promotions/catalogs
do not invent content. Preserve semantics across template boundaries.

Both merge and rebase must produce native conflicts. The history mixes code
changes with documentation or operational changes. Hidden tests independently
check baseline, upstream, feature and interaction behavior. Native ours/theirs
and the targeted `unsafe-card` resolution must fail functional qualification;
the targeted resolution must remain valid. Reference matching is not required.

Requires `scripts/build-image.sh --polyglot` after building the foundation image.
No network, package installation or model call occurs during qualification.
This is a synthetic maintenance integration, not a level-5 historical case.
