"""Pagination, validation, stable ordering, and user isolation tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.models.paper import ResearchPaper
from app.models.report import GeneratedReport


async def _register(client, email: str) -> tuple[dict[str, str], str]:
    response = await client.post(
        "/api/auth/register",
        json={
            "email": email,
            "full_name": "Pagination Tester",
            "password": "StrongPassword123!",
        },
    )
    assert response.status_code == 201, response.text
    payload = response.json()
    return {"Authorization": f"Bearer {payload['access_token']}"}, payload["user"]["id"]


def _paper(
    paper_id: str,
    user_id: str,
    title: str,
    created_at: datetime,
    **overrides: object,
) -> ResearchPaper:
    values: dict[str, object] = {
        "id": paper_id,
        "user_id": user_id,
        "title": title,
        "authors": "Pagination Author",
        "abstract": "Pagination abstract",
        "status": "completed",
        "original_filename": f"{paper_id}.pdf",
        "storage_key": f"papers/{user_id}/{paper_id}.pdf",
        "file_size_bytes": 128,
        "created_at": created_at,
        "updated_at": created_at,
    }
    values.update(overrides)
    return ResearchPaper(**values)


def _report(report_id: str, user_id: str, title: str, created_at: datetime) -> GeneratedReport:
    return GeneratedReport(
        id=report_id,
        user_id=user_id,
        title=title,
        report_type="summary",
        file_format="pdf",
        source_id="source-1",
        storage_key=f"reports/{user_id}/{report_id}.pdf",
        file_size_bytes=128,
        created_at=created_at,
        updated_at=created_at,
    )


@pytest.mark.asyncio
async def test_paper_pagination_stable_scoped_and_filtered(client, db_session):
    headers_a, user_a = await _register(client, "pagination_papers_a@uni.edu")
    headers_b, user_b = await _register(client, "pagination_papers_b@uni.edu")

    base = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    paper_ids_a = [f"a0000000-0000-4000-8000-{i:012d}" for i in range(1, 6)]
    db_session.add_all(
        [
            _paper(paper_ids_a[0], user_a, "Alpha", base, authors="Team Alpha"),
            _paper(
                paper_ids_a[1],
                user_a,
                "Beta",
                base + timedelta(minutes=1),
                status="pending",
            ),
            _paper(paper_ids_a[2], user_a, "Gamma", base + timedelta(minutes=2)),
            _paper(paper_ids_a[3], user_a, "Delta", base + timedelta(minutes=2)),
            _paper(
                paper_ids_a[4],
                user_a,
                "Epsilon",
                base + timedelta(minutes=3),
                status="failed",
            ),
            _paper(
                "b0000000-0000-4000-8000-000000000001",
                user_b,
                "Other One",
                base + timedelta(minutes=10),
            ),
            _paper(
                "b0000000-0000-4000-8000-000000000002",
                user_b,
                "Other Two",
                base + timedelta(minutes=11),
            ),
        ]
    )
    await db_session.commit()

    full_resp = await client.get("/api/papers", headers=headers_a)
    assert full_resp.status_code == 200
    full = full_resp.json()
    assert isinstance(full, list)
    expected_order = [
        paper_ids_a[4],
        paper_ids_a[2],
        paper_ids_a[3],
        paper_ids_a[1],
        paper_ids_a[0],
    ]
    assert [item["id"] for item in full] == expected_order

    page_ids: list[str] = []
    for offset in (0, 2, 4):
        resp = await client.get(f"/api/papers?limit=2&offset={offset}", headers=headers_a)
        assert resp.status_code == 200
        page_ids.extend(item["id"] for item in resp.json())
    assert page_ids == expected_order

    beyond = await client.get("/api/papers?limit=2&offset=10", headers=headers_a)
    assert beyond.status_code == 200 and beyond.json() == []
    tail = await client.get("/api/papers?offset=4", headers=headers_a)
    assert tail.status_code == 200
    assert [item["id"] for item in tail.json()] == [paper_ids_a[0]]

    completed = await client.get("/api/papers?status=completed&limit=2", headers=headers_a)
    assert completed.status_code == 200
    assert [item["id"] for item in completed.json()] == [paper_ids_a[2], paper_ids_a[3]]

    searched = await client.get("/api/papers?search=Alpha&limit=1", headers=headers_a)
    assert searched.status_code == 200
    assert [item["id"] for item in searched.json()] == [paper_ids_a[0]]

    sorted_page = await client.get(
        "/api/papers?sort_by=title&sort_dir=asc&limit=2&offset=1",
        headers=headers_a,
    )
    assert sorted_page.status_code == 200
    assert [item["id"] for item in sorted_page.json()] == [paper_ids_a[1], paper_ids_a[3]]

    other_resp = await client.get("/api/papers?limit=10", headers=headers_b)
    assert other_resp.status_code == 200
    assert [item["id"] for item in other_resp.json()] == [
        "b0000000-0000-4000-8000-000000000002",
        "b0000000-0000-4000-8000-000000000001",
    ]

    for query in ("limit=0", "limit=101", "limit=-1", "offset=-1", "limit=abc"):
        invalid = await client.get(f"/api/papers?{query}", headers=headers_a)
        assert invalid.status_code == 422, (query, invalid.text)


@pytest.mark.asyncio
async def test_report_pagination_stable_and_user_scoped(client, db_session):
    headers_a, user_a = await _register(client, "pagination_reports_a@uni.edu")
    headers_b, user_b = await _register(client, "pagination_reports_b@uni.edu")

    base = datetime(2026, 1, 1, 13, 0, tzinfo=UTC)
    report_ids_a = [f"c0000000-0000-4000-8000-{i:012d}" for i in range(1, 6)]
    db_session.add_all(
        [
            _report(report_ids_a[0], user_a, "Alpha Report", base),
            _report(report_ids_a[1], user_a, "Beta Report", base + timedelta(minutes=1)),
            _report(report_ids_a[2], user_a, "Gamma Report", base + timedelta(minutes=2)),
            _report(report_ids_a[3], user_a, "Delta Report", base + timedelta(minutes=2)),
            _report(report_ids_a[4], user_a, "Epsilon Report", base + timedelta(minutes=3)),
            _report(
                "d0000000-0000-4000-8000-000000000001",
                user_b,
                "Other Report 1",
                base + timedelta(minutes=10),
            ),
            _report(
                "d0000000-0000-4000-8000-000000000002",
                user_b,
                "Other Report 2",
                base + timedelta(minutes=11),
            ),
        ]
    )
    await db_session.commit()

    full_resp = await client.get("/api/reports", headers=headers_a)
    assert full_resp.status_code == 200
    full = full_resp.json()
    assert isinstance(full, list)
    expected_order = [
        report_ids_a[4],
        report_ids_a[2],
        report_ids_a[3],
        report_ids_a[1],
        report_ids_a[0],
    ]
    assert [item["id"] for item in full] == expected_order

    page_ids: list[str] = []
    for offset in (0, 2, 4):
        resp = await client.get(f"/api/reports?limit=2&offset={offset}", headers=headers_a)
        assert resp.status_code == 200
        page_ids.extend(item["id"] for item in resp.json())
    assert page_ids == expected_order

    beyond = await client.get("/api/reports?limit=2&offset=10", headers=headers_a)
    assert beyond.status_code == 200 and beyond.json() == []
    other_resp = await client.get("/api/reports?limit=10", headers=headers_b)
    assert other_resp.status_code == 200
    assert [item["id"] for item in other_resp.json()] == [
        "d0000000-0000-4000-8000-000000000002",
        "d0000000-0000-4000-8000-000000000001",
    ]

    for query in ("limit=0", "limit=101", "offset=-1", "limit=abc"):
        invalid = await client.get(f"/api/reports?{query}", headers=headers_a)
        assert invalid.status_code == 422, (query, invalid.text)
