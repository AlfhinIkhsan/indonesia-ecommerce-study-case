import os
import tempfile
from pathlib import Path

import gradio as gr
import pandas as pd

from src.analysis import calculate_kpis, filter_data
from src.cleaning import clean_sales_data
from src.data_loader import load_workbook
from src.visualization import (
    category_frequency,
    monthly_trend,
    payment_donut,
    ranked_bar,
    status_donut,
)


DEFAULT_DATA = Path(__file__).resolve().parent / "data" / "Indonesia_ECommerce_Study_Case.xlsx"
SHARED_DATA = {"clean": None, "quality": None, "source_name": ""}


def load_and_clean(file_path=None):
    try:
        source = file_path if file_path else DEFAULT_DATA
        source_name = Path(str(source)).name
        raw = load_workbook(source)
        clean, quality = clean_sales_data(raw)
        if clean.empty:
            raise ValueError("Tidak ada pesanan valid setelah pembersihan.")
        SHARED_DATA.update(clean=clean, quality=quality, source_name=source_name)
        return clean
    except (FileNotFoundError, ValueError) as exc:
        raise gr.Error(str(exc))


def format_idr(value: float) -> str:
    return f"Rp {value:,.0f}".replace(",", ".")


def quality_markdown(report):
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


def category_counts(frame: pd.DataFrame) -> pd.Series:
    categories = frame[["ID Pesanan", "Kategori Produk"]].copy()
    categories["Kategori Produk"] = categories["Kategori Produk"].str.split(",")
    categories = categories.explode("Kategori Produk")
    categories["Kategori Produk"] = categories["Kategori Produk"].str.strip()
    return categories.groupby("Kategori Produk")["ID Pesanan"].nunique().sort_values(ascending=False)


def insights(frame: pd.DataFrame) -> str:
    if frame.empty:
        return "Tidak terdapat pesanan pada kriteria yang dipilih."
    top_province = frame.groupby("Provinsi")["Total Pembayaran (IDR)"].sum().idxmax()
    province_value = frame.groupby("Provinsi")["Total Pembayaran (IDR)"].sum().max()
    top_category = category_counts(frame).idxmax()
    category_orders = int(category_counts(frame).max())
    top_method = frame.groupby("Metode Pembayaran")["ID Pesanan"].nunique().idxmax()
    kpis = calculate_kpis(frame)
    return (
        f"Provinsi dengan total pembayaran terbesar adalah **{top_province}** "
        f"(**{format_idr(province_value)}**). Kategori yang paling sering tercantum "
        f"pada pesanan adalah **{top_category}** ({category_orders:,} pesanan; "
        "satu pesanan dapat memuat lebih dari satu kategori). Metode pembayaran "
        f"yang paling banyak digunakan adalah **{top_method}**. Rasio pesanan "
        f"berstatus dibatalkan pada data terpilih adalah **{kpis['cancellation_rate']:.2%}**. "
        "Temuan ini bersifat deskriptif dan dataset bersifat sintetis untuk latihan."
    )


def update_dashboard(start_date, end_date, provinces, categories, payment_methods):
    clean = SHARED_DATA["clean"]
    quality = SHARED_DATA["quality"]
    if clean is None:
        clean = load_and_clean()
        quality = SHARED_DATA["quality"]

    province_values = provinces if isinstance(provinces, list) else ([provinces] if provinces else [])
    category_values = categories if isinstance(categories, list) else ([categories] if categories else [])
    method_values = payment_methods if isinstance(payment_methods, list) else (
        [payment_methods] if payment_methods else []
    )
    filtered = filter_data(
        clean,
        start_date,
        end_date,
        province_values,
        category_values,
        method_values,
    )
    kpis = calculate_kpis(filtered)
    kpi_markdown = (
        '<div class="kpi-grid">'
        f'<div class="kpi"><span>Total Pembayaran</span><strong>{format_idr(kpis["payment_total"])}</strong></div>'
        f'<div class="kpi"><span>Pesanan Tercatat</span><strong>{kpis["total_orders"]:,}</strong></div>'
        f'<div class="kpi"><span>Pesanan Selesai</span><strong>{kpis["completed_orders"]:,}</strong></div>'
        f'<div class="kpi"><span>Rata-rata Pembayaran</span><strong>{format_idr(kpis["average_payment"])}</strong></div>'
        f'<div class="kpi"><span>Unit Dipesan</span><strong>{kpis["units_ordered"]:,.0f}</strong></div>'
        f'<div class="kpi"><span>Unit Retur</span><strong>{kpis["returned_units"]:,}</strong></div>'
        f'<div class="kpi"><span>Rasio Pembatalan</span><strong>{kpis["cancellation_rate"]:.2%}</strong></div>'
        "</div>"
    )

    export_path = None
    if not filtered.empty:
        fd, export_path = tempfile.mkstemp(suffix=".xlsx")
        os.close(fd)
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
        with pd.ExcelWriter(export_path, engine="openpyxl") as writer:
            summary.to_excel(writer, sheet_name="Ringkasan", index=False)
            filtered.to_excel(writer, sheet_name="Pesanan", index=False)
            writer.sheets["Ringkasan"].freeze_panes = "A2"
            order_sheet = writer.sheets["Pesanan"]
            order_sheet.freeze_panes = "A2"
            order_sheet.auto_filter.ref = order_sheet.dimensions

    preview = filtered.sort_values("Tanggal Pesanan", ascending=False).head(200)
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
        quality_markdown(quality),
    )


def reset_filters():
    clean = SHARED_DATA["clean"]
    if clean is None:
        clean = load_and_clean()
    start = clean["Tanggal Pesanan"].min()
    end = clean["Tanggal Pesanan"].max()
    provinces = sorted(clean["Provinsi"].dropna().unique().tolist())
    categories = sorted(clean["Kategori Produk"].dropna().unique().tolist())
    methods = sorted(clean["Metode Pembayaran"].dropna().unique().tolist())
    return start, end, provinces, categories, methods


load_and_clean()
clean = SHARED_DATA["clean"]
min_date = clean["Tanggal Pesanan"].min()
max_date = clean["Tanggal Pesanan"].max()
province_options = sorted(clean["Provinsi"].dropna().unique().tolist())
category_options = sorted(clean["Kategori Produk"].dropna().unique().tolist())
method_options = sorted(clean["Metode Pembayaran"].dropna().unique().tolist())

css = """
body, .gradio-container { background: #0c0f13 !important; color: #e7ecef !important; }
.gradio-container { max-width: 1600px !important; padding: 18px 24px 36px !important; }
.hero { background: radial-gradient(ellipse at 82% 0%, #173c3d 0%, #171a20 55%, #17171e 100%); border: 1px solid #293239; border-radius: 16px; padding: 24px 30px; margin-bottom: 14px; }
.hero .eyebrow { color: #53d9cc; text-transform: uppercase; letter-spacing: .16em; font-size: 11px; font-weight: 700; }
.hero h1 { color: #f1f5f6; margin: 7px 0 4px; font-size: clamp(25px, 3vw, 34px); }
.hero p { color: #aab6bd; max-width: 920px; margin: 0; line-height: 1.55; font-size: 14px; }
.source-note { color: #99a6ae; font-size: 12px; }
.source-note a { color: #53d9cc !important; }
.kpi-grid { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:12px; margin: 10px 0 18px; }
.kpi { background:linear-gradient(145deg,#191d24,#14171c); border:1px solid #2a3038; border-top:2px solid #31bdb3; border-radius:12px; padding:15px 16px; min-height:84px; }
.kpi span { display:block; color:#97a4ad; font-size:11px; font-weight:600; text-transform:uppercase; letter-spacing:.04em; }
.kpi strong { display:block; color:#f1f5f6; font-size:clamp(16px,1.55vw,21px); margin-top:8px; overflow-wrap:anywhere; }
.chart-panel { background:#171a21 !important; border:1px solid #292f38 !important; border-radius:14px !important; padding:8px 12px !important; }
.insight-box { background:#171a21; border:1px solid #29313a; border-left:3px solid #43d6ca; border-radius:10px; padding:15px 18px; line-height:1.75; color:#c7d0d5; }
.insight-box strong { color:#f3f6f7; }
.gradio-container .prose, .gradio-container label, .gradio-container h2, .gradio-container h3 { color:#dce3e7 !important; }
.gradio-container input, .gradio-container textarea { background:#11151a !important; color:#e7ecef !important; border-color:#303740 !important; }
.gradio-container button { border-radius:9px !important; }
.gradio-container table { color:#e2e8eb !important; }
@media (max-width: 1000px) { .kpi-grid { grid-template-columns:repeat(3,minmax(0,1fr)); } }
@media (max-width: 640px) { .kpi-grid { grid-template-columns:repeat(2,minmax(0,1fr)); } .hero { padding:20px; } .gradio-container { padding:12px !important; } }
"""

with gr.Blocks(title="Studi Kasus E-Commerce Indonesia", css=css) as demo:
    gr.Markdown(
        '<div class="hero">'
        '<div class="eyebrow">Studi Kasus Analitik Bisnis Indonesia</div>'
        "<h1>Analisis Pesanan dan Pembayaran E-Commerce</h1>"
        "<p>Evaluasi tren pembayaran, status pesanan, retur, provinsi, dan metode pembayaran "
        "berdasarkan dataset latihan sintetis berlisensi publik.</p>"
        "</div>"
    )
    with gr.Row():
        gr.Markdown(
            '<p class="source-note">Sumber: <a href="https://www.kaggle.com/datasets/zkyfauzi/indonesia-ecommerce-sales" target="_blank">Kaggle — Indonesia E-Commerce Sales</a> '
            "· CC0 · Rupiah · data sintetis untuk pembelajaran, bukan transaksi bisnis nyata.</p>"
        )
        dataset_download = gr.DownloadButton(
            label="Unduh dataset Excel",
            value=str(DEFAULT_DATA),
            variant="secondary",
        )

    with gr.Accordion("Filter analisis", open=False):
        gr.Markdown(
            '<p class="source-note">Pilih satu atau beberapa nilai. Kosongkan filter dimensi '
            "untuk mencakup seluruh data.</p>"
        )
        with gr.Row():
            start_date = gr.DateTime(label="Tanggal Mulai", value=min_date, type="datetime")
            end_date = gr.DateTime(label="Tanggal Akhir", value=max_date, type="datetime")
            province_filter = gr.Dropdown(province_options, multiselect=True, label="Provinsi")
            category_filter = gr.Dropdown(category_options, multiselect=True, label="Kategori Produk")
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
        download_output = gr.DownloadButton(label="Unduh seluruh hasil filter sebagai Excel (.xlsx)")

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

    def reset_action():
        start, end, provinces, categories, methods = reset_filters()
        return (
            gr.update(value=start),
            gr.update(value=end),
            gr.update(value=None),
            gr.update(value=None),
            gr.update(value=None),
        )

    reset_button.click(
        reset_action,
        outputs=[start_date, end_date, province_filter, category_filter, method_filter],
    )
    demo.load(update_dashboard, inputs=filter_inputs, outputs=dashboard_outputs)


if __name__ == "__main__":
    demo.launch()
