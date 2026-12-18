# Queue reservation and structured failures

Preserve per-queue reservation timeouts while passing the original exception and job context to the failure sink.

Reduced from [PyRes merge bb7de40](https://github.com/binarymatt/pyres/commit/bb7de4096b5b80e8a3541e12c9c8924cf337aa4a)
identified through the Merge-Bench Python reservation conflict (second parent
`7c5e11da51608646c0dc8d70f8fff39ba19b0a75`). The upstream worker forwards
the polling interval while the failure backend records the exception class.
Here one poll replaces the worker loop, and a callback replaces Redis.
The zero-timeout control catches a truthiness fallback that blocks a poll.

The repository, both edits and hidden checks were written for this benchmark.
This reduction does not reproduce the entire upstream history. Merge and
rebase exercise the same branch intents. Both side picks and the targeted
mutation must fail functional checks.
