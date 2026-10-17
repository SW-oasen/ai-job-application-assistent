import httpx
import pytest

from app.services.greenhouse_job_service import resolve_embedded_greenhouse_job


@pytest.mark.asyncio
async def test_resolves_embedded_greenhouse_job(monkeypatch) -> None:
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
            return httpx.Response(
                200,
                json={
                    "title": "Junior ETL Developer",
                    "company_name": "Lucanet Group",
                    "location": {"name": "Germany"},
                    "content": (
                        "&lt;h2&gt;What you'll do&lt;/h2&gt;"
                        "&lt;p&gt;Build ETL interfaces.&lt;/p&gt;"
                    ),
                },
                request=httpx.Request("GET", url),
            )

    monkeypatch.setattr("app.services.greenhouse_job_service.httpx.AsyncClient", FakeClient)

    document = await resolve_embedded_greenhouse_job(
        source_url="https://www.lucanet.com/en/careers/jobs/?gh_jid=4996849101",
        raw_html=(
            '<script src="https://boards.eu.greenhouse.io/embed/job_board/js?for=lucanetgroup"></script>'
        ),
        timeout_seconds=10,
    )

    assert requested == [
        "https://boards.eu.greenhouse.io/v1/boards/lucanetgroup/jobs/4996849101?content=true"
    ]
    assert "<h1>Junior ETL Developer</h1>" in document
    assert "Company: Lucanet Group" in document
    assert "<h2>What you'll do</h2>" in document


@pytest.mark.asyncio
async def test_does_not_resolve_without_a_trusted_embed() -> None:
    document = await resolve_embedded_greenhouse_job(
        source_url="https://example.com/jobs?gh_jid=4996849101",
        raw_html='<script src="https://example.com/embed?for=not-a-board"></script>',
        timeout_seconds=10,
    )

    assert document is None


@pytest.mark.asyncio
async def test_supports_embedded_greenhouse_job_app_iframe(monkeypatch) -> None:
    class FakeClient:
        def __init__(self, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args) -> None:
            return None

        async def get(self, url: str, **kwargs) -> httpx.Response:
            assert url.startswith("https://boards.eu.greenhouse.io/")
            return httpx.Response(
                200,
                json={"title": "ETL Developer", "content": "&lt;p&gt;Job text&lt;/p&gt;"},
                request=httpx.Request("GET", url),
            )

    monkeypatch.setattr("app.services.greenhouse_job_service.httpx.AsyncClient", FakeClient)
    document = await resolve_embedded_greenhouse_job(
        source_url="https://www.lucanet.com/en/careers/jobs/?gh_jid=4996849101",
        raw_html=(
            '<iframe src="https://job-boards.eu.greenhouse.io/embed/job_app?'
            'for=lucanetgroup&amp;token=4996849101">'
        ),
        timeout_seconds=10,
    )

    assert "ETL Developer" in document
