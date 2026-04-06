"""Celery Beat schedule and periodic task configuration."""

from celery.schedules import crontab

from app.config import settings
from app.worker import celery_app

# --------------------------------------------------------------------------
# Celery Beat schedule
# --------------------------------------------------------------------------

celery_app.conf.beat_schedule = {
    # Scrape all platforms at the configured interval (default: every 5 min)
    "scrape-all-platforms": {
        "task": "scrape_all",
        "schedule": settings.SCRAPE_INTERVAL_SECONDS,
    },
    # Daily digest at 20:00 UTC
    "daily-digest": {
        "task": "send_daily_digest",
        "schedule": crontab(hour=20, minute=0),
    },
    # Clean old listings weekly (Sunday at 03:00 UTC)
    "cleanup-old-listings": {
        "task": "cleanup_old_listings",
        "schedule": crontab(hour=3, minute=0, day_of_week=0),
    },
}


# --------------------------------------------------------------------------
# Cleanup task (registered here since it's schedule-only)
# --------------------------------------------------------------------------

@celery_app.task(name="cleanup_old_listings")
def cleanup_old_listings():
    """Remove listings older than 30 days that were not flagged as deals."""
    import asyncio

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(_cleanup_old_listings_async())
    finally:
        loop.close()


async def _cleanup_old_listings_async():
    import logging
    from datetime import datetime, timedelta, timezone

    from sqlalchemy import delete, select

    from app.database import async_session_factory
    from app.models import Deal, Listing

    logger = logging.getLogger(__name__)
    cutoff = datetime.now(timezone.utc) - timedelta(days=30)

    async with async_session_factory() as session:
        # Find listings older than 30 days that have NO associated deals
        subq = select(Deal.listing_id).distinct().subquery()
        stmt = (
            delete(Listing)
            .where(Listing.created_at < cutoff)
            .where(Listing.id.notin_(select(subq.c.listing_id)))
        )
        result = await session.execute(stmt)
        deleted = result.rowcount
        await session.commit()

    logger.info("Cleanup: deleted %d old listings with no deals", deleted)
