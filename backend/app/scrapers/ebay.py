"""
eBay scraper — uses the Browse API (RESTful, OAuth2 client credentials).

Endpoint: api.ebay.com/buy/browse/v1/item_summary/search
Auth: client_credentials grant (app_id + cert_id → Bearer token).
"""

import asyncio
import base64
import logging
import time
from datetime import datetime, timezone

import httpx

from app.config import settings
from app.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)

# eBay API constants
EBAY_AUTH_URL = "https://api.ebay.com/identity/v1/oauth2/token"
EBAY_SEARCH_URL = "https://api.ebay.com/buy/browse/v1/item_summary/search"
TOKEN_BUFFER_SECONDS = 60  # refresh token this many seconds before expiry


class EbayScraper(BaseScraper):
    platform = "ebay"

    def __init__(self) -> None:
        super().__init__()
        self._access_token: str | None = None
        self._token_expires_at: float = 0.0
        self._client: httpx.AsyncClient | None = None

    # ------------------------------------------------------------------
    # HTTP client lifecycle
    # ------------------------------------------------------------------

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(30.0, connect=10.0),
                follow_redirects=True,
            )
        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    # ------------------------------------------------------------------
    # OAuth2 — client credentials flow
    # ------------------------------------------------------------------

    async def _ensure_token(self) -> str:
        """Get a valid access token, refreshing if needed."""
        now = time.time()
        if self._access_token and now < self._token_expires_at:
            return self._access_token

        self.logger.info("Requesting new eBay OAuth2 token")
        client = await self._get_client()

        credentials = f"{settings.EBAY_APP_ID}:{settings.EBAY_CERT_ID}"
        b64_credentials = base64.b64encode(credentials.encode()).decode()

        resp = await client.post(
            EBAY_AUTH_URL,
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Authorization": f"Basic {b64_credentials}",
            },
            data={
                "grant_type": "client_credentials",
                "scope": "https://api.ebay.com/oauth/api_scope",
            },
        )
        resp.raise_for_status()
        token_data = resp.json()

        self._access_token = token_data["access_token"]
        expires_in = token_data.get("expires_in", 7200)
        self._token_expires_at = now + expires_in - TOKEN_BUFFER_SECONDS

        self.logger.info("eBay token acquired, expires in %ds", expires_in)
        return self._access_token

    # ------------------------------------------------------------------
    # Scrape implementation
    # ------------------------------------------------------------------

    async def scrape(
        self, search_queries: list[str], max_results: int = 100
    ) -> list[dict]:
        """
        Search eBay Browse API for each query, paginating as needed.
        Returns raw item summaries straight from the API.
        """
        all_items: list[dict] = []
        client = await self._get_client()

        for query in search_queries:
            self.logger.info("eBay search: q=%r max_results=%d", query, max_results)
            offset = 0
            limit = min(max_results, 50)  # API max per page is 200, use 50 for safety
            fetched_for_query = 0

            while fetched_for_query < max_results:
                token = await self._ensure_token()
                params = {
                    "q": query,
                    "limit": limit,
                    "offset": offset,
                }

                try:
                    resp = await client.get(
                        EBAY_SEARCH_URL,
                        params=params,
                        headers={
                            "Authorization": f"Bearer {token}",
                            "X-EBAY-C-MARKETPLACE-ID": "EBAY_FR",
                            "Content-Type": "application/json",
                        },
                    )

                    if resp.status_code == 429:
                        retry_after = int(resp.headers.get("Retry-After", "5"))
                        self.logger.warning(
                            "eBay rate-limited, sleeping %ds", retry_after
                        )
                        await asyncio.sleep(retry_after)
                        continue

                    resp.raise_for_status()
                    data = resp.json()

                except httpx.HTTPStatusError as exc:
                    self.logger.error(
                        "eBay API error %d for q=%r offset=%d: %s",
                        exc.response.status_code,
                        query,
                        offset,
                        exc.response.text[:500],
                    )
                    break

                items = data.get("itemSummaries", [])
                if not items:
                    self.logger.debug("No more results for q=%r at offset=%d", query, offset)
                    break

                all_items.extend(items)
                fetched_for_query += len(items)
                offset += len(items)

                total_available = data.get("total", 0)
                self.logger.debug(
                    "Fetched %d/%d items (total available: %d) for q=%r",
                    fetched_for_query,
                    max_results,
                    total_available,
                    query,
                )

                if offset >= total_available:
                    break

                # Rate limiting: small delay between pages
                await asyncio.sleep(0.5)

            self.logger.info(
                "eBay query %r: fetched %d items", query, fetched_for_query
            )

        self.logger.info("eBay total raw items: %d", len(all_items))
        return all_items

    # ------------------------------------------------------------------
    # Normalize
    # ------------------------------------------------------------------

    async def normalize(self, raw_listing: dict) -> dict:
        """Convert an eBay itemSummary to our standard schema."""
        item = raw_listing

        external_id = item.get("itemId")
        if not external_id:
            self.logger.warning("eBay item missing itemId, skipping")
            return {}

        # Price
        price_info = item.get("price", {})
        price = self._parse_price(price_info.get("value"))
        currency = price_info.get("currency", "EUR")

        if price is None:
            self.logger.warning(
                "eBay item %s has no parseable price, skipping", external_id
            )
            return {}

        # URL
        url = item.get("itemWebUrl") or item.get("itemHref")
        if not url:
            url = f"https://www.ebay.fr/itm/{external_id}"
            self.logger.debug("eBay item %s: constructed URL from ID", external_id)

        # Title
        title = item.get("title")
        if not title:
            self.logger.warning("eBay item %s has no title", external_id)
            return {}

        # Seller type detection
        seller_type = self._detect_seller_type(item.get("seller", {}))

        # Images
        images = None
        image_obj = item.get("image")
        thumbnail = item.get("thumbnailImages", [])
        additional = item.get("additionalImages", [])
        image_urls = []
        if image_obj and image_obj.get("imageUrl"):
            image_urls.append(image_obj["imageUrl"])
        for img in additional:
            if img.get("imageUrl"):
                image_urls.append(img["imageUrl"])
        if not image_urls:
            for img in thumbnail:
                if img.get("imageUrl"):
                    image_urls.append(img["imageUrl"])
        if image_urls:
            images = image_urls

        # Location
        location = None
        item_location = item.get("itemLocation", {})
        parts = [
            item_location.get("city"),
            item_location.get("stateOrProvince"),
            item_location.get("country"),
        ]
        loc_parts = [p for p in parts if p]
        if loc_parts:
            location = ", ".join(loc_parts)

        # Category
        category = None
        categories = item.get("categories", [])
        if categories:
            category = categories[0].get("categoryName")

        # Dates
        listing_date = self._parse_date(item.get("itemCreationDate"))
        end_date = self._parse_date(item.get("itemEndDate"))

        # Bid count
        bid_count = item.get("bidCount")

        # Condition / description
        condition = item.get("condition")
        short_desc = item.get("shortDescription")
        description = None
        if condition and short_desc:
            description = f"[{condition}] {short_desc}"
        elif condition:
            description = f"[{condition}]"
        elif short_desc:
            description = short_desc

        return {
            "platform": self.platform,
            "external_id": str(external_id),
            "url": url,
            "title": title,
            "description": description,
            "price": price,
            "currency": currency,
            "seller_type": seller_type,
            "category": category,
            "images": images,
            "location": location,
            "listing_date": listing_date,
            "end_date": end_date,
            "view_count": None,  # Not available in Browse API search results
            "bid_count": bid_count,
            "raw_data": raw_listing,
        }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_price(value: str | None) -> float | None:
        """Parse a price string to float. Returns None if unparseable."""
        if value is None:
            return None
        try:
            return float(value)
        except (ValueError, TypeError):
            return None

    @staticmethod
    def _parse_date(date_str: str | None) -> datetime | None:
        """Parse an ISO-8601 date string. Returns None if unparseable."""
        if not date_str:
            return None
        try:
            # eBay uses ISO format like 2024-01-15T10:30:00.000Z
            cleaned = date_str.replace("Z", "+00:00")
            return datetime.fromisoformat(cleaned)
        except (ValueError, TypeError):
            return None

    @staticmethod
    def _detect_seller_type(seller: dict) -> str | None:
        """
        Heuristic to detect if seller is professional or individual.

        Signals for professional:
        - High feedback score (>1000 typically)
        - feedbackPercentage very high + high score = likely pro
        - username patterns (shop-like names)

        We stay conservative: only mark as professional if strong signal.
        """
        if not seller:
            return None

        feedback_score = seller.get("feedbackScore")
        feedback_pct = seller.get("feedbackPercentage")

        if feedback_score is None:
            return None

        try:
            score = int(feedback_score)
        except (ValueError, TypeError):
            return None

        # Very high feedback score → almost certainly a pro seller
        if score >= 5000:
            return "professional"

        # Moderate score with very high percentage → likely pro
        if score >= 1000:
            try:
                pct = float(feedback_pct) if feedback_pct else None
            except (ValueError, TypeError):
                pct = None
            if pct and pct >= 99.0:
                return "professional"

        # Low score → individual
        if score < 100:
            return "individual"

        # Ambiguous zone (100-999) — we don't guess
        return None
