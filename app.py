"""Gradio dashboard for the Indonesia E-Commerce Study Case."""

from __future__ import annotations

import atexit
import logging
import shutil
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

import gradio as gr
import pandas as pd

from src.analysis import calculate_kpis, filter_data, format_idr, generate_insights
from src.cleaning import QualityReport, clean_sales_data
from src.data_loader import load_workbook
from src.visualization import (
    category_frequency,
    monthly_trend,
    payment_donut,
    ranked_bar,
    status_donut,
)

try:
    import api.main
    _has_api = True
except ImportError:
    _has_api = False

logger = logging.getLogger(__name__)

DEFAULT_DATA = Path(__file__).resolve().parent / "data" / "Indonesia_ECommerce_Study_Case.xlsx"
PREVIEW_COLUMNS = [
    "ID Pesanan",
    "Tanggal Pesanan",
    "Provinsi",
    "Kota/Kabupaten",
    "Kategori Produk",
    "Jumlah Kategori",
    "Status Pesanan",
    "Alasan Pembatalan",
    "Opsi Pengiriman",
    "Metode Pembayaran",
    "Jumlah Item",
    "Jumlah Retur",
    "Diskon (IDR)",
    "Ongkir Pembeli (IDR)",
    "Subsidi Ongkir (IDR)",
    "Total Pembayaran (IDR)",
    "Estimasi Ongkir (IDR)",
    "Waktu Dibuat",
]

# ---------------------------------------------------------------------------
# Managed export directory — cleaned up on exit and periodically during use
# ---------------------------------------------------------------------------
_EXPORT_DIR = Path(tempfile.mkdtemp(prefix="ecommerce_export_"))
_EXPORT_CACHE: dict[
    tuple[str, str, tuple[str, ...], tuple[str, ...], tuple[str, ...]], Path
] = {}
_EXPORT_CACHE_MAX = 16
_EXPORT_LOCK = threading.Lock()


def _cleanup_export_dir() -> None:
    """Remove the entire export directory on interpreter shutdown."""
    shutil.rmtree(_EXPORT_DIR, ignore_errors=True)


atexit.register(_cleanup_export_dir)


def _clean_stale_exports(max_age_seconds: int = 3600) -> None:
    """Delete export files older than *max_age_seconds*."""
    now = time.time()
    for path in _EXPORT_DIR.iterdir():
        try:
            if path.is_file() and (now - path.stat().st_mtime) > max_age_seconds:
                path.unlink(missing_ok=True)
        except OSError:
            pass


# ---------------------------------------------------------------------------
# Immutable application data — loaded once at import time
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class AppData:
    """Read-only container for the cleaned dataset and quality report.

    ``frozen=True`` prevents accidental mutation, making concurrent reads
    from multiple Gradio threads safe without locks.
    """

    clean: pd.DataFrame
    quality: QualityReport
    source_name: str


def _load_default_data() -> AppData:
    raw = load_workbook(DEFAULT_DATA)
    clean, quality = clean_sales_data(raw)
    if clean.empty:
        raise ValueError("Tidak ada pesanan valid setelah pembersihan.")
    return AppData(clean=clean, quality=quality, source_name=DEFAULT_DATA.name)


try:
    _data: AppData | None = _load_default_data()
except Exception:
    logger.warning(
        "Dataset default tidak dapat dimuat (%s). "
        "Dashboard akan menampilkan pesan kesalahan.",
        DEFAULT_DATA,
        exc_info=True,
    )
    _data = None


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------
def quality_markdown(report: QualityReport) -> str:
    """Render *report* as a Markdown summary for the UI."""
    reasons = report.excluded_reasons
    reason_text = "<br>".join(f"- {reason}: {count}" for reason, count in reasons.items())
    if not reason_text:
        reason_text = "- Tidak ada baris yang dikeluarkan"
    return (
        f"""### Ringkasan Kualitas Data
- **Baris sumber:** {report.initial_rows:,}
- **Pesanan valid dianalisis:** {report.valid_rows:,}
- **Nilai kosong pada data sumber:** {report.missing_values:,}
- **ID pesanan duplikat:** {report.duplicate_ids:,}
- **Baris dikeluarkan:** {report.invalid_rows:,}

**Alasan pengeluaran**
{reason_text}

**Pembersihan:** parsing tanggal campuran, validasi ID dan nilai pembayaran,
penyeragaman status pesanan, serta normalisasi label metode pembayaran."""
    )


def insights(frame: pd.DataFrame) -> str:
    """Generate a short descriptive-insight paragraph."""
    return generate_insights(frame)


def _normalize_filter_list(values: list[str] | str | None) -> list[str]:
    if isinstance(values, list):
        return [v for v in values if v]
    return [values] if values else []


def _export_filtered(
    filtered: pd.DataFrame,
    kpis: dict[str, float | int],
    cache_key: tuple[str, str, tuple[str, ...], tuple[str, ...], tuple[str, ...]],
) -> str | None:
    if filtered.empty:
        return None
    with _EXPORT_LOCK:
        cached = _EXPORT_CACHE.get(cache_key)
        if cached is not None and cached.exists():
            return str(cached)

    _clean_stale_exports()
    export_file = _EXPORT_DIR / f"export_{uuid.uuid4().hex}.xlsx"
    summary = pd.DataFrame(
        [
            ("Total pembayaran (IDR)", kpis["payment_total"]),
            ("Pesanan tercatat", kpis["total_orders"]),
            ("Pesanan selesai", kpis["completed_orders"]),
            ("Rata-rata pembayaran (IDR)", kpis["average_payment"]),
            ("Unit dipesan", kpis["units_ordered"]),
            ("Unit retur", kpis["returned_units"]),
            ("Rasio pembatalan", kpis["cancellation_rate"]),
        ],
        columns=["Indikator", "Nilai"],
    )
    export_cols = [col for col in PREVIEW_COLUMNS if col in filtered.columns]
    export_frame = filtered[export_cols].copy()
    if "Tanggal Pesanan" in export_frame.columns:
        export_frame["Tanggal Pesanan"] = export_frame["Tanggal Pesanan"].dt.strftime("%Y-%m-%d")

    with pd.ExcelWriter(str(export_file), engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Ringkasan", index=False)
        export_frame.to_excel(writer, sheet_name="Pesanan", index=False)
        writer.sheets["Ringkasan"].freeze_panes = "A2"
        order_sheet = writer.sheets["Pesanan"]
        order_sheet.freeze_panes = "A2"
        order_sheet.auto_filter.ref = order_sheet.dimensions

    with _EXPORT_LOCK:
        if len(_EXPORT_CACHE) >= _EXPORT_CACHE_MAX:
            _EXPORT_CACHE.pop(next(iter(_EXPORT_CACHE)))
        _EXPORT_CACHE[cache_key] = export_file
    return str(export_file)


# ---------------------------------------------------------------------------
# Dashboard callbacks
# ---------------------------------------------------------------------------
def update_dashboard(
    start_date: str | None,
    end_date: str | None,
    provinces: list[str] | str | None,
    categories: list[str] | str | None,
    payment_methods: list[str] | str | None,
):
    """Re-render all dashboard outputs based on the current filter values."""
    if _data is None:
        raise gr.Error(
            "Data tidak tersedia. Pastikan file dataset ada di folder data/."
        )

    province_values = _normalize_filter_list(provinces)
    category_values = _normalize_filter_list(categories)
    method_values = _normalize_filter_list(payment_methods)

    filtered = filter_data(
        _data.clean,
        start_date,
        end_date,
        province_values,
        category_values,
        method_values,
    )
    kpis = calculate_kpis(filtered)
    cards = [
        ("Total Pembayaran", format_idr(kpis["payment_total"])),
        ("Pesanan Tercatat", f"{kpis['total_orders']:,}"),
        ("Pesanan Selesai", f"{kpis['completed_orders']:,}"),
        ("Rata-rata Pembayaran", format_idr(kpis["average_payment"])),
        ("Unit Dipesan", f"{kpis['units_ordered']:,.0f}"),
        ("Unit Retur", f"{kpis['returned_units']:,}"),
        ("Rasio Pembatalan", f"{kpis['cancellation_rate']:.2%}"),
    ]
    kpi_cards = "".join(
        f'<div class="kpi"><span>{label}</span><strong>{val}</strong></div>'
        for label, val in cards
    )
    kpi_markdown = f'<div class="kpi-grid">{kpi_cards}</div>'

    start_key = pd.Timestamp(start_date).strftime("%Y-%m-%d") if start_date else ""
    end_key = pd.Timestamp(end_date).strftime("%Y-%m-%d") if end_date else ""
    cache_key = (
        start_key,
        end_key,
        tuple(sorted(province_values)),
        tuple(sorted(category_values)),
        tuple(sorted(method_values)),
    )
    export_path = _export_filtered(filtered, kpis, cache_key)

    preview_cols = [col for col in PREVIEW_COLUMNS if col in filtered.columns]
    preview = (
        filtered.sort_values("Tanggal Pesanan", ascending=False).head(200)[preview_cols].copy()
    )
    if "Tanggal Pesanan" in preview.columns and not preview.empty:
        preview["Tanggal Pesanan"] = preview["Tanggal Pesanan"].dt.strftime("%Y-%m-%d")

    return (
        monthly_trend(filtered),
        kpi_markdown,
        ranked_bar(
            filtered,
            "Provinsi",
            "10 Provinsi berdasarkan Total Pembayaran",
            "Total Pembayaran (IDR)",
            top_n=10,
        ),
        category_frequency(filtered),
        payment_donut(filtered),
        status_donut(filtered),
        insights(filtered),
        preview,
        export_path,
        quality_markdown(_data.quality),
    )


def reset_filters():
    """Return default values for all filter components."""
    if _data is None:
        raise gr.Error("Data tidak tersedia.")
    clean = _data.clean
    start = clean["Tanggal Pesanan"].min()
    end = clean["Tanggal Pesanan"].max()
    return (
        gr.update(value=start),
        gr.update(value=end),
        gr.update(value=None),
        gr.update(value=None),
        gr.update(value=None),
    )


# ---------------------------------------------------------------------------
# UI initialisation values (safe defaults when data is unavailable)
# ---------------------------------------------------------------------------
if _data is not None:
    _clean = _data.clean
    min_date = _clean["Tanggal Pesanan"].min()
    max_date = _clean["Tanggal Pesanan"].max()
    province_options = sorted(_clean["Provinsi"].dropna().unique().tolist())
    # Explode comma-separated categories so the dropdown lists individual items
    category_options = sorted(
        [
            item
            for item in _clean["Kategori Produk"]
            .dropna()
            .str.split(",")
            .explode()
            .str.strip()
            .unique()
            .tolist()
            if item
        ]
    )
    method_options = sorted(_clean["Metode Pembayaran"].dropna().unique().tolist())
else:
    min_date = max_date = None
    province_options: list[str] = []
    category_options: list[str] = []
    method_options: list[str] = []


# ---------------------------------------------------------------------------
# Gradio UI
# ---------------------------------------------------------------------------
css = """
body, .gradio-container { background: #0c0f13 !important; color: #e7ecef !important; }
.gradio-container { max-width: 1600px !important; padding: 18px 24px 36px !important; }
.hero {
  background: radial-gradient(ellipse at 82% 0%, #173c3d 0%, #171a20 55%, #17171e 100%);
  border: 1px solid #293239; border-radius: 16px; padding: 24px 30px; margin-bottom: 14px;
}
.hero .eyebrow {
  color: #53d9cc; text-transform: uppercase; letter-spacing: .16em;
  font-size: 11px; font-weight: 700;
}
.hero h1 { color: #f1f5f6; margin: 7px 0 4px; font-size: clamp(25px, 3vw, 34px); }
.hero p { color: #aab6bd; max-width: 920px; margin: 0; line-height: 1.55; font-size: 14px; }
.source-note { color: #99a6ae; font-size: 12px; }
.source-note a { color: #53d9cc !important; }
.kpi-grid {
  display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:12px; margin: 10px 0 18px;
}
.kpi {
  background:linear-gradient(145deg,#191d24,#14171c); border:1px solid #2a3038;
  border-top:2px solid #31bdb3; border-radius:12px; padding:15px 16px; min-height:84px;
}
.kpi span {
  display:block; color:#97a4ad; font-size:11px; font-weight:600;
  text-transform:uppercase; letter-spacing:.04em;
}
.kpi strong {
  display:block; color:#f1f5f6; font-size:clamp(16px,1.55vw,21px);
  margin-top:8px; overflow-wrap:anywhere;
}
.chart-panel {
  background:#171a21 !important; border:1px solid #292f38 !important;
  border-radius:14px !important; padding:8px 12px !important;
}
.insight-box {
  background:#171a21; border:1px solid #29313a; border-left:3px solid #43d6ca;
  border-radius:10px; padding:15px 18px; line-height:1.75; color:#c7d0d5;
}
.insight-box strong { color:#f3f6f7; }
.gradio-container .prose, .gradio-container label,
.gradio-container h2, .gradio-container h3 { color:#dce3e7 !important; }
.gradio-container input, .gradio-container textarea {
  background:#11151a !important; color:#e7ecef !important; border-color:#303740 !important;
}
.gradio-container button { border-radius:9px !important; }
.gradio-container table { color:#e2e8eb !important; }
@media (max-width: 1000px) { .kpi-grid { grid-template-columns:repeat(3,minmax(0,1fr)); } }
@media (max-width: 640px) {
  .kpi-grid { grid-template-columns:repeat(2,minmax(0,1fr)); }
  .hero { padding:20px; }
  .gradio-container { padding:12px !important; }
}
"""

_GRADIO_MAJOR = int(gr.__version__.split(".")[0])
_blocks_kwargs: dict[str, object] = {"title": "Studi Kasus E-Commerce Indonesia"}
if _GRADIO_MAJOR < 6:
    _blocks_kwargs["css"] = css

with gr.Blocks(**_blocks_kwargs) as demo:
    gr.Markdown(
        '<div class="hero">'
        '<div class="eyebrow">Studi Kasus Analitik Bisnis Indonesia</div>'
        "<h1>Analisis Pesanan dan Pembayaran E-Commerce</h1>"
        "<p>Evaluasi tren pembayaran, status pesanan, retur, provinsi, dan metode pembayaran "
        "berdasarkan dataset latihan sintetis berlisensi publik.</p>"
        "</div>"
    )
    with gr.Row():
        kaggle_url = "https://www.kaggle.com/datasets/zkyfauzi/indonesia-ecommerce-sales"
        gr.Markdown(
            f'<p class="source-note">Sumber: <a href="{kaggle_url}" target="_blank">'
            "Kaggle — Indonesia E-Commerce Sales</a> · CC0 · Rupiah · "
            "data sintetis untuk pembelajaran, bukan transaksi bisnis nyata.</p>"
        )
        dataset_download = gr.DownloadButton(
            label="Unduh dataset Excel",
            value=str(DEFAULT_DATA) if DEFAULT_DATA.exists() else None,
            variant="secondary",
        )

    with gr.Accordion("Filter analisis", open=False):
        gr.Markdown(
            '<p class="source-note">Pilih satu atau beberapa nilai. Kosongkan filter dimensi '
            "untuk mencakup seluruh data.</p>"
        )
        with gr.Row():
            start_date = gr.DateTime(
                label="Tanggal Mulai", value=min_date, type="datetime", include_time=False
            )
            end_date = gr.DateTime(
                label="Tanggal Akhir", value=max_date, type="datetime", include_time=False
            )
            province_filter = gr.Dropdown(province_options, multiselect=True, label="Provinsi")
            category_filter = gr.Dropdown(
                category_options, multiselect=True, label="Kategori Produk"
            )
            method_filter = gr.Dropdown(method_options, multiselect=True, label="Metode Pembayaran")
        with gr.Row():
            apply_button = gr.Button("Terapkan Filter", variant="primary")
            reset_button = gr.Button("Atur Ulang Filter")

    trend_plot = gr.Plot(label="Tren pembayaran bulanan", elem_classes=["chart-panel"])
    kpi_output = gr.Markdown()
    with gr.Row():
        province_plot = gr.Plot(label="Pembayaran menurut provinsi", elem_classes=["chart-panel"])
        category_plot = gr.Plot(label="Frekuensi kategori produk", elem_classes=["chart-panel"])
    with gr.Row():
        payment_plot = gr.Plot(label="Metode pembayaran", elem_classes=["chart-panel"])
        status_plot = gr.Plot(label="Status pesanan", elem_classes=["chart-panel"])

    gr.Markdown("### Temuan Deskriptif")
    insight_output = gr.Markdown(elem_classes=["insight-box"])
    with gr.Accordion("Kualitas data dan rincian pesanan", open=False):
        quality_output = gr.Markdown()
        table_output = gr.Dataframe(label="Pratinjau 200 pesanan terbaru sesuai filter", wrap=True)
        download_output = gr.DownloadButton(
            label="Unduh seluruh hasil filter sebagai Excel (.xlsx)"
        )

    filter_inputs = [start_date, end_date, province_filter, category_filter, method_filter]
    dashboard_outputs = [
        trend_plot,
        kpi_output,
        province_plot,
        category_plot,
        payment_plot,
        status_plot,
        insight_output,
        table_output,
        download_output,
        quality_output,
    ]
    apply_button.click(update_dashboard, inputs=filter_inputs, outputs=dashboard_outputs)
    for component in filter_inputs:
        component.change(update_dashboard, inputs=filter_inputs, outputs=dashboard_outputs)

    reset_button.click(
        reset_filters,
        outputs=[start_date, end_date, province_filter, category_filter, method_filter],
    )
    demo.load(update_dashboard, inputs=filter_inputs, outputs=dashboard_outputs)

if _has_api:
    # Mount FastAPI REST endpoints (/api/*) onto the Gradio ASGI app
    app = gr.mount_gradio_app(api.main.app, demo, path="/")
else:
    app = demo


if __name__ == "__main__":
    launch_kwargs: dict[str, object] = {"pwa": True}
    if _GRADIO_MAJOR >= 6:
        launch_kwargs["css"] = css
    demo.launch(**launch_kwargs)
