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

function updateExportLink(params) {
  document.getElementById("export-btn").href = `/api/export?${params.toString()}`;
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
  const ctx = document.getElementById("scoreChart");
  charts.score = new Chart(ctx, {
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
  const ctx = document.getElementById("quadChart");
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

  charts.quad = new Chart(ctx, {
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
  const ctx = document.getElementById("paretoChart");
  charts.pareto = new Chart(ctx, {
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
  const ctx = document.getElementById("trendChart");
  charts.trend = new Chart(ctx, {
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
  updateExportLink(params);
  const res = await fetch(`/api/scorecard?${params.toString()}`);
  const data = await res.json();
  renderKPIs(data.kpis);
  renderScoreChart(data.scorecard);
  renderQuadChart(data.scorecard);
  renderParetoChart(data.pareto);
  renderTrendChart(data.trends);
  renderTable(data.scorecard);
}

async function init() {
  const res = await fetch("/api/filters");
  const filters = await res.json();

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
