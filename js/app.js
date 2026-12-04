/**
 * Logika Dashboard Business Intelligence Bank Berka
 * Desain Bersih & Minimalis (Light Theme, Modern Raxon Style)
 * Tugas Akhir Business Intelligence (S1 Teknik Informatika, Universitas Negeri Malang)
 * Pengembang: Mukaromah dan Sevira
 */

// Konfigurasi Tema Plotly (Light Mode Bersih)
const PLOT_THEME = {
  paper_bgcolor: 'transparent',
  plot_bgcolor: 'transparent',
  font: { family: "'Plus Jakarta Sans', sans-serif", color: '#64748b', size: 11 },
  margin: { l: 45, r: 15, t: 30, b: 40 },
  gridcolor: '#f1f5f9',
  zerolinecolor: '#e2e8f0',
  colorway: ['#ff6b00', '#0ea5e9', '#10b981', '#f43f5e', '#8b5cf6', '#0f172a']
};

// Global Store
const store = {
  kpi: null,
  monthly: [],
  olap: [],
  rfmSegmen: [],
  rfmSampel: [],
  loanModel: null,
  dataQuality: null
};

// Helper Format Angka
function formatNominal(num) {
  if (num === null || num === undefined) return '-';
  const n = Number(num);
  if (Math.abs(n) >= 1e9) return (n / 1e9).toFixed(2) + ' Miliar';
  if (Math.abs(n) >= 1e6) return (n / 1e6).toFixed(2) + ' Juta';
  if (Math.abs(n) >= 1e3) return (n / 1e3).toFixed(1) + ' Ribu';
  return n.toLocaleString('id-ID');
}

function formatAngka(num) {
  if (num === null || num === undefined) return '-';
  return Number(num).toLocaleString('id-ID');
}

// Inisialisasi Aplikasi
document.addEventListener('DOMContentLoaded', async () => {
  setupAuth();
  setupNavigation();
  await loadAllData();
  renderCurrentPage();
  setupEventListeners();
});

// Autentikasi Sesi Portal Eksekutif
function setupAuth() {
  const overlay = document.getElementById('login-overlay');
  const form = document.getElementById('form-login');
  const btnLogout = document.getElementById('btn-logout');
  const navUsername = document.getElementById('nav-username');
  const navRole = document.getElementById('nav-role');
  const navAvatar = document.getElementById('nav-avatar');

  if (!overlay) return;

  // Cek apakah sesi login sudah aktif
  const savedAuth = sessionStorage.getItem('berka_auth');
  if (savedAuth) {
    try {
      const user = JSON.parse(savedAuth);
      if (navUsername) navUsername.textContent = user.name || 'Executive Analyst';
      if (navRole) navRole.textContent = user.role || 'Risk & BI Division';
      if (navAvatar) navAvatar.textContent = (user.name || 'EA').substring(0, 2).toUpperCase();
      overlay.classList.add('hidden');
    } catch (e) {
      overlay.classList.remove('hidden');
    }
  } else {
    overlay.classList.remove('hidden');
  }

  // Handle Form Submit Login
  if (form) {
    form.addEventListener('submit', (e) => {
      e.preventDefault();
      const roleSelect = document.getElementById('login-role');
      const roleVal = roleSelect ? roleSelect.value : 'Executive Management';
      const roleName = roleSelect ? roleSelect.options[roleSelect.selectedIndex].text : 'Executive Management';
      
      let titleName = 'Executive Director';
      let avatarInitial = 'ED';
      let targetTab = 'overview';

      if (roleVal === 'Risk Committee') {
        titleName = 'Credit Risk Officer';
        avatarInitial = 'RO';
        targetTab = 'loan';
      } else if (roleVal === 'BI Analyst') {
        titleName = 'BI Portfolio Analyst';
        avatarInitial = 'PA';
        targetTab = 'olap';
      }

      const userObj = {
        name: titleName,
        role: roleName,
        avatar: avatarInitial,
        targetTab: targetTab,
        loginTime: new Date().toISOString()
      };

      sessionStorage.setItem('berka_auth', JSON.stringify(userObj));
      if (navUsername) navUsername.textContent = userObj.name;
      if (navRole) navRole.textContent = userObj.role;
      if (navAvatar) navAvatar.textContent = userObj.avatar;

      overlay.classList.add('hidden');

      // Arahkan otomatis ke halaman prioritas sesuai peran
      window.location.hash = targetTab;
      switchPage(targetTab);
      window.dispatchEvent(new Event('resize'));
    });
  }

  // Handle Logout
  if (btnLogout) {
    btnLogout.addEventListener('click', () => {
      sessionStorage.removeItem('berka_auth');
      overlay.classList.remove('hidden');
    });
  }
}

// Navigasi Tab (Pill Style)
function setupNavigation() {
  const navLinks = document.querySelectorAll('.nav-link');
  navLinks.forEach(link => {
    link.addEventListener('click', (e) => {
      e.preventDefault();
      const targetId = link.getAttribute('data-target');
      window.location.hash = targetId;
      switchPage(targetId);
    });
  });

  window.addEventListener('hashchange', () => {
    const hash = window.location.hash.replace('#', '') || 'overview';
    switchPage(hash);
  });
}

function switchPage(pageId) {
  document.querySelectorAll('.page-section').forEach(sec => sec.classList.remove('active'));
  document.querySelectorAll('.nav-link').forEach(link => link.classList.remove('active'));

  const activeSec = document.getElementById(`page-${pageId}`) || document.getElementById('page-overview');
  const activeLink = document.querySelector(`.nav-link[data-target="${pageId}"]`) || document.querySelector('.nav-link[data-target="overview"]');

  if (activeSec) activeSec.classList.add('active');
  if (activeLink) activeLink.classList.add('active');

  window.dispatchEvent(new Event('resize'));
  renderCurrentPage(pageId);
}

// Muat Seluruh File Kontrak Data
async function loadAllData() {
  try {
    const resKpi = await fetch('data/kpi_summary.json');
    store.kpi = await resKpi.json();

    const resLoan = await fetch('data/loan_model.json');
    store.loanModel = await resLoan.json();

    const resDq = await fetch('data/data_quality.json');
    store.dataQuality = await resDq.json();

    const resMonthly = await fetch('data/monthly_trend.csv');
    const textMonthly = await resMonthly.text();
    store.monthly = Papa.parse(textMonthly, { header: true, dynamicTyping: true, skipEmptyLines: true }).data;

    const resOlap = await fetch('data/olap_cube.csv');
    const textOlap = await resOlap.text();
    store.olap = Papa.parse(textOlap, { header: true, dynamicTyping: true, skipEmptyLines: true }).data;

    const resRfmSeg = await fetch('data/rfm_segmen.csv');
    const textRfmSeg = await resRfmSeg.text();
    store.rfmSegmen = Papa.parse(textRfmSeg, { header: true, dynamicTyping: true, skipEmptyLines: true }).data;

    const resRfmSam = await fetch('data/rfm_sampel.csv');
    const textRfmSam = await resRfmSam.text();
    store.rfmSampel = Papa.parse(textRfmSam, { header: true, dynamicTyping: true, skipEmptyLines: true }).data;

    console.log('Seluruh file data agregasi berhasil dimuat.');
  } catch (err) {
    console.error('Kendala saat memuat data:', err);
  }
}

function renderCurrentPage(pageId) {
  const current = pageId || window.location.hash.replace('#', '') || 'overview';
  if (current === 'overview') renderPageOverview();
  else if (current === 'olap') renderPageOlap();
  else if (current === 'rfm') renderPageRfm();
  else if (current === 'loan') renderPageLoan();
  else if (current === 'quality') renderPageQuality();
  else if (current === 'architecture') renderPageArchitecture();
}

// ---------------------------------------------------------------------------
// 1. HALAMAN 1: OVERVIEW KPI
// ---------------------------------------------------------------------------
function renderPageOverview() {
  if (!store.kpi) return;
  const m = store.kpi.metrik_utama;

  // Stat Cards
  document.getElementById('kpi-rekening').textContent = formatAngka(m.total_rekening);
  document.getElementById('kpi-nasabah').textContent = formatAngka(m.total_nasabah);
  document.getElementById('kpi-transaksi').textContent = formatAngka(m.total_transaksi);
  document.getElementById('kpi-masuk').textContent = formatNominal(m.total_uang_masuk) + ' CZK';
  document.getElementById('kpi-keluar').textContent = formatNominal(m.total_uang_keluar) + ' CZK';
  document.getElementById('kpi-saldo').textContent = formatAngka(m.rata2_saldo_rekening) + ' CZK';
  document.getElementById('kpi-npl').textContent = m.persen_pinjaman_bermasalah + '%';
  document.getElementById('kpi-pinjaman').textContent = formatNominal(m.total_nominal_pinjaman) + ' CZK';

  // Net Profit / Surplus Likuiditas Bank (Uang Masuk - Uang Keluar)
  const netSurplus = m.total_uang_masuk - m.total_uang_keluar;
  const elSurplus = document.getElementById('kpi-surplus');
  if (elSurplus) elSurplus.textContent = formatNominal(netSurplus) + ' CZK';

  // Grafik 1: Tren Bulanan Finansial
  if (store.monthly.length > 0) {
    const bulan = store.monthly.map(d => d.tahun_bulan);
    const masuk = store.monthly.map(d => d.uang_masuk);
    const keluar = store.monthly.map(d => d.uang_keluar);
    const nTrans = store.monthly.map(d => d.n_transaksi);

    const traceMasuk = {
      x: bulan, y: masuk, name: 'Uang Masuk', type: 'bar',
      marker: { color: '#ff6b00', opacity: 0.9 }
    };
    const traceKeluar = {
      x: bulan, y: keluar, name: 'Uang Keluar', type: 'bar',
      marker: { color: '#cbd5e1' }
    };
    const traceTrans = {
      x: bulan, y: nTrans, name: 'Frekuensi Transaksi', type: 'scatter',
      mode: 'lines', yaxis: 'y2', line: { color: '#0f172a', width: 2 }
    };

    const layoutMonthly = {
      ...PLOT_THEME,
      barmode: 'group',
      xaxis: { title: 'Periode (Tahun-Bulan)', tickangle: -45, gridcolor: '#f1f5f9' },
      yaxis: { title: 'Nominal (CZK)', gridcolor: '#f1f5f9' },
      yaxis2: {
        title: 'Jumlah Transaksi', overlaying: 'y', side: 'right',
        showgrid: false, font: { color: '#0f172a' }
      },
      legend: { orientation: 'h', y: 1.15, x: 0 }
    };

    Plotly.newPlot('plot-monthly-trend', [traceMasuk, traceKeluar, traceTrans], layoutMonthly, { responsive: true });

    // Grafik 2: Rata-rata Saldo Rekening
    const saldo = store.monthly.map(d => d.rata2_saldo);
    const traceSaldo = {
      x: bulan, y: saldo, name: 'Rata-rata Saldo', type: 'scatter',
      mode: 'lines', fill: 'tozeroy',
      line: { color: '#ff6b00', width: 2.5 },
      fillcolor: 'rgba(255, 107, 0, 0.08)'
    };
    const layoutSaldo = {
      ...PLOT_THEME,
      xaxis: { title: 'Tahun-Bulan', tickangle: -45, gridcolor: '#f1f5f9' },
      yaxis: { title: 'Rata-rata Saldo (CZK)', gridcolor: '#f1f5f9' }
    };
    Plotly.newPlot('plot-saldo-trend', [traceSaldo], layoutSaldo, { responsive: true });
  }

  // Grafik 3: Status Pinjaman Donut
  const distLoan = store.kpi.distribusi_status_pinjaman;
  const traceLoan = {
    labels: Object.keys(distLoan),
    values: Object.values(distLoan),
    type: 'pie',
    hole: 0.65,
    marker: { colors: ['#10b981', '#0ea5e9', '#f59e0b', '#ef4444'] }
  };
  const layoutLoan = {
    ...PLOT_THEME,
    showlegend: true,
    legend: { orientation: 'h', y: -0.15 }
  };
  Plotly.newPlot('plot-loan-dist', [traceLoan], layoutLoan, { responsive: true });

  // Grafik 4: Demografi Gender
  const distGender = store.kpi.distribusi_gender;
  const traceGender = {
    labels: Object.keys(distGender),
    values: Object.values(distGender),
    type: 'pie',
    hole: 0.65,
    marker: { colors: ['#0f172a', '#ff6b00'] }
  };
  const layoutGender = {
    ...PLOT_THEME,
    showlegend: true,
    legend: { orientation: 'h', y: -0.15 }
  };
  Plotly.newPlot('plot-gender-dist', [traceGender], layoutGender, { responsive: true });
}

// ---------------------------------------------------------------------------
// 2. HALAMAN 2: EKSPLORASI OLAP (DRILL-DOWN, ROLL-UP, SLICING)
// ---------------------------------------------------------------------------
function renderPageOlap() {
  if (store.olap.length === 0) return;

  const selectWilayah = document.getElementById('olap-filter-wilayah');
  if (selectWilayah && selectWilayah.options.length <= 1) {
    const wilayahSet = new Set(store.olap.map(d => d.wilayah));
    wilayahSet.forEach(w => {
      const opt = document.createElement('option');
      opt.value = w;
      opt.textContent = w;
      selectWilayah.appendChild(opt);
    });
  }

  updateOlapCharts();
}

function updateOlapCharts() {
  const fTahun = document.getElementById('olap-filter-tahun').value;
  const fWilayah = document.getElementById('olap-filter-wilayah').value;
  const fArah = document.getElementById('olap-filter-arah').value;
  const fGranularitas = document.getElementById('olap-filter-waktu').value;

  let filtered = store.olap.filter(d => {
    if (fTahun !== 'SEMUA' && d.tahun !== Number(fTahun)) return false;
    if (fWilayah !== 'SEMUA' && d.wilayah !== fWilayah) return false;
    if (fArah !== 'SEMUA' && d.arah !== fArah) return false;
    return true;
  });

  const timeKey = fGranularitas;
  const aggTime = {};
  filtered.forEach(d => {
    const k = d[timeKey];
    if (!aggTime[k]) aggTime[k] = { nominal: 0, transaksi: 0 };
    aggTime[k].nominal += d.nominal;
    aggTime[k].transaksi += d.n_transaksi;
  });

  const timeLabels = Object.keys(aggTime).sort();
  const timeNominal = timeLabels.map(k => aggTime[k].nominal);
  const timeTrans = timeLabels.map(k => aggTime[k].transaksi);

  const traceTimeNom = {
    x: timeLabels, y: timeNominal, name: 'Volume Nominal (CZK)', type: 'bar',
    marker: { color: '#ff6b00', opacity: 0.85 }
  };
  const traceTimeCnt = {
    x: timeLabels, y: timeTrans, name: 'Jumlah Transaksi', type: 'scatter',
    mode: 'lines+markers', yaxis: 'y2', line: { color: '#0f172a', width: 2 }
  };

  const layoutTime = {
    ...PLOT_THEME,
    xaxis: { tickangle: -45, gridcolor: '#f1f5f9' },
    yaxis: { title: 'Nominal (CZK)', gridcolor: '#f1f5f9' },
    yaxis2: { title: 'Frekuensi', overlaying: 'y', side: 'right', showgrid: false },
    legend: { orientation: 'h', y: 1.15 }
  };
  Plotly.newPlot('plot-olap-time', [traceTimeNom, traceTimeCnt], layoutTime, { responsive: true });

  // Agregasi Operasi
  const aggOp = {};
  filtered.forEach(d => {
    const op = d.operasi;
    if (!aggOp[op]) aggOp[op] = 0;
    aggOp[op] += d.nominal;
  });

  const opLabels = Object.keys(aggOp);
  const opValues = opLabels.map(k => aggOp[k]);

  const traceOp = {
    labels: opLabels, values: opValues, type: 'pie', hole: 0.55,
    marker: { colors: ['#ff6b00', '#0ea5e9', '#10b981', '#8b5cf6', '#ef4444', '#cbd5e1'] }
  };
  const layoutOp = {
    ...PLOT_THEME,
    legend: { orientation: 'h', y: -0.15 }
  };
  Plotly.newPlot('plot-olap-operation', [traceOp], layoutOp, { responsive: true });

  // Agregasi Per Wilayah
  const aggReg = {};
  filtered.forEach(d => {
    const r = d.wilayah;
    if (!aggReg[r]) aggReg[r] = { masuk: 0, keluar: 0 };
    if (d.arah === 'Masuk') aggReg[r].masuk += d.nominal;
    else aggReg[r].keluar += d.nominal;
  });

  const regLabels = Object.keys(aggReg);
  const regMasuk = regLabels.map(k => aggReg[k].masuk);
  const regKeluar = regLabels.map(k => aggReg[k].keluar);

  const traceRegMasuk = {
    x: regLabels, y: regMasuk, name: 'Uang Masuk', type: 'bar', marker: { color: '#ff6b00' }
  };
  const traceRegKeluar = {
    x: regLabels, y: regKeluar, name: 'Uang Keluar', type: 'bar', marker: { color: '#cbd5e1' }
  };

  const layoutReg = {
    ...PLOT_THEME,
    barmode: 'group',
    xaxis: { tickangle: -30, gridcolor: '#f1f5f9' },
    yaxis: { title: 'Nominal (CZK)', gridcolor: '#f1f5f9' },
    legend: { orientation: 'h', y: 1.15 }
  };
  Plotly.newPlot('plot-olap-region', [traceRegMasuk, traceRegKeluar], layoutReg, { responsive: true });

  renderOlapTable(filtered.slice(0, 15));
}

function renderOlapTable(rows) {
  const tbody = document.getElementById('olap-table-body');
  if (!tbody) return;
  tbody.innerHTML = '';
  rows.forEach(r => {
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td>${r.tahun_bulan}</td>
      <td><span class="badge neutral">${r.kuartal}</span></td>
      <td>${r.wilayah}</td>
      <td><span class="badge ${r.gender === 'Laki-laki' ? 'neutral' : 'orange'}">${r.gender}</span></td>
      <td><span class="badge ${r.arah === 'Masuk' ? 'orange' : 'neutral'}">${r.arah}</span></td>
      <td>${r.operasi}</td>
      <td style="text-align: right;">${formatAngka(r.n_transaksi)}</td>
      <td style="text-align: right; font-weight: 700;">${formatAngka(Math.round(r.nominal))} CZK</td>
    `;
    tbody.appendChild(tr);
  });
}

// ---------------------------------------------------------------------------
// 3. HALAMAN 3: SEGMENTASI RFM
// ---------------------------------------------------------------------------
function renderPageRfm() {
  if (store.rfmSegmen.length === 0) return;

  const total = store.rfmSegmen.reduce((sum, segment) => sum + segment.n_rekening, 0);
  document.getElementById('rfm-population').textContent = `${formatAngka(total)} rekening dalam analisis RFM; ${formatAngka(store.rfmSampel.length)} rekening ditampilkan pada grafik sampel.`;

  const tbody = document.getElementById('rfm-table-body');
  if (tbody) {
    tbody.innerHTML = '';
    store.rfmSegmen.forEach(s => {
      const tr = document.createElement('tr');
      let badgeClass = 'neutral';
      if (s.segmen === 'Champions') badgeClass = 'orange';
      if (s.segmen === 'Loyal') badgeClass = 'info';
      if (s.segmen === 'At-Risk') badgeClass = 'warning';
      if (s.segmen.includes('Low')) badgeClass = 'danger';

      tr.innerHTML = `
        <td><span class="badge ${badgeClass}" style="font-size: 0.8rem;">${s.segmen}</span></td>
        <td style="text-align: right; font-weight: 700;">${formatAngka(s.n_rekening)}</td>
        <td style="text-align: right;">${s.persen_rekening}%</td>
        <td style="text-align: right;">${s.avg_recency} hari</td>
        <td style="text-align: right;">${s.avg_frequency} kali</td>
        <td style="text-align: right;">${formatAngka(Math.round(s.avg_monetary))} CZK</td>
        <td style="text-align: right; font-weight: 700; color: #ff6b00;">${formatNominal(s.total_monetary)} CZK</td>
      `;
      tbody.appendChild(tr);
    });
  }

  // Grafik 1: Proporsi Rekening & Kontribusi Dana Segmen
  const segNames = store.rfmSegmen.map(s => s.segmen);
  const segCust = store.rfmSegmen.map(s => s.n_rekening);
  const segMoney = store.rfmSegmen.map(s => s.total_monetary);

  const traceSegPie = {
    labels: segNames, values: segCust, type: 'pie', hole: 0.6,
    domain: { x: [0, 0.48] },
    marker: { colors: ['#ff6b00', '#0ea5e9', '#f59e0b', '#cbd5e1'] },
    name: 'Populasi Rekening'
  };
  const traceMonPie = {
    labels: segNames, values: segMoney, type: 'pie', hole: 0.6,
    domain: { x: [0.52, 1] },
    marker: { colors: ['#ff6b00', '#0ea5e9', '#f59e0b', '#cbd5e1'] },
    name: 'Volume Transaksi'
  };
  const layoutRfmPies = {
    ...PLOT_THEME,
    annotations: [
      { text: 'Rekening', x: 0.22, y: 0.5, showarrow: false, font: { size: 13, color: '#0f172a', weight: '700' } },
      { text: 'Volume', x: 0.78, y: 0.5, showarrow: false, font: { size: 13, color: '#0f172a', weight: '700' } }
    ],
    showlegend: true,
    legend: { orientation: 'h', y: -0.1 }
  };
  Plotly.newPlot('plot-rfm-composition', [traceSegPie, traceMonPie], layoutRfmPies, { responsive: true });

  // Grafik 2: Scatter Plot Sebaran Rekening
  if (store.rfmSampel.length > 0) {
    const colorsMap = {
      'Champions': '#ff6b00',
      'Loyal': '#0ea5e9',
      'At-Risk': '#f59e0b',
      'New / Low Value': '#94a3b8'
    };

    const tracesScatter = [];
    ['Champions', 'Loyal', 'At-Risk', 'New / Low Value'].forEach(seg => {
      const pts = store.rfmSampel.filter(d => d.segmen === seg);
      tracesScatter.push({
        x: pts.map(d => d.recency_days),
        y: pts.map(d => d.monetary),
        mode: 'markers',
        name: seg,
        text: pts.map(d => `Rekening #${d.account_id}<br>Frek: ${d.frequency}x<br>Wilayah: ${d.wilayah}`),
        marker: {
          color: colorsMap[seg],
          size: pts.map(d => Math.min(Math.max(d.frequency / 4, 6), 22)),
          opacity: 0.8
        }
      });
    });

    const layoutScatter = {
      ...PLOT_THEME,
      xaxis: { title: 'Recency (Hari sejak transaksi terakhir)', gridcolor: '#f1f5f9' },
      yaxis: { title: 'Monetary (Total Nominal Transaksi)', type: 'log', gridcolor: '#f1f5f9' },
      legend: { orientation: 'h', y: 1.15 }
    };
    Plotly.newPlot('plot-rfm-scatter', tracesScatter, layoutScatter, { responsive: true });
  }
}

// ---------------------------------------------------------------------------
// 4. HALAMAN 4: PREDIKSI PINJAMAN BERMASALAH (DECISION TREE)
// ---------------------------------------------------------------------------
function renderPageLoan() {
  if (!store.loanModel) return;
  const lm = store.loanModel;
  const m = lm.metrik_evaluasi_test_set;
  document.getElementById('sim-model-note').textContent =
    'Skor kelas berbobot belum dikalibrasi sebagai probabilitas gagal bayar. ' +
    (lm.presisi_aturan === 'full'
      ? 'Ambang keputusan menggunakan presisi penuh hasil pelatihan.'
      : 'Ekspor lama membulatkan ambang ke 2 desimal; hasil dekat batas dapat berbeda dari model Python.');

  document.getElementById('loan-acc').textContent = (m.accuracy * 100).toFixed(1) + '%';
  document.getElementById('loan-recall').textContent = (m.recall_sensitivitas * 100).toFixed(1) + '%';
  document.getElementById('loan-auc').textContent = m.roc_auc.toFixed(3);
  document.getElementById('loan-spec').textContent = (m.specificity * 100).toFixed(1) + '%';

  // Confusion Matrix Heatmap
  const cm = lm.confusion_matrix;
  const zValues = [[cm.true_negative, cm.false_positive], [cm.false_negative, cm.true_positive]];
  const textValues = [
    [`Lancar Sahih (TN)<br><strong>${cm.true_negative}</strong>`, `Salah Deteksi (FP)<br><strong>${cm.false_positive}</strong>`],
    [`Lolos Gagal (FN)<br><strong>${cm.false_negative}</strong>`, `Deteksi Akurat (TP)<br><strong>${cm.true_positive}</strong>`]
  ];

  const traceCm = {
    z: zValues,
    x: ['Prediksi: Lancar', 'Prediksi: Bermasalah'],
    y: ['Aktual: Lancar', 'Aktual: Bermasalah'],
    text: textValues,
    texttemplate: '%{text}',
    textfont: { size: 13, color: '#ffffff' },
    type: 'heatmap',
    colorscale: [[0, '#cbd5e1'], [0.4, '#64748b'], [1, '#0f172a']],
    showscale: false
  };

  const layoutCm = {
    ...PLOT_THEME,
    xaxis: { side: 'bottom' },
    yaxis: { autorange: 'reversed' }
  };
  Plotly.newPlot('plot-confusion-matrix', [traceCm], layoutCm, { responsive: true });

  // Feature Importance Horizontal Bar
  const fi = lm.fitur_paling_berpengaruh;
  const traceFi = {
    x: fi.map(f => f.persen_importance).reverse(),
    y: fi.map(f => f.nama_id).reverse(),
    type: 'bar',
    orientation: 'h',
    marker: {
      color: fi.map((f, i) => i === 0 ? '#ff6b00' : '#0f172a').reverse()
    }
  };
  const layoutFi = {
    ...PLOT_THEME,
    xaxis: { title: 'Tingkat Kepentingan (%)', gridcolor: '#f1f5f9' },
    margin: { l: 240, r: 15, t: 30, b: 40 }
  };
  Plotly.newPlot('plot-feature-importance', [traceFi], layoutFi, { responsive: true });

  // Decision Tree Rules
  const rulesContainer = document.getElementById('tree-rules-container');
  if (rulesContainer) {
    rulesContainer.innerHTML = '';
    lm.aturan_keputusan.forEach((r, idx) => {
      const card = document.createElement('div');
      const isRisk = r.prediksi.includes('Tinggi');
      card.className = 'info-card';
      card.style.borderLeftColor = isRisk ? '#ef4444' : '#10b981';
      card.innerHTML = `
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.35rem;">
          <span style="font-weight: 700; color: #0f172a; font-size: 0.88rem;">Aturan Keputusan #${idx + 1}</span>
          <span class="badge ${isRisk ? 'danger' : 'success'}">${r.prediksi}</span>
        </div>
        <p style="color: #475569; font-size: 0.82rem; margin-bottom: 0.35rem;">
          <strong>Kondisi:</strong> IF ${r.jalur_kondisi.join(' <span style="color: #ff6b00; font-weight: 700;">AND</span> ')}
        </p>
        <p style="font-size: 0.75rem; color: #94a3b8;">
          Skor kelas bermasalah (berbobot): <strong>${(r.probabilitas_bermasalah * 100).toFixed(1)}%</strong> | Sampel pelatihan pada daun: ${r.sampel_daun} pinjaman
        </p>
      `;
      rulesContainer.appendChild(card);
    });
  }
}

// Simulator mengikuti aturan hasil pelatihan, tanpa ambang atau skor manual.
function jalankanSimulasi() {
  const result = document.getElementById('sim-result');
  result.style.display = 'block';
  result.replaceChildren();
  try {
    const values = {};
    for (const id of ['sim-min-bal', 'sim-n-trans', 'sim-payments', 'sim-salary', 'sim-avg-bal', 'sim-min-prior']) {
      const input = document.getElementById(id);
      if (!input.checkValidity() || !Number.isFinite(input.valueAsNumber)) {
        input.reportValidity();
        throw new Error('Isi semua indikator dengan angka yang valid. Gaji harus lebih dari nol dan jumlah transaksi harus bilangan bulat nonnegatif.');
      }
      values[id] = input.valueAsNumber;
    }
    if (values['sim-salary'] <= 0 || values['sim-payments'] < 0 ||
        values['sim-n-trans'] < 0 || !Number.isInteger(values['sim-n-trans'])) {
      throw new Error('Gaji harus lebih dari nol; angsuran dan jumlah transaksi tidak boleh negatif. Jumlah transaksi harus bilangan bulat.');
    }
    if (values['sim-min-prior'] > values['sim-min-bal'] || values['sim-min-bal'] > values['sim-avg-bal']) {
      throw new Error('Saldo minimum seluruh riwayat harus lebih kecil atau sama dengan saldo minimum 3 bulan, dan saldo minimum 3 bulan harus lebih kecil atau sama dengan rata-rata saldo 3 bulan.');
    }
    const prediction = BerkaAnalytics.predictLoan(store.loanModel, {
      min_balance_3m: values['sim-min-bal'],
      n_trans_prior: values['sim-n-trans'],
      ratio_payments_salary: Math.round(values['sim-payments'] / values['sim-salary'] * 10000) / 10000,
      avg_balance_3m: values['sim-avg-bal'],
      min_balance_prior: values['sim-min-prior'],
      has_negative_balance: values['sim-min-prior'] < 0 ? 1 : 0
    });
    const isRisk = prediction.rule.prediksi.includes('Tinggi');
    result.style.backgroundColor = isRisk ? 'rgba(239, 68, 68, 0.1)' : 'rgba(16, 185, 129, 0.1)';
    result.style.border = `1px solid ${isRisk ? '#ef4444' : '#10b981'}`;
    const heading = document.createElement('h4');
    heading.style.color = isRisk ? '#f87171' : '#34d399';
    heading.textContent = `Hasil aturan model: ${prediction.rule.prediksi}`;
    const score = document.createElement('p');
    score.textContent = `Skor kelas bermasalah (berbobot): ${(prediction.probability * 100).toFixed(1)}%.`;
    const explanation = document.createElement('p');
    explanation.textContent = `Kondisi yang terpenuhi: ${prediction.rule.jalur_kondisi.join(' DAN ')}.`;
    result.append(heading, score, explanation);
  } catch (error) {
    result.style.backgroundColor = 'rgba(239, 68, 68, 0.1)';
    result.style.border = '1px solid #ef4444';
    result.textContent = error.message;
  }
}

// ---------------------------------------------------------------------------
// 5. HALAMAN 5: KUALITAS DATA & TATA KELOLA
// ---------------------------------------------------------------------------
function renderPageQuality() {
  if (!store.dataQuality) return;
  const dq = store.dataQuality;

  document.getElementById('dq-total-checks').textContent = dq.ringkasan.total_pemeriksaan;
  const progress = BerkaAnalytics.qualityProgress(dq.isu);
  document.getElementById('dq-clean-post').textContent = progress.percent === null ? 'Tidak ada isu' : `${formatAngka(Number(progress.percent.toFixed(1)))}%`;
  document.getElementById('dq-issues-pre').textContent = progress.total;
  document.getElementById('dq-progress-detail').textContent = `${progress.resolved} dari ${progress.total} isu ditangani menurut catatan audit (termasuk nilai yang dipertahankan sah).`;

  renderQualityTable(dq.isu);

  const selectDim = document.getElementById('dq-filter-dimensi');
  if (selectDim && selectDim.options.length <= 1) {
    const dimSet = new Set(dq.isu.map(d => d.dimensi));
    dimSet.forEach(dim => {
      const opt = document.createElement('option');
      opt.value = dim;
      opt.textContent = dim;
      selectDim.appendChild(opt);
    });
  }
}

function renderQualityTable(issues) {
  const tbody = document.getElementById('dq-table-body');
  if (!tbody) return;
  tbody.innerHTML = '';

  const filterDim = document.getElementById('dq-filter-dimensi').value;
  const searchText = (document.getElementById('dq-search').value || '').toLowerCase();

  const filtered = issues.filter(item => {
    if (filterDim !== 'SEMUA' && item.dimensi !== filterDim) return false;
    if (searchText && !item.isu.toLowerCase().includes(searchText) && !item.kolom.toLowerCase().includes(searchText) && !item.tabel.toLowerCase().includes(searchText)) return false;
    return true;
  });

  filtered.forEach(it => {
    const tr = document.createElement('tr');
    const isCleaned = BerkaAnalytics.isResolved(it);
    tr.innerHTML = `
      <td><strong>${it.id}</strong></td>
      <td><code style="background: #f1f5f9; padding: 0.2rem 0.4rem; border-radius: 4px; color: #0f172a;">${it.tabel}.${it.kolom}</code></td>
      <td><span class="badge neutral">${it.dimensi}</span></td>
      <td>${it.isu}</td>
      <td style="text-align: right; color: #ef4444; font-weight: 700;">${it.jumlah_sebelum !== null ? formatAngka(it.jumlah_sebelum) : '-'}</td>
      <td style="text-align: right; color: #10b981; font-weight: 700;">${Number.isFinite(it.jumlah_sesudah) ? formatAngka(it.jumlah_sesudah) : 'Belum diperiksa'}</td>
      <td><span class="badge ${isCleaned ? 'success' : 'warning'}">${isCleaned ? it.status_cleansing : 'Belum terselesaikan'}</span></td>
      <td style="font-size: 0.8rem; color: #64748b;">${it.penanganan}</td>
    `;
    tbody.appendChild(tr);
  });
}

// ---------------------------------------------------------------------------
// 6. HALAMAN 6: ARSITEKTUR BI
// ---------------------------------------------------------------------------
function renderPageArchitecture() {
  // Static content in HTML
}

// Event Listeners
function setupEventListeners() {
  const olapFilters = ['olap-filter-tahun', 'olap-filter-wilayah', 'olap-filter-arah', 'olap-filter-waktu'];
  olapFilters.forEach(id => {
    const el = document.getElementById(id);
    if (el) el.addEventListener('change', updateOlapCharts);
  });

  const dqFilter = document.getElementById('dq-filter-dimensi');
  if (dqFilter) dqFilter.addEventListener('change', () => renderQualityTable(store.dataQuality.isu));
  const dqSearch = document.getElementById('dq-search');
  if (dqSearch) dqSearch.addEventListener('input', () => renderQualityTable(store.dataQuality.isu));

  const btnSim = document.getElementById('btn-simulasi');
  if (btnSim) btnSim.addEventListener('click', jalankanSimulasi);
}
