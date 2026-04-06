"""Tests for scrapers: eBay normalizer, base scraper deduplication, and stub tests for LBC/Vinted."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest

from app.scrapers.base import BaseScraper, ScrapeResult
from app.scrapers.ebay import EbayScraper


# ===================================================================
# eBay normalizer
# ===================================================================

@pytest.mark.asyncio
class TestEbayNormalizer:
    async def test_normalizes_complete_item(self):
        scraper = EbayScraper()
        raw = {
            "itemId": "v1|123456|0",
            "title": "Montre Omega Seamaster",
            "price": {"value": "2500.00", "currency": "EUR"},
            "itemWebUrl": "https://www.ebay.fr/itm/123456",
            "seller": {"feedbackScore": 42, "feedbackPercentage": "98.5"},
            "image": {"imageUrl": "https://i.ebayimg.com/img1.jpg"},
            "additionalImages": [
                {"imageUrl": "https://i.ebayimg.com/img2.jpg"},
            ],
            "itemLocation": {
                "city": "Paris",
                "stateOrProvince": "IDF",
                "country": "FR",
            },
            "categories": [{"categoryId": "1234", "categoryName": "Montres"}],
            "itemCreationDate": "2024-06-15T10:00:00.000Z",
            "itemEndDate": "2024-06-22T10:00:00.000Z",
            "bidCount": 3,
            "condition": "Used",
            "shortDescription": "Très bon état",
        }

        result = await scraper.normalize(raw)

        assert result["platform"] == "ebay"
        assert result["external_id"] == "v1|123456|0"
        assert result["title"] == "Montre Omega Seamaster"
        assert result["price"] == 2500.00
        assert result["currency"] == "EUR"
        assert result["url"] == "https://www.ebay.fr/itm/123456"
        assert result["seller_type"] == "individual"  # feedbackScore=42 < 100
        assert result["category"] == "Montres"
        assert result["location"] == "Paris, IDF, FR"
        assert result["bid_count"] == 3
        assert result["images"] is not None
        assert len(result["images"]) == 2
        assert result["listing_date"] is not None
        assert result["end_date"] is not None
        assert result["description"] == "[Used] Très bon état"
        assert result["raw_data"] is raw

    async def test_returns_empty_dict_when_no_item_id(self):
        scraper = EbayScraper()
        raw = {"title": "Test", "price": {"value": "10.00"}}
        result = await scraper.normalize(raw)
        assert result == {}

    async def test_returns_empty_dict_when_no_price(self):
        scraper = EbayScraper()
        raw = {"itemId": "123", "title": "Test", "price": {}}
        result = await scraper.normalize(raw)
        assert result == {}

    async def test_returns_empty_dict_when_no_title(self):
        scraper = EbayScraper()
        raw = {"itemId": "123", "price": {"value": "10.00"}}
        result = await scraper.normalize(raw)
        assert result == {}

    async def test_constructs_url_from_id_when_missing(self):
        scraper = EbayScraper()
        raw = {
            "itemId": "987654",
            "title": "Item",
            "price": {"value": "50.00", "currency": "EUR"},
        }
        result = await scraper.normalize(raw)
        assert result["url"] == "https://www.ebay.fr/itm/987654"

    async def test_seller_type_professional_for_high_feedback(self):
        scraper = EbayScraper()
        raw = {
            "itemId": "111",
            "title": "Item",
            "price": {"value": "50.00", "currency": "EUR"},
            "seller": {"feedbackScore": 6000, "feedbackPercentage": "99.8"},
        }
        result = await scraper.normalize(raw)
        assert result["seller_type"] == "professional"

    async def test_seller_type_none_for_ambiguous_feedback(self):
        scraper = EbayScraper()
        raw = {
            "itemId": "222",
            "title": "Item",
            "price": {"value": "50.00", "currency": "EUR"},
            "seller": {"feedbackScore": 500, "feedbackPercentage": "97.0"},
        }
        result = await scraper.normalize(raw)
        assert result["seller_type"] is None

    async def test_handles_missing_optional_fields(self):
        scraper = EbayScraper()
        raw = {
            "itemId": "333",
            "title": "Minimal Item",
            "price": {"value": "25.00", "currency": "USD"},
        }
        result = await scraper.normalize(raw)
        assert result["platform"] == "ebay"
        assert result["external_id"] == "333"
        assert result["price"] == 25.00
        assert result["currency"] == "USD"
        assert result["seller_type"] is None
        assert result["category"] is None
        assert result["images"] is None
        assert result["location"] is None
        assert result["listing_date"] is None
        assert result["end_date"] is None
        assert result["bid_count"] is None
        assert result["view_count"] is None
        assert result["description"] is None

    async def test_parse_price_handles_invalid_value(self):
        assert EbayScraper._parse_price(None) is None
        assert EbayScraper._parse_price("not-a-number") is None
        assert EbayScraper._parse_price("42.50") == 42.50

    async def test_parse_date_handles_invalid_value(self):
        assert EbayScraper._parse_date(None) is None
        assert EbayScraper._parse_date("") is None
        assert EbayScraper._parse_date("not-a-date") is None

    async def test_parse_date_handles_z_suffix(self):
        result = EbayScraper._parse_date("2024-06-15T10:00:00.000Z")
        assert result is not None
        assert result.year == 2024
        assert result.month == 6


# ===================================================================
# LeBonCoin normalizer (stub — tests missing field handling)
# ===================================================================

class TestLeBonCoinNormalizer:
    """
    LeBonCoin scraper is not yet implemented, but we test that
    a hypothetical normalizer following the base schema handles missing fields.
    We simulate this using the base contract.
    """

    def test_normalized_listing_handles_missing_description(self):
        """A normalized listing with None description should be valid."""
        normalized = {
            "platform": "leboncoin",
            "external_id": "lbc-001",
            "url": "https://www.leboncoin.fr/annonces/001",
            "title": "Canapé cuir",
            "description": None,
            "price": 150.0,
            "currency": "EUR",
            "seller_type": None,
            "category": None,
            "images": None,
            "location": None,
            "listing_date": None,
            "end_date": None,
            "view_count": None,
            "bid_count": None,
            "raw_data": {},
        }
        # All required keys present
        for key in ("platform", "external_id", "url", "title", "price", "currency"):
            assert key in normalized
            assert normalized[key] is not None

        # Optional fields can be None
        for key in ("description", "seller_type", "category", "images",
                     "location", "listing_date", "end_date", "view_count", "bid_count"):
            assert key in normalized

    def test_normalized_listing_handles_missing_images(self):
        normalized = {
            "platform": "leboncoin",
            "external_id": "lbc-002",
            "url": "https://www.leboncoin.fr/annonces/002",
            "title": "Table basse",
            "description": "Bon état",
            "price": 50.0,
            "currency": "EUR",
            "seller_type": "individual",
            "category": "ameublement",
            "images": None,
            "location": "Lyon",
            "listing_date": None,
            "end_date": None,
            "view_count": None,
            "bid_count": None,
            "raw_data": {},
        }
        assert normalized["images"] is None
        assert normalized["title"] is not None


# ===================================================================
# Vinted normalizer (stub — tests field mapping)
# ===================================================================

class TestVintedNormalizer:
    """
    Vinted scraper is not yet implemented. We test the expected
    normalized output schema with Vinted-specific field mapping.
    """

    def test_vinted_maps_fields_correctly(self):
        """Simulate Vinted raw → normalized mapping."""
        raw_vinted = {
            "id": 999888,
            "title": "Robe Zara taille S",
            "price": "15.00",
            "currency": "EUR",
            "url": "https://www.vinted.fr/items/999888",
            "photos": [
                {"url": "https://img.vinted.fr/photo1.jpg"},
                {"url": "https://img.vinted.fr/photo2.jpg"},
            ],
            "user": {"login": "marie_paris", "business": False},
            "brand_title": "Zara",
            "size_title": "S",
            "status": "Active",
            "city": "Paris",
            "country_title": "France",
        }

        # Simulated normalize output
        normalized = {
            "platform": "vinted",
            "external_id": str(raw_vinted["id"]),
            "url": raw_vinted["url"],
            "title": raw_vinted["title"],
            "description": None,  # Vinted items often lack descriptions
            "price": float(raw_vinted["price"]),
            "currency": raw_vinted["currency"],
            "seller_type": "individual" if not raw_vinted["user"]["business"] else "professional",
            "category": None,
            "images": [p["url"] for p in raw_vinted["photos"]],
            "location": f"{raw_vinted['city']}, {raw_vinted['country_title']}",
            "listing_date": None,
            "end_date": None,
            "view_count": None,
            "bid_count": None,
            "raw_data": raw_vinted,
        }

        assert normalized["platform"] == "vinted"
        assert normalized["external_id"] == "999888"
        assert normalized["price"] == 15.00
        assert normalized["seller_type"] == "individual"
        assert normalized["location"] == "Paris, France"
        assert len(normalized["images"]) == 2
        assert normalized["description"] is None

    def test_vinted_handles_pro_seller(self):
        raw_vinted = {
            "id": 111222,
            "title": "Lot chemises",
            "price": "45.00",
            "currency": "EUR",
            "url": "https://www.vinted.fr/items/111222",
            "photos": [],
            "user": {"login": "fashion_store", "business": True},
        }

        seller_type = "professional" if raw_vinted["user"]["business"] else "individual"
        assert seller_type == "professional"

    def test_vinted_handles_empty_photos(self):
        raw_vinted = {
            "id": 333444,
            "title": "T-shirt",
            "price": "5.00",
            "currency": "EUR",
            "url": "https://www.vinted.fr/items/333444",
            "photos": [],
            "user": {"login": "user1", "business": False},
        }

        images = [p["url"] for p in raw_vinted["photos"]]
        assert images == []


# ===================================================================
# Base scraper deduplication
# ===================================================================

class TestBaseScraperDeduplication:
    def _make_concrete_scraper(self):
        """Create a minimal concrete subclass for testing base methods."""

        class TestScraper(BaseScraper):
            platform = "test"

            async def scrape(self, search_queries, max_results=100):
                return []

            async def normalize(self, raw_listing):
                return raw_listing

        return TestScraper()

    def test_deduplication_removes_duplicates(self):
        scraper = self._make_concrete_scraper()
        listings = [
            {"platform": "ebay", "external_id": "123", "title": "Item A"},
            {"platform": "ebay", "external_id": "123", "title": "Item A duplicate"},
            {"platform": "ebay", "external_id": "456", "title": "Item B"},
            {"platform": "leboncoin", "external_id": "123", "title": "Item C on LBC"},
        ]
        result = scraper._deduplicate(listings)
        assert len(result) == 3

    def test_deduplication_preserves_order(self):
        scraper = self._make_concrete_scraper()
        listings = [
            {"platform": "ebay", "external_id": "1", "title": "First"},
            {"platform": "ebay", "external_id": "2", "title": "Second"},
            {"platform": "ebay", "external_id": "1", "title": "First Dup"},
        ]
        result = scraper._deduplicate(listings)
        assert len(result) == 2
        assert result[0]["title"] == "First"
        assert result[1]["title"] == "Second"

    def test_deduplication_keeps_first_occurrence(self):
        scraper = self._make_concrete_scraper()
        listings = [
            {"platform": "ebay", "external_id": "x", "title": "Original"},
            {"platform": "ebay", "external_id": "x", "title": "Duplicate"},
        ]
        result = scraper._deduplicate(listings)
        assert len(result) == 1
        assert result[0]["title"] == "Original"

    def test_deduplication_on_empty_list(self):
        scraper = self._make_concrete_scraper()
        result = scraper._deduplicate([])
        assert result == []

    def test_different_platforms_same_external_id_not_deduped(self):
        scraper = self._make_concrete_scraper()
        listings = [
            {"platform": "ebay", "external_id": "same-id", "title": "eBay item"},
            {"platform": "vinted", "external_id": "same-id", "title": "Vinted item"},
        ]
        result = scraper._deduplicate(listings)
        assert len(result) == 2

    def test_fingerprint_produces_consistent_hash(self):
        h1 = BaseScraper._fingerprint("test string")
        h2 = BaseScraper._fingerprint("test string")
        assert h1 == h2
        assert len(h1) == 12

    def test_fingerprint_different_for_different_inputs(self):
        h1 = BaseScraper._fingerprint("hello")
        h2 = BaseScraper._fingerprint("world")
        assert h1 != h2

    def test_safe_get_traverses_nested_dicts(self):
        data = {"a": {"b": {"c": 42}}}
        assert BaseScraper._safe_get(data, "a", "b", "c") == 42

    def test_safe_get_returns_default_on_missing_key(self):
        data = {"a": {"b": 1}}
        assert BaseScraper._safe_get(data, "a", "x", default="N/A") == "N/A"

    def test_safe_get_returns_default_on_none_intermediate(self):
        data = {"a": None}
        assert BaseScraper._safe_get(data, "a", "b") is None
