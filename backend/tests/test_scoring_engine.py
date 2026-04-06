"""Tests for the scoring engine in app.scoring.engine."""

from unittest.mock import AsyncMock, patch

import pytest

from app.scoring.engine import ScoringResult, score_listing


@pytest.mark.asyncio
class TestScoreListing:
    async def test_returns_scoring_result_with_correct_structure(self, sample_listing):
        with patch(
            "app.scoring.engine.estimate_market_value",
            new_callable=AsyncMock,
            return_value=None,
        ):
            result = await score_listing(sample_listing)

        assert isinstance(result, ScoringResult)
        assert isinstance(result.score, float)
        assert isinstance(result.signals, list)
        assert isinstance(result.missing_fields, list)
        assert result.listing_id is not None
        assert 0 <= result.score <= 100

    async def test_score_is_capped_at_100(self):
        """Even with many high-weight signals, score should not exceed 100."""
        # Create a listing that triggers many signals simultaneously
        listing = {
            "id": "cap-test",
            "title": "Rollex vintage ancien rétro lot de 5 objets à vendre urgent",
            "description": (
                "Lot de montres Rollex anciennes, édition limitée collector. "
                "Boîte d'origine, certificat et facture inclus. "
                "Patine naturelle, patiné par le temps."
            ),
            "price": 50,
            "market_value": {"value": 5000, "confidence": 0.95},
            "seller_type": "individual",
            "views": 2,
            "bids": 0,
            "photo_count": 0,
            "category": "divers",
            "type": "fixed",
            "brand": "Rolex",
            "model": None,
            "condition": None,
        }
        with patch(
            "app.scoring.engine.estimate_market_value",
            new_callable=AsyncMock,
            return_value=None,
        ):
            result = await score_listing(listing)

        assert result.score <= 100.0

    async def test_listing_with_no_signals_gets_score_zero(self):
        """A listing that triggers no signal detectors should score 0."""
        listing = {
            "id": "no-signal",
            "title": "Montre Omega Seamaster Professional 300M automatique bracelet acier",
            "description": "Parfait état, portée quelques fois seulement.",
            "price": 4000,
            "market_value": 4000,  # no gap
            "seller_type": "professional",
            "views": 500,
            "bids": 15,
            "photo_count": 10,
            "category": "montres",
            "type": "fixed",
            "brand": "Omega",
            "model": "Seamaster",
            "condition": "Neuf",
        }
        with patch(
            "app.scoring.engine.estimate_market_value",
            new_callable=AsyncMock,
            return_value=None,
        ):
            result = await score_listing(listing)

        assert result.score == 0
        assert len(result.signals) == 0

    async def test_multiple_signals_aggregate_correctly(self, sample_listing):
        """Score should be the sum of weight * confidence for each signal."""
        with patch(
            "app.scoring.engine.estimate_market_value",
            new_callable=AsyncMock,
            return_value=None,
        ):
            result = await score_listing(sample_listing)

        expected_raw = sum(
            s["weight"] * s["confidence"] for s in result.signals
        )
        expected = min(100.0, round(expected_raw, 2))
        assert result.score == expected

    async def test_missing_data_fields_dont_crash(self, sample_listing_minimal):
        """Listing with many None fields should not raise exceptions."""
        with patch(
            "app.scoring.engine.estimate_market_value",
            new_callable=AsyncMock,
            return_value=None,
        ):
            result = await score_listing(sample_listing_minimal)

        assert isinstance(result, ScoringResult)
        assert result.score >= 0
        assert len(result.missing_fields) > 0

    async def test_market_value_enrichment_is_attempted(self):
        """When market_value is missing, the engine should try to estimate it."""
        listing = {
            "id": "enrich-test",
            "title": "Montre Omega",
            "description": "",
            "price": 100,
            "brand": "Omega",
            "model": "Speedmaster",
            "condition": "Bon",
            "category": "montres",
        }
        mock_mv = AsyncMock(
            return_value={"value": 3000, "confidence": 0.7, "sample_size": 10}
        )
        with patch("app.scoring.engine.estimate_market_value", mock_mv):
            result = await score_listing(listing)

        mock_mv.assert_called_once_with(
            brand="Omega",
            model="Speedmaster",
            condition="Bon",
            category="montres",
            db_session=None,
        )
        assert result.estimated_market_value is not None

    async def test_market_value_not_enriched_when_already_present(self):
        """When market_value is already set, no enrichment should happen."""
        listing = {
            "id": "no-enrich",
            "title": "Montre",
            "description": "",
            "price": 100,
            "market_value": {"value": 200, "confidence": 0.5},
            "brand": "Omega",
        }
        mock_mv = AsyncMock(return_value=None)
        with patch("app.scoring.engine.estimate_market_value", mock_mv):
            result = await score_listing(listing)

        mock_mv.assert_not_called()

    async def test_listing_id_extracted_from_id_field(self):
        listing = {"id": "my-id", "title": "Test", "price": 100}
        with patch(
            "app.scoring.engine.estimate_market_value",
            new_callable=AsyncMock,
            return_value=None,
        ):
            result = await score_listing(listing)
        assert result.listing_id == "my-id"

    async def test_listing_id_extracted_from_listing_id_field(self):
        listing = {"listing_id": "alt-id", "title": "Test", "price": 100}
        with patch(
            "app.scoring.engine.estimate_market_value",
            new_callable=AsyncMock,
            return_value=None,
        ):
            result = await score_listing(listing)
        assert result.listing_id == "alt-id"
