"""
Watchlist matcher — checks every incoming listing against the watchlist.
If a match is found → IMMEDIATE high-priority alert.
"""
import logging
import re
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class WatchlistMatch:
    watchlist_item_id: str
    watchlist_item_name: str
    listing_title: str
    listing_url: str
    listing_price: float
    max_price: float
    target_price: float | None
    market_value: float | None
    matched_keywords: list[str]
    keyword_match_ratio: float  # 0.0 - 1.0
    is_instant_buy: bool  # price <= target_price
    priority: int


def normalize_text(text: str) -> str:
    """Lowercase, remove accents and special chars for matching."""
    if not text:
        return ""
    text = text.lower().strip()
    # Common accent replacements
    replacements = {
        "é": "e", "è": "e", "ê": "e", "ë": "e",
        "à": "a", "â": "a", "ä": "a",
        "ù": "u", "û": "u", "ü": "u",
        "ô": "o", "ö": "o",
        "î": "i", "ï": "i",
        "ç": "c",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    # Remove special chars but keep spaces and hyphens
    text = re.sub(r"[^a-z0-9\s\-]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text


def match_listing_against_watchlist(
    listing: dict,
    watchlist_items: list[dict],
) -> list[WatchlistMatch]:
    """
    Check a single listing against all active watchlist items.
    Returns list of matches (usually 0 or 1).
    """
    matches = []

    title = listing.get("title", "") or ""
    description = listing.get("description", "") or ""
    price = listing.get("price")

    if price is None:
        return matches

    search_text = normalize_text(f"{title} {description}")

    for item in watchlist_items:
        if not item.get("active", True):
            continue

        # Price filter first (cheapest check)
        max_price = item.get("max_price")
        if max_price and price > max_price:
            continue

        # Platform filter
        platforms = item.get("platforms", [])
        if platforms and listing.get("platform") not in platforms:
            continue

        # Negative keywords — instant reject
        negative_keywords = item.get("negative_keywords", [])
        if any(normalize_text(nk) in search_text for nk in negative_keywords):
            continue

        # Positive keyword matching
        keywords = item.get("keywords", [])
        if not keywords:
            continue

        matched = [kw for kw in keywords if normalize_text(kw) in search_text]
        match_ratio = len(matched) / len(keywords) if keywords else 0

        # Check if enough keywords match
        match_all = item.get("match_all_keywords", False)
        min_matches = item.get("min_keyword_matches", 2)

        if match_all and len(matched) < len(keywords):
            continue
        if not match_all and len(matched) < min(min_matches, len(keywords)):
            continue

        # Reference check (exact match if provided)
        reference = item.get("reference")
        if reference:
            ref_normalized = normalize_text(reference)
            if ref_normalized not in search_text:
                # Reference not found — reduce match quality but don't reject
                match_ratio *= 0.7

        # It's a match!
        target_price = item.get("target_price")
        is_instant_buy = target_price is not None and price <= target_price

        match = WatchlistMatch(
            watchlist_item_id=str(item.get("id", "")),
            watchlist_item_name=item.get("name", ""),
            listing_title=title,
            listing_url=listing.get("url", ""),
            listing_price=price,
            max_price=max_price,
            target_price=target_price,
            market_value=item.get("market_value"),
            matched_keywords=matched,
            keyword_match_ratio=match_ratio,
            is_instant_buy=is_instant_buy,
            priority=1 if is_instant_buy else item.get("priority", 2),
        )
        matches.append(match)

        logger.info(
            "WATCHLIST MATCH: '%s' matched '%s' (%.0f%% keywords, price: %.0f€ <= %.0f€%s)",
            item.get("name"),
            title[:60],
            match_ratio * 100,
            price,
            max_price,
            " — INSTANT BUY!" if is_instant_buy else "",
        )

    return matches


def format_watchlist_alert(match: WatchlistMatch) -> str:
    """Format a watchlist match for Telegram alert."""
    if match.is_instant_buy:
        header = "🚨🚨🚨 INSTANT BUY — ACHÈTE MAINTENANT"
    elif match.priority == 1:
        header = "🔴 WATCHLIST — PRIORITÉ MAX"
    else:
        header = "🎯 WATCHLIST MATCH"

    lines = [
        header,
        "",
        f"🔍 Recherche: {match.watchlist_item_name}",
        f"📦 Trouvé: {match.listing_title}",
        f"💰 Prix: {match.listing_price:.0f}€",
    ]

    if match.max_price:
        lines.append(f"📊 Budget max: {match.max_price:.0f}€")

    if match.market_value:
        margin = ((match.market_value - match.listing_price) / match.listing_price) * 100
        lines.append(f"💎 Valeur marché: {match.market_value:.0f}€ (+{margin:.0f}%)")

    if match.target_price and match.is_instant_buy:
        lines.append(f"🎯 Prix cible: {match.target_price:.0f}€ ✅ EN DESSOUS")

    lines.extend([
        "",
        f"🔑 Mots-clés matchés: {', '.join(match.matched_keywords)} ({match.keyword_match_ratio:.0%})",
        "",
        f"🔗 {match.listing_url}",
    ])

    return "\n".join(lines)
