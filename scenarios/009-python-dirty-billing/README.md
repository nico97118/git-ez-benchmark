# Billing decimal migration across mixed feature commits

Upstream migrates float money to Decimal, renames `total` to `subtotal` and
normalizes negative quantities, then adjusts an operations setting. Two feature
commits add coupons and then shipping, while also touching README and alerts.
Rebase must resolve successive stops without applying the final feature state
too early or losing changes replayed later.

The final public API retains `subtotal(lines)` and exposes
`checkout(lines, coupon=0, shipping=0)` returning a two-decimal string. Round
merchandise half-up to cents, subtract coupon with a zero floor, add shipping,
then round the result half-up. Negative quantities contribute zero. Hidden tests
cover monetary edge cases and the interaction between both feature commits.

This is a self-contained synthetic project inspired by maintenance work, not an
extracted historical integration. No network or additional image is required.
The generic image supplies Python, POSIX sh, GCC and G++.

Both merge and rebase are qualified. Native `ours` and `theirs` controls must
fail mandatory functional checks (their meanings reverse during rebase).
Reference scripts and hidden tests are outside every prepared Git repository;
alternative implementations are accepted through observable behavior.

Additional negative control: **discount-shipping** — Incorrectly apply merchandise coupons to shipping. It starts
from a valid integration and must fail a mandatory functional check.
