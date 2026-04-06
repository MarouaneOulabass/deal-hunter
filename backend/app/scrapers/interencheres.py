"""
Interenchères scraper — French auction house aggregator (interencheres.com).

Scrapes search results and individual lot pages.
No official API — uses web scraping with anti-detection measures.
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

IE_SEARCH_URL = "https://www.interencheres.com/recherche/lots"
IE_BASE_URL = "https://www.interencheres.com"

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
]

BASE_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "fr-FR,fr;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
}


class InterencheresScraper(BaseScraper):
    platform = "interencheres"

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
        delay = random.uniform(2.0, 5.0)
        self.logger.debug("Interenchères delay: %.1fs", delay)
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
            self.logger.info("Interenchères search: q=%r max_results=%d", query, max_results)
            page = 1
            fetched = 0

            while fetched < max_results:
                params = {
                    "search": query,
                    "page": page,
                }

                try:
                    resp = await client.get(
                        IE_SEARCH_URL,
                        params=params,
                        headers={"User-Agent": random.choice(USER_AGENTS)},
                    )

                    if resp.status_code == 403:
                        self.logger.warning("Interenchères 403 — bot detection")
                        break

                    resp.raise_for_status()
                except httpx.HTTPStatusError as exc:
                    self.logger.error(
                        "Interenchères error %d: %s",
                        exc.response.status_code,
                        exc.response.text[:300],
                    )
                    break
                except Exception as exc:
                    self.logger.error("Interenchères request failed: %s", exc)
                    break

                soup = BeautifulSoup(resp.text, "lxml")
                lots = self._parse_search_results(soup)

                if not lots:
                    self.logger.debug("No more lots at page %d", page)
                    break

                all_items.extend(lots)
                fetched += len(lots)

                # Check if there's a next page
                if not self._has_next_page(soup):
                    break

                page += 1
                await self._random_delay()

            self.logger.info("Interenchères query %r: fetched %d lots", query, fetched)

            if len(search_queries) > 1:
                await self._random_delay()

        self.logger.info("Interenchères total raw items: %d", len(all_items))
        return all_items

    def _parse_search_results(self, soup: BeautifulSoup) -> list[dict]:
        """Parse lot cards from search results page."""
        lots: list[dict] = []

        # Try JSON-LD structured data first
        json_ld = self._extract_json_ld(soup)
        if json_ld:
            for item in json_ld:
                lots.append({"_source": "json_ld", **item})
            if lots:
                return lots

        # Fall back to HTML parsing
        # Interenchères uses various card layouts; try common selectors
        cards = soup.select(".lot-card, .lot-item, [data-lot-id], .search-result-item")
        if not cards:
            # Try broader selector
            cards = soup.select("article, .card")

        for card in cards:
            try:
                lot = self._parse_lot_card(card)
                if lot and lot.get("title"):
                    lots.append(lot)
            except Exception as exc:
                self.logger.debug("Error parsing lot card: %s", exc)
                continue

        return lots

    def _parse_lot_card(self, card) -> dict | None:
        """Extract lot data from an HTML card element."""
        lot: dict = {"_source": "html"}

        # Lot ID
        lot_id = card.get("data-lot-id") or card.get("data-id")
        if not lot_id:
            # Try extracting from a link
            link = card.find("a", href=True)
            if link:
                href = link["href"]
                # URLs like /meubles/lot/12345 or /lot/12345
                match = re.search(r"/lot/(\d+)", href)
                if match:
                    lot_id = match.group(1)

        lot["lot_id"] = lot_id

        # Title
        title_el = card.select_one(
            ".lot-title, .lot-card__title, h3, h4, [data-qa='lot-title']"
        )
        lot["title"] = title_el.get_text(strip=True) if title_el else None

        # URL
        link = card.find("a", href=True)
        if link:
            href = link["href"]
            lot["url"] = href if href.startswith("http") else f"{IE_BASE_URL}{href}"
        else:
            lot["url"] = None

        # Current bid / price
        price_el = card.select_one(
            ".lot-price, .current-bid, .lot-card__price, [data-qa='lot-price']"
        )
        if price_el:
            lot["current_bid_text"] = price_el.get_text(strip=True)
        else:
            lot["current_bid_text"] = None

        # Estimate
        estimate_el = card.select_one(
            ".lot-estimate, .estimate, [data-qa='lot-estimate']"
        )
        if estimate_el:
            lot["estimate_text"] = estimate_el.get_text(strip=True)
        else:
            lot["estimate_text"] = None

        # Auction house
        house_el = card.select_one(
            ".auction-house, .lot-card__house, [data-qa='auction-house']"
        )
        lot["auction_house"] = house_el.get_text(strip=True) if house_el else None

        # Date/time
        date_el = card.select_one(
            ".lot-date, .auction-date, [data-qa='lot-date'], time"
        )
        if date_el:
            lot["auction_date_text"] = date_el.get_text(strip=True)
            lot["auction_datetime"] = date_el.get("datetime")
        else:
            lot["auction_date_text"] = None
            lot["auction_datetime"] = None

        # Image
        img = card.find("img")
        if img:
            lot["image_url"] = img.get("src") or img.get("data-src")
        else:
            lot["image_url"] = None

        # Category
        cat_el = card.select_one(".lot-category, .category")
        lot["category"] = cat_el.get_text(strip=True) if cat_el else None

        # Description snippet
        desc_el = card.select_one(".lot-description, .description")
        lot["description"] = desc_el.get_text(strip=True) if desc_el else None

        return lot

    @staticmethod
    def _extract_json_ld(soup: BeautifulSoup) -> list[dict] | None:
        """Extract structured data from JSON-LD scripts."""
        scripts = soup.find_all("script", type="application/ld+json")
        items = []
        for script in scripts:
            if not script.string:
                continue
            try:
                data = json.loads(script.string)
                if isinstance(data, list):
                    items.extend(data)
                elif isinstance(data, dict):
                    if data.get("@type") in ("Product", "Offer", "Event"):
                        items.append(data)
                    elif "itemListElement" in data:
                        for el in data["itemListElement"]:
                            if isinstance(el, dict) and "item" in el:
                                items.append(el["item"])
            except json.JSONDecodeError:
                continue
        return items if items else None

    @staticmethod
    def _has_next_page(soup: BeautifulSoup) -> bool:
        """Check if there's a next page link."""
        next_link = soup.select_one(
            "a.next, .pagination .next, [rel='next'], a[aria-label='Next']"
        )
        return next_link is not None

    # ------------------------------------------------------------------
    # Normalize
    # ------------------------------------------------------------------

    async def normalize(self, raw_listing: dict) -> dict:
        """Convert an Interenchères lot to standard schema."""
        source = raw_listing.get("_source", "unknown")

        # Handle JSON-LD formatted data
        if source == "json_ld":
            return self._normalize_json_ld(raw_listing)

        # HTML-parsed data
        external_id = str(raw_listing.get("lot_id", ""))
        if not external_id:
            self.logger.warning("Interenchères lot missing lot_id")
            return {}

        title = raw_listing.get("title")
        if not title:
            self.logger.warning("Interenchères lot %s missing title", external_id)
            return {}

        url = raw_listing.get("url")
        if not url:
            url = f"{IE_BASE_URL}/lot/{external_id}"

        # Price — parse from current bid text
        price = self._parse_price_text(raw_listing.get("current_bid_text"))
        if price is None:
            # Try estimate as fallback for price
            estimate_low, _ = self._parse_estimate(raw_listing.get("estimate_text"))
            price = estimate_low
        if price is None:
            self.logger.warning("Interenchères lot %s has no parseable price", external_id)
            return {}

        # Description — combine available info
        desc_parts = []
        if raw_listing.get("description"):
            desc_parts.append(raw_listing["description"])
        if raw_listing.get("auction_house"):
            desc_parts.append(f"Maison de vente: {raw_listing['auction_house']}")
        if raw_listing.get("estimate_text"):
            desc_parts.append(f"Estimation: {raw_listing['estimate_text']}")
        description = " | ".join(desc_parts) if desc_parts else None

        # Category
        category = raw_listing.get("category")

        # Images
        images = None
        if raw_listing.get("image_url"):
            images = [raw_listing["image_url"]]

        # Location — auction house location if available
        location = None

        # End date — from auction datetime
        end_date = self._parse_auction_date(
            raw_listing.get("auction_datetime") or raw_listing.get("auction_date_text")
        )

        # Bid count — heuristic: if current bid exists and is above estimate low,
        # there have been bids. We can't know the exact count from search results.
        bid_count = None

        return {
            "platform": self.platform,
            "external_id": external_id,
            "url": url,
            "title": title,
            "description": description,
            "price": price,
            "currency": "EUR",
            "seller_type": "professional",  # Auction houses are always professional
            "category": category,
            "images": images,
            "location": location,
            "listing_date": None,  # Not reliably available from search results
            "end_date": end_date,
            "view_count": None,
            "bid_count": bid_count,
            "raw_data": raw_listing,
        }

    def _normalize_json_ld(self, data: dict) -> dict:
        """Normalize a JSON-LD structured data item."""
        external_id = str(data.get("@id") or data.get("sku") or data.get("productID") or "")
        if not external_id:
            # Generate from URL
            url = data.get("url", "")
            match = re.search(r"/lot/(\d+)", url)
            external_id = match.group(1) if match else ""

        if not external_id:
            self.logger.warning("Interenchères JSON-LD item missing ID")
            return {}

        title = data.get("name")
        if not title:
            return {}

        url = data.get("url", "")
        if url and not url.startswith("http"):
            url = f"{IE_BASE_URL}{url}"
        if not url:
            url = f"{IE_BASE_URL}/lot/{external_id}"

        # Price from offers
        price = None
        offers = data.get("offers", {})
        if isinstance(offers, dict):
            price_val = offers.get("price")
            if price_val is not None:
                try:
                    price = float(price_val)
                except (ValueError, TypeError):
                    pass

        if price is None:
            self.logger.warning("Interenchères JSON-LD lot %s has no price", external_id)
            return {}

        currency = "EUR"
        if isinstance(offers, dict):
            currency = offers.get("priceCurrency", "EUR")

        description = data.get("description")
        category = data.get("category")

        images = None
        img = data.get("image")
        if isinstance(img, str):
            images = [img]
        elif isinstance(img, list):
            images = img

        return {
            "platform": self.platform,
            "external_id": external_id,
            "url": url,
            "title": title,
            "description": description,
            "price": price,
            "currency": currency,
            "seller_type": "professional",
            "category": category,
            "images": images,
            "location": None,
            "listing_date": None,
            "end_date": None,
            "view_count": None,
            "bid_count": None,
            "raw_data": data,
        }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_price_text(text: str | None) -> float | None:
        """Parse a price string like '1 250 €' or '1,250 EUR'."""
        if not text:
            return None
        # Remove currency symbols and whitespace variants
        cleaned = text.replace("€", "").replace("EUR", "").replace("\u00a0", "").strip()
        # Handle both comma and dot decimals
        # French format: 1 250,50
        cleaned = cleaned.replace(" ", "")
        if "," in cleaned and "." in cleaned:
            # 1,250.50 → remove comma
            cleaned = cleaned.replace(",", "")
        elif "," in cleaned:
            # 1250,50 → replace comma with dot
            cleaned = cleaned.replace(",", ".")
        try:
            return float(cleaned)
        except (ValueError, TypeError):
            return None

    @staticmethod
    def _parse_estimate(text: str | None) -> tuple[float | None, float | None]:
        """Parse an estimate string like '200 - 300 €' into (low, high)."""
        if not text:
            return None, None
        # Try to find two numbers
        numbers = re.findall(r"[\d\s]+(?:[.,]\d+)?", text)
        values = []
        for num_str in numbers:
            cleaned = num_str.replace(" ", "").replace("\u00a0", "")
            if "," in cleaned:
                cleaned = cleaned.replace(",", ".")
            try:
                values.append(float(cleaned))
            except (ValueError, TypeError):
                continue
        if len(values) >= 2:
            return values[0], values[1]
        elif len(values) == 1:
            return values[0], None
        return None, None

    @staticmethod
    def _parse_auction_date(date_str: str | None) -> datetime | None:
        """Parse auction date from various formats."""
        if not date_str:
            return None

        # ISO format
        try:
            cleaned = date_str.replace("Z", "+00:00")
            return datetime.fromisoformat(cleaned)
        except (ValueError, TypeError):
            pass

        # French date formats: "15 janvier 2024 14:00", "15/01/2024 14h00"
        french_months = {
            "janvier": 1, "février": 2, "mars": 3, "avril": 4,
            "mai": 5, "juin": 6, "juillet": 7, "août": 8,
            "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12,
        }

        for month_name, month_num in french_months.items():
            if month_name in date_str.lower():
                match = re.search(
                    rf"(\d{{1,2}})\s+{month_name}\s+(\d{{4}})\s*(\d{{1,2}})[h:](\d{{2}})",
                    date_str.lower(),
                )
                if match:
                    try:
                        return datetime(
                            year=int(match.group(2)),
                            month=month_num,
                            day=int(match.group(1)),
                            hour=int(match.group(3)),
                            minute=int(match.group(4)),
                            tzinfo=timezone.utc,
                        )
                    except ValueError:
                        pass

        # DD/MM/YYYY HH:MM or HHhMM
        match = re.search(
            r"(\d{2})/(\d{2})/(\d{4})\s*(\d{1,2})[h:](\d{2})", date_str
        )
        if match:
            try:
                return datetime(
                    year=int(match.group(3)),
                    month=int(match.group(2)),
                    day=int(match.group(1)),
                    hour=int(match.group(4)),
                    minute=int(match.group(5)),
                    tzinfo=timezone.utc,
                )
            except ValueError:
                pass

        return None
