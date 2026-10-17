"""Resolve a selected Personio job embedded in a company careers page."""

import re
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

_EMBED = re.compile(
    r"https?://(?P<host>[a-z0-9-]+\.jobs\.personio\.de)(?:/|[\"'])",
    re.IGNORECASE,
)


async def resolve_embedded_personio_job(
    *, raw_html: str, job_title: str | None, timeout_seconds: float
) -> str | None:
    """Fetch the matching public Personio vacancy from a trusted iframe board."""
    if not job_title:
        return None
    embed = _EMBED.search(raw_html)
    if not embed:
        return None

    board_url = f"https://{embed.group('host')}/"
    try:
        async with httpx.AsyncClient(timeout=timeout_seconds) as client:
            listing = await client.get(board_url, headers={"Accept": "text/html"})
            listing.raise_for_status()
            job_url = _matching_job_url(listing.text, board_url, job_title)
            if not job_url:
                return None
            job = await client.get(job_url, headers={"Accept": "text/html"})
            job.raise_for_status()
    except httpx.HTTPError:
        return None
    return job.text if job.text.strip() else None


def _matching_job_url(listing_html: str, board_url: str, job_title: str) -> str | None:
    # The parent careers page uses German ``(m/w/x)`` while Personio's
    # English listing renders the same vacancy as ``(m/f/x)``.
    expected = re.sub(r"\s*\(m/[wfd]/x\)\s*$", "", _normalized(job_title))
    for link in BeautifulSoup(listing_html, "html.parser").select("a[href]"):
        href = str(link.get("href") or "")
        candidate = _normalized(link.get_text(" ", strip=True))
        # Personio appends location and employment details to the accessible
        # link text (for example: ``Title Berlin Full-time``).
        if candidate.startswith(expected) and re.fullmatch(r"/?job/\d+/?", href):
            return urljoin(board_url, href)
    return None


def _normalized(value: str) -> str:
    return " ".join(value.casefold().split())
