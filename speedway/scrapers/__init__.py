"""Lineup sources. To support another site, add its scraper to SCRAPERS."""
from ..errors import AppError
from .base import LineupScraper
from .ekstraliga import EkstraligaScraper

SCRAPERS: list[LineupScraper] = [EkstraligaScraper()]


def supported_sites() -> str:
    return ", ".join(scraper.site for scraper in SCRAPERS)


def scraper_for(url: str) -> LineupScraper:
    for scraper in SCRAPERS:
        if scraper.accepts(url):
            return scraper
    raise AppError("error_unsupported_url", sites=supported_sites())
