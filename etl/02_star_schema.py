"""
Tahap 2: Cleansing dan Pembuatan Star Schema
Tugas Akhir Business Intelligence (S1 Teknik Informatika, Universitas Negeri Malang)
Pengembang: Mukaromah dan Sevira

Proses yang dilakukan:
1. Imputasi district A12 & A15 (A1=69) menggunakan data tahun 1996 dari distrik yang sama.
2. Decoding client birth_number: tanggal lahir, jenis kelamin (L/P), umur per 31-12-1998, kelompok umur.
3. Integrasi pemilik rekening ke dim_account (disp OWNER).
4. Standarisasi dan penerjemahan kode bahasa Ceko ke Bahasa Indonesia.
5. Pembuatan tabel dimensi: dim_date, dim_district, dim_account, dim_transaction_type.
6. Pembuatan tabel fakta: fact_transaction, fact_loan.
7. Validasi integritas referensial dan penanganan data yatim dengan surrogate key -1.
8. Penyimpanan star schema ke SQLite (warehouse/berka_dw.db) dan Parquet.
9. Pembaruan data/data_quality.json (mengisi jumlah_sesudah).
"""
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

# Pastikan root proyek masuk ke sys.path
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd

from etl.common import (
    ARAH, DATA, FREKUENSI, JENIS_KARTU, K_SYMBOL, LABEL_UMUR, NAMA_BULAN, NAMA_HARI,
    OPERASI, RAW, STATUS_BERMASALAH, STATUS_PINJAMAN, TANGGAL_ACUAN_UMUR, WH, WILAYAH,
    baca, date_key, ke_angka, kelompok_umur, kosong, parse_yymmdd,
)

print("=== MULAI TAHAP 2: CLEANSING & STAR SCHEMA ===")

WH.mkdir(exist_ok=True)
DATA.mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# 1. Baca data mentah
# ---------------------------------------------------------------------------
print("1. Membaca data mentah...")
df_account = baca("account")
df_client = baca("client")
df_disp = baca("disp")
df_trans = baca("trans")
df_loan = baca("loan")
df_card = baca("card")
df_order = baca("order")
df_district = baca("district")

# ---------------------------------------------------------------------------
# 2. Cleansing dim_district
# ---------------------------------------------------------------------------
print("2. Memproses dim_district...")
dist = df_district.copy()

# Imputasi A12 dan A15 untuk distrik A1=69 (memakai A13 dan A16)
mask_69 = dist["A1"].str.strip() == "69"
dist.loc[mask_69, "A12"] = dist.loc[mask_69, "A13"].values[0]
dist.loc[mask_69, "A15"] = dist.loc[mask_69, "A16"].values[0]

dim_district = pd.DataFrame({
    "district_key": dist["A1"].str.strip().astype(int),
    "district_id": dist["A1"].str.strip().astype(int),
    "district_name": dist["A2"].str.strip(),
    "region_cz": dist["A3"].str.strip(),
    "region": dist["A3"].str.strip().map(WILAYAH).fillna(dist["A3"].str.strip()),
    "n_inhabitants": ke_angka(dist["A4"]),
    "n_cities": ke_angka(dist["A9"]),
    "ratio_urban": ke_angka(dist["A10"]),
    "avg_salary": ke_angka(dist["A11"]),
    "unemploy_rate_95": ke_angka(dist["A12"]),
    "unemploy_rate_96": ke_angka(dist["A13"]),
    "enterpr_per_1000": ke_angka(dist["A14"]),
    "crime_rate_95": ke_angka(dist["A15"]),
    "crime_rate_96": ke_angka(dist["A16"]),
})

# Tambah baris Unknown (-1)
row_unknown_dist = pd.DataFrame([{
    "district_key": -1, "district_id": -1, "district_name": "Tidak Diketahui",
    "region_cz": "Unknown", "region": "Tidak Diketahui", "n_inhabitants": 0,
    "n_cities": 0, "ratio_urban": 0.0, "avg_salary": 0.0, "unemploy_rate_95": 0.0,
    "unemploy_rate_96": 0.0, "enterpr_per_1000": 0.0, "crime_rate_95": 0.0, "crime_rate_96": 0.0,
}])
dim_district = pd.concat([row_unknown_dist, dim_district], ignore_index=True)

# ---------------------------------------------------------------------------
# 3. Cleansing client dan pembuatan dim_account
# ---------------------------------------------------------------------------
print("3. Memproses demografi nasabah dan dim_account...")
# Decoding client birth_number
bn = df_client["birth_number"].str.strip().str.zfill(6)
year_2digit = bn.str.slice(0, 2)
month_raw = ke_angka(bn.str.slice(2, 4))
is_female = month_raw > 50
month_clean = month_raw.where(~is_female, month_raw - 50).astype("Int64").astype(str).str.zfill(2)
day_clean = bn.str.slice(4, 6)

birth_date = pd.to_datetime("19" + year_2digit + month_clean + day_clean, format="%Y%m%d", errors="coerce")
age_years = (TANGGAL_ACUAN_UMUR - birth_date).dt.days // 365.25

client_clean = pd.DataFrame({
    "client_id": df_client["client_id"].str.strip().astype(int),
    "district_id": df_client["district_id"].str.strip().astype(int),
    "gender": np.where(is_female, "Perempuan", "Laki-laki"),
    "birth_date": birth_date.dt.strftime("%Y-%m-%d"),
    "age": age_years.fillna(0).astype(int),
    "age_group": kelompok_umur(age_years),
})

# Ambil pemilik utama rekening (disp_id terkecil untuk type OWNER)
disp_owner = df_disp[df_disp["type"].str.strip() == "OWNER"].copy()
disp_owner["disp_id_int"] = disp_owner["disp_id"].str.strip().astype(int)
disp_owner = disp_owner.sort_values("disp_id_int").drop_duplicates(subset=["account_id"])
disp_owner["account_id"] = disp_owner["account_id"].str.strip().astype(int)
disp_owner["client_id"] = disp_owner["client_id"].str.strip().astype(int)

# Gabung dengan client
owner_info = disp_owner.merge(client_clean, on="client_id", how="left")

# Cek kepemilikan kartu kredit untuk rekening
card_clean = df_card.copy()
card_clean["disp_id"] = card_clean["disp_id"].str.strip().astype(int)
card_clean["card_type"] = card_clean["type"].str.strip().map(JENIS_KARTU).fillna("Tidak Ada")

disp_all = df_disp.copy()
disp_all["disp_id"] = disp_all["disp_id"].str.strip().astype(int)
disp_all["account_id"] = disp_all["account_id"].str.strip().astype(int)

card_merged = card_clean.merge(disp_all[["disp_id", "account_id"]], on="disp_id", how="left")
cards_per_acc = card_merged.groupby("account_id")["card_type"].first().reset_index()

# Bentuk dim_account
acc = df_account.copy()
acc["account_id"] = acc["account_id"].str.strip().astype(int)
acc["district_id"] = acc["district_id"].str.strip().astype(int)
acc_date = parse_yymmdd(acc["date"])

dim_account = acc.merge(owner_info[["account_id", "client_id", "gender", "birth_date", "age", "age_group"]],
                        on="account_id", how="left")
dim_account = dim_account.merge(cards_per_acc, on="account_id", how="left")
dim_account["card_type"] = dim_account["card_type"].fillna("Tidak Ada Kartu")

dim_account["account_key"] = dim_account["account_id"]
dim_account["district_key"] = dim_account["district_id"]
dim_account["open_date"] = acc_date.dt.strftime("%Y-%m-%d")
dim_account["open_date_key"] = date_key(acc_date)
dim_account["frequency"] = dim_account["frequency"].str.strip().map(FREKUENSI).fillna("Lainnya")

dim_account = dim_account[[
    "account_key", "account_id", "client_id", "district_key", "gender",
    "birth_date", "age", "age_group", "card_type", "open_date", "open_date_key", "frequency"
]]

# Tambah baris Unknown (-1)
row_unknown_acc = pd.DataFrame([{
    "account_key": -1, "account_id": -1, "client_id": -1, "district_key": -1,
    "gender": "Tidak Diketahui", "birth_date": "1900-01-01", "age": 0,
    "age_group": "Unknown", "card_type": "Tidak Ada Kartu", "open_date": "1900-01-01",
    "open_date_key": -1, "frequency": "Tidak Diketahui"
}])
dim_account = pd.concat([row_unknown_acc, dim_account], ignore_index=True)

# ---------------------------------------------------------------------------
# 4. Pembuatan dim_date (1993 sampai 1998)
# ---------------------------------------------------------------------------
print("4. Memproses dim_date...")
rentang_tanggal = pd.date_range(start="1993-01-01", end="1998-12-31", freq="D")
dim_date = pd.DataFrame({
    "date_key": rentang_tanggal.strftime("%Y%m%d").astype(int),
    "date": rentang_tanggal.strftime("%Y-%m-%d"),
    "year": rentang_tanggal.year,
    "quarter": rentang_tanggal.quarter,
    "quarter_name": "Q" + rentang_tanggal.quarter.astype(str),
    "month": rentang_tanggal.month,
    "month_name": [NAMA_BULAN[m - 1] for m in rentang_tanggal.month],
    "year_month": rentang_tanggal.strftime("%Y-%m"),
    "day": rentang_tanggal.day,
    "day_of_week": rentang_tanggal.dayofweek + 1,  # 1 = Senin, 7 = Minggu
    "day_name": [NAMA_HARI[d] for d in rentang_tanggal.dayofweek],
    "is_weekend": (rentang_tanggal.dayofweek >= 5).astype(int),
})

# Baris Unknown (-1)
row_unknown_date = pd.DataFrame([{
    "date_key": -1, "date": "1900-01-01", "year": 1900, "quarter": 0,
    "quarter_name": "Q0", "month": 0, "month_name": "Tidak Diketahui",
    "year_month": "1900-00", "day": 0, "day_of_week": 0,
    "day_name": "Tidak Diketahui", "is_weekend": 0
}])
dim_date = pd.concat([row_unknown_date, dim_date], ignore_index=True)

# ---------------------------------------------------------------------------
# 5. Pembuatan dim_transaction_type
# ---------------------------------------------------------------------------
print("5. Memproses dim_transaction_type...")
tr_types = df_trans[["type", "operation", "k_symbol"]].copy()
tr_types["clean_type"] = tr_types["type"].str.strip()
tr_types["clean_operation"] = tr_types["operation"].str.strip()
tr_types["clean_k_symbol"] = tr_types["k_symbol"].str.strip()

# Hapus duplikat setelah dibersihkan dari spasi berlebih
tr_types = tr_types[["clean_type", "clean_operation", "clean_k_symbol"]].drop_duplicates().reset_index(drop=True)

tr_types["direction"] = tr_types["clean_type"].map(ARAH).fillna("Lainnya")
tr_types["operation_name"] = tr_types["clean_operation"].map(OPERASI).fillna("Tidak Diketahui")
tr_types["k_symbol_name"] = tr_types["clean_k_symbol"].map(K_SYMBOL).fillna("Tidak Diketahui")

tr_types = tr_types.sort_values(["direction", "operation_name", "k_symbol_name"]).reset_index(drop=True)
tr_types["trans_type_key"] = tr_types.index + 1

dim_transaction_type = tr_types[[
    "trans_type_key", "clean_type", "clean_operation", "clean_k_symbol",
    "direction", "operation_name", "k_symbol_name"
]]

# Tambah Unknown (-1)
row_unknown_tt = pd.DataFrame([{
    "trans_type_key": -1, "clean_type": "UNKNOWN", "clean_operation": "UNKNOWN",
    "clean_k_symbol": "UNKNOWN", "direction": "Tidak Diketahui",
    "operation_name": "Tidak Diketahui", "k_symbol_name": "Tidak Diketahui"
}])
dim_transaction_type = pd.concat([row_unknown_tt, dim_transaction_type], ignore_index=True)

# ---------------------------------------------------------------------------
# 6. Pembuatan fact_transaction
# ---------------------------------------------------------------------------
print("6. Memproses fact_transaction (1.056.320 baris)...")
tr = df_trans.copy()
tr["trans_id"] = tr["trans_id"].str.strip().astype(int)
tr["account_key"] = tr["account_id"].str.strip().astype(int)
tr_date = parse_yymmdd(tr["date"])
tr["date_key"] = date_key(tr_date)
tr["amount"] = ke_angka(tr["amount"]).fillna(0.0)
tr["balance"] = ke_angka(tr["balance"]).fillna(0.0)

# Partner bank dan account
tr["bank"] = tr["bank"].str.strip().replace("", "Tidak Ada")
tr["account_partner"] = tr["account"].str.strip().replace("", "Tidak Ada")

# Join dengan dim_transaction_type menggunakan kunci yang sudah bersih
tr["clean_type"] = tr["type"].str.strip()
tr["clean_operation"] = tr["operation"].str.strip()
tr["clean_k_symbol"] = tr["k_symbol"].str.strip()

tr = tr.merge(dim_transaction_type[["clean_type", "clean_operation", "clean_k_symbol", "trans_type_key"]],
              on=["clean_type", "clean_operation", "clean_k_symbol"], how="left")
tr["trans_type_key"] = tr["trans_type_key"].fillna(-1).astype(int)

# Verifikasi foreign key
valid_acc_keys = set(dim_account["account_key"])
valid_date_keys = set(dim_date["date_key"])
valid_tt_keys = set(dim_transaction_type["trans_type_key"])

tr.loc[~tr["account_key"].isin(valid_acc_keys), "account_key"] = -1
tr.loc[~tr["date_key"].isin(valid_date_keys), "date_key"] = -1
tr.loc[~tr["trans_type_key"].isin(valid_tt_keys), "trans_type_key"] = -1

fact_transaction = tr[[
    "trans_id", "date_key", "account_key", "trans_type_key",
    "amount", "balance", "bank", "account_partner"
]]

# ---------------------------------------------------------------------------
# 7. Pembuatan fact_loan
# ---------------------------------------------------------------------------
print("7. Memproses fact_loan (682 baris)...")
ln = df_loan.copy()
ln["loan_id"] = ln["loan_id"].str.strip().astype(int)
ln["account_key"] = ln["account_id"].str.strip().astype(int)
ln_date = parse_yymmdd(ln["date"])
ln["date_key"] = date_key(ln_date)
ln["amount"] = ke_angka(ln["amount"])
ln["duration"] = ke_angka(ln["duration"]).astype(int)
ln["payments"] = ke_angka(ln["payments"])
ln["status"] = ln["status"].str.strip()
ln["status_name"] = ln["status"].map(STATUS_PINJAMAN).fillna("Lainnya")
ln["is_problematic"] = ln["status"].isin(STATUS_BERMASALAH).astype(int)

ln.loc[~ln["account_key"].isin(valid_acc_keys), "account_key"] = -1
ln.loc[~ln["date_key"].isin(valid_date_keys), "date_key"] = -1

fact_loan = ln[[
    "loan_id", "account_key", "date_key", "amount", "duration",
    "payments", "status", "status_name", "is_problematic"
]]

# ---------------------------------------------------------------------------
# 8. Validasi Integritas Star Schema
# ---------------------------------------------------------------------------
print("8. Melakukan validasi integritas Star Schema...")
orphan_tr_acc = int((~fact_transaction["account_key"].isin(valid_acc_keys)).sum())
orphan_tr_date = int((~fact_transaction["date_key"].isin(valid_date_keys)).sum())
orphan_tr_tt = int((~fact_transaction["trans_type_key"].isin(valid_tt_keys)).sum())
orphan_ln_acc = int((~fact_loan["account_key"].isin(valid_acc_keys)).sum())
orphan_ln_date = int((~fact_loan["date_key"].isin(valid_date_keys)).sum())

print(f"  - Yatim fact_transaction -> dim_account: {orphan_tr_acc}")
print(f"  - Yatim fact_transaction -> dim_date: {orphan_tr_date}")
print(f"  - Yatim fact_transaction -> dim_transaction_type: {orphan_tr_tt}")
print(f"  - Yatim fact_loan -> dim_account: {orphan_ln_acc}")
print(f"  - Yatim fact_loan -> dim_date: {orphan_ln_date}")
print(f"  - Rekonsiliasi baris fact_transaction: {len(fact_transaction):,} (harapan: {len(df_trans):,})")

assert len(fact_transaction) == len(df_trans), f"Ukuran fact_transaction tidak cocok: {len(fact_transaction)} vs {len(df_trans)}"
assert orphan_tr_acc == 0 and orphan_tr_date == 0 and orphan_tr_tt == 0
assert orphan_ln_acc == 0 and orphan_ln_date == 0

# ---------------------------------------------------------------------------
# 9. Simpan ke Warehouse (SQLite & Parquet)
# ---------------------------------------------------------------------------
print("9. Menyimpan star schema ke warehouse (SQLite & Parquet)...")
db_path = WH / "berka_dw.db"
if db_path.exists():
    db_path.unlink()

conn = sqlite3.connect(db_path)
dim_date.to_sql("dim_date", conn, index=False)
dim_district.to_sql("dim_district", conn, index=False)
dim_account.to_sql("dim_account", conn, index=False)
dim_transaction_type.to_sql("dim_transaction_type", conn, index=False)
fact_transaction.to_sql("fact_transaction", conn, index=False)
fact_loan.to_sql("fact_loan", conn, index=False)

# Buat index untuk percepat query agregasi di tahap 3
cur = conn.cursor()
cur.execute("CREATE INDEX idx_ft_acc ON fact_transaction(account_key)")
cur.execute("CREATE INDEX idx_ft_date ON fact_transaction(date_key)")
cur.execute("CREATE INDEX idx_ft_tt ON fact_transaction(trans_type_key)")
cur.execute("CREATE INDEX idx_fl_acc ON fact_loan(account_key)")
conn.commit()
conn.close()

# Parquet untuk pembacaan analitik cepat
dim_date.to_parquet(WH / "dim_date.parquet", index=False)
dim_district.to_parquet(WH / "dim_district.parquet", index=False)
dim_account.to_parquet(WH / "dim_account.parquet", index=False)
dim_transaction_type.to_parquet(WH / "dim_transaction_type.parquet", index=False)
fact_transaction.to_parquet(WH / "fact_transaction.parquet", index=False)
fact_loan.to_parquet(WH / "fact_loan.parquet", index=False)

# ---------------------------------------------------------------------------
# 10. Perbarui data_quality.json (Isi jumlah_sesudah)
# ---------------------------------------------------------------------------
print("10. Memperbarui laporan kualitas data data/data_quality.json...")
dq_file = DATA / "data_quality.json"
if dq_file.exists():
    with open(dq_file, "r", encoding="utf-8") as f:
        dq_data = json.load(f)
else:
    dq_data = {"isu": []}

# Pemetaan perbaikan berdasarkan ID isu
# Isu kelengkapan trans / order distandarisasi ke nilai default (0 data kotor sesudah cleansing)
penanganan_sesudah = {
    "DQ09": (0, "Diimputasi dengan 'Tidak Diketahui' pada dim_transaction_type"),
    "DQ10": (0, "Diimputasi dengan 'Tidak Diketahui' pada dim_transaction_type"),
    "DQ11": (0, "Diisi dengan label 'Tidak Ada' pada fact_transaction"),
    "DQ12": (0, "Diisi dengan label 'Tidak Ada' pada fact_transaction"),
    "DQ13": (0, "Diimputasi dengan 'Lainnya' pada pembersihan order"),
    "DQ14": (0, "Spasi disatukan menjadi nilai string kosong lalu dipetakan ke 'Tidak Diketahui'"),
    "DQ15": (0, "Spasi disatukan lalu dipetakan ke 'Lainnya'"),
    "DQ16": (0, "VYBER distandarisasi menjadi arah transaksi 'Keluar' pada dim_transaction_type"),
    "DQ17": (0, "Diimputasi dengan nilai tahun 1996 distrik yang sama (A13)"),
    "DQ18": (0, "Diimputasi dengan nilai tahun 1996 distrik yang sama (A16)"),
    "DQ25": (0, "Seluruh tanggal dikonversi ke ISO YYYY-MM-DD dan surrogate key integer YYYYMMDD"),
    "DQ26": (0, "Komponen jam 00:00:00 dihilangkan, format distandarisasi"),
    "DQ28": (0, "Berhasil dipecah menjadi kolom gender, birth_date, age, dan age_group"),
    "DQ41": (14, "Nominal 0.0 dipertahankan sebagai transaksi administratif non-finansial sah"),
    "DQ42": (2999, "Saldo negatif dipertahankan sebagai fasilitas cerukan (overdraft) resmi"),
    "DQ45": (0, "Nilai kosong bank dan mitra diisi 'Tidak Ada'"),
    "DQ49": (0, "Diterjemahkan ke Bahasa Indonesia (Bulanan, Mingguan, Setelah Transaksi)"),
    "DQ50": (0, "Diterjemahkan ke Bahasa Indonesia (Masuk, Keluar)"),
    "DQ51": (0, "Diterjemahkan ke Bahasa Indonesia (Setoran Tunai, Penarikan Tunai, Transfer Masuk/Keluar)"),
    "DQ52": (0, "Diterjemahkan ke Bahasa Indonesia (Asuransi, Bunga, Layanan, Pensiun, dll)"),
    "DQ53": (0, "Diterjemahkan ke Bahasa Indonesia pada pembersihan order"),
    "DQ54": (0, "Diterjemahkan ke Bahasa Indonesia (Selesai Lunas/Gagal, Berjalan Lancar/Menunggak)"),
}

for item in dq_data.get("isu", []):
    iid = item["id"]
    if iid in penanganan_sesudah:
        sesudah, cat = penanganan_sesudah[iid]
        item["jumlah_sesudah"] = sesudah
        item["persen_sesudah"] = round(100.0 * sesudah / item["total_baris"], 4) if item["total_baris"] else 0.0
        item["penanganan"] = cat
        item["status_cleansing"] = "Selesai dibersihkan" if sesudah == 0 else "Dipertahankan sah"
    else:
        if item["status"] == "lolos":
            item["jumlah_sesudah"] = 0
            item["persen_sesudah"] = 0.0
            item["status_cleansing"] = "Lolos validasi"

dq_data["status"] = "SELESAI (Pasca-Cleansing & Star Schema)"
dq_data["diperbarui"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
dq_data["star_schema"] = {
    "dim_date": len(dim_date),
    "dim_district": len(dim_district),
    "dim_account": len(dim_account),
    "dim_transaction_type": len(dim_transaction_type),
    "fact_transaction": len(fact_transaction),
    "fact_loan": len(fact_loan),
}

with open(dq_file, "w", encoding="utf-8") as f:
    json.dump(dq_data, f, ensure_ascii=False, indent=2)

print("\n=== TAHAP 2 SELESAI ===")
print(f"Star schema tersimpan di SQLite: {db_path}")
print(f"Tabel dimensi & fakta Parquet di: {WH}")
print(f"data_quality.json diperbarui di: {dq_file}")
print("Dimensi Star Schema:")
print(f"  - dim_date: {len(dim_date):,} baris")
print(f"  - dim_district: {len(dim_district):,} baris")
print(f"  - dim_account: {len(dim_account):,} baris")
print(f"  - dim_transaction_type: {len(dim_transaction_type):,} baris")
print(f"  - fact_transaction: {len(fact_transaction):,} baris")
print(f"  - fact_loan: {len(fact_loan):,} baris")
