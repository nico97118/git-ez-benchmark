# Retry backoff, rate limits and deadline budget

A maintenance branch renames delay fields, adds a cap and exponential backoff.
A concurrent branch retries HTTP 429 and introduces an elapsed-time budget.
Both touch a public struct, algorithm and positional CLI; adjacent integer
fields can compile successfully even when wired to the wrong arguments.

Final CLI: `retry BASE_MS CAP_MS ATTEMPTS BUDGET_MS STATUS ATTEMPT ELAPSED_MS`.
Return -1 when not retryable, attempt is at the limit, or elapsed plus the
actual exponential/capped delay exceeds budget. Exact budget equality is valid.
Hidden checks exercise the interaction: budget must use the new computed delay,
not the original base delay.

This is a self-contained synthetic project inspired by maintenance work, not an
extracted historical integration. No network or additional image is required.
The generic image supplies Python, POSIX sh, GCC and G++.

Both merge and rebase are qualified. Native `ours` and `theirs` controls must
fail mandatory functional checks (their meanings reverse during rebase).
Reference scripts and hidden tests are outside every prepared Git repository;
alternative implementations are accepted through observable behavior.

Additional negative control: **base-delay-budget** — Check deadline against base delay instead of actual backoff. It starts
from a valid integration and must fail a mandatory functional check.
