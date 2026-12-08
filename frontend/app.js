const GRADE_COLORS = {
  A: "#10B981",
  B: "#F59E0B",
  C: "#EF4444",
};

const CHART_GRID = "#2A2F37";
const CHART_TEXT = "#9BA3B0";

Chart.defaults.color = CHART_TEXT;
Chart.defaults.font.family = "'IBM Plex Sans', system-ui, sans-serif";
Chart.defaults.font.size = 11;

let charts = {};
let staticLots = null;
let currentScorecard = [];

function getFilterParams() {
  const params = new URLSearchParams();
  const start = document.getElementById("start-date").value;
  const end = document.getElementById("end-date").value;
  const commodity = document.getElementById("commodity-select").value;
  const region = document.getElementById("region-select").value;
  if (start) params.set("start_date", start);
  if (end) params.set("end_date", end);
  if (commodity) params.set("commodity", commodity);
  if (region) params.set("region", region);
  return params;
}

function computeStaticData(lots, params) {
  const start = params.get("start_date");
  const end = params.get("end_date");
  const commodity = params.get("commodity");
  const region = params.get("region");

  const filtered = lots.filter((row) => {
    if (start && row.receipt_date < start) return false;
    if (end && row.receipt_date > end) return false;
    if (commodity && commodity !== "All" && row.commodity !== commodity) return false;
    if (region && region !== "All" && row.region !== region) return false;
    return true;
  });

  if (!filtered.length) {
    return {
      kpis: { ppm: 0, otd_pct: 0, lar_pct: 0, total_lots: 0, open_scars: 0 },
      scorecard: [],
      pareto: [],
      trends: [],
    };
  }

  let totalInspected = 0;
  let totalDefective = 0;
  let onTimeCount = 0;
  let acceptedCount = 0;
  let openScars = 0;

  const bySupplier = new Map();
  const byDefect = new Map();
  const byMonth = new Map();

  for (const r of filtered) {
    totalInspected += r.inspected_qty;
    totalDefective += r.defective_qty;
    const onTime = r.actual_delivery_date <= r.promised_date ? 1 : 0;
    const accepted = r.lot_status === "Accepted" ? 1 : 0;
    const rejected = r.lot_status === "Rejected" ? 1 : 0;
    const openScar = r.scar_status === "Open" ? 1 : 0;

    onTimeCount += onTime;
    acceptedCount += accepted;
    openScars += openScar;

    if (!bySupplier.has(r.supplier_id)) {
      bySupplier.set(r.supplier_id, {
        supplier_id: r.supplier_id,
        supplier_name: r.supplier_name,
        commodity: r.commodity,
        region: r.region,
        total_lots: 0,
        total_lot_qty: 0,
        total_inspected_qty: 0,
        total_defective_qty: 0,
        on_time_lots: 0,
        accepted_lots: 0,
        rejected_lots: 0,
        open_scars: 0,
      });
    }
    const s = bySupplier.get(r.supplier_id);
    s.total_lots += 1;
    s.total_lot_qty += r.lot_qty;
    s.total_inspected_qty += r.inspected_qty;
    s.total_defective_qty += r.defective_qty;
    s.on_time_lots += onTime;
    s.accepted_lots += accepted;
    s.rejected_lots += rejected;
    s.open_scars += openScar;

    if (r.defect_type && r.defect_type !== "None") {
      byDefect.set(r.defect_type, (byDefect.get(r.defect_type) || 0) + r.defective_qty);
    }

    const month = r.receipt_date.slice(0, 7);
    if (!byMonth.has(month)) {
      byMonth.set(month, { month, total_lots: 0, inspected: 0, defective: 0, on_time: 0 });
    }
    const m = byMonth.get(month);
    m.total_lots += 1;
    m.inspected += r.inspected_qty;
    m.defective += r.defective_qty;
    m.on_time += onTime;
  }

  const scorecard = Array.from(bySupplier.values())
    .map((s) => {
      const ppm = s.total_inspected_qty ? Math.round(((s.total_defective_qty / s.total_inspected_qty) * 1_000_000) * 100) / 100 : 0;
      const otd_pct = Math.round((s.on_time_lots / s.total_lots) * 10000) / 100;
      const lar_pct = Math.round((s.accepted_lots / s.total_lots) * 10000) / 100;
      const ppmScore = Math.max(0, 100 - ppm / 100);
      const composite_score = Math.round((0.5 * ppmScore + 0.3 * otd_pct + 0.2 * lar_pct) * 100) / 100;
      const grade = composite_score >= 90 ? "A" : composite_score >= 75 ? "B" : "C";
      return { ...s, ppm, otd_pct, lar_pct, composite_score, grade };
    })
    .sort((a, b) => b.composite_score - a.composite_score);

  const totalDefectUnits = Array.from(byDefect.values()).reduce((a, b) => a + b, 0);
  let cum = 0;
  const pareto = Array.from(byDefect.entries())
    .sort((a, b) => b[1] - a[1])
    .map(([defect_type, defective_qty]) => {
      const pct_share = totalDefectUnits ? (defective_qty / totalDefectUnits) * 100 : 0;
      cum += pct_share;
      return {
        defect_type,
        defective_qty,
        pct_share: Math.round(pct_share * 100) / 100,
        cum_pct: Math.round(cum * 100) / 100,
      };
    });

  const trends = Array.from(byMonth.values())
    .sort((a, b) => a.month.localeCompare(b.month))
    .map((m) => ({
      month: m.month,
      ppm: m.inspected ? Math.round(((m.defective / m.inspected) * 1_000_000) * 100) / 100 : 0,
      otd_pct: Math.round((m.on_time / m.total_lots) * 10000) / 100,
      total_lots: m.total_lots,
    }));

  return {
    kpis: {
      ppm: totalInspected ? Math.round(((totalDefective / totalInspected) * 1_000_000) * 10) / 10 : 0,
      otd_pct: Math.round((onTimeCount / filtered.length) * 1000) / 10,
      lar_pct: Math.round((acceptedCount / filtered.length) * 1000) / 10,
      total_lots: filtered.length,
      open_scars: openScars,
    },
    scorecard,
    pareto,
    trends,
  };
}

function updateExportLink(params) {
  const btn = document.getElementById("export-btn");
  if (!staticLots) {
    btn.href = `/api/export?${params.toString()}`;
    return;
  }
  if (!currentScorecard.length) return;
  const headers = Object.keys(currentScorecard[0]);
  const csv = [
    headers.join(","),
    ...currentScorecard.map((row) => headers.map((h) => JSON.stringify(row[h] ?? "")).join(",")),
  ].join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  btn.href = URL.createObjectURL(blob);
  btn.download = "supplier_quality_scorecard.csv";
}

function renderKPIs(kpis) {
  document.getElementById("kpi-ppm").textContent = kpis.ppm.toLocaleString("en-US", {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  });
  document.getElementById("kpi-otd").textContent = `${kpis.otd_pct.toFixed(1)}%`;
  document.getElementById("kpi-lar").textContent = `${kpis.lar_pct.toFixed(1)}%`;
  document.getElementById("kpi-lots").textContent = kpis.total_lots.toLocaleString("en-US");
  document.getElementById("kpi-scars").textContent = kpis.open_scars;
}

function destroyChart(key) {
  if (charts[key]) {
    charts[key].destroy();
  }
}

function renderScoreChart(scorecard) {
  destroyChart("score");
  const sorted = [...scorecard].sort((a, b) => a.composite_score - b.composite_score);
  charts.score = new Chart(document.getElementById("scoreChart"), {
    type: "bar",
    data: {
      labels: sorted.map((s) => s.supplier_name),
      datasets: [
        {
          label: "Composite Score",
          data: sorted.map((s) => s.composite_score),
          backgroundColor: sorted.map((s) => GRADE_COLORS[s.grade] || "#38BDF8"),
          borderRadius: 4,
        },
      ],
    },
    options: {
      indexAxis: "y",
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { min: 0, max: 100, grid: { color: CHART_GRID } },
        y: { grid: { display: false } },
      },
    },
  });
}

function renderQuadChart(scorecard) {
  destroyChart("quad");
  const datasets = ["A", "B", "C"].map((grade) => ({
    label: `Grade ${grade}`,
    data: scorecard
      .filter((s) => s.grade === grade)
      .map((s) => ({
        x: s.otd_pct,
        y: s.ppm,
        r: Math.max(5, Math.sqrt(s.total_lot_qty) / 14),
        name: s.supplier_name,
      })),
    backgroundColor: GRADE_COLORS[grade],
  }));

  charts.quad = new Chart(document.getElementById("quadChart"), {
    type: "bubble",
    data: { datasets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        tooltip: {
          callbacks: {
            label: (c) => `${c.raw.name}: ${c.raw.y.toLocaleString()} PPM, ${c.raw.x}% OTD`,
          },
        },
      },
      scales: {
        x: { title: { display: true, text: "On-Time Delivery (%)" }, grid: { color: CHART_GRID } },
        y: { title: { display: true, text: "Defect Rate (PPM)" }, grid: { color: CHART_GRID } },
      },
    },
  });
}

function renderParetoChart(pareto) {
  destroyChart("pareto");
  charts.pareto = new Chart(document.getElementById("paretoChart"), {
    data: {
      labels: pareto.map((p) => p.defect_type),
      datasets: [
        {
          type: "bar",
          label: "Defective Units",
          data: pareto.map((p) => p.defective_qty),
          backgroundColor: "#38BDF8",
          borderRadius: 4,
          yAxisID: "y",
        },
        {
          type: "line",
          label: "Cumulative %",
          data: pareto.map((p) => p.cum_pct),
          borderColor: "#EF4444",
          backgroundColor: "#EF4444",
          tension: 0.25,
          yAxisID: "y1",
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        x: { grid: { display: false } },
        y: { position: "left", grid: { color: CHART_GRID } },
        y1: { position: "right", min: 0, max: 105, grid: { display: false } },
      },
    },
  });
}

function renderTrendChart(trends) {
  destroyChart("trend");
  charts.trend = new Chart(document.getElementById("trendChart"), {
    data: {
      labels: trends.map((t) => t.month),
      datasets: [
        {
          type: "bar",
          label: "PPM",
          data: trends.map((t) => t.ppm),
          backgroundColor: "#475569",
          borderRadius: 4,
          yAxisID: "y",
        },
        {
          type: "line",
          label: "OTD %",
          data: trends.map((t) => t.otd_pct),
          borderColor: "#10B981",
          backgroundColor: "#10B981",
          tension: 0.25,
          yAxisID: "y1",
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        x: { grid: { display: false } },
        y: { position: "left", grid: { color: CHART_GRID } },
        y1: { position: "right", min: 0, max: 105, grid: { display: false } },
      },
    },
  });
}

function renderTable(scorecard) {
  const tbody = document.getElementById("scorecard-body");
  document.getElementById("table-count").textContent = `${scorecard.length} suppliers`;
  tbody.innerHTML = scorecard
    .map(
      (s) => `
      <tr>
        <td>${s.supplier_id}</td>
        <td>${s.supplier_name}</td>
        <td>${s.commodity}</td>
        <td>${s.region}</td>
        <td class="num">${s.total_lots}</td>
        <td class="num">${s.ppm.toLocaleString("en-US", { minimumFractionDigits: 1 })}</td>
        <td class="num">${s.otd_pct.toFixed(1)}%</td>
        <td class="num">${s.lar_pct.toFixed(1)}%</td>
        <td class="num">${s.rejected_lots}</td>
        <td class="num">${s.open_scars}</td>
        <td class="num">${s.composite_score.toFixed(1)}</td>
        <td><span class="grade-tag grade-${s.grade}">${s.grade}</span></td>
      </tr>
    `
    )
    .join("");
}

async function loadScorecard() {
  const params = getFilterParams();
  let data;
  if (staticLots) {
    data = computeStaticData(staticLots, params);
  } else {
    const res = await fetch(`/api/scorecard?${params.toString()}`);
    data = await res.json();
  }
  currentScorecard = data.scorecard;
  updateExportLink(params);
  renderKPIs(data.kpis);
  renderScoreChart(data.scorecard);
  renderQuadChart(data.scorecard);
  renderParetoChart(data.pareto);
  renderTrendChart(data.trends);
  renderTable(data.scorecard);
}

async function init() {
  let filters;
  try {
    const res = await fetch("/api/filters");
    if (!res.ok) throw new Error("API unavailable");
    filters = await res.json();
  } catch {
    const res = await fetch("./data/lots.json");
    staticLots = await res.json();
    // Without the API the KPIs are computed in the browser from a JSON snapshot.
    document.getElementById("data-source").textContent = "Static snapshot (no backend)";
    const dates = staticLots.map((r) => r.receipt_date).sort();
    filters = {
      min_date: dates[0],
      max_date: dates[dates.length - 1],
      commodities: [...new Set(staticLots.map((r) => r.commodity))].sort(),
      regions: [...new Set(staticLots.map((r) => r.region))].sort(),
    };
  }

  const startEl = document.getElementById("start-date");
  const endEl = document.getElementById("end-date");
  startEl.min = filters.min_date;
  startEl.max = filters.max_date;
  startEl.value = filters.min_date;
  endEl.min = filters.min_date;
  endEl.max = filters.max_date;
  endEl.value = filters.max_date;

  const comEl = document.getElementById("commodity-select");
  filters.commodities.forEach((c) => {
    const opt = document.createElement("option");
    opt.value = c;
    opt.textContent = c;
    comEl.appendChild(opt);
  });

  const regEl = document.getElementById("region-select");
  filters.regions.forEach((r) => {
    const opt = document.createElement("option");
    opt.value = r;
    opt.textContent = r;
    regEl.appendChild(opt);
  });

  [startEl, endEl, comEl, regEl].forEach((el) => el.addEventListener("change", loadScorecard));
  document.getElementById("reset-btn").addEventListener("click", () => {
    startEl.value = filters.min_date;
    endEl.value = filters.max_date;
    comEl.value = "All";
    regEl.value = "All";
    loadScorecard();
  });

  await loadScorecard();
}

init();
