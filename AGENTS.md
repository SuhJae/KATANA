# Repository Guidelines

## Project Structure & Module Organization
Runtime code must live under `src/katana/`, split by concern: `src/katana/exchange/` for REST/WebSocket clients and payload `TypedDict`s, `src/katana/strategies/` for triangular arbitrage search, `src/katana/execution/` for order lifecycle, and `src/katana/core/` for math or typing helpers. Mirror this tree under `tests/` (for example `tests/strategies/test_cycle_finder.py`) and capture deterministic order books in `tests/fixtures/bithumb/`. Configurations belong to `config/` (`config/seoul.yaml`), while experiments and notebooks land in `research/`. Keep doc roots (`README.md`, `APIDOCS.md`) aligned with any surface changes before shipping code.

## Build, Test, and Development Commands
Create a virtualenv once per checkout: `python -m venv .venv && source .venv/bin/activate`. Install runtime and tooling deps with `python -m pip install -r requirements.txt -r requirements-dev.txt`. Validate arbitrage math offline via `python -m katana.cli run --config config/seoul.yaml --dry-run`. Enforce style before committing with `ruff check src tests` and `black src tests`. Run the full suite using `pytest tests --maxfail=1 --durations=10 --cov=src/katana` and block regressions until it passes.

## Coding Style & Naming Conventions
Write PEP 8 code with four-space indents, full typing, and `from __future__ import annotations` at module tops when forward refs appear. Modules stay `lower_snake_case`, classes in `PascalCase`, and constants `UPPER_SNAKE`. Price helpers should read descriptively (e.g., `compute_signed_edge`). Keep API payload definitions beside clients (`src/katana/exchange/types.py`) and document rounding, nonce, and rate-limit nuances with short docstrings referencing `APIDOCS.md`.

## Testing Guidelines
Prefer deterministic unit tests that replay fixture books; name tests after behaviors such as `test_executor_aborts_on_skew`. Tag any live-market checks `@pytest.mark.live` and remember CI uses `pytest -m "not live"`. Target >=90% coverage in `src/katana/exchange/` and >=80% elsewhere; assert both profitability math and zero net exposure for every new strategy. Async features need `pytest.mark.asyncio` variants plus a synchronous regression case where practical.

## Commit & Pull Request Guidelines
Follow `area: imperative summary` (example: `execution: add cancel-on-timeout guard`) and reference tickets in the body, noting latency or risk deltas when relevant. Pull requests should include a concise description, linked issue, test command output (or dry-run transcript), and screenshots/log excerpts if dashboards or monitoring formats change. Highlight roll-out plans and failure modes for anything touching order routing so reviewers can stage safely.

## Security & Configuration Tips
Never commit live API keys. Load secrets from `.env` or OCI Vault and document new values in `config/secrets.example.toml`. Every Bithumb change demands an `APIDOCS.md` pass to ensure throttling, signing, and serializer code stay aligned before deploying.
