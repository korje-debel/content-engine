# Security Policy

## Supported versions

The latest released `0.x` version receives security fixes. content-engine is
pre-1.0; pin a version in production and review the [changelog](CHANGELOG.md)
before upgrading.

## Reporting a vulnerability

Please **do not open a public issue** for security vulnerabilities.

Report privately via [GitHub Security Advisories](https://github.com/korje-debel/content-engine/security/advisories/new),
or email **nate@tesfa.ai** with:

- a description of the issue and its impact,
- steps to reproduce, and
- any suggested remediation.

We aim to acknowledge reports within 3 business days and to ship a fix or
mitigation for confirmed issues as promptly as we can. We'll credit reporters in
the release notes unless you prefer to remain anonymous.

## Handling secrets

- API keys are read from environment variables (`OPENROUTER_API_KEY`,
  `ANTHROPIC_API_KEY`) or a provider's own credential store. They are never
  written to disk, logged, or committed.
- Generated documents and the company brain are written only inside the target
  workspace. Rendered outputs are gitignored by the scaffolded `.gitignore`.
- Fact `visibility` tags gate what leaves the brain; treat `internal` facts
  accordingly when building integrations.

If you find a case where a secret could leak into logs, output, or version
control, please report it as a vulnerability.
