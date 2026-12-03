/* Client-side lazy search for 8,617 WGEA employers and 1,179 ATO occupations. */
(function initPayGapsSearch() {
  "use strict";

  var PAGE_SIZE = 25;
  var state = {
    loaded: false,
    loading: false,
    activeTab: "wgea",
    employers: [],
    occupations: [],
    austenderByAbn: Object.create(null),
    austenderTotalMatched: 279,
    wgeaPage: 1,
    atoPage: 1,
  };

  function $(id) {
    return document.getElementById(id);
  }

  function esc(val) {
    return String(val == null ? "" : val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtAudPlain(n) {
    if (n == null || !isFinite(n)) return "-";
    return "$" + Math.round(n).toLocaleString("en-AU");
  }

  function fmtAudShort(n) {
    if (n == null || !isFinite(n)) return "-";
    if (n >= 1e9) return "$" + (n / 1e9).toFixed(2) + "B";
    if (n >= 1e6) return "$" + (n / 1e6).toFixed(1) + "M";
    if (n >= 1e3) return "$" + Math.round(n / 1e3) + "k";
    return "$" + Math.round(n).toLocaleString("en-AU");
  }

  function fmtPct(n, signed) {
    if (n == null || !isFinite(n)) return "-";
    var prefix = signed && n > 0 ? "+" : "";
    return prefix + Number(n).toFixed(1) + "%";
  }

  function fmtInt(n) {
    if (n == null || !isFinite(n)) return "-";
    return Math.round(n).toLocaleString("en-AU");
  }

  function gpgClass(v) {
    if (v == null || !isFinite(v)) return "";
    if (v >= 15) return " ledger-out";
    if (v <= 5 && v >= -5) return " ledger-in";
    return "";
  }

  function loadDirectory() {
    if (state.loaded || state.loading) return Promise.resolve();
    state.loading = true;
    var wStatus = $("pg-wgea-status");
    var aStatus = $("pg-ato-status");
    if (wStatus) wStatus.textContent = "Loading 8,617 WGEA employers and 1,179 ATO occupations...";
    if (aStatus) aStatus.textContent = "Loading 1,179 ATO occupations...";

    return Promise.all([
      fetch("/api/pay-gaps/directory").then(function (r) {
        if (!r.ok) throw new Error("Directory HTTP " + r.status);
        return r.json();
      }),
      fetch("/api/pay-gaps")
        .then(function (r) {
          return r.ok ? r.json() : null;
        })
        .catch(function () {
          return null;
        }),
    ])
      .then(function (results) {
        var dir = results[0] || {};
        var summary = results[1] || {};
        state.employers = Array.isArray(dir.wgea_employers) ? dir.wgea_employers : [];
        state.occupations = Array.isArray(dir.ato_occupations) ? dir.ato_occupations : [];

        var overlap =
          summary &&
          summary.pillar_1_gender &&
          summary.pillar_1_gender.wgea &&
          summary.pillar_1_gender.wgea.austender_abn_overlap;
        if (overlap) {
          if (overlap.matched_employer_count) {
            state.austenderTotalMatched = overlap.matched_employer_count;
          }
          var topSup = Array.isArray(overlap.top_suppliers_by_value)
            ? overlap.top_suppliers_by_value
            : [];
          for (var i = 0; i < topSup.length; i++) {
            var s = topSup[i];
            if (s && s.abn) {
              state.austenderByAbn[String(s.abn).replace(/\s+/g, "")] = {
                value: s.austender_value_aud,
                count: s.austender_contract_count,
              };
            }
          }
        }

        populateIndustries();
        state.loaded = true;
        state.loading = false;
        var loadBtn = $("pg-wgea-load-btn");
        if (loadBtn) loadBtn.hidden = true;
        renderWgea();
        renderAto();
      })
      .catch(function (err) {
        state.loading = false;
        var msg = "Could not load pay gaps directory (" + (err && err.message ? err.message : "network error") + ").";
        if (wStatus) wStatus.textContent = msg;
        if (aStatus) aStatus.textContent = msg;
      });
  }

  function populateIndustries() {
    var sel = $("pg-wgea-ind");
    if (!sel) return;
    var counts = Object.create(null);
    for (var i = 0; i < state.employers.length; i++) {
      var ind = state.employers[i].ind;
      if (ind) counts[ind] = (counts[ind] || 0) + 1;
    }
    var names = Object.keys(counts).sort();
    sel.innerHTML = '<option value="">All ' + names.length + " industries</option>";
    for (var j = 0; j < names.length; j++) {
      var opt = document.createElement("option");
      opt.value = names[j];
      opt.textContent = names[j] + " (" + counts[names[j]] + ")";
      sel.appendChild(opt);
    }
  }

  function renderWgea() {
    if (!state.loaded) return;
    var qEl = $("pg-wgea-q");
    var indEl = $("pg-wgea-ind");
    var secEl = $("pg-wgea-sec");
    var sortEl = $("pg-wgea-sort");
    var atEl = $("pg-wgea-at");

    var q = (qEl ? qEl.value : "").trim().toLowerCase();
    var qDigits = q.replace(/\D+/g, "");
    var ind = indEl ? indEl.value : "";
    var sec = secEl ? secEl.value : "";
    var sortBy = sortEl ? sortEl.value : "gpg_desc";
    var atOnly = !!(atEl && atEl.checked);

    var filtered = [];
    for (var i = 0; i < state.employers.length; i++) {
      var e = state.employers[i];
      if (ind && e.ind !== ind) continue;
      if (sec && e.sec !== sec) continue;
      var abnKey = e.abn ? String(e.abn).replace(/\s+/g, "") : "";
      var atMatch = abnKey ? state.austenderByAbn[abnKey] : null;
      if (atOnly && !atMatch) continue;
      if (q) {
        var nameHit = e.n && e.n.toLowerCase().indexOf(q) !== -1;
        var indHit = e.ind && e.ind.toLowerCase().indexOf(q) !== -1;
        var abnHit = qDigits.length >= 4 && abnKey.indexOf(qDigits) !== -1;
        if (!nameHit && !indHit && !abnHit) continue;
      }
      filtered.push(e);
    }

    filtered.sort(function (a, b) {
      if (sortBy === "gpg_desc") {
        var av = a.mg == null ? -9999 : a.mg;
        var bv = b.mg == null ? -9999 : b.mg;
        return bv - av;
      }
      if (sortBy === "gpg_asc") {
        var av2 = a.mg == null ? 9999 : a.mg;
        var bv2 = b.mg == null ? 9999 : b.mg;
        return av2 - bv2;
      }
      if (sortBy === "rem_desc") {
        return (b.rem || 0) - (a.rem || 0);
      }
      if (sortBy === "women_desc") {
        return (b.w == null ? -1 : b.w) - (a.w == null ? -1 : a.w);
      }
      return String(a.n || "").localeCompare(String(b.n || ""));
    });

    var total = filtered.length;
    var pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
    if (state.wgeaPage > pages) state.wgeaPage = pages;
    if (state.wgeaPage < 1) state.wgeaPage = 1;

    var start = (state.wgeaPage - 1) * PAGE_SIZE;
    var slice = filtered.slice(start, start + PAGE_SIZE);

    var status = $("pg-wgea-status");
    if (status) {
      if (atOnly) {
        status.textContent =
          "Showing " +
          total +
          " top AusTender-matched WGEA federal contractors by contract value (out of " +
          state.austenderTotalMatched +
          " total ABN matches).";
      } else {
        status.textContent =
          "Showing " +
          (total ? start + 1 : 0) +
          " to " +
          Math.min(start + PAGE_SIZE, total) +
          " of " +
          fmtInt(total) +
          " matching WGEA employers (2024-25).";
      }
    }

    var tbody = $("pg-wgea-tbody");
    if (tbody) {
      if (!slice.length) {
        tbody.innerHTML = '<tr><td colspan="6">No matching WGEA employers found. Try a shorter search term.</td></tr>';
      } else {
        var rows = [];
        for (var j = 0; j < slice.length; j++) {
          var row = slice[j];
          var rAbn = row.abn ? String(row.abn).replace(/\s+/g, "") : "";
          var rAt = rAbn ? state.austenderByAbn[rAbn] : null;
          var atBadge = rAt
            ? '<br /><span class="pg-badge-at">AusTender: ' +
              esc(fmtAudShort(rAt.value)) +
              " (" +
              esc(rAt.count) +
              (rAt.count === 1 ? " notice" : " notices") +
              ")</span>"
            : "";
          var womenStr =
            (row.w != null ? fmtPct(row.w, false) : "-") +
            (row.uq != null ? ' <span class="pg-sub-meta">Top Q: ' + esc(fmtPct(row.uq, false)) + "</span>" : "");
          rows.push(
            "<tr>" +
              "<td><strong>" +
              esc(row.n) +
              '</strong><span class="pg-sub-meta">' +
              esc(row.sec || "") +
              (row.abn ? " &middot; ABN " + esc(row.abn) : "") +
              "</span>" +
              atBadge +
              "</td>" +
              "<td>" +
              esc(row.ind || "-") +
              '<span class="pg-sub-meta">Staff: ' +
              esc(row.sz || "-") +
              "</span></td>" +
              '<td class="num-col' +
              gpgClass(row.mg) +
              '">' +
              esc(fmtPct(row.mg, true)) +
              "</td>" +
              '<td class="num-col">' +
              esc(fmtPct(row.ag, true)) +
              "</td>" +
              '<td class="num-col">' +
              womenStr +
              "</td>" +
              '<td class="num-col">' +
              esc(fmtAudPlain(row.rem)) +
              "</td>" +
              "</tr>"
          );
        }
        tbody.innerHTML = rows.join("");
      }
    }

    var pager = $("pg-wgea-pager");
    if (pager) {
      pager.hidden = total <= PAGE_SIZE;
      var prev = $("pg-wgea-prev");
      var next = $("pg-wgea-next");
      var info = $("pg-wgea-page-info");
      if (prev) prev.disabled = state.wgeaPage <= 1;
      if (next) next.disabled = state.wgeaPage >= pages;
      if (info) info.textContent = "Page " + state.wgeaPage + " of " + pages;
    }
  }

  function renderAto() {
    if (!state.loaded) return;
    var qEl = $("pg-ato-q");
    var sortEl = $("pg-ato-sort");
    var minEl = $("pg-ato-min500");

    var q = (qEl ? qEl.value : "").trim().toLowerCase();
    var sortBy = sortEl ? sortEl.value : "tot_desc";
    var min500 = !!(minEl && minEl.checked);

    var filtered = [];
    for (var i = 0; i < state.occupations.length; i++) {
      var o = state.occupations[i];
      if (min500 && ((o.f_n || 0) < 500 || (o.m_n || 0) < 500)) continue;
      if (q) {
        var nameHit = o.n && o.n.toLowerCase().indexOf(q) !== -1;
        var ugHit = o.ug && o.ug.toLowerCase().indexOf(q) !== -1;
        var codeHit = o.c && String(o.c).indexOf(q) !== -1;
        if (!nameHit && !ugHit && !codeHit) continue;
      }
      filtered.push(o);
    }

    filtered.sort(function (a, b) {
      if (sortBy === "med_desc") return (b.med || 0) - (a.med || 0);
      if (sortBy === "gap_desc") {
        var av = a.gap_pct == null ? -9999 : a.gap_pct;
        var bv = b.gap_pct == null ? -9999 : b.gap_pct;
        return bv - av;
      }
      if (sortBy === "gap_asc") {
        var av2 = a.gap_pct == null ? 9999 : a.gap_pct;
        var bv2 = b.gap_pct == null ? 9999 : b.gap_pct;
        return av2 - bv2;
      }
      if (sortBy === "name_asc") return String(a.n || "").localeCompare(String(b.n || ""));
      return (b.tot || 0) - (a.tot || 0);
    });

    var total = filtered.length;
    var pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
    if (state.atoPage > pages) state.atoPage = pages;
    if (state.atoPage < 1) state.atoPage = 1;

    var start = (state.atoPage - 1) * PAGE_SIZE;
    var slice = filtered.slice(start, start + PAGE_SIZE);

    var status = $("pg-ato-status");
    if (status) {
      status.textContent =
        "Showing " +
        (total ? start + 1 : 0) +
        " to " +
        Math.min(start + PAGE_SIZE, total) +
        " of " +
        fmtInt(total) +
        " matching ATO occupations (FY 2023-24).";
    }

    var tbody = $("pg-ato-tbody");
    if (tbody) {
      if (!slice.length) {
        tbody.innerHTML = '<tr><td colspan="6">No matching occupations found. Try clearing the 500+ filter or shortening your search.</td></tr>';
      } else {
        var rows = [];
        for (var j = 0; j < slice.length; j++) {
          var oRow = slice[j];
          rows.push(
            "<tr>" +
              "<td><strong>" +
              esc(oRow.n) +
              '</strong><span class="pg-sub-meta">ANZSCO ' +
              esc(oRow.c || "-") +
              "</span></td>" +
              '<td class="num-col">' +
              esc(fmtAudPlain(oRow.m_med)) +
              "</td>" +
              '<td class="num-col">' +
              esc(fmtAudPlain(oRow.f_med)) +
              "</td>" +
              '<td class="num-col' +
              gpgClass(oRow.gap_pct) +
              '">' +
              esc(fmtPct(oRow.gap_pct, true)) +
              "</td>" +
              '<td class="num-col">' +
              esc(fmtPct(oRow.w_pct, false)) +
              "</td>" +
              '<td class="num-col">' +
              esc(fmtInt(oRow.tot)) +
              "</td>" +
              "</tr>"
          );
        }
        tbody.innerHTML = rows.join("");
      }
    }

    var pager = $("pg-ato-pager");
    if (pager) {
      pager.hidden = total <= PAGE_SIZE;
      var prev = $("pg-ato-prev");
      var next = $("pg-ato-next");
      var info = $("pg-ato-page-info");
      if (prev) prev.disabled = state.atoPage <= 1;
      if (next) next.disabled = state.atoPage >= pages;
      if (info) info.textContent = "Page " + state.atoPage + " of " + pages;
    }
  }

  function switchTab(tab) {
    state.activeTab = tab;
    var wTab = $("pg-tab-wgea");
    var aTab = $("pg-tab-ato");
    var wPanel = $("pg-panel-wgea");
    var aPanel = $("pg-panel-ato");
    if (wTab) wTab.setAttribute("aria-selected", tab === "wgea" ? "true" : "false");
    if (aTab) aTab.setAttribute("aria-selected", tab === "ato" ? "true" : "false");
    if (wPanel) wPanel.hidden = tab !== "wgea";
    if (aPanel) aPanel.hidden = tab !== "ato";
    loadDirectory();
  }

  function bindEvents() {
    var root = $("pay-gaps-lookup");
    if (!root) return;

    var wTab = $("pg-tab-wgea");
    var aTab = $("pg-tab-ato");
    if (wTab) {
      wTab.addEventListener("click", function () {
        switchTab("wgea");
      });
    }
    if (aTab) {
      aTab.addEventListener("click", function () {
        switchTab("ato");
      });
    }

    var loadBtn = $("pg-wgea-load-btn");
    if (loadBtn) {
      loadBtn.addEventListener("click", function () {
        loadDirectory();
      });
    }

    var debounceTimer = null;
    function onWgeaInput() {
      state.wgeaPage = 1;
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(function () {
        if (!state.loaded) {
          loadDirectory();
        } else {
          renderWgea();
        }
      }, 120);
    }

    function onAtoInput() {
      state.atoPage = 1;
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(function () {
        if (!state.loaded) {
          loadDirectory();
        } else {
          renderAto();
        }
      }, 120);
    }

    var wQ = $("pg-wgea-q");
    if (wQ) {
      wQ.addEventListener("focus", function () {
        loadDirectory();
      });
      wQ.addEventListener("input", onWgeaInput);
    }
    ["pg-wgea-ind", "pg-wgea-sec", "pg-wgea-sort", "pg-wgea-at"].forEach(function (id) {
      var el = $(id);
      if (el) {
        el.addEventListener("change", function () {
          state.wgeaPage = 1;
          if (!state.loaded) loadDirectory();
          else renderWgea();
        });
      }
    });

    var aQ = $("pg-ato-q");
    if (aQ) {
      aQ.addEventListener("focus", function () {
        loadDirectory();
      });
      aQ.addEventListener("input", onAtoInput);
    }
    ["pg-ato-sort", "pg-ato-min500"].forEach(function (id) {
      var el = $(id);
      if (el) {
        el.addEventListener("change", function () {
          state.atoPage = 1;
          if (!state.loaded) loadDirectory();
          else renderAto();
        });
      }
    });

    var wPrev = $("pg-wgea-prev");
    var wNext = $("pg-wgea-next");
    if (wPrev) {
      wPrev.addEventListener("click", function () {
        state.wgeaPage -= 1;
        renderWgea();
      });
    }
    if (wNext) {
      wNext.addEventListener("click", function () {
        state.wgeaPage += 1;
        renderWgea();
      });
    }

    var aPrev = $("pg-ato-prev");
    var aNext = $("pg-ato-next");
    if (aPrev) {
      aPrev.addEventListener("click", function () {
        state.atoPage -= 1;
        renderAto();
      });
    }
    if (aNext) {
      aNext.addEventListener("click", function () {
        state.atoPage += 1;
        renderAto();
      });
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bindEvents);
  } else {
    bindEvents();
  }
})();
