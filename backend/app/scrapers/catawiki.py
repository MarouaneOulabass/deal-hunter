"""
Catawiki scraper — specialized auction platform.

Uses Catawiki's search interface / internal API to fetch lots.
Handles lot states: upcoming, live, closed.
"""

import asyncio
import json
import logging
import random
import re
from datetime import datetime, timezone

import httpx
from bs4 import BeautifulSoup

from app.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)

CATAWIKI_SEARCH_URL = "https://www.catawiki.com/en/s"
CATAWIKI_API_URL = "https://www.catawiki.com/buyer/api/v1/lots"
CATAWIKI_BASE_URL = "https://www.catawiki.com"

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
]

BASE_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
}


class CatawikiScraper(BaseScraper):
    platform = "catawiki"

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
        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    async def _random_delay(self) -> None:
        delay = random.uniform(2.0, 4.5)
        self.logger.debug("Catawiki delay: %.1fs", delay)
        await asyncio.sleep(delay)

    # ------------------------------------------------------------------
    # Scrape
    # ------------------------------------------------------------------

    async def scrape(
        self, search_queries: list[str], max_results: int = 100
    ) -> list[dict]:
        all_items: list[dict] = []

        for query in search_queries:
            self.logger.info("Catawiki search: q=%r max_results=%d", query, max_results)

            # Try internal API first
            items = await self._scrape_via_api(query, max_results)
            if not items:
                self.logger.info("Catawiki API returned 0, trying HTML scrape")
                items = await self._scrape_via_html(query, max_results)

            all_items.extend(items)
            self.logger.info("Catawiki query %r: fetched %d lots", query, len(items))

            if len(search_queries) > 1:
                await self._random_delay()

        self.logger.info("Catawiki total raw items: %d", len(all_items))
        return all_items

    async def _scrape_via_api(self, query: str, max_results: int) -> list[dict]:
        """Try Catawiki's internal buyer API."""
        items: list[dict] = []
        client = await self._get_client()
        page = 1
        per_page = min(max_results, 24)

        while len(items) < max_results:
            params = {
                "q": query,
                "page": page,
                "per_page": per_page,
            }

            try:
                resp = await client.get(
                    CATAWIKI_API_URL,
                    params=params,
                    headers={
                        "User-Agent": random.choice(USER_AGENTS),
                        "Accept": "application/json",
                        "X-Requested-With": "XMLHttpRequest",
                        "Referer": f"https://www.catawiki.com/en/s?q={query}",
                    },
                )

                if resp.status_code in (401, 403):
                    self.logger.debug("Catawiki API %d — falling back to HTML", resp.status_code)
                    break

                if resp.status_code == 429:
                    self.logger.warning("Catawiki rate-limited")
                    await asyncio.sleep(10)
                    continue

                resp.raise_for_status()
                data = resp.json()

            except httpx.HTTPStatusError:
                break
            except Exception as exc:
                self.logger.error("Catawiki API error: %s", exc)
                break

            lots = data.get("lots", data.get("items", []))
            if not lots:
                break

            for lot in lots:
                lot["_source"] = "api"
            items.extend(lots)

            total = data.get("total", data.get("total_count", 0))
            if len(items) >= total or len(items) >= max_results:
                break

            page += 1
            await self._random_delay()

        return items[:max_results]

    async def _scrape_via_html(self, query: str, max_results: int) -> list[dict]:
        """Scrape Catawiki search results HTML page."""
        items: list[dict] = []
        client = await self._get_client()
        page = 1

        while len(items) < max_results:
            params = {"q": query, "page": page}

            try:
                resp = await client.get(
                    CATAWIKI_SEARCH_URL,
                    params=params,
                    headers={"User-Agent": random.choice(USER_AGENTS)},
                )
                if resp.status_code == 403:
                    self.logger.warning("Catawiki HTML 403")
                    break
                resp.raise_for_status()
            except Exception as exc:
                self.logger.error("Catawiki HTML request failed: %s", exc)
                break

            soup = BeautifulSoup(resp.text, "lxml")

            # Catawiki often embeds lot data as JSON in Next.js or Apollo state
            json_data = self._extract_embedded_json(soup)
            if json_data:
                items.extend(json_data)
            else:
                lots = self._parse_html_lots(soup)
                if not lots:
                    break
                items.extend(lots)

            # Check for next page
            next_el = soup.select_one("a[rel='next'], .pagination__next")
            if not next_el:
                break

            page += 1
            await self._random_delay()

        return items[:max_results]

    def _extract_embedded_json(self, soup: BeautifulSoup) -> list[dict]:
        """Extract lot data from embedded JSON (Next.js __NEXT_DATA__ or similar)."""
        lots = []

        # Try __NEXT_DATA__
        script = soup.find("script", id="__NEXT_DATA__")
        if script and script.string:
            try:
                data = json.loads(script.string)
                # Navigate the Next.js data structure to find lots
                page_props = data.get("props", {}).get("pageProps", {})
                search_data = (
                    page_props.get("searchResults", {})
                    or page_props.get("lots", {})
                    or page_props.get("initialData", {})
                )
                if isinstance(search_data, dict):
                    lot_list = search_data.get("lots", search_data.get("items", []))
                    for lot in lot_list:
                        lot["_source"] = "next_data"
                        lots.append(lot)
                elif isinstance(search_data, list):
                    for lot in search_data:
                        lot["_source"] = "next_data"
                        lots.append(lot)
            except json.JSONDecodeError:
                pass

        if lots:
            return lots

        # Try Apollo/GraphQL state
        for script in soup.find_all("script"):
            if script.string and "window.__APOLLO_STATE__" in script.string:
                match = re.search(
                    r"window\.__APOLLO_STATE__\s*=\s*({.+?})\s*;",
                    script.string,
                    re.DOTALL,
                )
                if match:
                    try:
                        state = json.loads(match.group(1))
                        for key, value in state.items():
                            if isinstance(value, dict) and value.get("__typename") == "Lot":
                                value["_source"] = "apollo"
                                lots.append(value)
                    except json.JSONDecodeError:
                        pass

        return lots

    def _parse_html_lots(self, soup: BeautifulSoup) -> list[dict]:
        """Parse lot cards from HTML."""
        lots: list[dict] = []

        cards = soup.select(
            "[data-testid='lot-card'], .lot-card, .c-lot-tile, .search-result__item"
        )
        if not cards:
            cards = soup.select("article, .card")

        for card in cards:
            try:
                lot = self._parse_single_card(card)
                if lot and lot.get("title"):
                    lots.append(lot)
            except Exception as exc:
                self.logger.debug("Error parsing Catawiki card: %s", exc)
                continue

        return lots

    def _parse_single_card(self, card) -> dict:
        """Extract data from a single lot card."""
        lot: dict = {"_source": "html"}

        # Lot ID
        lot_id = card.get("data-lot-id") or card.get("data-id")
        if not lot_id:
            link = card.find("a", href=True)
            if link:
                match = re.search(r"/l/(\d+)", link["href"])
                if match:
                    lot_id = match.group(1)
        lot["lot_id"] = lot_id

        # Title
        title_el = card.select_one(
            "[data-testid='lot-title'], .lot-title, h3, h4, .c-lot-tile__title"
        )
        lot["title"] = title_el.get_text(strip=True) if title_el else None

        # URL
        link = card.find("a", href=True)
        if link:
            href = link["href"]
            lot["url"] = href if href.startswith("http") else f"{CATAWIKI_BASE_URL}{href}"
        else:
            lot["url"] = None

        # Current bid
        bid_el = card.select_one(
            "[data-testid='lot-current-bid'], .current-bid, .c-lot-tile__price"
        )
        lot["current_bid_text"] = bid_el.get_text(strip=True) if bid_el else None

        # Expert estimate
        estimate_el = card.select_one(
            "[data-testid='lot-estimate'], .expert-estimate, .c-lot-tile__estimate"
        )
        lot["estimate_text"] = estimate_el.get_text(strip=True) if estimate_el else None

        # Time remaining
        time_el = card.select_one(
            "[data-testid='lot-time'], .time-remaining, .c-lot-tile__time"
        )
        lot["time_remaining_text"] = time_el.get_text(strip=True) if time_el else None
        lot["end_time_attr"] = time_el.get("datetime") if time_el else None

        # Bid count
        bids_el = card.select_one(
            "[data-testid='lot-bids'], .bid-count, .c-lot-tile__bids"
        )
        lot["bid_count_text"] = bids_el.get_text(strip=True) if bids_el else None

        # Image
        img = card.find("img")
        if img:
            lot["image_url"] = img.get("src") or img.get("data-src")
        else:
            lot["image_url"] = None

        # Category
        cat_el = card.select_one(".category, .c-lot-tile__category")
        lot["category"] = cat_el.get_text(strip=True) if cat_el else None

        # Lot state (upcoming, live, closed)
        state_el = card.select_one("[data-testid='lot-state'], .lot-state")
        lot["state"] = state_el.get_text(strip=True).lower() if state_el else None
        # Also check data attributes
        if not lot["state"]:
            lot["state"] = card.get("data-lot-state")

        return lot

    # ------------------------------------------------------------------
    # Normalize
    # ------------------------------------------------------------------

    async def normalize(self, raw_listing: dict) -> dict:
        """Convert a Catawiki lot to standard schema."""
        source = raw_listing.get("_source", "unknown")

        # Extract external_id
        external_id = str(
            raw_listing.get("lot_id")
            or raw_listing.get("id")
            or raw_listing.get("lotId")
            or ""
        )
        if not external_id:
            self.logger.warning("Catawiki lot missing ID")
            return {}

        # Title
        title = raw_listing.get("title") or raw_listing.get("name")
        if not title:
            self.logger.warning("Catawiki lot %s missing title", external_id)
            return {}

        # URL
        url = raw_listing.get("url")
        if not url:
            slug = raw_listing.get("slug", "")
            if slug:
                url = f"{CATAWIKI_BASE_URL}/en/l/{external_id}-{slug}"
            else:
                url = f"{CATAWIKI_BASE_URL}/en/l/{external_id}"

        # Price — from API or parsed from HTML
        price = self._extract_price(raw_listing)
        if price is None:
            self.logger.warning("Catawiki lot %s has no parseable price", external_id)
            return {}

        # Currency
        currency = raw_listing.get("currency", "EUR")

        # Description
        description = raw_listing.get("description")
        expert_estimate = self._extract_estimate(raw_listing)
        if expert_estimate and description:
            description = f"Estimation expert: {expert_estimate} | {description}"
        elif expert_estimate:
            description = f"Estimation expert: {expert_estimate}"

        # Category
        category = (
            raw_listing.get("category")
            or self._safe_get(raw_listing, "category", "name")
            or raw_listing.get("categoryName")
        )

        # Images
        images = self._extract_images(raw_listing)

        # End date
        end_date = self._extract_end_date(raw_listing)

        # Bid count
        bid_count = self._extract_bid_count(raw_listing)

        # Lot state — store in description if available
        state = raw_listing.get("state") or raw_listing.get("lot_state")
        if state and description:
            description = f"[{state}] {description}"
        elif state:
            description = f"[{state}]"

        return {
            "platform": self.platform,
            "external_id": external_id,
            "url": url,
            "title": title,
            "description": description,
            "price": price,
            "currency": currency,
            "seller_type": "professional",  # Catawiki lots are curated by the platform
            "category": category,
            "images": images,
            "location": None,  # Not typically shown in search results
            "listing_date": None,  # Not reliably available
            "end_date": end_date,
            "view_count": None,
            "bid_count": bid_count,
            "raw_data": raw_listing,
        }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_price(lot: dict) -> float | None:
        """Extract current bid/price from various data formats."""
        # API format: direct numeric fields
        for key in ("currentBid", "current_bid", "currentBidAmount", "price"):
            val = lot.get(key)
            if isinstance(val, (int, float)):
                return float(val)
            if isinstance(val, str):
                try:
                    return float(val)
                except (ValueError, TypeError):
                    pass
            if isinstance(val, dict):
                amount = val.get("amount") or val.get("value")
                if amount is not None:
                    try:
                        return float(amount)
                    except (ValueError, TypeError):
                        pass

        # HTML text: "€ 125" or "125 €"
        text = lot.get("current_bid_text")
        if text:
            cleaned = text.replace("€", "").replace("EUR", "").replace("\u00a0", "").replace(" ", "").strip()
            cleaned = cleaned.replace(",", ".")
            try:
                return float(cleaned)
            except (ValueError, TypeError):
                pass

        return None

    @staticmethod
    def _extract_estimate(lot: dict) -> str | None:
        """Get expert estimate as a display string."""
        # API format
        est_low = lot.get("estimateLow") or lot.get("estimate_low")
        est_high = lot.get("estimateHigh") or lot.get("estimate_high")
        if est_low and est_high:
            return f"{est_low} - {est_high} EUR"
        if est_low:
            return f"{est_low}+ EUR"

        # HTML format
        return lot.get("estimate_text")

    def _extract_images(self, lot: dict) -> list[str] | None:
        """Extract image URLs from various formats."""
        # API: photos/images array
        for key in ("photos", "images", "imageUrls"):
            photos = lot.get(key)
            if isinstance(photos, list):
                urls = []
                for photo in photos:
                    if isinstance(photo, str):
                        urls.append(photo)
                    elif isinstance(photo, dict):
                        url = photo.get("url") or photo.get("imageUrl") or photo.get("src")
                        if url:
                            urls.append(url)
                if urls:
                    return urls

        # Single image
        img = lot.get("image_url") or lot.get("imageUrl")
        if img:
            return [img]

        return None

    @staticmethod
    def _extract_end_date(lot: dict) -> datetime | None:
        """Extract lot end date from various fields."""
        for key in ("closingDate", "closing_date", "endDate", "end_date", "end_time_attr"):
            val = lot.get(key)
            if val is None:
                continue
            if isinstance(val, (int, float)):
                try:
                    return datetime.fromtimestamp(val, tz=timezone.utc)
                except (ValueError, OSError):
                    continue
            if isinstance(val, str):
                try:
                    cleaned = val.replace("Z", "+00:00")
                    return datetime.fromisoformat(cleaned)
                except (ValueError, TypeError):
                    continue
        return None

    @staticmethod
    def _extract_bid_count(lot: dict) -> int | None:
        """Extract number of bids."""
        for key in ("bidCount", "bid_count", "numberOfBids", "bidsCount"):
            val = lot.get(key)
            if val is not None:
                try:
                    return int(val)
                except (ValueError, TypeError):
                    continue

        # From HTML text like "12 bids"
        text = lot.get("bid_count_text")
        if text:
            match = re.search(r"(\d+)", text)
            if match:
                return int(match.group(1))

        return None
