// Logika analisis murni: dipakai dashboard dan pengujian Node.js.
const BerkaAnalytics = (() => {
  const featureLabels = {
    min_balance_3m: 'Saldo Minimum 3 Bulan Terakhir',
    has_negative_balance: 'Pernah Mengalami Saldo Negatif / Cerukan',
    ratio_payments_salary: 'Rasio Angsuran terhadap Gaji Wilayah',
    n_trans_prior: 'Frekuensi Transaksi Sebelum Pinjaman',
    avg_balance_3m: 'Rata-rata Saldo 3 Bulan Terakhir',
    min_balance_prior: 'Saldo Minimum Sebelum Pinjaman'
  };

  function conditionsFor(rule) {
    if (Array.isArray(rule.kondisi)) return rule.kondisi;
    // Kompatibilitas ekspor lama; ambang di teks telah dibulatkan 2 desimal.
    if (!Array.isArray(rule.jalur_kondisi)) throw new Error('Aturan model tidak tersedia.');
    return rule.jalur_kondisi.map(text => {
      const match = text.match(/^(.+) (<=|>) (-?\d+(?:\.\d+)?)$/);
      const feature = match && Object.keys(featureLabels).find(key => featureLabels[key] === match[1]);
      if (!feature) throw new Error('Format aturan model tidak dikenali.');
      return { fitur: feature, operator: match[2], ambang: Number(match[3]) };
    });
  }

  function predictLoan(model, features) {
    if (!model || !Array.isArray(model.aturan_keputusan) || !model.aturan_keputusan.length) {
      throw new Error('Model belum tersedia. Muat ulang halaman setelah data selesai dimuat.');
    }
    const rules = model.aturan_keputusan.map(rule => ({ rule, conditions: conditionsFor(rule) }));
    // Validasi seluruh fitur terlebih dahulu; jangan menebak nilai yang hilang.
    rules.forEach(({ conditions }) => {
      if (!conditions.length) throw new Error('Aturan model kosong.');
      conditions.forEach(c => {
        if (!Number.isFinite(c.ambang) || !['<=', '>'].includes(c.operator)) {
          throw new Error('Ambang atau operator model tidak valid.');
        }
        if (!Number.isFinite(features[c.fitur])) {
          throw new Error(`Fitur belum valid: ${featureLabels[c.fitur] || c.fitur}.`);
        }
      });
    });
    const matched = rules.filter(({ conditions }) => conditions.every(c => {
      // scikit-learn mengonversi input DecisionTree ke float32 saat predict.
      const value = model.presisi_aturan === 'full' ? Math.fround(features[c.fitur]) : features[c.fitur];
      return c.operator === '<=' ? value <= c.ambang : value > c.ambang;
    }));
    if (matched.length !== 1) throw new Error('Tidak ditemukan satu aturan model yang cocok.');
    const rule = matched[0].rule;
    const probability = rule.probabilitas_bermasalah;
    if (!Number.isFinite(probability) || probability < 0 || probability > 1) {
      throw new Error('Skor model tidak valid.');
    }
    return { rule, probability, rounded: model.presisi_aturan !== 'full' };
  }

  function isResolved(issue) {
    return Number.isFinite(issue.jumlah_sesudah) && issue.jumlah_sesudah >= 0 && (
      (issue.jumlah_sesudah === 0 && ['Selesai dibersihkan', 'Lolos validasi'].includes(issue.status_cleansing)) ||
      issue.status_cleansing === 'Dipertahankan sah'
    );
  }

  function qualityProgress(issues) {
    const problems = issues.filter(issue => issue.status === 'isu' || issue.jumlah_sebelum > 0);
    const resolved = problems.filter(isResolved).length;
    return { total: problems.length, resolved, percent: problems.length ? resolved / problems.length * 100 : null };
  }

  return { predictLoan, qualityProgress, isResolved };
})();

if (typeof module !== 'undefined' && module.exports) module.exports = BerkaAnalytics;
