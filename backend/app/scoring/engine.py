"""
Scoring engine for Deal Hunter.

Takes a listing, runs all signal detectors, computes a composite score 0-100,
and returns a structured ScoringResult.

Rule: zéro hypothèse, zéro interpolation — missing data is logged, never invented.
"""

import logging
from dataclasses import dataclass, field
from typing import Optional

from .market_data import estimate_market_value
from .signals import ALL_DETECTORS

logger = logging.getLogger(__name__)


@dataclass
class ScoringResult:
    """Result of scoring a single listing."""

    score: float  # 0-100
    signals: list[dict] = field(default_factory=list)
    estimated_market_value: Optional[dict] = None
    listing_id: Optional[str] = None
    missing_fields: list[str] = field(default_factory=list)


# Fields we'd ideally want on every listing
EXPECTED_FIELDS = [
    "title", "description", "price", "category", "seller_type",
    "views", "bids", "photo_count", "photos", "end_time", "type",
    "brand", "model", "condition",
]


async def score_listing(
    listing: dict,
    *,
    db_session=None,
) -> ScoringResult:
    """
    Main entry point. Score a listing by running all signal detectors.

    Args:
        listing: dict with listing data (or a model converted to dict).
        db_session: optional async DB session for market value lookups.

    Returns:
        ScoringResult with score 0-100, detected signals, and metadata.
    """
    # If listing is a model object with a dict() method, convert it
    if hasattr(listing, "dict"):
        listing = listing.dict()
    elif hasattr(listing, "__dict__") and not isinstance(listing, dict):
        listing = vars(listing)

    listing_id = listing.get("id") or listing.get("listing_id")
    logger.info("Scoring listing %s", listing_id or "(no id)")

    # ---------------------------------------------------------------
    # Log missing fields
    # ---------------------------------------------------------------
    missing_fields = [f for f in EXPECTED_FIELDS if listing.get(f) is None]
    if missing_fields:
        logger.info(
            "Listing %s missing fields: %s",
            listing_id or "(no id)",
            ", ".join(missing_fields),
        )

    # ---------------------------------------------------------------
    # Enrich with market value if possible (but don't require it)
    # ---------------------------------------------------------------
    estimated_mv = None
    if listing.get("market_value") is None:
        brand = listing.get("brand")
        model = listing.get("model")
        condition = listing.get("condition")
        category = listing.get("category")

        if brand or model or category:
            estimated_mv = await estimate_market_value(
                brand=brand,
                model=model,
                condition=condition,
                category=category,
                db_session=db_session,
            )
            if estimated_mv is not None:
                listing = {**listing, "market_value": estimated_mv}
                logger.info(
                    "Listing %s: estimated market value = %s",
                    listing_id or "(no id)",
                    estimated_mv,
                )

    # ---------------------------------------------------------------
    # Run all signal detectors
    # ---------------------------------------------------------------
    detected_signals = []
    for detector in ALL_DETECTORS:
        try:
            result = detector(listing)
            if result is not None:
                detected_signals.append(result)
                logger.debug(
                    "Listing %s: signal '%s' detected (w=%s, c=%.3f)",
                    listing_id or "(no id)",
                    result["name"],
                    result["weight"],
                    result["confidence"],
                )
        except Exception:
            logger.exception(
                "Listing %s: detector '%s' raised an exception",
                listing_id or "(no id)",
                detector.__name__,
            )

    # ---------------------------------------------------------------
    # Compute composite score: sum of (weight * confidence), capped at 100
    # ---------------------------------------------------------------
    raw_score = sum(s["weight"] * s["confidence"] for s in detected_signals)
    final_score = min(100.0, round(raw_score, 2))

    logger.info(
        "Listing %s scored %.1f (%d signals detected)",
        listing_id or "(no id)",
        final_score,
        len(detected_signals),
    )

    return ScoringResult(
        score=final_score,
        signals=detected_signals,
        estimated_market_value=estimated_mv,
        listing_id=listing_id,
        missing_fields=missing_fields,
    )
