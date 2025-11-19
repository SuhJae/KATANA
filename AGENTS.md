# Repository Guidelines

## Project Structure & Module Organization
KATANA currently ships documentation-first: `README.md` explains scope and `APIDOCS.md` mirrors Bithumb’s contract surface. Runtime code should live under `src/katana/` (add the tree when starting implementation). Keep `src/katana/exchange/` for REST/WebSocket clients, `src/katana/strategies/` for triangular path search, and `src/katana/execution/` for order management. Shared math or typing utilities belong in `src/katana/core/`. Mirror each package inside `tests/` (`tests/strategies/test_cycle_finder.py`, etc.) and store deterministic market snapshots in `tests/fixtures/`. Place per-region configs in `config/` (`config/seoul.yaml`) and experiments in `research/`.

## Build, Test, and Development Commands
Use the repo’s virtualenv: `python -m venv .venv && source .venv/bin/activate`. Install deps with `python -m pip install -r requirements.txt` plus `-r requirements-dev.txt` for tooling. Run the offline sim via `python -m katana.cli run --config config/seoul.yaml --dry-run` to validate arbitrage math without hitting the exchange. `ruff check src tests` and `black src tests` keep formatting standardised. Execute `pytest tests --maxfail=1 --durations=10 --cov=src/katana` before every push so regressions surface early.

## Coding Style & Naming Conventions
Use PEP 8, 4-space indents, and full type hints; import `annotations` future flags for forward refs. Modules use lower_snake_case, classes `PascalCase`, constants `UPPER_SNAKE`. Functions describing price math should read like `compute_signed_edge`. Keep API payload definitions alongside the client (`exchange/types.py`) as `TypedDict`s derived from `APIDOCS.md`. Document tricky rounding rules or nonce handling with short docstrings referencing the relevant API section.

## Testing Guidelines
Prefer deterministic unit tests that replay captured books from `tests/fixtures/bithumb/`. Name tests after behaviors (`test_executor_aborts_on_skew`). Tag live-market checks `@pytest.mark.live` and skip them by default via `pytest -m "not live"`. Maintain ≥90% coverage in `src/katana/exchange/` and ≥80% elsewhere; any new strategy must prove both profitability math and zero-exposure guarantees. When adding async code, include a `pytest.mark.asyncio` variant plus a sync regression test if possible.

## Commit & Pull Request Guidelines
Commits follow `area: imperative summary` (example: `execution: add cancel-on-timeout guard`). Reference issues in the body and mention latency or risk deltas when meaningful. Pull requests need: concise description, linked ticket, testing notes (command output or dry-run transcript), and screenshots/log excerpts if dashboards change. Highlight roll-out plans and failure modes whenever a change touches live order routing so reviewers can stage safely.

## Security & Configuration Tips
Never commit API keys—load them from `.env` or OCI Vault and document new variables in `config/secrets.example.toml`. Re-read `APIDOCS.md` after every Bithumb change; rate-limit or signing tweaks often require matching updates in throttling middleware and serializer code.
