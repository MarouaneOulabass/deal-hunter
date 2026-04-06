"""AI image analysis using Anthropic Claude API (Phase 3).

Analyzes listing photos for hidden signals: limited editions, brand
authenticity, vintage markers, provenance clues, condition details, and
valuable patina. Strictly reports only what is visible -- zero hypothesis.
"""

import base64
import logging
from typing import Any

import httpx
import anthropic

from app.config import settings

logger = logging.getLogger(__name__)

MODEL = "claude-sonnet-4-20250514"

ANALYSIS_PROMPT = """\
Analyze these listing photos. Look for:
- Limited edition markers (numbered prints, special colorways, collaboration logos)
- Brand authenticity clues (logos, labels, fonts, stitching patterns)
- Vintage indicators (materials, manufacturing techniques, design elements from a specific era)
- Provenance clues (original box, certificates, stamps, receipts, gallery labels)
- Condition details the seller may have missed (hidden damage or unexpectedly good preservation)
- Valuable patina or wear patterns (aged leather, faded denim, ceramic crazing that adds value)

Context from the listing:
Title: {title}
Description: {description}

Report ONLY what you can see with confidence. Do not guess or speculate.
For each finding, provide:
- signal_name: a short identifier (e.g. "limited_edition", "vintage_indicator", "provenance_clue")
- detail: what you observed, in one or two sentences
- confidence: your confidence level as a percentage (0-100)

Respond in JSON format as a list of objects with keys: signal_name, detail, confidence.
If you see nothing noteworthy, respond with an empty list: []
"""


async def analyze_listing_images(
    images: list[str],
    title: str = "",
    description: str = "",
) -> list[dict[str, Any]]:
    """Analyze listing images via Claude vision for hidden deal signals.

    Args:
        images: List of image URLs.
        title: Listing title for context.
        description: Listing description for context.

    Returns:
        List of dicts with keys: signal_name, detail, confidence.
        Returns empty list on any failure.
    """
    if not images:
        return []

    if not settings.ANTHROPIC_API_KEY:
        logger.warning("ANTHROPIC_API_KEY not configured, skipping image analysis")
        return []

    try:
        content_blocks = await _build_image_content(images)
        if not content_blocks:
            logger.warning("No images could be loaded for analysis")
            return []

        # Add the text prompt
        prompt_text = ANALYSIS_PROMPT.format(
            title=title or "(not provided)",
            description=description or "(not provided)",
        )
        content_blocks.append({"type": "text", "text": prompt_text})

        client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
        response = await client.messages.create(
            model=MODEL,
            max_tokens=2048,
            messages=[
                {
                    "role": "user",
                    "content": content_blocks,
                }
            ],
        )

        return _parse_response(response)

    except anthropic.APIError as exc:
        logger.error("Anthropic API error during image analysis: %s", exc)
        return []
    except Exception as exc:
        logger.error("Image analysis failed: %s", exc)
        return []


async def _build_image_content(image_urls: list[str], max_images: int = 5) -> list[dict]:
    """Download images and build content blocks for the Claude API.

    Limits to max_images to control costs and token usage.
    """
    content_blocks = []
    processed = 0

    async with httpx.AsyncClient(timeout=20) as client:
        for url in image_urls:
            if processed >= max_images:
                break

            try:
                resp = await client.get(url)
                resp.raise_for_status()

                content_type = resp.headers.get("content-type", "image/jpeg")
                media_type = _normalize_media_type(content_type)

                image_data = base64.b64encode(resp.content).decode("utf-8")
                content_blocks.append({
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": media_type,
                        "data": image_data,
                    },
                })
                processed += 1

            except Exception as exc:
                logger.warning("Failed to download image %s: %s", url, exc)
                continue

    return content_blocks


def _normalize_media_type(content_type: str) -> str:
    """Normalize a Content-Type header to an accepted media type."""
    ct = content_type.lower().split(";")[0].strip()
    allowed = {"image/jpeg", "image/png", "image/gif", "image/webp"}
    if ct in allowed:
        return ct
    # Fallback for ambiguous types
    return "image/jpeg"


def _parse_response(response) -> list[dict[str, Any]]:
    """Extract the JSON signal list from the Claude response."""
    import json

    try:
        text = response.content[0].text.strip()

        # Handle markdown code blocks
        if text.startswith("```"):
            lines = text.split("\n")
            # Remove first and last lines (```json and ```)
            lines = [l for l in lines if not l.strip().startswith("```")]
            text = "\n".join(lines).strip()

        signals = json.loads(text)

        if not isinstance(signals, list):
            logger.warning("AI response is not a list, got: %s", type(signals).__name__)
            return []

        # Validate each signal
        validated = []
        for sig in signals:
            if not isinstance(sig, dict):
                continue
            if "signal_name" not in sig or "detail" not in sig:
                continue
            validated.append({
                "signal_name": sig["signal_name"],
                "detail": sig["detail"],
                "confidence": int(sig.get("confidence", 50)),
            })
        return validated

    except json.JSONDecodeError as exc:
        logger.error("Failed to parse AI response as JSON: %s", exc)
        return []
    except Exception as exc:
        logger.error("Failed to parse AI response: %s", exc)
        return []
