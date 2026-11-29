# Changelog

## Unreleased

- Mengoreksi status `Dalam Masa Retur` menjadi
  `Diterima (masa pengembalian)` untuk 160 pesanan; nilai status ekspor ikut
  berubah.
- Menambahkan metrik berbayar/kualitas data, penjelasan KPI, dan kontrak API
  untuk celah bulan, batas preview, serta rincian metode pembayaran lainnya.
- Mengganti pemuatan workbook saat import API dengan cache CSV gzip yang
  dapat dibangun ulang dan diuji paritasnya.
- Mengarsipkan implementasi Gradio lama di tag `v1-gradio`; dashboard aktif
  menggunakan React/Vite dan FastAPI.
- Memperketat CORS, batas filter, security headers, aksesibilitas, dan CI.
