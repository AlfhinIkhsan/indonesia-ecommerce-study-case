# PRD Final — Dashboard Studi Kasus E-Commerce Indonesia

## Tujuan dan batasan

Menyediakan dashboard analitik deskriptif berbasis React/Vite dan FastAPI untuk
dataset latihan Indonesia E-Commerce Sales. Dataset sintetis ini berisi
18.868 baris sumber dan 18.832 pesanan valid dengan total pembayaran
Rp 959.708.012. Dashboard tidak menghitung laba atau margin karena data modal
tidak tersedia, tidak menerima unggahan dataset, dan tidak menyimpan state
pengguna.

## Kebutuhan rilis

### P0 — Akurasi dan perilaku utama

1. **Retry dan error** — ulangi permintaan terakhir dengan filter yang sama;
   gunakan pesan Indonesia untuk kegagalan jaringan, HTTP 503, dan HTTP 5xx.
   HTTP 400 menampilkan detail API. Validasi rentang tanggal tampil di dekat
   input, ditautkan dengan `aria-describedby`, dan menonaktifkan tombol Terapkan.
2. **Celah bulan** — API menyediakan `missing_months` dari data hasil filter.
   UI memformat bulan dengan locale Indonesia dan menjelaskan bahwa bulan itu
   memang kosong pada dataset sumber; tidak ada tanggal yang di-hardcode.
3. **Sumbu adaptif** — sumbu pembayaran menampilkan satuan rb/jt/miliar sesuai
   besar nilai. Sumbu jumlah pesanan hanya menampilkan bilangan bulat.
4. **Batas preview** — API menyatakan batas 200 baris. UI menyebut jumlah
   pesanan terbaru yang ditampilkan dan menyediakan unduhan lengkap.

### P1 — Kualitas, aksesibilitas, dan performa

5. **Loading** — tampilkan skeleton saat muat awal dan indikator refetch tanpa
   menghapus hasil sebelumnya; umumkan status loading satu kali per permintaan.
6. **Format angka** — semua angka pada insight menggunakan format Indonesia.
7. **Status pesanan** — ganti label yang keliru menjadi
   `Diterima (masa pengembalian)` dan pertahankan jumlah 160 pesanan.
8. **WCAG 2.2 AA** — landmark main, skip link, focus ring, dukungan reduced
   motion, kontras yang memadai, kontrol berlabel, grafik bernama dan tabel
   alternatif yang dapat diakses keyboard.
9. **Definisi KPI** — jelaskan perhitungan setiap KPI; tampilkan pesanan
   berbayar, pesanan bernilai Rp 0, dan baris dengan jumlah item kosong sesuai
   filter.
10. **Cold start** — buat cache CSV gzip melalui skrip build, uji paritas dengan
    workbook, cache hasil GET statis, dan ukur waktu import API.

### P2 — Hardening dan proses rilis

11. **Grafik** — label bulan Indonesia, sumbu berjudul dan berwarna sesuai
    seri, persentase pada tooltip/legenda, serta rincian metode pada irisan
    `Lainnya`.
12. **Keamanan** — batasi CORS dengan `ALLOWED_ORIGINS`; izinkan metode
    `GET`, `HEAD`, dan `OPTIONS`; batasi ukuran filter; pasang security headers.
    CSP mulai dalam mode report-only. Ekspor default boleh memakai cache
    proses; rate limit serverless harus menggunakan layanan bersama bila
    diperlukan.
13. **SEO** — canonical URL, Open Graph/Twitter image 1200×630, theme color,
    deskripsi, dan pesan noscript Bahasa Indonesia.
14. **Penghapusan legacy** — arsipkan versi Gradio dengan tag `v1-gradio`, lalu
    hapus aplikasi, visualisasi, generator data, tes, dependensi, dan referensi
    dokumentasi Gradio yang tidak lagi dipakai.
15. **CI** — Ruff dan pytest pada Python 3.10–3.12 termasuk 3.11; ESLint dengan
    aturan React Hooks dan JSX accessibility; Vitest minimal 20 tes; Playwright
    dengan API nyata lokal, axe, viewport 360 px, dan Lighthouse. Ukuran JS
    gzip dijaga maksimal 110% dari baseline.
16. **Deployment** — dua project Vercel berbasis repository yang sama:
    frontend memakai Root Directory `frontend`, API memakai root repository
    dengan `index.py`. Sertakan smoke test health, metadata, halaman utama,
    dan 404; tidak ada salinan manual.

## Kontrak API tambahan

- `/api/dashboard`: `missing_months`, `preview_limit`, `others_breakdown`,
  `kpis.paid_orders`, `quality.zero_payment_orders`, dan
  `quality.missing_item_rows`.
- Format error tetap `{ "detail": "..." }`.
- Filter ekspor mempertahankan seluruh baris yang cocok; preview tidak
  membatasi isi workbook.
- Label status pada API dan ekspor menggunakan
  `Diterima (masa pengembalian)`.

## Kriteria verifikasi rilis

- Nilai dataset: 18.868 baris sumber, 18.832 valid, Rp 959.708.012 pembayaran,
  2.623 pesanan Rp 0, 282 pesanan tanpa jumlah item.
- Bulan kosong default: Desember 2024 dan Juli 2025; bulan kosong berubah
  mengikuti filter.
- Import API lokal tidak lebih dari satu detik; tes paritas cache lulus.
- axe tidak menemukan pelanggaran pada state utama; Lighthouse target minimum
  Accessibility 95, Best Practices 95, dan SEO 90.
- Smoke test lulus pada deployment Preview sebelum promosi ke Production.

Kinerja p95 produksi ditetapkan setelah baseline diukur. Verifikasi manual
pembaca layar, pratinjau tautan, security headers publik, dan syarat paket
Hobby dilakukan sebelum rilis.
