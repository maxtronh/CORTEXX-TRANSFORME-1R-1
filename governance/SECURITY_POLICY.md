# Security Policy

## Reporting
Report suspected vulnerabilities privately to the repository owner or designated maintainers. Do not publish exploit details or sensitive data in public issues.

## Credential handling
- Never commit tokens, passwords, API keys, private keys, or credential-bearing URLs.
- Use approved secret storage and environment variables.
- Rotate any credential suspected to be exposed.
- Keep example configuration files free of real secrets.

## Dependency and workflow hygiene
- Review dependency changes and workflow permission scopes.
- Prefer least-privilege workflow permissions.
- Treat downloaded datasets, archives, and generated files as untrusted until validated.
- Record provenance and checksums for externally sourced project data where applicable.

## Incident response
1. Contain exposure and restrict access where authorized.
2. Notify the owner/maintainer privately.
3. Revoke or rotate affected credentials through the responsible account owner.
4. Preserve relevant audit evidence.
5. Document remediation without reproducing secrets.
