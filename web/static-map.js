/* Reusable Static Clickable SVG Map Component for openabundance.au
   Auto-hydrates every <div class="static-map-card" data-layer="..." ...> on / and /topics/*.
   Zero external dependencies, non-zoomable, non-scrollable, direct click-through to /map. */

(function () {
  "use strict";

  const STATE_TO_CODE = {
    "New South Wales": "NSW",
    "Victoria": "VIC",
    "Queensland": "QLD",
    "South Australia": "SA",
    "Western Australia": "WA",
    "Tasmania": "TAS",
    "Northern Territory": "NT",
    "Australian Capital Territory": "ACT",
  };

  const SPOTLIGHT_VOTE_META = {
    aye:     { label: "Aye",      color: "#15803d" },
    no:      { label: "No",       color: "#b91c1c" },
    sat_out: { label: "Sat out*", color: "#d97706" },
    absent:  { label: "Absent",   color: "#9ca3af" },
    speaker: { label: "Speaker",  color: "#475569" },
  };
  const SPOTLIGHT_VOTE_ORDER = ["aye", "no", "sat_out", "absent", "speaker"];

  const DEFAULT_INDEX_WEIGHTS = {
    housing: 25,
    energy: 20,
    health: 20,
    floor: 20,
    mobility: 15,
  };

  // Shared per-page fetch cache (each endpoint fetched at most once)
  const fetchCache = new Map();

  function fetchJsonOnce(url) {
    if (!fetchCache.has(url)) {
      const p = fetch(url, { credentials: "same-origin" })
        .then((res) => {
          if (!res.ok) throw new Error(`HTTP ${res.status} for ${url}`);
          return res.json();
        })
        .catch(() => null);
      fetchCache.set(url, p);
    }
    return fetchCache.get(url);
  }

  function escapeHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtNum(v, decimals) {
    if (v === null || v === undefined || !Number.isFinite(Number(v))) return "N/A";
    const d = decimals == null ? 0 : decimals;
    return Number(v).toLocaleString("en-AU", {
      minimumFractionDigits: d,
      maximumFractionDigits: d,
    });
  }

  const PROXY_HEATMAP_LAYERS = new Set(["housing_approvals_rate"]);
  const MAX_STATIC_ZOOM = 80;
  let clipIdCounter = 0;

  function formatTitleUnits(str) {
    return String(str == null ? "" : str)
      .replace(/\b(c|kW|kWh|MWh|GW|GWh|km|kg|mL|L)\/(L|yr|wk|mo|hr|day|100k|1k|dwelling|km2|km²)\b/g, "$1\u2060/\u2060$2")
      .replace(/(\d)\s+(c\u2060\/\u2060L|pp|%|km|kW|kWh)\b/g, "$1\u00A0$2");
  }

  function lerpRgbTuple(a, b, t) {
    const f = Math.max(0, Math.min(1, t));
    return [
      Math.round(a[0] + (b[0] - a[0]) * f),
      Math.round(a[1] + (b[1] - a[1]) * f),
      Math.round(a[2] + (b[2] - a[2]) * f),
    ];
  }

  function rgbForScaleValue(val, scale, domain, logScale) {
    if (val === null || val === undefined || !Number.isFinite(Number(val))) return [203, 213, 225];
    const v = Number(val);
    let t;
    if (logScale || domain?.logScale) {
      const lMin = Math.log1p(Math.max(0, domain.min));
      const lMax = Math.log1p(Math.max(0, domain.max));
      const lVal = Math.log1p(Math.max(0, v));
      t = Math.max(0, Math.min(1, (lVal - lMin) / Math.max(lMax - lMin, 1e-6)));
    } else {
      const span = (domain.max - domain.min) || 1;
      t = Math.max(0, Math.min(1, (v - domain.min) / span));
    }
    if (scale === "index") {
      const s = Math.max(0, Math.min(100, t * 100));
      if (s <= 33) return lerpRgbTuple([185, 28, 28], [217, 119, 6], s / 33);
      if (s <= 67) return lerpRgbTuple([217, 119, 6], [2, 132, 199], (s - 33) / 34);
      return lerpRgbTuple([2, 132, 199], [21, 128, 61], (s - 67) / 33);
    }
    if (scale === "neutral") {
      return t < 0.5
        ? lerpRgbTuple([226, 232, 240], [100, 116, 139], t / 0.5)
        : lerpRgbTuple([100, 116, 139], [49, 46, 129], (t - 0.5) / 0.5);
    }
    if (scale === "diverging") {
      const maxAbs = Math.max(Math.abs(domain.min), Math.abs(domain.max), 1e-6);
      const u = Math.max(-1, Math.min(1, v / maxAbs));
      return u < 0
        ? lerpRgbTuple([243, 241, 234], [180, 83, 9], -u)
        : lerpRgbTuple([243, 241, 234], [55, 48, 163], u);
    }
    if (scale === "pressure") {
      return t < 0.55
        ? lerpRgbTuple([230, 242, 240], [217, 119, 6], t / 0.55)
        : lerpRgbTuple([217, 119, 6], [185, 28, 28], (t - 0.55) / 0.45);
    }
    return t < 0.5
      ? lerpRgbTuple([232, 223, 201], [91, 163, 149], t / 0.5)
      : lerpRgbTuple([91, 163, 149], [15, 92, 82], (t - 0.5) / 0.5);
  }

  function colorForScaleValue(val, scale, domain, logScale) {
    if (val === null || val === undefined || !Number.isFinite(Number(val))) return "#cbd5e1";
    const [r, g, b] = rgbForScaleValue(val, scale, domain, logScale);
    return `rgb(${r},${g},${b})`;
  }

  function renderIdwDataUrl(pts, proj, imgX, imgY, imgW, imgH, scaleType, heatDomain, logScale) {
    if (!pts || pts.length < 2 || imgW < 4 || imgH < 4) return null;
    if (typeof document === "undefined" || typeof document.createElement !== "function") return null;
    try {
      const canvas = document.createElement("canvas");
      if (!canvas || typeof canvas.getContext !== "function") return null;
      const aspect = imgW / Math.max(imgH, 1);
      const gridW = Math.max(32, Math.min(140, Math.round(aspect >= 140 / 110 ? 140 : 110 * aspect)));
      const gridH = Math.max(32, Math.min(110, Math.round(aspect >= 140 / 110 ? 140 / aspect : 110)));
      canvas.width = gridW;
      canvas.height = gridH;
      const ctx = canvas.getContext("2d");
      if (!ctx || typeof ctx.createImageData !== "function") return null;

      const sx = gridW / imgW;
      const sy = gridH / imgH;
      const gPts = pts.map((pt) => {
        const [px, py] = proj(pt.lon, pt.lat);
        return { gx: (px - imgX) * sx, gy: (py - imgY) * sy, val: pt.val };
      });

      const img = ctx.createImageData(gridW, gridH);
      const data = img.data;
      const diag = Math.hypot(gridW, gridH);
      const epsSq = Math.max(3, (diag * 0.032) ** 2);
      const nPts = gPts.length;

      for (let y = 0; y < gridH; y++) {
        const rowOff = y * gridW * 4;
        for (let x = 0; x < gridW; x++) {
          let num = 0;
          let den = 0;
          for (let i = 0; i < nPts; i++) {
            const dx = x - gPts[i].gx;
            const dy = y - gPts[i].gy;
            const d2 = dx * dx + dy * dy + epsSq;
            const w = 1 / (d2 * Math.pow(d2, 0.1)); // power = 2.2 on distance
            num += gPts[i].val * w;
            den += w;
          }
          const interp = den > 0 ? num / den : gPts[0].val;
          const [r, g, b] = rgbForScaleValue(interp, scaleType, heatDomain, logScale);
          const idx = rowOff + x * 4;
          data[idx] = r;
          data[idx + 1] = g;
          data[idx + 2] = b;
          data[idx + 3] = 240;
        }
      }
      ctx.putImageData(img, 0, 0);
      return typeof canvas.toDataURL === "function" ? canvas.toDataURL("image/png") : null;
    } catch {
      return null;
    }
  }

  function normalizeMetricMap(rawMap, invert) {
    const vals = Object.values(rawMap).filter((v) => v !== null && v !== undefined && Number.isFinite(v));
    if (!vals.length) return {};
    vals.sort((a, b) => a - b);
    const p05 = vals[Math.floor((vals.length - 1) * 0.05)];
    const p95 = vals[Math.floor((vals.length - 1) * 0.95)];
    const lo = p95 > p05 ? p05 : vals[0];
    const hi = p95 > p05 ? p95 : vals[vals.length - 1];
    const span = hi - lo || 1;
    const out = {};
    for (const [k, v] of Object.entries(rawMap)) {
      if (v === null || v === undefined || !Number.isFinite(v)) continue;
      let t = Math.max(0, Math.min(1, (v - lo) / span));
      if (invert) t = 1 - t;
      out[k] = t * 100;
    }
    return out;
  }

  function computeNpiPer100SqKm(key, dataMap, areaMap) {
    const hei = dataMap.health_env?.by_division_key?.[key];
    const count = hei?.npi_facilities?.facility_count;
    const areaKm2 = areaMap[key];
    if (count == null || !areaKm2 || areaKm2 <= 0) return null;
    return (Number(count) / areaKm2) * 100;
  }

  // Approximate planar area in km² from GeoJSON rings (matches app.js fallback for NPI density)
  function computeGeoAreasKm2(geojson) {
    const areas = {};
    const R = 6371;
    const toRad = Math.PI / 180;
    for (const feat of geojson?.features || []) {
      const key = feat.properties?.key;
      if (!key) continue;
      if (feat.properties?.area_sqkm != null) {
        areas[key] = Number(feat.properties.area_sqkm);
        continue;
      }
      const geom = feat.geometry || {};
      const polys = geom.type === "Polygon" ? [geom.coordinates] : geom.type === "MultiPolygon" ? geom.coordinates : [];
      let total = 0;
      for (const poly of polys) {
        if (!poly || !poly[0] || poly[0].length < 3) continue;
        const ring = poly[0];
        let latSum = 0;
        for (const pt of ring) latSum += pt[1];
        const cosLat = Math.cos((latSum / ring.length) * toRad);
        let a = 0;
        for (let i = 0; i < ring.length - 1; i++) {
          const x1 = ring[i][0] * toRad * R * cosLat;
          const y1 = ring[i][1] * toRad * R;
          const x2 = ring[i + 1][0] * toRad * R * cosLat;
          const y2 = ring[i + 1][1] * toRad * R;
          a += x1 * y2 - x2 * y1;
        }
        total += Math.abs(a) * 0.5;
      }
      areas[key] = Math.max(total, 1);
    }
    return areas;
  }

  function computeOverallScores(keys, dataMap, areaMap) {
    const raw = {
      highRent: {}, highMortgage: {}, approvalsPer1k: {}, approvalsRaw: {}, socialHousing: {},
      solarPerDw: {}, solarMw: {}, battPerDw: {}, battMwh: {},
      ed4hr: {}, electiveWait: {}, hospPresence: {},
      seifaIrsad: {}, dssPerDw: {}, dssRaw: {},
      commutePct: {}, npiLog: {},
    };

    for (const k of keys) {
      const h = dataMap.physical_housing?.by_division_key?.[k];
      const ba = dataMap.building_approvals?.by_division_key?.[k];
      const e = dataMap.physical_energy?.by_division_key?.[k];
      const hei = dataMap.health_env?.by_division_key?.[k];
      const mob = dataMap.mobility_waits?.by_division_key?.[k];
      const dss = dataMap.equity_survival?.dss_by_division?.by_division_key?.[k];
      const dw = h && h.census_2021_available !== false && Number(h.total_dwellings) > 0 ? Number(h.total_dwellings) : null;

      if (h && h.census_2021_available !== false) {
        if (h.high_rent_pct != null) raw.highRent[k] = Number(h.high_rent_pct);
        if (h.high_mortgage_pct != null) raw.highMortgage[k] = Number(h.high_mortgage_pct);
        if (h.social_housing_pct != null) raw.socialHousing[k] = Number(h.social_housing_pct);
      }
      if (ba) {
        if (ba.approvals_per_1000_dwellings != null) raw.approvalsPer1k[k] = Number(ba.approvals_per_1000_dwellings);
        if (ba.dwellings_approved_12m != null) raw.approvalsRaw[k] = Number(ba.dwellings_approved_12m);
      }
      if (e?.solar_kw_total != null) {
        raw.solarMw[k] = Number(e.solar_kw_total) / 1000;
        if (dw) raw.solarPerDw[k] = Number(e.solar_kw_total) / dw;
      }
      if (e?.battery_kwh_total != null) {
        raw.battMwh[k] = Number(e.battery_kwh_total) / 1000;
        if (dw) raw.battPerDw[k] = (Number(e.battery_kwh_total) * 1000) / dw;
      }
      const hosp = hei?.hospitals;
      if (hosp && Number(hosp.count) > 0) {
        if (hosp.ed_4hr_pct_avg != null) raw.ed4hr[k] = Number(hosp.ed_4hr_pct_avg);
        if (hosp.elective_median_wait_days_avg != null) raw.electiveWait[k] = Number(hosp.elective_median_wait_days_avg);
        raw.hospPresence[k] = Math.log1p(Number(hosp.count));
      }
      const irsad = mob?.seifa?.irsad_score ?? mob?.seifa?.irsad ?? mob?.seifa?.irsad_mean;
      if (irsad != null) raw.seifaIrsad[k] = Number(irsad);
      if (dss && (dss.jobseeker != null || dss.rent_assistance != null)) {
        const sc = Number(dss.jobseeker || 0) + Number(dss.rent_assistance || 0);
        raw.dssRaw[k] = sc;
        if (dw) raw.dssPerDw[k] = sc / dw;
      }
      if (mob?.commute?.transit_and_active_pct != null) raw.commutePct[k] = Number(mob.commute.transit_and_active_pct);
      const npiD = computeNpiPer100SqKm(k, dataMap, areaMap);
      if (npiD !== null) raw.npiLog[k] = Math.log1p(npiD);
    }

    const n = {
      highRent: normalizeMetricMap(raw.highRent, true),
      highMortgage: normalizeMetricMap(raw.highMortgage, true),
      approvalsPer1k: normalizeMetricMap(raw.approvalsPer1k, false),
      approvalsRaw: normalizeMetricMap(raw.approvalsRaw, false),
      socialHousing: normalizeMetricMap(raw.socialHousing, false),
      solarPerDw: normalizeMetricMap(raw.solarPerDw, false),
      solarMw: normalizeMetricMap(raw.solarMw, false),
      battPerDw: normalizeMetricMap(raw.battPerDw, false),
      battMwh: normalizeMetricMap(raw.battMwh, false),
      ed4hr: normalizeMetricMap(raw.ed4hr, false),
      electiveWait: normalizeMetricMap(raw.electiveWait, true),
      hospPresence: normalizeMetricMap(raw.hospPresence, false),
      seifaIrsad: normalizeMetricMap(raw.seifaIrsad, false),
      dssPerDw: normalizeMetricMap(raw.dssPerDw, true),
      dssRaw: normalizeMetricMap(raw.dssRaw, true),
      commutePct: normalizeMetricMap(raw.commutePct, false),
      npiLog: normalizeMetricMap(raw.npiLog, true),
    };

    const avg = (arr) => {
      const ok = arr.filter((x) => x !== undefined && x !== null && Number.isFinite(x));
      return ok.length ? ok.reduce((a, b) => a + b, 0) / ok.length : null;
    };

    const scores = {};
    for (const k of keys) {
      const pillars = {
        housing: avg([n.highRent[k], n.highMortgage[k], n.approvalsPer1k[k] !== undefined ? n.approvalsPer1k[k] : n.approvalsRaw[k], n.socialHousing[k]]),
        energy: avg([n.solarPerDw[k] !== undefined ? n.solarPerDw[k] : n.solarMw[k], n.battPerDw[k] !== undefined ? n.battPerDw[k] : n.battMwh[k]]),
        health: avg([n.ed4hr[k], n.electiveWait[k], n.hospPresence[k]]),
        floor: avg([n.seifaIrsad[k], n.dssPerDw[k] !== undefined ? n.dssPerDw[k] : n.dssRaw[k]]),
        mobility: avg([n.commutePct[k], n.npiLog[k]]),
      };
      let wSum = 0;
      let totW = 0;
      for (const [pid, w] of Object.entries(DEFAULT_INDEX_WEIGHTS)) {
        if (pillars[pid] !== null && Number.isFinite(pillars[pid])) {
          wSum += pillars[pid] * w;
          totW += w;
        }
      }
      scores[k] = totW > 0 ? Math.round((wSum / totW) * 10) / 10 : null;
    }
    return scores;
  }

  // Minimal data endpoints needed per layer ID (so topic pages only fetch 1-2 tiny JSONs)
  const ENDPOINTS = {
    physical_housing: "/data/physical_housing.json",
    building_approvals: "/data/building_approvals.json",
    physical_energy: "/data/physical_energy.json",
    health_env: "/data/health_env_integrity.json",
    mobility_waits: "/data/mobility_waits.json",
    equity_survival: "/data/equity_survival.json",
    housing_living_floor: "/api/housing-living-floor",
    income_labour: "/api/income-labour",
    headline_vs_reality: "/api/headline-vs-reality",
    medicare_health: "/api/medicare-health",
    education: "/api/education",
    fuel_excise: "/api/fuel-excise",
    food_prices: "/api/food-prices",
    insurance: "/api/insurance",
    bills_spotlight: "/api/bills-spotlight",
    pay_gaps: "/api/pay-gaps",
  };

  function divStateCode(feat) {
    const raw = feat?.properties?.state || "";
    return STATE_TO_CODE[raw] || raw.toUpperCase();
  }

  // Layer registry covering every layer used across / and /topics/* (matching web/app.js exactly)
  const LAYER_SPECS = {
    overall_index: {
      name: "Overall Baseline Score (0-100)",
      scale: "index",
      fixedDomain: { min: 0, mid: 50, max: 100 },
      needs: ["physical_housing", "building_approvals", "physical_energy", "health_env", "mobility_waits", "equity_survival"],
      computeAll(keys, dataMap, areaMap) {
        return computeOverallScores(keys, dataMap, areaMap);
      },
      fmt: (v) => `${fmtNum(v, 1)} / 100`,
      tick: (v) => `${fmtNum(v, 0)}`,
    },
    rungs_affordable_30pct: {
      name: "Income Groups Affording Local Rent (of 9)",
      scale: "abundance",
      fixedDomain: { min: 0, mid: 4.5, max: 9 },
      needs: ["housing_living_floor"],
      getValue: (k, f, d) => d.housing_living_floor?.by_division_key?.[k]?.rungs_affordable_30pct ?? null,
      fmt: (v) => `${fmtNum(v, 0)} / 9`,
      tick: (v) => `${fmtNum(v, 0)} / 9`,
    },
    min_wage_rent_share_pct: {
      name: "Minimum-Wage Rent Share (%)",
      scale: "pressure",
      needs: ["housing_living_floor"],
      getValue: (k, f, d) => d.housing_living_floor?.by_division_key?.[k]?.min_wage_rent_share_pct ?? null,
      fmt: (v) => `${fmtNum(v, 1)}%`,
      tick: (v) => `${fmtNum(v, 0)}%`,
    },
    local_rent_to_local_wage_pct: {
      name: "Local Rent to Local Median Wage (%)",
      scale: "pressure",
      needs: ["headline_vs_reality"],
      getValue: (k, f, d) => d.headline_vs_reality?.by_division_key?.[k]?.local_rent_to_local_wage_pct ?? null,
      fmt: (v) => `${fmtNum(v, 1)}%`,
      tick: (v) => `${fmtNum(v, 0)}%`,
    },
    bond_vs_cpi_rent_gap_pp: {
      name: "Market Bond Rent vs. CPI Rent Gap (pp)",
      scale: "pressure",
      needs: ["headline_vs_reality"],
      getValue: (k, f, d) => d.headline_vs_reality?.by_division_key?.[k]?.bond_vs_cpi_rent_gap_pp ?? null,
      fmt: (v) => `${v >= 0 ? "+" : ""}${fmtNum(v, 1)} pp`,
      tick: (v) => `${v >= 0 ? "+" : ""}${fmtNum(v, 0)} pp`,
    },
    housing_approvals_rate: {
      name: "New Housing Approvals (per 1k dwellings)",
      scale: "abundance",
      needs: ["building_approvals"],
      getValue: (k, f, d) => d.building_approvals?.by_division_key?.[k]?.approvals_per_1000_dwellings ?? null,
      fmt: (v) => `${fmtNum(v, 1)} / 1k`,
      tick: (v) => `${fmtNum(v, 0)} / 1k`,
    },
    high_rent_pct: {
      name: "High-Rent Share ($550+/wk)",
      scale: "pressure",
      needs: ["physical_housing"],
      getValue(k, f, d) {
        const h = d.physical_housing?.by_division_key?.[k];
        if (!h || h.census_2021_available === false || h.high_rent_pct == null) return null;
        return Number(h.high_rent_pct);
      },
      fmt: (v) => `${fmtNum(v, 1)}%`,
      tick: (v) => `${fmtNum(v, 0)}%`,
    },
    median_taxable_income_aud: {
      name: "Median Taxable Income (ATO)",
      scale: "abundance",
      needs: ["income_labour"],
      getValue: (k, f, d) => d.income_labour?.by_division_key?.[k]?.median_taxable_income_aud ?? null,
      fmt: (v) => `$${fmtNum(v, 0)}`,
      tick: (v) => `$${fmtNum(v / 1000, 0)}k`,
    },
    pad_asr_per_100k: {
      name: "Potentially Avoidable Deaths (ASR / 100k)",
      scale: "pressure",
      needs: ["medicare_health"],
      getValue: (k, f, d) => d.medicare_health?.by_division_key?.[k]?.pad_asr_per_100k ?? null,
      fmt: (v) => `${fmtNum(v, 1)} / 100k`,
      tick: (v) => `${fmtNum(v, 0)}`,
    },
    gp_fte_per_100k: {
      name: "GP Clinical FTE per 100,000 Residents",
      scale: "abundance",
      needs: ["medicare_health"],
      getValue: (k, f, d) => d.medicare_health?.by_division_key?.[k]?.gp_fte_per_100k ?? null,
      fmt: (v) => `${fmtNum(v, 1)} / 100k`,
      tick: (v) => `${fmtNum(v, 0)}`,
    },
    gp_avg_oop_aud: {
      name: "Average GP Out-of-Pocket Gap ($/visit)",
      scale: "pressure",
      needs: ["medicare_health"],
      getValue: (k, f, d) => d.medicare_health?.by_division_key?.[k]?.gp_avg_oop_aud ?? null,
      fmt: (v) => `$${fmtNum(v, 2)}`,
      tick: (v) => `$${fmtNum(v, 0)}`,
    },
    specialist_avg_oop_aud: {
      name: "Average Specialist Gap ($/visit)",
      scale: "pressure",
      needs: ["medicare_health"],
      getValue: (k, f, d) => d.medicare_health?.by_division_key?.[k]?.specialist_avg_oop_aud ?? null,
      fmt: (v) => `$${fmtNum(v, 0)}`,
      tick: (v) => `$${fmtNum(v, 0)}`,
    },
    weighted_mean_icsea: {
      name: "Enrolment-Weighted School ICSEA",
      scale: "abundance",
      needs: ["education"],
      getValue: (k, f, d) => d.education?.by_division_key?.[k]?.weighted_mean_icsea ?? null,
      fmt: (v) => `${fmtNum(v, 0)}`,
      tick: (v) => `${fmtNum(v, 0)}`,
    },
    icsea_sector_gap: {
      name: "Non-Govt minus Govt ICSEA Gap",
      scale: "diverging",
      needs: ["education"],
      getValue: (k, f, d) => d.education?.by_division_key?.[k]?.icsea_sector_gap ?? null,
      fmt: (v) => `${v >= 0 ? "+" : ""}${fmtNum(v, 1)}`,
      tick: (v) => `${v >= 0 ? "+" : ""}${fmtNum(v, 0)}`,
    },
    bottom_sea_quarter_pct: {
      name: "Students in Bottom SEA Quarter (%)",
      scale: "pressure",
      needs: ["education"],
      getValue: (k, f, d) => d.education?.by_division_key?.[k]?.bottom_sea_quarter_pct ?? null,
      fmt: (v) => `${fmtNum(v, 1)}%`,
      tick: (v) => `${fmtNum(v, 0)}%`,
    },
    year12_completion_pct: {
      name: "Adult Year 12 Completion (%)",
      scale: "abundance",
      needs: ["education"],
      getValue: (k, f, d) => d.education?.by_division_key?.[k]?.year12_completion_pct ?? null,
      fmt: (v) => `${fmtNum(v, 1)}%`,
      tick: (v) => `${fmtNum(v, 0)}%`,
    },
    help_debt_holders_pct: {
      name: "HECS-HELP Debt Share (%)",
      scale: "pressure",
      needs: ["income_labour"],
      getValue(k, f, d) {
        const il = d.income_labour?.by_division_key?.[k];
        if (!il || !il.taxpayers_count || il.help_debt_holders_count == null) return null;
        return (Number(il.help_debt_holders_count) / Number(il.taxpayers_count)) * 100;
      },
      fmt: (v) => `${fmtNum(v, 1)}%`,
      tick: (v) => `${fmtNum(v, 0)}%`,
    },
    unemployment_rate_pct: {
      name: "Headline Unemployment Rate (SALM %)",
      scale: "pressure",
      needs: ["income_labour"],
      getValue: (k, f, d) => d.income_labour?.by_division_key?.[k]?.unemployment_rate_pct ?? null,
      fmt: (v) => `${fmtNum(v, 1)}%`,
      tick: (v) => `${fmtNum(v, 1)}%`,
    },
    unemployment_payment_rate_pct: {
      name: "Unemployment-Payment Rate (% of Labour Force)",
      scale: "pressure",
      needs: ["headline_vs_reality"],
      getValue: (k, f, d) => d.headline_vs_reality?.by_division_key?.[k]?.unemployment_payment_rate_pct ?? null,
      fmt: (v) => `${fmtNum(v, 1)}%`,
      tick: (v) => `${fmtNum(v, 0)}%`,
    },
    concession_cards_per_100_residents: {
      name: "Concession Cards per 100 Residents",
      scale: "pressure",
      needs: ["income_labour"],
      getValue: (k, f, d) => d.income_labour?.by_division_key?.[k]?.concession_cards_per_100_residents ?? null,
      fmt: (v) => `${fmtNum(v, 1)} / 100`,
      tick: (v) => `${fmtNum(v, 0)}`,
    },
    mean_to_median_income_ratio: {
      name: "Mean-to-Median Income Skew Ratio",
      scale: "neutral",
      needs: ["income_labour"],
      getValue: (k, f, d) => d.income_labour?.by_division_key?.[k]?.mean_to_median_income_ratio ?? null,
      fmt: (v) => `${fmtNum(v, 2)}x`,
      tick: (v) => `${fmtNum(v, 2)}x`,
    },
    solar_per_dwelling: {
      name: "Rooftop Solar (kW per dwelling)",
      scale: "abundance",
      needs: ["physical_energy", "physical_housing"],
      getValue(k, f, d) {
        const kw = d.physical_energy?.by_division_key?.[k]?.solar_kw_total;
        const h = d.physical_housing?.by_division_key?.[k];
        if (kw == null || !h || h.census_2021_available === false || !Number(h.total_dwellings)) return null;
        return Number(kw) / Number(h.total_dwellings);
      },
      fmt: (v) => `${fmtNum(v, 2)} kW/dw`,
      tick: (v) => `${fmtNum(v, 1)} kW`,
    },
    battery_per_dwelling: {
      name: "Home Battery Storage (Wh per dwelling)",
      scale: "abundance",
      needs: ["physical_energy", "physical_housing"],
      getValue(k, f, d) {
        const kwh = d.physical_energy?.by_division_key?.[k]?.battery_kwh_total;
        const h = d.physical_housing?.by_division_key?.[k];
        if (kwh == null || !h || h.census_2021_available === false || !Number(h.total_dwellings)) return null;
        return (Number(kwh) * 1000) / Number(h.total_dwellings);
      },
      fmt: (v) => `${fmtNum(v, 0)} Wh/dw`,
      tick: (v) => `${fmtNum(v, 0)} Wh`,
    },
    ulp_median_cpl: {
      name: "Unleaded Petrol Median Price (c/L)",
      scale: "pressure",
      needs: ["fuel_excise"],
      getValue(k, f, d) {
        const rec = d.fuel_excise?.by_division_key?.[k];
        return rec && rec.station_data_available && rec.ulp_median_cpl != null ? Number(rec.ulp_median_cpl) : null;
      },
      fmt: (v) => `${fmtNum(v, 1)} c/L`,
      tick: (v) => `${fmtNum(v, 0)}c`,
    },
    ulp_margin_above_tgp_cpl: {
      name: "Petrol Margin Above Wholesale TGP (c/L)",
      scale: "pressure",
      needs: ["fuel_excise"],
      getValue(k, f, d) {
        const rec = d.fuel_excise?.by_division_key?.[k];
        return rec && rec.station_data_available && rec.ulp_margin_above_tgp_cpl != null ? Number(rec.ulp_margin_above_tgp_cpl) : null;
      },
      fmt: (v) => `${v >= 0 ? "+" : ""}${fmtNum(v, 1)} c/L`,
      tick: (v) => `${v >= 0 ? "+" : ""}${fmtNum(v, 0)}c`,
    },
    car_locked_pct: {
      name: "Car-Locked Commuters (%)",
      scale: "pressure",
      needs: ["mobility_waits"],
      getValue(k, f, d) {
        const cm = d.mobility_waits?.by_division_key?.[k]?.commute;
        if (!cm || cm.car_pct == null || cm.wfh_pct == null) return null;
        return (1 - Number(cm.wfh_pct) / 100) * Number(cm.car_pct);
      },
      fmt: (v) => `${fmtNum(v, 1)}%`,
      tick: (v) => `${fmtNum(v, 0)}%`,
    },
    food_vs_wage_gap_pp: {
      name: "5-Year Food CPI minus Wage Growth (pp)",
      scale: "pressure",
      needs: ["food_prices"],
      getValue: (k, f, d) => d.food_prices?.by_state?.[divStateCode(f)]?.food_vs_wage_gap_pp ?? null,
      fmt: (v) => `${v >= 0 ? "+" : ""}${fmtNum(v, 1)} pp`,
      tick: (v) => `+${fmtNum(v, 1)} pp`,
    },
    insurance_cpi_5y_pct: {
      name: "5-Year Insurance CPI Increase (%)",
      scale: "pressure",
      needs: ["insurance"],
      getValue: (k, f, d) => d.insurance?.cpi_insurance?.by_state?.[divStateCode(f)]?.insurance_5y_pct ?? null,
      fmt: (v) => `+${fmtNum(v, 1)}%`,
      tick: (v) => `+${fmtNum(v, 0)}%`,
    },
    home_insurance_claims_ratio_pct: {
      name: "Home & Contents Claims Payout Ratio (%)",
      scale: "neutral",
      needs: ["insurance"],
      getValue: (k, f, d) => d.insurance?.general_insurance?.by_class?.home_and_contents?.by_state?.[divStateCode(f)]?.claims_payout_ratio_pct ?? null,
      fmt: (v) => `${fmtNum(v, 1)}%`,
      tick: (v) => `${fmtNum(v, 0)}%`,
    },
    npi_per_100sqkm: {
      name: "Industrial Pollutant Density (NPI / 100 km²)",
      scale: "pressure",
      logScale: true,
      needs: ["health_env"],
      getValue: (k, f, d, areaMap) => computeNpiPer100SqKm(k, d, areaMap),
      fmt: (v) => (v >= 10 ? `${fmtNum(v, 1)} / 100 km²` : `${fmtNum(v, 2)} / 100 km²`),
      tick: (v) => (v < 0.1 ? fmtNum(v, 2) : fmtNum(v, 1)),
    },
    spotlight_bills_aye_pct: {
      name: "2026 Spotlight Bills: Aye Vote Share (%)",
      scale: "abundance",
      fixedDomain: { min: 0, mid: 50, max: 100 },
      needs: ["bills_spotlight"],
      getValue(k, f, d) {
        const rec = d.bills_spotlight?.by_division_key?.[k];
        if (!rec || rec.is_speaker) return null;
        return rec.aye_pct != null ? Number(rec.aye_pct) : null;
      },
      fmt: (v) => `${fmtNum(v, 0)}% Aye`,
      tick: (v) => `${fmtNum(v, 0)}%`,
    },
    gender_income_gap_pct: {
      name: "Gender Income Gap (%)",
      scale: "pressure",
      needs: ["pay_gaps"],
      getValue: (k, f, d) => d.pay_gaps?.by_division_key?.[k]?.gender_income_gap_pct ?? null,
      fmt: (v) => `${fmtNum(v, 1)}%`,
      tick: (v) => `${fmtNum(v, 0)}%`,
    },
    income_gini_2024: {
      name: "Income Inequality (Gini)",
      scale: "pressure",
      needs: ["pay_gaps"],
      getValue: (k, f, d) => d.pay_gaps?.by_division_key?.[k]?.income_gini_2024 ?? null,
      fmt: (v) => fmtNum(v, 3),
      tick: (v) => fmtNum(v, 2),
    },
    capital_income_share_pct: {
      name: "Capital vs. Wage Income Share (%)",
      scale: "neutral",
      needs: ["pay_gaps"],
      getValue: (k, f, d) => d.pay_gaps?.by_division_key?.[k]?.capital_income_share_pct ?? null,
      fmt: (v) => `${fmtNum(v, 1)}%`,
      tick: (v) => `${fmtNum(v, 0)}%`,
    },
    seifa_irsad_score: {
      name: "Socio-Economic Advantage (SEIFA IRSAD)",
      scale: "abundance",
      needs: ["pay_gaps"],
      getValue: (k, f, d) => d.pay_gaps?.by_division_key?.[k]?.seifa_irsad_score ?? null,
      fmt: (v) => fmtNum(v, 0),
      tick: (v) => fmtNum(v, 0),
    },
  };

  // Web Mercator projection helpers
  function mercX(lon) {
    return lon;
  }
  function mercY(lat) {
    const clamped = Math.max(-82, Math.min(82, lat));
    const rad = (clamped * Math.PI) / 180;
    return (Math.log(Math.tan(Math.PI / 4 + rad / 2)) * 180) / Math.PI;
  }

  function isMainlandRing(ring) {
    if (!ring || !ring.length) return false;
    let sumLon = 0;
    let sumLat = 0;
    for (const pt of ring) {
      sumLon += pt[0];
      sumLat += pt[1];
    }
    const cLon = sumLon / ring.length;
    const cLat = sumLat / ring.length;
    return cLon >= 111.5 && cLon <= 155.0 && cLat >= -44.2 && cLat <= -9.2;
  }

  function getFeaturePolygons(feat, mainlandOnly) {
    const geom = feat?.geometry;
    if (!geom) return [];
    const polys = geom.type === "Polygon" ? [geom.coordinates] : geom.type === "MultiPolygon" ? geom.coordinates : [];
    if (!mainlandOnly) return polys;
    const kept = polys.filter((p) => p && p[0] && isMainlandRing(p[0]));
    return kept.length ? kept : polys;
  }

  function computeBbox(features, mainlandOnly) {
    let minX = Infinity;
    let maxX = -Infinity;
    let minY = Infinity;
    let maxY = -Infinity;
    for (const feat of features) {
      for (const poly of getFeaturePolygons(feat, mainlandOnly)) {
        const outer = poly[0];
        if (!outer) continue;
        for (const pt of outer) {
          const x = mercX(pt[0]);
          const y = mercY(pt[1]);
          if (x < minX) minX = x;
          if (x > maxX) maxX = x;
          if (y < minY) minY = y;
          if (y > maxY) maxY = y;
        }
      }
    }
    return { minX, maxX, minY, maxY };
  }

  function ringsToPath(polys, proj) {
    let d = "";
    for (const poly of polys) {
      for (const ring of poly) {
        if (!ring || ring.length < 3) continue;
        for (let i = 0; i < ring.length; i++) {
          const [sx, sy] = proj(ring[i][0], ring[i][1]);
          d += (i === 0 ? "M" : "L") + sx.toFixed(1) + "," + sy.toFixed(1);
        }
        d += "Z";
      }
    }
    return d;
  }

  let cachedStateBorderGeoRef = null;
  let cachedStateBorderLines = null;

  function extractStateBorderLines(geojson) {
    if (geojson && cachedStateBorderGeoRef === geojson && cachedStateBorderLines) {
      return cachedStateBorderLines;
    }
    const edgeStates = new Map();
    const edgeCoords = new Map();

    const visitRings = (geom, cb) => {
      if (!geom) return;
      if (geom.type === "Polygon") {
        for (const ring of geom.coordinates) cb(ring);
      } else if (geom.type === "MultiPolygon") {
        for (const poly of geom.coordinates) {
          for (const ring of poly) cb(ring);
        }
      }
    };

    for (const feature of geojson?.features || []) {
      const st = feature.properties?.state || "";
      if (!st) continue;
      visitRings(feature.geometry, (ring) => {
        for (let i = 0; i < ring.length - 1; i++) {
          const ax = Math.round(ring[i][0] * 10000);
          const ay = Math.round(ring[i][1] * 10000);
          const bx = Math.round(ring[i + 1][0] * 10000);
          const by = Math.round(ring[i + 1][1] * 10000);
          if (ax === bx && ay === by) continue;
          const aKey = `${ax},${ay}`;
          const bKey = `${bx},${by}`;
          const key = aKey < bKey ? `${aKey}|${bKey}` : `${bKey}|${aKey}`;
          let set = edgeStates.get(key);
          if (!set) {
            set = new Set();
            edgeStates.set(key, set);
            edgeCoords.set(key, aKey < bKey ? [ring[i], ring[i + 1]] : [ring[i + 1], ring[i]]);
          }
          set.add(st);
        }
      });
    }

    const adj = new Map();
    const segs = [];
    for (const [key, set] of edgeStates.entries()) {
      if (set.size < 2) continue;
      const [pA, pB] = edgeCoords.get(key);
      const [kA, kB] = key.split("|");
      const idx = segs.length;
      segs.push({ kA, kB, pA, pB, used: false });
      if (!adj.has(kA)) adj.set(kA, []);
      if (!adj.has(kB)) adj.set(kB, []);
      adj.get(kA).push(idx);
      adj.get(kB).push(idx);
    }

    const lines = [];
    for (let i = 0; i < segs.length; i++) {
      if (segs[i].used) continue;
      segs[i].used = true;
      const chain = [segs[i].pA, segs[i].pB];
      let headKey = segs[i].kA;
      let tailKey = segs[i].kB;

      while (true) {
        const nextList = adj.get(tailKey) || [];
        let found = -1;
        for (const ni of nextList) {
          if (!segs[ni].used) {
            found = ni;
            break;
          }
        }
        if (found === -1) break;
        segs[found].used = true;
        if (segs[found].kA === tailKey) {
          chain.push(segs[found].pB);
          tailKey = segs[found].kB;
        } else {
          chain.push(segs[found].pA);
          tailKey = segs[found].kA;
        }
      }

      while (true) {
        const prevList = adj.get(headKey) || [];
        let found = -1;
        for (const pi of prevList) {
          if (!segs[pi].used) {
            found = pi;
            break;
          }
        }
        if (found === -1) break;
        segs[found].used = true;
        if (segs[found].kB === headKey) {
          chain.unshift(segs[found].pA);
          headKey = segs[found].kA;
        } else {
          chain.unshift(segs[found].pB);
          headKey = segs[found].kB;
        }
      }

      lines.push(chain);
    }

    cachedStateBorderGeoRef = geojson;
    cachedStateBorderLines = lines;
    return lines;
  }

  function buildStateBorderSvgPath(geojson, proj) {
    const lines = extractStateBorderLines(geojson);
    if (!lines.length) return "";
    let d = "";
    for (const chain of lines) {
      if (!chain || chain.length < 2) continue;
      for (let i = 0; i < chain.length; i++) {
        const [sx, sy] = proj(chain[i][0], chain[i][1]);
        d += (i === 0 ? "M" : "L") + sx.toFixed(1) + "," + sy.toFixed(1);
      }
    }
    if (!d) return "";
    return `<path class="sm-state-borders" d="${d}" fill="none" stroke="#ffffff" stroke-opacity="0.92" stroke-width="1.4" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke" />`;
  }

  function computeDomain(valuesObj, spec) {
    if (spec.fixedDomain) {
      const vals = Object.values(valuesObj).filter((v) => v !== null && v !== undefined && Number.isFinite(v));
      vals.sort((a, b) => a - b);
      const med = vals.length ? vals[Math.floor((vals.length - 1) * 0.5)] : null;
      return { ...spec.fixedDomain, median: med, count: vals.length };
    }
    const vals = Object.values(valuesObj).filter((v) => v !== null && v !== undefined && Number.isFinite(v));
    vals.sort((a, b) => a - b);
    if (!vals.length) return { min: 0, mid: 50, max: 100, median: null, count: 0 };
    const p05 = vals[Math.floor((vals.length - 1) * 0.05)];
    const p50 = vals[Math.floor((vals.length - 1) * 0.5)];
    const p95 = vals[Math.floor((vals.length - 1) * 0.95)];
    const min = p95 > p05 ? p05 : vals[0];
    const max = p95 > p05 ? p95 : (vals[vals.length - 1] > min ? vals[vals.length - 1] : min + 1);
    if (spec.scale === "diverging") {
      const mAbs = Math.max(Math.abs(min), Math.abs(max), 1);
      return { min: -mAbs, mid: 0, max: mAbs, median: p50, count: vals.length };
    }
    if (spec.logScale) {
      const lMin = Math.log1p(Math.max(0, min));
      const lMax = Math.log1p(Math.max(0, max));
      const mid = Math.expm1((lMin + lMax) / 2);
      return { min, mid, max, median: p50, count: vals.length, logScale: true };
    }
    return { min, mid: (min + max) / 2, max, median: p50, count: vals.length };
  }

  function buildMapHref(opts) {
    const params = new URLSearchParams();
    if (opts.cat && !opts.layer) {
      params.set("cat", opts.cat);
    } else if (opts.layer) {
      params.set("layer", opts.layer);
    }
    if (opts.bill) params.set("bill", opts.bill);
    if (opts.division) params.set("div", opts.division);
    const qs = params.toString();
    return qs ? `/map?${qs}` : "/map";
  }

  function buildLegendHtml(spec, domain, billObj) {
    if (billObj) {
      const counts = billObj.counts || {};
      const items = SPOTLIGHT_VOTE_ORDER.map((code) => {
        const m = SPOTLIGHT_VOTE_META[code];
        const c = counts[code];
        const cTxt = c != null ? ` (${c})` : "";
        return `<span class="static-map-cat-item"><span class="static-map-cat-swatch" style="background:${m.color}"></span>${escapeHtml(m.label)}${escapeHtml(cTxt)}</span>`;
      }).join("");
      return `<div class="static-map-cat-legend">${items}</div>`;
    }
    const fmtT = spec.tick || ((v) => fmtNum(v, 1));
    const midLabel = spec.logScale ? `${fmtT(domain.mid)} (log scale)` : fmtT(domain.mid);
    return `
      <div class="static-map-legend">
        <div class="static-map-legend-bar scale-${escapeHtml(spec.scale)}"></div>
        <div class="static-map-legend-ticks">
          <span>${escapeHtml(fmtT(domain.min))}</span>
          <span>${escapeHtml(midLabel)}</span>
          <span>${escapeHtml(fmtT(domain.max))}</span>
        </div>
      </div>
    `;
  }

  function computeValuesAndDomain(spec, features, keys, dataMap, areaMap) {
    let valuesByKey = {};
    if (typeof spec.computeAll === "function") {
      valuesByKey = spec.computeAll(keys, dataMap, areaMap);
    } else {
      for (const feat of features) {
        const k = feat.properties?.key;
        if (!k) continue;
        const v = spec.getValue(k, feat, dataMap, areaMap);
        valuesByKey[k] = v !== null && v !== undefined && Number.isFinite(Number(v)) ? Number(v) : null;
      }
    }
    const domain = computeDomain(valuesByKey, spec);
    return { valuesByKey, domain };
  }

  function resolveSubdivData(subdivArg, divKey) {
    if (!subdivArg || !divKey) return null;
    const direct = subdivArg[divKey];
    if (direct && (direct.division || direct.sa2 || direct.fuel || direct.schools || direct.poa)) {
      return direct;
    }
    if (subdivArg.division && String(subdivArg.division).toLowerCase() === divKey) {
      return subdivArg;
    }
    if (subdivArg.sa2 || subdivArg.fuel || subdivArg.schools || subdivArg.poa) {
      return subdivArg;
    }
    return null;
  }

  function resolveSubdivLayerKey(layerId) {
    return layerId === "seifa_irsad_score" ? "seifa_irsad" : layerId;
  }

  function extractSubdivPointsForLayer(subdivData, layerId) {
    if (!subdivData || !layerId) return [];
    const lookupKey = resolveSubdivLayerKey(layerId);
    const grainInfo = subdivData.metric_grain_map?.[layerId] || subdivData.metric_grain_map?.[lookupKey];
    if (!grainInfo) return [];
    const arrKey = grainInfo.grain === "school" ? "schools" : grainInfo.grain;
    const arr = subdivData[arrKey] || [];
    const pts = [];
    for (const item of arr) {
      const val = item?.m?.[grainInfo.field];
      if (val === null || val === undefined || !Number.isFinite(Number(val))) continue;
      if (item.lat == null || item.lon == null) continue;
      pts.push({ lat: Number(item.lat), lon: Number(item.lon), val: Number(val), name: item.name || "" });
    }
    return pts;
  }

  function buildZoomedSideMarkup({
    side,
    uid,
    divKey,
    targetFeat,
    features,
    layerId,
    spec,
    res,
    subdivData,
    wantSub,
    box,
    W,
    H,
  }) {
    if (!targetFeat) {
      return { defs: "", groupMarkup: "", subSummary: "" };
    }
    const tb = computeBbox([targetFeat], true);
    const spanX = Math.max(tb.maxX - tb.minX, 0.015);
    const spanY = Math.max(tb.maxY - tb.minY, 0.015);
    const boxW = box.x1 - box.x0;
    const boxH = box.y1 - box.y0;
    const scale = Math.min(boxW / spanX, boxH / spanY);
    const drawW = spanX * scale;
    const drawH = spanY * scale;
    const offX = box.x0 + (boxW - drawW) / 2;
    const offY = box.y0 + (boxH - drawH) / 2;

    const proj = (lon, lat) => [
      offX + (mercX(lon) - tb.minX) * scale,
      offY + (tb.maxY - mercY(lat)) * scale,
    ];

    // Full SVG viewport bounds in Mercator coordinates so neighbours fill the entire visible side
    const visMinX = tb.minX - offX / scale;
    const visMaxX = tb.minX + (W - offX) / scale;
    const visMaxY = tb.maxY + offY / scale;
    const visMinY = tb.maxY - (H - offY) / scale;

    const bgPaths = [];
    let targetDStr = "";
    for (const feat of features) {
      const k = feat.properties?.key;
      if (!k) continue;
      const polys = getFeaturePolygons(feat, true);
      if (!polys.length) continue;
      const fb = computeBbox([feat], true);
      if (fb.maxX < visMinX || fb.minX > visMaxX || fb.maxY < visMinY || fb.minY > visMaxY) {
        continue;
      }
      const dStr = ringsToPath(polys, proj);
      if (!dStr) continue;
      if (k === divKey) {
        targetDStr = dStr;
      } else {
        bgPaths.push(`<path d="${dStr}" fill="#efede6" fill-rule="evenodd" stroke="#d6d3cb" stroke-width="0.9" stroke-linejoin="round" />`);
      }
    }

    const fill = colorForScaleValue(res.valuesByKey[divKey], spec.scale, res.domain, spec.logScale);
    let defs = "";
    let targetMarkup = targetDStr
      ? `<path d="${targetDStr}" fill="${fill}" fill-rule="evenodd" fill-opacity="0.9" stroke="#181a1b" stroke-width="1.7" stroke-linejoin="round" />`
      : "";
    let subSummary = "";

    // Never rescale proxy-unit layers locally; keep the honest shared-domain choropleth fill
    if (wantSub && subdivData && targetDStr && !PROXY_HEATMAP_LAYERS.has(layerId)) {
      const pts = extractSubdivPointsForLayer(subdivData, layerId);
      if (pts.length && res.domain && Number.isFinite(res.domain.min)) {
        const heatDomain = res.domain;
        const divClipId = `sm-divclip-${side}-${uid}`;
        defs = `<clipPath id="${divClipId}" clipPathUnits="userSpaceOnUse"><path d="${targetDStr}" clip-rule="evenodd" /></clipPath>`;

        let hasIdw = false;
        let idwImgMarkup = "";
        if (pts.length >= 2) {
          const imgX = Math.max(0, offX - 2);
          const imgY = Math.max(0, offY - 2);
          const imgW = Math.min(W - imgX, drawW + 4);
          const imgH = Math.min(H - imgY, drawH + 4);
          const idwUrl = renderIdwDataUrl(pts, proj, imgX, imgY, imgW, imgH, spec.scale, heatDomain, spec.logScale);
          if (idwUrl) {
            idwImgMarkup = `<image href="${idwUrl}" x="${imgX.toFixed(1)}" y="${imgY.toFixed(1)}" width="${imgW.toFixed(1)}" height="${imgH.toFixed(1)}" preserveAspectRatio="none" />`;
            hasIdw = true;
          }
        }

        const dotR = hasIdw ? 2.4 : (pts.length > 50 ? 2.8 : 3.6);
        const dotSw = hasIdw ? 0.9 : 1.05;
        const circles = pts.map((pt) => {
          const [cx, cy] = proj(pt.lon, pt.lat);
          const c = colorForScaleValue(pt.val, spec.scale, heatDomain, spec.logScale);
          return `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${dotR}" fill="${c}" stroke="#ffffff" stroke-width="${dotSw}" />`;
        });
        const subDotsMarkup = `<g class="static-map-subdots">${circles.join("")}</g>`;
        const baseFillMarkup = hasIdw
          ? ""
          : `<path d="${targetDStr}" fill="${fill}" fill-rule="evenodd" fill-opacity="0.9" />`;

        targetMarkup =
          `<g clip-path="url(#${divClipId})">${baseFillMarkup}${idwImgMarkup}${subDotsMarkup}</g>` +
          `<path d="${targetDStr}" fill="none" stroke="#181a1b" stroke-width="1.7" stroke-linejoin="round" />`;

        const sp = subdivData.spreads?.[layerId] || subdivData.spreads?.[resolveSubdivLayerKey(layerId)];
        if (sp && sp.min && sp.max) {
          subSummary = `${pts.length} local pts: ${spec.fmt(sp.min.val)} to ${spec.fmt(sp.max.val)}`;
        } else {
          subSummary = `${pts.length} local points`;
        }
      }
    }

    return {
      defs,
      groupMarkup: `${bgPaths.join("")}${targetMarkup}`,
      subSummary,
    };
  }

  function buildZoomControlsHtml() {
    return `
      <div class="static-map-zoom-controls" role="group" aria-label="Map zoom controls">
        <button type="button" class="static-map-zoom-btn" data-zoom="in" aria-label="Zoom in" title="Zoom in">+</button>
        <button type="button" class="static-map-zoom-btn" data-zoom="out" aria-label="Zoom out" title="Zoom out" disabled>&minus;</button>
        <button type="button" class="static-map-zoom-btn static-map-zoom-reset" data-zoom="reset" aria-label="Reset view" title="Reset view" disabled>1&times;</button>
      </div>
    `;
  }

  function attachPanZoomController({ stage, svg, W, H, getTargetHref, isIgnoredTarget }) {
    if (!stage || !svg || typeof stage.addEventListener !== "function") return null;
    const groups = Array.from(svg.querySelectorAll(".static-map-panzoom"));
    if (!groups.length) return null;

    const controls = stage.querySelector(".static-map-zoom-controls");
    const btnIn = controls ? controls.querySelector('[data-zoom="in"]') : null;
    const btnOut = controls ? controls.querySelector('[data-zoom="out"]') : null;
    const btnReset = controls ? controls.querySelector('[data-zoom="reset"]') : null;

    let k = 1;
    let tx = 0;
    let ty = 0;
    let clickNavTimer = null;

    function cancelPendingNav() {
      if (clickNavTimer !== null) {
        clearTimeout(clickNavTimer);
        clickNavTimer = null;
      }
    }

    function clientToSvg(clientX, clientY) {
      const rect = svg.getBoundingClientRect();
      if (!rect || rect.width <= 0 || rect.height <= 0) return { x: W / 2, y: H / 2 };
      return {
        x: ((clientX - rect.left) / rect.width) * W,
        y: ((clientY - rect.top) / rect.height) * H,
      };
    }

    function applyTransform(nextK, nextTx, nextTy) {
      const clampedK = Math.max(1, Math.min(MAX_STATIC_ZOOM, nextK));
      if (clampedK <= 1.001) {
        k = 1;
        tx = 0;
        ty = 0;
      } else {
        k = clampedK;
        const minTx = W * (1 - k);
        const minTy = H * (1 - k);
        tx = Math.max(minTx, Math.min(0, nextTx));
        ty = Math.max(minTy, Math.min(0, nextTy));
      }

      const tf = k > 1 ? `translate(${tx.toFixed(2)}, ${ty.toFixed(2)}) scale(${k.toFixed(4)})` : "";
      const showBorders = k >= 2.2;
      for (const g of groups) {
        if (tf) g.setAttribute("transform", tf);
        else g.removeAttribute("transform");
        if (g.classList && typeof g.classList.toggle === "function") {
          g.classList.toggle("show-borders", showBorders);
        }
      }

      stage.classList.toggle("is-zoomed", k > 1);
      if (btnIn) btnIn.disabled = k >= MAX_STATIC_ZOOM - 0.01;
      if (btnOut) btnOut.disabled = k <= 1.001;
      if (btnReset) {
        btnReset.disabled = k <= 1.001;
        btnReset.textContent = k > 1.001 ? "\u21BA" : "1\u00D7";
      }
    }

    function zoomAt(factor, fx, fy) {
      const newK = Math.max(1, Math.min(MAX_STATIC_ZOOM, k * factor));
      const ratio = newK / k;
      const newTx = fx - (fx - tx) * ratio;
      const newTy = fy - (fy - ty) * ratio;
      applyTransform(newK, newTx, newTy);
    }

    function isIgnored(target) {
      if (controls && target && (target === controls || (controls.contains && controls.contains(target)))) {
        return true;
      }
      return typeof isIgnoredTarget === "function" ? Boolean(isIgnoredTarget(target)) : false;
    }

    if (controls) {
      controls.addEventListener("pointerdown", (e) => {
        e.stopPropagation();
        cancelPendingNav();
      });
      controls.addEventListener("click", (e) => {
        e.stopPropagation();
      });
      controls.addEventListener("dblclick", (e) => {
        e.stopPropagation();
      });
    }
    if (btnIn) {
      btnIn.addEventListener("click", (e) => {
        e.preventDefault();
        e.stopPropagation();
        cancelPendingNav();
        zoomAt(1.6, W / 2, H / 2);
      });
    }
    if (btnOut) {
      btnOut.addEventListener("click", (e) => {
        e.preventDefault();
        e.stopPropagation();
        cancelPendingNav();
        zoomAt(1 / 1.6, W / 2, H / 2);
      });
    }
    if (btnReset) {
      btnReset.addEventListener("click", (e) => {
        e.preventDefault();
        e.stopPropagation();
        cancelPendingNav();
        applyTransform(1, 0, 0);
      });
    }

    // Trackpad pinch ONLY (ctrlKey === true) — never hijack normal vertical page scroll
    stage.addEventListener(
      "wheel",
      (e) => {
        if (!e.ctrlKey) return;
        e.preventDefault();
        cancelPendingNav();
        const pt = clientToSvg(e.clientX, e.clientY);
        const factor = Math.exp(-e.deltaY * 0.01);
        zoomAt(factor, pt.x, pt.y);
      },
      { passive: false }
    );

    // Double-click zooms in 1.8x toward cursor without navigating
    stage.addEventListener("dblclick", (e) => {
      if (isIgnored(e.target)) return;
      e.preventDefault();
      cancelPendingNav();
      const pt = clientToSvg(e.clientX, e.clientY);
      zoomAt(1.8, pt.x, pt.y);
    });

    // Pointer panning (when k > 1) + two-finger touch pinch zoom + click-without-drag navigation
    const activePointers = new Map();
    let singleDown = null;
    let isPanning = false;
    let didPinch = false;
    let pinchPrevDist = 0;
    let pinchPrevMid = null;

    function getPinchState() {
      const pts = Array.from(activePointers.values());
      if (pts.length < 2) return null;
      const dist = Math.hypot(pts[1].x - pts[0].x, pts[1].y - pts[0].y);
      const mid = clientToSvg((pts[0].x + pts[1].x) / 2, (pts[0].y + pts[1].y) / 2);
      return { dist: Math.max(dist, 1), mid };
    }

    stage.addEventListener("pointerdown", (e) => {
      if (isIgnored(e.target)) return;
      if (e.pointerType === "mouse" && e.button !== 0) return;
      cancelPendingNav();
      activePointers.set(e.pointerId, { x: e.clientX, y: e.clientY });

      if (activePointers.size === 1) {
        isPanning = false;
        didPinch = false;
        const svgPt = clientToSvg(e.clientX, e.clientY);
        singleDown = {
          id: e.pointerId,
          clientX: e.clientX,
          clientY: e.clientY,
          svgX: svgPt.x,
          svgY: svgPt.y,
          startTx: tx,
          startTy: ty,
        };
        if (k > 1 && typeof stage.setPointerCapture === "function") {
          try { stage.setPointerCapture(e.pointerId); } catch {}
        }
      } else if (activePointers.size === 2) {
        didPinch = true;
        isPanning = false;
        singleDown = null;
        stage.classList.remove("is-panning");
        const ps = getPinchState();
        pinchPrevDist = ps ? ps.dist : 1;
        pinchPrevMid = ps ? ps.mid : { x: W / 2, y: H / 2 };
      }
    });

    stage.addEventListener("pointermove", (e) => {
      if (!activePointers.has(e.pointerId)) return;
      activePointers.set(e.pointerId, { x: e.clientX, y: e.clientY });

      if (activePointers.size >= 2) {
        e.preventDefault();
        const ps = getPinchState();
        if (ps && pinchPrevMid && pinchPrevDist > 0) {
          const factor = ps.dist / pinchPrevDist;
          const dx = ps.mid.x - pinchPrevMid.x;
          const dy = ps.mid.y - pinchPrevMid.y;
          const newK = Math.max(1, Math.min(MAX_STATIC_ZOOM, k * factor));
          const ratio = newK / k;
          const newTx = ps.mid.x - (ps.mid.x - tx) * ratio + dx;
          const newTy = ps.mid.y - (ps.mid.y - ty) * ratio + dy;
          applyTransform(newK, newTx, newTy);
          pinchPrevDist = ps.dist;
          pinchPrevMid = ps.mid;
        }
        return;
      }

      if (singleDown && singleDown.id === e.pointerId && k > 1) {
        const moveDist = Math.hypot(e.clientX - singleDown.clientX, e.clientY - singleDown.clientY);
        if (!isPanning && moveDist >= 4) {
          isPanning = true;
          stage.classList.add("is-panning");
        }
        if (isPanning) {
          e.preventDefault();
          const svgPt = clientToSvg(e.clientX, e.clientY);
          applyTransform(k, singleDown.startTx + (svgPt.x - singleDown.svgX), singleDown.startTy + (svgPt.y - singleDown.svgY));
        }
      }
    });

    function finishPointer(e, isCancel) {
      if (!activePointers.has(e.pointerId)) return;
      activePointers.delete(e.pointerId);
      if (typeof stage.releasePointerCapture === "function") {
        try { stage.releasePointerCapture(e.pointerId); } catch {}
      }

      if (activePointers.size < 2) {
        pinchPrevDist = 0;
        pinchPrevMid = null;
      }

      if (!isCancel && singleDown && singleDown.id === e.pointerId) {
        const moveDist = Math.hypot(e.clientX - singleDown.clientX, e.clientY - singleDown.clientY);
        const wasPanning = isPanning;
        const wasPinch = didPinch;
        singleDown = null;
        isPanning = false;
        stage.classList.remove("is-panning");

        if (!wasPanning && !wasPinch && moveDist < 6 && (e.detail || 1) <= 1 && typeof getTargetHref === "function") {
          const svgPt = clientToSvg(e.clientX, e.clientY);
          const href = getTargetHref(svgPt);
          if (href && typeof window !== "undefined" && window.location) {
            cancelPendingNav();
            clickNavTimer = setTimeout(() => {
              clickNavTimer = null;
              window.location.href = href;
            }, 240);
          }
        }
      } else if (activePointers.size === 0) {
        singleDown = null;
        isPanning = false;
        didPinch = false;
        stage.classList.remove("is-panning");
      }
    }

    stage.addEventListener("pointerup", (e) => finishPointer(e, false));
    stage.addEventListener("pointercancel", (e) => finishPointer(e, true));

    return {
      getState: () => ({ k, tx, ty }),
      reset: () => applyTransform(1, 0, 0),
      zoomAt,
      cancelPendingNav,
    };
  }

  function renderVsCard(el, geojson, areaMap, dataMap, subdivArg) {
    const layerIdA = (el.getAttribute("data-layer") || "overall_index").trim();
    const layerIdB = (el.getAttribute("data-vs-layer") || layerIdA).trim();
    const divKeyA = (el.getAttribute("data-division") || "").trim().toLowerCase() || null;
    const divKeyB = (el.getAttribute("data-vs-division") || divKeyA || "").trim().toLowerCase() || null;
    const catId = (el.getAttribute("data-cat") || "").trim() || null;
    const rawSplit = parseFloat(el.getAttribute("data-split"));
    const initSplit = Number.isFinite(rawSplit) ? Math.max(0.12, Math.min(0.88, rawSplit)) : 0.5;

    const wantSub = (el.getAttribute("data-subdivision") || "").toLowerCase() === "true";
    const wantSubA = (el.getAttribute("data-subdivision-a") || "").toLowerCase() === "true" || wantSub;
    const wantSubB = (el.getAttribute("data-subdivision-b") || "").toLowerCase() === "true" || wantSub;

    const isTwoDiv = Boolean(divKeyA && divKeyB && divKeyA !== divKeyB);
    const isSameMetric = layerIdA === layerIdB;
    const enablePanZoom = !divKeyA && !divKeyB;

    const specA = LAYER_SPECS[layerIdA] || LAYER_SPECS.overall_index;
    const specB = isSameMetric ? specA : (LAYER_SPECS[layerIdB] || LAYER_SPECS.overall_index);

    const features = geojson.features || [];
    const keys = features.map((f) => f.properties?.key).filter(Boolean);

    const resA = computeValuesAndDomain(specA, features, keys, dataMap, areaMap);
    const resB = isSameMetric ? resA : computeValuesAndDomain(specB, features, keys, dataMap, areaMap);

    const featA = divKeyA ? features.find((f) => f.properties?.key === divKeyA) : null;
    const featB = divKeyB ? features.find((f) => f.properties?.key === divKeyB) : null;
    const isSingleZoomed = Boolean(!isTwoDiv && featA);

    const isZoomedVs = isTwoDiv || isSingleZoomed;
    const W = isZoomedVs ? 720 : 640;
    const H = isZoomedVs ? 400 : 430;
    const pad = isSingleZoomed ? 24 : (isTwoDiv ? 18 : 12);
    const skew = H * 0.24; // ~64 deg forward slash /

    const uid = ++clipIdCounter;
    const clipIdA = `sm-vs-a-${uid}`;
    const clipIdB = `sm-vs-b-${uid}`;

    let extraDefs = "";
    let sideAMarkup = "";
    let sideBMarkup = "";
    let subSummaryA = "";
    let subSummaryB = "";

    if (isTwoDiv) {
      const subA = resolveSubdivData(subdivArg, divKeyA);
      const subB = resolveSubdivData(subdivArg, divKeyB);
      const builtA = buildZoomedSideMarkup({
        side: "a",
        uid,
        divKey: divKeyA,
        targetFeat: featA,
        features,
        layerId: layerIdA,
        spec: specA,
        res: resA,
        subdivData: subA,
        wantSub: wantSubA,
        box: { x0: 34, x1: 400, y0: 76, y1: 368 },
        W,
        H,
      });
      const builtB = buildZoomedSideMarkup({
        side: "b",
        uid,
        divKey: divKeyB,
        targetFeat: featB,
        features,
        layerId: layerIdB,
        spec: specB,
        res: resB,
        subdivData: subB,
        wantSub: wantSubB,
        box: { x0: 320, x1: 686, y0: 32, y1: 324 },
        W,
        H,
      });
      extraDefs = `${builtA.defs}${builtB.defs}`;
      sideAMarkup = builtA.groupMarkup;
      sideBMarkup = builtB.groupMarkup;
      subSummaryA = builtA.subSummary;
      subSummaryB = builtB.subSummary;
    } else {
      let bbox;
      if (featA) {
        const tb = computeBbox([featA], true);
        const dx = Math.max(tb.maxX - tb.minX, 0.04);
        const dy = Math.max(tb.maxY - tb.minY, 0.04);
        bbox = {
          minX: tb.minX - dx * 0.32,
          maxX: tb.maxX + dx * 0.32,
          minY: tb.minY - dy * 0.32,
          maxY: tb.maxY + dy * 0.32,
        };
      } else {
        bbox = computeBbox(features, true);
      }

      const spanX = Math.max(bbox.maxX - bbox.minX, 1e-4);
      const spanY = Math.max(bbox.maxY - bbox.minY, 1e-4);
      const scale = Math.min((W - pad * 2) / spanX, (H - pad * 2) / spanY);
      const drawW = spanX * scale;
      const drawH = spanY * scale;
      const offX = (W - drawW) / 2;
      const offY = (H - drawH) / 2;

      const proj = (lon, lat) => [
        offX + (mercX(lon) - bbox.minX) * scale,
        offY + (bbox.maxY - mercY(lat)) * scale,
      ];

      const pathsA = [];
      const pathsB = [];
      let targetPathA = "";
      let targetPathB = "";

      for (const feat of features) {
        const k = feat.properties?.key;
        if (!k) continue;
        const polys = getFeaturePolygons(feat, true);
        if (!polys.length) continue;

        if (featA) {
          const fb = computeBbox([feat], true);
          if (fb.maxX < bbox.minX || fb.minX > bbox.maxX || fb.maxY < bbox.minY || fb.minY > bbox.maxY) {
            continue;
          }
          const dStr = ringsToPath(polys, proj);
          if (!dStr) continue;
          if (k === divKeyA) {
            const fillA = colorForScaleValue(resA.valuesByKey[k], specA.scale, resA.domain, specA.logScale);
            const fillB = colorForScaleValue(resB.valuesByKey[k], specB.scale, resB.domain, specB.logScale);
            targetPathA = `<path d="${dStr}" fill="${fillA}" fill-rule="evenodd" fill-opacity="0.9" stroke="#181a1b" stroke-width="2" stroke-linejoin="round" />`;
            targetPathB = `<path d="${dStr}" fill="${fillB}" fill-rule="evenodd" fill-opacity="0.9" stroke="#181a1b" stroke-width="2" stroke-linejoin="round" />`;
          } else {
            const bg = `<path d="${dStr}" fill="#ece9e0" fill-rule="evenodd" stroke="#d1cdc2" stroke-width="0.9" stroke-linejoin="round" />`;
            pathsA.push(bg);
            pathsB.push(bg);
          }
        } else {
          const dStr = ringsToPath(polys, proj);
          if (!dStr) continue;
          const fillA = colorForScaleValue(resA.valuesByKey[k], specA.scale, resA.domain, specA.logScale);
          const fillB = colorForScaleValue(resB.valuesByKey[k], specB.scale, resB.domain, specB.logScale);
          pathsA.push(`<path d="${dStr}" fill="${fillA}" fill-rule="evenodd" stroke="#ffffff" stroke-opacity="0.33" stroke-width="0.5" stroke-linejoin="round" vector-effect="non-scaling-stroke" />`);
          pathsB.push(`<path d="${dStr}" fill="${fillB}" fill-rule="evenodd" stroke="#ffffff" stroke-opacity="0.33" stroke-width="0.5" stroke-linejoin="round" vector-effect="non-scaling-stroke" />`);
        }
      }
      const stateBorderPath = !featA ? buildStateBorderSvgPath(geojson, proj) : "";
      sideAMarkup = `${pathsA.join("")}${targetPathA}${stateBorderPath}`;
      sideBMarkup = `${pathsB.join("")}${targetPathB}${stateBorderPath}`;
    }

    function computeSlash(t) {
      const clamped = Math.max(0.12, Math.min(0.88, t));
      const cx = clamped * W;
      const xTop = cx + skew;
      const xBot = cx - skew;
      return {
        t: clamped,
        cx,
        xTop,
        xBot,
        polyA: `-300,0 ${xTop.toFixed(1)},0 ${xBot.toFixed(1)},${H} -300,${H}`,
        polyB: `${xTop.toFixed(1)},0 ${W + 300},0 ${W + 300},${H} ${xBot.toFixed(1)},${H}`,
      };
    }

    const slash = computeSlash(initSplit);

    const defaultTitleA = featA
      ? `${featA.properties?.division || divKeyA} (${divStateCode(featA)})`
      : specA.name;
    const defaultTitleB = featB
      ? `${featB.properties?.division || divKeyB} (${divStateCode(featB)})`
      : specB.name;
    const titleA = (el.getAttribute("data-title-a") || defaultTitleA).trim();
    const titleB = (el.getAttribute("data-title-b") || defaultTitleB).trim();
    const defaultTitle = isTwoDiv && isSameMetric
      ? `${titleA} vs. ${titleB}: ${specA.name}`
      : `${titleA} vs. ${titleB}`;
    const title = (el.getAttribute("data-title") || defaultTitle).trim();
    const caption = (
      el.getAttribute("data-caption") ||
      "Drag the / handle to compare · click either side to open interactive map"
    ).trim();

    const hrefA = buildMapHref({ layer: layerIdA, division: divKeyA, cat: catId });
    const hrefB = buildMapHref({ layer: layerIdB, division: divKeyB, cat: catId });

    const fmtTickA = specA.tick || ((v) => fmtNum(v, 1));
    const fmtTickB = specB.tick || ((v) => fmtNum(v, 1));
    const minLabelA = resA.domain.count ? fmtTickA(resA.domain.min) : "Low";
    const maxLabelA = resA.domain.count ? fmtTickA(resA.domain.max) : "High";
    const minLabelB = resB.domain.count ? fmtTickB(resB.domain.min) : "Low";
    const maxLabelB = resB.domain.count ? fmtTickB(resB.domain.max) : "High";
    const initPct = Math.round(slash.t * 100);

    const rawValA = divKeyA ? resA.valuesByKey[divKeyA] : null;
    const rawValB = divKeyB ? resB.valuesByKey[divKeyB] : null;
    const valTextA = rawValA !== null && rawValA !== undefined ? specA.fmt(rawValA) : "N/A";
    const valTextB = rawValB !== null && rawValB !== undefined ? specB.fmt(rawValB) : "N/A";

    const badgeABody = isSameMetric && isTwoDiv
      ? `
          <div class="static-map-vs-badge-title">${escapeHtml(formatTitleUnits(titleA))}</div>
          <div class="static-map-vs-badge-val">${escapeHtml(formatTitleUnits(valTextA))}</div>
          ${subSummaryA ? `<div class="static-map-vs-badge-sub">${escapeHtml(formatTitleUnits(subSummaryA))}</div>` : ""}
        `
      : `
          <div class="static-map-vs-badge-title">${escapeHtml(formatTitleUnits(titleA))}</div>
          ${isTwoDiv ? `<div class="static-map-vs-badge-val">${escapeHtml(formatTitleUnits(valTextA))}</div>` : ""}
          ${subSummaryA ? `<div class="static-map-vs-badge-sub">${escapeHtml(formatTitleUnits(subSummaryA))}</div>` : ""}
          <div class="static-map-vs-bar scale-${escapeHtml(specA.scale)}"></div>
          <div class="static-map-vs-ticks"><span>${escapeHtml(minLabelA)}</span><span>${escapeHtml(maxLabelA)}</span></div>
        `;

    const badgeBBody = isSameMetric && isTwoDiv
      ? `
          <div class="static-map-vs-badge-title">${escapeHtml(formatTitleUnits(titleB))}</div>
          <div class="static-map-vs-badge-val">${escapeHtml(formatTitleUnits(valTextB))}</div>
          ${subSummaryB ? `<div class="static-map-vs-badge-sub">${escapeHtml(formatTitleUnits(subSummaryB))}</div>` : ""}
        `
      : `
          <div class="static-map-vs-badge-title">${escapeHtml(formatTitleUnits(titleB))}</div>
          ${isTwoDiv ? `<div class="static-map-vs-badge-val">${escapeHtml(formatTitleUnits(valTextB))}</div>` : ""}
          ${subSummaryB ? `<div class="static-map-vs-badge-sub">${escapeHtml(formatTitleUnits(subSummaryB))}</div>` : ""}
          <div class="static-map-vs-bar scale-${escapeHtml(specB.scale)}"></div>
          <div class="static-map-vs-ticks"><span>${escapeHtml(minLabelB)}</span><span>${escapeHtml(maxLabelB)}</span></div>
        `;

    const sharedLegendHtml = isSameMetric && isTwoDiv
      ? `<div class="static-map-vs-shared-legend">${buildLegendHtml(specA, resA.domain, null)}</div>`
      : "";

    const linkVerb = isTwoDiv ? "Inspect" : "Explore";
    const headerBadge = isSingleZoomed
      ? escapeHtml(`${featA.properties?.division || divKeyA}, ${divStateCode(featA)}`)
      : "Drag / to compare";

    const sideAContent = enablePanZoom
      ? `<g class="static-map-panzoom" data-side="a">${sideAMarkup}</g>`
      : sideAMarkup;
    const sideBContent = enablePanZoom
      ? `<g class="static-map-panzoom" data-side="b">${sideBMarkup}</g>`
      : sideBMarkup;
    const zoomControlsMarkup = enablePanZoom ? buildZoomControlsHtml() : "";

    el.innerHTML = `
      <div class="static-map-vs-shell">
        <div class="static-map-header">
          <h4 class="static-map-title">${escapeHtml(formatTitleUnits(title))}</h4>
          <span class="static-map-badge">${headerBadge}</span>
        </div>
        <div class="static-map-stage static-map-stage-vs${enablePanZoom ? " static-map-stage-zoomable" : ""}">
          <svg class="static-map-svg static-map-svg-vs" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" style="aspect-ratio: ${W} / ${H};" role="img" aria-label="${escapeHtml(title)}" preserveAspectRatio="xMidYMid meet">
            <defs>
              <clipPath id="${clipIdA}" clipPathUnits="userSpaceOnUse">
                <polygon class="sm-vs-poly-a" points="${slash.polyA}" />
              </clipPath>
              <clipPath id="${clipIdB}" clipPathUnits="userSpaceOnUse">
                <polygon class="sm-vs-poly-b" points="${slash.polyB}" />
              </clipPath>
              ${extraDefs}
            </defs>
            <rect x="0" y="0" width="${W}" height="${H}" fill="#f5f3ec" />
            <g clip-path="url(#${clipIdA})">${sideAContent}</g>
            <g clip-path="url(#${clipIdB})">${sideBContent}</g>
            <line class="sm-slash-halo" x1="${slash.xTop.toFixed(1)}" y1="0" x2="${slash.xBot.toFixed(1)}" y2="${H}" stroke="rgba(255,255,255,0.92)" stroke-width="4.5" stroke-linecap="round" />
            <line class="sm-slash-ink" x1="${slash.xTop.toFixed(1)}" y1="0" x2="${slash.xBot.toFixed(1)}" y2="${H}" stroke="#181a1b" stroke-width="1.8" stroke-linecap="round" />
            <line class="sm-slash-hit" x1="${slash.xTop.toFixed(1)}" y1="0" x2="${slash.xBot.toFixed(1)}" y2="${H}" stroke="transparent" stroke-width="28" />
          </svg>
          <div class="static-map-vs-badge static-map-vs-badge-a">${badgeABody}</div>
          <div class="static-map-vs-badge static-map-vs-badge-b">${badgeBBody}</div>
          ${zoomControlsMarkup}
          <button class="static-map-slash-handle" type="button" role="slider" aria-label="Drag diagonal comparison divider" aria-valuemin="12" aria-valuemax="88" aria-valuenow="${initPct}" style="left: ${(slash.t * 100).toFixed(2)}%; top: 50%;">
            <span class="static-map-slash-icon" aria-hidden="true">&#9664;&#8201;/&#8201;&#9654;</span>
          </button>
        </div>
        <div class="static-map-footer static-map-footer-vs">
          ${sharedLegendHtml}
          <div class="static-map-vs-links">
            <a class="static-map-vs-link static-map-vs-link-a" href="${escapeHtml(hrefA)}">${linkVerb} ${escapeHtml(formatTitleUnits(titleA))} on map &rarr;</a>
            <a class="static-map-vs-link static-map-vs-link-b" href="${escapeHtml(hrefB)}">${linkVerb} ${escapeHtml(formatTitleUnits(titleB))} on map &rarr;</a>
          </div>
          <span class="static-map-vs-hint">${escapeHtml(caption)}</span>
        </div>
      </div>
    `;

    // Wire interactive drag + keyboard + click-side-to-open if live DOM is available
    if (typeof el.querySelector !== "function") return;
    const stage = el.querySelector(".static-map-stage-vs");
    const svg = el.querySelector(".static-map-svg-vs");
    const polyAEl = el.querySelector(".sm-vs-poly-a");
    const polyBEl = el.querySelector(".sm-vs-poly-b");
    const haloEl = el.querySelector(".sm-slash-halo");
    const inkEl = el.querySelector(".sm-slash-ink");
    const hitEl = el.querySelector(".sm-slash-hit");
    const handle = el.querySelector(".static-map-slash-handle");
    if (!stage || !svg || !polyAEl || !polyBEl || !handle) return;

    let currentSlash = slash;
    let dragging = false;
    let panZoomCtrl = null;

    function applySplit(nextT) {
      currentSlash = computeSlash(nextT);
      const x1 = currentSlash.xTop.toFixed(1);
      const x2 = currentSlash.xBot.toFixed(1);
      polyAEl.setAttribute("points", currentSlash.polyA);
      polyBEl.setAttribute("points", currentSlash.polyB);
      if (haloEl) { haloEl.setAttribute("x1", x1); haloEl.setAttribute("x2", x2); }
      if (inkEl) { inkEl.setAttribute("x1", x1); inkEl.setAttribute("x2", x2); }
      if (hitEl) { hitEl.setAttribute("x1", x1); hitEl.setAttribute("x2", x2); }
      handle.style.left = `${(currentSlash.t * 100).toFixed(2)}%`;
      handle.setAttribute("aria-valuenow", String(Math.round(currentSlash.t * 100)));
    }

    function clientToSvg(clientX, clientY) {
      const rect = svg.getBoundingClientRect();
      if (!rect || rect.width <= 0 || rect.height <= 0) return { x: W / 2, y: H / 2 };
      return {
        x: ((clientX - rect.left) / rect.width) * W,
        y: ((clientY - rect.top) / rect.height) * H,
      };
    }

    function startDrag(e, compensateY) {
      e.preventDefault();
      e.stopPropagation();
      if (panZoomCtrl) panZoomCtrl.cancelPendingNav();
      dragging = true;
      stage.classList.add("is-dragging");
      const targetEl = e.currentTarget;
      if (targetEl && typeof targetEl.setPointerCapture === "function") {
        try { targetEl.setPointerCapture(e.pointerId); } catch {}
      }
      const move = (ev) => {
        if (!dragging) return;
        const pt = clientToSvg(ev.clientX, ev.clientY);
        const effX = compensateY ? pt.x - skew * (1 - (2 * pt.y) / H) : pt.x;
        applySplit(effX / W);
      };
      const end = (ev) => {
        dragging = false;
        stage.classList.remove("is-dragging");
        if (targetEl && typeof targetEl.releasePointerCapture === "function") {
          try { targetEl.releasePointerCapture(ev.pointerId); } catch {}
        }
        window.removeEventListener("pointermove", move);
        window.removeEventListener("pointerup", end);
        window.removeEventListener("pointercancel", end);
      };
      window.addEventListener("pointermove", move);
      window.addEventListener("pointerup", end);
      window.addEventListener("pointercancel", end);
    }

    handle.addEventListener("pointerdown", (e) => startDrag(e, false));
    if (hitEl) {
      hitEl.addEventListener("pointerdown", (e) => startDrag(e, true));
    }

    handle.addEventListener("keydown", (e) => {
      if (e.key === "ArrowLeft" || e.key === "ArrowDown") {
        e.preventDefault();
        applySplit(currentSlash.t - 0.04);
      } else if (e.key === "ArrowRight" || e.key === "ArrowUp") {
        e.preventDefault();
        applySplit(currentSlash.t + 0.04);
      } else if (e.key === "Home") {
        e.preventDefault();
        applySplit(0.12);
      } else if (e.key === "End") {
        e.preventDefault();
        applySplit(0.88);
      }
    });

    if (enablePanZoom) {
      panZoomCtrl = attachPanZoomController({
        stage,
        svg,
        W,
        H,
        getTargetHref: (pt) => {
          const xAtY = currentSlash.cx + skew * (1 - (2 * pt.y) / H);
          return pt.x < xAtY ? hrefA : hrefB;
        },
        isIgnoredTarget: (target) =>
          dragging ||
          target === handle ||
          (handle.contains && handle.contains(target)) ||
          target === hitEl,
      });
    } else {
      let stageDown = null;
      stage.addEventListener("pointerdown", (e) => {
        if (dragging || e.target === handle || (handle.contains && handle.contains(e.target)) || e.target === hitEl) {
          stageDown = null;
          return;
        }
        stageDown = { x: e.clientX, y: e.clientY };
      });
      stage.addEventListener("pointerup", (e) => {
        if (!stageDown || dragging) {
          stageDown = null;
          return;
        }
        const dist = Math.hypot(e.clientX - stageDown.x, e.clientY - stageDown.y);
        stageDown = null;
        if (dist >= 6) return;
        const pt = clientToSvg(e.clientX, e.clientY);
        const xAtY = currentSlash.cx + skew * (1 - (2 * pt.y) / H);
        const targetHref = pt.x < xAtY ? hrefA : hrefB;
        if (typeof window !== "undefined" && window.location) {
          window.location.href = targetHref;
        }
      });
    }
  }

  function renderCard(el, geojson, areaMap, dataMap, subdivArg) {
    const vsLayerId = (el.getAttribute("data-vs-layer") || "").trim();
    const vsDivKey = (el.getAttribute("data-vs-division") || "").trim().toLowerCase();
    if (vsLayerId || vsDivKey) {
      renderVsCard(el, geojson, areaMap, dataMap, subdivArg);
      return;
    }

    const layerId = (el.getAttribute("data-layer") || "overall_index").trim();
    const billId = (el.getAttribute("data-bill") || "").trim() || null;
    const divKey = (el.getAttribute("data-division") || "").trim().toLowerCase() || null;
    const subdivData = resolveSubdivData(subdivArg, divKey);
    const catId = (el.getAttribute("data-cat") || "").trim() || null;
    const spec = LAYER_SPECS[layerId] || LAYER_SPECS.overall_index;

    const features = geojson.features || [];
    const keys = features.map((f) => f.properties?.key).filter(Boolean);

    // Resolve per-bill categorical mode if data-bill is provided
    let billObj = null;
    if (billId && dataMap.bills_spotlight?.spotlight_bills) {
      billObj = dataMap.bills_spotlight.spotlight_bills.find((b) => b.id === billId) || null;
    }

    let valuesByKey = {};
    let domain = { min: 0, mid: 50, max: 100, median: null, count: 0 };
    if (!billObj) {
      if (typeof spec.computeAll === "function") {
        valuesByKey = spec.computeAll(keys, dataMap, areaMap);
      } else {
        for (const feat of features) {
          const k = feat.properties?.key;
          if (!k) continue;
          const v = spec.getValue(k, feat, dataMap, areaMap);
          valuesByKey[k] = v !== null && v !== undefined && Number.isFinite(Number(v)) ? Number(v) : null;
        }
      }
      domain = computeDomain(valuesByKey, spec);
    }

    function lookupSpotlightVote(rec, id) {
      if (!rec || !id) return null;
      if (rec.votes && rec.votes[id]) return rec.votes[id];
      if (Array.isArray(rec.bills)) {
        const hit = rec.bills.find((b) => b && b.id === id);
        if (hit && hit.vote) return hit.vote;
      }
      return null;
    }

    function fillForDivision(k) {
      if (billObj) {
        const rec = dataMap.bills_spotlight?.by_division_key?.[k];
        if (rec?.is_speaker) return SPOTLIGHT_VOTE_META.speaker.color;
        const vote = lookupSpotlightVote(rec, billObj.id);
        return SPOTLIGHT_VOTE_META[vote]?.color || "#cbd5e1";
      }
      return colorForScaleValue(valuesByKey[k], spec.scale, domain, spec.logScale);
    }

    // Projection framing: Whole Australia OR Zoomed Division
    const isZoomed = Boolean(divKey);
    const targetFeat = isZoomed ? features.find((f) => f.properties?.key === divKey) : null;
    const W = 640;
    const H = isZoomed ? 360 : 430;
    const pad = isZoomed ? 24 : 12;

    let bbox;
    let targetBbox = null;
    if (targetFeat) {
      targetBbox = computeBbox([targetFeat], true);
      const dx = Math.max(targetBbox.maxX - targetBbox.minX, 0.04);
      const dy = Math.max(targetBbox.maxY - targetBbox.minY, 0.04);
      bbox = {
        minX: targetBbox.minX - dx * 0.32,
        maxX: targetBbox.maxX + dx * 0.32,
        minY: targetBbox.minY - dy * 0.32,
        maxY: targetBbox.maxY + dy * 0.32,
      };
    } else {
      bbox = computeBbox(features, true);
    }

    const spanX = Math.max(bbox.maxX - bbox.minX, 1e-4);
    const spanY = Math.max(bbox.maxY - bbox.minY, 1e-4);
    const scale = Math.min((W - pad * 2) / spanX, (H - pad * 2) / spanY);
    const drawW = spanX * scale;
    const drawH = spanY * scale;
    const offX = (W - drawW) / 2;
    const offY = (H - drawH) / 2;

    const proj = (lon, lat) => [
      offX + (mercX(lon) - bbox.minX) * scale,
      offY + (bbox.maxY - mercY(lat)) * scale,
    ];

    // Build SVG paths
    const bgPaths = [];
    let targetDStr = "";
    let targetPathMarkup = "";
    for (const feat of features) {
      const k = feat.properties?.key;
      if (!k) continue;
      const polys = getFeaturePolygons(feat, true);
      if (!polys.length) continue;

      if (targetFeat) {
        // Quick bbox overlap check to skip distant divisions in zoomed view
        const fb = computeBbox([feat], true);
        if (fb.maxX < bbox.minX || fb.minX > bbox.maxX || fb.maxY < bbox.minY || fb.minY > bbox.maxY) {
          continue;
        }
        const dStr = ringsToPath(polys, proj);
        if (!dStr) continue;
        if (k === divKey) {
          targetDStr = dStr;
          const fill = fillForDivision(k);
          targetPathMarkup = `<path d="${dStr}" fill="${fill}" fill-rule="evenodd" fill-opacity="0.88" stroke="#181a1b" stroke-width="2" stroke-linejoin="round" />`;
        } else {
          bgPaths.push(`<path d="${dStr}" fill="#ece9e0" fill-rule="evenodd" stroke="#d1cdc2" stroke-width="0.9" stroke-linejoin="round" />`);
        }
      } else {
        const dStr = ringsToPath(polys, proj);
        if (!dStr) continue;
        const fill = fillForDivision(k);
        bgPaths.push(`<path d="${dStr}" fill="${fill}" fill-rule="evenodd" stroke="#ffffff" stroke-opacity="0.33" stroke-width="0.5" stroke-linejoin="round" vector-effect="non-scaling-stroke" />`);
      }
    }
    const stateBorderPath = !targetFeat ? buildStateBorderSvgPath(geojson, proj) : "";

    // Optional clipped IDW heat-map gradient + sub-division anchor dots inside zoomed division
    let defsMarkup = "";
    let subDotsMarkup = "";
    let subSummaryText = "";
    if (targetFeat && subdivData && !billObj && targetDStr && !PROXY_HEATMAP_LAYERS.has(layerId)) {
      const lookupKey = resolveSubdivLayerKey(layerId);
      const grainInfo = subdivData.metric_grain_map?.[layerId] || subdivData.metric_grain_map?.[lookupKey];
      if (grainInfo) {
        const arrKey = grainInfo.grain === "school" ? "schools" : grainInfo.grain;
        const arr = subdivData[arrKey] || [];
        const pts = [];
        for (const item of arr) {
          const val = item?.m?.[grainInfo.field];
          if (val === null || val === undefined || !Number.isFinite(Number(val))) continue;
          if (item.lat == null || item.lon == null) continue;
          pts.push({ lat: Number(item.lat), lon: Number(item.lon), val: Number(val), name: item.name || "" });
        }
        if (pts.length && domain && Number.isFinite(domain.min)) {
          const heatDomain = domain;
          const safeSlug = String(divKey || "div").replace(/[^a-z0-9_-]/gi, "");
          const clipId = `sm-clip-${safeSlug}-${++clipIdCounter}`;
          defsMarkup = `<defs><clipPath id="${clipId}" clipPathUnits="userSpaceOnUse"><path d="${targetDStr}" clip-rule="evenodd" /></clipPath></defs>`;

          let hasIdwGradient = false;
          let idwImgMarkup = "";
          if (pts.length >= 2 && targetBbox) {
            const svgMinX = offX + (targetBbox.minX - bbox.minX) * scale;
            const svgMaxX = offX + (targetBbox.maxX - bbox.minX) * scale;
            const svgMinY = offY + (bbox.maxY - targetBbox.maxY) * scale;
            const svgMaxY = offY + (bbox.maxY - targetBbox.minY) * scale;
            const imgX = Math.max(0, svgMinX - 2);
            const imgY = Math.max(0, svgMinY - 2);
            const imgW = Math.min(W - imgX, (svgMaxX - svgMinX) + 4);
            const imgH = Math.min(H - imgY, (svgMaxY - svgMinY) + 4);
            const idwUrl = renderIdwDataUrl(pts, proj, imgX, imgY, imgW, imgH, spec.scale, heatDomain, spec.logScale);
            if (idwUrl) {
              idwImgMarkup = `<image href="${idwUrl}" x="${imgX.toFixed(1)}" y="${imgY.toFixed(1)}" width="${imgW.toFixed(1)}" height="${imgH.toFixed(1)}" preserveAspectRatio="none" />`;
              hasIdwGradient = true;
            }
          }

          const dotR = hasIdwGradient ? 2.6 : (pts.length > 60 ? 3.2 : pts.length > 25 ? 4.2 : 5.2);
          const dotStrokeW = hasIdwGradient ? 1.0 : 1.15;
          const circles = pts.map((pt) => {
            const [cx, cy] = proj(pt.lon, pt.lat);
            const c = colorForScaleValue(pt.val, spec.scale, heatDomain, spec.logScale);
            return `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${dotR}" fill="${c}" stroke="#ffffff" stroke-width="${dotStrokeW}" />`;
          });
          const clippedDots = `<g class="static-map-subdots">${circles.join("")}</g>`;
          const baseFill = hasIdwGradient
            ? ""
            : `<path d="${targetDStr}" fill="${fillForDivision(divKey)}" fill-rule="evenodd" fill-opacity="0.88" />`;

          targetPathMarkup =
            `<g clip-path="url(#${clipId})">${baseFill}${idwImgMarkup}${clippedDots}</g>` +
            `<path d="${targetDStr}" fill="none" stroke="#181a1b" stroke-width="2" stroke-linejoin="round" />`;
          subDotsMarkup = "";

          const sp = subdivData.spreads?.[layerId] || subdivData.spreads?.[resolveSubdivLayerKey(layerId)];
          if (sp && sp.min && sp.max) {
            subSummaryText = `${pts.length} local points: ${spec.fmt(sp.min.val)} to ${spec.fmt(sp.max.val)}`;
          } else {
            subSummaryText = `${pts.length} local sub-division points shown`;
          }
        }
      }
    }

    // Callout overlay for zoomed division
    let calloutHtml = "";
    if (targetFeat) {
      const dName = targetFeat.properties?.division || divKey;
      const dState = divStateCode(targetFeat);
      let valText = "";
      if (billObj) {
        const rec = dataMap.bills_spotlight?.by_division_key?.[divKey];
        if (rec?.is_speaker) valText = "Speaker of the House";
        else {
          const code = lookupSpotlightVote(rec, billObj.id);
          valText = SPOTLIGHT_VOTE_META[code]?.label || "No record";
        }
      } else {
        const rawV = valuesByKey[divKey];
        valText = rawV !== null && rawV !== undefined ? spec.fmt(rawV) : "Not available";
      }
      calloutHtml = `
        <div class="static-map-callout">
          <div class="static-map-callout-name">${escapeHtml(dName)} (${escapeHtml(dState)})</div>
          <div class="static-map-callout-val">${escapeHtml(valText)}</div>
          ${subSummaryText ? `<div class="static-map-callout-sub">${escapeHtml(subSummaryText)}</div>` : ""}
        </div>
      `;
    }

    const title = el.getAttribute("data-title") || (targetFeat ? `${targetFeat.properties?.division}: ${spec.name}` : spec.name);
    const displayTitle = formatTitleUnits(title);
    const caption = el.getAttribute("data-caption") || "Click anywhere to open the full interactive map";
    const badgeText = targetFeat
      ? `${targetFeat.properties?.division}, ${divStateCode(targetFeat)}`
      : billObj
      ? "2026 House roll call"
      : domain.median !== null
      ? `National median: ${spec.fmt(domain.median)}`
      : "150 divisions";
    const href = buildMapHref({ layer: layerId, bill: billId, division: divKey, cat: catId });
    const legendHtml = buildLegendHtml(spec, domain, billObj);
    const enablePanZoom = !divKey;

    if (enablePanZoom) {
      el.innerHTML = `
        <div class="static-map-link static-map-link-interactive">
          <a class="static-map-header static-map-header-link" href="${escapeHtml(href)}" aria-label="${escapeHtml(title)} - open interactive map">
            <h4 class="static-map-title">${escapeHtml(displayTitle)}</h4>
            <span class="static-map-badge">${escapeHtml(badgeText)}</span>
          </a>
          <div class="static-map-stage static-map-stage-zoomable">
            <svg class="static-map-svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" style="aspect-ratio: ${W} / ${H};" role="img" aria-label="${escapeHtml(title)}" preserveAspectRatio="xMidYMid meet">
              ${defsMarkup}
              <rect x="0" y="0" width="${W}" height="${H}" fill="#f5f3ec" />
              <g class="static-map-panzoom">${bgPaths.join("")}${stateBorderPath}</g>
              ${targetPathMarkup}
              ${subDotsMarkup}
            </svg>
            ${buildZoomControlsHtml()}
          </div>
          <a class="static-map-footer static-map-footer-link" href="${escapeHtml(href)}">
            ${legendHtml}
            <div class="static-map-cta-wrap">
              <span class="static-map-cta">Explore full interactive map &rarr;</span>
              <span class="static-map-caption">${escapeHtml(caption)}</span>
            </div>
          </a>
        </div>
      `;

      if (typeof el.querySelector === "function") {
        const stage = el.querySelector(".static-map-stage");
        const svg = el.querySelector(".static-map-svg");
        attachPanZoomController({
          stage,
          svg,
          W,
          H,
          getTargetHref: () => href,
        });
      }
      return;
    }

    el.innerHTML = `
      <a class="static-map-link" href="${escapeHtml(href)}" aria-label="${escapeHtml(title)} - open interactive map">
        <div class="static-map-header">
          <h4 class="static-map-title">${escapeHtml(displayTitle)}</h4>
          <span class="static-map-badge">${escapeHtml(badgeText)}</span>
        </div>
        <div class="static-map-stage">
          <svg class="static-map-svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" style="aspect-ratio: ${W} / ${H};" role="img" aria-label="${escapeHtml(title)}" preserveAspectRatio="xMidYMid meet">
            ${defsMarkup}
            <rect x="0" y="0" width="${W}" height="${H}" fill="#f5f3ec" />
            <g>${bgPaths.join("")}</g>
            ${targetPathMarkup}
            ${subDotsMarkup}
          </svg>
          ${calloutHtml}
        </div>
        <div class="static-map-footer">
          ${legendHtml}
          <div class="static-map-cta-wrap">
            <span class="static-map-cta">Explore full interactive map &rarr;</span>
            <span class="static-map-caption">${escapeHtml(caption)}</span>
          </div>
        </div>
      </a>
    `;
  }

  async function hydrateAllStaticMaps() {
    const cards = Array.from(document.querySelectorAll(".static-map-card"));
    if (!cards.length) return;

    // Determine exact minimal set of endpoints needed by the cards on this page
    const neededKeys = new Set();
    const neededSubdivs = new Set();
    for (const el of cards) {
      const layerId = (el.getAttribute("data-layer") || "overall_index").trim();
      const vsLayerId = (el.getAttribute("data-vs-layer") || "").trim();
      const billId = (el.getAttribute("data-bill") || "").trim();
      const divKey = (el.getAttribute("data-division") || "").trim().toLowerCase();
      const vsDivKey = (el.getAttribute("data-vs-division") || "").trim().toLowerCase();
      const wantSub = (el.getAttribute("data-subdivision") || "").toLowerCase() === "true";
      const wantSubA = (el.getAttribute("data-subdivision-a") || "").toLowerCase() === "true" || wantSub;
      const wantSubB = (el.getAttribute("data-subdivision-b") || "").toLowerCase() === "true" || wantSub;

      if (!el.innerHTML.trim()) {
        el.innerHTML = `<div class="static-map-link"><div class="static-map-loading">Loading map preview...</div></div>`;
      }
      if (billId) {
        neededKeys.add("bills_spotlight");
      } else {
        const spec = LAYER_SPECS[layerId] || LAYER_SPECS.overall_index;
        for (const k of spec.needs || []) neededKeys.add(k);
        if (vsLayerId) {
          const vsSpec = LAYER_SPECS[vsLayerId] || LAYER_SPECS.overall_index;
          for (const k of vsSpec.needs || []) neededKeys.add(k);
        }
      }
      if (divKey && wantSubA && !billId) {
        neededSubdivs.add(divKey);
      }
      if (vsDivKey && wantSubB && !billId) {
        neededSubdivs.add(vsDivKey);
      }
    }

    const geoPromise = fetchJsonOnce("/data/electorates.geojson");
    const dataPromises = {};
    for (const k of neededKeys) {
      if (ENDPOINTS[k]) dataPromises[k] = fetchJsonOnce(ENDPOINTS[k]);
    }
    const subPromises = {};
    for (const dk of neededSubdivs) {
      subPromises[dk] = fetchJsonOnce(`/api/subdivision/${encodeURIComponent(dk)}`);
    }

    const geojson = await geoPromise;
    if (!geojson || !Array.isArray(geojson.features)) {
      for (const el of cards) {
        const href = buildMapHref({
          layer: el.getAttribute("data-layer") || "overall_index",
          bill: el.getAttribute("data-bill") || null,
          division: el.getAttribute("data-division") || null,
          cat: el.getAttribute("data-cat") || null,
        });
        el.innerHTML = `<a class="static-map-link" href="${escapeHtml(href)}"><div class="static-map-loading">Open interactive map &rarr;</div></a>`;
      }
      return;
    }

    const areaMap = computeGeoAreasKm2(geojson);
    const dataMap = {};
    for (const [k, p] of Object.entries(dataPromises)) {
      dataMap[k] = await p;
    }
    const subdivMap = {};
    for (const [dk, p] of Object.entries(subPromises)) {
      subdivMap[dk] = await p;
    }

    for (const el of cards) {
      renderCard(el, geojson, areaMap, dataMap, subdivMap);
    }
  }

  // Expose helper for programmatic testing / re-hydration
  window.OpenAbundanceStaticMap = {
    hydrateAll: hydrateAllStaticMaps,
    renderCard,
    LAYER_SPECS,
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", hydrateAllStaticMaps);
  } else {
    hydrateAllStaticMaps();
  }
})();
