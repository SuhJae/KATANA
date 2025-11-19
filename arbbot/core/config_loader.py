from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Mapping

import yaml


DEFAULT_SIGMA_BY_TIER = {
    0: 0.0003,
    1: 0.0005,
    2: 0.0015,
    3: 0.003,
    4: 0.005,
    5: 0.01,
}


@dataclass(frozen=True)
class MinOrderConfig:
    quote_min_notional: Mapping[str, float]
    min_notional_multiplier: float
    first_leg_multiplier: float


@dataclass(frozen=True)
class TokenRule:
    name: str
    enabled: bool
    allowed_as_bridge: bool
    allowed_as_terminal_asset: bool
    tier: int
    volatility_tier: int
    extra_edge_required: float = 0.0


@dataclass(frozen=True)
class PathsConfig:
    min_length: int
    max_length: int
    allow_revisit_nodes: bool
    extra_leg_min_edge_improvement: float


@dataclass(frozen=True)
class RiskModelConfig:
    volatility_window_seconds: float
    volatility_sampling_interval_seconds: float
    vol_risk_multiplier: float
    slippage_top_levels: int
    slippage_coefficient: float
    min_profit_margin: float


@dataclass(frozen=True)
class LatencyModelConfig:
    default_leg_time_seconds: float


@dataclass(frozen=True)
class TradeSizingConfig:
    starting_size_krw: List[float]
    starting_size_fractions: List[float]
    reference_equity_krw: float
    max_fraction_of_equity_per_path: float
    max_krw_per_trade: float
    max_usdt_per_trade: float
    max_btc_per_trade: float


@dataclass(frozen=True)
class BotModeConfig:
    dry_run: bool


@dataclass(frozen=True)
class ScannerConfig:
    scan_interval_ms: int
    simulated_delay_min_ms: float
    simulated_delay_max_ms: float


@dataclass(frozen=True)
class ExecutionConfig:
    max_concurrent_paths: int


@dataclass(frozen=True)
class LoggingConfig:
    log_trades: bool
    log_paths: bool
    log_risk_calcs: bool
    print_dry_run_actions: bool
    debug_mode: bool = False
    heartbeat_enabled: bool = True
    log_profitable_trades: bool = True


@dataclass(frozen=True)
class Config:
    bot_mode: BotModeConfig
    min_order: MinOrderConfig
    tokens: Mapping[str, TokenRule]
    paths: PathsConfig
    risk_model: RiskModelConfig
    latency_model: LatencyModelConfig
    trade_sizing: TradeSizingConfig
    execution: ExecutionConfig
    logging: LoggingConfig
    scanner: ScannerConfig


class ConfigLoader:
    """Reads params.yaml and converts it into strongly typed config dataclasses."""

    def __init__(self, path: str | Path = "params.yaml"):
        self._path = Path(path)

    def load(self) -> Config:
        if not self._path.exists():
            raise FileNotFoundError(f"Config file not found: {self._path}")
        with self._path.open("r", encoding="utf-8") as fh:
            raw: Dict[str, Any] = yaml.safe_load(fh) or {}

        bot_mode = BotModeConfig(dry_run=bool(raw.get("bot_mode", {}).get("dry_run", True)))

        min_order_section = raw.get("min_order", {})
        default_min = {"KRW": 5000.0, "USDT": 5.0, "BTC": 0.0002}
        min_order = MinOrderConfig(
            quote_min_notional=default_min,
            min_notional_multiplier=float(min_order_section.get("min_notional_multiplier", 1.2)),
            first_leg_multiplier=float(min_order_section.get("first_leg_multiplier", 2.0)),
        )

        tokens_section: Mapping[str, Any] = raw.get("tokens", {})
        tokens: Dict[str, TokenRule] = {}
        for name, payload in tokens_section.items():
            tokens[name] = TokenRule(
                name=name,
                enabled=bool(payload.get("enabled", False)),
                allowed_as_bridge=bool(payload.get("allowed_as_bridge", False)),
                allowed_as_terminal_asset=bool(payload.get("allowed_as_terminal_asset", False)),
                tier=int(payload.get("tier", payload.get("risk_tier", 3))),
                volatility_tier=int(payload.get("volatility_tier", payload.get("tier", 3))),
                extra_edge_required=float(payload.get("extra_edge_required", 0.0)),
            )

        paths_section = raw.get("paths", {})
        paths = PathsConfig(
            min_length=int(paths_section.get("min_length", 2)),
            max_length=int(paths_section.get("max_length", 4)),
            allow_revisit_nodes=bool(paths_section.get("allow_revisit_nodes", False)),
            extra_leg_min_edge_improvement=float(paths_section.get("extra_leg_min_edge_improvement", 0.0)),
        )

        risk_section = raw.get("risk_model", {})
        risk_model = RiskModelConfig(
            volatility_window_seconds=float(risk_section.get("volatility_window_seconds", 60)),
            volatility_sampling_interval_seconds=float(risk_section.get("volatility_sampling_interval_seconds", 1)),
            vol_risk_multiplier=float(risk_section.get("vol_risk_multiplier", 2.0)),
            slippage_top_levels=int(risk_section.get("slippage_top_levels", 5)),
            slippage_coefficient=float(risk_section.get("slippage_coefficient", 0.001)),
            min_profit_margin=float(risk_section.get("min_profit_margin", 0.0003)),
        )

        latency_section = raw.get("latency_model", {})
        latency_model = LatencyModelConfig(
            default_leg_time_seconds=float(latency_section.get("default_leg_time_seconds", 0.4))
        )

        trade_section = raw.get("trade_sizing", {})
        starting_size_krw = list(map(float, trade_section.get("starting_size_krw", [])))
        starting_size_fractions = list(map(float, trade_section.get("starting_size_fractions", [])))
        reference_equity = float(trade_section.get("reference_equity_krw", 1_000_000.0))
        if not starting_size_krw and starting_size_fractions:
            starting_size_krw = [reference_equity * frac for frac in starting_size_fractions]
        elif not starting_size_krw:
            # As a fallback, allow two starter sizes.
            starting_size_krw = [50_000.0, 100_000.0]

        trade_sizing = TradeSizingConfig(
            starting_size_krw=starting_size_krw,
            starting_size_fractions=starting_size_fractions,
            reference_equity_krw=reference_equity,
            max_fraction_of_equity_per_path=float(trade_section.get("max_fraction_of_equity_per_path", 0.05)),
            max_krw_per_trade=float(trade_section.get("max_krw_per_trade", 100_000.0)),
            max_usdt_per_trade=float(trade_section.get("max_usdt_per_trade", 1_000.0)),
            max_btc_per_trade=float(trade_section.get("max_btc_per_trade", 0.01)),
        )

        execution_section = raw.get("execution", {})
        execution = ExecutionConfig(
            max_concurrent_paths=int(execution_section.get("max_concurrent_paths", 1)),
        )

        logging_section = raw.get("logging", {})
        logging_config = LoggingConfig(
            log_trades=bool(logging_section.get("log_trades", True)),
            log_paths=bool(logging_section.get("log_paths", True)),
            log_risk_calcs=bool(logging_section.get("log_risk_calcs", True)),
            print_dry_run_actions=bool(logging_section.get("print_dry_run_actions", True)),
            debug_mode=bool(logging_section.get("debug_mode", False)),
            heartbeat_enabled=bool(logging_section.get("heartbeat_enabled", True)),
            log_profitable_trades=bool(logging_section.get("log_profitable_trades", True)),
        )

        scanner_section = raw.get("scanner", {})
        scanner = ScannerConfig(
            scan_interval_ms=int(scanner_section.get("scan_interval_ms", 100)),
            simulated_delay_min_ms=float(scanner_section.get("simulated_delay_min_ms", 0.0)),
            simulated_delay_max_ms=float(scanner_section.get("simulated_delay_max_ms", 0.0)),
        )

        return Config(
            bot_mode=bot_mode,
            min_order=min_order,
            tokens=tokens,
            paths=paths,
            risk_model=risk_model,
            latency_model=latency_model,
            trade_sizing=trade_sizing,
            execution=execution,
            logging=logging_config,
            scanner=scanner,
        )
