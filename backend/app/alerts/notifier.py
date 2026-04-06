"""Multi-channel deal alert system."""

import logging
from datetime import datetime, timezone

import httpx
import aiosmtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from app.config import settings
from app.database import async_session_factory
from app.models import AlertChannel, AlertLog, AlertStatus

logger = logging.getLogger(__name__)


class DealNotifier:
    """Send deal alerts across Telegram, Discord, and email channels."""

    DEFAULT_CHANNELS = ["telegram", "discord", "email"]

    async def notify(self, deal: dict, channels: list[str] | None = None) -> dict[str, bool]:
        """Send deal alert to all configured channels.

        Args:
            deal: Dict with keys: id, title, price, currency, market_value,
                  price_gap_percent, score, platform, url, signals, images.
            channels: List of channel names. Defaults to all configured channels.

        Returns:
            Dict mapping channel name to success boolean.
        """
        if channels is None:
            channels = self._get_configured_channels()

        results = {}
        for channel in channels:
            handler = getattr(self, f"send_{channel}", None)
            if handler is None:
                logger.warning("Unknown alert channel: %s", channel)
                results[channel] = False
                continue
            success = await handler(deal)
            results[channel] = success

        return results

    def _get_configured_channels(self) -> list[str]:
        """Return list of channels that have credentials configured."""
        channels = []
        if settings.TELEGRAM_BOT_TOKEN and settings.TELEGRAM_CHAT_ID:
            channels.append("telegram")
        if settings.DISCORD_WEBHOOK_URL:
            channels.append("discord")
        if settings.EMAIL_SMTP_USER and settings.EMAIL_TO:
            channels.append("email")
        return channels

    # ------------------------------------------------------------------
    # Telegram
    # ------------------------------------------------------------------

    async def send_telegram(self, deal: dict) -> bool:
        """Send Telegram message with deal details."""
        try:
            text = self._format_telegram(deal)
            url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
            payload = {
                "chat_id": settings.TELEGRAM_CHAT_ID,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": False,
            }
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.post(url, json=payload)
                resp.raise_for_status()

            logger.info("Telegram alert sent for deal %s", deal.get("id"))
            await self._log_alert(deal, AlertChannel.telegram, AlertStatus.sent)
            return True

        except Exception as exc:
            logger.error("Telegram alert failed for deal %s: %s", deal.get("id"), exc)
            await self._log_alert(deal, AlertChannel.telegram, AlertStatus.failed, str(exc))
            return False

    def _format_telegram(self, deal: dict) -> str:
        score = deal.get("score", 0)
        title = deal.get("title", "Sans titre")
        price = deal.get("price", "?")
        currency = deal.get("currency", "EUR")
        market_value = deal.get("market_value")
        gap = deal.get("price_gap_percent")
        platform = deal.get("platform", "?")
        url = deal.get("url", "")
        signals = deal.get("signals", [])

        lines = [
            f"\U0001f525 Deal Score: {score}/100",
            f"\U0001f4e6 {title}",
            f"\U0001f4b0 Prix: {price} {currency}",
        ]
        if market_value is not None and gap is not None:
            lines.append(
                f"\U0001f4ca Valeur estim\u00e9e: {market_value} ({gap}% en dessous)"
            )
        lines.append(f"\U0001f3f7\ufe0f Plateforme: {platform}")
        lines.append("")

        if signals:
            lines.append("Signaux d\u00e9tect\u00e9s:")
            for sig in signals:
                name = sig.get("signal_name", "?")
                detail = sig.get("detail", "")
                confidence = sig.get("confidence", "?")
                lines.append(f"\u2022 {name}: {detail} (confiance: {confidence}%)")
            lines.append("")

        if url:
            lines.append(f"\U0001f517 {url}")

        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Discord
    # ------------------------------------------------------------------

    async def send_discord(self, deal: dict) -> bool:
        """Send Discord webhook with rich embed."""
        try:
            embed = self._format_discord_embed(deal)
            payload = {"embeds": [embed]}

            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.post(settings.DISCORD_WEBHOOK_URL, json=payload)
                resp.raise_for_status()

            logger.info("Discord alert sent for deal %s", deal.get("id"))
            await self._log_alert(deal, AlertChannel.discord, AlertStatus.sent)
            return True

        except Exception as exc:
            logger.error("Discord alert failed for deal %s: %s", deal.get("id"), exc)
            await self._log_alert(deal, AlertChannel.discord, AlertStatus.failed, str(exc))
            return False

    def _format_discord_embed(self, deal: dict) -> dict:
        score = deal.get("score", 0)
        title = deal.get("title", "Sans titre")
        price = deal.get("price", "?")
        currency = deal.get("currency", "EUR")
        market_value = deal.get("market_value")
        gap = deal.get("price_gap_percent")
        platform = deal.get("platform", "?")
        url = deal.get("url", "")
        signals = deal.get("signals", [])
        images = deal.get("images") or []

        # Color: green if score > 80, orange if > 70, grey otherwise
        if score > 80:
            color = 0x2ECC71  # green
        elif score > 70:
            color = 0xE67E22  # orange
        else:
            color = 0x95A5A6  # grey

        fields = [
            {"name": "Score", "value": f"{score}/100", "inline": True},
            {"name": "Prix", "value": f"{price} {currency}", "inline": True},
            {"name": "Plateforme", "value": platform, "inline": True},
        ]

        if market_value is not None and gap is not None:
            fields.append(
                {
                    "name": "Valeur march\u00e9",
                    "value": f"{market_value} {currency} ({gap}% en dessous)",
                    "inline": False,
                }
            )

        for sig in signals:
            name = sig.get("signal_name", "Signal")
            detail = sig.get("detail", "")
            confidence = sig.get("confidence", "?")
            fields.append(
                {
                    "name": name,
                    "value": f"{detail} (confiance: {confidence}%)",
                    "inline": False,
                }
            )

        embed = {
            "title": title,
            "url": url,
            "color": color,
            "fields": fields,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        if images:
            first_img = images[0] if isinstance(images[0], str) else images[0].get("url", "")
            if first_img:
                embed["thumbnail"] = {"url": first_img}

        return embed

    # ------------------------------------------------------------------
    # Email
    # ------------------------------------------------------------------

    async def send_email(self, deal: dict) -> bool:
        """Send HTML email alert."""
        try:
            msg = self._format_email(deal)
            await aiosmtplib.send(
                msg,
                hostname=settings.EMAIL_SMTP_HOST,
                port=settings.EMAIL_SMTP_PORT,
                username=settings.EMAIL_SMTP_USER,
                password=settings.EMAIL_SMTP_PASSWORD,
                start_tls=True,
            )

            logger.info("Email alert sent for deal %s", deal.get("id"))
            await self._log_alert(deal, AlertChannel.email, AlertStatus.sent)
            return True

        except Exception as exc:
            logger.error("Email alert failed for deal %s: %s", deal.get("id"), exc)
            await self._log_alert(deal, AlertChannel.email, AlertStatus.failed, str(exc))
            return False

    def _format_email(self, deal: dict) -> MIMEMultipart:
        score = deal.get("score", 0)
        title = deal.get("title", "Sans titre")
        price = deal.get("price", "?")
        currency = deal.get("currency", "EUR")
        market_value = deal.get("market_value")
        gap = deal.get("price_gap_percent")
        platform = deal.get("platform", "?")
        url = deal.get("url", "")
        signals = deal.get("signals", [])

        subject = f"Deal Hunter: {title} (Score {score}/100)"

        signals_html = ""
        for sig in signals:
            name = sig.get("signal_name", "?")
            detail = sig.get("detail", "")
            confidence = sig.get("confidence", "?")
            signals_html += (
                f"<li><strong>{name}</strong>: {detail} "
                f"(confiance: {confidence}%)</li>\n"
            )

        market_html = ""
        if market_value is not None and gap is not None:
            market_html = (
                f"<p><strong>Valeur march\u00e9 estim\u00e9e:</strong> "
                f"{market_value} {currency} ({gap}% en dessous)</p>"
            )

        html = f"""\
<html>
<body style="font-family: Arial, sans-serif; max-width: 600px; margin: auto;">
    <h2 style="color: #e74c3c;">Deal Score: {score}/100</h2>
    <h3>{title}</h3>
    <p><strong>Prix:</strong> {price} {currency}</p>
    {market_html}
    <p><strong>Plateforme:</strong> {platform}</p>

    <h4>Signaux d\u00e9tect\u00e9s</h4>
    <ul>
        {signals_html if signals_html else "<li>Aucun signal suppl\u00e9mentaire</li>"}
    </ul>

    <p><a href="{url}" style="color: #3498db; font-weight: bold;">Voir l'annonce</a></p>
</body>
</html>"""

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = settings.EMAIL_FROM or settings.EMAIL_SMTP_USER
        msg["To"] = settings.EMAIL_TO
        msg.attach(MIMEText(html, "html"))
        return msg

    # ------------------------------------------------------------------
    # Alert logging
    # ------------------------------------------------------------------

    async def _log_alert(
        self,
        deal: dict,
        channel: AlertChannel,
        status: AlertStatus,
        error_message: str | None = None,
    ) -> None:
        """Persist alert result to the database."""
        deal_id = deal.get("id")
        if deal_id is None:
            logger.warning("Cannot log alert: deal has no id")
            return

        try:
            async with async_session_factory() as session:
                log_entry = AlertLog(
                    deal_id=deal_id,
                    channel=channel,
                    status=status,
                    error_message=error_message,
                )
                session.add(log_entry)
                await session.commit()
        except Exception as exc:
            logger.error("Failed to log alert to database: %s", exc)
