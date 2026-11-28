# API signature migration

Difficulty 3. Upstream and feature modify overlapping native Git content. Choosing one side loses an intention.

Functional expectations:

- `feature`: `app.cost([(3, 2)]) == 6`
- `upstream`: `app.cost([(3, 2)], discount=2) == 4`
- `cross-file`: `__import__("client").run() == 8`
- `edge`: `app.cost([], discount=9) == 0`
- `clamp`: `app.cost([(1, 1)], discount=5) == 0`

Qualification applies a hidden reference at each conflict stop. Both native side controls must fail functional evaluation. During rebase ours is the upstream/replayed state and theirs is the feature commit.
