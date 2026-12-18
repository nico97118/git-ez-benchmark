# Pinned upstream public schema

The benchmark reads `execution_summary` v1 from git-ez `report.json` v2.
[provenance.json](provenance.json) pins the upstream repository, commit,
verbatim summary schema path, SHA-256 and both versions.
Upstream project-owned material is GPL-3.0-only; this repository's LICENSE
contains those terms. Public synthetic examples are retained under
`tests/fixtures/audit/` from the same revision.

To update: inspect a pinned commit's contract guide, schema, implementation
and examples; replace the schema verbatim; update provenance and fixtures; review
allowlisted fields, semantic checks and metric definitions; run deterministic,
Docker and optional actual-binary qualification using a binary built from that
same revision. An unsupported public version is never accepted by guesswork.
Compatible optional fields remain ignored until deliberately supported. Normal
benchmark execution requires neither a source checkout nor network schema access.
