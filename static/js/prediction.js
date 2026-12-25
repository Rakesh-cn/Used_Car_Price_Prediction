/* Prediction form: autocomplete, validation, /api/predict call, result card */
(function () {
  "use strict";
  var form = document.getElementById("predict-form");
  if (!form) { return; }

  var $ = function (id) { return document.getElementById(id); };
  var nameInput = $("name"), list = $("name-list"), company = $("company");
  var yearInput = $("year"), kmsInput = $("kms_driven"), fuel = $("fuel_type");
  var btn = $("submit-btn"), spinner = $("spinner"), label = $("submit-label");
  var panel = $("result-panel"), alertBox = $("form-alert");
  var minYear = +form.dataset.minYear, maxYear = +form.dataset.maxYear, maxKms = +form.dataset.maxKms;
  var models = [], nameToCompany = {}, active = -1, shown = [];

  /* ---- load car models from the API ---- */
  CarApp.getJson("/api/models").then(function (d) {
    models = d.models; nameToCompany = d.name_to_company;
  }).catch(function (e) { showAlert("danger", "Could not load the car list. " + e.message); });

  /* ---- searchable dropdown ---- */
  function render(query) {
    var q = query.trim().toLowerCase();
    shown = models.filter(function (m) { return m.toLowerCase().indexOf(q) !== -1; }).slice(0, 40);
    active = -1;
    if (!shown.length) {
      list.innerHTML = '<li class="empty">No matching car in the dataset</li>';
    } else {
      list.innerHTML = shown.map(function (m, i) {
        var text = CarApp.escapeHtml(m);
        if (q) {
          var at = m.toLowerCase().indexOf(q);
          text = CarApp.escapeHtml(m.slice(0, at)) + "<mark>" + CarApp.escapeHtml(m.slice(at, at + q.length)) + "</mark>" + CarApp.escapeHtml(m.slice(at + q.length));
        }
        return '<li role="option" data-i="' + i + '">' + text + "</li>";
      }).join("");
    }
    list.hidden = false; nameInput.setAttribute("aria-expanded", "true");
  }
  function close() { list.hidden = true; nameInput.setAttribute("aria-expanded", "false"); }
  function choose(i) {
    if (i < 0 || i >= shown.length) { return; }
    nameInput.value = shown[i];
    if (nameToCompany[shown[i]]) { company.value = nameToCompany[shown[i]]; }
    clearInvalid(nameInput); clearInvalid(company); close();
  }
  function highlight() {
    Array.prototype.forEach.call(list.querySelectorAll("li[role=option]"), function (li, i) {
      li.setAttribute("aria-selected", i === active ? "true" : "false");
      if (i === active) { li.scrollIntoView({ block: "nearest" }); }
    });
  }
  nameInput.addEventListener("input", function () { render(nameInput.value); });
  nameInput.addEventListener("focus", function () { render(nameInput.value); });
  nameInput.addEventListener("keydown", function (e) {
    if (list.hidden) { return; }
    if (e.key === "ArrowDown") { e.preventDefault(); active = Math.min(active + 1, shown.length - 1); highlight(); }
    else if (e.key === "ArrowUp") { e.preventDefault(); active = Math.max(active - 1, 0); highlight(); }
    else if (e.key === "Enter" && active >= 0) { e.preventDefault(); choose(active); }
    else if (e.key === "Escape") { close(); }
  });
  list.addEventListener("mousedown", function (e) {
    var li = e.target.closest("li[role=option]");
    if (li) { e.preventDefault(); choose(+li.dataset.i); }
  });
  document.addEventListener("click", function (e) { if (!e.target.closest(".autocomplete")) { close(); } });
  company.addEventListener("change", function () {
    if (nameToCompany[nameInput.value] && nameToCompany[nameInput.value] !== company.value) {
      nameInput.value = "";
    }
  });

  /* ---- validation ---- */
  function setInvalid(el, msg) {
    el.classList.add("is-invalid");
    var fb = el.parentElement.querySelector(".invalid-feedback");
    if (!fb) { fb = document.createElement("div"); fb.className = "invalid-feedback"; el.parentElement.appendChild(fb); }
    fb.textContent = msg;
  }
  function clearInvalid(el) {
    el.classList.remove("is-invalid");
    var fb = el.parentElement.querySelector(".invalid-feedback");
    if (fb) { fb.remove(); }
  }
  [nameInput, company, yearInput, kmsInput, fuel].forEach(function (el) {
    el.addEventListener("input", function () { clearInvalid(el); });
  });
  function validate() {
    var ok = true;
    if (models.length && models.indexOf(nameInput.value.trim()) === -1) {
      setInvalid(nameInput, nameInput.value.trim() ? "The selected car model is not available in the trained dataset." : "Please select a car name."); ok = false;
    }
    if (!company.value) { setInvalid(company, "Please select a company."); ok = false; }
    var y = Number(yearInput.value);
    if (yearInput.value === "" || !Number.isInteger(y) || y < minYear || y > maxYear) {
      setInvalid(yearInput, "Enter a year between " + minYear + " and " + maxYear + "."); ok = false;
    }
    var k = Number(kmsInput.value);
    if (kmsInput.value === "" || !Number.isFinite(k) || !Number.isInteger(k) || k < 0 || k > maxKms) {
      setInvalid(kmsInput, kmsInput.value !== "" && k < 0 ? "Kilometers cannot be negative." : "Please enter a valid number of kilometers (0 to " + maxKms.toLocaleString("en-IN") + ")."); ok = false;
    }
    if (!fuel.value) { setInvalid(fuel, "Please select a fuel type."); ok = false; }
    return ok;
  }

  /* ---- UI helpers ---- */
  function showAlert(kind, msg) {
    alertBox.className = "alert alert-" + kind;
    alertBox.textContent = msg;
  }
  function hideAlert() { alertBox.className = "alert d-none"; alertBox.textContent = ""; }
  function setBusy(busy) {
    btn.disabled = busy;
    spinner.classList.toggle("d-none", !busy);
    label.textContent = busy ? "Estimating…" : "Estimate price";
  }
  function countUp(el, target, text) {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) { el.textContent = text; return; }
    var start = performance.now(), dur = 900;
    function step(now) {
      var t = Math.min((now - start) / dur, 1), eased = 1 - Math.pow(1 - t, 3);
      el.textContent = t < 1 ? CarApp.inr(target * eased) : text;
      if (t < 1) { requestAnimationFrame(step); }
    }
    requestAnimationFrame(step);
  }
  function renderResult(d) {
    var i = d.input, e = CarApp.escapeHtml;
    panel.className = "";
    panel.innerHTML =
      '<div class="result-card reveal">' +
      '<p class="result-label">Estimated Market Value</p>' +
      '<div class="plate plate-lg"><span class="plate-stripe" aria-hidden="true">IND</span><span class="plate-text" id="plate-price">' + e(d.formatted_price) + "</span></div>" +
      '<p class="range-line">Approximate range: <strong>' + e(d.formatted_range) + "</strong></p>" +
      '<p class="range-note">The range is simply 10% either side of the estimate. It is not a statistical confidence interval.</p>' +
      '<dl class="detail-grid">' +
      "<div><dt>Car name</dt><dd>" + e(i.name) + "</dd></div>" +
      "<div><dt>Company</dt><dd>" + e(i.company) + "</dd></div>" +
      "<div><dt>Manufacturing year</dt><dd>" + e(i.year) + "</dd></div>" +
      "<div><dt>Kilometers driven</dt><dd>" + Number(i.kms_driven).toLocaleString("en-IN") + " km</dd></div>" +
      "<div><dt>Fuel type</dt><dd>" + e(i.fuel_type) + "</dd></div></dl>" +
      '<p class="disclaimer">This is an estimated resale value generated by a machine-learning model. Actual market price may vary depending on vehicle condition, location, ownership history, service history, and other factors.</p>' +
      "</div>";
    countUp(document.getElementById("plate-price"), d.predicted_price, d.formatted_price);
    if (window.matchMedia("(max-width: 991px)").matches) { panel.scrollIntoView({ behavior: "smooth", block: "start" }); }
  }

  /* ---- submit ---- */
  form.addEventListener("submit", function (e) {
    e.preventDefault();
    hideAlert();
    var se = $("server-error"); if (se) { se.remove(); }
    if (!validate()) { showAlert("danger", "Please fix the highlighted fields."); return; }
    setBusy(true);
    fetch("/api/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({
        name: nameInput.value.trim(), company: company.value,
        year: Number(yearInput.value), kms_driven: Number(kmsInput.value), fuel_type: fuel.value
      })
    }).then(function (r) {
      return r.json().then(function (d) { if (!r.ok || !d.success) { throw new Error(d.error || "Prediction failed."); } return d; });
    }).then(function (d) {
      renderResult(d); showAlert("success", "Estimate ready.");
    }).catch(function (err) {
      showAlert("danger", err.message === "Failed to fetch" ? "Could not reach the server. Check your connection and try again." : err.message);
    }).finally(function () { setBusy(false); });
  });
})();
