# Reading reports side by side

Each launch owns one [portable report](results.md). Open the HTML files side by
side or inspect the JSON files directly. The benchmark neither searches other
launches nor combines results. There is no automatic comparator in this version.

1. Match the scenario ID, operation ID and repetition. Case numbers are local
   to one launch. Compare the scenario and evaluation fingerprints, initial
   Git state digest, execution contract and evaluation revision.
2. Check the git-ez binary hash, container image IDs, resource and agent limits,
   visible check digest, provider, network and model settings digest. Record
   which variable you intended to change. Digests detect differences but cannot
   reconstruct the inputs. Keep the original profiles privately.
3. Compare successful executions against the planned count for each behavior.
   An expected arbitration can succeed without an integration. Distinguish an
   unjustified refusal from an infrastructure incident or a failing hidden test.
4. Compare durations and token counts with their coverage. Partial token totals
   are lower bounds. A re-evaluation inherits the original model consumption.

Older grouped results remain in place. Keep their exported HTML for consultation
or use the corresponding historical checkout. This release does not read,
migrate, prune or refresh those groups.
