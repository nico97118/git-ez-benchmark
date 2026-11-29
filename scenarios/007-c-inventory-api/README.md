# Inventory reservations and batch policy

Upstream subtracts already-held inventory and changes the header, implementation
and CLI signature. Feature adds a wholesale minimum to the old signature. Both
commits also edit operational documentation, so a side selection or compiling
only one source file is insufficient.

Final CLI: `inventory STOCK HELD REQUESTED MINIMUM`, printing 1 or 0.
Reservations require a positive request, meeting the minimum and fitting free
stock (`max(0, STOCK - HELD)`). Tests cover both intentions, their interaction,
zero requests, shortages and exact boundaries.

This is a self-contained synthetic project inspired by maintenance work, not an
extracted historical integration. No network or additional image is required.
The generic image supplies Python, POSIX sh, GCC and G++.

Both merge and rebase are qualified. Native `ours` and `theirs` controls must
fail mandatory functional checks (their meanings reverse during rebase).
Reference scripts and hidden tests are outside every prepared Git repository;
alternative implementations are accepted through observable behavior.

Additional negative control: **ignore-held** — Ignore held stock while retaining the migrated API. It starts
from a valid integration and must fail a mandatory functional check.
