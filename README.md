# Dashboard Studi Kasus E-Commerce Indonesia

Dashboard React dan API FastAPI untuk analisis deskriptif dataset latihan
Indonesia E-Commerce Sales. Data bersifat sintetis dan tidak menggambarkan
transaksi bisnis nyata. Dataset tidak memiliki informasi laba atau modal, jadi
dashboard tidak menyajikan metrik laba maupun margin.

## Dataset dan cache

Workbook sumber berisi 18.868 baris. Pembersihan menghasilkan 18.832 pesanan
valid, total pembayaran Rp 959.708.012, 36 baris yang dikeluarkan, serta 160
pesanan berstatus `Diterima (masa pengembalian)`. Cache API berupa CSV gzip dan
laporan kualitas tersimpan di `data/cleaned_sales.csv.gz` dan
`data/cleaned_sales_quality.json`. Workbook asli tetap dipakai untuk unduhan
sumber.

Setelah workbook berubah, bangun ulang cache dari root repository:

```powershell
python -m scripts.build_clean_data
```

Tes paritas membandingkan cache dengan hasil langsung dari workbook agar
perubahan pada aturan pembersihan tidak membuat API menyajikan data yang usang.

## Jalankan lokal

```powershell
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m uvicorn api.main:app --reload
```

Di terminal lain:

```powershell
cd frontend
npm ci
npm run dev
```

Vite meneruskan permintaan `/api` ke `http://127.0.0.1:8000`. Endpoint health
adalah `http://127.0.0.1:8000/api/health`. Untuk menjalankan build frontend
statis melalui API lokal, jalankan `npm run build` sebelum Uvicorn.

## Fitur

- Filter tanggal, provinsi, kategori produk, dan metode pembayaran.
- KPI dengan definisi yang jelas, temuan deskriptif, dan laporan kualitas data.
- Grafik bulanan, provinsi, kategori, metode pembayaran, dan status pesanan.
- Tabel data alternatif untuk grafik, ekspor Excel, dan unduhan workbook sumber.
- Preview tabel dibatasi hingga 200 pesanan terbaru; unduhan Excel berisi seluruh
  pesanan yang cocok dengan filter.

## Validasi

```powershell
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m scripts.build_clean_data
ruff check src/ tests/ scripts/ api/ index.py
pytest tests/ -v
cd frontend
npm ci
npm run lint
npm test
npm run build
npm run check:bundle
npx playwright install chromium
npm run test:e2e
```

CI menjalankan matriks Python 3.10, 3.11, dan 3.12; tes frontend; Playwright
dengan API lokal dan Chromium; serta Lighthouse. Tes axe memeriksa tampilan
utama pada desktop. Pemeriksaan NVDA/VoiceOver dan pratinjau tautan pada
aplikasi pesan tetap merupakan validasi manual sebelum rilis.

## Deployment Vercel Hobby

Arsitektur yang dipilih adalah **dua project Vercel yang terhubung ke repository
yang sama**, tanpa salinan API atau langkah build manual. Ini mengikuti panduan
resmi Vercel untuk deployment monorepo dan FastAPI:

- [Monorepos dan Root Directory](https://vercel.com/docs/monorepos)
- [FastAPI di Vercel](https://vercel.com/docs/frameworks/backend/fastapi)
- [Python runtime](https://vercel.com/docs/functions/runtimes/python)

### Project frontend

1. Import repository sebagai project Vercel.
2. Atur **Root Directory** ke `frontend` dan framework preset ke Vite.
3. Tetapkan `VITE_API_BASE_URL` pada environment Production dan Preview ke base
   URL project API, tanpa akhiran `/api`.
4. Deploy. Konfigurasi security headers berada di `frontend/vercel.json`.

### Project API

1. Import repository yang sama sebagai project kedua.
2. Atur **Root Directory** ke root repository (`.`) dan pilih preset FastAPI.
   `index.py` adalah entrypoint ASGI; dependensi runtime ada di
   `requirements.txt`.
3. Atur `ALLOWED_ORIGINS` secara terpisah pada environment Production dan
   Preview. Isinya daftar origin frontend yang tepat, dipisahkan koma, tanpa
   wildcard atau slash akhir. Tambahkan alias Preview yang stabil dan hapus
   alias lama saat tidak digunakan.
4. Deploy; tidak perlu menyalin `api/`, `src/`, atau `data/` ke folder terpisah.

Jalankan smoke test setelah kedua deployment selesai:

```powershell
python -m scripts.smoke_test_deployment `
  --api-url https://<api-domain> `
  --frontend-url https://<frontend-domain>
```

Script memeriksa `/api/health`, `/api/metadata`, halaman utama, dan bahwa URL
frontend yang tidak dikenal menghasilkan HTTP 404. Deployment Vercel tidak
dijalankan otomatis dari repository ini; jalankan smoke test setelah Preview
atau Production dibuat.

Dataset API bersifat publik dan read-only. Request filter dibatasi jumlah serta
panjang nilainya, dan unduhan filter default di-cache per proses. Rate limit
berbasis memori tidak diterapkan: fungsi serverless dapat berjalan di banyak
instance, sehingga batas per proses tidak konsisten. Sebelum membuka pemakaian
lebih luas, gunakan pembatasan di edge/WAF atau penyimpanan rate limit bersama.
Periksa juga ketentuan penggunaan Hobby Vercel untuk deployment Anda.

## Batas ukuran bundle

Bundle JavaScript production saat ini dibandingkan dengan baseline production
sebelum perbaikan, 198.275 byte gzip. CI menggagalkan build jika ukuran total
melebihi baseline tersebut sebesar lebih dari 10%.
