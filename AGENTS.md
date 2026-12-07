# TricountWrapped — Project Rules

## Tooling & Execution
- Use `uv` for running Python scripts, modules, and tests (e.g., `uv run src/fetch_tricount.py ...`, `uv run build_wrapped.py ...`, `uv run python -m unittest`).
- Run linting with `uvx ruff check .` alongside the test suite before committing (both are enforced in `.github/workflows/ci.yml`).
- Keep dependencies synchronized between `pyproject.toml` (`[tool.uv] package = false`) and `requirements.txt`.
- Avoid recommending manual `venv` creation or `pip install` when `uv run` or `uv sync` works directly.
- When previewing `output/tricount_wrapped.html` in `/browser`, serve `output/` over localhost (`uv run python -m http.server 8765 --bind 127.0.0.1 --directory output`) instead of `file://` (which is disallowed in the built-in browser).

## Language Conventions
- Write all source code, identifiers, type annotations, docstrings, inline comments, and test names in **English**.
- Keep user-facing Wrapped story copy and CLI user guidance in **Spanish** unless the user asks otherwise.

## Domain & Financial Integrity
- Preserve the modular architecture: `src/fetch_tricount.py`, `src/models.py`, `src/analytics.py`, `src/mock_data.py`, `src/renderer.py`, `templates/` (shared `shell.html`, `shell.css`, `player.js`, `vendor/`, plus swappable annual themes under `templates/themes/<theme_id>/`), and `build_wrapped.py` as the single CLI entry point (with `--theme` and `--list-themes`).
- Keep pure `Decimal` financial/statistical computation in `src/analytics.py` cleanly separated from theme-specific copy/metaphors; preserve `meta.schema_version`, participant IDs on `RivalryReport` (`top_by_count_id`, `top_by_amount_id`), and full sorted category lists (`all_by_count`, `all_by_amount`) so new annual themes never fork financial logic or join participants by display name.
- Use `decimal.Decimal` (or integer cents) for all monetary calculations — never `float`.
- Use the real expense date (`RegistryEntry.date`), never the app creation timestamp (`created`), for time-based metrics.
- Exclude reimbursements (`BALANCE`), incomes (`INCOME`), and non-active/deleted entries (`status != "ACTIVE"`) from expense analytics.
- Account for Tricount's negative sign convention on normal expense amounts (`amount.value` is negative for outflows).
- Keep `src/fetch_tricount.py`'s `User-Agent` aligned with a current Tricount Android release (with HTTP 422 fallback and `--user-agent` / `TRICOUNT_USER_AGENT` override), as bunq rejects outdated client versions with HTTP 422.
- Keep `output/tricount_wrapped.html` 100% self-contained and offline (inline CSS/JS/JSON, optional vendored offline JS in `templates/vendor/` declared per theme in `theme.json`, pure SVG charts, native Canvas 2D PNG export — no external CDN scripts/stylesheets, CSS frameworks like Tailwind, or Node build steps).
- Keep core tests in `tests/test_wrapped.py` focused on domain/financial invariants, offline security, and theme-agnostic shell contracts (`#wrapped-data`, `data-slide >= 1`, `TricountPlayer`); avoid coupling core tests to a single annual theme's internal DOM IDs, fixed slide count, or JS function names.

## Privacy & Sensitive Data
- Never commit, print, or paste private financial data from `data/`, `output/`, or `aliases.json` (all must remain in `.gitignore`).
- When validating raw Tricount payloads, use the anonymized schema inspector (`uv run src/fetch_tricount.py --inspect-only`) rather than dumping raw descriptions, participant names, or exact amounts.

## Git & Version Control
- Treat `pyproject.toml` (`[project].version`, exposed at runtime via `src.__version__`) as the single source of truth for the project version, and keep the `tricount-wrapped` package version in `uv.lock` synchronized when bumping.
- Bump the project version following Semantic Versioning (`MAJOR.MINOR.PATCH`) on every code commit: increment `PATCH` for bug fixes or minor adjustments, `MINOR` for new features or visible redesigns, and `MAJOR` for breaking changes (pure docs/skills/rules commits do not require a bump).
- For architectural refactors, new annual themes, or substantial features, work on a dedicated feature branch (e.g., `feat/...`) rather than committing directly on `main`.
- Create a focused local Git commit (with a concise English commit message) whenever substantial changes to the project are completed (e.g., new features, bug fixes, refactors, or skill/configuration updates).
- Before committing, check `git status` to ensure no private data (`data/`, `output/`, `aliases.json`) is staged, and run `uv run python -m unittest discover -s tests -v` plus `uvx ruff check .` when code changes are involved.
- Respect the local Git commit signing setup (`commit.gpgsign`); if the signing agent is unavailable inside the sandbox, ask the user before falling back to `--no-gpg-sign` or running the commit outside the sandbox.
- Do not push to a remote repository unless the user explicitly asks.
