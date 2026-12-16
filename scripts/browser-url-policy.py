#!/usr/bin/env python3
"""Fail-closed HTTPS URL and DNS policy for the optional browser scraper.

The caller must pin the returned IPv4 address in its HTTP client and must not
follow redirects. This module intentionally performs no HTTP request.
"""
from __future__ import annotations

import ipaddress
import json
import os
import socket
import sys
from urllib.parse import urlsplit, urlunsplit


def _allowed_hosts(value: str) -> set[str]:
    hosts = set()
    for item in value.split(","):
        host = item.strip().rstrip(".").lower()
        if host:
            hosts.add(host.encode("idna").decode("ascii"))
    return hosts


def validate_url(raw_url: str, allowed_hosts: set[str], resolver=None) -> dict:
    if not isinstance(raw_url, str) or not raw_url or len(raw_url) > 2048:
        raise ValueError("URL is missing or exceeds 2048 characters")
    if any(ord(ch) < 0x20 or ord(ch) == 0x7f for ch in raw_url):
        raise ValueError("URL contains control characters")
    try:
        parsed = urlsplit(raw_url)
        port = parsed.port
    except ValueError as exc:
        raise ValueError("URL is malformed") from exc
    if parsed.scheme.lower() != "https":
        raise ValueError("only HTTPS URLs are permitted")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("URL credentials are not permitted")
    if not parsed.hostname:
        raise ValueError("URL hostname is required")
    if port not in (None, 443):
        raise ValueError("only HTTPS port 443 is permitted")
    host = parsed.hostname.rstrip(".").lower()
    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise ValueError("hostname is invalid") from exc
    if host not in allowed_hosts:
        raise ValueError("hostname is not in UAA_BROWSER_ALLOWED_HOSTS")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise ValueError("IP-literal URLs are not permitted")
    if not allowed_hosts:
        raise ValueError("UAA_BROWSER_ALLOWED_HOSTS is required")

    lookup = resolver or socket.getaddrinfo
    try:
        records = lookup(host, 443, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise ValueError("hostname resolution failed") from exc

    ipv4 = []
    for record in records:
        address = record[4][0].split("%", 1)[0]
        try:
            parsed_ip = ipaddress.ip_address(address)
        except ValueError as exc:
            raise ValueError("DNS returned an invalid address") from exc
        # Reject any non-global answer, not merely the address eventually pinned.
        if not isinstance(parsed_ip, ipaddress.IPv4Address) or not parsed_ip.is_global:
            raise ValueError("DNS returned a non-public or unsupported address")
        if address not in ipv4:
            ipv4.append(address)
    if not ipv4:
        raise ValueError("hostname has no public IPv4 address")

    normalized = urlunsplit(("https", host, parsed.path or "/", parsed.query, ""))
    return {"url": normalized, "host": host, "ip": ipv4[0], "port": 443}


def main() -> int:
    try:
        request = json.load(sys.stdin)
        allowed = _allowed_hosts(os.environ.get("UAA_BROWSER_ALLOWED_HOSTS", ""))
        result = validate_url(request.get("url"), allowed)
        print(json.dumps(result, separators=(",", ":")))
        return 0
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
