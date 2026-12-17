# Commit Policy

Use concise, imperative, scoped commit messages.

Recommended format:
`type(scope): imperative summary`

Common types:
- `feat`: new capability
- `fix`: defect correction
- `docs`: documentation
- `test`: tests or fixtures
- `refactor`: behavior-preserving restructuring
- `build`: build and dependency configuration
- `ci`: automation and workflows
- `chore`: maintenance

Guidance:
- Keep each commit focused and reviewable.
- Explain non-obvious rationale in the body.
- Reference issue or project identifiers where available.
- Do not include secrets, credentials, personal data, or generated bulk artifacts.
- Do not claim tests passed unless they were actually run; record skipped tests and reasons.
