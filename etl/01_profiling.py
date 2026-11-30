"""
Tahap 1: Profiling Data Mentah Berka Dataset
Tugas Akhir Business Intelligence (S1 Teknik Informatika, Universitas Negeri Malang)
Pengembang: Mukaromah dan Sevira

Input : berka/*.asc (8 berkas, pemisah titik koma)
Output:
  - warehouse/profiling_report.json  (laporan rinci per kolom, lokal, tidak di-commit)
  - data/data_quality.json           (draf isu kualitas data untuk halaman dashboard)

Jalankan dari root proyek:
  python etl/01_profiling.py

Skrip ini hanya MEMBACA dan MENGUKUR, tidak mengubah data.
Kolom "jumlah_sesudah" sengaja bernilai null dan diisi oleh Tahap 2 (cleansing).
"""
import json
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "berka"
OUT_WH = ROOT / "warehouse"
OUT_DATA = ROOT / "data"

TABEL = ["account", "client", "disp", "trans", "loan", "card", "order", "district"]

# Ukuran yang diharapkan (dari brief proyek) untuk rekonsiliasi jumlah baris
UKURAN_HARAPAN = {
    "account": (4500, 4), "client": (5369, 3), "disp": (5369, 4), "trans": (1056320, 10),
    "loan": (682, 7), "card": (892, 4), "order": (6471, 6), "district": (77, 16),
}

PK = {
    "account": "account_id", "client": "client_id", "disp": "disp_id", "trans": "trans_id",
    "loan": "loan_id", "card": "card_id", "order": "order_id", "district": "A1",
}

# Kolom yang seharusnya numerik
KOLOM_NUMERIK = {
    "account": ["account_id", "district_id", "date"],
    "client": ["client_id", "birth_number", "district_id"],
    "disp": ["disp_id", "client_id", "account_id"],
    "trans": ["trans_id", "account_id", "date", "amount", "balance"],
    "loan": ["loan_id", "account_id", "date", "amount", "duration", "payments"],
    "card": ["card_id", "disp_id"],
    "order": ["order_id", "account_id", "amount"],
    "district": ["A1"] + [f"A{i}" for i in range(4, 17)],
}

# Kolom kategorikal yang frekuensi nilainya dicatat lengkap
KOLOM_KATEGORI = {
    "account": ["frequency"],
    "disp": ["type"],
    "trans": ["type", "operation", "k_symbol"],
    "loan": ["status", "duration"],
    "card": ["type"],
    "order": ["k_symbol"],
    "district": ["A3"],
}

# Relasi foreign key: (tabel_anak, kolom_anak, tabel_induk, kolom_induk)
FK = [
    ("account", "district_id", "district", "A1"),
    ("client", "district_id", "district", "A1"),
    ("disp", "client_id", "client", "client_id"),
    ("disp", "account_id", "account", "account_id"),
    ("trans", "account_id", "account", "account_id"),
    ("loan", "account_id", "account", "account_id"),
    ("order", "account_id", "account", "account_id"),
    ("card", "disp_id", "disp", "disp_id"),
]

# Kolom berisi kode bahasa Ceko yang nanti diterjemahkan
KOLOM_KODE_CEKO = [
    ("account", "frequency"), ("trans", "type"), ("trans", "operation"),
    ("trans", "k_symbol"), ("order", "k_symbol"), ("loan", "status"),
]

PENANGANAN_KOSONG = {
    ("trans", "k_symbol"): "Isi label 'Tidak Diketahui' (baris tidak dihapus, nominal tetap dihitung)",
    ("trans", "operation"): "Isi label 'Tidak Diketahui' (sebagian besar adalah bunga/biaya otomatis bank)",
    ("trans", "bank"): "Wajar kosong untuk transaksi bukan antar bank; isi 'Tidak Ada'",
    ("trans", "account"): "Wajar kosong untuk transaksi bukan antar bank; isi 'Tidak Ada'",
    ("order", "k_symbol"): "Isi label 'Lainnya'",
}


# ---------------------------------------------------------------------------
# Fungsi bantu
# ---------------------------------------------------------------------------
def baca(nama: str) -> pd.DataFrame:
    """Baca berkas .asc apa adanya: semua kolom string, tanpa konversi NA otomatis,
    supaya string kosong "" dan spasi " " bisa dibedakan."""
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


def ke_json(o):
    """Konversi tipe numpy/pandas agar bisa ditulis ke JSON."""
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.strftime("%Y-%m-%d")
    if hasattr(o, "item"):
        return o.item()
    raise TypeError(f"Tipe tidak dikenali: {type(o)}")


# ---------------------------------------------------------------------------
# 1. Baca semua tabel
# ---------------------------------------------------------------------------
print("=== MULAI PROFILING DATA MENTAH ===")
df = {t: baca(t) for t in TABEL}
isu = []


def catat(tabel, kolom, teks, dimensi, jumlah, total, penanganan, contoh=None):
    """Tambahkan satu baris pemeriksaan ke daftar isu (status 'lolos' jika jumlah 0)."""
    jumlah = int(jumlah)
    isu.append({
        "id": f"DQ{len(isu) + 1:02d}",
        "tabel": tabel,
        "kolom": kolom,
        "isu": teks,
        "dimensi": dimensi,
        "total_baris": int(total),
        "jumlah_sebelum": jumlah,
        "persen_sebelum": round(100.0 * jumlah / total, 4) if total else 0.0,
        "jumlah_sesudah": None,
        "status": "isu" if jumlah > 0 else "lolos",
        "penanganan": penanganan if jumlah > 0 else "Tidak perlu tindakan",
        "contoh": contoh or [],
    })


# ---------------------------------------------------------------------------
# 2. Profil umum per tabel dan per kolom
# ---------------------------------------------------------------------------
laporan = {"dibuat": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "tabel": {}}
for t in TABEL:
    d = df[t]
    info = {
        "baris": len(d),
        "kolom": d.shape[1],
        "sesuai_harapan": (len(d), d.shape[1]) == UKURAN_HARAPAN[t],
        "daftar_kolom": {},
    }
    for c in d.columns:
        s = d[c]
        prof = {
            "n_kosong": int((s == "").sum()),
            "n_hanya_spasi": int(((s != "") & kosong(s)).sum()),
            "n_unik": int(s.nunique()),
        }
        if c in KOLOM_NUMERIK.get(t, []):
            angka = ke_angka(s)
            gagal = (~kosong(s)) & angka.isna()
            prof["n_non_numerik"] = int(gagal.sum())
            prof["contoh_non_numerik"] = s[gagal].unique()[:5].tolist()
            if angka.notna().any():
                prof["min"] = float(angka.min())
                prof["max"] = float(angka.max())
        if c in KOLOM_KATEGORI.get(t, []):
            prof["frekuensi_nilai"] = s.value_counts().to_dict()
        info["daftar_kolom"][c] = prof
    laporan["tabel"][t] = info

# ---------------------------------------------------------------------------
# 3. Pemeriksaan kualitas data
# ---------------------------------------------------------------------------

# 3a. Keunikan primary key
for t, k in PK.items():
    catat(t, k, "Duplikasi primary key", "Keunikan", df[t][k].duplicated().sum(), len(df[t]),
          "Hapus duplikat")

# 3b. Kelengkapan per kolom
for t in TABEL:
    for c in df[t].columns:
        n = kosong(df[t][c]).sum()
        if n > 0:
            catat(t, c, "Nilai kosong atau hanya spasi", "Kelengkapan", n, len(df[t]),
                  PENANGANAN_KOSONG.get((t, c), "Isi label 'Tidak Diketahui'"))

# 3c. Konsistensi representasi kosong: spasi tunggal vs string kosong
for t in ["trans", "order"]:
    s = df[t]["k_symbol"]
    catat(t, "k_symbol", "Nilai kosong ditulis sebagai spasi ' ' (berbeda dengan string kosong)",
          "Konsistensi", ((s != "") & kosong(s)).sum(), len(s),
          "Samakan representasi kosong sebelum diberi label")

# 3d. Validitas domain trans.type
s = df["trans"]["type"]
luar = ~s.isin(["PRIJEM", "VYDAJ"])
catat("trans", "type", "Nilai di luar domain PRIJEM (masuk) / VYDAJ (keluar)", "Validitas",
      luar.sum(), len(s), "Standarisasi: VYBER (penarikan tunai) dipetakan ke arah 'Keluar'",
      contoh=[f"{k}: {v}" for k, v in s[luar].value_counts().items()])

# 3e. Validitas kolom numerik yang berisi teks (misal '?' pada district A12/A15)
for t in TABEL:
    for c in KOLOM_NUMERIK[t]:
        s = df[t][c]
        gagal = (~kosong(s)) & ke_angka(s).isna()
        if gagal.any():
            pen = ("Imputasi (keputusan Tahap 2)" if t == "district" else "Tinjau")
            catat(t, c, "Kolom numerik berisi nilai non-numerik", "Validitas", gagal.sum(), len(s), pen,
                  contoh=[f"{t}.A1={a}: '{v}'" for a, v in df[t].loc[gagal, ["A1", c]].values]
                  if t == "district" else s[gagal].unique()[:5].tolist())

# 3f. Validitas tanggal YYMMDD dan rentang 1993 sampai 1998
for t in ["account", "trans", "loan"]:
    tgl = parse_yymmdd(df[t]["date"])
    catat(t, "date", "Tanggal YYMMDD tidak valid", "Validitas", tgl.isna().sum(), len(tgl),
          "Tinjau")
    catat(t, "date", "Tanggal di luar rentang 1993 sampai 1998", "Validitas",
          ((tgl < "1993-01-01") | (tgl > "1998-12-31")).sum(), len(tgl), "Tinjau")
    laporan["tabel"][t]["daftar_kolom"]["date"]["rentang"] = [tgl.min(), tgl.max()]

# Format tanggal 2 digit tahun berlaku untuk seluruh tabel bertanggal
n_tanggal = len(df["account"]) + len(df["trans"]) + len(df["loan"]) + len(df["card"])
catat("account, trans, loan, card", "date / issued",
      "Tanggal disimpan sebagai angka YYMMDD (tahun 2 digit), bukan tipe tanggal", "Konsistensi",
      n_tanggal, n_tanggal, "Konversi ke tanggal ISO YYYY-MM-DD (abad 1900) lalu petakan ke dim_date")

# 3g. card.issued memuat komponen jam
s = df["card"]["issued"]
pola = s.str.match(r"^\d{6} 00:00:00$")
catat("card", "issued", "Tanggal memuat komponen jam '00:00:00' (format beda dengan tabel lain)",
      "Konsistensi", pola.sum(), len(s), "Ambil 6 digit pertama lalu konversi ke tanggal",
      contoh=s.head(3).tolist())
catat("card", "issued", "Nilai issued tidak sesuai pola 'YYMMDD 00:00:00'", "Validitas",
      (~pola).sum(), len(s), "Tinjau", contoh=s[~pola].head(5).tolist())
tgl_card = parse_yymmdd(s)
laporan["tabel"]["card"]["daftar_kolom"]["issued"]["rentang"] = [tgl_card.min(), tgl_card.max()]

# 3h. client.birth_number: tanggal lahir + gender (bulan + 50 untuk perempuan)
bn = df["client"]["birth_number"].str.strip().str.zfill(6)
bulan = ke_angka(bn.str.slice(2, 4))
perempuan = bulan > 50
bulan_asli = bulan.where(~perempuan, bulan - 50).astype("Int64").astype(str).str.zfill(2)
tgl_lahir = pd.to_datetime("19" + bn.str.slice(0, 2) + bulan_asli + bn.str.slice(4, 6),
                           format="%Y%m%d", errors="coerce")
catat("client", "birth_number",
      "Satu kolom menyimpan dua atribut: tanggal lahir dan gender (bulan +50 untuk perempuan)",
      "Keterpahaman", len(bn), len(bn),
      "Pecah menjadi tanggal_lahir dan gender, lalu turunkan kelompok umur",
      contoh=[f"perempuan: {int(perempuan.sum())}", f"laki-laki: {int((~perempuan).sum())}"])
catat("client", "birth_number", "birth_number tidak bisa didekode menjadi tanggal valid", "Validitas",
      tgl_lahir.isna().sum(), len(bn), "Tinjau")
kol_bn = laporan["tabel"]["client"]["daftar_kolom"]["birth_number"]
kol_bn.update({"rentang_tanggal_lahir": [tgl_lahir.min(), tgl_lahir.max()],
               "n_perempuan": int(perempuan.sum()), "n_laki_laki": int((~perempuan).sum())})

# 3i. Integritas referensial, dihitung per relasi
for anak, kol, induk, pkol in FK:
    s = df[anak][kol].str.strip()
    yatim = ~s.isin(set(df[induk][pkol].str.strip()))
    catat(anak, kol, f"Data yatim: {anak}.{kol} tidak ditemukan di {induk}.{pkol}",
          "Integritas Referensial", yatim.sum(), len(s),
          "Arahkan ke baris 'Unknown' (surrogate key -1) di dimensi",
          contoh=s[yatim].unique()[:5].tolist())

# 3j. Setiap rekening seharusnya punya tepat satu OWNER
disp = df["disp"]
owner = disp[disp["type"] == "OWNER"].groupby("account_id").size()
akun = df["account"]["account_id"]
catat("disp", "type", "Rekening tanpa pemilik (OWNER)", "Integritas Referensial",
      (~akun.isin(owner.index)).sum(), len(akun), "Atribut pemilik di dim_account diisi 'Unknown'")
catat("disp", "type", "Rekening dengan lebih dari satu OWNER", "Keunikan",
      (owner > 1).sum(), len(akun), "Pilih pemilik dengan disp_id terkecil")

# 3k. Kartu untuk DISPONENT (informasi)
card_disp = df["card"].merge(disp.rename(columns={"type": "disp_type"}), on="disp_id", how="left")
catat("card", "disp_id", "Kartu diterbitkan untuk DISPONENT (bukan pemilik)", "Konsistensi",
      (card_disp["disp_type"] == "DISPONENT").sum(), len(card_disp), "Informasi saja, tidak diubah")

# 3l. Nominal dan saldo
tr = df["trans"]
catat("trans", "amount", "Nominal transaksi nol atau negatif", "Validitas",
      (ke_angka(tr["amount"]) <= 0).sum(), len(tr), "Dipertahankan; tidak memengaruhi total")
catat("trans", "balance", "Saldo setelah transaksi bernilai negatif (cerukan/overdraft)", "Akurasi",
      (ke_angka(tr["balance"]) < 0).sum(), len(tr),
      "Dipertahankan (cerukan sah), tidak dihapus; dipakai sebagai fitur risiko")
od = df["order"]
catat("order", "amount", "Nominal order nol atau negatif", "Validitas",
      (ke_angka(od["amount"]) <= 0).sum(), len(od), "Tinjau")

# 3m. Konsistensi pinjaman: amount kira-kira = duration x payments
ln = df["loan"]
selisih = (ke_angka(ln["amount"]) - ke_angka(ln["duration"]) * ke_angka(ln["payments"])).abs()
catat("loan", "amount", "amount tidak sama dengan duration x payments (toleransi 1)", "Konsistensi",
      (selisih > 1).sum(), len(ln), "Informasi saja; amount dipakai sebagai nilai resmi")

# 3n. Kolom bank dan account mitra harus terisi berpasangan
catat("trans", "bank, account", "Kolom bank dan account mitra tidak terisi berpasangan", "Konsistensi",
      (kosong(tr["bank"]) != kosong(tr["account"])).sum(), len(tr),
      "Diisi 'Tidak Ada' pada yang kosong; tidak memengaruhi analisis")

# 3o. Konsistensi waktu: kejadian sebelum rekening dibuka
buka = df["account"].assign(tgl_buka=parse_yymmdd(df["account"]["date"]))[["account_id", "tgl_buka"]]
for t in ["trans", "loan"]:
    m = df[t][["account_id", "date"]].merge(buka, on="account_id", how="left")
    catat(t, "date", "Tanggal kejadian lebih awal dari tanggal pembukaan rekening", "Konsistensi",
          (parse_yymmdd(m["date"]) < m["tgl_buka"]).sum(), len(m), "Tinjau")
m = card_disp.merge(buka, on="account_id", how="left")
catat("card", "issued", "Kartu terbit sebelum rekening dibuka", "Konsistensi",
      (parse_yymmdd(m["issued"]) < m["tgl_buka"]).sum(), len(m), "Tinjau")

# 3p. Keterpahaman: kode bahasa Ceko
for t, c in KOLOM_KODE_CEKO:
    s = df[t][c]
    terisi = ~kosong(s)
    catat(t, c, "Nilai berupa kode bahasa Ceko, sulit dipahami pengguna", "Keterpahaman",
          terisi.sum(), len(s), "Terjemahkan ke Bahasa Indonesia melalui tabel pemetaan",
          contoh=sorted(s[terisi].unique().tolist()))

# ---------------------------------------------------------------------------
# 4. Distribusi status pinjaman (informasi untuk Tahap 4)
# ---------------------------------------------------------------------------
# A = selesai lancar, B = selesai belum lunas, C = berjalan lancar, D = berjalan menunggak
status = ln["status"].value_counts().to_dict()
bermasalah = status.get("B", 0) + status.get("D", 0)

# ---------------------------------------------------------------------------
# 5. Simpan hasil
# ---------------------------------------------------------------------------
OUT_WH.mkdir(exist_ok=True)
OUT_DATA.mkdir(exist_ok=True)

laporan["isu"] = isu
with open(OUT_WH / "profiling_report.json", "w", encoding="utf-8") as f:
    json.dump(laporan, f, ensure_ascii=False, indent=2, default=ke_json)

df_isu = pd.DataFrame(isu)
data_quality = {
    "status": "DRAF TAHAP 1 (sebelum cleansing)",
    "dibuat": laporan["dibuat"],
    "sumber": "Berka Dataset (PKDD'99), 8 berkas .asc",
    "keterangan": "jumlah_sesudah bernilai null dan diisi setelah cleansing (Tahap 2)",
    "ringkasan": {
        "total_tabel": len(TABEL),
        "total_pemeriksaan": len(isu),
        "pemeriksaan_lolos": int((df_isu["status"] == "lolos").sum()),
        "pemeriksaan_bermasalah": int((df_isu["status"] == "isu").sum()),
        "rentang_tanggal_transaksi": [laporan["tabel"]["trans"]["daftar_kolom"]["date"]["rentang"][0],
                                      laporan["tabel"]["trans"]["daftar_kolom"]["date"]["rentang"][1]],
        "distribusi_status_pinjaman": status,
        "pinjaman_bermasalah_B_D": int(bermasalah),
    },
    "ringkasan_tabel": [
        {"tabel": t, "baris": laporan["tabel"][t]["baris"], "kolom": laporan["tabel"][t]["kolom"],
         "sesuai_harapan": laporan["tabel"][t]["sesuai_harapan"]} for t in TABEL
    ],
    "ringkasan_dimensi": df_isu[df_isu["status"] == "isu"].groupby("dimensi").size().to_dict(),
    "isu": isu,
}
with open(OUT_DATA / "data_quality.json", "w", encoding="utf-8") as f:
    json.dump(data_quality, f, ensure_ascii=False, indent=2, default=ke_json)

# ---------------------------------------------------------------------------
# 6. Ringkasan di konsol
# ---------------------------------------------------------------------------
print("\nRINGKASAN TABEL")
for r in data_quality["ringkasan_tabel"]:
    print(f"  {r['tabel']:<9} {r['baris']:>9,} x {r['kolom']:>2}  sesuai_harapan={r['sesuai_harapan']}")

print("\nISU (status = isu)")
for i in isu:
    if i["status"] == "isu":
        print(f"  {i['id']} [{i['dimensi']}] {i['tabel']}.{i['kolom']}: {i['isu']} "
              f"-> {i['jumlah_sebelum']:,} ({i['persen_sebelum']:.2f}%) {i['contoh'][:6]}")

print("\nLOLOS")
for i in isu:
    if i["status"] == "lolos":
        print(f"  {i['id']} {i['tabel']}.{i['kolom']}: {i['isu']}")

print(f"\nStatus pinjaman: {status} | bermasalah (B+D) = {bermasalah} ({100 * bermasalah / len(ln):.2f}%)")
print(f"Rentang tanggal lahir klien: {kol_bn['rentang_tanggal_lahir']}")
print(f"\nTersimpan: {OUT_WH / 'profiling_report.json'}")
print(f"Tersimpan: {OUT_DATA / 'data_quality.json'}")
print("=== PROFILING SELESAI ===")
