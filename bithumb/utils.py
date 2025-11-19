from __future__ import annotations

import hashlib
import json
import time
import uuid
from typing import Any, Iterable, Mapping, MutableMapping, Sequence, Tuple


def current_millis() -> int:
    """Return the current time in milliseconds."""
    return int(time.time() * 1000)


def generate_nonce() -> str:
    """Return a UUID4-based nonce."""
    return str(uuid.uuid4())


def sha512_hex(data: str) -> str:
    """Return the SHA512 hex digest for the provided string."""
    return hashlib.sha512(data.encode("utf-8")).hexdigest()


def canonical_query(params: Mapping[str, Any] | Sequence[Tuple[str, Any]] | None) -> str:
    """Create a querystring from params using urllib.parse.urlencode-style output."""
    if not params:
        return ""

    if isinstance(params, Sequence) and params and isinstance(params[0], tuple):
        raw_items: Iterable[tuple[str, Any]] = params  # type: ignore[assignment]
    else:
        raw_items = params.items()  # type: ignore[union-attr]

    items: list[tuple[str, str]] = []
    for key, value in raw_items:
        if value is None:
            continue
        if isinstance(value, (list, tuple)):
            for element in value:
                items.append((f"{key}[]", str(element)))
        else:
            items.append((str(key), str(value)))
    from urllib.parse import urlencode

    return urlencode(items, doseq=True)


def clean_params(params: MutableMapping[str, Any] | None) -> MutableMapping[str, Any] | None:
    """Drop None values from a params dict in-place and return it."""
    if params is None:
        return None
    keys_to_remove = [key for key, value in params.items() if value is None]
    for key in keys_to_remove:
        del params[key]
    return params


def json_dumps(data: Any) -> str:
    """Serialize the payload to JSON using deterministic settings."""
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False, sort_keys=True)
