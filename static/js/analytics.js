/* Analytics dashboard (Chart.js) */
(function () {
  "use strict";
  if (typeof Chart === "undefined") {
    var box = document.getElementById("chart-error");
    box.textContent = "Charts could not be loaded. Check your internet connection (Chart.js is loaded from a CDN).";
    box.classList.remove("d-none");
    return;
  }
  var INK = "#1e2227", PLATE = "#ffc72c", GREEN = "#17785a", BLUE = "#1b3f8f", GRID = "#e3e7eb";
  Chart.defaults.font.family = '"IBM Plex Sans", system-ui, sans-serif';
  Chart.defaults.color = "#55606b";
  var inr = CarApp.inr;
  var compact = function (v) { return v >= 100000 ? "₹" + (v / 100000).toFixed(v % 100000 ? 1 : 0) + "L" : "₹" + (v / 1000) + "k"; };

  function bar(id, labels, values, opts) {
    opts = opts || {};
    new Chart(document.getElementById(id), {
      type: "bar",
      data: { labels: labels, datasets: [{ data: values, backgroundColor: opts.color || PLATE, borderColor: INK, borderWidth: 1, borderRadius: 2 }] },
      options: {
        indexAxis: opts.horizontal ? "y" : "x", responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false }, tooltip: { callbacks: { label: opts.tooltip || function (c) { return " " + c.formattedValue; } } } },
        scales: {
          x: { grid: { color: GRID }, ticks: { callback: opts.horizontal ? opts.tick : undefined } },
          y: { grid: { color: GRID }, beginAtZero: true, ticks: { callback: opts.horizontal ? undefined : opts.tick } }
        }
      }
    });
  }

  function scatter(id, points, xLabel, xTick) {
    new Chart(document.getElementById(id), {
      type: "scatter",
      data: { datasets: [{ data: points, backgroundColor: "rgba(27,63,143,.45)", pointRadius: 3, pointHoverRadius: 6 }] },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false }, tooltip: { callbacks: { label: function (c) { return " " + (xTick ? xTick(c.parsed.x) : c.parsed.x) + " · " + inr(c.parsed.y); } } } },
        scales: {
          x: { title: { display: true, text: xLabel }, grid: { color: GRID }, ticks: { callback: xTick ? function (v) { return xTick(v); } : undefined } },
          y: { title: { display: true, text: "Price" }, grid: { color: GRID }, ticks: { callback: compact } }
        }
      }
    });
  }

  CarApp.getJson("/api/analytics").then(function (d) {
    if (d.excluded_outliers) {
      document.getElementById("outlier-note").textContent =
        "Built from the cleaned dataset. " + d.excluded_outliers + " listing priced at ₹60,00,000 or more is left out, the same filter the notebook applies before modelling.";
    }
    var pc = d.avg_price_by_company, cc = d.count_by_company, f = d.avg_price_by_fuel, t = d.top_models;
    bar("chart-avg-company", pc.labels, pc.values, { horizontal: true, tick: compact, tooltip: function (c) { return " " + inr(c.parsed.x); } });
    bar("chart-count-company", cc.labels, cc.values, { horizontal: true, color: GREEN, tooltip: function (c) { return " " + c.parsed.x + " cars"; } });
    bar("chart-fuel", f.labels, f.values, { tick: compact, tooltip: function (c) { return " " + inr(c.parsed.y) + " (" + f.counts[c.dataIndex] + " cars)"; } });
    bar("chart-dist", d.price_distribution.labels, d.price_distribution.values, { color: BLUE, tooltip: function (c) { return " " + c.parsed.y + " cars"; } });
    scatter("chart-kms", d.price_vs_kms, "Kilometers driven", function (v) { return Number(v).toLocaleString("en-IN") + " km"; });
    scatter("chart-year", d.price_vs_year, "Manufacturing year");
    bar("chart-top", t.labels, t.values, { horizontal: true, tick: compact, tooltip: function (c) { return " " + inr(c.parsed.x) + " (" + t.companies[c.dataIndex] + ", " + t.counts[c.dataIndex] + " listing" + (t.counts[c.dataIndex] > 1 ? "s" : "") + ")"; } });
  }).catch(function (e) {
    var box = document.getElementById("chart-error");
    box.textContent = e.message; box.classList.remove("d-none");
  });
})();
