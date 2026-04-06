"""Tests for the multi-channel notifier in app.alerts.notifier."""

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.alerts.notifier import DealNotifier


@pytest.fixture
def notifier():
    return DealNotifier()


@pytest.fixture
def sample_deal():
    return {
        "id": uuid.uuid4(),
        "title": "Montre Omega Seamaster 300M",
        "price": 2500,
        "currency": "EUR",
        "market_value": 4000,
        "price_gap_percent": 37.5,
        "score": 85,
        "platform": "ebay",
        "url": "https://www.ebay.fr/itm/123456",
        "signals": [
            {
                "signal_name": "price_gap",
                "detail": "Price 2500 vs market value 4000",
                "confidence": 80,
            },
            {
                "signal_name": "individual_seller",
                "detail": "Seller type: individual",
                "confidence": 90,
            },
        ],
        "images": ["https://i.ebayimg.com/images/g/abc/s-l1600.jpg"],
    }


# ===================================================================
# Telegram formatting
# ===================================================================

class TestTelegramFormatting:
    def test_format_telegram_contains_score(self, notifier, sample_deal):
        text = notifier._format_telegram(sample_deal)
        assert "85/100" in text

    def test_format_telegram_contains_title(self, notifier, sample_deal):
        text = notifier._format_telegram(sample_deal)
        assert "Omega Seamaster" in text

    def test_format_telegram_contains_price(self, notifier, sample_deal):
        text = notifier._format_telegram(sample_deal)
        assert "2500" in text
        assert "EUR" in text

    def test_format_telegram_contains_market_value_and_gap(self, notifier, sample_deal):
        text = notifier._format_telegram(sample_deal)
        assert "4000" in text
        assert "37.5%" in text

    def test_format_telegram_contains_url(self, notifier, sample_deal):
        text = notifier._format_telegram(sample_deal)
        assert "https://www.ebay.fr/itm/123456" in text

    def test_format_telegram_contains_signals(self, notifier, sample_deal):
        text = notifier._format_telegram(sample_deal)
        assert "price_gap" in text

    def test_format_telegram_handles_missing_market_value(self, notifier):
        deal = {
            "score": 60,
            "title": "Test",
            "price": 100,
            "currency": "EUR",
            "market_value": None,
            "price_gap_percent": None,
            "platform": "ebay",
            "url": "",
            "signals": [],
        }
        text = notifier._format_telegram(deal)
        assert "60/100" in text
        # Should not crash and should not contain market value line
        assert "Valeur" not in text


# ===================================================================
# Discord embed structure
# ===================================================================

class TestDiscordEmbedStructure:
    def test_embed_has_required_fields(self, notifier, sample_deal):
        embed = notifier._format_discord_embed(sample_deal)
        assert "title" in embed
        assert "url" in embed
        assert "color" in embed
        assert "fields" in embed
        assert "timestamp" in embed

    def test_embed_color_green_for_high_score(self, notifier, sample_deal):
        embed = notifier._format_discord_embed(sample_deal)
        assert embed["color"] == 0x2ECC71  # green for score > 80

    def test_embed_color_orange_for_medium_score(self, notifier):
        deal = {**{}, "score": 75, "title": "Test", "price": 100,
                "currency": "EUR", "platform": "ebay", "url": "",
                "signals": [], "images": []}
        embed = notifier._format_discord_embed(deal)
        assert embed["color"] == 0xE67E22  # orange

    def test_embed_color_grey_for_low_score(self, notifier):
        deal = {**{}, "score": 50, "title": "Test", "price": 100,
                "currency": "EUR", "platform": "ebay", "url": "",
                "signals": [], "images": []}
        embed = notifier._format_discord_embed(deal)
        assert embed["color"] == 0x95A5A6  # grey

    def test_embed_has_thumbnail_when_images_present(self, notifier, sample_deal):
        embed = notifier._format_discord_embed(sample_deal)
        assert "thumbnail" in embed
        assert embed["thumbnail"]["url"] == sample_deal["images"][0]

    def test_embed_no_thumbnail_when_no_images(self, notifier):
        deal = {"score": 50, "title": "Test", "price": 100,
                "currency": "EUR", "platform": "ebay", "url": "",
                "signals": [], "images": []}
        embed = notifier._format_discord_embed(deal)
        assert "thumbnail" not in embed

    def test_embed_fields_contain_score_price_platform(self, notifier, sample_deal):
        embed = notifier._format_discord_embed(sample_deal)
        field_names = [f["name"] for f in embed["fields"]]
        assert "Score" in field_names
        assert "Prix" in field_names
        assert "Plateforme" in field_names


# ===================================================================
# Send failure handling
# ===================================================================

@pytest.mark.asyncio
class TestSendFailures:
    async def test_send_telegram_returns_false_on_failure(self, notifier, sample_deal):
        with patch("app.alerts.notifier.settings") as mock_settings, \
             patch("httpx.AsyncClient") as mock_client_cls, \
             patch.object(notifier, "_log_alert", new_callable=AsyncMock):
            mock_settings.TELEGRAM_BOT_TOKEN = "fake-token"
            mock_settings.TELEGRAM_CHAT_ID = "fake-chat"

            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.post.side_effect = Exception("Connection error")
            mock_client_cls.return_value = mock_client

            result = await notifier.send_telegram(sample_deal)
            assert result is False

    async def test_send_discord_returns_false_on_failure(self, notifier, sample_deal):
        with patch("app.alerts.notifier.settings") as mock_settings, \
             patch("httpx.AsyncClient") as mock_client_cls, \
             patch.object(notifier, "_log_alert", new_callable=AsyncMock):
            mock_settings.DISCORD_WEBHOOK_URL = "https://discord.com/webhook/fake"

            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.post.side_effect = Exception("Webhook error")
            mock_client_cls.return_value = mock_client

            result = await notifier.send_discord(sample_deal)
            assert result is False

    async def test_send_failures_dont_raise_exceptions(self, notifier, sample_deal):
        """All send methods should catch exceptions and return False, not raise."""
        with patch("app.alerts.notifier.settings") as mock_settings, \
             patch("httpx.AsyncClient") as mock_client_cls, \
             patch.object(notifier, "_log_alert", new_callable=AsyncMock):
            mock_settings.TELEGRAM_BOT_TOKEN = "tok"
            mock_settings.TELEGRAM_CHAT_ID = "chat"
            mock_settings.DISCORD_WEBHOOK_URL = "https://discord.com/webhook/x"

            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.post.side_effect = RuntimeError("Network down")
            mock_client_cls.return_value = mock_client

            # These should NOT raise
            tg_result = await notifier.send_telegram(sample_deal)
            dc_result = await notifier.send_discord(sample_deal)

            assert tg_result is False
            assert dc_result is False


# ===================================================================
# Notify dispatch
# ===================================================================

@pytest.mark.asyncio
class TestNotifyDispatch:
    async def test_notify_dispatches_to_configured_channels_only(self, notifier, sample_deal):
        with patch.object(
            notifier, "_get_configured_channels", return_value=["telegram"]
        ), patch.object(
            notifier, "send_telegram", new_callable=AsyncMock, return_value=True
        ) as mock_tg, patch.object(
            notifier, "send_discord", new_callable=AsyncMock
        ) as mock_dc:
            results = await notifier.notify(sample_deal)

        assert results == {"telegram": True}
        mock_tg.assert_called_once_with(sample_deal)
        mock_dc.assert_not_called()

    async def test_notify_with_explicit_channels(self, notifier, sample_deal):
        with patch.object(
            notifier, "send_telegram", new_callable=AsyncMock, return_value=True
        ), patch.object(
            notifier, "send_discord", new_callable=AsyncMock, return_value=True
        ):
            results = await notifier.notify(sample_deal, channels=["telegram", "discord"])

        assert "telegram" in results
        assert "discord" in results
        assert results["telegram"] is True
        assert results["discord"] is True

    async def test_notify_unknown_channel_returns_false(self, notifier, sample_deal):
        results = await notifier.notify(sample_deal, channels=["sms"])
        assert results == {"sms": False}

    async def test_get_configured_channels_detects_telegram(self, notifier):
        with patch("app.alerts.notifier.settings") as mock_settings:
            mock_settings.TELEGRAM_BOT_TOKEN = "tok"
            mock_settings.TELEGRAM_CHAT_ID = "chat"
            mock_settings.DISCORD_WEBHOOK_URL = ""
            mock_settings.EMAIL_SMTP_USER = ""
            mock_settings.EMAIL_TO = ""

            channels = notifier._get_configured_channels()

        assert channels == ["telegram"]

    async def test_get_configured_channels_detects_all(self, notifier):
        with patch("app.alerts.notifier.settings") as mock_settings:
            mock_settings.TELEGRAM_BOT_TOKEN = "tok"
            mock_settings.TELEGRAM_CHAT_ID = "chat"
            mock_settings.DISCORD_WEBHOOK_URL = "https://discord.com/webhook/x"
            mock_settings.EMAIL_SMTP_USER = "user@test.com"
            mock_settings.EMAIL_TO = "dest@test.com"

            channels = notifier._get_configured_channels()

        assert "telegram" in channels
        assert "discord" in channels
        assert "email" in channels
