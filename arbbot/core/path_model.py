from __future__ import annotations

from dataclasses import dataclass
from typing import List, Sequence, Set

from .config_loader import Config, TokenRule
from .market_graph import MarketEdge, MarketGraph


@dataclass(frozen=True)
class PathDefinition:
    path_id: str
    edges: Sequence[MarketEdge]
    assets: Sequence[str]


class PathModel:
    """Pre-computes KRW-anchored arbitrage paths."""

    def __init__(self, graph: MarketGraph, config: Config):
        self._graph = graph
        self._config = config
        self._paths = self._build_paths()

    @property
    def paths(self) -> Sequence[PathDefinition]:
        return tuple(self._paths)

    def markets_in_use(self) -> Set[str]:
        markets: Set[str] = set()
        for path in self._paths:
            for edge in path.edges:
                markets.add(edge.market_code)
        return markets

    def assets_in_paths(self) -> Set[str]:
        assets: Set[str] = set()
        for path in self._paths:
            assets.update(path.assets)
        return assets

    def _build_paths(self) -> Sequence[PathDefinition]:
        start_asset = "KRW"
        paths: List[PathDefinition] = []
        tokens = self._config.tokens
        path_id = 0

        def dfs(
            current_asset: str,
            edges: List[MarketEdge],
            assets: List[str],
            visited: Set[str],
            must_return_to_krw: bool,
        ) -> None:
            nonlocal path_id
            if len(edges) >= self._config.paths.max_length:
                return
            for edge in self._graph.out_edges(current_asset):
                if must_return_to_krw and edge.to_asset != start_asset:
                    continue
                next_asset = edge.to_asset
                token_rule = tokens.get(next_asset)
                if next_asset != start_asset:
                    if not token_rule or not token_rule.enabled:
                        continue
                    if not token_rule.allowed_as_terminal_asset and not token_rule.allowed_as_bridge:
                        continue
                if (
                    not self._config.paths.allow_revisit_nodes
                    and next_asset in visited
                    and next_asset != "KRW"
                ):
                    continue
                edges.append(edge)
                assets.append(next_asset)
                if next_asset == start_asset and len(edges) >= self._config.paths.min_length:
                    path_id += 1
                    paths.append(PathDefinition(path_id=f"path_{path_id}", edges=tuple(edges), assets=tuple(assets)))
                elif len(edges) < self._config.paths.max_length:
                    if next_asset != "KRW":
                        visited.add(next_asset)
                    require_return = False
                    if next_asset != "KRW":
                        rule = tokens.get(next_asset)
                        require_return = not rule.allowed_as_bridge
                    dfs(next_asset, edges, assets, visited, require_return)
                    if next_asset != "KRW":
                        visited.discard(next_asset)
                edges.pop()
                assets.pop()

        dfs(start_asset, [], [start_asset], set(), False)
        return paths
