"""Resolve job details hidden behind a Greenhouse board embed."""

import html
import re
from urllib.parse import parse_qs, urlparse

import httpx

_EMBED = re.compile(
    r"https?://(?P<host>(?:job-)?boards(?:\.eu)?\.greenhouse\.io)/embed/"
    r"(?:job_board/js|job_app)\?[^\"'<]*\bfor=(?P<board>[A-Za-z0-9_-]+)",
    re.IGNORECASE,
)


async def resolve_embedded_greenhouse_job(
    *, source_url: str | None, raw_html: str, timeout_seconds: float
) -> str | None:
    """Return a standalone job document when an embedded Greenhouse job is addressed.

    The public Greenhouse endpoint is intentionally restricted to the board host
    advertised in the captured markup. This avoids turning browser-capture HTML
    into an arbitrary server-side request mechanism.
    """
    job_id = _job_id(source_url)
    embed = _EMBED.search(raw_html)
    if not job_id or not embed:
        return None

    api_host = embed.group("host").removeprefix("job-")
    api_url = f"https://{api_host}/v1/boards/{embed.group('board')}/jobs/{job_id}?content=true"
    try:
        async with httpx.AsyncClient(timeout=timeout_seconds) as client:
            response = await client.get(api_url, headers={"Accept": "application/json"})
            response.raise_for_status()
            job = response.json()
    except (httpx.HTTPError, ValueError):
        return None

    title = _text(job.get("title"))
    content = _text(job.get("content"))
    if not title or not content:
        return None
    company = _text(job.get("company_name"))
    location = _text((job.get("location") or {}).get("name"))
    metadata = "".join(
        f"<p>{label}: {html.escape(value)}</p>"
        for label, value in (("Company", company), ("Location", location))
        if value
    )
    return (
        "<!doctype html><html><head>"
        f"<title>{html.escape(title)}</title>"
        "</head><body>"
        f"<h1>{html.escape(title)}</h1>{metadata}{html.unescape(content)}"
        "</body></html>"
    )


def _job_id(source_url: str | None) -> str | None:
    if not source_url:
        return None
    candidate = parse_qs(urlparse(source_url).query).get("gh_jid", [""])[0]
    return candidate if candidate.isdecimal() else None


def _text(value: object) -> str:
    return str(value or "").strip()
