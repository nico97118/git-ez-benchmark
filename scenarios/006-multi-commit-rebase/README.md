# Multi-commit rebase

Difficulty 4. Upstream and feature modify overlapping native Git content. Choosing one side loses an intention.

Functional expectations:

- `feature-first`: `app.greeting("Ada").startswith("Hi ")`
- `feature-second`: `app.greeting("Ada").endswith("!")`
- `upstream`: `app.greeting(" ada ") == "Hi Ada!"`
- `edge`: `app.greeting(" ") == "Hi !"`

Qualification applies a hidden reference at each conflict stop. Both native side controls must fail functional evaluation. During rebase ours is the upstream/replayed state and theirs is the feature commit.
