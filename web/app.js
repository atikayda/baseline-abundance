/* openabundance.au — Universal Baseline Abundance & Direct Australian Public Records
 * Pure Vector SVG default (ABS ASGS 2025 GeoJSON) + native un-inverted OpenStreetMap (ODbL).
 * Primary map layers: ABS Building Approvals (BA_SA2), Clean Energy Regulator (CER),
 * ABS Census CED Housing, DCCEEW EPBC & NPI, and Raw 2026 House Roll-Call Votes.
 * Zero proprietary basemaps, zero editorial TVFY scores.
 */

const CITY_VIEWS = {
  au:  { center: [-26.5, 134.5], zoom: 4 },
  bne: { center: [-27.38, 153.02], zoom: 10 },
  syd: { center: [-33.86, 151.05], zoom: 10 },
  mel: { center: [-37.82, 145.02], zoom: 10 },
  per: { center: [-31.95, 115.86], zoom: 10 },
  adl: { center: [-34.93, 138.60], zoom: 10 },
  cbr: { center: [-35.29, 149.13], zoom: 10 },
  hba: { center: [-42.88, 147.32], zoom: 10 },
  drw: { center: [-12.46, 130.84], zoom: 10 },
};

// Capital and major regional cities rendered on the Pure Vector SVG map
const AUSTRALIAN_CITIES = [
  // National & State/Territory Capitals (always visible on Pure Vector SVG)
  { name: "Canberra", lat: -35.2809, lng: 149.1300, capital: true, national: true, minZoom: 0, pos: "left" },
  { name: "Sydney", lat: -33.8688, lng: 151.2093, capital: true, minZoom: 0, pos: "right" },
  { name: "Melbourne", lat: -37.8136, lng: 144.9631, capital: true, minZoom: 0, pos: "bottom" },
  { name: "Brisbane", lat: -27.4698, lng: 153.0251, capital: true, minZoom: 0, pos: "right" },
  { name: "Perth", lat: -31.9505, lng: 115.8605, capital: true, minZoom: 0, pos: "left" },
  { name: "Adelaide", lat: -34.9285, lng: 138.6007, capital: true, minZoom: 0, pos: "left" },
  { name: "Hobart", lat: -42.8821, lng: 147.3272, capital: true, minZoom: 0, pos: "right" },
  { name: "Darwin", lat: -12.4634, lng: 130.8456, capital: true, minZoom: 0, pos: "top" },

  // Spacious regional anchors visible at national zoom (4+)
  { name: "Cairns", lat: -16.9186, lng: 145.7781, minZoom: 4, pos: "right" },
  { name: "Townsville", lat: -19.2590, lng: 146.8169, minZoom: 4, pos: "right" },
  { name: "Rockhampton", lat: -23.3791, lng: 150.5100, minZoom: 4, pos: "right" },
  { name: "Alice Springs", lat: -23.6980, lng: 133.8807, minZoom: 4, pos: "right" },
  { name: "Broome", lat: -17.9614, lng: 122.2359, minZoom: 4, pos: "left" },
  { name: "Kalgoorlie", lat: -30.7490, lng: 121.4660, minZoom: 4, pos: "right" },
  { name: "Geraldton", lat: -28.7774, lng: 114.6150, minZoom: 4, pos: "left" },
  { name: "Launceston", lat: -41.4332, lng: 147.1441, minZoom: 4, pos: "right" },

  // Additional major regional hubs visible when zooming in (5+)
  { name: "Gold Coast", lat: -28.0167, lng: 153.4000, minZoom: 5, pos: "right" },
  { name: "Sunshine Coast", lat: -26.6500, lng: 153.0667, minZoom: 5, pos: "right" },
  { name: "Toowoomba", lat: -27.5598, lng: 151.9507, minZoom: 5, pos: "left" },
  { name: "Mackay", lat: -21.1411, lng: 149.1860, minZoom: 5, pos: "right" },
  { name: "Mount Isa", lat: -20.7256, lng: 139.4927, minZoom: 5, pos: "right" },
  { name: "Newcastle", lat: -32.9283, lng: 151.7817, minZoom: 5, pos: "right" },
  { name: "Wollongong", lat: -34.4278, lng: 150.8931, minZoom: 5, pos: "right" },
  { name: "Wagga Wagga", lat: -35.1082, lng: 147.3598, minZoom: 5, pos: "left" },
  { name: "Albury-Wodonga", lat: -36.0737, lng: 146.9135, minZoom: 5, pos: "top" },
  { name: "Geelong", lat: -38.1499, lng: 144.3617, minZoom: 5, pos: "left" },
  { name: "Ballarat", lat: -37.5622, lng: 143.8503, minZoom: 5, pos: "left" },
  { name: "Bendigo", lat: -36.7570, lng: 144.2794, minZoom: 5, pos: "top" },
  { name: "Mildura", lat: -34.1889, lng: 142.1583, minZoom: 5, pos: "left" },
  { name: "Port Augusta", lat: -32.4936, lng: 137.7743, minZoom: 5, pos: "left" },
  { name: "Bunbury", lat: -33.3271, lng: 115.6414, minZoom: 5, pos: "left" },
];

const STATE_WATERMARKS = [
  { code: "WA", lat: -25.2, lng: 122.2 },
  { code: "NT", lat: -19.4, lng: 133.4 },
  { code: "QLD", lat: -22.2, lng: 144.3 },
  { code: "SA", lat: -29.8, lng: 135.2 },
  { code: "NSW", lat: -32.2, lng: 146.4 },
  { code: "VIC", lat: -36.9, lng: 144.0 },
  { code: "TAS", lat: -42.1, lng: 146.6 },
];

const MORETON_BAY_DIVISIONS = new Set(["longman", "dickson", "petrie", "lilley", "fisher", "ryan"]);

const STATE_FULL_NAMES = {
  NSW: "new south wales",
  VIC: "victoria",
  QLD: "queensland",
  WA: "western australia",
  SA: "south australia",
  TAS: "tasmania",
  ACT: "australian capital territory",
  NT: "northern territory",
};

const TOPIC_LABELS = {
  all: "All Topics",
  housing: "Housing",
  energy_climate: "Energy & Climate",
  health_education: "Health & Education",
  transparency_integrity: "Transparency",
  economy_cost_of_living: "Cost of Living",
  other: "Other",
};

const DEFAULT_INDEX_WEIGHTS = {
  housing: 25,
  energy: 20,
  health: 20,
  floor: 20,
  mobility: 15,
};

const INDEX_PILLARS = [
  { id: "housing", label: "Housing Supply & Affordability", short: "Housing", sources: "ABS Census + BA_SA2" },
  { id: "energy", label: "Clean Energy & Storage", short: "Energy", sources: "CER + ABS" },
  { id: "health", label: "Health & Hospital Access", short: "Health", sources: "AIHW MyHospitals" },
  { id: "floor", label: "Economic & Social Floor", short: "Floor", sources: "ABS SEIFA + DSS" },
  { id: "mobility", label: "Mobility & Environment", short: "Mobility", sources: "ABS G62 + NPI" },
];

const state = {
  dataset: null,
  geojson: null,
  parliamentDirect: null,
  moneyData: null,
  physicalEnergy: null,
  physicalHousing: null,
  directVotes: null,
  buildingApprovals: null,
  nationalDirectDas: null,
  healthEnvIntegrity: null,
  equitySurvival: null,
  mobilityWaits: null,
  parliamentAttention: null,
  indexWeights: { ...DEFAULT_INDEX_WEIGHTS },
  indexPillarsByKey: {},
  weightsExpanded: false,
  activeLayerId: "overall_index",
  activeDomain: { min: 0, mid: 50, max: 100 },
  basemap: "svg",            // "svg" (Pure Vector SVG) | "osm" (OpenStreetMap ODbL)
  selectedKey: null,
  activeTab: "physical",
  hansardLoadedFor: null,
  planningLoadedFor: null,
  map: null,
  osmLayer: null,
  geoLayer: null,
  stateBorderCasingLayer: null,
  stateBorderLineLayer: null,
  selectedOverlayLayer: null,
  hoverOverlayLayer: null,
  cityMarkerItems: [],
  stateWatermarkItems: [],
  layerByKey: {},
  suppressUrlSync: false,
  hansardQuery: null,
  licensesOpen: false,
};

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function fmtNum(val, decimals = 0) {
  const n = Number(val);
  if (!Number.isFinite(n)) return "—";
  return n.toLocaleString("en-AU", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

function fmtAud(val) {
  const n = Number(val);
  if (!Number.isFinite(n)) return "—";
  if (Math.abs(n) >= 1_000_000_000) return `$${(n / 1_000_000_000).toFixed(2)}B`;
  if (Math.abs(n) >= 1_000_000) return `$${(n / 1_000_000).toFixed(2)}M`;
  if (Math.abs(n) >= 10_000) return `$${Math.round(n).toLocaleString("en-AU")}`;
  return `$${n.toLocaleString("en-AU", { maximumFractionDigits: 0 })}`;
}

function fmtAudExact(val) {
  const n = Number(val);
  if (!Number.isFinite(n)) return "—";
  return `$${Math.round(n).toLocaleString("en-AU")}`;
}

function lerpRgb(a, b, t) {
  const r = Math.round(a[0] + (b[0] - a[0]) * t);
  const g = Math.round(a[1] + (b[1] - a[1]) * t);
  const bl = Math.round(a[2] + (b[2] - a[2]) * t);
  return `rgb(${r}, ${g}, ${bl})`;
}

function hasAnyDwellings() {
  const map = state.physicalHousing?.by_division_key;
  if (!map) return false;
  return Object.values(map).some((h) => h && h.census_2021_available !== false && Number(h.total_dwellings) > 0);
}

function getEpbcCount(divRec) {
  if (!divRec) return null;
  const ep = divRec.epbc_referrals;
  if (ep === null || ep === undefined) return null;
  if (typeof ep === "number") return ep;
  if (typeof ep.count === "number") return ep.count;
  if (typeof ep.total === "number") return ep.total;
  if (Array.isArray(ep.referrals)) return ep.referrals.length;
  if (Array.isArray(ep.items)) return ep.items.length;
  return 0;
}

function getNpiCount(divRec) {
  if (!divRec) return null;
  const np = divRec.npi_facilities;
  if (np === null || np === undefined) return null;
  if (typeof np === "number") return np;
  if (typeof np.facility_count === "number") return np.facility_count;
  if (typeof np.count === "number") return np.count;
  if (Array.isArray(np.facilities)) return np.facilities.length;
  return 0;
}

/* ==================== OVERALL "HOW ARE WE DOING?" INDEX ENGINE (0–100) ==================== */
function normalizeMetricMap(rawByKey, invert = false) {
  const vals = Object.values(rawByKey)
    .filter((v) => v !== null && v !== undefined && Number.isFinite(Number(v)))
    .map(Number)
    .sort((a, b) => a - b);
  if (!vals.length) return {};

  const p05 = vals[Math.floor((vals.length - 1) * 0.05)];
  const p95 = vals[Math.floor((vals.length - 1) * 0.95)];
  const lo = p95 > p05 ? p05 : vals[0];
  const hi = p95 > p05 ? p95 : (vals[vals.length - 1] > lo ? vals[vals.length - 1] : lo + 1);
  const span = hi - lo || 1;

  const out = {};
  for (const [k, v] of Object.entries(rawByKey)) {
    if (v === null || v === undefined || !Number.isFinite(Number(v))) continue;
    const t = Math.max(0, Math.min(1, (Number(v) - lo) / span));
    out[k] = (invert ? 1 - t : t) * 100;
  }
  return out;
}

function buildIndexPillars() {
  const keys = Object.keys(state.dataset?.divisions || {});
  if (!keys.length) return;

  const raw = {
    highRent: {},
    highMortgage: {},
    approvalsPer1k: {},
    approvalsRaw: {},
    socialHousing: {},
    solarPerDw: {},
    solarMw: {},
    battPerDw: {},
    battMwh: {},
    ed4hr: {},
    electiveWait: {},
    hospPresence: {},
    seifaIrsad: {},
    dssPerDw: {},
    dssRaw: {},
    commutePct: {},
    npiLog: {},
  };

  for (const k of keys) {
    const h = state.physicalHousing?.by_division_key?.[k];
    const ba = state.buildingApprovals?.by_division_key?.[k];
    const e = state.physicalEnergy?.by_division_key?.[k];
    const hei = state.healthEnvIntegrity?.by_division_key?.[k];
    const dss = state.equitySurvival?.dss_by_division?.by_division_key?.[k];
    const mob = state.mobilityWaits?.by_division_key?.[k];

    const hasDw = h && h.census_2021_available !== false && Number(h.total_dwellings) > 0;
    const dw = hasDw ? Number(h.total_dwellings) : null;

    if (hasDw) {
      if (h.high_rent_pct != null) raw.highRent[k] = Number(h.high_rent_pct);
      if (h.high_mortgage_pct != null) raw.highMortgage[k] = Number(h.high_mortgage_pct);
      if (h.social_housing_pct != null) raw.socialHousing[k] = Number(h.social_housing_pct);
    }
    if (ba?.approvals_per_1000_dwellings != null) raw.approvalsPer1k[k] = Number(ba.approvals_per_1000_dwellings);
    if (ba?.dwellings_approved_12m != null) raw.approvalsRaw[k] = Number(ba.dwellings_approved_12m);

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
      const stressCount = Number(dss.jobseeker || 0) + Number(dss.rent_assistance || 0);
      raw.dssRaw[k] = stressCount;
      if (dw) raw.dssPerDw[k] = stressCount / dw;
    }

    if (mob?.commute?.transit_and_active_pct != null) {
      raw.commutePct[k] = Number(mob.commute.transit_and_active_pct);
    }
    const npiCnt = getNpiCount(hei);
    if (npiCnt !== null) {
      raw.npiLog[k] = Math.log1p(Number(npiCnt));
    }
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
    const valid = arr.filter((x) => x !== undefined && x !== null && Number.isFinite(x));
    return valid.length ? valid.reduce((a, b) => a + b, 0) / valid.length : null;
  };

  const byKey = {};
  for (const k of keys) {
    const housingScore = avg([
      n.highRent[k],
      n.highMortgage[k],
      n.approvalsPer1k[k] !== undefined ? n.approvalsPer1k[k] : n.approvalsRaw[k],
      n.socialHousing[k],
    ]);
    const energyScore = avg([
      n.solarPerDw[k] !== undefined ? n.solarPerDw[k] : n.solarMw[k],
      n.battPerDw[k] !== undefined ? n.battPerDw[k] : n.battMwh[k],
    ]);
    const healthScore = avg([
      n.ed4hr[k],
      n.electiveWait[k],
      n.hospPresence[k],
    ]);
    const floorScore = avg([
      n.seifaIrsad[k],
      n.dssPerDw[k] !== undefined ? n.dssPerDw[k] : n.dssRaw[k],
    ]);
    const mobilityScore = avg([
      n.commutePct[k],
      n.npiLog[k],
    ]);

    byKey[k] = {
      housing: housingScore !== null ? Math.round(housingScore * 10) / 10 : null,
      energy: energyScore !== null ? Math.round(energyScore * 10) / 10 : null,
      health: healthScore !== null ? Math.round(healthScore * 10) / 10 : null,
      floor: floorScore !== null ? Math.round(floorScore * 10) / 10 : null,
      mobility: mobilityScore !== null ? Math.round(mobilityScore * 10) / 10 : null,
    };
  }
  state.indexPillarsByKey = byKey;
}

function computeOverallIndex(key) {
  const p = state.indexPillarsByKey?.[key];
  if (!p) return { score: null, availablePillars: 0, pillars: {} };

  let wSum = 0;
  let totalW = 0;
  let avail = 0;
  const anyWeightPos = INDEX_PILLARS.some((pl) => Number(state.indexWeights[pl.id] || 0) > 0);

  for (const pl of INDEX_PILLARS) {
    const val = p[pl.id];
    if (val === null || val === undefined || !Number.isFinite(val)) continue;
    avail += 1;
    const w = anyWeightPos ? Number(state.indexWeights[pl.id] || 0) : 1;
    if (w > 0) {
      wSum += val * w;
      totalW += w;
    }
  }

  // If user zeroed out all available pillars for this division, average available pillars equally
  if (totalW === 0 && avail > 0) {
    for (const pl of INDEX_PILLARS) {
      const val = p[pl.id];
      if (val !== null && val !== undefined && Number.isFinite(val)) {
        wSum += val;
        totalW += 1;
      }
    }
  }

  return {
    score: totalW > 0 ? Math.round((wSum / totalW) * 10) / 10 : null,
    availablePillars: avail,
    pillars: p,
  };
}

function quadColorForScore(val) {
  if (val === null || val === undefined || !Number.isFinite(Number(val))) return "#cbd5e1";
  const s = Math.max(0, Math.min(100, Number(val)));
  // 4-stop quad scale: 0 = Red (#b91c1c), 33 = Orange (#d97706), 67 = Blue (#0284c7), 100 = Green (#15803d)
  if (s <= 33) {
    return lerpRgb([185, 28, 28], [217, 119, 6], s / 33);
  }
  if (s <= 67) {
    return lerpRgb([217, 119, 6], [2, 132, 199], (s - 33) / 34);
  }
  return lerpRgb([2, 132, 199], [21, 128, 61], (s - 67) / 33);
}

function pillarScoreColor(val) {
  return quadColorForScore(val);
}

/* ==================== 15 DIRECT-FROM-SOURCE NATIONAL MAP LAYERS ==================== */
const MAP_LAYERS = [
  {
    id: "overall_index",
    name: "\"How Are We Doing?\" — Physical Baseline Index (0–100)",
    shortName: "How Are We Doing?",
    scale: "index",
    fixedDomain: { min: 0, mid: 50, max: 100 },
    swatch: "#0f5c52",
    sourceLabel: "ABS, CER, AIHW, DSS & NPI (CC BY 4.0 / 2.5 AU)",
    sourceUrl: "https://data.api.abs.gov.au/",
    description:
      "Composite of objective physical and socioeconomic indicators per electorate (ABS, CER, AIHW, DSS, NPI) — not a rating of individual MPs or parties. Clipped p5–p95 normalization across 5 transparent, user-adjustable pillars.",
    getUnit: () => "score 0–100",
    getValue(key) {
      return computeOverallIndex(key).score;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)} / 100`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}`;
    },
  },
  {
    id: "housing_approvals_rate",
    name: "New Housing Approvals (12m / 1k dwellings)",
    shortName: "New Housing Approvals",
    scale: "abundance",
    swatch: "#0f5c52",
    sourceLabel: "ABS Building Approvals BA_SA2 (CC BY 4.0)",
    sourceUrl: "https://data.api.abs.gov.au/",
    description:
      "Rolling 12-month residential dwellings approved per 1,000 existing dwellings, spatially aggregated from official ABS SA2 Building Approvals across all 150 divisions.",
    getUnit: () => "approvals / 1k dwellings",
    getValue(key) {
      const b = state.buildingApprovals?.by_division_key?.[key];
      if (!b) return null;
      if (b.approvals_per_1000_dwellings !== null && b.approvals_per_1000_dwellings !== undefined) {
        return Number(b.approvals_per_1000_dwellings);
      }
      return null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)} / 1k dw`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)} / 1k`;
    },
  },
  {
    id: "higher_density_share",
    name: "Higher-Density Approvals (% attached)",
    shortName: "Higher-Density Share",
    scale: "abundance",
    swatch: "#0d9488",
    sourceLabel: "ABS Building Approvals BA_SA2 (CC BY 4.0)",
    sourceUrl: "https://data.api.abs.gov.au/",
    description:
      "Share of newly approved dwellings over the last 12 months that are townhouses, semi-detached homes, or apartments rather than standalone detached houses.",
    getUnit: () => "% of new approvals",
    getValue(key) {
      const b = state.buildingApprovals?.by_division_key?.[key];
      if (!b || b.higher_density_share_pct === null || b.higher_density_share_pct === undefined) return null;
      return Number(b.higher_density_share_pct);
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}%`;
    },
  },
  {
    id: "solar_per_dwelling",
    name: "Distributed Solar (kW / dwelling)",
    shortName: "Distributed Solar",
    scale: "abundance",
    swatch: "#0f766e",
    sourceLabel: "Clean Energy Regulator & ABS Census (CC BY 4.0)",
    sourceUrl: "https://cer.gov.au/markets/reports-and-data/small-scale-installation-postcode-data",
    description:
      "Cumulative small-scale rooftop solar PV capacity installed per occupied dwelling, combining Clean Energy Regulator postcode totals with ABS Census dwelling counts.",
    getUnit: () => (hasAnyDwellings() ? "kW / dwelling" : "MW installed"),
    getValue(key) {
      const e = state.physicalEnergy?.by_division_key?.[key];
      if (!e || e.solar_kw_total === null || e.solar_kw_total === undefined) return null;
      if (hasAnyDwellings()) {
        const h = state.physicalHousing?.by_division_key?.[key];
        if (!h || h.census_2021_available === false || !Number(h.total_dwellings)) return null;
        return Number(e.solar_kw_total) / Number(h.total_dwellings);
      }
      return Number(e.solar_kw_total) / 1000;
    },
    formatValue(val) {
      if (val === null || val === undefined) return "—";
      return hasAnyDwellings() ? `${fmtNum(val, 2)} kW/dw` : `${fmtNum(val, 1)} MW`;
    },
    formatTick(val) {
      return hasAnyDwellings() ? `${fmtNum(val, 1)} kW` : `${fmtNum(val, 0)} MW`;
    },
  },
  {
    id: "battery_per_dwelling",
    name: "Home Battery Storage (Wh / dwelling)",
    shortName: "Home Batteries",
    scale: "abundance",
    swatch: "#15803d",
    sourceLabel: "Clean Energy Regulator & ABS Census (CC BY 4.0)",
    sourceUrl: "https://cer.gov.au/markets/reports-and-data/small-scale-installation-postcode-data",
    description:
      "Cumulative small-scale battery storage capacity installed per dwelling (watt-hours per dwelling) under the Small-scale Renewable Energy Scheme.",
    getUnit: () => (hasAnyDwellings() ? "Wh / dwelling" : "MWh installed"),
    getValue(key) {
      const e = state.physicalEnergy?.by_division_key?.[key];
      if (!e || e.battery_kwh_total === null || e.battery_kwh_total === undefined) return null;
      if (hasAnyDwellings()) {
        const h = state.physicalHousing?.by_division_key?.[key];
        if (!h || h.census_2021_available === false || !Number(h.total_dwellings)) return null;
        return (Number(e.battery_kwh_total) * 1000) / Number(h.total_dwellings);
      }
      return Number(e.battery_kwh_total) / 1000;
    },
    formatValue(val) {
      if (val === null || val === undefined) return "—";
      return hasAnyDwellings() ? `${fmtNum(val, 0)} Wh/dw` : `${fmtNum(val, 1)} MWh`;
    },
    formatTick(val) {
      return hasAnyDwellings() ? `${fmtNum(val, 0)} Wh` : `${fmtNum(val, 1)} MWh`;
    },
  },
  {
    id: "high_rent_pct",
    name: "High-Rent Pressure (% of renters)",
    shortName: "High-Rent Pressure",
    scale: "pressure",
    swatch: "#b91c1c",
    sourceLabel: "ABS Census 2021 CED C21_G40_CED (CC BY 4.0)",
    sourceUrl: "https://data.api.abs.gov.au/",
    description:
      "Share of renting households paying weekly rent at or above the high-rent threshold ($550+/week) recorded in ABS Census table C21_G40_CED.",
    getUnit: () => "% of renting households",
    getValue(key) {
      const h = state.physicalHousing?.by_division_key?.[key];
      if (!h || h.census_2021_available === false || h.high_rent_pct === null || h.high_rent_pct === undefined) {
        return null;
      }
      return Number(h.high_rent_pct);
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}%`;
    },
  },
  {
    id: "social_housing_pct",
    name: "Social & Public Housing (% of dwellings)",
    shortName: "Social Housing",
    scale: "abundance",
    swatch: "#1d4ed8",
    sourceLabel: "ABS Census 2021 CED C21_G40_CED & C21_G37_CED (CC BY 4.0)",
    sourceUrl: "https://data.api.abs.gov.au/",
    description:
      "Share of occupied private dwellings rented from a State or Territory housing authority or community housing provider.",
    getUnit: () => "% of dwellings",
    getValue(key) {
      const h = state.physicalHousing?.by_division_key?.[key];
      if (!h || h.census_2021_available === false || h.social_housing_pct === null || h.social_housing_pct === undefined) {
        return null;
      }
      return Number(h.social_housing_pct);
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 1)}%`;
    },
  },
  {
    id: "high_mortgage_pct",
    name: "High-Mortgage Pressure (% of mortgaged)",
    shortName: "High-Mortgage Pressure",
    scale: "pressure",
    swatch: "#b45309",
    sourceLabel: "ABS Census 2021 CED C21_G38_CED (CC BY 4.0)",
    sourceUrl: "https://data.api.abs.gov.au/",
    description:
      "Share of mortgaged households making monthly repayments at or above the high-mortgage threshold ($3,000+/month) in ABS Census table C21_G38_CED.",
    getUnit: () => "% of mortgaged households",
    getValue(key) {
      const h = state.physicalHousing?.by_division_key?.[key];
      if (!h || h.census_2021_available === false || h.high_mortgage_pct === null || h.high_mortgage_pct === undefined) {
        return null;
      }
      return Number(h.high_mortgage_pct);
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}%`;
    },
  },
  {
    id: "epbc_referrals_count",
    name: "EPBC Environmental Referrals (count)",
    shortName: "EPBC Referrals",
    scale: "pressure",
    swatch: "#9a3412",
    sourceLabel: "DCCEEW EPBC Act Spatial Referrals (CC BY 4.0)",
    sourceUrl: "https://epbcpublicportal.environment.gov.au/",
    description:
      "Count of recent federal Environment Protection and Biodiversity Conservation Act spatial referrals intersecting each division (renewable energy, housing, mining, and infrastructure).",
    getUnit: () => "federal referrals",
    getValue(key) {
      const rec = state.healthEnvIntegrity?.by_division_key?.[key];
      return getEpbcCount(rec);
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 0)} referrals`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}`;
    },
  },
  {
    id: "npi_facilities_count",
    name: "Industrial Pollutant Facilities (NPI)",
    shortName: "NPI Facilities",
    scale: "pressure",
    swatch: "#7c2d12",
    sourceLabel: "DCCEEW National Pollutant Inventory (CC BY 4.0)",
    sourceUrl: "https://www.dcceew.gov.au/environment/protection/npi",
    description:
      "Count of industrial and commercial facilities reporting emissions to Australia's National Pollutant Inventory located inside each federal division.",
    getUnit: () => "reporting facilities",
    getValue(key) {
      const rec = state.healthEnvIntegrity?.by_division_key?.[key];
      return getNpiCount(rec);
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 0)} facilities`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}`;
    },
  },
  {
    id: "dss_rent_assistance",
    name: "Income Support & Rent Assistance (DSS)",
    shortName: "DSS Rent Assistance",
    scale: "pressure",
    swatch: "#9f1239",
    sourceLabel: "DSS Payment Demographics Sept 2026 (CC BY 2.5 AU)",
    sourceUrl: "https://data.gov.au/dataset/ds-dga-cff2ae8a-55e4-47db-a66d-e177fe0ac6a0",
    description:
      "Commonwealth Rent Assistance recipients per division from Department of Social Services Payment Demographics (Sept 2026 quarter, natively keyed across all 150 divisions).",
    getUnit: () => "CRA recipients",
    getValue(key) {
      const d = state.equitySurvival?.dss_by_division?.by_division_key?.[key];
      if (!d) return null;
      const v = d.rent_assistance ?? d.total_key_payments;
      return v !== null && v !== undefined ? Number(v) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 0)} recipients`;
    },
    formatTick(val) {
      return val >= 1000 ? `${(val / 1000).toFixed(1)}k` : `${fmtNum(val, 0)}`;
    },
  },
  {
    id: "commute_active_public",
    name: "Active & Public Commute (% transit/walk/cycle)",
    shortName: "Active & Public Commute",
    scale: "abundance",
    swatch: "#0369a1",
    sourceLabel: "ABS Census 2021 CED C21_G62_CED (CC BY 4.0)",
    sourceUrl: "https://data.api.abs.gov.au/",
    description:
      "Share of employed commuters travelling to work by public transport (train, bus, tram, ferry), walking, or cycling.",
    getUnit: () => "% of commuters",
    getValue(key) {
      const c = state.mobilityWaits?.by_division_key?.[key]?.commute;
      if (!c || c.transit_and_active_pct === null || c.transit_and_active_pct === undefined) return null;
      return Number(c.transit_and_active_pct);
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}%`;
    },
  },
  {
    id: "disability_assistance_pct",
    name: "Disability Need for Assistance (%)",
    shortName: "Disability Need",
    scale: "pressure",
    swatch: "#7e22ce",
    sourceLabel: "ABS Census 2021 CED C21_G18_CED (CC BY 4.0)",
    sourceUrl: "https://data.api.abs.gov.au/",
    description:
      "Share of people reporting a core activity need for assistance with self-care, mobility, or communication (ABS Census C21_G18_CED).",
    getUnit: () => "% of population",
    getValue(key) {
      const dis = state.mobilityWaits?.by_division_key?.[key]?.disability;
      if (!dis || dis.need_assistance_pct === null || dis.need_assistance_pct === undefined) return null;
      return Number(dis.need_assistance_pct);
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 1)}%`;
    },
  },
  {
    id: "seifa_irsad",
    name: "Socio-Economic Advantage (ABS SEIFA IRSAD)",
    shortName: "SEIFA IRSAD",
    scale: "abundance",
    swatch: "#1e40af",
    sourceLabel: "ABS SEIFA 2021 SA2→CED (CC BY 4.0)",
    sourceUrl: "https://data.api.abs.gov.au/",
    description:
      "Population-weighted ABS Index of Relative Socio-economic Advantage and Disadvantage (Australian mean = 1000; higher indicates greater advantage).",
    getUnit: () => "IRSAD index (mean 1000)",
    getValue(key) {
      const sf = state.mobilityWaits?.by_division_key?.[key]?.seifa;
      if (!sf) return null;
      const v = sf.irsad_score ?? sf.irsad ?? sf.irsad_mean;
      return v !== null && v !== undefined ? Number(v) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 0)}`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}`;
    },
  },
  {
    id: "vote_participation_pct",
    name: "2026 House Roll-Call Participation (%)",
    shortName: "2026 Roll-Call Votes",
    scale: "abundance",
    fixedDomain: { min: 0, mid: 50, max: 100 },
    swatch: "#6d28d9",
    sourceLabel: "Raw APH / OpenAustralia ParlParse XML (CC BY-NC-ND 3.0 AU)",
    sourceUrl: "https://data.openaustralia.org/scrapedxml/representatives_debates/",
    description:
      "Share of 2026 House of Representatives roll-call divisions in which the sitting MP's Aye or No vote is recorded in raw Hansard XML (no editorial scoring).",
    getUnit: () => "% of 2026 divisions",
    getValue(key) {
      const v = state.directVotes?.by_division_key?.[key];
      if (!v || v.participation_pct === null || v.participation_pct === undefined) return null;
      return Number(v.participation_pct);
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}%`;
    },
  },
];

function getActiveLayer() {
  return MAP_LAYERS.find((l) => l.id === state.activeLayerId) || MAP_LAYERS[0];
}

function computeLayerDomain(layer) {
  const vals = [];
  if (state.dataset?.divisions) {
    for (const key of Object.keys(state.dataset.divisions)) {
      const v = layer.getValue(key);
      if (v !== null && v !== undefined && Number.isFinite(v)) vals.push(v);
    }
  }
  vals.sort((a, b) => a - b);
  if (!vals.length) {
    const fd = layer.fixedDomain || { min: 0, mid: 50, max: 100 };
    return { ...fd, median: null, count: 0 };
  }

  const p50 = vals[Math.floor((vals.length - 1) * 0.5)];
  if (layer.fixedDomain) {
    return { ...layer.fixedDomain, median: p50, count: vals.length };
  }

  const p05 = vals[Math.floor((vals.length - 1) * 0.05)];
  const p95 = vals[Math.floor((vals.length - 1) * 0.95)];
  const min = p95 > p05 ? p05 : vals[0];
  const max = p95 > p05 ? p95 : (vals[vals.length - 1] > min ? vals[vals.length - 1] : min + 1);
  return { min, mid: (min + max) / 2, max, median: p50, count: vals.length };
}

function colorForLayerValue(val, layer = getActiveLayer(), domain = state.activeDomain) {
  if (val === null || val === undefined || !Number.isFinite(val)) return "#cbd5e1";
  const span = domain.max - domain.min || 1;
  const t = Math.max(0, Math.min(1, (val - domain.min) / span));

  if (layer.scale === "index") {
    return quadColorForScore(t * 100);
  }
  if (layer.scale === "pressure") {
    if (t < 0.55) {
      return lerpRgb([230, 242, 240], [217, 119, 6], t / 0.55);
    }
    return lerpRgb([217, 119, 6], [185, 28, 28], (t - 0.55) / 0.45);
  }
  if (t < 0.5) {
    return lerpRgb([232, 223, 201], [91, 163, 149], t / 0.5);
  }
  return lerpRgb([91, 163, 149], [15, 92, 82], (t - 0.5) / 0.5);
}

function getParliamentDirect(div) {
  if (!state.parliamentDirect || !div) return null;
  const pid = div.representative?.person_id ? String(div.representative.person_id) : null;
  if (pid && state.parliamentDirect.by_person_id?.[pid]) {
    return state.parliamentDirect.by_person_id[pid];
  }
  if (div.key && state.parliamentDirect.by_division_key?.[div.key]) {
    return state.parliamentDirect.by_division_key[div.key];
  }
  return null;
}

function matchAecPartyKey(partyName, byPartyObj) {
  if (!byPartyObj || typeof byPartyObj !== "object") return null;
  const keys = Object.keys(byPartyObj);
  if (!keys.length || !partyName) return null;

  const low = partyName.toLowerCase().trim();
  for (const k of keys) {
    if (k.toLowerCase() === low) return k;
  }
  const rules = [
    [/liberal\s+national|lnp/, ["liberal national party", "lnp"]],
    [/australian\s+labor|labor|alp/, ["australian labor party", "labor"]],
    [/liberal\s+party|\bliberal\b/, ["liberal party"]],
    [/national\s+party|nationals/, ["national party", "nationals"]],
    [/greens/, ["australian greens", "greens"]],
    [/katter/, ["katter"]],
    [/centre\s+alliance/, ["centre alliance"]],
    [/one\s+nation/, ["one nation"]],
  ];
  for (const [rx, needles] of rules) {
    if (rx.test(low)) {
      for (const n of needles) {
        const hit = keys.find((k) => k.toLowerCase().includes(n));
        if (hit) return hit;
      }
    }
  }
  return keys.find((k) => low.includes(k.toLowerCase()) || k.toLowerCase().includes(low)) || null;
}

/* ==================== SIDEBAR RENDERING ==================== */
function renderLayerSelector() {
  const el = document.getElementById("layer-list");
  el.innerHTML = MAP_LAYERS.map((layer) => {
    const dom = computeLayerDomain(layer);
    const badge = dom.median !== null ? layer.formatTick(dom.median) : "—";
    return `
      <button class="pillar-btn ${state.activeLayerId === layer.id ? "active" : ""}" data-layer="${escapeHtml(layer.id)}">
        <span class="pillar-left">
          <span class="pillar-dot" style="background:${layer.swatch}"></span>
          <span>${escapeHtml(layer.name)}</span>
        </span>
        <span class="pillar-count" title="National median across covered divisions">${escapeHtml(badge)}</span>
      </button>
    `;
  }).join("");

  el.querySelectorAll("[data-layer]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activeLayerId = btn.dataset.layer;
      refreshAll();
      syncUrlState();
    });
  });

  renderLayerInfoCard();
}

function renderLayerInfoCard() {
  const card = document.getElementById("layer-info-card");
  const layer = getActiveLayer();

  let extraNote = "";
  if (layer.id === "housing_approvals_rate" || layer.id === "higher_density_share") {
    const bw = state.buildingApprovals?.window;
    const wTxt = bw ? `${bw.earliest_month || bw.start || ""} to ${bw.latest_month || bw.end || ""}`.trim() : "";
    extraNote = state.buildingApprovals?.methodology_note || (wTxt ? `Window: ${wTxt}` : "");
  } else if (layer.id === "solar_per_dwelling" || layer.id === "battery_per_dwelling") {
    extraNote = state.physicalEnergy?.methodology_note || "";
  } else if (layer.id === "high_rent_pct" || layer.id === "social_housing_pct" || layer.id === "high_mortgage_pct") {
    extraNote = state.physicalHousing?.methodology_note || "";
  } else if (layer.id === "vote_participation_pct" && state.directVotes?.window) {
    const w = state.directVotes.window;
    extraNote = `Direct roll-call window: ${w.earliest_date || "2026"} to ${w.latest_date || "2026"} (${state.directVotes.total_divisions || 199} House divisions).`;
  } else if (layer.id === "epbc_referrals_count" || layer.id === "npi_facilities_count") {
    const ns = state.healthEnvIntegrity?.national_summary || {};
    const epTot = ns.epbc_referrals_mapped ?? ns.epbc_referrals_total;
    const npTot = ns.npi_facilities_mapped ?? ns.npi_facilities_total;
    if (layer.id === "epbc_referrals_count" && epTot !== undefined) {
      extraNote = `${fmtNum(epTot)} EPBC referrals (${ns.epbc_referrals_window || "2023–2026"}) spatially intersected across ${ns.divisions_with_epbc_referrals || 121} divisions.`;
    } else if (layer.id === "npi_facilities_count" && npTot !== undefined) {
      extraNote = `${fmtNum(npTot)} NPI industrial reporting facilities mapped across ${ns.divisions_with_npi_facilities || 150} divisions.`;
    }
  }

  let weightsHtml = "";
  if (layer.id === "overall_index") {
    const wSum = INDEX_PILLARS.reduce((acc, pl) => acc + Number(state.indexWeights[pl.id] || 0), 0);
    weightsHtml = `
      <details class="weights-box" id="index-weights-details" ${state.weightsExpanded ? "open" : ""}>
        <summary>Adjust Index Weights (transparent formula)</summary>
        <div class="weights-sliders">
          ${INDEX_PILLARS.map((pl) => {
            const w = Number(state.indexWeights[pl.id] ?? 0);
            const pct = wSum > 0 ? Math.round((w / wSum) * 100) : 20;
            return `
              <div class="weight-row">
                <label for="w-slider-${pl.id}" title="${escapeHtml(pl.sources)}">${escapeHtml(pl.short)}</label>
                <input id="w-slider-${pl.id}" type="range" min="0" max="50" step="1" value="${w}" data-weight-pillar="${pl.id}" />
                <span class="weight-val" id="w-val-${pl.id}">${pct}%</span>
              </div>
            `;
          }).join("")}
        </div>
        <div class="weights-footer">
          <span class="muted">Clipped p5–p95 min-max (0–100)</span>
          <button type="button" class="link-btn" id="reset-weights-btn">Reset defaults</button>
        </div>
      </details>
    `;
  }

  card.innerHTML = `
    <div class="evidence-head">
      <span class="evidence-kicker">Active Map Layer · ${escapeHtml(layer.getUnit())}</span>
      <button type="button" class="share-anchor-btn" id="copy-layer-link-btn" title="Copy direct link to this map layer"># Copy link</button>
    </div>
    <div class="evidence-tagline">${escapeHtml(layer.name)}</div>
    <p class="evidence-summary">${escapeHtml(layer.description)}</p>
    ${extraNote ? `<div class="evidence-debate"><strong>Data note:</strong> ${escapeHtml(extraNote)}</div>` : ""}
    ${weightsHtml}
    <div class="evidence-citations" style="margin-top:6px">
      <a href="${escapeHtml(layer.sourceUrl)}" target="_blank" rel="noopener">${escapeHtml(layer.sourceLabel)} ↗</a>
    </div>
  `;

  const layerLinkBtn = document.getElementById("copy-layer-link-btn");
  if (layerLinkBtn) {
    layerLinkBtn.addEventListener("click", () => {
      const url = buildShareUrl({ layer: layer.id, includeView: true });
      copyTextWithFeedback(layerLinkBtn, url, "# Copy link");
    });
  }

  if (layer.id === "overall_index") {
    const det = document.getElementById("index-weights-details");
    det?.addEventListener("toggle", () => {
      state.weightsExpanded = det.open;
    });
    card.querySelectorAll("[data-weight-pillar]").forEach((slider) => {
      slider.addEventListener("input", (e) => {
        const pid = e.target.dataset.weightPillar;
        state.indexWeights[pid] = Number(e.target.value);
        // Update live weight share labels without rebuilding the DOM (preserves slider focus/drag)
        const tot = INDEX_PILLARS.reduce((acc, pl) => acc + Number(state.indexWeights[pl.id] || 0), 0);
        INDEX_PILLARS.forEach((pl) => {
          const vEl = document.getElementById(`w-val-${pl.id}`);
          if (vEl) {
            const p = tot > 0 ? Math.round((Number(state.indexWeights[pl.id] || 0) / tot) * 100) : 20;
            vEl.textContent = `${p}%`;
          }
        });
        updateLegendAndStats();
        updateMapStyles();
        // Update active layer badge count in layer list
        const ovBadge = document.querySelector('[data-layer="overall_index"] .pillar-count');
        if (ovBadge && state.activeDomain.median !== null) {
          ovBadge.textContent = layer.formatTick(state.activeDomain.median);
        }
        if (state.selectedKey && state.dataset.divisions[state.selectedKey]) {
          renderPhysicalTab(state.dataset.divisions[state.selectedKey]);
          decorateDrawerShareLinks();
        }
        syncUrlState();
      });
    });
    document.getElementById("reset-weights-btn")?.addEventListener("click", () => {
      state.indexWeights = { ...DEFAULT_INDEX_WEIGHTS };
      refreshAll();
      if (state.selectedKey && state.dataset.divisions[state.selectedKey]) {
        renderPhysicalTab(state.dataset.divisions[state.selectedKey]);
        decorateDrawerShareLinks();
      }
      syncUrlState();
    });
  }
}

function renderNationalPhysicalSummary() {
  const el = document.getElementById("national-physical-summary");
  const baTot = state.buildingApprovals?.national_totals || {};
  const eTot = state.physicalEnergy?.national_totals || {};
  const hSum = state.physicalHousing?.national_summary || {};
  const heiSum = state.healthEnvIntegrity?.national_summary || {};
  const daSum = state.nationalDirectDas?.national_summary || {};
  const vTot = state.directVotes?.total_divisions;

  const approvals12m = baTot.dwellings_approved_12m ? fmtNum(baTot.dwellings_approved_12m, 0) : "—";
  const solarGw = eTot.solar_kw_total ? `${fmtNum(Number(eTot.solar_kw_total) / 1_000_000, 2)} GW` : "—";
  const battVal = eTot.battery_kwh_total
    ? (Number(eTot.battery_kwh_total) >= 1_000_000
        ? `${fmtNum(Number(eTot.battery_kwh_total) / 1_000_000, 2)} GWh`
        : `${fmtNum(Number(eTot.battery_kwh_total) / 1_000, 1)} MWh`)
    : "—";
  const dwellings = hSum.total_dwellings ? fmtNum(hSum.total_dwellings, 0) : "—";
  const hospitals = heiSum.public_hospitals_mapped ?? heiSum.hospitals_mapped ?? heiSum.hospitals_total;
  const directDas = daSum.total_applications ?? daSum.total_das ?? daSum.total_records;
  const dssTot = state.equitySurvival?.dss_by_division?.national_totals || {};
  const craTot = dssTot.rent_assistance ?? dssTot.total_rent_assistance;
  const attnGap = state.parliamentAttention?.headline_findings?.[0];
  const attnBadge = typeof attnGap === "string"
    ? attnGap
    : (attnGap?.metric_label ? `${attnGap.title}: ${attnGap.metric_label}` : (attnGap?.summary || ""));

  el.innerHTML = `
    <div class="physical-mini-row">
      <span class="muted">12m Dwellings Approved (ABS)</span>
      <strong>${approvals12m}</strong>
    </div>
    <div class="physical-mini-row">
      <span class="muted">Rooftop Solar (CER)</span>
      <strong>${solarGw}</strong>
    </div>
    <div class="physical-mini-row">
      <span class="muted">Home Batteries (CER)</span>
      <strong>${battVal}</strong>
    </div>
    <div class="physical-mini-row">
      <span class="muted">Occupied Dwellings (ABS)</span>
      <strong>${dwellings}</strong>
    </div>
    ${craTot ? `<div class="physical-mini-row"><span class="muted">Rent Assistance (DSS ${escapeHtml(state.equitySurvival?.dss_by_division?.quarter || "2026-09")})</span><strong>${fmtNum(craTot, 0)}</strong></div>` : ""}
    ${hospitals ? `<div class="physical-mini-row"><span class="muted">Public Hospitals (AIHW)</span><strong>${fmtNum(hospitals, 0)}</strong></div>` : ""}
    ${directDas ? `<div class="physical-mini-row"><span class="muted">Direct State/Council DAs</span><strong>${fmtNum(directDas, 0)}</strong></div>` : ""}
    <div class="physical-mini-row">
      <span class="muted">2026 Raw House Divisions</span>
      <strong>${vTot ? fmtNum(vTot, 0) : "—"}</strong>
    </div>
    ${attnBadge ? `<div class="physical-mini-row" style="flex-direction:column;gap:2px"><span class="muted">2026 House Attention Audit</span><span style="font-size:10.5px;color:var(--accent)">${escapeHtml(String(attnBadge).slice(0, 120))}</span></div>` : ""}
  `;
}

function updateLegendAndStats() {
  const layer = getActiveLayer();
  const domain = computeLayerDomain(layer);
  state.activeDomain = domain;

  document.getElementById("legend-title").textContent = `${layer.shortName} (${layer.getUnit()})`;
  const barEl = document.getElementById("legend-bar");
  barEl.classList.toggle("legend-index", layer.scale === "index");
  barEl.classList.toggle("legend-abundance", layer.scale === "abundance");
  barEl.classList.toggle("legend-pressure", layer.scale === "pressure");

  document.getElementById("legend-low").textContent = domain.count ? layer.formatTick(domain.min) : "—";
  document.getElementById("legend-mid").textContent = domain.count ? layer.formatTick(domain.mid) : "—";
  document.getElementById("legend-high").textContent = domain.count ? layer.formatTick(domain.max) : "—";

  const totalDivs = Object.keys(state.dataset.divisions).length;
  const noDataCount = totalDivs - domain.count;

  document.getElementById("national-stats").innerHTML = `
    <div class="stat-box">
      <div class="stat-val">${totalDivs}</div>
      <div class="stat-lbl">Divisions</div>
    </div>
    <div class="stat-box">
      <div class="stat-val">${domain.median !== null ? layer.formatTick(domain.median) : "—"}</div>
      <div class="stat-lbl">Median</div>
    </div>
    <div class="stat-box">
      <div class="stat-val">${noDataCount}</div>
      <div class="stat-lbl">No Data</div>
    </div>
  `;
}

/* ==================== PURE VECTOR STATE BORDERS & CITY LABELS ==================== */
function extractStateBordersGeoJson(geojson) {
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

  // Build adjacency map for inter-state segments so we chain them into clean LineStrings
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

    // Extend tail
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

    // Extend head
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

  return {
    type: "Feature",
    properties: { name: "Australian State and Territory Borders" },
    geometry: {
      type: "MultiLineString",
      coordinates: lines,
    },
  };
}

function initVectorOverlays() {
  if (!state.map || !state.geojson) return;

  // Pane z-index stack (all non-interactive above overlayPane 400):
  // 400: overlayPane (all 150 divisions)
  // 405: stateWatermarks (WA/NT/QLD/SA/NSW/VIC/TAS state markers)
  // 410: stateBorders (inter-state boundary lines)
  // 420: activeDivision (hovered division floats above other divisions & state markers)
  // 430: cityLabels (capital & major city dots/labels stay above hovered division)
  const watermarkPane = state.map.createPane("stateWatermarks");
  watermarkPane.style.zIndex = "405";
  watermarkPane.style.pointerEvents = "none";

  const borderPane = state.map.createPane("stateBorders");
  borderPane.style.zIndex = "410";
  borderPane.style.pointerEvents = "none";

  const activeDivPane = state.map.createPane("activeDivision");
  activeDivPane.style.zIndex = "420";
  activeDivPane.style.pointerEvents = "none";

  const cityPane = state.map.createPane("cityLabels");
  cityPane.style.zIndex = "430";
  cityPane.style.pointerEvents = "none";

  // Inter-state borders: crisp thicker white lines (contrasting cleanly against thin electorate lines)
  const bordersGeo = extractStateBordersGeoJson(state.geojson);
  state.stateBorderLineLayer = L.geoJSON(bordersGeo, {
    pane: "stateBorders",
    interactive: false,
    style: () => ({
      color: "#ffffff",
      weight: 3.2,
      opacity: 0.98,
      lineCap: "round",
      lineJoin: "round",
    }),
  }).addTo(state.map);

  // Subtle state abbreviation watermarks (below hovered division, above base divisions)
  state.stateWatermarkItems = STATE_WATERMARKS.map((st) => {
    const marker = L.marker([st.lat, st.lng], {
      pane: "stateWatermarks",
      interactive: false,
      keyboard: false,
      icon: L.divIcon({
        className: "state-watermark-icon",
        html: `<span class="state-watermark-label">${escapeHtml(st.code)}</span>`,
        iconSize: [0, 0],
        iconAnchor: [0, 0],
      }),
    });
    return { meta: st, marker };
  });

  // Capital & major regional city dots + labels
  state.cityMarkerItems = AUSTRALIAN_CITIES.map((city) => {
    const dotCls = city.national
      ? "city-dot city-dot-national"
      : (city.capital ? "city-dot city-dot-capital" : "city-dot");
    const lblCls = city.capital
      ? `city-label city-label-capital city-label-${city.pos || "right"}`
      : `city-label city-label-${city.pos || "right"}`;
    const marker = L.marker([city.lat, city.lng], {
      pane: "cityLabels",
      interactive: false,
      keyboard: false,
      icon: L.divIcon({
        className: "city-marker-icon",
        html: `<div class="city-marker-wrap"><span class="${dotCls}"></span><span class="${lblCls}">${escapeHtml(city.name)}</span></div>`,
        iconSize: [0, 0],
        iconAnchor: [0, 0],
      }),
    });
    return { meta: city, marker };
  });

  state.map.on("zoomend", updateVectorOverlaysVisibility);
  updateVectorOverlaysVisibility();
}

function updateVectorOverlaysVisibility() {
  if (!state.map) return;
  const zoom = state.map.getZoom();
  const isSvg = state.basemap === "svg";

  // Thicker white state border lines in both modes
  if (state.stateBorderLineLayer) {
    state.stateBorderLineLayer.setStyle({
      color: "#ffffff",
      weight: isSvg ? 3.2 : 2.6,
      opacity: isSvg ? 0.98 : 0.85,
    });
  }

  for (const item of state.stateWatermarkItems) {
    const show = isSvg && zoom <= 6;
    const onMap = state.map.hasLayer(item.marker);
    if (show && !onMap) item.marker.addTo(state.map);
    else if (!show && onMap) state.map.removeLayer(item.marker);
  }

  for (const item of state.cityMarkerItems) {
    const show = isSvg && zoom >= item.meta.minZoom;
    const onMap = state.map.hasLayer(item.marker);
    if (show && !onMap) item.marker.addTo(state.map);
    else if (!show && onMap) state.map.removeLayer(item.marker);
  }
}

/* ==================== DEEP-LINKING & SHAREABLE URLS ==================== */
function slugifyAnchor(str) {
  return String(str || "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 56);
}

function isCustomWeights() {
  return INDEX_PILLARS.some(
    (pl) => Number(state.indexWeights[pl.id]) !== Number(DEFAULT_INDEX_WEIGHTS[pl.id])
  );
}

function buildShareUrl(opts = {}) {
  const params = new URLSearchParams();
  const layerId = opts.layer !== undefined ? opts.layer : state.activeLayerId;
  const divKey = opts.division !== undefined ? opts.division : state.selectedKey;
  const tab = opts.tab !== undefined ? opts.tab : state.activeTab;
  const modal = opts.modal !== undefined ? opts.modal : (state.licensesOpen ? "licenses" : null);

  if (layerId && layerId !== "overall_index") {
    params.set("layer", layerId);
  }
  if (isCustomWeights()) {
    params.set("w", INDEX_PILLARS.map((pl) => Number(state.indexWeights[pl.id] ?? 0)).join(","));
  }
  if (state.basemap && state.basemap !== "svg") {
    params.set("basemap", state.basemap);
  }
  if (divKey) {
    params.set("division", divKey);
    if (tab && tab !== "physical") {
      params.set("tab", tab);
    }
    if (tab === "hansard" && state.hansardQuery && state.hansardQuery !== "housing") {
      params.set("q", state.hansardQuery);
    }
  } else if (opts.includeView && state.map) {
    const c = state.map.getCenter();
    const z = state.map.getZoom();
    if (
      Math.abs(c.lat - CITY_VIEWS.au.center[0]) > 0.3 ||
      Math.abs(c.lng - CITY_VIEWS.au.center[1]) > 0.3 ||
      z !== CITY_VIEWS.au.zoom
    ) {
      params.set("lat", c.lat.toFixed(3));
      params.set("lng", c.lng.toFixed(3));
      params.set("z", String(z));
    }
  }
  if (modal) {
    params.set("modal", modal);
  }

  const qs = params.toString();
  const hash = opts.hash ? `#${opts.hash.replace(/^#/, "")}` : "";
  return `${window.location.origin}/map${qs ? `?${qs}` : ""}${hash}`;
}

function syncUrlState(hashOverride = null) {
  if (state.suppressUrlSync) return;
  const url = buildShareUrl({
    includeView: false,
    hash: hashOverride !== null ? hashOverride : "",
  });
  const rel = url.slice(window.location.origin.length);
  if (rel !== `${window.location.pathname}${window.location.search}${window.location.hash}`) {
    history.replaceState(null, "", rel);
  }
}

function switchDrawerTab(tab, opts = {}) {
  const validTabs = ["physical", "votes", "hansard", "money", "planning"];
  const nextTab = validTabs.includes(tab) ? tab : "physical";
  state.activeTab = nextTab;
  document.querySelectorAll("#drawer-tabs button").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === nextTab);
  });
  document.querySelectorAll(".tab-pane").forEach((p) => {
    p.classList.toggle("active", p.id === `tab-${nextTab}`);
  });

  const pane = document.getElementById(`tab-${nextTab}`);
  if (nextTab === "hansard" && state.selectedKey && state.hansardLoadedFor !== state.selectedKey) {
    pane._triggerLoad?.();
  }
  if (nextTab === "planning" && state.selectedKey && state.planningLoadedFor !== state.selectedKey) {
    pane._triggerLoad?.();
  }
  if (!opts.silent) {
    syncUrlState();
  }
}

function attachShareButton(container, anchorId, opts = {}) {
  if (!container || container.querySelector(".share-anchor-btn")) return;
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "share-anchor-btn";
  btn.textContent = "# Link";
  btn.title = "Copy direct link to this section";
  btn.addEventListener("click", (e) => {
    e.preventDefault();
    e.stopPropagation();
    const url = buildShareUrl({
      tab: opts.tab ?? state.activeTab,
      modal: opts.modal ?? null,
      hash: anchorId,
    });
    history.replaceState(null, "", url.slice(window.location.origin.length));
    navigator.clipboard
      .writeText(url)
      .then(() => {
        btn.textContent = "Copied";
        btn.classList.add("copied");
        setTimeout(() => {
          btn.textContent = "# Link";
          btn.classList.remove("copied");
        }, 1600);
      })
      .catch(() => {
        btn.textContent = "Copy failed";
        setTimeout(() => (btn.textContent = "# Link"), 1600);
      });
  });
  container.appendChild(btn);
}

function decorateDrawerShareLinks() {
  const usedIds = new Set();
  const makeId = (prefix, label) => {
    const base = `${prefix}-${slugifyAnchor(label) || "section"}`;
    let id = base;
    let n = 2;
    while (usedIds.has(id)) {
      id = `${base}-${n++}`;
    }
    usedIds.add(id);
    return id;
  };

  // Every .physical-section-card across all drawer tabs
  document.querySelectorAll(".tab-pane").forEach((pane) => {
    const tab = pane.id.replace(/^tab-/, "");
    pane.querySelectorAll(".physical-section-card").forEach((card) => {
      const head = card.querySelector(".physical-section-head");
      const titleEl = card.querySelector(".physical-section-title");
      if (!head || !titleEl) return;
      const anchorId = card.id && card.id !== "physical-scorecard"
        ? card.id
        : (card.id === "physical-scorecard" ? "sec-scorecard" : makeId("sec", titleEl.textContent));
      card.id = anchorId;
      attachShareButton(head, anchorId, { tab });
    });

    // Major top-level .section-label blocks in Money, Votes, Hansard, Planning tabs
    pane.querySelectorAll(":scope > .section-label").forEach((lbl) => {
      const txt = lbl.textContent.trim();
      if (!txt) return;
      const anchorId = lbl.id || makeId("sec", txt);
      lbl.id = anchorId;
      lbl.classList.add("section-label-linkable");
      attachShareButton(lbl, anchorId, { tab });
    });
  });
}

function decorateLicensesShareLinks() {
  const modal = document.getElementById("licenses-modal");
  if (!modal) return;
  modal.querySelectorAll(".license-item").forEach((item, idx) => {
    const top = item.querySelector(".license-top");
    const strong = top?.querySelector("strong");
    if (!top || !strong) return;
    const anchorId = item.id || `source-${slugifyAnchor(strong.textContent.split("—")[0]) || idx + 1}`;
    item.id = anchorId;
    attachShareButton(top, anchorId, { modal: "licenses" });
  });
}

function scrollToAnchorTarget(rawHash) {
  const hashId = String(rawHash || "").replace(/^#/, "").trim();
  if (!hashId) return;
  const target = document.getElementById(hashId);
  if (!target) return;
  setTimeout(() => {
    target.scrollIntoView({ behavior: "smooth", block: "start" });
    target.classList.remove("deep-link-flash");
    void target.offsetWidth;
    target.classList.add("deep-link-flash");
  }, 60);
}

function applyUrlState() {
  const params = new URLSearchParams(window.location.search);
  const hash = window.location.hash.replace(/^#/, "");

  state.suppressUrlSync = true;
  try {
    // 1. Custom index weights (e.g. ?w=40,20,15,15,10)
    const wParam = params.get("w");
    if (wParam) {
      const parts = wParam.split(",").map((x) => Number(x));
      if (parts.length === INDEX_PILLARS.length && parts.every((n) => Number.isFinite(n) && n >= 0 && n <= 50)) {
        INDEX_PILLARS.forEach((pl, i) => {
          state.indexWeights[pl.id] = parts[i];
        });
        state.weightsExpanded = true;
      }
    }

    // 2. Active map layer
    const layerParam = params.get("layer");
    if (layerParam && MAP_LAYERS.some((l) => l.id === layerParam)) {
      state.activeLayerId = layerParam;
    }

    // 3. Basemap mode
    const basemapParam = params.get("basemap");
    if (basemapParam === "osm" || basemapParam === "svg") {
      setBasemap(basemapParam);
    }

    refreshAll();

    // 4. Optional map camera view (?view=syd or ?lat=...&lng=...&z=...)
    const viewParam = params.get("view");
    const lat = Number(params.get("lat"));
    const lng = Number(params.get("lng"));
    const z = Number(params.get("z"));
    if (viewParam && CITY_VIEWS[viewParam]) {
      state.map.setView(CITY_VIEWS[viewParam].center, CITY_VIEWS[viewParam].zoom);
    } else if (Number.isFinite(lat) && Number.isFinite(lng) && Number.isFinite(z) && params.has("lat")) {
      state.map.setView([lat, lng], Math.max(3, Math.min(16, z)));
    }

    // 5. Optional Hansard query
    const qParam = params.get("q");
    if (qParam) {
      state.hansardQuery = qParam;
    }

    // 6. Selected electorate + tab: always center dead-on the division at an appropriate zoom level on load/reload
    const divParam = params.get("division");
    const tabParam = params.get("tab") || "physical";
    if (divParam && state.dataset?.divisions?.[divParam]) {
      selectDivision(divParam, true, { animate: false });
      switchDrawerTab(tabParam, { silent: true });
      if (hash) scrollToAnchorTarget(hash);
    }

    // 7. Sources & Licences modal
    if (params.get("modal") === "licenses") {
      state.licensesOpen = true;
      document.getElementById("licenses-modal")?.classList.remove("hidden");
      if (hash) scrollToAnchorTarget(hash);
    }
  } finally {
    state.suppressUrlSync = false;
  }
}

/* ==================== MAP RENDERING ==================== */
function styleFeature(feature) {
  const key = feature.properties.key;
  const layer = getActiveLayer();
  const val = layer.getValue(key);
  const isSelected = key === state.selectedKey;
  const fillOpacity =
    val === null
      ? (state.basemap === "svg" ? 0.78 : 0.48)
      : (state.basemap === "svg" ? 0.82 : 0.56);

  return {
    fillColor: colorForLayerValue(val, layer, state.activeDomain),
    fillOpacity,
    color: isSelected ? "#181a1b" : (state.basemap === "svg" ? "#ffffff" : "#475569"),
    weight: isSelected ? 2.4 : (state.basemap === "svg" ? 1.0 : 0.9),
  };
}

function setSelectedDivisionOverlay(key) {
  if (state.selectedOverlayLayer && state.map?.hasLayer(state.selectedOverlayLayer)) {
    state.map.removeLayer(state.selectedOverlayLayer);
  }
  state.selectedOverlayLayer = null;
  if (!key || !state.map || !state.layerByKey[key]?.feature) return;

  const feature = state.layerByKey[key].feature;
  const baseStyle = styleFeature(feature);
  state.selectedOverlayLayer = L.geoJSON(feature, {
    pane: "activeDivision",
    interactive: false,
    style: () => ({
      fillColor: baseStyle.fillColor,
      fillOpacity: state.basemap === "svg" ? 0.92 : 0.68,
      color: "#181a1b",
      weight: 2.5,
    }),
  }).addTo(state.map);

  // Keep active hover overlay above selected overlay when hovering a different division
  if (state.hoverOverlayLayer) {
    state.hoverOverlayLayer.bringToFront();
  }
}

function setHoveredDivisionOverlay(feature) {
  if (state.hoverOverlayLayer && state.map?.hasLayer(state.hoverOverlayLayer)) {
    state.map.removeLayer(state.hoverOverlayLayer);
  }
  state.hoverOverlayLayer = null;
  if (!feature || !state.map) return;

  const baseStyle = styleFeature(feature);
  state.hoverOverlayLayer = L.geoJSON(feature, {
    pane: "activeDivision",
    interactive: false,
    style: () => ({
      fillColor: baseStyle.fillColor,
      fillOpacity: state.basemap === "svg" ? 0.95 : 0.72,
      color: "#181a1b",
      weight: 2.2,
    }),
  }).addTo(state.map);
}

function updateMapStyles() {
  if (!state.geoLayer) return;
  state.geoLayer.setStyle(styleFeature);
  if (state.selectedKey && state.layerByKey[state.selectedKey]) {
    state.layerByKey[state.selectedKey].bringToFront();
  }
  setSelectedDivisionOverlay(state.selectedKey);
}

function setBasemap(mode) {
  state.basemap = mode;
  document.querySelectorAll("#basemap-switcher button").forEach((b) => {
    b.classList.toggle("active", b.dataset.basemap === mode);
  });
  if (mode === "osm") {
    if (!state.map.hasLayer(state.osmLayer)) state.osmLayer.addTo(state.map);
    state.map.attributionControl.setPrefix(
      'Boundaries: <a href="https://www.abs.gov.au/">ABS ASGS 2025</a> (CC BY 4.0) | <a href="https://leafletjs.com/">Leaflet</a>'
    );
  } else {
    if (state.map.hasLayer(state.osmLayer)) state.map.removeLayer(state.osmLayer);
    state.map.attributionControl.setPrefix(
      'Pure SVG Vector Map | Boundaries: <a href="https://www.abs.gov.au/">ABS ASGS 2025</a> (CC BY 4.0) | <a href="https://leafletjs.com/">Leaflet</a>'
    );
  }
  updateMapStyles();
  updateVectorOverlaysVisibility();
  syncUrlState();
}

function showHoverCard(div) {
  const card = document.getElementById("hover-card");
  if (!div) {
    card.classList.add("hidden");
    return;
  }
  const layer = getActiveLayer();
  const val = layer.getValue(div.key);
  const rep = div.representative;
  const e = state.physicalEnergy?.by_division_key?.[div.key];
  const ba = state.buildingApprovals?.by_division_key?.[div.key];

  let metricText = "";
  let extraHoverHtml = "";
  if (layer.id === "overall_index") {
    const idx = computeOverallIndex(div.key);
    if (idx.score !== null) {
      metricText = `<span style="color:${pillarScoreColor(idx.score)}">How Are We Doing? ${fmtNum(idx.score, 1)} / 100</span> <span class="muted" style="font-weight:400;font-size:11px">(${idx.availablePillars}/5 pillars)</span>`;
      const parts = INDEX_PILLARS.map((pl) => {
        const pv = idx.pillars[pl.id];
        return `${pl.short} ${pv !== null && pv !== undefined ? Math.round(pv) : "—"}`;
      });
      extraHoverHtml = `<div class="hover-pillars">${escapeHtml(parts.join(" · "))}</div>`;
    } else {
      metricText = `<span class="muted">Insufficient physical metrics</span>`;
    }
  } else if (val !== null && val !== undefined) {
    metricText = `<span style="color:var(--accent)">${escapeHtml(layer.formatValue(val))}</span> · ${escapeHtml(layer.shortName)}`;
  } else if (layer.id === "housing_approvals_rate" && ba?.dwellings_approved_12m != null) {
    metricText = `<span class="muted">${fmtNum(ba.dwellings_approved_12m, 0)} dwellings approved (12m, no 2021 Census denominator)</span>`;
  } else if ((layer.id === "solar_per_dwelling" || layer.id === "battery_per_dwelling") && e?.solar_kw_total) {
    const rawTotal = layer.id === "solar_per_dwelling"
      ? `${fmtNum(Number(e.solar_kw_total) / 1000, 1)} MW total (no 2021 Census dwelling denominator)`
      : `${fmtNum(Number(e.battery_kwh_total || 0) / 1000, 2)} MWh total (no 2021 Census dwelling denominator)`;
    metricText = `<span class="muted">${escapeHtml(rawTotal)}</span>`;
  } else {
    metricText = `<span class="muted">No data for this division (e.g. new 2025 boundary)</span>`;
  }

  card.innerHTML = `
    <div class="hover-title">${escapeHtml(div.division)} <span class="muted">(${escapeHtml(div.state)})</span></div>
    <div class="hover-sub">${rep ? `${escapeHtml(rep.name)} · ${escapeHtml(rep.party)}` : "No matched MP"}</div>
    <div class="hover-metric">${metricText}</div>
    ${extraHoverHtml}
  `;
  card.classList.remove("hidden");
}

function getPrimaryDivisionBounds(layer) {
  const geom = layer?.feature?.geometry;
  if (!geom || geom.type !== "MultiPolygon" || !Array.isArray(geom.coordinates) || geom.coordinates.length <= 1) {
    return layer.getBounds();
  }
  // Pick the largest sub-polygon by shoelace area so distant islands (e.g. Lord Howe in Sydney,
  // Norfolk in Bean, Christmas Island in Lingiari) do not pull the camera out to the middle of the ocean.
  let bestPoly = geom.coordinates[0];
  let bestArea = -1;
  for (const poly of geom.coordinates) {
    const ring = poly[0];
    if (!Array.isArray(ring) || ring.length < 3) continue;
    let area = 0;
    for (let i = 0; i < ring.length - 1; i++) {
      area += ring[i][0] * ring[i + 1][1] - ring[i + 1][0] * ring[i][1];
    }
    area = Math.abs(area) * 0.5;
    if (area > bestArea) {
      bestArea = area;
      bestPoly = poly;
    }
  }
  const latLngs = bestPoly[0].map(([lng, lat]) => [lat, lng]);
  return L.latLngBounds(latLngs);
}

function selectDivision(key, zoomTo = false, fitOpts = {}) {
  state.selectedKey = key;
  state.hansardLoadedFor = null;
  state.planningLoadedFor = null;
  updateMapStyles();

  const div = state.dataset.divisions[key];
  if (!div) return;

  // Open drawer FIRST and invalidate map size so centering accounts for the drawer width
  openDrawer(div);
  state.map?.invalidateSize(false);

  if (zoomTo && state.layerByKey[key]) {
    const bounds = getPrimaryDivisionBounds(state.layerByKey[key]);
    state.map.fitBounds(bounds, {
      maxZoom: 11,
      padding: [56, 56],
      animate: fitOpts.animate !== false,
    });
  }

  syncUrlState();
}

/* ==================== MARKDOWN CITATIONS BUILDER ==================== */
function buildMarkdownCitations(div) {
  const rep = div.representative;
  const pd = getParliamentDirect(div);
  const ba = state.buildingApprovals?.by_division_key?.[div.key];
  const e = state.physicalEnergy?.by_division_key?.[div.key];
  const h = state.physicalHousing?.by_division_key?.[div.key];
  const hei = state.healthEnvIntegrity?.by_division_key?.[div.key];
  const v = state.directVotes?.by_division_key?.[div.key];

  const lines = [
    `## ${div.division} (${div.state}) — openabundance.au Universal Baseline Abundance Citations`,
    rep ? `- **Representative:** ${rep.name} (${rep.party}), entered ${rep.entered_house || "N/A"}` : "- Representative unavailable",
  ];

  if (rep) {
    const profileLinks = [
      pd?.aph_profile_url ? `[APH Parliamentary Handbook](${pd.aph_profile_url})` : null,
      pd?.interests_register_url ? `[Register of Members' Interests](${pd.interests_register_url})` : null,
      `[OpenAustralia](${rep.openaustralia_url})`,
      `[Right To Know FOIs](https://www.righttoknow.org.au/list/all?query=${encodeURIComponent(div.division)})`,
    ].filter(Boolean);
    lines.push(`- **Public Records:** ${profileLinks.join(" | ")}`);
  }

  const idx = computeOverallIndex(div.key);
  if (idx.score !== null) {
    const pSummary = INDEX_PILLARS.map((pl) => {
      const pv = idx.pillars[pl.id];
      return `${pl.short}: ${pv !== null && pv !== undefined ? `${fmtNum(pv, 1)}/100` : "N/A"}`;
    }).join(" | ");
    lines.push("");
    lines.push("### \"How Are We Doing?\" Physical Baseline Index (0–100)");
    lines.push(`- **Overall Index:** ${fmtNum(idx.score, 1)} / 100 (${idx.availablePillars}/5 pillars, clipped p5–p95 min-max across ABS, CER, AIHW, DSS & NPI — measures physical living conditions, not MP/party ratings)`);
    lines.push(`- **Pillar Breakdown:** ${pSummary}`);
  }

  if (ba) {
    lines.push("");
    lines.push("### New Housing Approvals (ABS Building Approvals BA_SA2, CC BY 4.0)");
    lines.push(
      `- **12-Month Approved Dwellings:** ${fmtNum(ba.dwellings_approved_12m, 0)} (${fmtNum(ba.houses_approved_12m, 0)} detached houses, ${fmtNum(ba.other_residential_approved_12m, 0)} townhouses/apartments; ${fmtNum(ba.higher_density_share_pct, 1)}% higher density)`
    );
    if (ba.approvals_per_1000_dwellings !== null && ba.approvals_per_1000_dwellings !== undefined) {
      lines.push(`- **Supply Rate:** ${fmtNum(ba.approvals_per_1000_dwellings, 1)} approvals per 1,000 dwellings`);
    }
    lines.push(`- **Source:** [ABS Data API BA_SA2](https://data.api.abs.gov.au/)`);
  }

  if (e) {
    const solarMw = Number(e.solar_kw_total || 0) / 1000;
    const battMwh = Number(e.battery_kwh_total || 0) / 1000;
    const solarPerDw = h?.total_dwellings ? `${(Number(e.solar_kw_total) / Number(h.total_dwellings)).toFixed(2)} kW/dwelling` : "N/A";
    const battPerDw = h?.total_dwellings ? `${((Number(e.battery_kwh_total || 0) * 1000) / Number(h.total_dwellings)).toFixed(0)} Wh/dwelling` : "N/A";
    lines.push("");
    lines.push("### Clean Energy Deployed (Clean Energy Regulator, CC BY 4.0)");
    lines.push(`- **Rooftop Solar PV:** ${solarMw.toFixed(1)} MW across ${fmtNum(e.solar_installs_total)} installations (${solarPerDw}; +${(Number(e.solar_recent_12m_kw || 0) / 1000).toFixed(1)} MW last 12m)`);
    lines.push(`- **Home Batteries:** ${battMwh.toFixed(2)} MWh across ${fmtNum(e.battery_installs_total)} installations (${battPerDw}; +${(Number(e.battery_recent_12m_kwh || 0) / 1000).toFixed(2)} MWh last 12m)`);
    lines.push(`- **Source:** [Clean Energy Regulator Postcode Data](https://cer.gov.au/markets/reports-and-data/small-scale-installation-postcode-data)`);
  }

  if (h) {
    lines.push("");
    lines.push("### Housing Reality (ABS Census 2021 CED Data API, CC BY 4.0)");
    if (h.census_2021_available === false) {
      lines.push("- Newly created 2025 division — no 2021 Census CED baseline.");
    } else {
      lines.push(`- **Total Dwellings:** ${fmtNum(h.total_dwellings)} | **Rented:** ${fmtNum(h.rented_pct, 1)}% | **Social & Public Housing:** ${fmtNum(h.social_housing_pct, 1)}%`);
      lines.push(`- **High-Rent Pressure (${h.high_rent_threshold || "$550+/week"}):** ${fmtNum(h.high_rent_pct, 1)}% | **High-Mortgage Pressure (${h.high_mortgage_threshold || "$3,000+/month"}):** ${fmtNum(h.high_mortgage_pct, 1)}%`);
    }
  }

  if (hei) {
    const hList = Array.isArray(hei.hospitals?.items) ? hei.hospitals.items : (Array.isArray(hei.hospitals) ? hei.hospitals : []);
    const epCnt = getEpbcCount(hei);
    const npCnt = getNpiCount(hei);
    lines.push("");
    lines.push("### Health & Environment (AIHW MyHospitals, EPBC Act, NPI — CC BY 4.0)");
    lines.push(`- **Mapped Public Hospitals:** ${hList.length} | **EPBC Referrals:** ${epCnt ?? 0} | **NPI Industrial Facilities:** ${npCnt ?? 0}`);
  }

  const dssDiv = state.equitySurvival?.dss_by_division?.by_division_key?.[div.key];
  const mobDiv = state.mobilityWaits?.by_division_key?.[div.key];

  if (dssDiv) {
    lines.push("");
    lines.push(`### Income Support & Rent Assistance (DSS ${state.equitySurvival?.dss_by_division?.quarter || "2026-09"}, CC BY 2.5 AU)`);
    lines.push(
      `- **Rent Assistance:** ${fmtNum(dssDiv.rent_assistance)} | **JobSeeker:** ${fmtNum(dssDiv.jobseeker)} | **DSP:** ${fmtNum(dssDiv.disability_support_pension)} | **Age Pension:** ${fmtNum(dssDiv.age_pension)}`
    );
  }

  if (mobDiv) {
    const cm = mobDiv.commute || {};
    const dis = mobDiv.disability || {};
    const sf = mobDiv.seifa || {};
    const wt = mobDiv.da_wait_times || {};
    lines.push("");
    lines.push("### Mobility, Disability, SEIFA & DA Wait Times (ABS CC BY 4.0 & State DA Portals)");
    const parts = [];
    if (cm.transit_and_active_pct !== undefined && cm.transit_and_active_pct !== null) parts.push(`**Active & Public Commute:** ${fmtNum(cm.transit_and_active_pct, 1)}%`);
    if (dis.need_assistance_pct !== undefined && dis.need_assistance_pct !== null) parts.push(`**Disability Core Need:** ${fmtNum(dis.need_assistance_pct, 1)}%`);
    const irsad = sf.irsad_score ?? sf.irsad ?? sf.irsad_mean;
    if (irsad !== undefined && irsad !== null) parts.push(`**SEIFA IRSAD:** ${fmtNum(irsad, 0)}`);
    if (wt.median_days !== undefined && wt.median_days !== null) parts.push(`**Median DA Approval Wait:** ${fmtNum(wt.median_days, 0)} days`);
    if (parts.length) lines.push(`- ${parts.join(" | ")}`);
  }

  if (v) {
    lines.push("");
    lines.push("### Direct 2026 House Roll-Call Votes (OpenAustralia / APH ParlParse XML)");
    lines.push(`- **Recorded Votes:** ${v.votes_recorded} (${v.aye_total} Aye, ${v.no_total} No; ${fmtNum(v.participation_pct, 1)}% participation across ${state.directVotes?.total_divisions || 199} divisions)`);
  }

  const aecByParty = state.moneyData?.aec?.by_party;
  const partyKey = matchAecPartyKey(rep?.party, aecByParty);
  if (partyKey && aecByParty?.[partyKey]) {
    const pInfo = aecByParty[partyKey];
    lines.push("");
    lines.push("### Political Finance, Procurement & Integrity Citations");
    lines.push(`- **AEC Disclosed Party Receipts (${partyKey}):** ${fmtAudExact(pInfo.total_disclosed_aud)} — [AEC Transparency Register](${pInfo.source_url || "https://transparency.aec.gov.au/"})`);
  }

  lines.push("");
  lines.push("_Sources & Licences: ABS Building Approvals BA_SA2, Census 2021 (Housing, Commute G62, Disability G18), SEIFA 2021 & ASGS 2025 (CC BY 4.0); Clean Energy Regulator SRES & NGER (CC BY 4.0); DSS Payment Demographics (CC BY 2.5 AU); WGEA Corporate Gender Pay Gaps (CC BY 3.0 AU); AIHW MyHospitals (CC BY 4.0); DCCEEW EPBC Act & NPI (CC BY 4.0); ATO Corporate Tax Transparency & OAIC FOI (CC BY 3.0 AU); Parliament of Australia (APH Handbook & Register of Interests); OpenAustralia XML (CC BY-NC-ND 3.0 AU / CC BY-SA 2.5 AU); AEC (CC BY 4.0); AusTender OCDS (CC BY 4.0); State/Council DA Portals & PlanningAlerts (CC BY 3.0 AU); Right To Know; OpenStreetMap (ODbL)._");
  return lines.join("\n");
}

function copyTextWithFeedback(btn, text, defaultLabel) {
  navigator.clipboard
    .writeText(text)
    .then(() => {
      btn.textContent = "Copied!";
      setTimeout(() => (btn.textContent = defaultLabel), 1600);
    })
    .catch(() => {
      btn.textContent = "Copy failed";
      setTimeout(() => (btn.textContent = defaultLabel), 1600);
    });
}

/* ==================== DRAWER SHELL ==================== */
function openDrawer(div) {
  const drawer = document.getElementById("drawer");
  drawer.classList.remove("hidden");
  const rep = div.representative;
  const pd = getParliamentDirect(div);
  const v = state.directVotes?.by_division_key?.[div.key];

  document.getElementById("drawer-state").textContent = `${div.state || "Australia"} · Federal Electoral Division`;
  document.getElementById("drawer-division").textContent = div.division;
  document.getElementById("drawer-rep-line").textContent = rep
    ? `${rep.name} — ${rep.party}`
    : "Representative data unavailable";

  const copyDivLinkBtn = document.getElementById("copy-division-link-btn");
  if (copyDivLinkBtn) {
    copyDivLinkBtn.onclick = () =>
      copyTextWithFeedback(
        copyDivLinkBtn,
        buildShareUrl({ division: div.key, tab: state.activeTab }),
        "Copy Link"
      );
  }

  const copyBtn = document.getElementById("copy-citations-btn");
  copyBtn.onclick = () => copyTextWithFeedback(copyBtn, buildMarkdownCitations(div), "Copy Citations (MD)");

  const metaEl = document.getElementById("drawer-meta");
  const rtkUrl = `https://www.righttoknow.org.au/list/all?query=${encodeURIComponent(div.division)}`;
  if (rep) {
    const aphLink = pd?.aph_profile_url
      ? `<a href="${escapeHtml(pd.aph_profile_url)}" target="_blank" rel="noopener">APH Profile ↗</a>`
      : "";
    const interestsUrl =
      pd?.interests_register_url ||
      "https://www.aph.gov.au/Senators_and_Members/Members/Register";
    const interestsLabel = pd?.interests_register_url
      ? `Register of Interests ↗${pd.interests_last_updated ? ` (${escapeHtml(pd.interests_last_updated)})` : ""}`
      : "Register of Interests (APH) ↗";
    const interestsBadge = `<a class="interest-pill" href="${escapeHtml(interestsUrl)}" target="_blank" rel="noopener">${interestsLabel}</a>`;

    const voteMeta = v
      ? `<span>2026 Roll-Call: <strong>${v.votes_recorded}/${state.directVotes?.total_divisions || 199} (${fmtNum(v.participation_pct, 1)}%)</strong></span>`
      : "";

    metaEl.innerHTML = `
      <div class="meta-row">
        <span>Entered House: <strong>${escapeHtml(rep.entered_house || pd?.service_start || "—")}</strong></span>
        ${voteMeta}
      </div>
      <div class="meta-row">
        ${interestsBadge}
        ${aphLink}
        <a href="${escapeHtml(rep.openaustralia_url)}" target="_blank" rel="noopener">OpenAustralia MP ↗</a>
        <a href="${rtkUrl}" target="_blank" rel="noopener">Right To Know FOIs ↗</a>
      </div>
    `;
  } else {
    metaEl.innerHTML = `<div class="meta-row"><a href="${rtkUrl}" target="_blank" rel="noopener">Search Right To Know FOIs ↗</a></div>`;
  }

  renderPhysicalTab(div);
  renderDirectVotesTab(div);
  renderHansardTab(div);
  renderMoneyTab(div);
  renderPlanningTab(div);
  decorateDrawerShareLinks();
}

/* ==================== TAB 1: PHYSICAL REALITY (DEFAULT) ==================== */
function renderPhysicalTab(div) {
  const el = document.getElementById("tab-physical");
  const rep = div.representative;
  const pd = getParliamentDirect(div);
  const ba = state.buildingApprovals?.by_division_key?.[div.key];
  const e = state.physicalEnergy?.by_division_key?.[div.key];
  const h = state.physicalHousing?.by_division_key?.[div.key];
  const hei = state.healthEnvIntegrity?.by_division_key?.[div.key];

  // 0) Overall "How Are We Doing?" 5-Pillar Physical Baseline Scorecard
  const idx = computeOverallIndex(div.key);
  let scorecardHtml = "";
  if (idx.score !== null) {
    const barsHtml = INDEX_PILLARS.map((pl) => {
      const pv = idx.pillars[pl.id];
      const hasVal = pv !== null && pv !== undefined;
      const col = pillarScoreColor(pv);
      return `
        <div class="scorecard-row" title="${escapeHtml(pl.label)} (${escapeHtml(pl.sources)})">
          <span class="scorecard-lbl">${escapeHtml(pl.short)} <span class="muted" style="font-weight:400">(${escapeHtml(pl.sources)})</span></span>
          <div class="scorecard-track">
            <div class="scorecard-fill" style="width:${hasVal ? Math.max(2, pv) : 0}%;background:${col}"></div>
          </div>
          <span class="scorecard-num" style="color:${hasVal ? col : "var(--muted)"}">${hasVal ? Math.round(pv) : "—"}</span>
        </div>
      `;
    }).join("");

    scorecardHtml = `
      <div class="physical-section-card" id="physical-scorecard" style="border-left:3px solid ${pillarScoreColor(idx.score)}">
        <div class="physical-section-head">
          <span class="physical-section-title">"How Are We Doing?" Scorecard</span>
          <span class="tag tag-cat">${idx.availablePillars}/5 pillars</span>
        </div>
        <div class="scorecard-hero">
          <div>
            <span class="scorecard-score" style="color:${pillarScoreColor(idx.score)}">${fmtNum(idx.score, 1)}</span>
            <span class="muted" style="font-size:12px"> / 100</span>
          </div>
          <span class="muted" style="font-size:10.5px;text-align:right">Composite of objective physical indicators<br/>(not a rating of individual MPs or parties)</span>
        </div>
        <div class="scorecard-bars">${barsHtml}</div>
      </div>
    `;
  }

  // 1) New Housing Supply (ABS Building Approvals BA_SA2)
  let baHtml = "";
  if (ba && ba.dwellings_approved_12m !== null && ba.dwellings_approved_12m !== undefined) {
    const rateTxt =
      ba.approvals_per_1000_dwellings !== null && ba.approvals_per_1000_dwellings !== undefined
        ? `${fmtNum(ba.approvals_per_1000_dwellings, 1)} / 1k`
        : "—";
    const hdTxt =
      ba.higher_density_share_pct !== null && ba.higher_density_share_pct !== undefined
        ? `${fmtNum(ba.higher_density_share_pct, 1)}%`
        : "—";
    baHtml = `
      <div class="physical-section-card">
        <div class="physical-section-head">
          <span class="physical-section-title">New Housing Supply (12m Approvals)</span>
          <span class="tag tag-cat">ABS BA_SA2 · CC BY 4.0</span>
        </div>
        <div class="physical-kpi-grid">
          <div class="physical-kpi">
            <div class="physical-kpi-val accent">${fmtNum(ba.dwellings_approved_12m, 0)}</div>
            <div class="physical-kpi-lbl">Dwellings Approved (12m)</div>
            <div class="physical-kpi-sub">Latest month: ${escapeHtml(ba.latest_month || state.buildingApprovals?.window?.latest_month || "—")}</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val accent">${rateTxt}</div>
            <div class="physical-kpi-lbl">Approvals per 1,000 Dwellings</div>
            <div class="physical-kpi-sub">${ba.sa2s_mapped ? `${fmtNum(ba.sa2s_mapped)} SA2 areas mapped` : "Proportional SA2 join"}</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val">${fmtNum(ba.houses_approved_12m, 0)}</div>
            <div class="physical-kpi-lbl">Detached Houses</div>
            <div class="physical-kpi-sub">Single-dwelling approvals</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val">${fmtNum(ba.other_residential_approved_12m, 0)}</div>
            <div class="physical-kpi-lbl">Townhouses &amp; Apartments</div>
            <div class="physical-kpi-sub">Higher-density share: ${hdTxt}</div>
          </div>
        </div>
        <div class="vote-meta">
          <span>ABS Rolling 12-Month Building Approvals</span>
          <a href="https://data.api.abs.gov.au/" target="_blank" rel="noopener">ABS Data API ↗</a>
        </div>
      </div>
    `;
  }

  // 2) Clean Energy Deployed (CER)
  let energyHtml = "";
  if (e && e.solar_kw_total !== null && e.solar_kw_total !== undefined) {
    const solarMw = Number(e.solar_kw_total) / 1000;
    const solar12mMw = Number(e.solar_recent_12m_kw || 0) / 1000;
    const battMwh = Number(e.battery_kwh_total || 0) / 1000;
    const batt12mMwh = Number(e.battery_recent_12m_kwh || 0) / 1000;
    const hasDw = h && h.census_2021_available !== false && Number(h.total_dwellings) > 0;
    const solarPerDw = hasDw ? `${fmtNum(Number(e.solar_kw_total) / Number(h.total_dwellings), 2)} kW` : "—";
    const battPerDw = hasDw ? `${fmtNum((Number(e.battery_kwh_total || 0) * 1000) / Number(h.total_dwellings), 0)} Wh` : "—";

    energyHtml = `
      <div class="physical-section-card">
        <div class="physical-section-head">
          <span class="physical-section-title">Clean Energy Deployed</span>
          <span class="tag tag-cat">CER · CC BY 4.0</span>
        </div>
        <div class="physical-kpi-grid">
          <div class="physical-kpi">
            <div class="physical-kpi-val accent">${fmtNum(solarMw, 1)} MW</div>
            <div class="physical-kpi-lbl">Total Rooftop Solar PV</div>
            <div class="physical-kpi-sub">${fmtNum(e.solar_installs_total)} installations</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val accent">${solarPerDw}</div>
            <div class="physical-kpi-lbl">Solar per Dwelling</div>
            <div class="physical-kpi-sub">12m growth: +${fmtNum(solar12mMw, 1)} MW</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val">${fmtNum(battMwh, 2)} MWh</div>
            <div class="physical-kpi-lbl">Home Battery Storage</div>
            <div class="physical-kpi-sub">${fmtNum(e.battery_installs_total)} installations</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val">${battPerDw}</div>
            <div class="physical-kpi-lbl">Battery per Dwelling</div>
            <div class="physical-kpi-sub">12m growth: +${fmtNum(batt12mMwh, 2)} MWh</div>
          </div>
        </div>
        <div class="vote-meta">
          <span>${e.postcodes_mapped ? `${fmtNum(e.postcodes_mapped)} postcodes mapped` : "Small-scale Renewable Energy Scheme"}</span>
          <a href="https://cer.gov.au/markets/reports-and-data/small-scale-installation-postcode-data" target="_blank" rel="noopener">Clean Energy Regulator Data ↗</a>
        </div>
      </div>
    `;
  }

  // 3) Housing Reality (ABS Census CED)
  let housingHtml = "";
  if (h && h.census_2021_available === false) {
    housingHtml = `
      <div class="physical-section-card">
        <div class="physical-section-head">
          <span class="physical-section-title">Housing Reality</span>
          <span class="tag">ABS Census 2021</span>
        </div>
        <p class="muted" style="margin:0">
          <strong>${escapeHtml(div.division)}</strong> is a newly created 2025 redistribution boundary with no direct 2021 Census CED baseline. Rather than estimating figures, this division is marked unavailable until 2026 Census CED releases.
        </p>
      </div>
    `;
  } else if (h && Number(h.total_dwellings) > 0) {
    housingHtml = `
      <div class="physical-section-card">
        <div class="physical-section-head">
          <span class="physical-section-title">Housing Reality</span>
          <span class="tag tag-cat">ABS Census CED · CC BY 4.0</span>
        </div>
        <div class="physical-kpi-grid">
          <div class="physical-kpi">
            <div class="physical-kpi-val">${fmtNum(h.total_dwellings)}</div>
            <div class="physical-kpi-lbl">Occupied Private Dwellings</div>
            <div class="physical-kpi-sub">Rented: ${fmtNum(h.rented_pct, 1)}% (${fmtNum(h.rented_dwellings)})</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val accent">${fmtNum(h.social_housing_pct, 1)}%</div>
            <div class="physical-kpi-lbl">Social &amp; Public Housing</div>
            <div class="physical-kpi-sub">${fmtNum(h.social_housing_dwellings)} dwellings</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val warn">${fmtNum(h.high_rent_pct, 1)}%</div>
            <div class="physical-kpi-lbl">High-Rent Households</div>
            <div class="physical-kpi-sub">${escapeHtml(h.high_rent_threshold || "$550+/week")} · ${fmtNum(h.high_rent_dwellings)} renters</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val warn">${fmtNum(h.high_mortgage_pct, 1)}%</div>
            <div class="physical-kpi-lbl">High-Mortgage Households</div>
            <div class="physical-kpi-sub">${escapeHtml(h.high_mortgage_threshold || "$3,000+/month")} · ${fmtNum(h.high_mortgage_dwellings)} mortgaged</div>
          </div>
        </div>
        <div class="vote-meta">
          <span>ABS Tables C21_G40_CED, C21_G38_CED, C21_G37_CED</span>
          <a href="https://data.api.abs.gov.au/" target="_blank" rel="noopener">ABS Data API ↗</a>
        </div>
      </div>
    `;
  }

  // 4) Local Public Hospitals (AIHW MyHospitals)
  let hospitalsHtml = "";
  if (hei && hei.hospitals) {
    const hObj = hei.hospitals;
    const hList = Array.isArray(hObj)
      ? hObj
      : (Array.isArray(hObj.hospitals) ? hObj.hospitals : (Array.isArray(hObj.items) ? hObj.items : []));
    const hCount = typeof hObj.count === "number" ? hObj.count : hList.length;

    hospitalsHtml = `
      <div class="physical-section-card">
        <div class="physical-section-head">
          <span class="physical-section-title">Local Public Hospitals (${fmtNum(hCount)})</span>
          <span class="tag tag-cat">AIHW MyHospitals · CC BY 4.0</span>
        </div>
        ${
          hList.length
            ? hList
                .slice(0, 6)
                .map((hosp) => {
                  const name = hosp.name || hosp.hospital_name || "Public Hospital";
                  const peer = hosp.lhn || hosp.peer_group || hosp.type || hosp.suburb || "";
                  const ed4hr =
                    hosp.ed_4hr_pct !== undefined && hosp.ed_4hr_pct !== null
                      ? `ED ≤4hr: ${fmtNum(hosp.ed_4hr_pct, 0)}%`
                      : "";
                  const edOnTime =
                    hosp.ed_seen_on_time_pct !== undefined && hosp.ed_seen_on_time_pct !== null
                      ? `Seen on time: ${fmtNum(hosp.ed_seen_on_time_pct, 0)}%`
                      : (hosp.ed_median_minutes !== undefined && hosp.ed_median_minutes !== null
                          ? `ED median: ${fmtNum(hosp.ed_median_minutes, 0)}m`
                          : "");
                  const surgMetric =
                    hosp.elective_median_wait_days !== undefined && hosp.elective_median_wait_days !== null
                      ? `Elective wait: ${fmtNum(hosp.elective_median_wait_days, 0)}d`
                      : "";
                  const perfLine = [ed4hr, edOnTime, surgMetric, peer].filter(Boolean).join(" · ");
                  const hUrl = hosp.myhospitals_url || "https://www.aihw.gov.au/reports-data/myhospitals";
                  return `
                    <div class="data-row">
                      <div>
                        <a href="${escapeHtml(hUrl)}" target="_blank" rel="noopener"><strong>${escapeHtml(name)}</strong> ↗</a>
                        ${perfLine ? `<div class="muted" style="font-size:10.5px">${escapeHtml(perfLine)}</div>` : ""}
                      </div>
                      ${hosp.reporting_period ? `<span class="tag">${escapeHtml(hosp.reporting_period)}</span>` : (hosp.postcode ? `<span class="tag">${escapeHtml(hosp.postcode)}</span>` : "")}
                    </div>
                  `;
                })
                .join("")
            : `<p class="muted" style="margin:0;font-size:11.5px">No public hospital campus is situated inside ${escapeHtml(div.division)}'s boundary (residents typically use neighbouring regional or metro hospitals).</p>`
        }
        <div class="vote-meta">
          <span>Australian Institute of Health and Welfare</span>
          <a href="https://www.aihw.gov.au/reports-data/myhospitals" target="_blank" rel="noopener">AIHW MyHospitals ↗</a>
        </div>
      </div>
    `;
  }

  // 5) Environment & Industry (EPBC Act Referrals + NPI Facilities)
  let envHtml = "";
  if (hei && (hei.epbc_referrals || hei.npi_facilities)) {
    const ep = hei.epbc_referrals || {};
    const epCount = getEpbcCount(hei) ?? 0;
    const epCats = ep.by_category || ep.category_counts || {};
    const epList = Array.isArray(ep.recent) ? ep.recent : (Array.isArray(ep.referrals) ? ep.referrals : (Array.isArray(ep.items) ? ep.items : []));

    const np = hei.npi_facilities || {};
    const npCount = getNpiCount(hei) ?? 0;
    const topInd = Array.isArray(np.top_industries) ? np.top_industries : [];
    const sampleFacs = Array.isArray(np.sample_facilities) ? np.sample_facilities : (Array.isArray(np.facilities) ? np.facilities : []);

    const epCatPills = Object.entries(epCats)
      .filter(([, v]) => Number(v) > 0)
      .sort((a, b) => Number(b[1]) - Number(a[1]))
      .map(([k, v]) => `<span class="tag tag-cat">${escapeHtml(k)}: ${v}</span>`)
      .join("");

    envHtml = `
      <div class="physical-section-card">
        <div class="physical-section-head">
          <span class="physical-section-title">Environment &amp; Industrial Footprint</span>
          <span class="tag tag-cat">EPBC &amp; NPI · CC BY 4.0</span>
        </div>
        <div class="physical-kpi-grid">
          <div class="physical-kpi">
            <div class="physical-kpi-val">${fmtNum(epCount)}</div>
            <div class="physical-kpi-lbl">EPBC Act Referrals</div>
            <div class="physical-kpi-sub">Federal environmental assessments</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val">${fmtNum(npCount)}</div>
            <div class="physical-kpi-lbl">NPI Reporting Facilities</div>
            <div class="physical-kpi-sub">National Pollutant Inventory</div>
          </div>
        </div>
        ${epCatPills ? `<div class="pill-row">${epCatPills}</div>` : ""}
        ${
          epList.length
            ? `<div style="margin-bottom:8px">
                 <div class="muted" style="font-size:10.5px;margin-bottom:4px">Recent EPBC Referrals:</div>
                 ${epList
                   .slice(0, 4)
                   .map((r) => `
                     <div class="data-row">
                       <div>
                         <strong>${escapeHtml(r.name || r.title || r.reference_number || "EPBC Referral")}</strong>
                         <div class="muted" style="font-size:10.5px">${escapeHtml([r.category, r.stage || r.status, r.year || r.date].filter(Boolean).join(" · "))}</div>
                       </div>
                       ${(r.portal_url || r.url) ? `<a href="${escapeHtml(r.portal_url || r.url)}" target="_blank" rel="noopener">EPBC ↗</a>` : ""}
                     </div>
                   `)
                   .join("")}
               </div>`
            : ""
        }
        ${
          topInd.length
            ? `<div style="margin-bottom:6px">
                 <div class="muted" style="font-size:10.5px;margin-bottom:4px">Top NPI Industries:</div>
                 <div class="role-list">${topInd
                   .slice(0, 5)
                   .map((ind) => {
                     const lbl = typeof ind === "string" ? ind : `${ind.industry || ind.name} (${ind.count})`;
                     return `<span class="role-chip">${escapeHtml(lbl)}</span>`;
                   })
                   .join("")}</div>
               </div>`
            : ""
        }
        ${
          sampleFacs.length
            ? `<div>
                 <div class="muted" style="font-size:10.5px;margin-bottom:4px">Sample NPI Facilities:</div>
                 ${sampleFacs
                   .slice(0, 3)
                   .map((f) => `
                     <div class="data-row">
                       <span><strong>${escapeHtml(f.facility_name || f.name || "Facility")}</strong>${f.industry ? ` <span class="muted">(${escapeHtml(f.industry)})</span>` : ""}</span>
                       ${f.abn ? `<span class="muted" style="font-size:10px">ABN ${escapeHtml(f.abn)}</span>` : ""}
                     </div>
                   `)
                   .join("")}
               </div>`
            : ""
        }
        <div class="vote-meta">
          <span>Dept. of Climate Change, Energy, Environment &amp; Water</span>
          <span class="vote-links">
            <a href="https://epbcpublicportal.environment.gov.au/" target="_blank" rel="noopener">EPBC Portal ↗</a>
            <a href="https://www.dcceew.gov.au/environment/protection/npi" target="_blank" rel="noopener">NPI ↗</a>
          </span>
        </div>
      </div>
    `;
  }

  // 5b) DSS Income Support & Rent Assistance (Sept 2026) + Mobility / Disability / SEIFA / DA Waits
  const dssDiv = state.equitySurvival?.dss_by_division?.by_division_key?.[div.key];
  let dssHtml = "";
  if (dssDiv) {
    const qtr = state.equitySurvival?.dss_by_division?.quarter || "2026-09";
    dssHtml = `
      <div class="physical-section-card">
        <div class="physical-section-head">
          <span class="physical-section-title">Income Support &amp; Rent Assistance</span>
          <span class="tag tag-cat">DSS ${escapeHtml(qtr)} · CC BY 2.5 AU</span>
        </div>
        <div class="physical-kpi-grid">
          <div class="physical-kpi">
            <div class="physical-kpi-val warn">${fmtNum(dssDiv.rent_assistance)}</div>
            <div class="physical-kpi-lbl">Commonwealth Rent Assistance</div>
            <div class="physical-kpi-sub">Recipients in division</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val">${fmtNum(dssDiv.jobseeker)}</div>
            <div class="physical-kpi-lbl">JobSeeker Payment</div>
            <div class="physical-kpi-sub">Youth Allowance: ${fmtNum(dssDiv.youth_allowance)}</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val">${fmtNum(dssDiv.disability_support_pension)}</div>
            <div class="physical-kpi-lbl">Disability Support Pension</div>
            <div class="physical-kpi-sub">Carer Payment: ${fmtNum(dssDiv.carer_payment)}</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val">${fmtNum(dssDiv.age_pension)}</div>
            <div class="physical-kpi-lbl">Age Pension</div>
            <div class="physical-kpi-sub">Parenting Single: ${fmtNum(dssDiv.parenting_payment_single)}</div>
          </div>
        </div>
        <div class="vote-meta">
          <span>Dept. of Social Services Payment Demographics (${escapeHtml(qtr)})</span>
          <a href="https://data.gov.au/dataset/ds-dga-cff2ae8a-55e4-47db-a66d-e177fe0ac6a0" target="_blank" rel="noopener">DSS Dataset ↗</a>
        </div>
      </div>
    `;
  }

  const mobDiv = state.mobilityWaits?.by_division_key?.[div.key];
  let mobHtml = "";
  if (mobDiv && (mobDiv.commute || mobDiv.disability || mobDiv.seifa || mobDiv.da_wait_times)) {
    const cm = mobDiv.commute || {};
    const dis = mobDiv.disability || {};
    const sf = mobDiv.seifa || {};
    const wt = mobDiv.da_wait_times || {};
    const irsad = sf.irsad_score ?? sf.irsad ?? sf.irsad_mean;
    const irsd = sf.irsd_score ?? sf.irsd ?? sf.irsd_mean;
    const hasWait = wt && wt.median_days !== null && wt.median_days !== undefined;

    mobHtml = `
      <div class="physical-section-card">
        <div class="physical-section-head">
          <span class="physical-section-title">Mobility, Disability, SEIFA &amp; DA Waits</span>
          <span class="tag tag-cat">ABS &amp; Portals · CC BY 4.0</span>
        </div>
        <div class="physical-kpi-grid">
          <div class="physical-kpi">
            <div class="physical-kpi-val accent">${cm.transit_and_active_pct !== null && cm.transit_and_active_pct !== undefined ? `${fmtNum(cm.transit_and_active_pct, 1)}%` : "—"}</div>
            <div class="physical-kpi-lbl">Active &amp; Public Commute</div>
            <div class="physical-kpi-sub">Transit ${fmtNum(cm.public_transit_pct, 1)}% · Walk/Bike ${fmtNum(cm.active_transport_pct, 1)}% · Car ${fmtNum(cm.car_pct, 1)}%</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val">${dis.need_assistance_pct !== null && dis.need_assistance_pct !== undefined ? `${fmtNum(dis.need_assistance_pct, 1)}%` : "—"}</div>
            <div class="physical-kpi-lbl">Disability Core Need</div>
            <div class="physical-kpi-sub">${fmtNum(dis.need_assistance_count)} residents needing assistance</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val">${irsad !== null && irsad !== undefined ? fmtNum(irsad, 0) : "—"}</div>
            <div class="physical-kpi-lbl">ABS SEIFA IRSAD Score</div>
            <div class="physical-kpi-sub">AU mean 1,000${irsd !== null && irsd !== undefined ? ` · IRSD ${fmtNum(irsd, 0)}` : ""}</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val ${hasWait ? "warn" : ""}">${hasWait ? `${fmtNum(wt.median_days, 0)} days` : "—"}</div>
            <div class="physical-kpi-lbl">DA Median Approval Wait</div>
            <div class="physical-kpi-sub">${hasWait ? `P90: ${fmtNum(wt.p90_days, 0)}d (${fmtNum(wt.determined_count ?? wt.sample_count ?? wt.count)} determined DAs)` : "NSW & Brisbane determined DAs"}</div>
          </div>
        </div>
        <div class="vote-meta">
          <span>ABS C21_G62_CED, C21_G18_CED, SEIFA 2021${hasWait ? ` · ${escapeHtml(wt.source || "Direct DA Portal")}` : ""}</span>
          <a href="https://data.api.abs.gov.au/" target="_blank" rel="noopener">ABS Data API ↗</a>
        </div>
      </div>
    `;
  }

  // 6) Representative & Accountability Links (APH Handbook + Register of Interests)
  const ministries = Array.isArray(pd?.ministries) ? pd.ministries.filter(Boolean) : [];
  const shadowMinistries = Array.isArray(pd?.shadow_ministries) ? pd.shadow_ministries.filter(Boolean) : [];
  const positions = Array.isArray(pd?.parliamentary_positions) ? pd.parliamentary_positions.filter(Boolean) : [];
  const committees = Array.isArray(pd?.committees) ? pd.committees.filter(Boolean) : [];
  const renderChips = (arr, limit = 6) =>
    arr
      .slice(0, limit)
      .map((x) => `<span class="role-chip">${escapeHtml(typeof x === "string" ? x : x.title || x.name || JSON.stringify(x))}</span>`)
      .join("") + (arr.length > limit ? `<span class="role-chip">+${arr.length - limit} more</span>` : "");

  const rtkUrl = `https://www.righttoknow.org.au/list/all?query=${encodeURIComponent(div.division)}`;
  const interestsUrl = pd?.interests_register_url || "https://www.aph.gov.au/Senators_and_Members/Members/Register";

  const repHtml = `
    <div class="physical-section-card">
      <div class="physical-section-head">
        <span class="physical-section-title">Representative &amp; Public Accountability</span>
        <span class="tag">APH Handbook</span>
      </div>
      ${
        rep
          ? `
        <div class="data-row">
          <span>Sitting Member</span>
          <strong>${escapeHtml(rep.name)} (${escapeHtml(rep.party)})</strong>
        </div>
        <div class="data-row">
          <span>Parliamentary Profile</span>
          <a href="${escapeHtml(pd?.aph_profile_url || "https://www.aph.gov.au/Senators_and_Members")}" target="_blank" rel="noopener">Official APH Handbook ↗</a>
        </div>
        <div class="data-row">
          <span>Financial &amp; Pecuniary Interests</span>
          <a href="${escapeHtml(interestsUrl)}" target="_blank" rel="noopener">Register of Members' Interests ↗</a>
        </div>
        <div class="data-row">
          <span>Speeches &amp; Freedom of Information</span>
          <span class="vote-links">
            <a href="${escapeHtml(rep.openaustralia_url)}" target="_blank" rel="noopener">OpenAustralia ↗</a>
            <a href="${rtkUrl}" target="_blank" rel="noopener">Right To Know FOIs ↗</a>
          </span>
        </div>
        ${ministries.length ? `<div style="margin-top:8px"><span class="muted" style="font-size:10.5px">Ministries / Portfolios:</span><div class="role-list">${renderChips(ministries)}</div></div>` : ""}
        ${shadowMinistries.length ? `<div style="margin-top:6px"><span class="muted" style="font-size:10.5px">Shadow Portfolios:</span><div class="role-list">${renderChips(shadowMinistries)}</div></div>` : ""}
        ${positions.length ? `<div style="margin-top:6px"><span class="muted" style="font-size:10.5px">Parliamentary Positions:</span><div class="role-list">${renderChips(positions)}</div></div>` : ""}
        ${committees.length ? `<div style="margin-top:6px"><span class="muted" style="font-size:10.5px">Committees (${committees.length}):</span><div class="role-list">${renderChips(committees)}</div></div>` : ""}
        ${
          rep.tvfy_url
            ? `<div class="quiet-ref">External reference: <a href="${escapeHtml(rep.tvfy_url)}" target="_blank" rel="noopener">They Vote For You profile ↗</a> (external policy summaries — not used as a score on this site).</div>`
            : ""
        }
      `
          : `<p class="muted" style="margin:0">No sitting MP matched for this division.</p>`
      }
    </div>
  `;

  el.innerHTML = scorecardHtml + baHtml + energyHtml + housingHtml + dssHtml + mobHtml + hospitalsHtml + envHtml + repHtml;
}

/* ==================== TAB 2: DIRECT 2026 HOUSE VOTES (RAW PARLPARSE XML) ==================== */
function renderDirectVotesTab(div, activeTopic = "all") {
  const el = document.getElementById("tab-votes");
  const dv = state.directVotes;

  if (!dv || dv.available === false || !dv.by_division_key) {
    el.innerHTML = `
      <div class="notice notice-warn">
        <strong>Direct 2026 House roll-call dataset not loaded yet.</strong> Run <code>pipeline/build_direct_votes.py</code>.
      </div>
    `;
    return;
  }

  const record = dv.by_division_key[div.key];
  if (!record) {
    el.innerHTML = `<p class="muted">No 2026 House roll-call record matched for ${escapeHtml(div.division)}.</p>`;
    return;
  }

  const win = dv.window || {};
  const winStr = win.earliest_date && win.latest_date ? `${win.earliest_date} to ${win.latest_date}` : "2026 sitting window";
  const allVotes = Array.isArray(record.recent_votes) ? record.recent_votes : [];
  const topicSummary = record.topic_summary || {};
  const topicOrder = ["all", "housing", "energy_climate", "health_education", "transparency_integrity", "economy_cost_of_living", "other"];

  const filteredVotes = activeTopic === "all"
    ? allVotes
    : allVotes.filter((v) => v.topic === activeTopic);

  const topicChipsHtml = topicOrder
    .map((tid) => {
      const label = TOPIC_LABELS[tid] || tid;
      const count = tid === "all" ? allVotes.length : (topicSummary[tid]?.total ?? allVotes.filter((v) => v.topic === tid).length);
      return `<button class="chip ${activeTopic === tid ? "active" : ""}" data-vote-topic="${escapeHtml(tid)}">${escapeHtml(label)} (${count})</button>`;
    })
    .join("");

  const rulesObj = dv.topic_rules?.keywords_by_topic || dv.topic_rules || {};
  const rulesEntries = Object.entries(rulesObj).filter(([, v]) => Array.isArray(v));
  const rulesHtml = rulesEntries.length
    ? `
      <details class="topic-rules-box">
        <summary>Inspect transparent heading keyword rules (${rulesEntries.length} topics)</summary>
        <div class="topic-rules-list">
          ${rulesEntries
            .map(([k, kws]) => `<div><strong>${escapeHtml(TOPIC_LABELS[k] || k)}:</strong> ${escapeHtml(kws.join(", "))}</div>`)
            .join("")}
        </div>
      </details>
    `
    : "";

  const votesListHtml = filteredVotes.length
    ? filteredVotes
        .map((v) => {
          const isAye = String(v.vote || "").toLowerCase().startsWith("aye");
          const pillClass = isAye ? "vote-pill-aye" : "vote-pill-no";
          const voteLabel = isAye ? "Aye" : (v.vote ? String(v.vote).charAt(0).toUpperCase() + String(v.vote).slice(1) : "Recorded");
          const oaUrl = v.openaustralia_url || (v.date ? `https://www.openaustralia.org.au/debates/?d=${v.date}` : "https://www.openaustralia.org.au/");
          return `
            <div class="vote-card">
              <div class="vote-card-top">
                <div class="vote-card-title">${escapeHtml(v.heading || "House Division")}</div>
                <span class="${pillClass}">${escapeHtml(voteLabel)}</span>
              </div>
              <div class="vote-meta">
                <span>${escapeHtml(v.date || "")} · <span class="tag">${escapeHtml(TOPIC_LABELS[v.topic] || v.topic || "Other")}</span> · House Ayes: ${v.aye_count ?? "—"} / Noes: ${v.no_count ?? "—"}</span>
                <a href="${escapeHtml(oaUrl)}" target="_blank" rel="noopener">OpenAustralia division ↗</a>
              </div>
            </div>
          `;
        })
        .join("")
    : `<p class="muted">No recorded votes in this topic within the ${allVotes.length} recent votes shown for ${escapeHtml(record.speaker_name || div.representative?.name || "this MP")}.</p>`;

  // Build "2026 House Attention vs. Bills" audit card from parliament_attention.json
  let attentionHtml = "";
  const pa = state.parliamentAttention;
  if (pa && pa.available !== false && Array.isArray(pa.domain_summary) && pa.domain_summary.length) {
    const maxPct = Math.max(
      1,
      ...pa.domain_summary.map((d) => Math.max(Number(d.speech_pct || 0), Number(d.division_pct || 0)))
    );
    const mpAttn = pa.by_division_key?.[div.key];
    const findings = Array.isArray(pa.headline_findings) ? pa.headline_findings : [];

    const rowsHtml = pa.domain_summary
      .map((d) => {
        const sp = Number(d.speech_pct || 0);
        const dp = Number(d.division_pct || 0);
        const spW = Math.min(100, (sp / maxPct) * 100);
        const dpW = Math.min(100, (dp / maxPct) * 100);
        return `
          <div class="attention-row" title="${escapeHtml(d.label)}: ${d.speech_count} speeches (${sp.toFixed(1)}%) vs ${d.division_count} divisions (${dp.toFixed(1)}%)">
            <span class="attention-label">${escapeHtml(d.label)}</span>
            <div class="attention-bars">
              <div class="attn-track"><div class="attn-fill-speech" style="width:${spW.toFixed(1)}%"></div></div>
              <div class="attn-track"><div class="attn-fill-div" style="width:${dpW.toFixed(1)}%"></div></div>
            </div>
            <span class="attention-nums">${sp.toFixed(1)}% / ${dp.toFixed(1)}%</span>
          </div>
        `;
      })
      .join("");

    let mpAttnHtml = "";
    if (mpAttn) {
      if (Number(mpAttn.speech_count) > 0) {
        const topDoms = Array.isArray(mpAttn.top_domains) ? mpAttn.top_domains : [];
        const domChips = topDoms
          .slice(0, 5)
          .map((td) => {
            const lbl = typeof td === "string" ? td : `${td.label || td.id}: ${td.speeches} (${fmtNum(td.pct, 0)}%)`;
            return `<span class="role-chip">${escapeHtml(lbl)}</span>`;
          })
          .join("");
        mpAttnHtml = `
          <div style="margin-top:8px;padding-top:7px;border-top:1px solid var(--border-light)">
            <div style="font-size:11px;margin-bottom:4px">
              <strong>${escapeHtml(mpAttn.speaker_name || record.speaker_name || "Sitting MP")} in 2026:</strong>
              ${fmtNum(mpAttn.speech_count)} floor speeches · <strong>${fmtNum(mpAttn.any_physical_kpi_pct, 1)}%</strong> mentioning physical KPIs
            </div>
            ${domChips ? `<div class="role-list">${domChips}</div>` : ""}
          </div>
        `;
      } else {
        mpAttnHtml = `
          <div style="margin-top:8px;padding-top:7px;border-top:1px solid var(--border-light);font-size:11px" class="muted">
            <strong>${escapeHtml(mpAttn.speaker_name || record.speaker_name || "Sitting MP")}:</strong> 0 recorded floor speeches in this 40-day sitting window (e.g. Presiding Officer / Deputy Speaker role).
          </div>
        `;
      }
    }

    attentionHtml = `
      <div class="physical-section-card" style="margin-bottom:10px">
        <div class="physical-section-head">
          <span class="physical-section-title">2026 House Attention vs. Bills</span>
          <span class="tag tag-cat">${fmtNum(pa.window?.total_speeches)} speeches · ${fmtNum(pa.window?.total_divisions)} divisions</span>
        </div>
        <div class="attention-legend">
          <span><span class="attn-dot" style="background:var(--accent)"></span>% of Floor Speeches</span>
          <span><span class="attn-dot" style="background:var(--amber)"></span>% of House Divisions</span>
        </div>
        <div class="attention-table">${rowsHtml}</div>
        ${
          findings.length
            ? `<div class="evidence-debate" style="margin-top:6px;margin-bottom:0">
                 <strong>${escapeHtml(findings[0].title || "Key Finding")}:</strong> ${escapeHtml(findings[0].summary || findings[0].metric_label || "")}
               </div>`
            : ""
        }
        ${mpAttnHtml}
      </div>
    `;
  }

  el.innerHTML = `
    <div class="notice">
      Raw 2026 House of Representatives roll-call votes extracted directly from official
      <strong>OpenAustralia / APH ParlParse XML</strong> (${escapeHtml(winStr)}, ${dv.total_divisions || 199} divisions). Zero editorial weighting — inspect each bill heading and Aye/No vote directly.
    </div>
    ${attentionHtml}
    <div class="money-kpi-grid">
      <div class="money-kpi">
        <div class="money-kpi-val">${fmtNum(record.votes_recorded)} / ${fmtNum(dv.total_divisions)}</div>
        <div class="money-kpi-lbl">Votes Recorded (${fmtNum(record.participation_pct, 1)}%)</div>
      </div>
      <div class="money-kpi">
        <div class="money-kpi-val" style="color:var(--green)">${fmtNum(record.aye_total)}</div>
        <div class="money-kpi-lbl">Aye Votes</div>
      </div>
      <div class="money-kpi">
        <div class="money-kpi-val" style="color:var(--red)">${fmtNum(record.no_total)}</div>
        <div class="money-kpi-lbl">No Votes</div>
      </div>
    </div>
    <div class="pill-row">${topicChipsHtml}</div>
    ${rulesHtml}
    <div class="section-label">Recorded Roll-Call Divisions — ${escapeHtml(TOPIC_LABELS[activeTopic] || activeTopic)} (${filteredVotes.length})</div>
    ${votesListHtml}
  `;

  el.querySelectorAll("[data-vote-topic]").forEach((btn) => {
    btn.addEventListener("click", () => {
      renderDirectVotesTab(div, btn.dataset.voteTopic);
    });
  });
}

/* ==================== TAB 3: HANSARD SPEECHES (LOCAL SQLITE FTS5 FIRST) ==================== */
function renderSpeechCard(s) {
  const posTags = (s.lexicon_matches?.supply_and_investment || [])
    .map((t) => `<span class="tag tag-pos">${escapeHtml(t)}</span>`)
    .join("");
  const negTags = (s.lexicon_matches?.constraint_and_caution || [])
    .map((t) => `<span class="tag tag-neg">${escapeHtml(t)}</span>`)
    .join("");

  return `
    <div class="speech-card">
      <div class="vote-card-top">
        <strong>${escapeHtml(s.heading || "Parliamentary Debate")}</strong>
        <span class="muted">${escapeHtml(s.date || "")}</span>
      </div>
      ${s.speaker_name ? `<div class="muted" style="font-size:11px;margin-top:2px">Speaker: <strong>${escapeHtml(s.speaker_name)}</strong></div>` : ""}
      <p style="margin:6px 0;line-height:1.48;color:#181a1b">"${escapeHtml(s.excerpt || "")}"</p>
      ${posTags || negTags ? `<div class="pill-row" style="margin-bottom:6px">${posTags}${negTags}</div>` : ""}
      <div class="vote-links">
        <a href="${escapeHtml(s.openaustralia_url || s.source_url || "https://www.openaustralia.org.au/")}" target="_blank" rel="noopener">OpenAustralia transcript ↗</a>
        ${s.parlinfo_url ? `<a href="${escapeHtml(s.parlinfo_url)}" target="_blank" rel="noopener">APH ParlInfo ↗</a>` : ""}
      </div>
    </div>
  `;
}

function renderHansardTab(div) {
  const el = document.getElementById("tab-hansard");
  const rep = div.representative;
  if (!rep) {
    el.innerHTML = `<p class="muted">No representative matched.</p>`;
    return;
  }

  const defaultQuery = state.hansardQuery || "housing";
  let currentScope = "auto";

  el.innerHTML = `
    <div class="notice">
      Queries local <strong>SQLite FTS5 Hansard index</strong> built directly from OpenAustralia bulk XML
      (© Commonwealth of Australia, CC BY-NC-ND 3.0 AU) — instant search with transparent keyword tags and direct links to OpenAustralia &amp; APH ParlInfo.
    </div>
    <form class="inline-form" id="hansard-form">
      <input id="hansard-query" type="text" value="${escapeHtml(defaultQuery)}" placeholder="Search Hansard speeches..." />
      <button type="submit" class="primary-btn">Search FTS5</button>
    </form>
    <div class="pill-row">
      <button class="chip" data-hq="housing">housing</button>
      <button class="chip" data-hq="energy">energy</button>
      <button class="chip" data-hq="solar">solar</button>
      <button class="chip" data-hq="medicare">medicare</button>
      <button class="chip" data-hq="transparency">transparency</button>
      <button class="chip" data-hq="infrastructure">infrastructure</button>
      <button class="chip" data-hq="water">water</button>
    </div>
    <div class="pill-row" id="hansard-scope-row">
      <button class="chip active" data-hscope="auto">MP + House</button>
      <button class="chip" data-hscope="mp">${escapeHtml(rep.name)} Only</button>
      <button class="chip" data-hscope="house">All House Debates</button>
      <button class="chip" id="live-oa-fallback-btn" title="Query OpenAustralia live API as fallback">Live OpenAustralia Search</button>
    </div>
    <div id="hansard-results"><p class="muted">Loading local Hansard FTS5 results...</p></div>
  `;

  const loadLocalFts = async (q, scope = currentScope) => {
    state.hansardQuery = q;
    if (state.activeTab === "hansard") syncUrlState();
    const out = document.getElementById("hansard-results");
    out.innerHTML = `<p class="muted">Searching local SQLite FTS5 index for "${escapeHtml(q)}"...</p>`;
    try {
      const url = `/api/hansard_fts?q=${encodeURIComponent(q)}&person_id=${encodeURIComponent(rep.person_id)}&speaker=${encodeURIComponent(rep.name)}&scope=${encodeURIComponent(scope)}`;
      const resp = await fetch(url);
      const data = await resp.json();

      const meta = data.meta || {};
      const metaBadges = data.available
        ? `<div class="pill-row" style="margin-bottom:8px">
             <span class="tag tag-pos">Local FTS5 Ready</span>
             ${meta.sitting_days_indexed ? `<span class="tag tag-cat">${escapeHtml(meta.sitting_days_indexed)} sitting days</span>` : ""}
             ${meta.speech_count ? `<span class="tag">${Number(meta.speech_count).toLocaleString("en-AU")} speeches indexed</span>` : ""}
             ${meta.earliest_date && meta.latest_date ? `<span class="tag">${escapeHtml(meta.earliest_date)} → ${escapeHtml(meta.latest_date)}</span>` : ""}
           </div>`
        : "";

      let html = `
        ${metaBadges}
        <div class="pill-row" style="margin-bottom:10px">
          <a class="chip" style="text-decoration:none" href="${escapeHtml(data.oa_mp_url)}" target="_blank" rel="noopener">All ${escapeHtml(rep.name)} Speeches (OpenAustralia) ↗</a>
          <a class="chip" style="text-decoration:none" href="${escapeHtml(data.oa_search_url)}" target="_blank" rel="noopener">Search "${escapeHtml(q)}" on OpenAustralia ↗</a>
        </div>
      `;

      if (data.note) {
        html += `<div class="notice notice-warn">${escapeHtml(data.note)}</div>`;
      }

      if (data.mp_speeches?.length && scope !== "house") {
        const mpLabel = data.mp_speeches[0]?.scope === "mp_recent"
          ? `Recent Speeches by ${escapeHtml(rep.name)} (Local FTS5)`
          : `Speeches by ${escapeHtml(rep.name)} Matching "${escapeHtml(q)}"`;
        html += `<div class="section-label">${mpLabel} (${data.mp_speeches.length})</div>`;
        html += data.mp_speeches.map(renderSpeechCard).join("");
      }

      if (data.house_speeches?.length && scope !== "mp") {
        html += `<div class="section-label" style="margin-top:10px">House of Representatives Debates Matching "${escapeHtml(q)}" (${data.house_speeches.length})</div>`;
        html += data.house_speeches.map(renderSpeechCard).join("");
      }

      if (!data.mp_speeches?.length && !data.house_speeches?.length) {
        html += `<p class="muted">No matching speeches found in local FTS5 for "${escapeHtml(q)}". Try another keyword or click <strong>Live OpenAustralia Search</strong>.</p>`;
      }

      html += `<p class="muted" style="font-size:10.5px;margin-top:10px">${escapeHtml(data.license || "")}</p>`;
      out.innerHTML = html;
      state.hansardLoadedFor = div.key;
    } catch (err) {
      out.innerHTML = `<p class="muted">Local FTS5 request failed: ${escapeHtml(err.message)}</p>`;
    }
  };

  const loadLiveFallback = async (q) => {
    const out = document.getElementById("hansard-results");
    out.innerHTML = `<p class="muted">Querying live OpenAustralia API for "${escapeHtml(q)}"...</p>`;
    try {
      const resp = await fetch(
        `/api/hansard?person_id=${encodeURIComponent(rep.person_id)}&query=${encodeURIComponent(q)}`
      );
      const data = await resp.json();
      let html = `
        <div class="pill-row" style="margin-bottom:10px">
          <a class="chip" style="text-decoration:none" href="${escapeHtml(data.oa_mp_url)}" target="_blank" rel="noopener">All ${escapeHtml(rep.name)} Speeches ↗</a>
          <a class="chip" style="text-decoration:none" href="${escapeHtml(data.oa_search_url)}" target="_blank" rel="noopener">OpenAustralia Live Search ↗</a>
        </div>
      `;
      if (data.upstream_note) {
        html += `<div class="notice notice-warn">${escapeHtml(data.upstream_note)}</div>`;
      }
      if (data.speeches?.length) {
        html += `<div class="section-label" style="margin-top:10px">Live OpenAustralia Speeches</div>`;
        html += data.speeches.map(renderSpeechCard).join("");
      } else {
        html += `<p class="muted">No live speeches returned for "${escapeHtml(q)}".</p>`;
      }
      html += `<p class="muted" style="font-size:10.5px;margin-top:10px">${escapeHtml(data.license || "")}</p>`;
      out.innerHTML = html;
    } catch (err) {
      out.innerHTML = `<p class="muted">Live OpenAustralia query failed: ${escapeHtml(err.message)}</p>`;
    }
  };

  el._triggerLoad = () => loadLocalFts(document.getElementById("hansard-query").value.trim(), currentScope);

  document.getElementById("hansard-form").addEventListener("submit", (e) => {
    e.preventDefault();
    loadLocalFts(document.getElementById("hansard-query").value.trim(), currentScope);
  });

  el.querySelectorAll("[data-hq]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById("hansard-query").value = btn.dataset.hq;
      loadLocalFts(btn.dataset.hq, currentScope);
    });
  });

  el.querySelectorAll("[data-hscope]").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentScope = btn.dataset.hscope;
      el.querySelectorAll("[data-hscope]").forEach((b) => b.classList.toggle("active", b === btn));
      loadLocalFts(document.getElementById("hansard-query").value.trim(), currentScope);
    });
  });

  document.getElementById("live-oa-fallback-btn").addEventListener("click", () => {
    loadLiveFallback(document.getElementById("hansard-query").value.trim() || "housing");
  });

  if (state.activeTab === "hansard") {
    loadLocalFts(defaultQuery, currentScope);
  }
}

/* ==================== TAB 4: MONEY & INTEGRITY (AEC + AUSTENDER + ATO + OAIC) ==================== */
function renderMoneyTab(div, overridePartyKey = null) {
  const el = document.getElementById("tab-money");
  const mdata = state.moneyData;
  const ato = state.healthEnvIntegrity?.ato_tax_transparency;
  const oaic = state.healthEnvIntegrity?.oaic_foi;

  if ((!mdata || mdata.available === false) && !ato && !oaic) {
    el.innerHTML = `<div class="notice notice-warn">Financial and integrity datasets are not loaded yet.</div>`;
    return;
  }

  const rep = div.representative;
  const aec = mdata?.aec || {};
  const byParty = aec.by_party || {};
  const partyKeys = Object.keys(byParty);
  const matchedPartyKey = overridePartyKey || matchAecPartyKey(rep?.party, byParty);
  const partyInfo = matchedPartyKey ? byParty[matchedPartyKey] : null;
  const fyList = Array.isArray(aec.financial_years) ? aec.financial_years.join(", ") : (aec.financial_years || "Latest returns");

  const partySelectorHtml = partyKeys.length
    ? `<div class="pill-row" style="margin-bottom:10px">
         ${partyKeys
           .slice(0, 7)
           .map(
             (k) =>
               `<button class="chip ${k === matchedPartyKey ? "active" : ""}" data-money-party="${escapeHtml(k)}">${escapeHtml(k)}</button>`
           )
           .join("")}
       </div>`
    : "";

  // 1) AEC Disclosed Political Finance
  let aecHtml = `
    <div class="section-label">AEC Disclosed Political Finance (CC BY 4.0)</div>
    ${partySelectorHtml}
  `;

  if (partyInfo) {
    const branches = partyInfo.state_branches || {};
    const branchEntries = Array.isArray(branches)
      ? branches.map((b) => ({
          name: b.branch_name || b.branch || b.name || b.state || "Branch",
          state: b.state || "",
          total: b.total_disclosed_aud ?? b.total_aud ?? b.amount ?? 0,
        }))
      : Object.entries(branches).map(([k, v]) => ({
          name: k,
          state: "",
          total: typeof v === "object" && v !== null ? (v.total_disclosed_aud ?? v.total_aud ?? v.amount ?? 0) : v,
        }));

    branchEntries.sort((a, b) => Number(b.total || 0) - Number(a.total || 0));

    const donors = Array.isArray(partyInfo.top_donors) ? partyInfo.top_donors : [];
    const divState = (div.state || "").toUpperCase();
    const divStateFull = STATE_FULL_NAMES[divState] || divState.toLowerCase();

    aecHtml += `
      <div class="money-card">
        <div class="vote-card-top">
          <div>
            <strong>${escapeHtml(matchedPartyKey)}</strong>
            <div class="muted" style="font-size:11px">Financial years: ${escapeHtml(fyList)} · Sitting MP party: ${escapeHtml(rep?.party || "—")}</div>
          </div>
          <span class="amount-val" style="font-size:14px;color:var(--accent)">${fmtAud(partyInfo.total_disclosed_aud)}</span>
        </div>
        ${
          branchEntries.length
            ? `<div style="margin-top:8px">
                 <div class="muted" style="font-size:10.5px;margin-bottom:4px">Disclosed Receipts by Branch / Entity:</div>
                 ${branchEntries
                   .slice(0, 8)
                   .map((b) => {
                     const hay = `${b.name} ${b.state}`.toLowerCase();
                     const isMatch = divState && (hay.includes(divState.toLowerCase()) || (divStateFull && hay.includes(divStateFull)));
                     return `
                       <div class="data-row ${isMatch ? "highlight-branch" : ""}">
                         <span>${escapeHtml(b.name)} ${isMatch ? `<span class="tag tag-cat">${escapeHtml(divState)}</span>` : ""}</span>
                         <span class="amount-val">${fmtAudExact(b.total)}</span>
                       </div>
                     `;
                   })
                   .join("")}
               </div>`
            : ""
        }
        <div class="vote-meta" style="margin-top:8px">
          <span>Source: Australian Electoral Commission (${escapeHtml(aec.license || "CC BY 4.0")})</span>
          <a href="${escapeHtml(partyInfo.source_url || "https://transparency.aec.gov.au/")}" target="_blank" rel="noopener">AEC Transparency Register ↗</a>
        </div>
      </div>
    `;

    if (donors.length) {
      aecHtml += `
        <div class="money-card">
          <div class="section-label" style="margin-bottom:6px">Top Disclosed Receipts / Donors — ${escapeHtml(matchedPartyKey)}</div>
          ${donors
            .slice(0, 8)
            .map((d) => {
              const name = d.donor_name || d.name || d.entity || "Disclosed Entity";
              const fy = d.financial_year || d.fy || "";
              const rtype = d.receipt_type || d.type || "";
              const recips = Array.isArray(d.recipient_branches)
                ? d.recipient_branches.slice(0, 2).join(", ")
                : (d.branch || d.recipient || "");
              const amt = d.amount_aud ?? d.amount ?? d.total_aud ?? 0;
              const url = d.source_url || d.citation_url || partyInfo.source_url || "https://transparency.aec.gov.au/";
              return `
                <div class="data-row">
                  <div>
                    <a href="${escapeHtml(url)}" target="_blank" rel="noopener"><strong>${escapeHtml(name)}</strong> ↗</a>
                    <div class="muted" style="font-size:10.5px">${escapeHtml([fy, rtype, recips].filter(Boolean).join(" · "))}</div>
                  </div>
                  <span class="amount-val">${fmtAudExact(amt)}</span>
                </div>
              `;
            })
            .join("")}
        </div>
      `;
    }
  } else {
    aecHtml += `
      <div class="money-card">
        <p class="muted" style="margin:0">
          Sitting representative is <strong>${escapeHtml(rep?.party || "Independent")}</strong> — select any registered party above to inspect AEC disclosed receipts, or search on
          <a href="https://transparency.aec.gov.au/" target="_blank" rel="noopener">transparency.aec.gov.au ↗</a>.
        </p>
      </div>
    `;
  }

  // 2) AusTender OCDS
  const aus = mdata?.austender || {};
  const ausSummary = aus.summary || {};
  const ausWindow = aus.window || {};
  const winStart = (ausWindow.start_iso || ausWindow.start || "").slice(0, 10);
  const winEnd = (ausWindow.end_iso || ausWindow.end || "").slice(0, 10);
  const topContracts = Array.isArray(aus.top_contracts) ? aus.top_contracts : [];
  const overlaps = Array.isArray(aus.donor_supplier_overlaps) ? aus.donor_supplier_overlaps : [];
  const limitedPct =
    ausSummary.limited_pct !== undefined && ausSummary.limited_pct !== null
      ? `${Number(ausSummary.limited_pct).toFixed(1)}%`
      : "—";

  let ausHtml = `
    <div class="section-label" style="margin-top:12px">AusTender OCDS Federal Contracts (CC BY 4.0)</div>
    <div class="money-kpi-grid">
      <div class="money-kpi">
        <div class="money-kpi-val">${(ausSummary.total_contracts ?? ausSummary.count ?? 0).toLocaleString("en-AU")}</div>
        <div class="money-kpi-lbl">Recent Notices</div>
      </div>
      <div class="money-kpi">
        <div class="money-kpi-val">${fmtAud(ausSummary.total_value_aud)}</div>
        <div class="money-kpi-lbl">Total Value (AUD)</div>
      </div>
      <div class="money-kpi">
        <div class="money-kpi-val" style="color:var(--amber)">${limitedPct}</div>
        <div class="money-kpi-lbl">Limited / Sole-Source</div>
      </div>
    </div>
    <div class="muted" style="font-size:10.5px;margin-bottom:8px">
      Open tenders: <strong>${ausSummary.open_count ?? "—"}</strong> · Limited tenders: <strong>${ausSummary.limited_count ?? "—"}</strong>
      ${winStart || winEnd ? ` · Window: ${escapeHtml(winStart)} → ${escapeHtml(winEnd)}` : ""}
    </div>
  `;

  if (topContracts.length) {
    ausHtml += `
      <div class="money-card">
        <div class="section-label" style="margin-bottom:6px">Recent High-Value Federal Contract Notices</div>
        ${topContracts
          .slice(0, 6)
          .map((c) => {
            const method = (c.procurement_method || "other").toLowerCase();
            const mClass = method.includes("open") ? "open" : method.includes("limit") ? "limited" : "other";
            const cnUrl = c.citation_url || c.source_url || c.url || (c.cn_id ? `https://www.tenders.gov.au/Cn/Show/${encodeURIComponent(c.cn_id)}` : "https://www.tenders.gov.au/");
            return `
              <div class="data-row">
                <div style="min-width:0">
                  <a href="${escapeHtml(cnUrl)}" target="_blank" rel="noopener"><strong>${escapeHtml(c.supplier_name || c.title || c.cn_id || "Contract")}</strong> ↗</a>
                  <div class="muted" style="font-size:10.5px">${escapeHtml(c.agency || "")}</div>
                  <div style="margin-top:3px;display:flex;gap:6px;align-items:center;flex-wrap:wrap">
                    <span class="method-badge ${mClass}">${escapeHtml(c.procurement_method || "unspecified")}</span>
                    ${c.cn_id ? `<span class="muted" style="font-size:10px">${escapeHtml(c.cn_id)}</span>` : ""}
                  </div>
                </div>
                <span class="amount-val">${fmtAud(c.value_aud)}</span>
              </div>
            `;
          })
          .join("")}
      </div>
    `;
  }

  if (overlaps.length) {
    ausHtml += `
      <div class="money-card">
        <div class="section-label" style="margin-bottom:4px">AEC ↔ AusTender Entity Overlaps (${overlaps.length})</div>
        <p class="muted" style="font-size:10.5px;margin:0 0 6px">Factual exact-name matches between AEC disclosed returns and recent AusTender contract notices — see primary citations.</p>
        ${overlaps
          .slice(0, 6)
          .map((ov) => {
            const name = ov.aec_entity_name || ov.entity_name || "Entity";
            const sampleCn = Array.isArray(ov.sample_contracts) && ov.sample_contracts[0] ? ov.sample_contracts[0] : null;
            const ausUrl = sampleCn?.citation_url || "https://www.tenders.gov.au/";
            return `
              <div class="data-row">
                <div>
                  <strong>${escapeHtml(name)}</strong>
                  <div class="muted" style="font-size:10.5px">
                    AEC: ${fmtAudExact(ov.aec_total_disclosed_aud)} (${escapeHtml((ov.aec_parties || []).join(", "))}) ·
                    AusTender: ${fmtAud(ov.austender_total_value_aud)} (${ov.austender_contract_count ?? 1} notices)
                  </div>
                </div>
                <span class="vote-links" style="font-size:10.5px">
                  <a href="${escapeHtml(ov.aec_source_url || "https://transparency.aec.gov.au/")}" target="_blank" rel="noopener">AEC ↗</a>
                  <a href="${escapeHtml(ausUrl)}" target="_blank" rel="noopener">CN ↗</a>
                </span>
              </div>
            `;
          })
          .join("")}
      </div>
    `;
  }

  // 3) ATO Corporate Tax Transparency (CC BY 3.0 AU)
  let atoHtml = "";
  if (ato && (ato.summary || ato.austender_abn_matches || ato.top_zero_tax_by_income)) {
    const s = ato.summary || {};
    const abnMatches = Array.isArray(ato.austender_abn_matches) ? ato.austender_abn_matches : [];
    const zeroTax = Array.isArray(ato.top_zero_tax_by_income) ? ato.top_zero_tax_by_income : [];
    const totalEntities = s.entities_2024_25 ?? s.total_entities ?? s.entity_count;
    const zeroEntities = s.entities_zero_tax ?? s.zero_tax_entities ?? s.zero_tax_count;
    const zeroPct = s.zero_tax_share_pct ?? s.zero_tax_pct;
    const abnCount = s.austender_abn_matches_count ?? abnMatches.length;

    atoHtml = `
      <div class="section-label" style="margin-top:12px">ATO Corporate Tax Transparency (${escapeHtml(ato.income_year || s.income_year || "2024-25")} · CC BY 3.0 AU)</div>
      <div class="money-kpi-grid">
        <div class="money-kpi">
          <div class="money-kpi-val">${fmtNum(totalEntities)}</div>
          <div class="money-kpi-lbl">Large Entities</div>
        </div>
        <div class="money-kpi">
          <div class="money-kpi-val" style="color:var(--amber)">${fmtNum(zeroEntities)}${zeroPct !== undefined ? ` (${fmtNum(zeroPct, 1)}%)` : ""}</div>
          <div class="money-kpi-lbl">$0 Tax Payable</div>
        </div>
        <div class="money-kpi">
          <div class="money-kpi-val">${fmtNum(abnCount)}</div>
          <div class="money-kpi-lbl">AusTender ABN Matches</div>
        </div>
      </div>
      ${
        abnMatches.length
          ? `<div class="money-card">
               <div class="section-label" style="margin-bottom:4px">AusTender Suppliers Matched by ABN in ATO Tax Transparency</div>
               <p class="muted" style="font-size:10.5px;margin:0 0 6px">Factual ABN join between recent AusTender contract notices and ATO published corporate tax returns. Zero tax payable may reflect legitimate losses, deductions, or R&amp;D offsets — see ATO report.</p>
               ${abnMatches
                 .slice(0, 8)
                 .map((m) => `
                   <div class="data-row">
                     <div>
                       <a href="${escapeHtml(m.ato_source_url || ato.source_url || "https://data.gov.au/")}" target="_blank" rel="noopener"><strong>${escapeHtml(m.ato_entity_name || m.entity_name || m.austender_supplier_name || "Entity")}</strong> ↗</a>
                       <div class="muted" style="font-size:10.5px">
                         ABN ${escapeHtml(m.abn || "—")} · Income: <strong>${fmtAud(m.total_income_aud)}</strong> · Tax payable: <strong>${fmtAud(m.tax_payable_aud)}</strong>${m.aec_donor_overlap ? ` · <span class="tag tag-neg">AEC listed</span>` : ""}
                       </div>
                     </div>
                     <span class="amount-val" title="Recent AusTender contract value">${fmtAud(m.austender_total_value_aud ?? m.contract_value_aud)}</span>
                   </div>
                 `)
                 .join("")}
               <div class="vote-meta">
                 <span>Source: Australian Taxation Office (data.gov.au)</span>
                 <a href="${escapeHtml(ato.source_url || "https://data.gov.au/")}" target="_blank" rel="noopener">ATO Dataset ↗</a>
               </div>
             </div>`
          : ""
      }
      ${
        zeroTax.length
          ? `<div class="money-card">
               <div class="section-label" style="margin-bottom:6px">Largest Entities Reporting $0 Tax Payable (ATO)</div>
               ${zeroTax
                 .slice(0, 5)
                 .map((z) => `
                   <div class="data-row">
                     <div>
                       <strong>${escapeHtml(z.ato_entity_name || z.entity_name || "Entity")}</strong>
                       <div class="muted" style="font-size:10.5px">ABN ${escapeHtml(z.abn || "—")} · Taxable income: ${fmtAud(z.taxable_income_aud)}</div>
                     </div>
                     <span class="amount-val">${fmtAud(z.total_income_aud)}</span>
                   </div>
                 `)
                 .join("")}
             </div>`
          : ""
      }
    `;
  }

  // 4) OAIC Agency FOI Statistics (CC BY 3.0 AU)
  let oaicHtml = "";
  if (oaic && (oaic.national_summary || oaic.by_agency)) {
    const ns = oaic.national_summary || {};
    const agencies = Array.isArray(oaic.by_agency) ? oaic.by_agency : [];

    oaicHtml = `
      <div class="section-label" style="margin-top:12px">OAIC Federal FOI Transparency (${escapeHtml(oaic.financial_year || "Latest FY")} · CC BY 3.0 AU)</div>
      <div class="money-kpi-grid">
        <div class="money-kpi">
          <div class="money-kpi-val">${fmtNum(ns.requests_received ?? ns.total_requests)}</div>
          <div class="money-kpi-lbl">FOI Requests</div>
        </div>
        <div class="money-kpi">
          <div class="money-kpi-val" style="color:var(--green)">${ns.granted_in_full_pct !== undefined && ns.granted_in_full_pct !== null ? `${fmtNum(ns.granted_in_full_pct, 1)}%` : "—"}</div>
          <div class="money-kpi-lbl">Granted in Full</div>
        </div>
        <div class="money-kpi">
          <div class="money-kpi-val" style="color:var(--red)">${ns.refused_pct !== undefined && ns.refused_pct !== null ? `${fmtNum(ns.refused_pct, 1)}%` : "—"}</div>
          <div class="money-kpi-lbl">Refused</div>
        </div>
      </div>
      ${
        agencies.length
          ? `<div class="money-card">
               <div class="section-label" style="margin-bottom:6px">Top Federal Agencies by FOI Volume</div>
               ${agencies
                 .slice(0, 7)
                 .map((ag) => `
                   <div class="data-row">
                     <div>
                       <strong>${escapeHtml(ag.agency || ag.agency_name || "Agency")}</strong>
                       <div class="muted" style="font-size:10.5px">
                         Granted full: ${ag.granted_in_full_pct !== undefined && ag.granted_in_full_pct !== null ? `${fmtNum(ag.granted_in_full_pct, 1)}%` : "—"} ·
                         Refused: ${ag.refused_pct !== undefined && ag.refused_pct !== null ? `${fmtNum(ag.refused_pct, 1)}%` : "—"}
                       </div>
                     </div>
                     <span class="amount-val">${fmtNum(ag.requests_received ?? ag.requests)} reqs</span>
                   </div>
                 `)
                 .join("")}
               <div class="vote-meta">
                 <span>Office of the Australian Information Commissioner</span>
                 <a href="${escapeHtml(oaic.source_url || "https://www.oaic.gov.au/freedom-of-information/freedom-of-information-guidance-for-government-agencies/foi-statistics")}" target="_blank" rel="noopener">OAIC FOI Data ↗</a>
               </div>
             </div>`
          : ""
      }
    `;
  }

  // 5) WGEA 2024-25 Corporate Gender Pay Gaps (AusTender ABN Matches)
  const wgea = state.equitySurvival?.wgea_gender_pay_gap;
  let wgeaHtml = "";
  if (wgea && (wgea.summary || wgea.austender_abn_matches)) {
    const ws = wgea.summary || {};
    const wMatches = Array.isArray(wgea.austender_abn_matches) ? wgea.austender_abn_matches : [];
    const medGap =
      ws.median_of_employer_median_total_rem_gpg_pct ??
      ws.median_total_rem_gpg_pct ??
      ws.national_median_gpg_pct ??
      ws.median_gpg_pct;
    const empCount = ws.employers_reported ?? ws.employers_count ?? ws.total_employers ?? ws.records_count;
    const matchCount = ws.austender_abn_matched_count ?? ws.austender_abn_matches_count ?? wMatches.length;

    wgeaHtml = `
      <div class="section-label" style="margin-top:12px">WGEA ${escapeHtml(wgea.year || "2024-25")} Corporate Gender Pay Gaps (CC BY 3.0 AU)</div>
      <div class="money-kpi-grid">
        <div class="money-kpi">
          <div class="money-kpi-val">${fmtNum(empCount)}</div>
          <div class="money-kpi-lbl">Reporting Employers</div>
        </div>
        <div class="money-kpi">
          <div class="money-kpi-val" style="color:var(--amber)">${medGap !== undefined && medGap !== null ? `${fmtNum(medGap, 1)}%` : "—"}</div>
          <div class="money-kpi-lbl">Median Total Rem Gap</div>
        </div>
        <div class="money-kpi">
          <div class="money-kpi-val">${fmtNum(matchCount)}</div>
          <div class="money-kpi-lbl">AusTender ABN Matches</div>
        </div>
      </div>
      ${
        wMatches.length
          ? `<div class="money-card">
               <div class="section-label" style="margin-bottom:4px">AusTender Federal Contractors in WGEA Gender Pay Gap Data</div>
               <p class="muted" style="font-size:10.5px;margin:0 0 6px">Factual 11-digit ABN match between recent AusTender contractors and WGEA published employer median total remuneration gender pay gaps (positive % = higher median male pay).</p>
               ${wMatches
                 .slice(0, 8)
                 .map((m) => {
                   const gap = m.median_total_rem_gpg_pct ?? m.median_gpg_pct ?? m.median_gender_pay_gap_pct;
                   const wUrl = m.wgea_source_url || m.source_url || m.wgea_url || wgea.data_explorer_url || wgea.source_url || "https://www.wgea.gov.au/data-statistics/data-explorer";
                   return `
                     <div class="data-row">
                       <div>
                         <a href="${escapeHtml(wUrl)}" target="_blank" rel="noopener"><strong>${escapeHtml(m.employer_name || m.wgea_employer_name || m.austender_supplier_name || "Employer")}</strong> ↗</a>
                         <div class="muted" style="font-size:10.5px">
                           ABN ${escapeHtml(m.abn || "—")}${m.industry ? ` · ${escapeHtml(m.industry)}` : ""} · AusTender: <strong>${fmtAud(m.austender_total_value_aud ?? m.contract_value_aud)}</strong>
                         </div>
                       </div>
                       <span class="amount-val" style="color:${Number(gap) > 5 ? "var(--amber)" : "var(--accent)"}">${gap !== undefined && gap !== null ? `${fmtNum(gap, 1)}%` : "—"}</span>
                     </div>
                   `;
                 })
                 .join("")}
               <div class="vote-meta">
                 <span>Workplace Gender Equality Agency</span>
                 <a href="${escapeHtml(wgea.data_explorer_url || wgea.source_url || "https://www.wgea.gov.au/data-statistics/data-explorer")}" target="_blank" rel="noopener">WGEA Data Explorer ↗</a>
               </div>
             </div>`
          : ""
      }
    `;
  }

  // 6) CER 2024-25 NGER Corporate Carbon Emitters
  const nger = state.equitySurvival?.nger_emissions;
  let ngerHtml = "";
  if (nger && (nger.summary || nger.top_emitters)) {
    const ns = nger.summary || {};
    const emitters = Array.isArray(nger.top_emitters) ? nger.top_emitters : [];
    const overlaps = Array.isArray(nger.corporate_overlaps) ? nger.corporate_overlaps : [];
    const rawTotT = ns.total_scope1_plus_2_t_co2e ?? ns.total_emissions_t_co2e ?? ns.total_emissions_tco2e;
    const totScope12Mt =
      ns.total_scope1_and_2_mt !== undefined
        ? `${fmtNum(ns.total_scope1_and_2_mt, 1)} Mt`
        : (rawTotT ? `${fmtNum(Number(rawTotT) / 1_000_000, 1)} Mt` : "—");
    const corpCount = ns.corporations_reported ?? ns.corporations_count ?? ns.total_corporations ?? emitters.length;
    const ovCount = ns.corporate_overlap_count ?? overlaps.length;

    ngerHtml = `
      <div class="section-label" style="margin-top:12px">CER ${escapeHtml(nger.year || "2024–25")} NGER Corporate Emissions (CC BY 4.0)</div>
      <div class="money-kpi-grid">
        <div class="money-kpi">
          <div class="money-kpi-val">${fmtNum(corpCount)}</div>
          <div class="money-kpi-lbl">Reporting Groups</div>
        </div>
        <div class="money-kpi">
          <div class="money-kpi-val" style="color:var(--red)">${totScope12Mt}</div>
          <div class="money-kpi-lbl">Scope 1+2 CO₂-e</div>
        </div>
        <div class="money-kpi">
          <div class="money-kpi-val">${fmtNum(ovCount)}</div>
          <div class="money-kpi-lbl">ATO / AusTender / AEC Overlaps</div>
        </div>
      </div>
      ${
        emitters.length
          ? `<div class="money-card">
               <div class="section-label" style="margin-bottom:6px">Top National Corporate Carbon Emitters (Scope 1 + 2)</div>
               ${emitters
                 .slice(0, 8)
                 .map((em) => {
                   const s1 = Number(em.scope1_t_co2e ?? em.scope1_tco2e ?? 0);
                   const s2 = Number(em.scope2_t_co2e ?? em.scope2_tco2e ?? 0);
                   const tco2 = Number(em.total_emissions_t_co2e ?? em.total_emissions_tco2e ?? (s1 + s2));
                   const mt = tco2 >= 1_000_000 ? `${fmtNum(tco2 / 1_000_000, 2)} Mt CO₂-e` : `${fmtNum(tco2, 0)} t CO₂-e`;
                   return `
                     <div class="data-row">
                       <div>
                         <strong>${escapeHtml(em.corporation_name || em.entity_name || em.name || "Corporation")}</strong>
                         <div class="muted" style="font-size:10.5px">Scope 1: ${fmtNum(s1 / 1_000_000, 2)} Mt · Scope 2: ${fmtNum(s2 / 1_000_000, 2)} Mt${em.share_of_reported_pct ? ` · ${fmtNum(em.share_of_reported_pct, 1)}% of total` : ""}</div>
                       </div>
                       <span class="amount-val">${mt}</span>
                     </div>
                   `;
                 })
                 .join("")}
               <div class="vote-meta">
                 <span>Clean Energy Regulator — NGER Reporting</span>
                 <a href="${escapeHtml(nger.source_url || "https://cer.gov.au/markets/reports-and-data/nger-reporting-data")}" target="_blank" rel="noopener">CER NGER Data ↗</a>
               </div>
             </div>`
          : ""
      }
    `;
  }

  el.innerHTML = `
    <div class="notice">
      All political finance, procurement, corporate tax, FOI, gender pay gap, and NGER emissions records come straight from official Commonwealth registries with direct citations.
    </div>
    ${aecHtml}
    ${ausHtml}
    ${atoHtml}
    ${oaicHtml}
    ${wgeaHtml}
    ${ngerHtml}
  `;

  el.querySelectorAll("[data-money-party]").forEach((btn) => {
    btn.addEventListener("click", () => {
      renderMoneyTab(div, btn.dataset.moneyParty);
    });
  });
}

/* ==================== TAB 5: COUNCIL DAs (TRULY NATIONAL DIRECT + CACHED PLANNINGALERTS) ==================== */
function renderPlanningTab(div) {
  const el = document.getElementById("tab-planning");
  const c = div.centroid;

  // Resolve direct state/council DA feed for THIS division from national_direct_das.json
  // (with graceful fallback to money_and_da.json moreton_bay_direct_das for Moreton Bay divisions)
  const natDas = state.nationalDirectDas;
  let divDirect = natDas?.by_division_key?.[div.key] || null;

  if ((!divDirect || !divDirect.count) && MORETON_BAY_DIVISIONS.has(div.key) && state.moneyData?.moreton_bay_direct_das?.applications?.length) {
    const mb = state.moneyData.moreton_bay_direct_das;
    divDirect = {
      feed_names: ["City of Moreton Bay DA Tracker API"],
      count: mb.count || mb.applications.length,
      category_counts: mb.category_counts || {},
      applications: mb.applications,
    };
  }

  const directCount = divDirect?.count ?? (Array.isArray(divDirect?.applications) ? divDirect.applications.length : 0);
  const directFeedLabel = Array.isArray(divDirect?.feed_names) && divDirect.feed_names.length
    ? divDirect.feed_names.join(" + ")
    : "Direct State / Council Feed";

  const stateFeeds = Array.isArray(natDas?.state_feeds_status) ? natDas.state_feeds_status : [];
  const activeFeedBadges = stateFeeds
    .filter((f) => Number(f.total_records ?? f.record_count ?? f.count ?? 0) > 0)
    .map((f) => {
      const cnt = f.total_records ?? f.record_count ?? f.count;
      const cov = f.divisions_covered && f.total_divisions ? ` · ${f.divisions_covered}/${f.total_divisions} divs` : "";
      return `<span class="tag tag-pos">${escapeHtml(f.state || f.jurisdiction || "")}: ${fmtNum(cnt)} DAs${escapeHtml(cov)}</span>`;
    })
    .join("");

  let mode = directCount > 0 ? "direct" : "planningalerts";

  el.innerHTML = `
    <div class="notice">
      Inspect Development Applications straight from <strong>direct state &amp; council open portals</strong> where available, or query <strong>cached PlanningAlerts</strong> (24-hour local SQLite cache, CC BY 3.0 AU) for any postcode in Australia.
    </div>
    ${activeFeedBadges ? `<div class="pill-row">${activeFeedBadges}</div>` : ""}
    <div class="pill-row" id="da-source-toggle">
      <button class="chip ${mode === "direct" ? "active" : ""}" data-da-source="direct">
        Direct Portal Feed ${directCount ? `(${fmtNum(directCount)})` : "(0 in division)"}
      </button>
      <button class="chip ${mode === "planningalerts" ? "active" : ""}" data-da-source="planningalerts">
        PlanningAlerts (All Australia · 24h Cache)
      </button>
    </div>
    <div id="pa-controls" class="${mode === "direct" ? "hidden" : ""}">
      <form class="inline-form" id="planning-form">
        <input id="planning-postcode" type="text" placeholder="Optional postcode (e.g. 4505, 2000, 2601) — blank uses division centre" />
        <button type="submit" class="primary-btn">Load DAs</button>
      </form>
    </div>
    <div id="planning-results"><p class="muted">Loading council applications...</p></div>
  `;

  const renderDirectFeed = () => {
    const out = document.getElementById("planning-results");
    const apps = Array.isArray(divDirect?.applications) ? divDirect.applications : [];
    if (!apps.length) {
      out.innerHTML = `
        <div class="notice notice-warn">
          No direct state/council portal records are mapped inside <strong>${escapeHtml(div.division)}</strong> (${escapeHtml(div.state)}) yet.
          Switch to <strong>PlanningAlerts (All Australia · 24h Cache)</strong> above to inspect local council applications for this electorate.
        </div>
      `;
      state.planningLoadedFor = div.key;
      return;
    }

    const summaryPills = Object.entries(divDirect.category_counts || {})
      .sort((a, b) => b[1] - a[1])
      .map(([cat, count]) => `<span class="tag tag-cat">${escapeHtml(cat)}: ${count}</span>`)
      .join("");

    out.innerHTML = `
      <div class="pill-row">
        <span class="tag tag-pos">Direct Feed · ${escapeHtml(directFeedLabel)}</span>
        ${summaryPills}
      </div>
      ${apps
        .slice(0, 35)
        .map((a) => {
          const auth = a.council || a.authority || a.lga || a.feed_name || directFeedLabel;
          const rtkUrl = "https://www.righttoknow.org.au/list/all?query=" + encodeURIComponent(auth);
          const dt = (a.lodged_date || a.date_lodged || a.date || "").slice(0, 10);
          const extras = [
            a.cost_aud ? `Est. ${fmtAud(a.cost_aud)}` : "",
            a.new_dwellings ? `+${fmtNum(a.new_dwellings)} dwellings` : "",
            a.status || "",
          ].filter(Boolean).join(" · ");
          return `
            <div class="da-card">
              <div class="vote-card-top">
                <strong>${escapeHtml(a.address || a.council_reference || "Address unavailable")}</strong>
                <span class="tag tag-cat">${escapeHtml(a.category || "Other")}</span>
              </div>
              <div class="vote-card-desc">${escapeHtml(a.description || a.application_type || "")}</div>
              <div class="vote-meta">
                <span>${escapeHtml(auth)}${a.council_reference ? ` · ${escapeHtml(a.council_reference)}` : ""}${dt ? ` · ${escapeHtml(dt)}` : ""}${extras ? ` · ${escapeHtml(extras)}` : ""}</span>
                <span class="vote-links">
                  ${a.info_url ? `<a href="${escapeHtml(a.info_url)}" target="_blank" rel="noopener">Official DA Portal ↗</a>` : ""}
                  <a href="${rtkUrl}" target="_blank" rel="noopener">FOIs ↗</a>
                </span>
              </div>
            </div>
          `;
        })
        .join("")}
      <p class="muted" style="font-size:10.5px;margin-top:8px">Source: ${escapeHtml(directFeedLabel)} (direct state/council open-data ingestion).</p>
    `;
    state.planningLoadedFor = div.key;
  };

  const loadPlanning = async (postcode = "") => {
    const out = document.getElementById("planning-results");
    out.innerHTML = `<p class="muted">Loading PlanningAlerts applications (checking 24h local SQLite cache first)...</p>`;
    let url = "";
    if (postcode) {
      url = `/api/planning?postcode=${encodeURIComponent(postcode)}`;
    } else if (c) {
      url = `/api/planning?lat=${c.lat}&lng=${c.lng}&radius=5000`;
    } else {
      out.innerHTML = `<p class="muted">Enter a postcode to query PlanningAlerts.</p>`;
      return;
    }

    try {
      const resp = await fetch(url);
      const data = await resp.json();
      if (!resp.ok || data.error) {
        out.innerHTML = `<div class="notice notice-warn">${escapeHtml(data.error || resp.statusText)}</div>`;
        return;
      }

      const cachePill = data.cached
        ? `<span class="tag tag-pos">24h SQLite Cache Hit</span>`
        : `<span class="tag">Live PlanningAlerts</span>`;

      if (data.note && !data.applications?.length) {
        out.innerHTML = `<div class="notice notice-warn">${escapeHtml(data.note)}</div>`;
        state.planningLoadedFor = div.key;
        return;
      }

      if (!data.applications?.length) {
        out.innerHTML = `<p class="muted">No recent DAs returned for that centre/postcode. Try entering a specific suburban postcode inside ${escapeHtml(div.division)}.</p>`;
        state.planningLoadedFor = div.key;
        return;
      }

      const summaryPills = Object.entries(data.category_counts || {})
        .sort((a, b) => b[1] - a[1])
        .map(([cat, count]) => `<span class="tag tag-cat">${escapeHtml(cat)}: ${count}</span>`)
        .join("");

      out.innerHTML = `
        ${data.note ? `<div class="notice notice-warn">${escapeHtml(data.note)}</div>` : ""}
        <div class="pill-row">${cachePill}${summaryPills}</div>
        ${data.applications
          .map(
            (a) => `
          <div class="da-card">
            <div class="vote-card-top">
              <strong>${escapeHtml(a.address || "Address unavailable")}</strong>
              <span class="tag tag-cat">${escapeHtml(a.category)}</span>
            </div>
            <div class="vote-card-desc">${escapeHtml(a.description)}</div>
            <div class="vote-meta">
              <span>${escapeHtml(a.authority_name || "")} · ${escapeHtml((a.date_received || "").slice(0, 10))}</span>
              <span class="vote-links">
                ${a.planningalerts_url ? `<a href="${escapeHtml(a.planningalerts_url)}" target="_blank" rel="noopener">PlanningAlerts ↗</a>` : ""}
                ${a.info_url ? `<a href="${escapeHtml(a.info_url)}" target="_blank" rel="noopener">Council DA ↗</a>` : ""}
                ${a.rtk_search_url ? `<a href="${escapeHtml(a.rtk_search_url)}" target="_blank" rel="noopener">FOIs ↗</a>` : ""}
              </span>
            </div>
          </div>
        `
          )
          .join("")}
        <p class="muted" style="font-size:10.5px;margin-top:8px">${escapeHtml(data.license || "")}</p>
      `;
      state.planningLoadedFor = div.key;
    } catch (err) {
      out.innerHTML = `<p class="muted">Request failed: ${escapeHtml(err.message)}</p>`;
    }
  };

  el._triggerLoad = () => {
    if (mode === "direct") renderDirectFeed();
    else loadPlanning(document.getElementById("planning-postcode").value.trim());
  };

  el.querySelectorAll("[data-da-source]").forEach((btn) => {
    btn.addEventListener("click", () => {
      mode = btn.dataset.daSource;
      el.querySelectorAll("[data-da-source]").forEach((b) => b.classList.toggle("active", b === btn));
      document.getElementById("pa-controls").classList.toggle("hidden", mode === "direct");
      if (mode === "direct") renderDirectFeed();
      else loadPlanning(document.getElementById("planning-postcode").value.trim());
    });
  });

  document.getElementById("planning-form").addEventListener("submit", (e) => {
    e.preventDefault();
    loadPlanning(document.getElementById("planning-postcode").value.trim());
  });

  if (state.activeTab === "planning") {
    el._triggerLoad();
  }
}

/* ==================== SEARCH & MODAL ==================== */
function setupSearch() {
  const input = document.getElementById("search-input");
  const results = document.getElementById("search-results");

  input.addEventListener("input", () => {
    const q = input.value.trim().toLowerCase();
    if (!q) {
      results.classList.add("hidden");
      return;
    }
    const matches = Object.values(state.dataset.divisions)
      .filter((d) => {
        const hay = `${d.division} ${d.state} ${d.representative?.name || ""} ${d.representative?.party || ""}`.toLowerCase();
        return hay.includes(q);
      })
      .slice(0, 12);

    if (!matches.length) {
      results.innerHTML = `<div class="search-item"><span>No matching division or MP</span></div>`;
    } else {
      results.innerHTML = matches
        .map(
          (d) => `
        <div class="search-item" data-jump-key="${d.key}">
          <strong>${escapeHtml(d.division)}</strong> (${escapeHtml(d.state)})
          <span>${d.representative ? `${escapeHtml(d.representative.name)} · ${escapeHtml(d.representative.party)}` : "Unmatched"}</span>
        </div>
      `
        )
        .join("");
      results.querySelectorAll("[data-jump-key]").forEach((el) => {
        el.addEventListener("click", () => {
          results.classList.add("hidden");
          input.value = state.dataset.divisions[el.dataset.jumpKey].division;
          selectDivision(el.dataset.jumpKey, true);
        });
      });
    }
    results.classList.remove("hidden");
  });

  document.addEventListener("click", (e) => {
    if (!e.target.closest(".search-wrap")) results.classList.add("hidden");
  });
}

function setupLicensesModal() {
  const modal = document.getElementById("licenses-modal");
  decorateLicensesShareLinks();

  const open = () => {
    state.licensesOpen = true;
    modal.classList.remove("hidden");
    syncUrlState();
  };
  const close = () => {
    state.licensesOpen = false;
    modal.classList.add("hidden");
    syncUrlState();
  };

  document.getElementById("open-licenses-btn").addEventListener("click", open);
  document.getElementById("footer-licenses-btn").addEventListener("click", open);
  document.getElementById("close-licenses-btn").addEventListener("click", close);
  const copyLicBtn = document.getElementById("copy-licenses-link-btn");
  if (copyLicBtn) {
    copyLicBtn.addEventListener("click", () =>
      copyTextWithFeedback(copyLicBtn, buildShareUrl({ modal: "licenses" }), "Copy Link")
    );
  }
  modal.addEventListener("click", (e) => {
    if (e.target === modal) close();
  });
}

function refreshAll() {
  updateLegendAndStats();
  renderLayerSelector();
  renderNationalPhysicalSummary();
  updateMapStyles();
}

async function fetchJsonWithRetry(url, retries = 2) {
  for (let attempt = 0; attempt <= retries; attempt++) {
    try {
      const resp = await fetch(url);
      if (!resp.ok) {
        if (attempt < retries) {
          await new Promise((r) => setTimeout(r, 150 * (attempt + 1)));
          continue;
        }
        return null;
      }
      return await resp.json();
    } catch {
      if (attempt < retries) {
        await new Promise((r) => setTimeout(r, 150 * (attempt + 1)));
      }
    }
  }
  return null;
}

async function boot() {
  // Wave 1: core map geometry + primary physical layers (5 concurrent requests)
  const [dsData, gjData, energyData, housingData, baData] = await Promise.all([
    fetchJsonWithRetry("/data/divisions_dataset.json"),
    fetchJsonWithRetry("/data/electorates.geojson"),
    fetchJsonWithRetry("/data/physical_energy.json"),
    fetchJsonWithRetry("/data/physical_housing.json"),
    fetchJsonWithRetry("/data/building_approvals.json"),
  ]);

  if (!dsData || !gjData) {
    document.body.innerHTML = `<div style="padding:40px;font-family:sans-serif;color:#181a1b;background:#faf9f5">
      <h2>Dataset not built yet</h2>
      <p>Run <code>python3 pipeline/fetch_all.py</code> (with <code>OPENAUST_KEY</code> and <code>THEYVOTE_KEY</code> set) first.</p>
    </div>`;
    return;
  }

  // Wave 2: parliamentary, money, health/env, direct DAs, mobility & attention (6 concurrent requests)
  const [pdData, moneyData, votesData, natDaData, heiData, eqData, mobData, attnData] = await Promise.all([
    fetchJsonWithRetry("/data/parliament_direct.json"),
    fetchJsonWithRetry("/data/money_and_da.json"),
    fetchJsonWithRetry("/data/direct_votes.json"),
    fetchJsonWithRetry("/data/national_direct_das.json"),
    fetchJsonWithRetry("/data/health_env_integrity.json"),
    fetchJsonWithRetry("/data/equity_survival.json"),
    fetchJsonWithRetry("/data/mobility_waits.json"),
    fetchJsonWithRetry("/data/parliament_attention.json"),
  ]);

  state.dataset = dsData;
  state.geojson = gjData;
  state.physicalEnergy = energyData;
  state.physicalHousing = housingData;
  state.buildingApprovals = baData;
  state.parliamentDirect = pdData;
  state.moneyData = moneyData;
  state.directVotes = votesData;
  state.nationalDirectDas = natDaData;
  state.healthEnvIntegrity = heiData;
  state.equitySurvival = eqData;
  state.mobilityWaits = mobData;
  state.parliamentAttention = attnData;

  buildIndexPillars();

  const genDate = new Date(state.buildingApprovals?.generated_at || state.physicalEnergy?.generated_at || state.dataset.generated_at);
  document.getElementById("generated-at").textContent =
    `Updated ${genDate.toLocaleDateString()} · ${state.dataset.stats.total_divisions} divisions`;

  // Init Leaflet map using native SVG renderer (Pure Vector SVG default, zero proprietary basemaps)
  state.map = L.map("map", { zoomControl: true, preferCanvas: false }).setView(
    CITY_VIEWS.au.center,
    CITY_VIEWS.au.zoom
  );

  // OpenStreetMap standard tiles (ODbL) — native un-inverted light tiles on demand
  state.osmLayer = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors (ODbL)',
    maxZoom: 18,
    className: "osm-tiles",
  });

  state.map.attributionControl.setPrefix(
    'Pure SVG Vector Map | Boundaries: <a href="https://www.abs.gov.au/">ABS ASGS 2025</a> (CC BY 4.0) | <a href="https://leafletjs.com/">Leaflet</a>'
  );

  state.activeDomain = computeLayerDomain(getActiveLayer());

  state.geoLayer = L.geoJSON(state.geojson, {
    style: styleFeature,
    onEachFeature: (feature, layer) => {
      const key = feature.properties.key;
      state.layerByKey[key] = layer;
      layer.on("mouseover", () => {
        layer.bringToFront();
        setHoveredDivisionOverlay(feature);
        showHoverCard(state.dataset.divisions[key]);
      });
      layer.on("mouseout", () => {
        setHoveredDivisionOverlay(null);
        state.geoLayer.resetStyle(layer);
        if (key === state.selectedKey) {
          layer.setStyle({ weight: 2.4, color: "#181a1b" });
        }
        showHoverCard(null);
      });
      layer.on("click", () => selectDivision(key, false));
    },
  }).addTo(state.map);

  // Add Pure Vector SVG state borders, state watermarks, and capital/major city dots & labels
  initVectorOverlays();

  // Basemap switcher (Pure Vector SVG default vs OpenStreetMap ODbL)
  document.querySelectorAll("#basemap-switcher button").forEach((btn) => {
    btn.addEventListener("click", () => setBasemap(btn.dataset.basemap));
  });

  // Top-right Copy Map Link button
  const copyMapLinkBtn = document.getElementById("copy-map-link-btn");
  if (copyMapLinkBtn) {
    copyMapLinkBtn.addEventListener("click", () => {
      const url = buildShareUrl({ includeView: true, hash: window.location.hash });
      copyTextWithFeedback(copyMapLinkBtn, url, "Copy Map Link");
    });
  }

  // City quick-jump buttons
  document.querySelectorAll("[data-view]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const v = CITY_VIEWS[btn.dataset.view];
      if (v) state.map.setView(v.center, v.zoom);
    });
  });

  // Drawer tabs & close
  document.getElementById("drawer-close").addEventListener("click", () => {
    document.getElementById("drawer").classList.add("hidden");
    state.selectedKey = null;
    state.map?.invalidateSize(false);
    updateMapStyles();
    syncUrlState();
  });

  document.querySelectorAll("#drawer-tabs button").forEach((btn) => {
    btn.addEventListener("click", () => switchDrawerTab(btn.dataset.tab));
  });

  setupSearch();
  setupLicensesModal();
  refreshAll();
  applyUrlState();

  window.addEventListener("hashchange", () => {
    if (window.location.hash) scrollToAnchorTarget(window.location.hash);
  });
}

boot();
