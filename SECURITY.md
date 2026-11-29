# Security Policy

## Supported Versions

Security updates and patches are provided for the latest minor release series:

| Version | Supported |
|---|---|
| `1.1.x` | :white_check_mark: Supported |
| `< 1.1.0` | :x: Unsupported |

---

## Reporting a Vulnerability

**Please do not report security vulnerabilities through public GitHub issues or discussions.**

If you discover a security issue in `x2t` (such as credential leakage, access-control bypass, command/path injection, or unsafe handling of untrusted media metadata), please report it privately using **GitHub Private Vulnerability Reporting**:

1. Go to the [Security Advisories](https://github.com/TheMRVX/x2t/security/advisories) tab.
2. Click **"Report a vulnerability"** (or visit `https://github.com/TheMRVX/x2t/security/advisories/new`).
3. Provide a clear description, steps to reproduce, affected versions, and potential impact.

### What to Expect

- **Acknowledgment:** Within **48–72 hours** of your report.
- **Triage & Updates:** We will assess severity, confirm reproducibility, and keep you informed as a fix is prepared.
- **Coordinated Disclosure:** Once a patch is released, we will publish a security advisory crediting your discovery (unless you prefer to remain anonymous).

---

## Security Scope & Best Practices for Operators

When self-hosting `x2t`:

- Never commit `.env`, SQLite databases, Pyrogram `.session` files, or Twitter cookies (`TWITTER_AUTH_TOKEN`, `TWITTER_CT0`) to version control.
- Use `IS_PRIVATE=true` and explicit `ADMIN_IDS` / `ALLOWED_USER_IDS` when running a private bot instance.
- Keep `yt-dlp` and container base images up to date to receive upstream security fixes.
