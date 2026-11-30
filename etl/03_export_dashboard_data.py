"""
Tahap 3: Ekspor Kontrak Data untuk Web Dashboard
Tugas Akhir Business Intelligence (S1 Teknik Informatika, Universitas Negeri Malang)
Pengembang: Mukaromah dan Sevira

Menghasilkan file agregasi di folder data/:
1. data/kpi_summary.json
2. data/monthly_trend.csv
3. data/olap_cube.csv
4. data/rfm_segmen.csv
5. data/rfm_sampel.csv
"""
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd

from etl.common import DATA, K_SYMBOL_OTOMATIS, RAW, WH, baca

print("=== MULAI TAHAP 3: EKSPOR KONTRAK DATA ===")

# ---------------------------------------------------------------------------
# 1. Baca data dari Warehouse Parquet
# ---------------------------------------------------------------------------
print("1. Membaca Star Schema dari Warehouse...")
dim_date = pd.read_parquet(WH / "dim_date.parquet")
dim_district = pd.read_parquet(WH / "dim_district.parquet")
dim_account = pd.read_parquet(WH / "dim_account.parquet")
dim_transaction_type = pd.read_parquet(WH / "dim_transaction_type.parquet")
fact_transaction = pd.read_parquet(WH / "fact_transaction.parquet")
fact_loan = pd.read_parquet(WH / "fact_loan.parquet")

# ---------------------------------------------------------------------------
# 2. Ekspor kpi_summary.json
# ---------------------------------------------------------------------------
print("2. Menghitung KPI Utama (kpi_summary.json)...")

total_rekening = int((dim_account["account_key"] != -1).sum())

# Baca client mentah untuk hitung nasabah unik
df_client = baca("client")
total_nasabah = int(df_client["client_id"].str.strip().nunique())

# Transaksi finansial
total_transaksi = len(fact_transaction)

# Join arah transaksi
tt_dict = dim_transaction_type.set_index("trans_type_key")["direction"].to_dict()
fact_transaction["direction"] = fact_transaction["trans_type_key"].map(tt_dict)

total_uang_masuk = float(fact_transaction.loc[fact_transaction["direction"] == "Masuk", "amount"].sum())
total_uang_keluar = float(fact_transaction.loc[fact_transaction["direction"] == "Keluar", "amount"].sum())

# Saldo terakhir masing-masing rekening (keputusan A3)
# Urutkan berdasarkan trans_id / date_key, ambil baris terakhir per account_key
last_trans_per_acc = fact_transaction.sort_values(["account_key", "date_key", "trans_id"]).groupby("account_key").last().reset_index()
# Hanya ambil akun valid
last_trans_per_acc = last_trans_per_acc[last_trans_per_acc["account_key"] != -1]
rata2_saldo_akhir = float(last_trans_per_acc["balance"].mean())
total_saldo_bank = float(last_trans_per_acc["balance"].sum())

# Pinjaman
total_pinjaman = len(fact_loan)
pinjaman_bermasalah = int(fact_loan["is_problematic"].sum())
persen_pinjaman_bermasalah = round(100.0 * pinjaman_bermasalah / total_pinjaman, 2)
total_nominal_pinjaman = float(fact_loan["amount"].sum())

kpi_summary = {
    "judul": "Ringkasan Eksekutif KPI Bank Berka (1993 - 1998)",
    "diperbarui": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    "periode": {
        "awal": "1993-01-01",
        "akhir": "1998-12-31",
        "total_bulan": 72
    },
    "metrik_utama": {
        "total_rekening": total_rekening,
        "total_nasabah": total_nasabah,
        "total_transaksi": total_transaksi,
        "total_uang_masuk": round(total_uang_masuk, 2),
        "total_uang_keluar": round(total_uang_keluar, 2),
        "total_volume_transaksi": round(total_uang_masuk + total_uang_keluar, 2),
        "rata2_saldo_rekening": round(rata2_saldo_akhir, 2),
        "total_saldo_akhir": round(total_saldo_bank, 2),
        "total_pinjaman": total_pinjaman,
        "pinjaman_bermasalah": pinjaman_bermasalah,
        "pinjaman_lancar": total_pinjaman - pinjaman_bermasalah,
        "persen_pinjaman_bermasalah": persen_pinjaman_bermasalah,
        "total_nominal_pinjaman": round(total_nominal_pinjaman, 2)
    },
    "distribusi_status_pinjaman": fact_loan["status_name"].value_counts().to_dict(),
    "distribusi_gender": dim_account[dim_account["account_key"] != -1]["gender"].value_counts().to_dict(),
    "distribusi_kartu": dim_account[dim_account["account_key"] != -1]["card_type"].value_counts().to_dict()
}

with open(DATA / "kpi_summary.json", "w", encoding="utf-8") as f:
    json.dump(kpi_summary, f, ensure_ascii=False, indent=2)
print("  - Tersimpan: data/kpi_summary.json")

# ---------------------------------------------------------------------------
# 3. Ekspor monthly_trend.csv
# ---------------------------------------------------------------------------
print("3. Menghitung Tren Bulanan (monthly_trend.csv)...")

# Petakan date_key ke tahun_bulan
date_map = dim_date.set_index("date_key")["year_month"].to_dict()
fact_transaction["year_month"] = fact_transaction["date_key"].map(date_map)

# Filter hanya transaksi dalam rentang valid 1993-1998
valid_ft = fact_transaction[fact_transaction["year_month"] != "1900-00"].copy()

# Agregasi nominal masuk dan keluar per tahun_bulan
agg_in = valid_ft[valid_ft["direction"] == "Masuk"].groupby("year_month")["amount"].sum().rename("uang_masuk")
agg_out = valid_ft[valid_ft["direction"] == "Keluar"].groupby("year_month")["amount"].sum().rename("uang_keluar")
agg_cnt = valid_ft.groupby("year_month")["trans_id"].count().rename("n_transaksi")

# Saldo akhir bulan per rekening lalu dirata-ratakan (keputusan A3)
# Ambil transaksi terakhir tiap rekening pada tiap bulan
last_trans_monthly = valid_ft.sort_values(["year_month", "account_key", "date_key", "trans_id"]).groupby(["year_month", "account_key"]).last().reset_index()
agg_saldo = last_trans_monthly.groupby("year_month")["balance"].mean().rename("rata2_saldo")

monthly_df = pd.concat([agg_cnt, agg_in, agg_out, agg_saldo], axis=1).fillna(0.0).reset_index()
monthly_df = monthly_df.rename(columns={"year_month": "tahun_bulan"})
monthly_df["uang_masuk"] = monthly_df["uang_masuk"].round(2)
monthly_df["uang_keluar"] = monthly_df["uang_keluar"].round(2)
monthly_df["rata2_saldo"] = monthly_df["rata2_saldo"].round(2)

monthly_df.to_csv(DATA / "monthly_trend.csv", index=False)
print(f"  - Tersimpan: data/monthly_trend.csv ({len(monthly_df)} baris bulan)")

# ---------------------------------------------------------------------------
# 4. Ekspor olap_cube.csv
# ---------------------------------------------------------------------------
print("4. Membentuk OLAP Cube multi-dimensi (olap_cube.csv)...")

# Siapkan mapping atribut dimensi
dim_date_valid = dim_date[dim_date["date_key"] != -1].set_index("date_key")
dim_acc_valid = dim_account[dim_account["account_key"] != -1].set_index("account_key")
dim_dist_valid = dim_district[dim_district["district_key"] != -1].set_index("district_key")
dim_tt_valid = dim_transaction_type[dim_transaction_type["trans_type_key"] != -1].set_index("trans_type_key")

# Hubungkan account ke wilayah distrik
acc_region = dim_acc_valid["district_key"].map(dim_dist_valid["region"]).to_dict()
acc_gender = dim_acc_valid["gender"].to_dict()

# Gabungkan atribut ke tabel fakta transaksi
valid_ft["tahun"] = valid_ft["date_key"].map(dim_date_valid["year"]).astype(int)
valid_ft["kuartal"] = valid_ft["date_key"].map(dim_date_valid["quarter_name"])
valid_ft["tahun_bulan"] = valid_ft["year_month"]
valid_ft["wilayah"] = valid_ft["account_key"].map(acc_region).fillna("Tidak Diketahui")
valid_ft["gender"] = valid_ft["account_key"].map(acc_gender).fillna("Tidak Diketahui")
valid_ft["arah"] = valid_ft["direction"]
valid_ft["operasi"] = valid_ft["trans_type_key"].map(dim_tt_valid["operation_name"]).fillna("Tidak Diketahui")

# Agregasi OLAP Cube: tahun, kuartal, tahun_bulan, wilayah, gender, arah, operasi
cube = valid_ft.groupby(
    ["tahun", "kuartal", "tahun_bulan", "wilayah", "gender", "arah", "operasi"],
    as_index=False
).agg(
    n_transaksi=("trans_id", "count"),
    nominal=("amount", "sum")
)
cube["nominal"] = cube["nominal"].round(2)

cube.to_csv(DATA / "olap_cube.csv", index=False)
cube_size_mb = (DATA / "olap_cube.csv").stat().st_size / (1024 * 1024)
print(f"  - Tersimpan: data/olap_cube.csv ({len(cube):,} baris, ukuran: {cube_size_mb:.2f} MB)")

# ---------------------------------------------------------------------------
# 5. Segmentasi RFM (rfm_segmen.csv & rfm_sampel.csv)
# ---------------------------------------------------------------------------
print("5. Menghitung Model Segmentasi Nasabah RFM...")

# Parameter RFM:
# Tanggal acuan: 1998-12-31
# Jendela: 12 bulan (1998-01-01 s/d 1998-12-31)
# Abaikan transaksi otomatis bank (UROK, SLUZBY, SANKC. UROK)
# Monetary = Total nominal semua transaksi non-otomatis (keputusan A4)
rfm_start_date_key = 19980101
rfm_end_date_key = 19981231
tgl_acuan = pd.Timestamp("1998-12-31")

# Ambil transaksi non-otomatis pada jendela 12 bulan
auto_tt_keys = set(dim_transaction_type[dim_transaction_type["clean_k_symbol"].isin(K_SYMBOL_OTOMATIS)]["trans_type_key"])

ft_rfm = fact_transaction[
    (fact_transaction["date_key"] >= rfm_start_date_key) &
    (fact_transaction["date_key"] <= rfm_end_date_key) &
    (~fact_transaction["trans_type_key"].isin(auto_tt_keys)) &
    (fact_transaction["account_key"] != -1)
].copy()

# Konversi date_key ke timestamp untuk hitung hari
date_ts_map = dim_date[dim_date["date_key"] != -1].set_index("date_key")["date"].apply(pd.Timestamp).to_dict()
ft_rfm["trans_date"] = ft_rfm["date_key"].map(date_ts_map)

# Hitung R, F, M per rekening
rfm = ft_rfm.groupby("account_key").agg(
    max_date=("trans_date", "max"),
    frequency=("trans_id", "count"),
    monetary=("amount", "sum")
).reset_index()

rfm["recency_days"] = (tgl_acuan - rfm["max_date"]).dt.days

# Skor 1 - 5 berbasis kuantil
# Recency: semakin kecil hari semakin bagus -> skor 5 untuk hari paling sedikit
rfm["r_score"] = pd.qcut(rfm["recency_days"].rank(method="first"), q=5, labels=[5, 4, 3, 2, 1]).astype(int)
# Frequency: semakin banyak semakin bagus -> skor 5 untuk frekuensi tertinggi
rfm["f_score"] = pd.qcut(rfm["frequency"].rank(method="first"), q=5, labels=[1, 2, 3, 4, 5]).astype(int)
# Monetary: semakin besar nominal semakin bagus -> skor 5 untuk monetary tertinggi
rfm["m_score"] = pd.qcut(rfm["monetary"].rank(method="first"), q=5, labels=[1, 2, 3, 4, 5]).astype(int)

# Aturan Segmentasi (sesuai brief):
# Champions: R, F, M semua 4 atau 5 (R >= 4 & F >= 4 & M >= 4)
# Loyal: R >= 3 dan F >= 3 (selain Champions)
# At-Risk: R <= 2 dan (F >= 3 atau M >= 3)
# New / Low Value: sisanya
def tentukan_segmen(row):
    r, f, m = row["r_score"], row["f_score"], row["m_score"]
    if r >= 4 and f >= 4 and m >= 4:
        return "Champions"
    elif r >= 3 and f >= 3:
        return "Loyal"
    elif r <= 2 and (f >= 3 or m >= 3):
        return "At-Risk"
    else:
        return "New / Low Value"

rfm["segmen"] = rfm.apply(tentukan_segmen, axis=1)

# Gabung info demografi akun
rfm = rfm.merge(dim_acc_valid[["gender", "age", "age_group", "district_key"]], left_on="account_key", right_index=True, how="left")
rfm["wilayah"] = rfm["district_key"].map(dim_dist_valid["region"]).fillna("Tidak Diketahui")

# Agregasi rfm_segmen.csv
rfm_segmen = rfm.groupby("segmen").agg(
    n_nasabah=("account_key", "count"),
    avg_recency=("recency_days", "mean"),
    avg_frequency=("frequency", "mean"),
    avg_monetary=("monetary", "mean"),
    total_monetary=("monetary", "sum")
).reset_index()

total_nasabah_rfm = len(rfm)
rfm_segmen["persen_nasabah"] = (rfm_segmen["n_nasabah"] / total_nasabah_rfm * 100).round(2)
rfm_segmen["avg_recency"] = rfm_segmen["avg_recency"].round(1)
rfm_segmen["avg_frequency"] = rfm_segmen["avg_frequency"].round(1)
rfm_segmen["avg_monetary"] = rfm_segmen["avg_monetary"].round(2)
rfm_segmen["total_monetary"] = rfm_segmen["total_monetary"].round(2)

# Urutkan urutan prioritas segmen
urutan_segmen = ["Champions", "Loyal", "At-Risk", "New / Low Value"]
rfm_segmen["urutan"] = rfm_segmen["segmen"].map({s: i for i, s in enumerate(urutan_segmen)})
rfm_segmen = rfm_segmen.sort_values("urutan").drop(columns=["urutan"])

rfm_segmen.to_csv(DATA / "rfm_segmen.csv", index=False)
print(f"  - Tersimpan: data/rfm_segmen.csv ({len(rfm_segmen)} segmen)")

# rfm_sampel.csv: ambil 1.000 sampel acak terstratifikasi (atau seluruh data nasabah 1998, 4.380 nasabah)
# Karena 4.380 nasabah hanya berukuran ~250 KB CSV, kita simpan 1.500 sampel representatif agar sangat ringan di browser
sampel_rfm = rfm.sample(n=min(1500, len(rfm)), random_state=42).copy()
sampel_rfm = sampel_rfm[[
    "account_key", "gender", "wilayah", "age", "age_group",
    "recency_days", "frequency", "monetary",
    "r_score", "f_score", "m_score", "segmen"
]].rename(columns={"account_key": "account_id"})
sampel_rfm["monetary"] = sampel_rfm["monetary"].round(2)

sampel_rfm.to_csv(DATA / "rfm_sampel.csv", index=False)
print(f"  - Tersimpan: data/rfm_sampel.csv ({len(sampel_rfm)} baris sampel)")

print("\n=== TAHAP 3 SELESAI ===")
print("Seluruh file kontrak data dashboard telah siap:")
print(f"  1. data/kpi_summary.json : {(DATA / 'kpi_summary.json').stat().st_size / 1024:.1f} KB")
print(f"  2. data/monthly_trend.csv: {(DATA / 'monthly_trend.csv').stat().st_size / 1024:.1f} KB")
print(f"  3. data/olap_cube.csv    : {cube_size_mb:.2f} MB")
print(f"  4. data/rfm_segmen.csv   : {(DATA / 'rfm_segmen.csv').stat().st_size / 1024:.1f} KB")
print(f"  5. data/rfm_sampel.csv   : {(DATA / 'rfm_sampel.csv').stat().st_size / 1024:.1f} KB")
