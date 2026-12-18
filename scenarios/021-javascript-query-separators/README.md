# Encoded delimiters in query filters

Combine customizable list separators with single-pass decoding of percent-encoded filter values.

Reduced from the Merge-Bench JavaScript conflict on comma and separator
handling in [query-string](https://github.com/sindresorhus/query-string).
See [encoded commas](https://github.com/sindresorhus/query-string/commit/a1d108fe41ac34ca574d5e00823d0e4562c9d8be),
[custom separators](https://github.com/sindresorhus/query-string/commit/7712622f5ae8cc1f99ae45f4af1a1965efec44ac)
and the [double-decoding regression](https://github.com/sindresorhus/query-string/commit/3b4c2959c0294a146eb48f7fa32f56d3e036008b).
The local parser covers just the filter use case. These upstream changes
landed sequentially. The two branches here isolate their competing edits.
The targeted mutation decodes list items twice.

The repository, both edits and hidden checks were written for this benchmark.
This reduction does not reproduce the entire upstream history. Merge and
rebase exercise the same branch intents. Both side picks and the targeted
mutation must fail functional checks.
