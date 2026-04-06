"""
LeBonCoin scraper — web scraping (no official API).

LeBonCoin is aggressive with bot detection. This scraper uses:
- User-Agent rotation
- Random delays between requests (2-5s)
- Realistic headers and cookie handling
- BeautifulSoup for HTML parsing

NOTE: LeBonCoin frequently changes their HTML structure and API endpoints.
This scraper targets their internal API which returns JSON and is more
stable than scraping HTML directly.
"""

import asyncio
import json
import logging
import random
from datetime import datetime, timezone

import httpx
from bs4 import BeautifulSoup

from app.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)

# LeBonCoin internal API (used by their frontend)
LBC_API_URL = "https://api.leboncoin.fr/finder/search"
LBC_WEB_URL = "https://www.leboncoin.fr/recherche"

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36 Edg/123.0.0.0",
]

# Default headers to look like a real browser
BASE_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "Cache-Control": "max-age=0",
}

# Headers for their internal API
API_HEADERS = {
    "Accept": "application/json",
    "Accept-Language": "fr-FR,fr;q=0.9",
    "Content-Type": "application/json",
    "Origin": "https://www.leboncoin.fr",
    "Referer": "https://www.leboncoin.fr/",
    "api_key": "ba0c2dad52b3ec",  # Public API key used by their frontend
}


class LeBonCoinScraper(BaseScraper):
    platform = "leboncoin"

    def __init__(self) -> None:
        super().__init__()
        self._client: httpx.AsyncClient | None = None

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
            # Warm up session — visit homepage to get cookies
            try:
                await self._client.get("https://www.leboncoin.fr/")
                self.logger.debug("LeBonCoin session warmed up")
            except Exception as exc:
                self.logger.warning("Failed to warm up LBC session: %s", exc)

        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    def _rotate_ua(self) -> str:
        ua = random.choice(USER_AGENTS)
        if self._client:
            self._client.headers["User-Agent"] = ua
        return ua

    async def _random_delay(self) -> None:
        """Anti-detection: random delay between 2 and 5 seconds."""
        delay = random.uniform(2.0, 5.0)
        self.logger.debug("Anti-detection delay: %.1fs", delay)
        await asyncio.sleep(delay)

    # ------------------------------------------------------------------
    # Scrape — tries the internal API first, falls back to HTML scraping
    # ------------------------------------------------------------------

    async def scrape(
        self, search_queries: list[str], max_results: int = 100
    ) -> list[dict]:
        all_items: list[dict] = []

        for query in search_queries:
            self.logger.info("LeBonCoin search: q=%r max_results=%d", query, max_results)

            items = await self._scrape_via_api(query, max_results)
            if not items:
                self.logger.info("API scrape returned 0 items, trying HTML fallback")
                items = await self._scrape_via_html(query, max_results)

            all_items.extend(items)
            self.logger.info("LeBonCoin query %r: fetched %d items", query, len(items))

            if len(search_queries) > 1:
                await self._random_delay()

        self.logger.info("LeBonCoin total raw items: %d", len(all_items))
        return all_items

    async def _scrape_via_api(self, query: str, max_results: int) -> list[dict]:
        """Use LeBonCoin's internal JSON API."""
        items: list[dict] = []
        client = await self._get_client()
        page = 1
        per_page = min(max_results, 35)  # LBC pages typically have ~35 items

        while len(items) < max_results:
            self._rotate_ua()
            payload = {
                "limit": per_page,
                "limit_alu": 3,
                "offset": (page - 1) * per_page,
                "keywords": query,
                "sort_by": "time",
                "sort_order": "desc",
            }

            try:
                resp = await client.post(
                    LBC_API_URL,
                    json=payload,
                    headers={
                        **API_HEADERS,
                        "User-Agent": random.choice(USER_AGENTS),
                    },
                )

                if resp.status_code == 403:
                    self.logger.warning("LeBonCoin API returned 403 — likely bot detection")
                    break

                if resp.status_code == 429:
                    self.logger.warning("LeBonCoin API rate-limited")
                    await asyncio.sleep(10)
                    continue

                resp.raise_for_status()
                data = resp.json()

            except httpx.HTTPStatusError as exc:
                self.logger.error(
                    "LBC API error %d: %s", exc.response.status_code, exc.response.text[:300]
                )
                break
            except Exception as exc:
                self.logger.error("LBC API request failed: %s", exc)
                break

            ads = data.get("ads", [])
            if not ads:
                break

            for ad in ads:
                ad["_source"] = "api"
            items.extend(ads)

            total = data.get("total", 0)
            if len(items) >= total or len(items) >= max_results:
                break

            page += 1
            await self._random_delay()

        return items[:max_results]

    async def _scrape_via_html(self, query: str, max_results: int) -> list[dict]:
        """Fallback: scrape the HTML search results page."""
        items: list[dict] = []
        client = await self._get_client()
        page = 1

        while len(items) < max_results:
            self._rotate_ua()
            params = {"text": query, "page": page}

            try:
                resp = await client.get(LBC_WEB_URL, params=params)
                if resp.status_code == 403:
                    self.logger.warning("LBC HTML 403 — bot detected")
                    break
                resp.raise_for_status()
            except Exception as exc:
                self.logger.error("LBC HTML request failed: %s", exc)
                break

            soup = BeautifulSoup(resp.text, "lxml")

            # LeBonCoin embeds listing data as JSON in a script tag
            script_data = self._extract_json_from_html(soup)
            if script_data:
                ads = script_data.get("props", {}).get("pageProps", {}).get("searchData", {}).get("ads", [])
                if ads:
                    for ad in ads:
                        ad["_source"] = "html_json"
                    items.extend(ads)
                else:
                    self.logger.debug("No ads found in HTML JSON data")
                    break
            else:
                # Try parsing raw HTML cards as last resort
                cards = self._parse_html_cards(soup)
                if not cards:
                    self.logger.debug("No listing cards found on page %d", page)
                    break
                items.extend(cards)

            page += 1
            await self._random_delay()

        return items[:max_results]

    @staticmethod
    def _extract_json_from_html(soup: BeautifulSoup) -> dict | None:
        """Extract the __NEXT_DATA__ JSON blob from LeBonCoin's Next.js page."""
        script = soup.find("script", id="__NEXT_DATA__")
        if script and script.string:
            try:
                return json.loads(script.string)
            except json.JSONDecodeError:
                return None
        return None

    @staticmethod
    def _parse_html_cards(soup: BeautifulSoup) -> list[dict]:
        """Parse listing cards from raw HTML. Fragile — changes frequently."""
        items = []
        # LeBonCoin uses data-qa-id attributes on listing cards
        cards = soup.find_all("a", {"data-qa-id": "aditem_container"})
        for card in cards:
            try:
                item: dict = {"_source": "html_card"}

                # Title
                title_el = card.find("p", {"data-qa-id": "aditem_title"})
                item["subject"] = title_el.get_text(strip=True) if title_el else None

                # Price
                price_el = card.find("span", {"data-qa-id": "aditem_price"})
                price_text = price_el.get_text(strip=True) if price_el else None
                item["price"] = [price_text] if price_text else None

                # URL
                href = card.get("href")
                item["url"] = f"https://www.leboncoin.fr{href}" if href else None

                # ID from URL
                if href:
                    parts = href.rstrip("/").split("/")
                    item["list_id"] = parts[-1] if parts else None

                # Location
                loc_el = card.find("p", {"data-qa-id": "aditem_location"})
                item["location"] = {}
                if loc_el:
                    item["location"]["city"] = loc_el.get_text(strip=True)

                items.append(item)
            except Exception:
                continue

        return items

    # ------------------------------------------------------------------
    # Normalize
    # ------------------------------------------------------------------

    async def normalize(self, raw_listing: dict) -> dict:
        """Convert a LeBonCoin ad (from API or HTML) to standard schema."""
        source = raw_listing.get("_source", "unknown")

        # External ID
        external_id = str(raw_listing.get("list_id", ""))
        if not external_id:
            self.logger.warning("LBC ad missing list_id")
            return {}

        # Title
        title = raw_listing.get("subject")
        if not title:
            self.logger.warning("LBC ad %s missing title", external_id)
            return {}

        # URL
        url = raw_listing.get("url")
        if not url:
            url = f"https://www.leboncoin.fr/ad/{external_id}"
            self.logger.debug("LBC ad %s: constructed URL", external_id)

        # Price
        price = self._extract_price(raw_listing)
        if price is None:
            self.logger.warning("LBC ad %s has no parseable price", external_id)
            return {}

        # Description
        description = raw_listing.get("body")

        # Seller type
        owner = raw_listing.get("owner", {})
        owner_type = owner.get("type") if isinstance(owner, dict) else None
        seller_type = None
        if owner_type == "private":
            seller_type = "individual"
        elif owner_type == "pro":
            seller_type = "professional"
        elif owner_type:
            self.logger.debug("LBC ad %s: unknown owner type %r", external_id, owner_type)

        # Category
        category_info = raw_listing.get("category", {})
        category = category_info.get("name") if isinstance(category_info, dict) else None

        # Images
        images_raw = raw_listing.get("images", {})
        images = None
        if isinstance(images_raw, dict):
            urls = images_raw.get("urls", []) or images_raw.get("urls_large", [])
            if urls:
                images = urls
        elif isinstance(images_raw, list):
            images = images_raw if images_raw else None

        # Location
        location = None
        loc_data = raw_listing.get("location", {})
        if isinstance(loc_data, dict):
            loc_parts = [
                loc_data.get("city"),
                loc_data.get("department_name"),
                loc_data.get("region_name"),
            ]
            loc_parts = [p for p in loc_parts if p]
            if loc_parts:
                location = ", ".join(loc_parts)

        # Dates
        listing_date = self._parse_date(
            raw_listing.get("first_publication_date") or raw_listing.get("index_date")
        )

        # Views — may be available in some API responses
        view_count = raw_listing.get("count_photo")  # Not views, but sometimes views leak here
        # Actually views are not reliably available — set to None
        view_count = None

        return {
            "platform": self.platform,
            "external_id": external_id,
            "url": url,
            "title": title,
            "description": description,
            "price": price,
            "currency": "EUR",
            "seller_type": seller_type,
            "category": category,
            "images": images,
            "location": location,
            "listing_date": listing_date,
            "end_date": None,  # LeBonCoin listings don't have end dates
            "view_count": view_count,
            "bid_count": None,  # Not an auction platform
            "raw_data": raw_listing,
        }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_price(ad: dict) -> float | None:
        """Extract price from various LBC data formats."""
        # API format: price is a list like [1234]
        price_field = ad.get("price")
        if isinstance(price_field, list) and price_field:
            try:
                return float(price_field[0])
            except (ValueError, TypeError):
                pass
        elif isinstance(price_field, (int, float)):
            return float(price_field)
        elif isinstance(price_field, str):
            # HTML scrape: "1 234 €"
            cleaned = price_field.replace("€", "").replace("\u00a0", "").replace(" ", "").strip()
            try:
                return float(cleaned)
            except (ValueError, TypeError):
                pass
        return None

    @staticmethod
    def _parse_date(date_str: str | None) -> datetime | None:
        if not date_str:
            return None
        try:
            cleaned = date_str.replace("Z", "+00:00")
            return datetime.fromisoformat(cleaned)
        except (ValueError, TypeError):
            return None
