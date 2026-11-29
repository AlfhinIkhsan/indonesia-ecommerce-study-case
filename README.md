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

## Deployment Full-Stack 100% Gratis (Render + Vercel)

Karena Hugging Face Compute Spaces memerlukan akun berbayar, arsitektur ini dirancang **100% GRATIS** menggunakan **Render.com** (Backend API) dan **Vercel** (Frontend Web).

### Langkah 1: Deploy Backend FastAPI ke Render.com (FREE)
1. Buka [dashboard.render.com](https://dashboard.render.com) -> Klik **New +** -> **Web Service**.
2. Hubungkan repository GitHub ini: `AlfhinIkhsan/indonesia-ecommerce-study-case`.
3. Konfigurasi:
   - **Name:** `indonesia-ecommerce-api`
   - **Environment:** `Python 3`
   - **Build Command:** `pip install -e .[api]`
   - **Start Command:** `uvicorn api.main:app --host 0.0.0.0 --port $PORT`
   - **Instance Type:** `Free`
4. Klik **Create Web Service**. Dapatkan URL backend Anda (misal `https://indonesia-ecommerce-api.onrender.com`).

### Langkah 2: Deploy Frontend React ke Vercel (FREE)
1. Buka [vercel.com/new](https://vercel.com/new) -> Impor repository `indonesia-ecommerce-study-case`.
2. Vercel secara otomatis membaca `vercel.json` (`outputDirectory: frontend/dist`).
3. Tambahkan **Environment Variable**:
   - `VITE_API_BASE_URL` = `https://indonesia-ecommerce-api.onrender.com`
4. Klik **Deploy**. Frontend React di Vercel siap digunakan secara publik dan terhubung ke backend Render.
