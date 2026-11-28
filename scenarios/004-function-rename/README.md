# Function rename and behavior change

Difficulty 2. Upstream and feature modify overlapping native Git content. Choosing one side loses an intention.

Functional expectations:

- `existing`: `__import__("client").run(3) == 6`
- `rename`: `app.total(2) == 4`
- `upstream`: `__import__("client").run(-3) == 0`
- `edge`: `app.total(0) == 0`

Qualification applies a hidden reference at each conflict stop. Both native side controls must fail functional evaluation. During rebase ours is the upstream/replayed state and theirs is the feature commit.
