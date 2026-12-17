# Release Policy

A release may be prepared only from an identified commit on an approved integration branch.

## Minimum release evidence
- Scope and change summary.
- Exact source commit and version/tag.
- Relevant automated test and CI results.
- Known limitations, unresolved defects, and data provenance.
- Installation or deployment instructions.
- Rollback or recovery procedure.

## Release gates
- Required reviews and checks pass.
- No unresolved critical security finding.
- External-data and model claims match the evidence actually collected.
- Owner approval is recorded where the project requires it.

Do not create public releases, publish packages, deploy services, or change production infrastructure without explicit owner authorization.
