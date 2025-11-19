from __future__ import annotations

import logging
from typing import Any, Mapping

import jwt

from .utils import canonical_query, current_millis, generate_nonce, sha512_hex


class BithumbAuth:
    """Handles JWT signing for Bithumb private endpoints."""

    def __init__(self, access_key: str, secret_key: str):
        self.access_key = access_key
        self.secret_key = secret_key

    def sign(
        self,
        method: str,
        url: str,
        params: Mapping[str, Any] | None = None,
        body: str | Mapping[str, Any] | None = None,
    ) -> dict[str, str]:
        """Return headers containing a valid JWT Authorization header."""
        payload: dict[str, Any] = {
            "access_key": self.access_key,
            "nonce": generate_nonce(),
            "timestamp": current_millis(),
        }

        query_sections: list[str] = []
        serialized_query = canonical_query(params)
        if serialized_query:
            query_sections.append(serialized_query)
        if isinstance(body, str):
            query_sections.append(body)
        elif body:
            serialized_body = canonical_query(body)
            if serialized_body:
                query_sections.append(serialized_body)
        to_hash = "&".join(query_sections)
        if to_hash:
            payload["query_hash"] = sha512_hex(to_hash)
            payload["query_hash_alg"] = "SHA512"

        token = jwt.encode(payload, self.secret_key, algorithm="HS256")
        logging.getLogger(__name__).debug("JWT payload: %s", payload)
        return {"Authorization": f"Bearer {token}"}
