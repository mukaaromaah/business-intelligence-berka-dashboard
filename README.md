# Business Intelligence Dashboard - Berka Bank Dataset

Tugas Akhir Mata Kuliah Business Intelligence  
Program Studi S1 Teknik Informatika, Universitas Negeri Malang  
Pengembang: Mukaromah dan Sevira

---

## 1. Deskripsi Proyek

Proyek ini bertujuan untuk membangun dashboard Business Intelligence (BI) berbasis web statis (HTML, CSS, dan JavaScript murni tanpa backend aplikasi) yang dapat dipublikasikan ke GitHub Pages. Dashboard ini mengolah dan memvisualisasikan data transaksi perbankan historis dari **Berka Dataset** (bank di Republik Ceko, periode 1993 - 1998).

Cakupan materi BI yang diimplementasikan:
- **Key Performance Question (KPQ) ke Key Performance Indicator (KPI)**: Menjawab kebutuhan informasi strategis manajemen bank.
- **OLTP vs OLAP**: Transformasi dari struktur transaksional relasional menjadi model analitis (OLAP Cube).
- **Extract, Transform, Load (ETL)**: Pembersihan data, standarisasi tanggal, penanganan data yatim (orphan data), dan pengayaan data.
- **Data Warehouse (Star Schema)**: Pemodelan dimensional yang terdiri dari tabel fakta dan dimensi dengan surrogate key.
- **Data Quality and Governance**: Dokumentasi profil kualitas data, isu kelengkapan, konsistensi, validitas, serta audit perbaikan data.
- **Customer Segmentation (RFM)**: Segmentasi rekening berdasarkan Recency, Frequency, dan Monetary.
- **Data Mining / Predictive Modeling**: Klasifikasi risiko gagal bayar pinjaman (loan status) menggunakan Decision Tree.

---

## 2. Kontrak Data (Output ETL di Folder `data/`)

Dashboard membaca data agregasi berukuran ringan secara asinkron (fetch) melalui path relatif:

| Nama File | Format | Deskripsi Isi |
|---|---|---|
| `kpi_summary.json` | JSON | Ringkasan metrik utama: total rekening, klien, transaksi, total uang masuk/keluar, rata-rata saldo, dan persentase pinjaman bermasalah |
| `monthly_trend.csv` | CSV | Tren bulanan: tahun-bulan, jumlah transaksi, volume uang masuk/keluar, dan rata-rata saldo |
| `olap_cube.csv` | CSV | Kubus data OLAP multi-dimensi: tahun, kuartal, wilayah, gender nasabah, tipe transaksi, frekuensi, dan total nominal |
| `rfm_segmen.csv` | CSV | Agregat segmentasi rekening (Champions, Loyal, At-Risk, Low Value / New) beserta metrik rata-rata R, F, M |
| `rfm_sampel.csv` | CSV | Sampel acak sederhana rekening untuk eksplorasi sebaran skor RFM |
| `loan_model.json` | JSON | Hasil evaluasi model Decision Tree: akurasi, confusion matrix, feature importance, dan aturan keputusan (rules) |
| `data_quality.json` | JSON | Laporan dimensi kualitas data sebelum dan sesudah data cleansing |

---

## 3. Pembagian Tugas

Proyek ini mengintegrasikan dua alur kerja utama:

### A. Jalur Data (ETL and Modeling)
- Profiling data mentah dan dokumentasi isu kualitas data (`etl/01_profiling.py`).
- Cleansing data, penanganan format tanggal YYMMDD, penerjemahan kode bahasa Ceko, dan pembuatan Star Schema (`etl/02_star_schema.py`).
- Perhitungan kuantil dan segmentasi rekening RFM (`etl/03_export_dashboard_data.py`).
- Pelatihan model prediktif Decision Tree pinjaman bermasalah (`etl/04_loan_model.py`).
- Ekspor seluruh file agregasi ke folder `data/` sesuai kontrak data.

### B. Jalur Dashboard (Frontend and Visualization)
- Struktur antarmuka web statis responsive (`index.html`, `css/style.css`).
- Logika navigasi 6 halaman utama:
  1. Overview KPI
  2. Eksplorasi OLAP (drill-down, roll-up, slicing)
  3. Segmentasi RFM
  4. Prediksi Pinjaman
  5. Kualitas Data (sebelum vs sesudah cleansing)
  6. Arsitektur BI (arsitektur OLTP, ETL, DW, Star Schema)
- Integrasi visualisasi interaktif menggunakan pustaka Plotly.js via CDN.
- Pengujian lokal dan konfigurasi deployment GitHub Pages pada branch `main`.

---

## 4. Struktur Direktori

```text
berka-dashboard/
├── .gitignore             # Mengabaikan data mentah, warehouse, venv, cache
├── README.md              # Dokumentasi proyek, kontrak data, pembagian tugas
├── index.html             # Halaman utama aplikasi web dashboard
├── berka/                 # Data mentah 8 berkas .asc (diabaikan git)
├── etl/                   # Skrip Python pemrosesan data dan machine learning
├── warehouse/             # Tempat penyimpanan lokal star schema (diabaikan git)
├── data/                  # File agregat JSON & CSV hasil ETL untuk dashboard
├── css/                   # Berkas penataan gaya (CSS)
└── js/                    # Logika interaktivitas dan visualisasi (JavaScript)
```


## 5. Menjalankan Dashboard Lokal

Dashboard sudah menyertakan hasil ETL dalam `data/`. Untuk melihat dashboard, cukup Python 3 dan browser; tidak perlu menjalankan ETL terlebih dahulu.

Jalankan dari direktori utama repository:

```powershell
python -m http.server 8000 --bind 127.0.0.1
```

Buka **http://127.0.0.1:8000**, lalu klik tombol masuk. Form masuk merupakan simulasi peran untuk demonstrasi, bukan autentikasi server. Hentikan server dengan `Ctrl+C`.

Gunakan HTTP, bukan membuka `index.html` melalui `file://`, karena data dimuat dengan `fetch`. Akses internet diperlukan untuk Plotly 2.35.2, Papa Parse 5.4.1, dan Google Fonts melalui CDN. Folder `js/`, `css/`, dan `data/` harus berada bersama `index.html` saat dipublikasikan.

## 6. Sumber dan Persiapan Dataset

Dataset: **Berka / PKDD'99 Financial Dataset**, data transaksi bank di Republik Ceko. Satuan nominal adalah **CZK**.

- [Deskripsi sumber asli PKDD'99](https://sorry.vse.cz/~berka/challenge/pkdd1999/berka.htm).
- [Arsip ZIP sumber asli](https://sorry.vse.cz/~berka/challenge/pkdd1999/data_berka.zip).
- [Salinan publik dataset beserta dokumen deskripsinya](https://github.com/jlacko/berka-dataset). Jika situs asli tidak tersedia, gunakan **Code > Download ZIP** pada salinan ini.

Pada pemeriksaan 4 Desember 2026, halaman salinan publik memuat delapan berkas `.asc`; tautan situs asli tidak berhasil diverifikasi melalui alat penelusuran. Tautan tersebut adalah rujukan pengambilan data, bukan bukti asal berkas yang dipakai pada pelatihan terdahulu. Belum ada checksum atau catatan versi dataset pelatihan lama di repository.

Ekstrak dan letakkan berkas langsung dalam folder `berka/` (jangan menyisakan satu tingkat folder tambahan):

| Berkas | Isi | Jumlah baris yang diharapkan |
|---|---|---:|
| `account.asc` | Rekening | 4.500 |
| `client.asc` | Nasabah | 5.369 |
| `disp.asc` | Hubungan nasabah dan rekening | 5.369 |
| `trans.asc` | Transaksi | 1.056.320 |
| `loan.asc` | Pinjaman | 682 |
| `card.asc` | Kartu | 892 |
| `order.asc` | Perintah pembayaran | 6.471 |
| `district.asc` | Wilayah | 77 |

Berkas asli menggunakan pemisah titik koma. Pertahankan nama dan struktur kolom. `berka/` serta `warehouse/` diabaikan oleh Git; folder `data/` hanya berisi hasil agregasi dan sampel. Untuk pengumpulan dataset di Gclassroom, sertakan dataset mentah secara terpisah beserta tautan sumber yang benar-benar dipakai.

## 7. Dependensi dan Urutan ETL

Gunakan lingkungan virtual Python (disarankan Python 3.11 atau 3.12). Dependensi tercantum di `requirements.txt`: pandas dan NumPy untuk pengolahan, PyArrow untuk Parquet, serta scikit-learn untuk klasifikasi. SQLite memakai pustaka standar Python.

Contoh PowerShell, tanpa perlu mengaktifkan virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe etl/01_profiling.py
.\.venv\Scripts\python.exe etl/02_star_schema.py
.\.venv\Scripts\python.exe etl/03_export_dashboard_data.py
.\.venv\Scripts\python.exe etl/04_loan_model.py
```

Jalankan berurutan dan lanjutkan hanya jika tahap sebelumnya berhasil. Tahap 1 membuat profil kualitas data; tahap 2 membentuk SQLite dan Parquet di `warehouse/`; tahap 3 mengekspor KPI, tren, OLAP, dan RFM; tahap 4 mengekspor model. Proses ini memperbarui berkas dalam `data/`.

Rentang versi dependensi bukan rekaman lingkungan pelatihan lama. Hasil pelatihan ulang dapat berbeda antarversi; simpan hasil `pip freeze` dan sumber dataset saat membuat laporan reproduksi.

## 8. Definisi Metrik dan Batas Interpretasi

- **Rata-rata saldo akhir per rekening:** `rata2_saldo_rekening`, yaitu rata-rata saldo transaksi terakhir setiap rekening (urutan tanggal dan ID transaksi). Nilai ini berbeda dari `total_saldo_akhir`, yang menjumlahkan saldo tersebut. Tren bulanan merata-ratakan rekening yang memiliki transaksi pada bulan terkait.
- **RFM:** unit analisis adalah rekening (`account_key`), bukan nasabah unik. Jendela 1 Januari sampai 31 Desember 1998, dengan tanggal acuan 31 Desember 1998. Transaksi otomatis `UROK`, `SLUZBY`, dan `SANKC. UROK` dikeluarkan. Monetary menjumlahkan nominal masuk dan keluar non-otomatis, bukan saldo atau pendapatan bank. Data saat ini mencakup 4.492 rekening; diagram sebaran memakai 1.500 sampel acak sederhana (`random_state=42`). Kolom agregat adalah `n_rekening` dan `persen_rekening`. Delapan rekening lain tidak masuk kelompok transaksi yang memenuhi filter RFM.
- **Simulator pinjaman:** `js/analytics.js` mengevaluasi aturan dalam `data/loan_model.json`; tidak ada ambang atau skor risiko manual. Input mencakup saldo minimum 3 bulan, frekuensi transaksi, angsuran, gaji wilayah, rata-rata saldo 3 bulan, dan saldo minimum seluruh riwayat sebelum pengajuan. Indikator saldo negatif diturunkan dari saldo minimum riwayat; rasio angsuran/gaji dibulatkan empat desimal mengikuti ETL. Gaji wilayah bukan penghasilan individu.
- **Presisi model:** JSON lama hanya memiliki teks `jalur_kondisi` dengan ambang dua desimal dan skor empat desimal. Dashboard mendukung format ini dan mengungkapkan keterbatasan hasil dekat ambang. Ekspor baru dari tahap 4 menyertakan `kondisi` numerik, skor tanpa pembulatan, dan `presisi_aturan: "full"`. Evaluator memakai nilai float32 seperti input DecisionTree untuk format baru. Model belum dilatih ulang dalam perbaikan ini karena data mentah dan warehouse tidak tersedia.
- **Skor model:** nilai daun berasal dari model dengan `class_weight="balanced"`; skor tersebut belum dikalibrasi sebagai probabilitas gagal bayar. Label B/D berarti pinjaman bermasalah, sedangkan A/C lancar sesuai definisi proyek.
- **Penyelesaian cleansing:** jumlah isu dengan hasil pasca-cleansing numerik dan status selesai dibagi jumlah isu awal, bukan seluruh pemeriksaan. Isu awal ditandai `status="isu"` atau jumlah sebelum lebih dari nol. Status selesai mencakup `Selesai dibersihkan`/`Lolos validasi` dengan jumlah sesudah nol, serta `Dipertahankan sah`. Nilai sesudah `null` tidak dianggap nol atau selesai. Tidak ada isu ditampilkan sebagai `Tidak ada isu`. Angka ini berasal dari catatan audit JSON; bukan pengukuran ulang dataset atau klaim semua nilai kosong sudah dipulihkan. Sebagian hasil audit pasca-cleansing masih diisi melalui pemetaan dalam tahap 2.

## 9. Pemeriksaan Perubahan

Node.js diperlukan hanya untuk pengujian logika, bukan untuk menjalankan dashboard:

```powershell
node --check js/app.js
node --check js/analytics.js
node --test tests/analytics.test.js
```

Pengujian mencakup seluruh daun model tersimpan, batas keputusan, aturan numerik baru, input/kontrak model tidak valid, serta progres cleansing lengkap, parsial, dan tanpa isu. Pemeriksaan ini tidak menggantikan pelatihan ulang atau pengujian tampilan di browser.
