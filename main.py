from __future__ import annotations

import argparse
import asyncio
import json
import logging
from dataclasses import dataclass
from pathlib import Path
from statistics import median
from typing import Any, Dict, List, Sequence

try:
    import yaml
except ImportError:  # pragma: no cover - optional dependency
    yaml = None  # type: ignore

from bithumb.client import BithumbRESTClient
from bithumb.credentials import load_credentials
from bithumb.models import Orderbook, OrderbookUnit, Ticker

logger = logging.getLogger("katana")


# --------------------------------------------------------------------------- #
# Configuration helpers
# --------------------------------------------------------------------------- #


def load_params(path: str | Path) -> Dict[str, Any]:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Parameter file not found: {path}")

    if path.suffix in {".json"}:
        return json.loads(path.read_text())

    if path.suffix in {".yaml", ".yml"}:
        if yaml is None:
            raise RuntimeError("PyYAML required to load YAML configuration")
        return yaml.safe_load(path.read_text())

    raise ValueError(f"Unsupported config format: {path.suffix}")


# --------------------------------------------------------------------------- #
# Data containers
# --------------------------------------------------------------------------- #


@dataclass
class MarketSnapshot:
    market: str
    ticker: Ticker
    orderbook: Orderbook


@dataclass
class EdgeResult:
    market: str
    quantity: float
    buy_price: float
    sell_price: float
    fees: float
    volatility_cushion: float
    slippage_cushion: float
    final_edge: float


# --------------------------------------------------------------------------- #
# Engines
# --------------------------------------------------------------------------- #


class MarketStateEngine:
    def __init__(self, client: BithumbRESTClient):
        self._client = client

    async def snapshot(self, market: str) -> MarketSnapshot:
        ticker_data = await self._client.public.get_ticker([market])
        if not ticker_data:
            raise RuntimeError(f"No ticker data for {market}")
        orderbooks = await self._client.public.get_orderbook([market])
        if not orderbooks:
            raise RuntimeError(f"No orderbook data for {market}")
        return MarketSnapshot(market=market, ticker=ticker_data[0], orderbook=orderbooks[0])


class RiskOpportunityModel:
    def __init__(self, params: Dict[str, Any]):
        self.fees = params["fees"]
        self.slippage_params = params["slippage"]
        self.profit_targets = params["profit_targets"]
        self.latency = params["latency_model"]
        self.volatility = params["volatility"]

    def evaluate(self, snapshot: MarketSnapshot, quantity: float) -> EdgeResult | None:
        best_ask = snapshot.orderbook.orderbook_units[0].ask_price
        best_bid = snapshot.orderbook.orderbook_units[0].bid_price
        if best_bid <= 0 or best_ask <= 0:
            return None

        buy_price = best_ask * (1 + self.fees["taker_fee"])
        sell_price = best_bid * (1 - self.fees["taker_fee"])

        raw_edge = sell_price / buy_price - 1

        vol_cushion = self._volatility_cushion(snapshot)
        slip_cushion = self._slippage_cushion(snapshot.orderbook, quantity)
        final_edge = raw_edge - vol_cushion - slip_cushion

        if final_edge < self.profit_targets["min_profit_margin"]:
            return None

        return EdgeResult(
            market=snapshot.market,
            quantity=quantity,
            buy_price=buy_price,
            sell_price=sell_price,
            fees=self.fees["taker_fee"] * 2,
            volatility_cushion=vol_cushion,
            slippage_cushion=slip_cushion,
            final_edge=final_edge,
        )

    def _volatility_cushion(self, snapshot: MarketSnapshot) -> float:
        # Placeholder: In production compute rolling volatility from price history.
        # Here we mimic the provided formula with static sigma.
        sigma_one_sec = 0.0005  # 5 bps baseline
        turnaround = median([0.5 for _ in range(max(1, self.latency["rolling_samples"]))])
        sigma_sell = sigma_one_sec * (turnaround ** 0.5)
        return self.volatility["risk_multiplier"] * sigma_sell

    def _slippage_cushion(self, orderbook: Orderbook, quantity: float) -> float:
        units = orderbook.orderbook_units[: self.slippage_params["top_levels"]]
        top_volume = sum(unit.bid_size for unit in units)
        if top_volume <= 0:
            return 0.0
        phi = quantity / top_volume
        return self.slippage_params["slippage_coefficient"] * phi


class ExecutionEngine:
    def __init__(self, params: Dict[str, Any], dry_run: bool = True):
        self.params = params
        self.dry_run = dry_run

    async def execute(self, edge: EdgeResult) -> None:
        if self.dry_run:
            logger.info(
                "DRY RUN: would buy %s %.6f @ %.2f and sell @ %.2f | final edge %.5f",
                edge.market,
                edge.quantity,
                edge.buy_price,
                edge.sell_price,
                edge.final_edge,
            )
            return
        raise NotImplementedError("Live execution not implemented")


# --------------------------------------------------------------------------- #
# Main bot loop
# --------------------------------------------------------------------------- #


async def run_bot(config: Dict[str, Any]) -> None:
    creds = load_credentials(os.getenv("BITHUMB_CREDENTIALS_PATH"))
    async with BithumbRESTClient(access_key=creds.access_key, secret_key=creds.secret_key) as client:
        market_engine = MarketStateEngine(client)
        risk_model = RiskOpportunityModel(config)
        executor = ExecutionEngine(config["bot_mode"], dry_run=config["bot_mode"].get("dry_run", True))

        for market in config["markets"]["primary"]:
            try:
                snapshot = await market_engine.snapshot(market)
            except Exception as exc:  # pragma: no cover - network errors
                logger.warning("Skipping market %s due to error: %s", market, exc)
                continue

            quantity = determine_quantity(config, snapshot)
            if quantity <= 0:
                continue

            edge = risk_model.evaluate(snapshot, quantity)
            if not edge:
                logger.info("Market %s: no edge", market)
                continue

            await executor.execute(edge)


def determine_quantity(config: Dict[str, Any], snapshot: MarketSnapshot) -> float:
    trade_cfg = config["trade_sizing"]
    base_price = snapshot.ticker.trade_price
    notional = trade_cfg["Q_min_KRW"]
    return round(notional / base_price, 8)


# --------------------------------------------------------------------------- #
# CLI entry
# --------------------------------------------------------------------------- #


def main() -> None:
    parser = argparse.ArgumentParser(description="KATANA dry-run arbitrage bot")
    parser.add_argument("--config", default="params.yaml", help="Path to configuration file")
    args = parser.parse_args()

    config = load_params(args.config)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s")
    asyncio.run(run_bot(config))


if __name__ == "__main__":
    main()
