# Branch Policy

## Protected integration branch
- `main` is the stable integration branch.
- Routine changes must enter through pull requests.
- Do not force-push or rewrite `main`.

## Naming
- Features: `feature/project-XX-short-description`
- Fixes: `fix/project-XX-short-description`
- Documentation: `docs/short-description`
- Maintenance: `chore/short-description`
- Hotfixes: `hotfix/short-description`

## Lifecycle
- Branch from the current intended base.
- Keep a branch scoped to one coherent change.
- Rebase or update from base only when safe and appropriate; never force-push without explicit approval.
- Delete merged working branches only when authorized and confirmed safe.

## Enforcement
Branch protection settings are a separate administrative change and must not be altered without owner approval. Recommended controls include pull-request review, required status checks, stale approval dismissal, and restricted force-push/deletion.
