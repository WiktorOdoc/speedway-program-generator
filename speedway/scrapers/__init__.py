"""Lineup sources. To support another site, add its scraper to SCRAPERS, and the
site to `sources` of the competitions it covers in data/competitions.
"""
from ..competitions import Competition
from ..errors import AppError
from .base import LineupScraper
from .ekstraliga import EkstraligaScraper
from .fim import FimScraper
from .imp import ImpScraper
from .sec import SecScraper

SCRAPERS: list[LineupScraper] = [
    EkstraligaScraper(),
    FimScraper(),
    SecScraper(),
    ImpScraper(),
]


def scrapers_for(competition: Competition) -> list[LineupScraper]:
    return [scraper for scraper in SCRAPERS if scraper.site in competition.sources]


def scraper_for(url: str, competition: Competition) -> LineupScraper:
    scrapers = scrapers_for(competition)
    for scraper in scrapers:
        if scraper.accepts(url):
            return scraper
    sites = ", ".join(scraper.site for scraper in scrapers)
    raise AppError("error_unsupported_url", sites=sites)
