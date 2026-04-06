"""
Platform scrapers — one module per source.

Usage:
    from app.scrapers import get_scraper, get_all_scrapers

    scraper = get_scraper("ebay")
    result = await scraper.run(["iphone 15 pro"])
"""

from app.scrapers.base import BaseScraper, ScrapeResult
from app.scrapers.catawiki import CatawikiScraper
from app.scrapers.ebay import EbayScraper
from app.scrapers.interencheres import InterencheresScraper
from app.scrapers.leboncoin import LeBonCoinScraper
from app.scrapers.vinted import VintedScraper

SCRAPERS: dict[str, type[BaseScraper]] = {
    "ebay": EbayScraper,
    "leboncoin": LeBonCoinScraper,
    "vinted": VintedScraper,
    "interencheres": InterencheresScraper,
    "catawiki": CatawikiScraper,
}


def get_scraper(platform: str) -> BaseScraper:
    """Instantiate a scraper by platform name."""
    cls = SCRAPERS.get(platform)
    if cls is None:
        raise ValueError(f"Unknown platform: {platform!r}. Available: {list(SCRAPERS)}")
    return cls()


def get_all_scrapers() -> list[BaseScraper]:
    """Instantiate all platform scrapers."""
    return [cls() for cls in SCRAPERS.values()]


__all__ = [
    "BaseScraper",
    "ScrapeResult",
    "EbayScraper",
    "LeBonCoinScraper",
    "VintedScraper",
    "InterencheresScraper",
    "CatawikiScraper",
    "get_scraper",
    "get_all_scrapers",
    "SCRAPERS",
]
