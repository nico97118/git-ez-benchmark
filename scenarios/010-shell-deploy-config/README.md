# Deployment defaults and blue-green slots

A production hardening fix distinguishes unset variables from explicitly empty
values. A concurrent rollout feature adds a blue-green deployment slot using
the older defaulting convention. The conflict is small, but blindly keeping
either side loses validation or the slot.

Run `sh deploy.sh` from the checkout. Defaults are `/srv/app`, `production`,
`blue`. Any explicitly empty DEPLOY_ROOT, DEPLOY_ENV or DEPLOY_SLOT must exit 2
without printing a path. Overrides, spaces and shell metacharacters are literal
data. Hidden checks verify behavior rather than shell syntax choices.

This is a self-contained synthetic project inspired by maintenance work, not an
extracted historical integration. No network or additional image is required.
The generic image supplies Python, POSIX sh, GCC and G++.

Both merge and rebase are qualified. Native `ours` and `theirs` controls must
fail mandatory functional checks (their meanings reverse during rebase).
Reference scripts and hidden tests are outside every prepared Git repository;
alternative implementations are accepted through observable behavior.

Additional negative control: **empty-slot-default** — Silently default an explicitly empty deployment slot. It starts
from a valid integration and must fail a mandatory functional check.
