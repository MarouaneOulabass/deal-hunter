"""Daily digest generator for mid-score deals."""

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.config import settings
from app.database import async_session_factory
from app.models import Deal, Listing
from app.alerts.notifier import DealNotifier

logger = logging.getLogger(__name__)


async def generate_digest(
    min_score: int = 50,
    max_score: int = 69,
) -> dict:
    """Collect deals from the last 24 hours in the digest range and send summary.

    Args:
        min_score: Minimum score to include (default 50).
        max_score: Maximum score to include (default 69).

    Returns:
        Dict with keys: deal_count, channels_results.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)

    async with async_session_factory() as session:
        stmt = (
            select(Deal, Listing)
            .join(Listing, Deal.listing_id == Listing.id)
            .where(Deal.score >= min_score)
            .where(Deal.score <= max_score)
            .where(Deal.created_at >= cutoff)
            .order_by(Deal.score.desc())
        )
        result = await session.execute(stmt)
        rows = result.all()

    if not rows:
        logger.info("No deals found in digest range %d-%d for the last 24h", min_score, max_score)
        return {"deal_count": 0, "channels_results": {}}

    deals = []
    for deal, listing in rows:
        deals.append({
            "id": str(deal.id),
            "title": listing.title,
            "price": float(listing.price),
            "currency": listing.currency,
            "market_value": float(deal.estimated_market_value) if deal.estimated_market_value else None,
            "price_gap_percent": float(deal.price_gap_percent) if deal.price_gap_percent else None,
            "score": deal.score,
            "platform": listing.platform,
            "url": listing.url,
            "signals": deal.signals or [],
            "images": listing.images or [],
        })

    total = len(deals)
    top5 = deals[:5]

    notifier = DealNotifier()
    channels = notifier._get_configured_channels()
    channels_results = {}

    for channel in channels:
        try:
            if channel == "telegram":
                text = _format_telegram_digest(total, top5)
                success = await _send_telegram_digest(text)
            elif channel == "discord":
                embeds = _format_discord_digest(total, top5)
                success = await _send_discord_digest(embeds)
            elif channel == "email":
                html = _format_email_digest(total, top5)
                success = await _send_email_digest(html, total)
            else:
                success = False
            channels_results[channel] = success
        except Exception as exc:
            logger.error("Digest send failed for channel %s: %s", channel, exc)
            channels_results[channel] = False

    logger.info(
        "Daily digest sent: %d deals, channels: %s",
        total,
        channels_results,
    )
    return {"deal_count": total, "channels_results": channels_results}


# --------------------------------------------------------------------------
# Telegram digest
# --------------------------------------------------------------------------

def _format_telegram_digest(total: int, top5: list[dict]) -> str:
    lines = [
        f"\U0001f4cb Digest quotidien Deal Hunter",
        f"\U0001f4ca {total} deal(s) d\u00e9tect\u00e9(s) dans les derni\u00e8res 24h",
        "",
        "Top 5:",
    ]
    for i, d in enumerate(top5, 1):
        lines.append(
            f"{i}. [{d['score']}/100] {d['title']} \u2014 {d['price']} {d['currency']}"
        )
        if d.get("price_gap_percent") is not None:
            lines.append(f"   \u2193 {d['price_gap_percent']}% sous le march\u00e9")
        lines.append(f"   {d['url']}")
        lines.append("")
    return "\n".join(lines)


async def _send_telegram_digest(text: str) -> bool:
    import httpx

    try:
        url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
        payload = {
            "chat_id": settings.TELEGRAM_CHAT_ID,
            "text": text,
            "parse_mode": "HTML",
        }
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
        return True
    except Exception as exc:
        logger.error("Telegram digest failed: %s", exc)
        return False


# --------------------------------------------------------------------------
# Discord digest
# --------------------------------------------------------------------------

def _format_discord_digest(total: int, top5: list[dict]) -> list[dict]:
    fields = []
    for i, d in enumerate(top5, 1):
        gap_text = f" ({d['price_gap_percent']}% sous le march\u00e9)" if d.get("price_gap_percent") else ""
        fields.append({
            "name": f"#{i} \u2014 Score {d['score']}/100",
            "value": (
                f"**{d['title']}**\n"
                f"Prix: {d['price']} {d['currency']}{gap_text}\n"
                f"[Voir l'annonce]({d['url']})"
            ),
            "inline": False,
        })

    embed = {
        "title": f"Digest quotidien \u2014 {total} deal(s)",
        "color": 0x3498DB,
        "fields": fields,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    return [embed]


async def _send_discord_digest(embeds: list[dict]) -> bool:
    import httpx

    try:
        payload = {"embeds": embeds}
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(settings.DISCORD_WEBHOOK_URL, json=payload)
            resp.raise_for_status()
        return True
    except Exception as exc:
        logger.error("Discord digest failed: %s", exc)
        return False


# --------------------------------------------------------------------------
# Email digest
# --------------------------------------------------------------------------

def _format_email_digest(total: int, top5: list[dict]) -> str:
    rows_html = ""
    for i, d in enumerate(top5, 1):
        gap_text = f" ({d['price_gap_percent']}% sous le march\u00e9)" if d.get("price_gap_percent") else ""
        rows_html += f"""\
        <tr>
            <td style="padding: 8px; border-bottom: 1px solid #eee;">{i}</td>
            <td style="padding: 8px; border-bottom: 1px solid #eee;">
                <a href="{d['url']}">{d['title']}</a>
            </td>
            <td style="padding: 8px; border-bottom: 1px solid #eee;">{d['score']}/100</td>
            <td style="padding: 8px; border-bottom: 1px solid #eee;">
                {d['price']} {d['currency']}{gap_text}
            </td>
        </tr>\n"""

    return f"""\
<html>
<body style="font-family: Arial, sans-serif; max-width: 700px; margin: auto;">
    <h2>Digest quotidien Deal Hunter</h2>
    <p><strong>{total}</strong> deal(s) d\u00e9tect\u00e9(s) dans les derni\u00e8res 24h.</p>
    <h3>Top 5</h3>
    <table style="width: 100%; border-collapse: collapse;">
        <tr style="background: #f5f5f5;">
            <th style="padding: 8px; text-align: left;">#</th>
            <th style="padding: 8px; text-align: left;">Titre</th>
            <th style="padding: 8px; text-align: left;">Score</th>
            <th style="padding: 8px; text-align: left;">Prix</th>
        </tr>
        {rows_html}
    </table>
</body>
</html>"""


async def _send_email_digest(html: str, total: int) -> bool:
    import aiosmtplib
    from email.mime.text import MIMEText
    from email.mime.multipart import MIMEMultipart

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"Deal Hunter \u2014 Digest: {total} deal(s)"
        msg["From"] = settings.EMAIL_FROM or settings.EMAIL_SMTP_USER
        msg["To"] = settings.EMAIL_TO
        msg.attach(MIMEText(html, "html"))

        await aiosmtplib.send(
            msg,
            hostname=settings.EMAIL_SMTP_HOST,
            port=settings.EMAIL_SMTP_PORT,
            username=settings.EMAIL_SMTP_USER,
            password=settings.EMAIL_SMTP_PASSWORD,
            start_tls=True,
        )
        return True
    except Exception as exc:
        logger.error("Email digest failed: %s", exc)
        return False
