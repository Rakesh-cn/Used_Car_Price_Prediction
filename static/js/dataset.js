/* Dataset explorer: server-side search, filters, sorting, pagination */
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var state = { page: 1, sort: "Price", order: "desc" };
  var body = $("data-body"), pager = $("pager"), summary = $("summary"), perPage = $("per-page");
  var fields = { search: "f-search", company: "f-company", fuel_type: "f-fuel", year_min: "f-year-min", year_max: "f-year-max", price_min: "f-price-min", price_max: "f-price-max" };

  function params() {
    var p = new URLSearchParams({ page: state.page, per_page: perPage.value, sort: state.sort, order: state.order });
    Object.keys(fields).forEach(function (k) { var v = $(fields[k]).value.trim(); if (v !== "") { p.set(k, v); } });
    return p.toString();
  }

  function cell(text, cls) { return "<td" + (cls ? ' class="' + cls + '"' : "") + ">" + CarApp.escapeHtml(text) + "</td>"; }

  function renderRows(rows) {
    if (!rows.length) { body.innerHTML = '<tr><td colspan="6" class="text-center py-4 text-muted">No cars match these filters.</td></tr>'; return; }
    body.innerHTML = rows.map(function (r) {
      return "<tr>" + cell(r.name) + cell(r.company) + cell(r.year) + cell(CarApp.inr(r.Price), "text-end") +
             cell(Number(r.kms_driven).toLocaleString("en-IN") + " km", "text-end") + cell(r.fuel_type) + "</tr>";
    }).join("");
  }

  function renderPager(page, pages) {
    var items = [], from = Math.max(1, page - 2), to = Math.min(pages, page + 2);
    function li(label, target, disabled, active) {
      return '<li class="page-item' + (disabled ? " disabled" : "") + (active ? " active" : "") + '"><a class="page-link" href="#" data-page="' + target + '">' + label + "</a></li>";
    }
    items.push(li("&laquo;", page - 1, page <= 1));
    if (from > 1) { items.push(li("1", 1, false, false)); if (from > 2) { items.push(li("…", page, true)); } }
    for (var i = from; i <= to; i++) { items.push(li(i, i, false, i === page)); }
    if (to < pages) { if (to < pages - 1) { items.push(li("…", page, true)); } items.push(li(pages, pages, false, false)); }
    items.push(li("&raquo;", page + 1, page >= pages));
    pager.innerHTML = items.join("");
  }

  function updateArrows() {
    Array.prototype.forEach.call(document.querySelectorAll("#data-table th"), function (th) {
      var old = th.querySelector(".arrow"); if (old) { old.remove(); }
      if (th.dataset.sort === state.sort) {
        var s = document.createElement("span"); s.className = "arrow"; s.textContent = state.order === "asc" ? "▲" : "▼"; th.appendChild(s);
      }
    });
  }

  function load() {
    CarApp.getJson("/api/dataset?" + params()).then(function (d) {
      state.page = d.page;
      renderRows(d.rows); renderPager(d.page, d.pages); updateArrows();
      var first = d.total ? (d.page - 1) * d.per_page + 1 : 0, last = Math.min(d.page * d.per_page, d.total);
      summary.textContent = "Showing " + first + "–" + last + " of " + d.total + " cars";
    }).catch(function (e) {
      body.innerHTML = '<tr><td colspan="6" class="text-center py-4 text-danger">' + CarApp.escapeHtml(e.message) + "</td></tr>";
    });
  }

  var timer;
  function reload(resetPage) { if (resetPage) { state.page = 1; } clearTimeout(timer); timer = setTimeout(load, 200); }

  Object.keys(fields).forEach(function (k) {
    var el = $(fields[k]);
    el.addEventListener(el.tagName === "SELECT" ? "change" : "input", function () { reload(true); });
  });
  perPage.addEventListener("change", function () { reload(true); });
  $("filters").addEventListener("submit", function (e) { e.preventDefault(); });
  $("f-reset").addEventListener("click", function () {
    Object.keys(fields).forEach(function (k) { $(fields[k]).value = ""; });
    state.sort = "Price"; state.order = "desc"; reload(true);
  });
  pager.addEventListener("click", function (e) {
    var a = e.target.closest("a[data-page]"); if (!a) { return; }
    e.preventDefault();
    if (a.parentElement.classList.contains("disabled")) { return; }
    state.page = +a.dataset.page; load();
  });
  document.querySelectorAll("#data-table th[data-sort]").forEach(function (th) {
    th.addEventListener("click", function () {
      if (state.sort === th.dataset.sort) { state.order = state.order === "asc" ? "desc" : "asc"; }
      else { state.sort = th.dataset.sort; state.order = "asc"; }
      reload(true);
    });
  });
  load();
})();
