"""Smoke and regression tests for visualization, Gradio app, and FastAPI endpoints."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.visualization import (
    category_frequency,
    monthly_trend,
    payment_donut,
    ranked_bar,
    status_donut,
)


def _sample_clean_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "ID Pesanan": ["ORD-001", "ORD-002", "ORD-003"],
            "Tanggal Pesanan": pd.to_datetime(["2025-01-10", "2025-02-15", "2025-03-20"]),
            "Provinsi": ["DKI Jakarta", "Jawa Barat", "DKI Jakarta"],
            "Kota/Kabupaten": ["Jakarta Selatan", "Bandung", "Jakarta Barat"],
            "Kategori Produk": ["Mangkok", "Mangkok Sambal / Saus, Piring", "Mangkok"],
            "Jumlah Kategori": [1, 2, 1],
            "Status Pesanan": ["Selesai", "Selesai", "Dibatalkan"],
            "Alasan Pembatalan": ["", "", "Stok habis"],
            "Opsi Pengiriman": ["Reguler", "Ekonomi", "Reguler"],
            "Metode Pembayaran": ["COD", "ShopeePay", "COD"],
            "Jumlah Item": [2.0, None, 1.0],
            "Jumlah Retur": [0, 1, 0],
            "Diskon (IDR)": [0, 0, 0],
            "Ongkir Pembeli (IDR)": [10000, 10000, 10000],
            "Subsidi Ongkir (IDR)": [0, 0, 0],
            "Total Pembayaran (IDR)": [100_000, 200_000, 0],
            "Estimasi Ongkir (IDR)": [10000, 10000, 10000],
            "Waktu Dibuat": ["2025-01-10 10:00", "2025-02-15 11:00", "2025-03-20 12:00"],
            "Bulan Mulai": pd.to_datetime(["2025-01-01", "2025-02-01", "2025-03-01"]),
            "Bulan": ["2025-01", "2025-02", "2025-03"],
        }
    )


class TestVisualization:
    """Verify Plotly charts render cleanly for populated and empty frames."""

    def test_charts_populated_and_empty(self):
        frame = _sample_clean_frame()
        empty = frame.head(0)
        for builder in (monthly_trend, category_frequency, payment_donut, status_donut):
            assert builder(frame).data
            assert len(builder(empty).layout.annotations) == 1

        bar = ranked_bar(frame, "Provinsi", "Top Provinsi", "Total Pembayaran (IDR)", top_n=5)
        assert bar.data
        empty_bar = ranked_bar(empty, "Provinsi", "Top", "Total Pembayaran (IDR)")
        assert len(empty_bar.layout.annotations) == 1


class TestGradioApp:
    """Verify Gradio dashboard callbacks and export caching."""

    def test_update_dashboard_filter_and_cache(self):
        import app

        if app._data is None:
            pytest.skip("Default dataset not loaded")

        res1 = app.update_dashboard(None, None, None, ["Mangkok"], None)
        assert len(res1) == 10
        assert "Mangkok Sambal / Saus" not in res1[6]
        export_path = res1[8]
        assert export_path is not None and Path(export_path).exists()

        res2 = app.update_dashboard(None, None, None, ["Mangkok"], None)
        assert res2[8] == export_path

        empty_res = app.update_dashboard("2020-01-01", "2020-01-02", None, None, None)
        assert empty_res[8] is None
        assert "Tidak terdapat pesanan" in empty_res[6]

        reset = app.reset_filters()
        assert len(reset) == 5


class TestFastAPI:
    """Verify FastAPI endpoints if FastAPI is installed."""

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

        from fastapi.testclient import TestClient

        client = TestClient(api.main.app)
        jakarta = client.get("/api/dashboard", params={"provinces": "DKI Jakarta"})
        payload = jakarta.json()
        assert payload["kpis"]["total_orders"] == 2_666
        assert payload["kpis"]["payment_total"] == 126_597_958
        assert "**COD**" in payload["insights"]

    def test_monthly_trend_inserts_null_for_months_without_orders(self, monkeypatch):
        from fastapi.testclient import TestClient

        import api.main
        from src.cleaning import QualityReport

        frame = _sample_clean_frame().drop(index=1).copy()
        frame["Bulan"] = frame["Tanggal Pesanan"].dt.strftime("%Y-%m")
        frame["Bulan Mulai"] = frame["Tanggal Pesanan"].dt.to_period("M").dt.to_timestamp()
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
