"""Tests for the FastAPI API routes."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


def _mock_session():
    """Create a mock async session for dependency injection."""
    session = AsyncMock()
    return session


def _make_mock_listing(**overrides):
    """Create a mock Listing ORM object."""
    listing = MagicMock()
    listing.id = overrides.get("id", uuid.uuid4())
    listing.platform = overrides.get("platform", "ebay")
    listing.external_id = overrides.get("external_id", "v1|123|0")
    listing.title = overrides.get("title", "Test Listing")
    listing.description = overrides.get("description", "A test item")
    listing.price = overrides.get("price", 100.0)
    listing.currency = overrides.get("currency", "EUR")
    listing.seller_type = overrides.get("seller_type", "individual")
    listing.category = overrides.get("category", "test")
    listing.images = overrides.get("images", [])
    listing.location = overrides.get("location", "Paris")
    listing.url = overrides.get("url", "https://ebay.fr/itm/123")
    listing.listing_date = overrides.get("listing_date", datetime.now(timezone.utc))
    listing.end_date = overrides.get("end_date", None)
    listing.view_count = overrides.get("view_count", 10)
    listing.bid_count = overrides.get("bid_count", 0)
    listing.created_at = overrides.get("created_at", datetime.now(timezone.utc))
    listing.updated_at = overrides.get("updated_at", datetime.now(timezone.utc))
    return listing


def _make_mock_deal(**overrides):
    """Create a mock Deal ORM object with associated listing."""
    deal = MagicMock()
    deal.id = overrides.get("id", uuid.uuid4())
    deal.score = overrides.get("score", 85)
    deal.estimated_market_value = overrides.get("estimated_market_value", 500.0)
    deal.price_gap_percent = overrides.get("price_gap_percent", 40.0)
    deal.signals = overrides.get("signals", [{"name": "price_gap", "weight": 30}])
    deal.alerted = overrides.get("alerted", False)
    deal.alerted_at = overrides.get("alerted_at", None)
    deal.created_at = overrides.get("created_at", datetime.now(timezone.utc))
    deal.listing = overrides.get("listing", _make_mock_listing())
    return deal


def _make_mock_scrape_run(**overrides):
    """Create a mock ScrapeRun ORM object."""
    run = MagicMock()
    run.id = overrides.get("id", uuid.uuid4())
    run.platform = overrides.get("platform", "ebay")
    run.status = overrides.get("status", "completed")
    run.started_at = overrides.get("started_at", datetime.now(timezone.utc))
    run.finished_at = overrides.get("finished_at", datetime.now(timezone.utc))
    run.listings_found = overrides.get("listings_found", 10)
    run.deals_found = overrides.get("deals_found", 3)
    return run


@pytest.mark.asyncio
class TestHealthEndpoint:
    async def test_health_returns_200(self):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"


@pytest.mark.asyncio
class TestDealsEndpoints:
    async def test_list_deals_returns_list(self):
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.unique.return_value.scalars.return_value.all.return_value = [
            _make_mock_deal()
        ]
        mock_session.execute.return_value = mock_result

        async def override_session():
            yield mock_session

        app.dependency_overrides = {}
        from app.database import get_session

        app.dependency_overrides[get_session] = override_session

        try:
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.get("/api/deals")
            assert resp.status_code == 200
            data = resp.json()
            assert isinstance(data, list)
            assert len(data) == 1
            assert "score" in data[0]
            assert "listing" in data[0]
        finally:
            app.dependency_overrides = {}

    async def test_list_deals_with_min_score_filter(self):
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.unique.return_value.scalars.return_value.all.return_value = []
        mock_session.execute.return_value = mock_result

        async def override_session():
            yield mock_session

        from app.database import get_session

        app.dependency_overrides[get_session] = override_session

        try:
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.get("/api/deals?min_score=80")
            assert resp.status_code == 200
            data = resp.json()
            assert isinstance(data, list)
        finally:
            app.dependency_overrides = {}

    async def test_get_deal_returns_404_for_unknown_id(self):
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.unique.return_value.scalar_one_or_none.return_value = None
        mock_session.execute.return_value = mock_result

        async def override_session():
            yield mock_session

        from app.database import get_session

        app.dependency_overrides[get_session] = override_session

        try:
            unknown_id = str(uuid.uuid4())
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.get(f"/api/deals/{unknown_id}")
            assert resp.status_code == 404
            data = resp.json()
            assert data["detail"] == "Deal not found"
        finally:
            app.dependency_overrides = {}


@pytest.mark.asyncio
class TestStatsEndpoint:
    async def test_stats_returns_correct_structure(self):
        mock_session = AsyncMock()

        # Mock the multiple scalar calls in order
        mock_session.scalar = AsyncMock(side_effect=[
            42,    # total_deals
            0.0,   # avg_score (will be second scalar call)
            100,   # total_listings
            5,     # alerts_sent
        ])

        # Mock the platform query
        platform_result = MagicMock()
        platform_result.all.return_value = [("ebay", 30), ("leboncoin", 12)]

        # Mock recent runs query
        runs_result = MagicMock()
        runs_result.scalars.return_value.all.return_value = [_make_mock_scrape_run()]

        mock_session.execute = AsyncMock(
            side_effect=[platform_result, runs_result]
        )

        async def override_session():
            yield mock_session

        from app.database import get_session

        app.dependency_overrides[get_session] = override_session

        try:
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.get("/api/stats")
            assert resp.status_code == 200
            data = resp.json()
            assert "total_deals" in data
            assert "total_listings" in data
            assert "average_score" in data
            assert "alerts_sent" in data
            assert "deals_by_platform" in data
            assert "recent_scrape_runs" in data
        finally:
            app.dependency_overrides = {}


@pytest.mark.asyncio
class TestScrapeEndpoint:
    async def test_trigger_scrape_ebay_returns_200(self):
        mock_session = AsyncMock()
        mock_scrape_run = _make_mock_scrape_run(status="running")
        mock_session.refresh = AsyncMock(return_value=None)

        async def override_session():
            yield mock_session

        from app.database import get_session

        app.dependency_overrides[get_session] = override_session

        try:
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.post("/api/scrape/ebay")
            assert resp.status_code == 200
            data = resp.json()
            assert data["platform"] == "ebay"
            assert data["status"] == "running"
        finally:
            app.dependency_overrides = {}
