---
title: Studi Kasus E-Commerce Indonesia
emoji: 📊
colorFrom: blue
colorTo: green
sdk: gradio
sdk_version: 5.49.1
app_file: app.py
---

# Studi Kasus Pesanan E-Commerce Indonesia

Aplikasi analitik deskriptif untuk mengevaluasi pembayaran, status pesanan, retur, provinsi, dan metode pembayaran dari dataset latihan e-commerce Indonesia.

## Dataset dan sumber

Dashboard otomatis memuat 18.868 baris dataset Indonesia E-Commerce Sales; pengguna tidak
perlu mengunggah dataset. Workbook tersedia di `data/Indonesia_ECommerce_Study_Case.xlsx`.
Dataset diambil dari [Kaggle](https://www.kaggle.com/datasets/zkyfauzi/indonesia-ecommerce-sales)
dengan lisensi CC0: Public Domain.

Dataset ini sintetis untuk latihan preprocessing, bukan transaksi bisnis nyata. Ada nilai
tanggal dan kuantitas yang kosong, label pembayaran yang tidak konsisten, serta tanggal
campuran/invalid. Aplikasi mengecualikan tanggal invalid, menormalkan label, dan menampilkan
jumlah nilai kosong pada bagian kualitas data. Kolom laba tidak tersedia sehingga dashboard
tidak menyajikan metrik laba atau margin.

Untuk mengunduh ulang sumber Kaggle dan membuat workbook:

```bash
python scripts/prepare_indonesia_dataset.py
```

## Jalankan lokal

### 1. Dashboard Gradio (default / Hugging Face Spaces)

```bash
python -m pip install -r requirements.txt
python app.py
```

### 2. Backend FastAPI + Frontend React (opsional)

```bash
python -m pip install -e ".[api]"
cd frontend && npm install && npm run build && cd ..
uvicorn api.main:app --reload
```

Untuk pengembangan frontend terpisah, jalankan `npm run dev` di folder `frontend/` (proxy `/api` ke `http://127.0.0.1:8000`).

### Pengujian dan lint

```bash
python -m pip install -e ".[api,dev]"
ruff check src/ tests/ app.py scripts/ api/
pytest tests/ -v
```

## Fitur

- Validasi schema dan pemeriksaan kualitas data
- Pembersihan tanggal, status pesanan, dan label metode pembayaran
- Filter tanggal, provinsi, kategori produk, dan metode pembayaran
- Tren pembayaran bulanan, retur, pembatalan, rincian provinsi, dan kategori
- Unduhan dataset Excel serta workbook Excel berisi ringkasan KPI dan transaksi sesuai filter

## Hugging Face Spaces

1. Buat Space baru dengan SDK **Gradio**.
2. Upload seluruh isi repository atau push melalui Git.
3. Pastikan `app.py`, `requirements.txt`, dan workbook di folder `data/` tersedia.
4. Buka URL Space dan uji filter, tabel, serta unduhan Excel.

Token dan kredensial tidak disimpan dalam source code.
