# Pinned upstream public schema

Verbatim `docs/audit/execution-summary-v1.schema.json` from
https://github.com/nico97118/git-ez-go at
`c96500756e4aa3454798c4fb6423c32593a80e52` (main inspected 2026-11-29).
See `provenance.json` for SHA-256, public version and outer audit version.
Upstream project-owned material is GPL-3.0-only; this repository's LICENSE
contains those terms. Public synthetic examples are retained under
`tests/fixtures/audit/` from the same revision. No Go packages are imported.

To update: inspect a pinned main commit's contract guide, schema, implementation
and examples; replace the schema verbatim; update provenance and fixtures; review
allowlisted fields, semantic checks and metric definitions; run deterministic,
Docker and optional actual-binary qualification using a binary built from that
same revision. An unsupported public version is never accepted by guesswork.
Compatible optional fields remain ignored until deliberately supported. Normal
benchmark execution requires neither a source checkout nor network schema access.
