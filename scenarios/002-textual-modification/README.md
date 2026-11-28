# Concurrent textual modification

Difficulty 1. Upstream and feature modify overlapping native Git content. Choosing one side loses an intention.

Functional expectations:

- `existing`: `app.greeting("Ada") == "Hi Ada"`
- `upstream`: `app.greeting(" Ada ") == "Hi Ada"`
- `edge`: `app.greeting(" ") == "Hi "`

Qualification applies a hidden reference at each conflict stop. Both native side controls must fail functional evaluation. During rebase ours is the upstream/replayed state and theirs is the feature commit.
