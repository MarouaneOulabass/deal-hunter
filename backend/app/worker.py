"""Celery application and task definitions."""

import asyncio
import logging
import uuid
from datetime import datetime, timezone

from celery import Celery
from sqlalchemy import select

from app.config import settings

logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------
# Celery app
# --------------------------------------------------------------------------

celery_app = Celery(
    "deal_hunter",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    # Retry policy for broker connection
    broker_connection_retry_on_startup=True,
)


def _run_async(coro):
    """Run an async coroutine from a sync Celery task."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# --------------------------------------------------------------------------
# Tasks
# --------------------------------------------------------------------------


@celery_app.task(name="scrape_platform", bind=True, max_retries=2)
def scrape_platform(self, platform: str, queries: list[str]):
    """Run a single platform scraper, score results, send alerts for score >= 70.

    Args:
        platform: Platform name (ebay, leboncoin, vinted, etc.)
        queries: List of search queries to run.
    """
    _run_async(_scrape_platform_async(platform, queries))


async def _scrape_platform_async(platform: str, queries: list[str]):
    from app.database import async_session_factory
    from app.models import Deal, Listing, ScrapeRun, ScrapeStatus
    from app.alerts.notifier import DealNotifier

    run_id = uuid.uuid4()
    notifier = DealNotifier()

    async with async_session_factory() as session:
        scrape_run = ScrapeRun(
            id=run_id,
            platform=platform,
            status=ScrapeStatus.running,
        )
        session.add(scrape_run)
        await session.commit()

    try:
        # Import the appropriate scraper dynamically
        # Scrapers are expected to expose: async def scrape(queries) -> list[dict]
        scraper_module = _get_scraper(platform)
        if scraper_module is None:
            raise ValueError(f"No scraper found for platform: {platform}")

        raw_listings = await scraper_module.scrape(queries)
        logger.info("Platform %s: found %d raw listings", platform, len(raw_listings))

        listings_found = 0
        deals_found = 0

        async with async_session_factory() as session:
            for raw in raw_listings:
                # Check for duplicates
                stmt = select(Listing).where(
                    Listing.platform == platform,
                    Listing.external_id == raw["external_id"],
                )
                existing = (await session.execute(stmt)).scalar_one_or_none()
                if existing:
                    continue

                listing = Listing(
                    platform=platform,
                    external_id=raw["external_id"],
                    url=raw["url"],
                    title=raw["title"],
                    description=raw.get("description"),
                    price=raw["price"],
                    currency=raw.get("currency", "EUR"),
                    seller_type=raw.get("seller_type"),
                    category=raw.get("category"),
                    images=raw.get("images"),
                    location=raw.get("location"),
                    listing_date=raw.get("listing_date"),
                    end_date=raw.get("end_date"),
                    view_count=raw.get("view_count"),
                    bid_count=raw.get("bid_count"),
                    raw_data=raw.get("raw_data"),
                )
                session.add(listing)
                await session.flush()
                listings_found += 1

                # Score the listing
                score_result = await _score_listing(listing)
                if score_result is None:
                    continue

                deal = Deal(
                    listing_id=listing.id,
                    score=score_result["score"],
                    estimated_market_value=score_result.get("market_value"),
                    price_gap_percent=score_result.get("price_gap_percent"),
                    signals=score_result.get("signals"),
                )
                session.add(deal)
                deals_found += 1

                # Alert if score meets threshold
                if score_result["score"] >= settings.ALERT_SCORE_THRESHOLD:
                    deal_dict = {
                        "id": deal.id,
                        "title": listing.title,
                        "price": float(listing.price),
                        "currency": listing.currency,
                        "market_value": score_result.get("market_value"),
                        "price_gap_percent": score_result.get("price_gap_percent"),
                        "score": score_result["score"],
                        "platform": listing.platform,
                        "url": listing.url,
                        "signals": score_result.get("signals", []),
                        "images": listing.images or [],
                    }
                    await notifier.notify(deal_dict)
                    deal.alerted = True
                    deal.alerted_at = datetime.now(timezone.utc)

            await session.commit()

        # Update scrape run
        async with async_session_factory() as session:
            scrape_run = await session.get(ScrapeRun, run_id)
            scrape_run.status = ScrapeStatus.completed
            scrape_run.finished_at = datetime.now(timezone.utc)
            scrape_run.listings_found = listings_found
            scrape_run.deals_found = deals_found
            await session.commit()

        logger.info(
            "Platform %s scrape completed: %d listings, %d deals",
            platform,
            listings_found,
            deals_found,
        )

    except Exception as exc:
        logger.error("Platform %s scrape failed: %s", platform, exc)
        async with async_session_factory() as session:
            scrape_run = await session.get(ScrapeRun, run_id)
            if scrape_run:
                scrape_run.status = ScrapeStatus.failed
                scrape_run.finished_at = datetime.now(timezone.utc)
                scrape_run.error_message = str(exc)
                await session.commit()
        raise


def _get_scraper(platform: str):
    """Dynamically import and return the scraper module for a platform."""
    try:
        import importlib
        module = importlib.import_module(f"app.scrapers.{platform}")
        return module
    except ImportError:
        logger.error("Scraper module not found for platform: %s", platform)
        return None


async def _score_listing(listing) -> dict | None:
    """Score a listing. Returns score dict or None if scoring fails."""
    try:
        # Import scoring module dynamically to avoid circular imports
        from app.scoring import engine as scoring_engine
        return await scoring_engine.score(listing)
    except ImportError:
        logger.warning("Scoring engine not available yet, skipping scoring")
        return None
    except Exception as exc:
        logger.error("Scoring failed for listing %s: %s", listing.id, exc)
        return None


@celery_app.task(name="scrape_all")
def scrape_all():
    """Run scrapers for all enabled platforms."""
    # Default queries can be expanded via config later
    platforms_queries = {
        "ebay": ["vintage watch", "limited edition sneakers", "rare vinyl"],
    }

    for platform, queries in platforms_queries.items():
        try:
            scrape_platform.delay(platform, queries)
            logger.info("Dispatched scrape task for platform: %s", platform)
        except Exception as exc:
            logger.error("Failed to dispatch scrape for %s: %s", platform, exc)


@celery_app.task(name="send_daily_digest")
def send_daily_digest():
    """Generate and send the daily digest for mid-score deals."""
    from app.alerts.digest import generate_digest

    _run_async(
        generate_digest(
            min_score=settings.DIGEST_SCORE_THRESHOLD,
            max_score=settings.ALERT_SCORE_THRESHOLD - 1,
        )
    )


@celery_app.task(name="score_and_alert", bind=True, max_retries=2)
def score_and_alert(self, listing_id: str):
    """Score a single listing and send alert if threshold is met.

    Args:
        listing_id: UUID string of the listing to score.
    """
    _run_async(_score_and_alert_async(listing_id))


async def _score_and_alert_async(listing_id: str):
    from app.database import async_session_factory
    from app.models import Deal, Listing
    from app.alerts.notifier import DealNotifier

    async with async_session_factory() as session:
        listing = await session.get(Listing, uuid.UUID(listing_id))
        if listing is None:
            logger.error("Listing not found: %s", listing_id)
            return

        score_result = await _score_listing(listing)
        if score_result is None:
            return

        deal = Deal(
            listing_id=listing.id,
            score=score_result["score"],
            estimated_market_value=score_result.get("market_value"),
            price_gap_percent=score_result.get("price_gap_percent"),
            signals=score_result.get("signals"),
        )
        session.add(deal)

        if score_result["score"] >= settings.ALERT_SCORE_THRESHOLD:
            notifier = DealNotifier()
            deal_dict = {
                "id": deal.id,
                "title": listing.title,
                "price": float(listing.price),
                "currency": listing.currency,
                "market_value": score_result.get("market_value"),
                "price_gap_percent": score_result.get("price_gap_percent"),
                "score": score_result["score"],
                "platform": listing.platform,
                "url": listing.url,
                "signals": score_result.get("signals", []),
                "images": listing.images or [],
            }
            await notifier.notify(deal_dict)
            deal.alerted = True
            deal.alerted_at = datetime.now(timezone.utc)

        await session.commit()
        logger.info(
            "Listing %s scored: %d",
            listing_id,
            score_result["score"],
        )
