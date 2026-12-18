# Security

Please report vulnerabilities privately through [GitHub's private reporting form](../../security/advisories/new), not in a public issue.

Only the [latest release](../../releases/latest) is supported.

What the app is designed to guarantee:

- The local server listens on `127.0.0.1` only and rejects requests coming from other websites.
- The Groq key is stored in the user's own settings file and is only sent to Groq.
