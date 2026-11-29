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

## Hugging Face Spaces & Deployment Vercel

### A. Deploy Gradio App (Hugging Face Spaces - SDK Gradio)

1. Buat Space baru dengan SDK **Gradio**.
2. Push repo ini ke Space.
3. Dashboard akan langsung aktif menggunakan `app.py`.

### B. Deploy Full-Stack (Frontend React di Vercel + Backend FastAPI di Hugging Face Spaces Docker)

#### Langkah 1: Deploy Backend ke Hugging Face Spaces (Docker)
1. Buat Space baru di Hugging Face dengan SDK **Docker** (pilihVisibility **Public**).
2. Upload file backend: `Dockerfile.api` (di-rename menjadi `Dockerfile`), `requirements-api.txt`, `api/`, `src/`, dan `data/`.
3. Setelah build selesai, backend akan berjalan di URL `https://<username>-<space-name>.hf.space`.

#### Langkah 2: Deploy Frontend React ke Vercel
1. Hubungkan repository GitHub ini ke Vercel.
2. Vercel akan membaca `vercel.json` secara otomatis (`outputDirectory: frontend/dist`).
3. Tambahkan Environment Variable di Vercel:
   - `VITE_API_BASE_URL` = `https://<username>-<space-name>.hf.space`
4. Klik **Deploy**. Frontend React akan terhubung langsung ke backend FastAPI di Hugging Face Spaces.
