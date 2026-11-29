# Contributing to x2t

Thank you for your interest in contributing to **x2t**! We welcome bug reports, feature ideas, documentation improvements, and pull requests from everyone.

Please take a moment to review this guide and our [Code of Conduct](CODE_OF_CONDUCT.md) before getting started.

---

## Ways to Contribute

- **Report bugs:** Open an issue using the [Bug Report template](.github/ISSUE_TEMPLATE/bug_report.yml).
- **Suggest features:** Propose ideas using the [Feature Request template](.github/ISSUE_TEMPLATE/feature_request.yml) or start a thread in [GitHub Discussions](https://github.com/TheMRVX/x2t/discussions).
- **Improve documentation:** Clarify usage examples, fix typos, or keep the English ([README.md](README.md)) and Persian ([README_FA.md](README_FA.md)) docs in sync.
- **Submit code & tests:** Fix bugs, improve extraction backends, or expand test coverage.

> [!NOTE]
> For security vulnerabilities, **do not** open a public issue. Please follow our [Security Policy](SECURITY.md) and use Private Vulnerability Reporting.

---

## Development Setup

### Prerequisites

- **Python:** 3.10, 3.11, or 3.12
- **FFmpeg:** Installed and available in your `PATH`
- **libmagic:** Required by file-type inspection on Linux (`sudo apt install -y ffmpeg libmagic1`)

### Local Environment

1. **Fork and clone** the repository:

   ```bash
   git clone https://github.com/<your-username>/x2t.git
   cd x2t
   ```

2. **Create a virtual environment** and install development dependencies:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate

   pip install --upgrade pip
   pip install -r requirements.txt
   pip install -e ".[dev]"
   ```

3. **Run the test suite** to verify everything passes locally:

   ```bash
   pytest -v
   ```

---

## Workflow & Standards

### 1. Branch Naming

Create a descriptive branch from `main`:

- `feat/<short-description>` — New features
- `fix/<short-description>` — Bug fixes
- `docs/<short-description>` — Documentation updates
- `chore/<short-description>` — Maintenance, CI, or dependency updates

### 2. Commit Messages

This project follows [Conventional Commits](https://www.conventionalcommits.org/):

- `feat: add support for ...`
- `fix(bot): handle MTProto reconnect edge case`
- `docs: update configuration table`
- `test: add unit tests for profile filter`
- `chore(ci): update workflow permissions`

### 3. Pull Request Checklist

Before opening a Pull Request:

- Ensure `pytest -v` passes across your changes.
- Never commit real credentials, `.env` files, or Twitter cookies (`Gitleaks` and GitHub secret scanning check every PR).
- Update `CHANGELOG.md` under `[Unreleased]` or the relevant section if your change is user-facing.
- Keep PRs focused and concise—smaller PRs are easier and faster to review.

---

## License

By contributing to `x2t`, you agree that your contributions will be licensed under the **GNU Affero General Public License v3.0 or later (`AGPL-3.0-or-later`)**. See [LICENSE](LICENSE) for full details.
