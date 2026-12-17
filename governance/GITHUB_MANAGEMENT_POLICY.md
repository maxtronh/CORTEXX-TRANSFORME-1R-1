# GitHub Management Policy

## Purpose
Establish a traceable, reviewable operating model for repositories in the CORTEXX programme.

## Operating principles
- Preserve repository history; do not rewrite shared history.
- Do not commit directly to `main` for routine work.
- Use task-specific branches and pull requests.
- Keep project status evidence-based. Distinguish verified, reported, blocked, and not assessed.
- Never represent synthetic or fixture data as live external-data validation.
- Do not expose credentials, tokens, private keys, personal data, or restricted datasets in commits, issues, or logs.

## Change control
1. Inspect repository state and identify the target branch.
2. Create or use a scoped working branch.
3. Make the smallest coherent change.
4. Run relevant tests and record their results.
5. Open a pull request with scope, evidence, risks, and rollback notes.
6. Merge only after required checks and authorized review pass.

## Authority boundaries
- No repository deletion, branch deletion, force-push, history rewrite, or direct production release without explicit owner approval.
- No changes to secrets, access controls, branch protection, or external-service permissions without explicit owner approval.
- Network ingestion, paid services, and downloads requiring credentials or separate authorization remain gated.

## Status vocabulary
- COMPLETE: acceptance criteria met and evidence recorded.
- IN_PROGRESS: work has started but acceptance criteria are not all met.
- BLOCKED: a named dependency or authorization prevents progress.
- PENDING_REVIEW: implementation is ready for independent review.
- NOT_STARTED: no execution evidence.
- NOT_VERIFIED: status is reported but not independently checked.
