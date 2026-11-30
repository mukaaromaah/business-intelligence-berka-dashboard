"""
Modul bersama untuk seluruh skrip ETL: path, pembaca berkas mentah, konversi tanggal,
dan kamus terjemahan kode bahasa Ceko ke Bahasa Indonesia.
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "berka"          # data mentah (tidak di-commit)
WH = ROOT / "warehouse"       # star schema lokal (tidak di-commit)
DATA = ROOT / "data"          # file agregat untuk dashboard (di-commit)

# Tanggal acuan umur (keputusan: umur per akhir periode data)
TANGGAL_ACUAN_UMUR = pd.Timestamp("1998-12-31")

# Transaksi otomatis bank (diabaikan dalam RFM)
K_SYMBOL_OTOMATIS = {"UROK", "SLUZBY", "SANKC. UROK"}

# ---------------------------------------------------------------------------
# Kamus terjemahan
# ---------------------------------------------------------------------------
FREKUENSI = {
    "POPLATEK MESICNE": "Bulanan",
    "POPLATEK TYDNE": "Mingguan",
    "POPLATEK PO OBRATU": "Setelah Transaksi",
}

# Arah transaksi: VYBER (penarikan tunai) termasuk uang keluar
ARAH = {"PRIJEM": "Masuk", "VYDAJ": "Keluar", "VYBER": "Keluar"}

OPERASI = {
    "VKLAD": "Setoran Tunai",
    "PREVOD Z UCTU": "Transfer Masuk",
    "VYBER": "Penarikan Tunai",
    "PREVOD NA UCET": "Transfer Keluar",
    "VYBER KARTOU": "Penarikan Kartu Kredit",
    "": "Tidak Diketahui",
}

K_SYMBOL = {
    "POJISTNE": "Asuransi",
    "SLUZBY": "Biaya Layanan",
    "UROK": "Bunga Simpanan",
    "SANKC. UROK": "Bunga Denda",
    "SIPO": "Pembayaran Rumah Tangga",
    "DUCHOD": "Pensiun",
    "UVER": "Angsuran Pinjaman",
    "LEASING": "Leasing",
}

STATUS_PINJAMAN = {
    "A": "Selesai, Lunas",
    "B": "Selesai, Tidak Lunas",
    "C": "Berjalan, Lancar",
    "D": "Berjalan, Menunggak",
}
STATUS_BERMASALAH = {"B", "D"}

WILAYAH = {
    "Prague": "Praha",
    "central Bohemia": "Bohemia Tengah",
    "south Bohemia": "Bohemia Selatan",
    "west Bohemia": "Bohemia Barat",
    "north Bohemia": "Bohemia Utara",
    "east Bohemia": "Bohemia Timur",
    "south Moravia": "Moravia Selatan",
    "north Moravia": "Moravia Utara",
}

JENIS_KARTU = {"junior": "Junior", "classic": "Classic", "gold": "Gold"}

NAMA_BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
              "Agustus", "September", "Oktober", "November", "Desember"]
NAMA_HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]

BATAS_UMUR = [-1, 17, 24, 34, 44, 54, 64, 200]
LABEL_UMUR = ["<18", "18-24", "25-34", "35-44", "45-54", "55-64", "65+"]


# ---------------------------------------------------------------------------
# Fungsi bantu
# ---------------------------------------------------------------------------
def baca(nama: str) -> pd.DataFrame:
    """Baca berkas .asc apa adanya: semua kolom string, tanpa konversi NA otomatis."""
    opsi = dict(sep=";", dtype=str, keep_default_na=False, na_filter=False)
    try:
        return pd.read_csv(RAW / f"{nama}.asc", encoding="utf-8", **opsi)
    except UnicodeDecodeError:
        return pd.read_csv(RAW / f"{nama}.asc", encoding="cp1250", **opsi)


def kosong(s: pd.Series) -> pd.Series:
    """True jika nilai kosong atau hanya berisi spasi."""
    return s.str.strip() == ""


def ke_angka(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s.str.strip(), errors="coerce")


def parse_yymmdd(s: pd.Series) -> pd.Series:
    """YYMMDD (abad 1900-an) menjadi datetime. Nilai tidak valid menjadi NaT."""
    return pd.to_datetime("19" + s.str.strip().str.slice(0, 6), format="%Y%m%d", errors="coerce")


def date_key(tgl: pd.Series) -> pd.Series:
    """Tanggal menjadi surrogate key YYYYMMDD (int); NaT menjadi -1."""
    return tgl.dt.strftime("%Y%m%d").fillna("-1").astype(int)


def kelompok_umur(umur: pd.Series) -> pd.Series:
    return pd.cut(umur, bins=BATAS_UMUR, labels=LABEL_UMUR).astype(str).replace("nan", "Unknown")
