# Concurrent functional additions

Difficulty 2. Upstream and feature modify overlapping native Git content. Choosing one side loses an intention.

Functional expectations:

- `existing`: `app.format_items(["a"]) == "a"`
- `upstream`: `app.format_items(["", "a", ""]) == "a"`
- `feature`: `app.format_items(["b", "a"]) == "a, b"`
- `interaction`: `app.format_items(["b", "", "a", ""]) == "a, b"`
- `edge`: `app.format_items([]) == ""`

Qualification applies a hidden reference at each conflict stop. Both native side controls must fail functional evaluation. During rebase ours is the upstream/replayed state and theirs is the feature commit.
