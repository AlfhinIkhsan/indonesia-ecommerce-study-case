"""Regression tests for the FastAPI endpoints and data contracts."""

from __future__ import annotations

import pandas as pd
import pytest


class TestFastAPI:
    """Verify API behavior, response schemas, and security headers."""

    def test_endpoints(self):
        fastapi = pytest.importorskip("fastapi")
        _ = fastapi
        from fastapi.testclient import TestClient

        import api.main

        client = TestClient(api.main.app)
        assert client.get("/api/health").status_code == 200

        if api.main._data is None:
            pytest.skip("Default dataset not loaded")

        meta = client.get("/api/metadata")
        assert meta.status_code == 200
        assert "Mangkok" in meta.json()["categories"]

        dash = client.get("/api/dashboard", params={"categories": ["Mangkok"]})
        assert dash.status_code == 200
        assert dash.json()["filtered_count"] == 42

        bad = client.get("/api/dashboard", params={"start_date": "not-a-date"})
        assert bad.status_code == 400

        reversed_dates = client.get(
            "/api/dashboard",
            params={"start_date": "2025-12-31", "end_date": "2025-01-01"},
        )
        assert reversed_dates.status_code == 400
        assert "Tanggal mulai" in reversed_dates.json()["detail"]

        export = client.get("/api/export", params={"categories": ["Mangkok"]})
        assert export.status_code == 200
        assert "spreadsheetml" in export.headers["content-type"]

    def test_restored_dataset_metrics_and_payment_method_insight(self):
        import api.main

        if api.main._data is None:
            pytest.skip("Default dataset not loaded")

        assert api.main._data.quality.valid_rows == 18_832
        assert api.main._data.quality.invalid_rows == 36
        assert api.main._data.clean["Total Pembayaran (IDR)"].sum() == 959_708_012
        assert (
            api.main._data.clean["Status Pesanan"]
            .eq("Diterima (masa pengembalian)")
            .sum()
            == 160
        )

        from fastapi.testclient import TestClient

        client = TestClient(api.main.app)
        jakarta = client.get("/api/dashboard", params={"provinces": "DKI Jakarta"})
        payload = jakarta.json()
        assert payload["kpis"]["total_orders"] == 2_666
        assert payload["kpis"]["paid_orders"] == 2_317
        assert payload["kpis"]["payment_total"] == 126_597_958
        assert "**COD**" in payload["insights"]
        assert payload["preview_limit"] == 200
        assert payload["quality"]["zero_payment_orders"] >= 0
        assert payload["quality"]["missing_item_rows"] >= 0

    def test_dashboard_counts_paid_and_missing_data_for_default_and_filtered_views(self):
        from fastapi.testclient import TestClient

        import api.main

        client = TestClient(api.main.app)
        default = client.get("/api/dashboard").json()
        before_gap = client.get(
            "/api/dashboard",
            params={"start_date": "2024-01-01", "end_date": "2024-11-30"},
        ).json()
        within_gap_year = client.get(
            "/api/dashboard",
            params={"start_date": "2025-01-01", "end_date": "2025-12-31"},
        ).json()

        assert default["kpis"]["paid_orders"] == 16_209
        assert default["quality"]["zero_payment_orders"] == 2_623
        assert default["quality"]["missing_item_rows"] == 282
        assert default["missing_months"] == ["2024-12", "2025-07"]
        assert before_gap["missing_months"] == []
        assert within_gap_year["missing_months"] == ["2025-07"]

    def test_dashboard_contract_includes_gaps_preview_limit_and_payment_breakdown(self):
        from fastapi.testclient import TestClient

        import api.main

        if api.main._data is None:
            pytest.skip("Default dataset not loaded")

        response = TestClient(api.main.app).get("/api/dashboard")
        payload = response.json()

        assert response.status_code == 200
        assert payload["missing_months"] == ["2024-12", "2025-07"]
        assert payload["preview_limit"] == 200
        assert len(payload["preview"]) == payload["preview_limit"]
        assert payload["quality"]["zero_payment_orders"] == 2_623
        assert payload["quality"]["missing_item_rows"] == 282
        assert len(payload["others_breakdown"]) > 0

    def test_query_filter_limits_and_security_headers(self):
        from fastapi.testclient import TestClient

        import api.main

        client = TestClient(api.main.app)
        too_many_filters = client.get(
            "/api/dashboard",
            params=[("provinces", str(index)) for index in range(51)],
        )
        too_long_filter = client.get("/api/dashboard", params={"categories": "x" * 101})
        metadata = client.get("/api/metadata")

        assert too_many_filters.status_code == 400
        assert too_long_filter.status_code == 400
        assert metadata.headers["x-content-type-options"] == "nosniff"
        assert "s-maxage=300" in metadata.headers["cache-control"]

    def test_cors_does_not_allow_unlisted_origin(self):
        from fastapi.testclient import TestClient

        import api.main

        response = TestClient(api.main.app).get(
            "/api/metadata",
            headers={"Origin": "https://untrusted.example"},
        )

        assert "access-control-allow-origin" not in response.headers

    def test_monthly_trend_inserts_null_for_months_without_orders(self, monkeypatch):
        from fastapi.testclient import TestClient

        import api.main
        from src.cleaning import QualityReport

        frame = api.main._require_data().clean
        frame = pd.concat(
            [
                frame.loc[frame["Bulan"] == "2025-01"].head(1),
                frame.loc[frame["Bulan"] == "2025-03"].head(1),
            ],
            ignore_index=True,
        )
        assert len(frame) == 2
        report = QualityReport(2, 2, 0, 0, 0, {})
        monkeypatch.setattr(
            api.main,
            "_data",
            api.main.AppData(clean=frame, quality=report, source_name="test.xlsx"),
        )

        response = TestClient(api.main.app).get("/api/dashboard")
        february = next(
            month for month in response.json()["monthly_trend"] if month["bulan"] == "2025-02"
        )

        assert february == {"bulan": "2025-02", "pembayaran": None, "pesanan": None}

    def test_filtered_excel_contains_every_matching_order(self):
        from io import BytesIO

        from fastapi.testclient import TestClient

        import api.main

        if api.main._data is None:
            pytest.skip("Default dataset not loaded")

        client = TestClient(api.main.app)
        dashboard = client.get("/api/dashboard", params={"provinces": "DKI Jakarta"}).json()
        response = client.get("/api/export", params={"provinces": "DKI Jakarta"})

        exported = pd.read_excel(BytesIO(response.content), sheet_name="Pesanan")
        assert response.status_code == 200
        assert len(exported) == dashboard["filtered_count"] == 2_666

    def test_default_excel_export_is_cached(self, monkeypatch):
        from fastapi.testclient import TestClient

        import api.main

        if api.main._data is None:
            pytest.skip("Default dataset not loaded")

        def fake_build_excel_bytes(frame):
            assert isinstance(frame, pd.DataFrame)
            assert not frame.empty
            return b"cached workbook"

        monkeypatch.setattr(api.main, "_build_excel_bytes", fake_build_excel_bytes)
        api.main._default_excel_bytes.cache_clear()
        try:
            client = TestClient(api.main.app)
            first = client.get("/api/export")
            second = client.get("/api/export")
            assert first.content == second.content == b"cached workbook"
            assert api.main._default_excel_bytes.cache_info().hits == 1
        finally:
            api.main._default_excel_bytes.cache_clear()
