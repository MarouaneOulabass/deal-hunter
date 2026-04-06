"""
Market value estimation for Deal Hunter.

Phase 1: uses internal historical data (average of past deals for similar items).
Future phases will integrate external pricing APIs.

Rule: zéro hypothèse, zéro interpolation — if data is insufficient, return None.
"""

import logging
from typing import Optional

logger = logging.getLogger(__name__)

# Minimum number of past listings required to produce an estimate
MIN_SAMPLE_SIZE = 3


async def estimate_market_value(
    brand: Optional[str] = None,
    model: Optional[str] = None,
    condition: Optional[str] = None,
    category: Optional[str] = None,
    *,
    db_session=None,
) -> Optional[dict]:
    """
    Estimate the market value of an item based on historical data.

    Returns:
        {"value": float, "confidence": float 0-1, "sample_size": int}
        or None if insufficient data.
    """
    if not brand and not model and not category:
        logger.info(
            "estimate_market_value: no brand, model, or category provided — "
            "cannot estimate"
        )
        return None

    if db_session is None:
        logger.info(
            "estimate_market_value: no db_session — "
            "falling back to in-memory stub"
        )
        return await _estimate_from_stub(brand, model, condition, category)

    return await _estimate_from_db(db_session, brand, model, condition, category)


async def _estimate_from_db(
    db_session,
    brand: Optional[str],
    model: Optional[str],
    condition: Optional[str],
    category: Optional[str],
) -> Optional[dict]:
    """
    Query the database for past listings with similar attributes
    and compute an average sold price.

    This uses raw SQL via SQLAlchemy's async session for flexibility.
    The query progressively relaxes filters to find enough samples.
    """
    from sqlalchemy import text

    # Build filters progressively: brand+model+condition → brand+model → brand+category
    filter_sets = _build_filter_sets(brand, model, condition, category)

    for filters, params in filter_sets:
        if not filters:
            continue

        where_clause = " AND ".join(filters)
        query = text(
            f"SELECT price FROM listings "
            f"WHERE {where_clause} "
            f"AND price IS NOT NULL "
            f"AND sold = true "
            f"ORDER BY created_at DESC "
            f"LIMIT 100"
        )

        try:
            result = await db_session.execute(query, params)
            rows = result.fetchall()
        except Exception:
            logger.exception("estimate_market_value: database query failed")
            return None

        if len(rows) < MIN_SAMPLE_SIZE:
            continue

        prices = [row[0] for row in rows]
        avg_price = sum(prices) / len(prices)

        # Confidence based on sample size and price dispersion
        sample_size = len(prices)
        confidence = _compute_confidence(prices, sample_size)

        logger.info(
            "estimate_market_value: brand=%s model=%s → value=%.2f "
            "confidence=%.2f sample_size=%d",
            brand, model, avg_price, confidence, sample_size,
        )

        return {
            "value": round(avg_price, 2),
            "confidence": round(confidence, 3),
            "sample_size": sample_size,
        }

    logger.info(
        "estimate_market_value: insufficient data for brand=%s model=%s "
        "condition=%s category=%s",
        brand, model, condition, category,
    )
    return None


def _build_filter_sets(
    brand: Optional[str],
    model: Optional[str],
    condition: Optional[str],
    category: Optional[str],
) -> list[tuple[list[str], dict]]:
    """
    Build progressively relaxed filter sets.
    Returns list of (filter_clauses, params) tuples ordered from most to least specific.
    """
    sets = []

    # Most specific: brand + model + condition
    if brand and model and condition:
        sets.append((
            [
                "LOWER(brand) = LOWER(:brand)",
                "LOWER(model) = LOWER(:model)",
                "LOWER(condition) = LOWER(:condition)",
            ],
            {"brand": brand, "model": model, "condition": condition},
        ))

    # brand + model
    if brand and model:
        sets.append((
            [
                "LOWER(brand) = LOWER(:brand)",
                "LOWER(model) = LOWER(:model)",
            ],
            {"brand": brand, "model": model},
        ))

    # brand + category
    if brand and category:
        sets.append((
            [
                "LOWER(brand) = LOWER(:brand)",
                "LOWER(category) = LOWER(:category)",
            ],
            {"brand": brand, "category": category},
        ))

    # brand only
    if brand:
        sets.append((
            ["LOWER(brand) = LOWER(:brand)"],
            {"brand": brand},
        ))

    return sets


def _compute_confidence(prices: list[float], sample_size: int) -> float:
    """
    Compute confidence score 0-1 based on sample size and price dispersion.
    More samples + tighter clustering → higher confidence.
    """
    # Sample size component: caps at 50 samples
    size_score = min(1.0, sample_size / 50)

    # Dispersion component: coefficient of variation
    if len(prices) < 2:
        dispersion_score = 0.3
    else:
        mean = sum(prices) / len(prices)
        if mean == 0:
            dispersion_score = 0.3
        else:
            variance = sum((p - mean) ** 2 for p in prices) / len(prices)
            cv = (variance ** 0.5) / mean  # coefficient of variation
            # cv=0 → perfect, cv>=1 → low confidence
            dispersion_score = max(0.0, 1.0 - cv)

    return 0.5 * size_score + 0.5 * dispersion_score


async def _estimate_from_stub(
    brand: Optional[str],
    model: Optional[str],
    condition: Optional[str],
    category: Optional[str],
) -> Optional[dict]:
    """
    Stub estimator for development/testing when no database is available.
    Returns None — we never invent values.
    """
    logger.info(
        "estimate_market_value (stub): no database available, "
        "returning None for brand=%s model=%s",
        brand, model,
    )
    return None
