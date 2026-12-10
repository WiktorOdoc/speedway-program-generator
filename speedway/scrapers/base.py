import urllib.request
from abc import ABC, abstractmethod
from http.client import HTTPException
from urllib.parse import urlsplit

from ..competitions import Competition
from ..errors import AppError
from ..models import Match


class LineupScraper(ABC):
    """Interface for one website that publishes lineups."""

    site: str
    riders_only = False  # whether it lacks the date, stadium and so on

    @abstractmethod
    def accepts(self, url: str) -> bool:
        """Whether the link is a match page this scraper can read."""

    @abstractmethod
    def fetch(self, url: str, competition: Competition) -> Match:
        """Load the match. Raises AppError if that is not possible."""


def split_url(url: str) -> tuple[str, str]:
    """Host without "www." and path of a link. Both are empty if it is not valid."""
    url = url.strip()
    try:
        parts = urlsplit(url if "://" in url else f"https://{url}")
    except ValueError:
        return "", ""
    if parts.scheme not in ("http", "https"):
        return "", ""
    return (parts.hostname or "").removeprefix("www."), parts.path


def download(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.read()
    except (OSError, HTTPException) as error:
        raise AppError("error_network", reason=error) from error
