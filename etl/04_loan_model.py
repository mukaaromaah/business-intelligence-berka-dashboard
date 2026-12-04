"""
Tahap 4: Model Prediksi Pinjaman Bermasalah (Decision Tree)
Tugas Akhir Business Intelligence (S1 Teknik Informatika, Universitas Negeri Malang)
Pengembang: Mukaromah dan Sevira

Menghasilkan file:
- data/loan_model.json: metrik, confusion matrix, feature importance, tree rules, keterbatasan model
"""
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score, confusion_matrix, f1_score, precision_score,
    recall_score, roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.tree import DecisionTreeClassifier, export_text

from etl.common import DATA, WH

print("=== MULAI TAHAP 4: MODEL PREDIKSI PINJAMAN (DECISION TREE) ===")

# ---------------------------------------------------------------------------
# 1. Baca data dari Warehouse
# ---------------------------------------------------------------------------
print("1. Membaca data pinjaman, rekening, distrik, dan transaksi...")
dim_date = pd.read_parquet(WH / "dim_date.parquet")
dim_district = pd.read_parquet(WH / "dim_district.parquet")
dim_account = pd.read_parquet(WH / "dim_account.parquet")
dim_transaction_type = pd.read_parquet(WH / "dim_transaction_type.parquet")
fact_transaction = pd.read_parquet(WH / "fact_transaction.parquet")
fact_loan = pd.read_parquet(WH / "fact_loan.parquet")

# Tanggal peta
date_map = dim_date[dim_date["date_key"] != -1].set_index("date_key")["date"].apply(pd.Timestamp).to_dict()
fact_loan["loan_date"] = fact_loan["date_key"].map(date_map)
fact_transaction["trans_date"] = fact_transaction["date_key"].map(date_map)

# Arah transaksi
tt_dir = dim_transaction_type.set_index("trans_type_key")["direction"].to_dict()
fact_transaction["direction"] = fact_transaction["trans_type_key"].map(tt_dir)

# ---------------------------------------------------------------------------
# 2. Ekstraksi Fitur (HANYA sebelum tanggal pinjaman untuk cegah data leakage)
# ---------------------------------------------------------------------------
print("2. Mengekstrak fitur historis sebelum tanggal pinjaman (mencegah data leakage)...")

acc_map = dim_account.set_index("account_key")
dist_map = dim_district.set_index("district_key")

fitur_list = []

# Pra-filter transaksi agar cepat
trans_valid = fact_transaction[fact_transaction["trans_date"].notna()].sort_values("trans_date")
trans_by_acc = {acc_id: grp for acc_id, grp in trans_valid.groupby("account_key")}

for idx, loan_row in fact_loan.iterrows():
    acc_id = loan_row["account_key"]
    l_date = loan_row["loan_date"]
    
    # Ambil info rekening dan nasabah
    acc_info = acc_map.loc[acc_id]
    dist_id = acc_info["district_key"]
    dist_info = dist_map.loc[dist_id] if dist_id in dist_map.index else None
    
    # Umur saat mengajukan pinjaman
    birth_dt = pd.Timestamp(acc_info["birth_date"])
    age_at_loan = (l_date - birth_dt).days / 365.25
    open_dt = pd.Timestamp(acc_info["open_date"])
    acc_age_days = (l_date - open_dt).days
    
    # Transaksi rekening SEBELUM tanggal pinjaman
    acc_trans = trans_by_acc.get(acc_id, pd.DataFrame())
    if not acc_trans.empty:
        prior_trans = acc_trans[acc_trans["trans_date"] < l_date]
    else:
        prior_trans = pd.DataFrame()
        
    if not prior_trans.empty:
        n_trans_prior = len(prior_trans)
        avg_bal_prior = float(prior_trans["balance"].mean())
        min_bal_prior = float(prior_trans["balance"].min())
        max_bal_prior = float(prior_trans["balance"].max())
        inflow_prior = float(prior_trans.loc[prior_trans["direction"] == "Masuk", "amount"].sum())
        outflow_prior = float(prior_trans.loc[prior_trans["direction"] == "Keluar", "amount"].sum())
        
        # 3 bulan terakhir (90 hari) sebelum pinjaman
        tgl_90d = l_date - pd.Timedelta(days=90)
        t3m = prior_trans[prior_trans["trans_date"] >= tgl_90d]
        if not t3m.empty:
            avg_bal_3m = float(t3m["balance"].mean())
            min_bal_3m = float(t3m["balance"].min())
            inflow_3m = float(t3m.loc[t3m["direction"] == "Masuk", "amount"].sum())
            outflow_3m = float(t3m.loc[t3m["direction"] == "Keluar", "amount"].sum())
        else:
            avg_bal_3m = avg_bal_prior
            min_bal_3m = min_bal_prior
            inflow_3m = 0.0
            outflow_3m = 0.0
    else:
        n_trans_prior = 0
        avg_bal_prior = 0.0
        min_bal_prior = 0.0
        max_bal_prior = 0.0
        inflow_prior = 0.0
        outflow_prior = 0.0
        avg_bal_3m = 0.0
        min_bal_3m = 0.0
        inflow_3m = 0.0
        outflow_3m = 0.0

    avg_salary = float(dist_info["avg_salary"]) if dist_info is not None else 8000.0
    unemploy_rate = float(dist_info["unemploy_rate_96"]) if dist_info is not None else 3.0
    ratio_payments_salary = float(loan_row["payments"]) / avg_salary if avg_salary > 0 else 0.0
    ratio_out_in = outflow_prior / (inflow_prior + 1.0)
    has_negative_bal = 1 if min_bal_prior < 0 else 0

    fitur_list.append({
        "loan_id": loan_row["loan_id"],
        "is_problematic": int(loan_row["is_problematic"]),
        # Fitur Pinjaman
        "loan_amount": float(loan_row["amount"]),
        "loan_duration": int(loan_row["duration"]),
        "loan_payments": float(loan_row["payments"]),
        "ratio_payments_salary": round(ratio_payments_salary, 4),
        # Fitur Demografi
        "borrower_age": round(age_at_loan, 1),
        "is_female": 1 if acc_info["gender"] == "Perempuan" else 0,
        "acc_age_months": round(acc_age_days / 30.4, 1),
        "district_avg_salary": avg_salary,
        "district_unemployment": unemploy_rate,
        # Fitur Historis Akun
        "n_trans_prior": n_trans_prior,
        "avg_balance_prior": round(avg_bal_prior, 2),
        "min_balance_prior": round(min_bal_prior, 2),
        "has_negative_balance": has_negative_bal,
        "ratio_outflow_inflow": round(ratio_out_in, 4),
        # Fitur 3 Bulan Terakhir
        "avg_balance_3m": round(avg_bal_3m, 2),
        "min_balance_3m": round(min_bal_3m, 2),
        "inflow_3m": round(inflow_3m, 2),
        "outflow_3m": round(outflow_3m, 2),
    })

df_features = pd.DataFrame(fitur_list)
print(f"  - Total sampel pinjaman: {len(df_features)}")
print(f"  - Target Bermasalah (1): {df_features['is_problematic'].sum()} ({df_features['is_problematic'].mean()*100:.2f}%)")
print(f"  - Target Lancar (0)    : {(df_features['is_problematic'] == 0).sum()} ({(1-df_features['is_problematic'].mean())*100:.2f}%)")

# ---------------------------------------------------------------------------
# 3. Pemodelan Decision Tree
# ---------------------------------------------------------------------------
print("3. Melatih Decision Tree Classifier...")

feature_cols = [
    "loan_amount", "loan_duration", "loan_payments", "ratio_payments_salary",
    "borrower_age", "acc_age_months", "district_avg_salary", "district_unemployment",
    "n_trans_prior", "avg_balance_prior", "min_balance_prior", "has_negative_balance",
    "ratio_outflow_inflow", "avg_balance_3m", "min_balance_3m"
]

feature_names_id = {
    "loan_amount": "Nominal Pinjaman",
    "loan_duration": "Durasi Pinjaman (Bulan)",
    "loan_payments": "Angsuran Bulanan",
    "ratio_payments_salary": "Rasio Angsuran terhadap Gaji Wilayah",
    "borrower_age": "Umur Peminjam",
    "acc_age_months": "Lama Menjadi Nasabah (Bulan)",
    "district_avg_salary": "Rata-rata Gaji Wilayah",
    "district_unemployment": "Tingkat Pengangguran Wilayah",
    "n_trans_prior": "Frekuensi Transaksi Sebelum Pinjaman",
    "avg_balance_prior": "Rata-rata Saldo Sebelum Pinjaman",
    "min_balance_prior": "Saldo Minimum Sebelum Pinjaman",
    "has_negative_balance": "Pernah Mengalami Saldo Negatif / Cerukan",
    "ratio_outflow_inflow": "Rasio Pengeluaran terhadap Pemasukan",
    "avg_balance_3m": "Rata-rata Saldo 3 Bulan Terakhir",
    "min_balance_3m": "Saldo Minimum 3 Bulan Terakhir"
}

X = df_features[feature_cols]
y = df_features["is_problematic"]

# Train-Test Split (75% Train, 25% Test, Stratified)
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.25, random_state=42, stratify=y
)

# Decision Tree: max_depth=3 atau 4 untuk mencegah overfitting dan interpretasi aturan yang jelas
# class_weight='balanced' untuk mengatasi ketidakseimbangan kelas (76 vs 606)
dt_model = DecisionTreeClassifier(
    max_depth=3,
    min_samples_leaf=15,
    class_weight="balanced",
    random_state=42
)
dt_model.fit(X_train, y_train)

# Prediksi pada Data Uji
y_pred = dt_model.predict(X_test)
y_prob = dt_model.predict_proba(X_test)[:, 1]

# Hitung Metrik Evaluasi Data Uji
acc = accuracy_score(y_test, y_pred)
prec = precision_score(y_test, y_pred, zero_division=0)
rec = recall_score(y_test, y_pred, zero_division=0)
f1 = f1_score(y_test, y_pred, zero_division=0)
auc = roc_auc_score(y_test, y_prob)

cm = confusion_matrix(y_test, y_pred)
tn, fp, fn, tp = int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1])
specificity = tn / (tn + fp) if (tn + fp) > 0 else 0.0

print("\nMetrik Evaluasi Data Uji (Test Set, N=171):")
print(f"  - Accuracy   : {acc:.4f} ({acc*100:.2f}%)")
print(f"  - Precision  : {prec:.4f} ({prec*100:.2f}%)")
print(f"  - Recall     : {rec:.4f} ({rec*100:.2f}%) [Sensitivitas Deteksi Gagal Bayar]")
print(f"  - Specificity: {specificity:.4f} ({specificity*100:.2f}%)")
print(f"  - F1-Score   : {f1:.4f}")
print(f"  - ROC-AUC    : {auc:.4f}")
print(f"  - Confusion Matrix: TN={tn}, FP={fp}, FN={fn}, TP={tp}")

# 5-Fold Stratified Cross Validation untuk estimasi performa stabil
skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
cv_acc, cv_rec, cv_f1, cv_auc = [], [], [], []
for tr_idx, val_idx in skf.split(X, y):
    m_cv = DecisionTreeClassifier(max_depth=3, min_samples_leaf=15, class_weight="balanced", random_state=42)
    m_cv.fit(X.iloc[tr_idx], y.iloc[tr_idx])
    p_cv = m_cv.predict(X.iloc[val_idx])
    prob_cv = m_cv.predict_proba(X.iloc[val_idx])[:, 1]
    cv_acc.append(accuracy_score(y.iloc[val_idx], p_cv))
    cv_rec.append(recall_score(y.iloc[val_idx], p_cv, zero_division=0))
    cv_f1.append(f1_score(y.iloc[val_idx], p_cv, zero_division=0))
    cv_auc.append(roc_auc_score(y.iloc[val_idx], prob_cv))

# Feature Importance
importances = dt_model.feature_importances_
feat_imp = []
for col, imp in zip(feature_cols, importances):
    if imp > 0:
        feat_imp.append({
            "fitur": col,
            "nama_id": feature_names_id[col],
            "skor_importance": round(float(imp), 4),
            "persen_importance": round(float(imp) * 100, 2)
        })
feat_imp = sorted(feat_imp, key=lambda x: x["skor_importance"], reverse=True)

print("\nFitur Paling Berpengaruh (Feature Importance):")
for f in feat_imp:
    print(f"  - {f['nama_id']} ({f['fitur']}): {f['persen_importance']}%")

# Ekstraksi Aturan Pohon Keputusan (Tree Rules)
def parse_rules(tree, feature_names):
    tree_ = tree.tree_
    feature_name = [
        feature_names[i] if i != -2 else "undefined!"
        for i in tree_.feature
    ]
    
    rules = []
    def recurse(node, path_rules, conditions):
        if tree_.feature[node] != -2:
            name = feature_name[node]
            threshold = tree_.threshold[node]
            nama_id = feature_names_id.get(name, name)
            
            # Cabang Kiri (<= threshold)
            recurse(tree_.children_left[node], path_rules + [f"{nama_id} <= {threshold:.2f}"],
                    conditions + [{"fitur": name, "operator": "<=", "ambang": float(threshold)}])
            # Cabang Kanan (> threshold)
            recurse(tree_.children_right[node], path_rules + [f"{nama_id} > {threshold:.2f}"],
                    conditions + [{"fitur": name, "operator": ">", "ambang": float(threshold)}])
        else:
            val = tree_.value[node][0]
            # Probabilitas kelas berbobot
            prob_0 = val[0] / val.sum()
            prob_1 = val[1] / val.sum()
            pred = "Bermasalah (Risiko Tinggi)" if prob_1 > prob_0 else "Lancar (Risiko Rendah)"
            rules.append({
                "jalur_kondisi": path_rules,
                "kondisi": conditions,
                "prediksi": pred,
                "probabilitas_bermasalah": float(prob_1),
                "probabilitas_lancar": float(prob_0),
                "sampel_daun": int(tree_.n_node_samples[node])
            })
    recurse(0, [], [])
    return rules

tree_rules = parse_rules(dt_model, feature_cols)

# ---------------------------------------------------------------------------
# 4. Simpan ke data/loan_model.json
# ---------------------------------------------------------------------------
print("4. Menyimpan konfigurasi dan metrik ke data/loan_model.json...")

loan_model_contract = {
    "judul": "Model Klasifikasi Risiko Gagal Bayar Pinjaman (Decision Tree)",
    "dibuat": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    "algoritma": "Decision Tree Classifier",
    "presisi_aturan": "full",
    "parameter_kunci": {
        "max_depth": 3,
        "min_samples_leaf": 15,
        "class_weight": "balanced",
        "random_state": 42,
        "pembagian_data": "75% Train (511 pinjaman), 25% Test (171 pinjaman) Stratified"
    },
    "karakteristik_dataset": {
        "total_pinjaman": len(df_features),
        "pinjaman_lancar_A_C": int((df_features["is_problematic"] == 0).sum()),
        "pinjaman_bermasalah_B_D": int((df_features["is_problematic"] == 1).sum()),
        "rasio_ketidakseimbangan": "1 : 8 (11.14% minoritas bermasalah)",
        "pencegahan_data_leakage": "Fitur rekening dan saldo diekstrak hanya dari transaksi SEBELUM tanggal pengajuan pinjaman"
    },
    "metrik_evaluasi_test_set": {
        "accuracy": round(acc, 4),
        "precision": round(prec, 4),
        "recall_sensitivitas": round(rec, 4),
        "specificity": round(specificity, 4),
        "f1_score": round(f1, 4),
        "roc_auc": round(auc, 4)
    },
    "evaluasi_cross_validation_5fold": {
        "mean_accuracy": round(float(np.mean(cv_acc)), 4),
        "mean_recall": round(float(np.mean(cv_rec)), 4),
        "mean_f1": round(float(np.mean(cv_f1)), 4),
        "mean_roc_auc": round(float(np.mean(cv_auc)), 4)
    },
    "confusion_matrix": {
        "true_negative": tn,
        "false_positive": fp,
        "false_negative": fn,
        "true_positive": tp,
        "total_test": len(y_test)
    },
    "fitur_paling_berpengaruh": feat_imp,
    "aturan_keputusan": tree_rules,
    "keterbatasan_model": [
        "Ukuran sampel total relatif kecil (hanya 682 pinjaman sepanjang 1993-1998).",
        "Ketidakseimbangan kelas tinggi (hanya 76 kasus pinjaman bermasalah atau 11.14%).",
        "Model cenderung mengorbankan sebagian Precision demi memperoleh Recall tinggi (agar tidak meloloskan nasabah berisiko gagal bayar).",
        "Perlu kalibrasi ambang batas probabilitas (threshold) sesuai kebijakan toleransi risiko masing-masing bank."
    ]
}

with open(DATA / "loan_model.json", "w", encoding="utf-8") as f:
    json.dump(loan_model_contract, f, ensure_ascii=False, indent=2)

print("\n=== TAHAP 4 SELESAI ===")
print("Tersimpan: data/loan_model.json")
