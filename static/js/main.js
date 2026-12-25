/* Shared helpers */
(function () {
  "use strict";
  window.CarApp = {
    inr: function (n) {
      return "₹" + Number(n).toLocaleString("en-IN", { maximumFractionDigits: 0 });
    },
    escapeHtml: function (s) {
      return String(s).replace(/[&<>"']/g, function (c) {
        return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
      });
    },
    getJson: function (url) {
      return fetch(url, { headers: { Accept: "application/json" } }).then(function (r) {
        return r.json().then(function (d) {
          if (!r.ok || d.success === false) { throw new Error(d.error || "Request failed."); }
          return d;
        });
      });
    }
  };
})();
