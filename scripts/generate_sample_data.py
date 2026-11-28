"""Generate a small sample dataset compatible with the app for testing.

Usage::

    python scripts/generate_sample_data.py

Creates ``data/Indonesia_ECommerce_Study_Case_Sample.xlsx`` with the same
schema expected by :func:`src.data_loader.load_workbook`.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

OUTPUT = Path(__file__).resolve().parents[1] / "data" / "Indonesia_ECommerce_Study_Case_Sample.xlsx"
RNG = np.random.default_rng(2026)

PROVINCES = [
    "DKI Jakarta",
    "Jawa Barat",
    "Jawa Tengah",
    "Jawa Timur",
    "Banten",
    "DI Yogyakarta",
    "Sumatera Utara",
    "Sulawesi Selatan",
    "Bali",
    "Kalimantan Timur",
]
CITIES: dict[str, list[str]] = {
    "DKI Jakarta": ["Jakarta Selatan", "Jakarta Timur", "Jakarta Barat"],
    "Jawa Barat": ["Bandung", "Bogor", "Bekasi"],
    "Jawa Tengah": ["Semarang", "Solo"],
    "Jawa Timur": ["Surabaya", "Malang"],
    "Banten": ["Tangerang", "Serang"],
    "DI Yogyakarta": ["Yogyakarta", "Sleman"],
    "Sumatera Utara": ["Medan", "Deli Serdang"],
    "Sulawesi Selatan": ["Makassar", "Gowa"],
    "Bali": ["Denpasar", "Badung"],
    "Kalimantan Timur": ["Balikpapan", "Samarinda"],
}
CATEGORIES = [
    "Elektronik",
    "Perabotan",
    "Pakaian",
    "Kesehatan & Kecantikan",
    "Makanan & Minuman",
    "Olahraga",
    "Otomotif",
    "Buku & Alat Tulis",
]
STATUSES = ["Selesai", "Selesai", "Selesai", "Batal", "Sedang Dikirim", "Telah Dikirim"]
CANCEL_REASONS = ["", "", "", "Berubah pikiran", "Stok habis", "Harga berubah"]
SHIPPING_OPTIONS = ["Reguler", "Ekonomi", "Kargo", "Same Day"]
PAYMENT_METHODS = ["COD", "Saldo ShopeePay", "SPayLater", "Online Payment", "SeaBank Bayar Instan"]

NUM_ROWS = 200
dates = pd.date_range("2024-07-01", "2025-06-30", freq="D")

rows: list[dict] = []
for idx in range(1, NUM_ROWS + 1):
    province = RNG.choice(PROVINCES)
    city = RNG.choice(CITIES[province])
    num_cats = int(RNG.choice([1, 1, 1, 2, 3]))
    cats = ", ".join(RNG.choice(CATEGORIES, size=num_cats, replace=False))
    status = RNG.choice(STATUSES)
    cancel_reason = RNG.choice(CANCEL_REASONS) if status == "Batal" else ""
    qty = int(RNG.integers(1, 6))
    retur = int(RNG.integers(0, 2)) if status == "Selesai" else 0
    payment = int(RNG.integers(15_000, 5_000_000))
    discount = int(payment * float(RNG.choice([0, 0, 0.05, 0.10])))
    ongkir_buyer = int(RNG.integers(0, 30_000))
    subsidi_ongkir = int(RNG.integers(0, 15_000))
    est_ongkir = ongkir_buyer + subsidi_ongkir

    rows.append(
        {
            "ID Pesanan": f"ORD-{idx:05d}",
            "Tanggal Pesanan": RNG.choice(dates),
            "Provinsi": province,
            "Kota/Kabupaten": city,
            "Kategori Produk": cats,
            "Status Pesanan": status,
            "Alasan Pembatalan": cancel_reason,
            "Opsi Pengiriman": RNG.choice(SHIPPING_OPTIONS),
            "Metode Pembayaran": RNG.choice(PAYMENT_METHODS),
            "Jumlah Item": qty,
            "Jumlah Retur": retur,
            "Diskon (IDR)": discount,
            "Ongkir Pembeli (IDR)": ongkir_buyer,
            "Subsidi Ongkir (IDR)": subsidi_ongkir,
            "Total Pembayaran (IDR)": payment - discount,
            "Estimasi Ongkir (IDR)": est_ongkir,
            "Waktu Dibuat": pd.Timestamp.now().isoformat(),
        }
    )

frame = pd.DataFrame(rows)
OUTPUT.parent.mkdir(parents=True, exist_ok=True)
with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
    frame.to_excel(writer, sheet_name="Pesanan", index=False)
    sheet = writer.sheets["Pesanan"]
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions

print(f"✓ Sample dataset ({len(frame)} baris) → {OUTPUT}")
