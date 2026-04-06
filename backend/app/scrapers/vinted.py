"""
Vinted scraper — uses Vinted's internal API (api.vinted.fr).

Vinted sellers are always individuals (no pro sellers on the platform).
Anti-detection: session management, realistic headers, delays.
"""

import asyncio
import logging
import random
from datetime import datetime, timezone

import httpx

from app.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)

VINTED_API_URL = "https://www.vinted.fr/api/v2/catalog/items"
VINTED_WEB_URL = "https://www.vinted.fr"

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
]

BASE_HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "fr-FR,fr;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-origin",
}


class VintedScraper(BaseScraper):
    platform = "vinted"

    def __init__(self) -> None:
        super().__init__()
        self._client: httpx.AsyncClient | None = None
        self._session_initialized: bool = False

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(30.0, connect=10.0),
                follow_redirects=True,
                headers={
                    **BASE_HEADERS,
                    "User-Agent": random.choice(USER_AGENTS),
                },
            )
            self._session_initialized = False

        if not self._session_initialized:
            await self._init_session()

        return self._client

    async def _init_session(self) -> None:
        """
        Visit Vinted homepage to obtain session cookies.
        Vinted requires valid cookies for API access.
        """
        try:
            resp = await self._client.get(VINTED_WEB_URL)
            self.logger.debug("Vinted session init: status=%d", resp.status_code)
            self._session_initialized = True
        except Exception as exc:
            self.logger.warning("Failed to init Vinted session: %s", exc)

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    async def _random_delay(self) -> None:
        delay = random.uniform(1.5, 4.0)
        self.logger.debug("Vinted delay: %.1fs", delay)
        await asyncio.sleep(delay)

    # ------------------------------------------------------------------
    # Scrape
    # ------------------------------------------------------------------

    async def scrape(
        self, search_queries: list[str], max_results: int = 100
    ) -> list[dict]:
        all_items: list[dict] = []
        client = await self._get_client()

        for query in search_queries:
            self.logger.info("Vinted search: q=%r max_results=%d", query, max_results)
            page = 1
            per_page = min(max_results, 96)  # Vinted typically allows up to 96
            fetched = 0

            while fetched < max_results:
                params = {
                    "search_text": query,
                    "page": page,
                    "per_page": per_page,
                    "order": "newest_first",
                }

                try:
                    resp = await client.get(
                        VINTED_API_URL,
                        params=params,
                        headers={
                            "User-Agent": random.choice(USER_AGENTS),
                            "Referer": f"https://www.vinted.fr/catalog?search_text={query}",
                        },
                    )

                    if resp.status_code == 401:
                        self.logger.warning("Vinted 401 — session expired, reinitializing")
                        self._session_initialized = False
                        client = await self._get_client()
                        continue

                    if resp.status_code == 403:
                        self.logger.warning("Vinted 403 — bot detection triggered")
                        break

                    if resp.status_code == 429:
                        self.logger.warning("Vinted rate-limited, waiting 10s")
                        await asyncio.sleep(10)
                        continue

                    resp.raise_for_status()
                    data = resp.json()

                except httpx.HTTPStatusError as exc:
                    self.logger.error(
                        "Vinted API error %d: %s",
                        exc.response.status_code,
                        exc.response.text[:300],
                    )
                    break
                except Exception as exc:
                    self.logger.error("Vinted request failed: %s", exc)
                    break

                items = data.get("items", [])
                if not items:
                    self.logger.debug("No more Vinted results at page %d", page)
                    break

                all_items.extend(items)
                fetched += len(items)

                total_pages = data.get("pagination", {}).get("total_pages", 1)
                if page >= total_pages:
                    break

                page += 1
                await self._random_delay()

            self.logger.info("Vinted query %r: fetched %d items", query, fetched)

            if len(search_queries) > 1:
                await self._random_delay()

        self.logger.info("Vinted total raw items: %d", len(all_items))
        return all_items

    # ------------------------------------------------------------------
    # Normalize
    # ------------------------------------------------------------------

    async def normalize(self, raw_listing: dict) -> dict:
        """Convert a Vinted catalog item to standard schema."""
        item = raw_listing

        external_id = str(item.get("id", ""))
        if not external_id:
            self.logger.warning("Vinted item missing id")
            return {}

        title = item.get("title")
        if not title:
            self.logger.warning("Vinted item %s missing title", external_id)
            return {}

        # URL
        url = item.get("url")
        path = item.get("path")
        if not url and path:
            url = f"{VINTED_WEB_URL}{path}"
        elif not url:
            url = f"{VINTED_WEB_URL}/items/{external_id}"
            self.logger.debug("Vinted item %s: constructed URL", external_id)

        # Price
        price = self._extract_price(item)
        if price is None:
            self.logger.warning("Vinted item %s has no parseable price", external_id)
            return {}

        # Currency
        currency = item.get("currency", "EUR")

        # Description
        description = item.get("description")

        # Build richer description with brand/size/condition if available
        brand = item.get("brand_title") or self._safe_get(item, "brand", "title")
        size = item.get("size_title") or self._safe_get(item, "size", "title")
        status = item.get("status")

        desc_parts = []
        if brand:
            desc_parts.append(f"Marque: {brand}")
        if size:
            desc_parts.append(f"Taille: {size}")
        if status:
            desc_parts.append(f"État: {status}")
        if description:
            desc_parts.append(description)
        full_description = " | ".join(desc_parts) if desc_parts else None

        # Seller type — Vinted is always individual
        seller_type = "individual"

        # Category
        category = item.get("catalog_title") or self._safe_get(
            item, "catalog", "title"
        )

        # Images
        photos = item.get("photos") or item.get("photo", [])
        images = None
        if isinstance(photos, list):
            urls = []
            for photo in photos:
                if isinstance(photo, dict):
                    img_url = photo.get("url") or photo.get("full_size_url")
                    if img_url:
                        urls.append(img_url)
                elif isinstance(photo, str):
                    urls.append(photo)
            if urls:
                images = urls
        elif isinstance(photos, dict):
            img_url = photos.get("url") or photos.get("full_size_url")
            if img_url:
                images = [img_url]

        # Location
        location = None
        user = item.get("user") or {}
        if isinstance(user, dict):
            city = user.get("city")
            country = user.get("country_title")
            loc_parts = [p for p in [city, country] if p]
            if loc_parts:
                location = ", ".join(loc_parts)

        # Dates
        listing_date = self._parse_date(item.get("created_at_ts"))

        # View count & favorites
        view_count = item.get("view_count")
        favourite_count = item.get("favourite_count")
        # Store favourite_count in raw_data — not a direct model field

        return {
            "platform": self.platform,
            "external_id": external_id,
            "url": url,
            "title": title,
            "description": full_description,
            "price": price,
            "currency": currency,
            "seller_type": seller_type,
            "category": category,
            "images": images,
            "location": location,
            "listing_date": listing_date,
            "end_date": None,  # Vinted listings don't expire on a fixed date
            "view_count": view_count,
            "bid_count": None,  # Not an auction platform
            "raw_data": raw_listing,
        }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_price(item: dict) -> float | None:
        """Extract price from Vinted's various price formats."""
        # Direct price field (string like "12.50")
        price_str = item.get("price")
        if isinstance(price_str, str):
            try:
                return float(price_str)
            except (ValueError, TypeError):
                pass
        elif isinstance(price_str, (int, float)):
            return float(price_str)

        # Nested price object
        price_obj = item.get("price", {})
        if isinstance(price_obj, dict):
            amount = price_obj.get("amount")
            if amount is not None:
                try:
                    return float(amount)
                except (ValueError, TypeError):
                    pass

        # total_item_price
        total = item.get("total_item_price")
        if isinstance(total, dict):
            amount = total.get("amount")
            if amount is not None:
                try:
                    return float(amount)
                except (ValueError, TypeError):
                    pass
        elif total is not None:
            try:
                return float(total)
            except (ValueError, TypeError):
                pass

        return None

    @staticmethod
    def _parse_date(timestamp) -> datetime | None:
        """Parse a Unix timestamp or ISO date string."""
        if timestamp is None:
            return None
        # Unix timestamp (int or float)
        if isinstance(timestamp, (int, float)):
            try:
                return datetime.fromtimestamp(timestamp, tz=timezone.utc)
            except (ValueError, OSError):
                return None
        # ISO string
        if isinstance(timestamp, str):
            try:
                cleaned = timestamp.replace("Z", "+00:00")
                return datetime.fromisoformat(cleaned)
            except (ValueError, TypeError):
                return None
        return None
