"""Shared pytest fixtures for Deal Hunter test suite."""

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest


@pytest.fixture
def sample_listing() -> dict:
    """A realistic listing with all fields filled."""
    return {
        "id": str(uuid.uuid4()),
        "platform": "ebay",
        "external_id": "v1|123456789|0",
        "url": "https://www.ebay.fr/itm/123456789",
        "title": "Montre Omega Seamaster 300M automatique bracelet acier 2023",
        "description": (
            "Montre Omega Seamaster 300M en excellent état. "
            "Mouvement automatique, bracelet acier d'origine. "
            "Boîte d'origine et certificat inclus."
        ),
        "price": 2500.00,
        "currency": "EUR",
        "market_value": {"value": 4000.0, "confidence": 0.8, "sample_size": 15},
        "seller_type": "individual",
        "category": "montres",
        "images": [
            "https://i.ebayimg.com/images/g/abc/s-l1600.jpg",
            "https://i.ebayimg.com/images/g/def/s-l1600.jpg",
            "https://i.ebayimg.com/images/g/ghi/s-l1600.jpg",
        ],
        "photos": [
            "https://i.ebayimg.com/images/g/abc/s-l1600.jpg",
            "https://i.ebayimg.com/images/g/def/s-l1600.jpg",
            "https://i.ebayimg.com/images/g/ghi/s-l1600.jpg",
        ],
        "photo_count": 3,
        "location": "Paris, France",
        "listing_date": datetime.now(timezone.utc).isoformat(),
        "end_date": None,
        "view_count": 25,
        "views": 25,
        "bids": 0,
        "bid_count": 0,
        "type": "auction",
        "end_time": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
        "brand": "Omega",
        "model": "Seamaster 300M",
        "condition": "Très bon état",
    }


@pytest.fixture
def sample_listing_misspelled() -> dict:
    """Listing with a misspelled brand name in the title."""
    return {
        "id": str(uuid.uuid4()),
        "platform": "leboncoin",
        "external_id": "lbc-9876",
        "url": "https://www.leboncoin.fr/annonces/9876",
        "title": "Rollex Submariner homme pas cher",
        "description": "Belle montre Rollex en bon état, bracelet cuir.",
        "price": 150.00,
        "currency": "EUR",
        "market_value": None,
        "seller_type": "individual",
        "category": "bijoux",
        "images": ["https://img.leboncoin.fr/ad-image/1.jpg"],
        "photo_count": 1,
        "photos": ["https://img.leboncoin.fr/ad-image/1.jpg"],
        "location": "Lyon, France",
        "views": 12,
        "bids": None,
        "type": "fixed",
        "end_time": None,
        "brand": None,
        "model": None,
        "condition": "Bon état",
    }


@pytest.fixture
def sample_listing_vague() -> dict:
    """Listing with a very short, generic title."""
    return {
        "id": str(uuid.uuid4()),
        "platform": "vinted",
        "external_id": "vinted-5555",
        "url": "https://www.vinted.fr/items/5555",
        "title": "Lot divers",
        "description": "Vends lot de vêtements divers, tailles variées.",
        "price": 20.00,
        "currency": "EUR",
        "market_value": None,
        "seller_type": "individual",
        "category": "vêtements",
        "images": [],
        "photo_count": 0,
        "photos": [],
        "location": "Marseille",
        "views": 5,
        "bids": None,
        "type": "fixed",
        "end_time": None,
        "brand": None,
        "model": None,
        "condition": None,
    }


@pytest.fixture
def sample_listing_lot() -> dict:
    """Listing with lot/bundle keywords."""
    return {
        "id": str(uuid.uuid4()),
        "platform": "ebay",
        "external_id": "v1|444333|0",
        "url": "https://www.ebay.fr/itm/444333",
        "title": "Lot de 5 sacs à main cuir vintage",
        "description": (
            "Lot de 5 sacs à main en cuir véritable, "
            "différentes marques et couleurs. Patine naturelle."
        ),
        "price": 80.00,
        "currency": "EUR",
        "market_value": None,
        "seller_type": "individual",
        "category": "maroquinerie",
        "images": [
            "https://i.ebayimg.com/images/g/lot1.jpg",
            "https://i.ebayimg.com/images/g/lot2.jpg",
        ],
        "photo_count": 2,
        "photos": [
            "https://i.ebayimg.com/images/g/lot1.jpg",
            "https://i.ebayimg.com/images/g/lot2.jpg",
        ],
        "location": "Bordeaux",
        "views": 30,
        "bids": 1,
        "type": "auction",
        "end_time": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
        "brand": None,
        "model": None,
        "condition": "Bon état",
    }


@pytest.fixture
def sample_listing_vintage() -> dict:
    """Listing with vintage keywords."""
    return {
        "id": str(uuid.uuid4()),
        "platform": "interencheres",
        "external_id": "ie-7777",
        "url": "https://www.interencheres.com/lots/7777",
        "title": "Fauteuil ancien années 50 design rétro",
        "description": (
            "Fauteuil vintage des années 50 en très bon état. "
            "Style rétro, tissu d'origine."
        ),
        "price": 45.00,
        "currency": "EUR",
        "market_value": None,
        "seller_type": "individual",
        "category": "mobilier",
        "images": [
            "https://img.interencheres.com/7777-1.jpg",
            "https://img.interencheres.com/7777-2.jpg",
            "https://img.interencheres.com/7777-3.jpg",
        ],
        "photo_count": 3,
        "photos": [
            "https://img.interencheres.com/7777-1.jpg",
            "https://img.interencheres.com/7777-2.jpg",
            "https://img.interencheres.com/7777-3.jpg",
        ],
        "location": "Toulouse",
        "views": 8,
        "bids": 0,
        "type": "auction",
        "end_time": (datetime.now(timezone.utc) + timedelta(hours=5)).isoformat(),
        "brand": None,
        "model": None,
        "condition": "Bon état",
    }


@pytest.fixture
def sample_listing_minimal() -> dict:
    """Listing with many None fields -- tests the zero-hypothesis principle."""
    return {
        "id": str(uuid.uuid4()),
        "platform": "ebay",
        "external_id": "v1|000001|0",
        "url": "https://www.ebay.fr/itm/000001",
        "title": "Objet en vente",
        "description": None,
        "price": 10.00,
        "currency": "EUR",
        "market_value": None,
        "seller_type": None,
        "category": None,
        "images": None,
        "photo_count": None,
        "photos": None,
        "location": None,
        "views": None,
        "bids": None,
        "type": None,
        "end_time": None,
        "brand": None,
        "model": None,
        "condition": None,
    }


@pytest.fixture
def mock_settings():
    """Mocked application settings for testing."""
    mock = MagicMock()
    mock.DATABASE_URL = "sqlite+aiosqlite:///test.db"
    mock.REDIS_URL = "redis://localhost:6379/1"
    mock.EBAY_APP_ID = "test-app-id"
    mock.EBAY_CERT_ID = "test-cert-id"
    mock.EBAY_DEV_ID = "test-dev-id"
    mock.ANTHROPIC_API_KEY = "test-api-key"
    mock.TELEGRAM_BOT_TOKEN = "123456:ABC-DEF"
    mock.TELEGRAM_CHAT_ID = "-100123456"
    mock.DISCORD_WEBHOOK_URL = "https://discord.com/api/webhooks/test/token"
    mock.EMAIL_SMTP_HOST = "smtp.test.com"
    mock.EMAIL_SMTP_PORT = 587
    mock.EMAIL_SMTP_USER = "test@test.com"
    mock.EMAIL_SMTP_PASSWORD = "password"
    mock.EMAIL_FROM = "noreply@dealhunter.test"
    mock.EMAIL_TO = "user@test.com"
    mock.SCRAPE_INTERVAL_SECONDS = 60
    mock.ALERT_SCORE_THRESHOLD = 70
    mock.DIGEST_SCORE_THRESHOLD = 50
    return mock
