# Product Requirements Document — Studi Kasus E-Commerce Indonesia

## Tujuan

Membangun dashboard analitik deskriptif berbasis **Gradio** yang menampilkan
pola pembayaran, status pesanan, retur, distribusi provinsi, dan metode
pembayaran dari dataset latihan e-commerce Indonesia.

## Dataset

| Atribut | Keterangan |
|---------|------------|
| Sumber | [Kaggle — Indonesia E-Commerce Sales](https://www.kaggle.com/datasets/zkyfauzi/indonesia-ecommerce-sales) |
| Lisensi | CC0: Public Domain |
| Jumlah baris | ≈ 18.868 |
| Mata uang | Rupiah (IDR) |
| Karakter | Data sintetis untuk latihan preprocessing |

> **Catatan:** Dataset tidak menyediakan harga modal atau laba. Dashboard
> hanya menampilkan metrik deskriptif berbasis pembayaran.

## Fitur Utama

1. **Validasi dan pembersihan otomatis** — parsing tanggal campuran,
   normalisasi label status pesanan dan metode pembayaran, pengeluaran
   baris invalid.
2. **Filter interaktif** — rentang tanggal, provinsi, kategori produk
   (mendukung multi-kategori comma-separated), dan metode pembayaran.
3. **Kartu KPI** — total pembayaran, jumlah pesanan, pesanan selesai,
   rata-rata pembayaran, unit dipesan, unit retur, rasio pembatalan.
4. **Visualisasi** — tren bulanan (dual-axis), bar chart provinsi dan
   kategori, donut chart metode pembayaran dan status pesanan.
5. **Temuan deskriptif** — paragraf ringkasan otomatis berdasarkan filter.
6. **Laporan kualitas data** — jumlah baris sumber, baris valid, nilai
   kosong, duplikat, dan alasan pengeluaran.
7. **Ekspor Excel** — unduhan workbook berisi ringkasan KPI dan data
   pesanan sesuai filter.

## Batasan

- Kolom laba/margin **tidak tersedia** — tidak disajikan.
- Tidak ada fitur unggah dataset kustom; dataset dimuat dari file bawaan.
- Dashboard bersifat read-only dan tidak menyimpan state pengguna.

## Target Deployment

- **Hugging Face Spaces (Gradio)** — Dashboard analitik cepat dengan SDK Gradio (`python app.py`).
- **Vercel (React Frontend)** + **Hugging Face Spaces Docker (FastAPI Backend)** — Arsitektur terpisah untuk tampilan web modern responsif dengan backend FastAPI serverless/container.

## Persyaratan Non-Fungsional

- Python ≥ 3.10.
- Semua dependensi didefinisikan di `requirements.txt`.
- Tidak memerlukan token atau kredensial.
