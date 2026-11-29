# Studi Kasus Pesanan E-Commerce Indonesia

Dashboard analitik deskriptif untuk dataset latihan Indonesia E-Commerce Sales.
Dashboard React memanggil API FastAPI yang di-host pada project Vercel terpisah.
Dataset sintetis ini untuk pembelajaran, bukan transaksi bisnis nyata.

## Dataset dan pembersihan

Workbook `data/Indonesia_ECommerce_Study_Case.xlsx` berisi 18.868 baris dan
bersumber dari [Kaggle — Indonesia E-Commerce Sales](https://www.kaggle.com/datasets/zkyfauzi/indonesia-ecommerce-sales),
berlisensi CC0. Tanggal pesanan yang kosong dipulihkan dari `Waktu Dibuat`;
36 tanggal yang tetap tidak valid dikeluarkan. Data bersih memiliki 18.832
pesanan dan total pembayaran Rp 959.708.012. Dataset tidak memiliki kolom laba,
sehingga dashboard tidak menampilkan metrik laba atau margin.
Data sumber mencakup 332 pesanan pada Juli 2025; bulan hanya ditandai kosong
jika memang tidak memiliki pesanan pada rentang yang ditampilkan.

Untuk menyiapkan workbook dari sumber:

```powershell
python scripts/prepare_indonesia_dataset.py
```

## Jalankan lokal

Pasang dependensi API dan jalankan FastAPI:

```powershell
python -m pip install -r requirements.txt -r requirements-api.txt
uvicorn api.main:app --reload
```

Di terminal lain, jalankan frontend:

```powershell
cd frontend
npm ci
npm run dev
```

Vite mem-proxy `/api` ke `http://127.0.0.1:8000`. Endpoint health:
`http://127.0.0.1:8000/api/health`.

## Fitur

- Filter rentang tanggal, provinsi, kategori, dan metode pembayaran.
- KPI, grafik bulanan/provinsi/kategori/metode/status, dan rincian data.
- Ekspor Excel dengan seluruh pesanan yang cocok dengan filter yang diterapkan.
- Unduh workbook sumber dan ringkasan kualitas data.

## Pengujian

```powershell
python -m pip install -e ".[api,dev]"
ruff check src/ tests/ app.py scripts/ api/
pytest tests/ -v
cd frontend
npm ci
npm test
npm run build
```

## Deployment Vercel

Frontend dan API harus berada di dua project Vercel yang berbeda. Paket Hobby
ditujukan untuk penggunaan non-komersial; periksa ketentuan Vercel sebelum
deployment.

1. Deploy API dari salinan folder terpisah agar tidak berbenturan dengan
   konfigurasi frontend. Dari root repository, siapkan folder dengan PowerShell:

   ```powershell
   New-Item -ItemType Directory ..\vercel-api -Force
   Copy-Item src, data ..\vercel-api -Recurse
   Copy-Item api ..\vercel-api\backend -Recurse
   Copy-Item requirements-api.txt ..\vercel-api\requirements.txt
   Set-Content ..\vercel-api\index.py "from backend.main import app" -Encoding ascii
   ```

2. Dari `..\vercel-api`, jalankan `npx vercel` untuk membuat project API baru,
   lalu `npx vercel --prod`. Pastikan
   `https://<api-domain>/api/health` mengembalikan
   `{"status":"ok","data_loaded":true}`.
3. Pada project frontend, atur `VITE_API_BASE_URL` ke domain API (tanpa `/api`)
   untuk environment Production dan Preview. Variabel ini dibaca saat build,
   jadi lakukan redeploy setelah perubahan.
4. Deploy frontend dan verifikasi request metadata, dashboard, filter, unduhan
   Excel, serta halaman 404.

Setiap perubahan pada `src/`, `api/`, atau `data/` perlu disalin ulang ke folder
API terpisah dan di-deploy ulang. Deployment Hugging Face dan Gradio tidak
termasuk cakupan arsitektur ini.
