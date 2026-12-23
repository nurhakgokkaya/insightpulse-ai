from io import BytesIO
import os
import tempfile
from unittest.mock import patch

from openpyxl import Workbook
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect

_TMP_DB = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_TMP_DB.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB.name}"

from app.database import Base, engine, init_db  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def reset_database():
    Base.metadata.drop_all(bind=engine)
    init_db()
    yield


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_health_and_samples(client: TestClient):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    assert resp.json()["model"] == "gemini-4-hydrogen"

    samples = client.get("/api/samples")
    assert samples.status_code == 200
    assert len(samples.json()) == 2


def test_sample_query_report_export_and_delete(client: TestClient):
    ds_resp = client.post("/api/datasets/sample", json={"sample_id": "ecommerce-tr"})
    assert ds_resp.status_code == 201
    ds = ds_resp.json()
    assert ds["row_count"] == 120
    table_name = ds["table_name"]

    assert table_name in inspect(engine).get_table_names()

    detail = client.get(f"/api/datasets/{ds['id']}")
    assert detail.status_code == 200
    assert len(detail.json()["preview_rows"]) == 25

    q_resp = client.post(
        f"/api/datasets/{ds['id']}/query",
        json={"question": "Bölge bazında toplam gelir", "lang": "tr"},
    )
    assert q_resp.status_code == 200
    analysis = q_resp.json()
    assert analysis["mode"] == "smart-sql"
    assert len(analysis["result_rows"]) >= 4
    assert "gelir_tl" in analysis["result_columns"]

    trend_resp = client.post(
        f"/api/datasets/{ds['id']}/query",
        json={"question": "Aylık kâr trendi", "lang": "tr"},
    )
    assert trend_resp.status_code == 200
    assert trend_resp.json()["chart_type"] == "line"

    export_resp = client.get(f"/api/analyses/{analysis['id']}/export.csv")
    assert export_resp.status_code == 200
    assert "text/csv" in export_resp.headers["content-type"]

    report_resp = client.post(f"/api/datasets/{ds['id']}/report?lang=tr")
    assert report_resp.status_code == 200
    assert len(report_resp.json()["kpis"]) == 4

    clear_resp = client.delete(f"/api/datasets/{ds['id']}/analyses")
    assert clear_resp.status_code == 204
    assert client.get(f"/api/datasets/{ds['id']}/analyses").json() == []

    del_resp = client.delete(f"/api/datasets/{ds['id']}")
    assert del_resp.status_code == 204
    assert table_name not in inspect(engine).get_table_names()


def test_xlsx_upload_and_mocked_gemini_nl2sql(client: TestClient):
    wb = Workbook()
    ws = wb.active
    ws.append(["region", "revenue", "orders"])
    ws.append(["EMEA", 5000, 12])
    ws.append(["APAC", 3200, 8])
    buf = BytesIO()
    wb.save(buf)

    up = client.post(
        "/api/datasets/upload",
        files={
            "file": (
                "quarterly_sales.xlsx",
                buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert up.status_code == 201
    ds = up.json()

    fake_plan = {
        "sql": f'SELECT "region", SUM("revenue") AS total_revenue FROM "{ds["table_name"]}" GROUP BY "region" ORDER BY total_revenue DESC',
        "title": "Revenue by Region",
        "chart_type": "bar",
        "x_key": "region",
        "y_key": "total_revenue",
        "explanation": "Grouped revenue per region",
    }

    with (
        patch("app.main.plan_sql_with_gemini", return_value=fake_plan) as mock_plan,
        patch("app.main.summarize_results_with_gemini", return_value="EMEA leads with 5,000."),
    ):
        q = client.post(
            f"/api/datasets/{ds['id']}/query",
            json={"question": "Show revenue by region", "lang": "en"},
            headers={"X-Gemini-Api-Key": "test-session-key"},
        )
        assert q.status_code == 200
        body = q.json()
        assert body["mode"] == "gemini-4-hydrogen"
        assert body["insight_text"] == "EMEA leads with 5,000."
        mock_plan.assert_called_once()
