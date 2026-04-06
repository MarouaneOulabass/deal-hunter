"""
Abstract base scraper — all platform scrapers inherit from this.

Provides: retry logic, normalization contract, deduplication, storage.
Rule: zéro hypothèse — missing fields stay None, never invented.
"""

import hashlib
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from tenacity import (
    RetryError,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.database import async_session_factory
from app.models.listing import Listing, Platform

logger = logging.getLogger(__name__)


@dataclass
class ScrapeResult:
    """Outcome of a full scrape run."""

    platform: str
    total_fetched: int = 0
    total_new: int = 0
    total_updated: int = 0
    total_errors: int = 0
    errors: list[dict] = field(default_factory=list)
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    finished_at: datetime | None = None


class BaseScraper(ABC):
    """Abstract base class for all platform scrapers."""

    platform: str  # Must be set by each subclass (matches Platform enum value)

    def __init__(self) -> None:
        self.logger = logging.getLogger(f"scraper.{self.platform}")

    # ------------------------------------------------------------------
    # Abstract methods — each platform implements these
    # ------------------------------------------------------------------

    @abstractmethod
    async def scrape(
        self, search_queries: list[str], max_results: int = 100
    ) -> list[dict]:
        """
        Fetch raw listings from the platform.
        Returns a list of platform-specific dicts (raw API/HTML data).
        """

    @abstractmethod
    async def normalize(self, raw_listing: dict) -> dict:
        """
        Convert a platform-specific raw dict into our standard schema.

        Required keys in output:
            platform, external_id, url, title, price, currency

        Optional (None if unavailable):
            description, seller_type, category, images, location,
            listing_date, end_date, view_count, bid_count, raw_data
        """

    # ------------------------------------------------------------------
    # Public entry-point
    # ------------------------------------------------------------------

    async def run(self, queries: list[str], max_results: int = 100) -> ScrapeResult:
        """Full scrape run: fetch → normalize → deduplicate → store."""
        result = ScrapeResult(platform=self.platform)
        self.logger.info(
            "Starting scrape run | queries=%s max_results=%d",
            queries,
            max_results,
        )

        # 1. Fetch raw listings (with retries)
        try:
            raw_listings = await self._scrape_with_retry(queries, max_results)
        except RetryError as exc:
            self.logger.error("Scrape failed after retries: %s", exc)
            result.total_errors += 1
            result.errors.append({"phase": "scrape", "error": str(exc)})
            result.finished_at = datetime.now(timezone.utc)
            return result

        result.total_fetched = len(raw_listings)
        self.logger.info("Fetched %d raw listings", len(raw_listings))

        # 2. Normalize each listing
        normalized: list[dict] = []
        for raw in raw_listings:
            try:
                item = await self.normalize(raw)
                if item and item.get("external_id") and item.get("title"):
                    normalized.append(item)
                else:
                    self.logger.warning(
                        "Skipping listing — missing external_id or title after normalize"
                    )
                    result.total_errors += 1
            except Exception as exc:
                self.logger.warning("Normalize error: %s", exc, exc_info=True)
                result.total_errors += 1
                result.errors.append({"phase": "normalize", "error": str(exc)})

        # 3. Deduplicate within this batch
        normalized = self._deduplicate(normalized)
        self.logger.info("Normalized & deduplicated: %d listings", len(normalized))

        # 4. Upsert into database
        new_count, updated_count = await self._upsert_listings(normalized, result)
        result.total_new = new_count
        result.total_updated = updated_count

        result.finished_at = datetime.now(timezone.utc)
        duration = (result.finished_at - result.started_at).total_seconds()
        self.logger.info(
            "Scrape run complete in %.1fs | fetched=%d new=%d updated=%d errors=%d",
            duration,
            result.total_fetched,
            result.total_new,
            result.total_updated,
            result.total_errors,
        )
        return result

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type((ConnectionError, TimeoutError, OSError)),
        reraise=True,
    )
    async def _scrape_with_retry(
        self, queries: list[str], max_results: int
    ) -> list[dict]:
        """Wraps scrape() with tenacity retries."""
        return await self.scrape(queries, max_results)

    def _deduplicate(self, listings: list[dict]) -> list[dict]:
        """Remove duplicates by (platform, external_id)."""
        seen: set[str] = set()
        unique: list[str] = []
        for item in listings:
            key = f"{item.get('platform')}:{item.get('external_id')}"
            if key not in seen:
                seen.add(key)
                unique.append(item)
        return unique

    async def _upsert_listings(
        self, listings: list[dict], result: ScrapeResult
    ) -> tuple[int, int]:
        """
        Insert new listings or update existing ones.
        Returns (new_count, updated_count).
        """
        if not listings:
            return 0, 0

        new_count = 0
        updated_count = 0

        async with async_session_factory() as session:
            for item in listings:
                try:
                    stmt = (
                        pg_insert(Listing)
                        .values(**item)
                        .on_conflict_do_update(
                            constraint="uq_platform_external_id",
                            set_={
                                "title": item.get("title"),
                                "description": item.get("description"),
                                "price": item.get("price"),
                                "currency": item.get("currency"),
                                "seller_type": item.get("seller_type"),
                                "category": item.get("category"),
                                "images": item.get("images"),
                                "location": item.get("location"),
                                "listing_date": item.get("listing_date"),
                                "end_date": item.get("end_date"),
                                "view_count": item.get("view_count"),
                                "bid_count": item.get("bid_count"),
                                "raw_data": item.get("raw_data"),
                            },
                        )
                    )
                    db_result = await session.execute(stmt)

                    # Check if it was an insert or update via rowcount heuristic
                    # PostgreSQL INSERT ON CONFLICT returns xmax=0 for new rows
                    # We approximate: if the row existed, it's an update
                    existing = await session.execute(
                        select(Listing).where(
                            Listing.platform == item["platform"],
                            Listing.external_id == item["external_id"],
                        )
                    )
                    row = existing.scalar_one_or_none()
                    if row and row.created_at == row.updated_at:
                        new_count += 1
                    else:
                        updated_count += 1

                except Exception as exc:
                    self.logger.warning(
                        "DB upsert error for %s:%s — %s",
                        item.get("platform"),
                        item.get("external_id"),
                        exc,
                    )
                    result.total_errors += 1
                    result.errors.append(
                        {
                            "phase": "upsert",
                            "external_id": item.get("external_id"),
                            "error": str(exc),
                        }
                    )

            await session.commit()

        return new_count, updated_count

    @staticmethod
    def _safe_get(data: dict, *keys: str, default: Any = None) -> Any:
        """Safely traverse nested dicts. Returns default if any key is missing."""
        current = data
        for key in keys:
            if not isinstance(current, dict):
                return default
            current = current.get(key)
            if current is None:
                return default
        return current

    @staticmethod
    def _fingerprint(text: str) -> str:
        """Produce a short hash for dedup or logging."""
        return hashlib.md5(text.encode()).hexdigest()[:12]
