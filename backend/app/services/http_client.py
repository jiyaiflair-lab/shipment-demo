"""Shared keep-alive IPv4 HTTP client to avoid Ubuntu IPv6 stalls and TLS handshake overhead."""

import httpx

_TRANSPORT = httpx.HTTPTransport(local_address="0.0.0.0", retries=0)
_LIMITS = httpx.Limits(max_keepalive_connections=20, max_connections=40, keepalive_expiry=60.0)

_CLIENT = httpx.Client(
    transport=_TRANSPORT,
    limits=_LIMITS,
    timeout=15.0,
)


def get_http_client() -> httpx.Client:
    return _CLIENT
