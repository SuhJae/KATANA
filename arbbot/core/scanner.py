from __future__ import annotations

import asyncio
import logging
from typing import Iterable, Mapping, Sequence

from .config_loader import Config
from .balance import QuoteBalances
from .orderbook_cache import OrderbookCache, OrderbookSnapshot
from .path_evaluator import LegResult, PathEvaluator, PathEvaluation, EvaluationDebug
from .path_model import PathModel
from .volatility_cache import VolatilityCache
from arbbot.utils.logging import debug_log

logger = logging.getLogger(__name__)


class ExecutionCoordinator:
    """Tracks whether an arbitrage cycle is in-flight or halted."""

    def __init__(self) -> None:
        self._state = "IDLE"
        self._halt_reason: str | None = None

    def is_idle(self) -> bool:
        return self._state == "IDLE"

    def mark_executing(self) -> None:
        if self._state != "HALTED":
            self._state = "EXECUTING"

    def mark_idle(self) -> None:
        if self._state != "HALTED":
            self._state = "IDLE"

    def halt(self, reason: str) -> None:
        self._state = "HALTED"
        self._halt_reason = reason

    def is_halted(self) -> bool:
        return self._state == "HALTED"

    def halt_reason(self) -> str | None:
        return self._halt_reason


class ArbitrageScanner:
    """Continuously evaluates KRW-anchored paths using cached market data."""

    def __init__(
        self,
        config: Config,
        path_model: PathModel,
        orderbook_cache: OrderbookCache,
        execution: ExecutionCoordinator,
        balances: QuoteBalances,
        volatility_cache: VolatilityCache | None = None,
    ) -> None:
        self._config = config
        self._path_model = path_model
        self._orderbook_cache = orderbook_cache
        self._execution = execution
        self._balances = balances
        self._evaluator = PathEvaluator(config)
        self._volatility_cache = volatility_cache
        self._waiting_logged = False
        self._scans_started = False
        self._scan_iterations = 0
        self._last_summary_ts = 0.0
        self._log_all_paths = config.logging.log_paths
        self._log_profitable = config.logging.log_profitable_trades
        self._heartbeat_enabled = config.logging.heartbeat_enabled
        self._assets_for_sigma = tuple(path_model.assets_in_paths())
        self._debug_enabled = config.logging.debug_mode
        self._print_dry_run = config.logging.print_dry_run_actions
        self._best_delta_final = float("-inf")
        self._best_record: tuple[str, Sequence[str], PathEvaluation, EvaluationDebug | None] | None = None

    async def run(self) -> None:
        interval = self._config.scanner.scan_interval_ms / 1000.0
        while True:
            if self._execution.is_halted():
                logger.error("Execution halted: %s", self._execution.halt_reason())
                return
            if not self._execution.is_idle():
                await asyncio.sleep(interval)
                continue
            try:
                summary = await self._scan_once()
                self._scan_iterations += 1
                self._maybe_log_periodic(summary)
            except Exception as exc:  # pragma: no cover - defensive logging
                logger.exception("Scanner iteration failed: %s", exc)
            await asyncio.sleep(interval)

    def _maybe_log_periodic(self, summary: dict | None) -> None:
        now = asyncio.get_running_loop().time()
        if not self._heartbeat_enabled:
            return
        if now - self._last_summary_ts >= 5.0:
            self._last_summary_ts = now
            if summary:
                logger.info(
                    "[HEARTBEAT] iterations=%d evaluated=%d opportunities=%d last_duration=%.1fms",
                    self._scan_iterations,
                    summary["evaluated"],
                    summary["opportunities"],
                    summary["duration_ms"],
                )
            else:
                logger.info("[HEARTBEAT] iterations=%d awaiting data...", self._scan_iterations)

    async def _scan_once(self) -> dict | None:
        if not await self._orderbook_cache.has_data():
            if not self._waiting_logged and self._debug_enabled and self._log_all_paths:
                logger.info("Waiting for WebSocket orderbooks before scanning...")
                self._waiting_logged = True
            await asyncio.sleep(0)
            return None
        if self._waiting_logged and self._debug_enabled and self._log_all_paths:
            logger.info("Received initial orderbooks; starting scans.")
            self._waiting_logged = False
        starting_amount = self._starting_notional()
        if starting_amount <= 0:
            if self._log_all_paths and self._debug_enabled:
                debug_log(logger, "Insufficient KRW balance for scanning; waiting for funds.")
            return None
        evaluated_paths = 0
        opportunities = 0
        start = asyncio.get_running_loop().time()
        sigma_map = await self._snapshot_sigmas()
        for path in self._path_model.paths:
            markets = {edge.market_code for edge in path.edges}
            snapshots = await self._orderbook_cache.snapshot_many(markets)
            if len(snapshots) != len(markets):
                if self._debug_enabled and self._log_all_paths:
                    missing = set(markets) - set(snapshots.keys())
                    debug_log(
                        logger,
                        "[DEBUG] Skipping %s due to missing books: %s",
                        path.path_id,
                        ",".join(sorted(missing)),
                    )
                continue
            evaluated_paths += 1
            result, debug_info = self._evaluator.evaluate(
                path_id=path.path_id,
                edges=path.edges,
                assets=path.assets,
                starting_notional=starting_amount,
                snapshots=snapshots,
                sigma_by_asset=sigma_map,
                debug=self._debug_enabled,
            )
            if debug_info and self._debug_enabled and self._log_all_paths:
                self._log_debug_info(debug_info)
            if self._debug_enabled and result:
                self._update_best_record(path.assets, result, debug_info)
            if result and self._log_profitable:
                opportunities += 1
                self._log_opportunity(path.assets, result, snapshots)
        duration = (asyncio.get_running_loop().time() - start) * 1000
        if self._debug_enabled and self._log_all_paths:
            if not self._scans_started:
                logger.info(
                    "Scanner active: evaluated %d path-size combos (opportunities=%d, %.1fms)",
                    evaluated_paths,
                    opportunities,
                    duration,
                )
                self._scans_started = True
            else:
                debug_log(
                    logger,
                    "Scan iteration summary: evaluated=%d opportunities=%d duration=%.1fms",
                    evaluated_paths,
                    opportunities,
                    duration,
                )
        return {
            "evaluated": evaluated_paths,
            "opportunities": opportunities,
            "duration_ms": duration,
            **self._best_summary(),
        }

    def _starting_notional(self) -> float:
        return max(0.0, min(self._balances.krw, self._config.trade_sizing.max_krw_per_trade))

    async def _snapshot_sigmas(self) -> Mapping[str, float]:
        if not self._volatility_cache:
            return {}
        if not self._assets_for_sigma:
            return {}
        return await self._volatility_cache.snapshot_sigmas(self._assets_for_sigma)

    def _log_opportunity(
        self,
        assets: Iterable[str],
        evaluation: PathEvaluation,
        snapshots: Mapping[str, OrderbookSnapshot],
    ) -> None:
        if self._debug_enabled and self._log_all_paths:
            logger.info(
                "DRY RUN opportunity %s assets=%s start=%.0f final=%.0f Δinst=%.4f Δvol=%.4f Δslip=%.4f Δfinal=%.4f",
                evaluation.path_id,
                "->".join(assets),
                evaluation.starting_amount,
                evaluation.final_amount,
                evaluation.delta_inst,
                evaluation.delta_vol,
                evaluation.delta_slip,
                evaluation.delta_final,
            )
            risky = [
                f"{asset}:tier{self._config.tokens[asset].tier}"
                for asset in assets
                if asset in self._config.tokens and self._config.tokens[asset].tier >= 3
            ]
            if risky:
                logger.info("  risky-assets=%s", ", ".join(risky))
            for leg in evaluation.legs:
                logger.info(
                    "  leg %s %s notional=%.8f effective_price=%.8f input=%.10f output=%.10f",
                    leg.market_code,
                    leg.side,
                    leg.notional_quote,
                    leg.effective_price,
                    leg.input_amount,
                    leg.output_amount,
                )
                self._log_book_levels(leg.market_code, snapshots.get(leg.market_code))
            if not self._config.bot_mode.dry_run:
                self._execution.halt("Live execution not implemented; halting per policy.")
            return

        delta_pct = evaluation.delta_final * 100
        logger.info(
            "[TRADE] path=%s start=%.0f final=%.0f Δ=%+.2f%%",
            "->".join(assets),
            evaluation.starting_amount,
            evaluation.final_amount,
            delta_pct,
        )
        if not self._config.bot_mode.dry_run or self._print_dry_run:
            logger.info("  EXECUTION PLAN:")
            for leg in evaluation.legs:
                logger.info(
                    "    %s %s %s @ %.8f",
                    leg.market_code,
                    leg.side,
                    f"{leg.input_amount:.8f}",
                    leg.effective_price,
                )

    def _log_book_levels(self, market: str, snapshot: OrderbookSnapshot | None, depth: int = 5) -> None:
        if not (self._debug_enabled and self._log_all_paths):
            return
        if not snapshot:
            logger.info("    book %s unavailable for logging", market)
            return
        top_bids = [(f"{level.price:.8f}", f"{level.size:.8f}") for level in snapshot.bids[:depth]]
        top_asks = [(f"{level.price:.8f}", f"{level.size:.8f}") for level in snapshot.asks[:depth]]
        logger.info("    book %s top%d bids=%s", market, depth, top_bids)
        logger.info("    book %s top%d asks=%s", market, depth, top_asks)

    def _log_debug_info(self, debug_info: EvaluationDebug) -> None:
        if not (self._debug_enabled and self._log_all_paths):
            return
        logger.debug(
            "[TRACE] %s assets=%s reason=%s start=%.2f final=%.2f Δinst=%.6f Δvol=%.6f Δslip=%.6f Δfinal=%.6f",
            debug_info.path_id,
            "->".join(debug_info.assets),
            debug_info.reason,
            debug_info.starting_amount,
            debug_info.final_amount,
            debug_info.delta_inst,
            debug_info.delta_vol,
            debug_info.delta_slip,
            debug_info.delta_final,
        )
        for market, book in debug_info.orderbooks.items():
            logger.debug(
                "    book %s bids=%s asks=%s",
                market,
                [(f"{price:.8f}", f"{size:.8f}") for price, size in book.get("bids", [])],
                [(f"{price:.8f}", f"{size:.8f}") for price, size in book.get("asks", [])],
            )
        for leg in debug_info.legs:
            logger.debug(
                "    leg %s side=%s fee=%.4f notional=%.8f effective=%.8f depth=%s",
                leg.market_code,
                leg.side,
                leg.fee_rate,
                leg.notional_quote,
                leg.effective_price,
                [(f"{p:.8f}", f"{q:.8f}") for p, q in leg.depth_used],
            )

    def _update_best_record(
        self,
        assets: Sequence[str],
        evaluation: PathEvaluation,
        debug_info: EvaluationDebug | None,
    ) -> None:
        if evaluation.delta_final <= self._best_delta_final:
            return
        previous = self._best_delta_final
        self._best_delta_final = evaluation.delta_final
        self._best_record = (evaluation.path_id, tuple(assets), evaluation, debug_info)
        self._print_best_record(previous)

    def _print_best_record(self, previous_best: float) -> None:
        if not self._debug_enabled or not self._best_record:
            return
        path_id, assets, evaluation, debug_info = self._best_record
        threshold = self._target_profit_threshold(assets)
        profit_gap = threshold - evaluation.delta_final
        logger.info(
            "[NEW BEST] Δfinal=%.6f prev=%.6f",
            evaluation.delta_final,
            previous_best if previous_best != float("-inf") else 0.0,
        )
        logger.info("Path: %s", "->".join(assets))
        logger.info(
            "start=%.0f final=%.0f Δinst=%.6f Δvol=%.6f Δslip=%.6f Δfinal=%.6f profit_gap=%.6f",
            evaluation.starting_amount,
            evaluation.final_amount,
            evaluation.delta_inst,
            evaluation.delta_vol,
            evaluation.delta_slip,
            evaluation.delta_final,
            profit_gap,
        )
        for leg in evaluation.legs:
            vwap = self._leg_vwap(leg)
            logger.info(
                "  leg %s %s %.10f -> %.10f vwap=%.8f effective=%.8f",
                leg.market_code,
                leg.side,
                leg.input_amount,
                leg.output_amount,
                vwap,
                leg.effective_price,
            )
            logger.info(
                "    depth=%s",
                [(f"{price:.8f}", f"{size:.8f}") for price, size in leg.depth_used],
            )
        if self._log_all_paths and debug_info:
            for market, book in debug_info.orderbooks.items():
                logger.info(
                    "    orderbook %s bids=%s asks=%s",
                    market,
                    [(f"{price:.8f}", f"{size:.8f}") for price, size in book.get("bids", [])],
                    [(f"{price:.8f}", f"{size:.8f}") for price, size in book.get("asks", [])],
                )

    def _best_summary(self) -> dict:
        if not self._best_record:
            return {
                "best_path_id": None,
                "best_delta_final": None,
                "best_assets": None,
                "best_start": None,
                "best_final": None,
                "profit_gap": None,
            }
        path_id, assets, evaluation, _ = self._best_record
        threshold = self._target_profit_threshold(assets)
        profit_gap = threshold - evaluation.delta_final
        return {
            "best_path_id": path_id,
            "best_delta_final": evaluation.delta_final,
            "best_assets": list(assets),
            "best_start": evaluation.starting_amount,
            "best_final": evaluation.final_amount,
            "profit_gap": profit_gap,
        }

    def _target_profit_threshold(self, assets: Sequence[str]) -> float:
        threshold = self._config.risk_model.min_profit_margin
        extra = 0.0
        for asset in assets:
            token = self._config.tokens.get(asset)
            if not token:
                continue
            extra = max(extra, token.extra_edge_required)
        return threshold + extra

    @staticmethod
    def _leg_vwap(leg: LegResult) -> float:
        if leg.side == "buy":
            return leg.effective_price / (1 + leg.fee_rate) if leg.fee_rate is not None else leg.effective_price
        return leg.effective_price / (1 - leg.fee_rate) if leg.fee_rate is not None else leg.effective_price
