# Clean integration

Difficulty 1. A no-conflict control: independent files must both survive.

Functional expectations:

- `existing`: `app.base() == "base"`
- `upstream`: `__import__("upstream").greeting() == "hello"`
- `feature`: `__import__("feature").farewell() == "goodbye"`

Qualification applies a hidden reference at each conflict stop. A declared invalid-resolution script deletes the feature after integration; its feature check must fail. Native side controls are inapplicable without a conflict.
