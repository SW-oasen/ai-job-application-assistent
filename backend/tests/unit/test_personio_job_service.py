import httpx
import pytest

from app.services.personio_job_service import resolve_embedded_personio_job


@pytest.mark.asyncio
async def test_resolves_selected_personio_job(monkeypatch) -> None:
    requested: list[str] = []

    class FakeClient:
        def __init__(self, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args) -> None:
            return None

        async def get(self, url: str, **kwargs) -> httpx.Response:
            requested.append(url)
            body = (
                '<a href="/job/1776369">Junior Data &amp; AI Engineer (m/f/x)</a>'
                if url.endswith(".de/")
                else "<html><title>Junior Data &amp; AI Engineer (m/f/x)</title><h2>Things you will work on</h2></html>"
            )
            return httpx.Response(200, text=body, request=httpx.Request("GET", url))

    monkeypatch.setattr("app.services.personio_job_service.httpx.AsyncClient", FakeClient)
    document = await resolve_embedded_personio_job(
        raw_html='<iframe src="https://travelcircus.jobs.personio.de"></iframe>',
        job_title="Junior Data & AI Engineer (m/w/x)",
        timeout_seconds=10,
    )

    assert requested == [
        "https://travelcircus.jobs.personio.de/",
        "https://travelcircus.jobs.personio.de/job/1776369",
    ]
    assert "Things you will work on" in document
