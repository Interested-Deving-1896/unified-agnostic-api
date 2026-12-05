"""Provider-neutral paginated inventory collection primitives.

Adapters must be explicitly injected by the host application. This module never
loads credentials, performs network I/O, or enables repository mutations.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Iterable


@dataclass(frozen=True)
class ProviderPage:
    items: tuple[dict[str, Any], ...]
    next_cursor: str | None
    evidence: tuple[str, ...] = ()


@dataclass(frozen=True)
class CollectionResult:
    provider: str
    items: tuple[dict[str, Any], ...]
    evidence: tuple[str, ...]
    complete: bool
    pages_read: int
    errors: tuple[str, ...]


PageFetcher = Callable[[str | None], ProviderPage]


def collect_provider_pages(
    *, provider: str, fetch_page: PageFetcher, max_pages: int = 1000
) -> CollectionResult:
    """Collect opaque-cursor pages; any error or safety limit yields incomplete.

    The fetcher is responsible for provider-specific authentication and API calls.
    Cursor values are opaque: this function only detects repeated cursors and
    never interprets URLs, tokens, or provider pagination syntax.
    """
    if not provider or not provider.strip():
        raise ValueError("provider must be a non-empty identifier")
    if max_pages < 1:
        raise ValueError("max_pages must be positive")

    items: list[dict[str, Any]] = []
    evidence: list[str] = []
    errors: list[str] = []
    seen_cursors: set[str] = set()
    cursor: str | None = None
    pages_read = 0
    complete = False

    while pages_read < max_pages:
        try:
            page = fetch_page(cursor)
            if not isinstance(page, ProviderPage):
                raise TypeError("fetch_page must return ProviderPage")
            pages_read += 1
            items.extend(page.items)
            evidence.extend(page.evidence)
            next_cursor = page.next_cursor
            if next_cursor is None:
                complete = True
                break
            if not isinstance(next_cursor, str) or not next_cursor:
                raise ValueError("provider returned an invalid pagination cursor")
            if next_cursor in seen_cursors:
                errors.append("pagination_cursor_repeated")
                break
            seen_cursors.add(next_cursor)
            cursor = next_cursor
        except Exception as exc:  # adapter errors must preserve partial inventory
            errors.append(f"provider_page_failed:{type(exc).__name__}")
            break
    else:
        errors.append("pagination_page_limit_reached")

    return CollectionResult(
        provider=provider,
        items=tuple(items),
        evidence=tuple(dict.fromkeys(evidence)),
        complete=complete and not errors,
        pages_read=pages_read,
        errors=tuple(errors),
    )


def combine_provider_results(results: Iterable[CollectionResult]) -> dict[str, Any]:
    """Combine provider observations without claiming completeness by inference."""
    collected = tuple(results)
    providers: dict[str, dict[str, Any]] = {}
    all_items: list[dict[str, Any]] = []
    all_evidence: list[str] = []
    for result in collected:
        if result.provider in providers:
            raise ValueError(f"duplicate provider result: {result.provider}")
        providers[result.provider] = {
            "complete": result.complete,
            "pages_read": result.pages_read,
            "item_count": len(result.items),
            "errors": list(result.errors),
        }
        all_items.extend(result.items)
        all_evidence.extend(result.evidence)
    complete = bool(collected) and all(x.complete for x in collected)
    return {
        "inventory_state": "complete" if complete else "incomplete" if collected else "unknown",
        "providers": providers,
        "items": all_items,
        "evidence": list(dict.fromkeys(all_evidence)),
    }
