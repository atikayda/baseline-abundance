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

const ABUNDANCE_CATEGORIES = [
  {
    id: "housing",
    label: "Housing & Planning",
    short: "Housing",
    topicUrl: "/topics/housing",
    sources: "ABS BA_SA2 + Bonds + Census",
    summary: "Rent and mortgage affordability, dwelling supply approvals, density, crowding, and social housing across all 150 seats.",
    scoredLayers: [
      "rungs_affordable_30pct",
      "min_wage_rent_share_pct",
      "jobseeker_solo_rent_share_pct",
      "local_rent_to_local_wage_pct",
      "bond_vs_cpi_rent_gap_pp",
      "rent_to_mortgage_pct",
      "high_rent_pct",
      "high_mortgage_pct",
      "social_housing_pct",
      "housing_approvals_rate",
      "approvals_per_1k_residents",
      "new_residents_per_approved_home",
      "higher_density_share",
      "people_per_occupied_dwelling",
      "unoccupied_dwelling_pct",
    ],
    contextLayers: [],
  },
  {
    id: "income",
    label: "Income, Work & Safety Net",
    short: "Income",
    topicUrl: "/topics/employment",
    sources: "ATO + JSA SALM + DSS + SEIFA",
    summary: "Taxable incomes, headline vs. JobSeeker unemployment, working-age support, concession cards, and SEIFA economic floor.",
    scoredLayers: [
      "median_taxable_income_aud",
      "mean_to_median_income_ratio",
      "unemployment_rate_pct",
      "unemployment_payment_rate_pct",
      "jobseeker_to_unemployed_ratio",
      "working_age_support_pct_residents",
      "concession_cards_per_100_residents",
      "dss_rent_assistance",
      "net_rent_loss_share_pct",
      "seifa_irsad",
      "gender_income_gap_pct",
      "income_gini_2024",
    ],
    contextLayers: ["seifa_ieo_minus_ier", "capital_income_share_pct", "seifa_irsad_score"],
  },
  {
    id: "medical",
    label: "Medical & Health",
    short: "Medical",
    topicUrl: "/topics/medical",
    sources: "AIHW MORT + Medicare + NHWDS",
    summary: "Age-adjusted potentially avoidable deaths, clinical GP supply, GP workload, and Medicare GP and specialist gap fees.",
    scoredLayers: [
      "pad_asr_per_100k",
      "gp_fte_per_100k",
      "gp_visits_per_gp_fte_per_week",
      "gp_avg_oop_aud",
      "specialist_avg_oop_aud",
    ],
    contextLayers: ["gp_services_per_person", "avg_age_est_years", "disability_assistance_pct"],
  },
  {
    id: "education",
    label: "Education & Childcare",
    short: "Education",
    topicUrl: "/topics/education",
    sources: "ACARA 2025 + ABS + ATO HELP",
    summary: "School socio-educational advantage (ICSEA), public vs. private school gap, staffing ratios, adult attainment, and HELP debt.",
    scoredLayers: [
      "weighted_mean_icsea",
      "icsea_sector_gap",
      "student_teacher_ratio_all",
      "student_teacher_ratio_govt",
      "bottom_sea_quarter_pct",
      "year12_completion_pct",
      "bachelor_plus_pct",
      "help_debt_holders_pct",
    ],
    contextLayers: ["govt_enrolment_share_pct"],
  },
  {
    id: "living_costs",
    label: "Energy, Fuel, Food & Transport",
    short: "Energy & Costs",
    topicUrl: "/topics/energy",
    sources: "CER + Fuel + ABS CPI + Commute",
    summary: "Rooftop solar and battery access, retail petrol prices and margins, grocery and insurance inflation, and car-locked commuting.",
    scoredLayers: [
      "solar_per_dwelling",
      "battery_per_dwelling",
      "ulp_median_cpl",
      "ulp_margin_above_tgp_cpl",
      "food_vs_wage_gap_pp",
      "insurance_cpi_5y_pct",
      "car_locked_pct",
      "commute_active_public",
    ],
    contextLayers: ["home_insurance_claims_ratio_pct"],
  },
  {
    id: "parliament",
    label: "Environment & Parliament",
    short: "Env & Parliament",
    topicUrl: "/topics/parliament",
    sources: "National Pollutant Inventory + Official Parliament Votes",
    summary: "Industrial pollutant density (NPI per 100 km²) alongside House roll-call participation, sat-out counts, and Parliamentary Votes (rolling 12 months).",
    scoredLayers: [
      "npi_per_100sqkm",
      "spotlight_bills_aye_pct",
      "vote_participation_pct",
      "same_day_non_votes",
    ],
    contextLayers: ["epbc_referrals_count"],
  },
];

const DEFAULT_CAT_WEIGHTS = {
  housing: 3,
  income: 3,
  medical: 3,
  education: 3,
  living_costs: 3,
  parliament: 3,
};

function makeDefaultSubWeights() {
  const out = {};
  for (const cat of ABUNDANCE_CATEGORIES) {
    out[cat.id] = {};
    for (const lid of cat.scoredLayers) {
      out[cat.id][lid] = 2;
    }
  }
  return out;
}

const DEFAULT_INDEX_WEIGHTS = DEFAULT_CAT_WEIGHTS;
const INDEX_PILLARS = ABUNDANCE_CATEGORIES;

const RENT_SOURCE_LABELS = {
  nsw_fair_trading_2026_10: "NSW Fair Trading Bonds (Oct 2026)",
  vic_dffh_2026_06: "VIC DFFH Rental Report (Jun 2026)",
  sa_cbs_2026_06: "SA CBS Bonds (Jun 2026)",
  abs_c21_cpi_rent_indexed: "ABS Census 2021 + CPI Rent Indexed (2026-Q3)",
};

const LAYER_GROUPS = [
  "Overall Index",
  "Headline vs. Reality",
  "Housing Affordability & Living Floor",
  "Housing Supply, Population & Crowding",
  "Income, Tax & Labour",
  "Fuel, Food & Insurance (Cost of Living)",
  "Education & Schools (ACARA 2025 + ABS)",
  "Clean Energy & Environment",
  "Mobility, Health & Parliament",
];

const QUICK_PICK_LAYERS = [
  { id: "overall_index", label: "Overall 0–100" },
  { id: "rungs_affordable_30pct", label: "Affordability /9" },
  { id: "min_wage_rent_share_pct", label: "Min-Wage Rent %" },
  { id: "housing_approvals_rate", label: "New Homes /1k" },
  { id: "solar_per_dwelling", label: "Solar kW/dw" },
  { id: "unemployment_rate_pct", label: "Unemployment %" },
];

const SPOTLIGHT_VOTE_META = {
  aye:     { code: "aye",     label: "Aye",      pill: "AYE",      pillClass: "vote-pill-aye",     color: "#15803d", rgb: [21, 128, 61] },
  no:      { code: "no",      label: "No",       pill: "NO",       pillClass: "vote-pill-no",      color: "#b91c1c", rgb: [185, 28, 28] },
  sat_out: { code: "sat_out", label: "Sat out*", pill: "SAT OUT*", pillClass: "vote-pill-satout",  color: "#d97706", rgb: [217, 119, 6] },
  absent:  { code: "absent",  label: "Absent",   pill: "ABSENT",   pillClass: "vote-pill-absent",  color: "#9ca3af", rgb: [156, 163, 175] },
  speaker: { code: "speaker", label: "Speaker",  pill: "SPEAKER",  pillClass: "vote-pill-speaker", color: "#475569", rgb: [71, 85, 105] },
};
const SPOTLIGHT_VOTE_ORDER = ["aye", "no", "sat_out", "absent", "speaker"];

const state = {
  dataset: null,
  geojson: null,
  parliamentDirect: null,
  moneyData: null,
  physicalEnergy: null,
  physicalHousing: null,
  directVotes: null,
  billsSpotlight: null,
  payGaps: null,
  activeSpotlightBillId: null,
  buildingApprovals: null,
  nationalDirectDas: null,
  healthEnvIntegrity: null,
  equitySurvival: null,
  mobilityWaits: null,
  parliamentAttention: null,
  housingLivingFloor: null,
  incomeLabour: null,
  headlineVsReality: null,
  medicareHealth: null,
  education: null,
  fuelExcise: null,
  foodPrices: null,
  insurance: null,
  localHeatmapOn: true,
  subdivisionCache: {},
  localHeatmapCanvas: null,
  localHeatmapPoints: [],
  localHeatmapMeta: null,
  catWeights: { ...DEFAULT_CAT_WEIGHTS },
  subWeights: makeDefaultSubWeights(),
  normalizedSubScores: {},
  categoryScores: {},
  indexWeights: { ...DEFAULT_CAT_WEIGHTS },
  indexPillarsByKey: {},
  weightsExpanded: false,
  navLevel: "root",          // "root" | "category" | "leaf"
  activeCategoryId: null,
  activeLayerId: "overall_index",
  reportFilterQuery: "",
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
  mobileSidebarOpen: false,
  mobileDrawerOpen: false,
};

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderInlineMarkdown(str) {
  const codeSpans = [];
  let s = escapeHtml(str).replace(/`([^`\n]+)`/g, (_, code) => {
    const idx = codeSpans.push(`<code>${code}</code>`) - 1;
    return `\u0000CODE${idx}\u0000`;
  });

  // Safe links: [label](https://...) or [label](/path)
  s = s.replace(/\[([^\]]+)\]\(((?:https?:\/\/|\/)[^\s)]+)\)/g, (_, label, url) => {
    const external = /^https?:\/\//i.test(url);
    const attrs = external ? ' target="_blank" rel="noopener"' : "";
    return `<a href="${url}"${attrs}>${label}</a>`;
  });

  // Bold (**text**) then italic (*text*) — avoids _text_ so snake_case identifiers stay intact
  s = s.replace(/\*\*([^\s*](?:[^*\n]*?[^\s*])?)\*\*/g, "<strong>$1</strong>");
  s = s.replace(/(^|[^*])\*([^\s*](?:[^*\n]*?[^\s*])?)\*(?!\*)/g, "$1<em>$2</em>");

  return s.replace(/\u0000CODE(\d+)\u0000/g, (_, idx) => codeSpans[Number(idx)] || "");
}

function renderMarkdown(str) {
  const raw = String(str ?? "").replace(/\r\n?/g, "\n").trim();
  if (!raw) return "";

  const lines = raw.split("\n");
  const blocks = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) {
      i++;
      continue;
    }

    const headingMatch = line.match(/^(#{1,4})\s+(.+)$/);
    if (headingMatch) {
      blocks.push(`<div class="md-heading">${renderInlineMarkdown(headingMatch[2].trim())}</div>`);
      i++;
      continue;
    }

    if (/^\s*[-*]\s+/.test(line)) {
      const items = [];
      while (i < lines.length && /^\s*[-*]\s+/.test(lines[i])) {
        const itemText = lines[i].replace(/^\s*[-*]\s+/, "").trim();
        items.push(`<li>${renderInlineMarkdown(itemText)}</li>`);
        i++;
      }
      blocks.push(`<ul>${items.join("")}</ul>`);
      continue;
    }

    if (/^\s*\d+\.\s+/.test(line)) {
      const items = [];
      while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) {
        const itemText = lines[i].replace(/^\s*\d+\.\s+/, "").trim();
        items.push(`<li>${renderInlineMarkdown(itemText)}</li>`);
        i++;
      }
      blocks.push(`<ol>${items.join("")}</ol>`);
      continue;
    }

    const paraLines = [];
    while (
      i < lines.length &&
      lines[i].trim() &&
      !/^(#{1,4})\s+/.test(lines[i]) &&
      !/^\s*[-*]\s+/.test(lines[i]) &&
      !/^\s*\d+\.\s+/.test(lines[i])
    ) {
      paraLines.push(renderInlineMarkdown(lines[i].trim()));
      i++;
    }
    blocks.push(`<p>${paraLines.join("<br>")}</p>`);
  }

  return blocks.join("");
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

function getNpiPer100SqKm(key) {
  const rec = state.healthEnvIntegrity?.by_division_key?.[key];
  const cnt = getNpiCount(rec);
  if (cnt === null) return null;
  const area = Number(state.dataset?.divisions?.[key]?.area_sqkm);
  if (!Number.isFinite(area) || area <= 0) return null;
  return cnt / (area / 100);
}

function getCarLockedPct(key) {
  const cm = state.mobilityWaits?.by_division_key?.[key]?.commute;
  if (!cm || cm.car_pct === null || cm.car_pct === undefined || cm.wfh_pct === null || cm.wfh_pct === undefined) {
    return null;
  }
  return (1 - Number(cm.wfh_pct) / 100) * Number(cm.car_pct);
}

function getSeifaIeoMinusIer(key) {
  const sf = state.mobilityWaits?.by_division_key?.[key]?.seifa;
  if (!sf || sf.ieo_score === null || sf.ieo_score === undefined || sf.ier_score === null || sf.ier_score === undefined) {
    return null;
  }
  return Number(sf.ieo_score) - Number(sf.ier_score);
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

function buildNormalizedSubScores() {
  const keys = Object.keys(state.dataset?.divisions || {});
  if (!keys.length) return;

  const layerById = new Map(MAP_LAYERS.map((l) => [l.id, l]));
  const normByLayer = {};

  for (const cat of ABUNDANCE_CATEGORIES) {
    for (const lid of cat.scoredLayers) {
      const layer = layerById.get(lid);
      if (!layer) continue;
      const rawMap = {};
      for (const k of keys) {
        const v = layer.getValue(k);
        if (v === null || v === undefined || !Number.isFinite(Number(v))) continue;
        const num = Number(v);
        rawMap[k] = lid === "npi_per_100sqkm" ? Math.log1p(Math.max(0, num)) : num;
      }
      const invert = layer.scale === "pressure";
      normByLayer[lid] = normalizeMetricMap(rawMap, invert);
    }
  }
  state.normalizedSubScores = normByLayer;
}

function recomputeCascadingScores() {
  const keys = Object.keys(state.dataset?.divisions || {});
  if (!keys.length) return;
  if (!Object.keys(state.normalizedSubScores || {}).length) {
    buildNormalizedSubScores();
  }

  // Keep state.indexWeights synced with state.catWeights
  state.indexWeights = state.catWeights;

  const catScores = {};
  const pillarsByKey = {};
  for (const k of keys) pillarsByKey[k] = {};

  for (const cat of ABUNDANCE_CATEGORIES) {
    catScores[cat.id] = {};
    const subW = state.subWeights?.[cat.id] || {};
    const anyPos = cat.scoredLayers.some((lid) => Number(subW[lid] ?? 2) > 0);

    for (const k of keys) {
      let wSum = 0;
      let totalW = 0;
      let avail = 0;

      for (const lid of cat.scoredLayers) {
        const s = state.normalizedSubScores?.[lid]?.[k];
        if (s === undefined || s === null || !Number.isFinite(s)) continue;
        avail += 1;
        const w = anyPos ? Number(subW[lid] ?? 2) : 1;
        if (w > 0) {
          wSum += s * w;
          totalW += w;
        }
      }

      // If all available sub-reports for this division were zeroed out, average available ones equally
      if (totalW === 0 && avail > 0) {
        for (const lid of cat.scoredLayers) {
          const s = state.normalizedSubScores?.[lid]?.[k];
          if (s !== undefined && s !== null && Number.isFinite(s)) {
            wSum += s;
            totalW += 1;
          }
        }
      }

      const grade = totalW > 0 ? Math.round((wSum / totalW) * 10) / 10 : null;
      catScores[cat.id][k] = grade;
      pillarsByKey[k][cat.id] = grade;
    }
  }

  state.categoryScores = catScores;
  state.indexPillarsByKey = pillarsByKey;
}

function buildIndexPillars() {
  buildNormalizedSubScores();
  recomputeCascadingScores();
}

function computeOverallIndex(key) {
  const p = state.indexPillarsByKey?.[key];
  if (!p) return { score: null, availablePillars: 0, pillars: {} };

  let wSum = 0;
  let totalW = 0;
  let avail = 0;
  const anyWeightPos = ABUNDANCE_CATEGORIES.some((cat) => Number(state.catWeights[cat.id] ?? 0) > 0);

  for (const cat of ABUNDANCE_CATEGORIES) {
    const val = p[cat.id];
    if (val === null || val === undefined || !Number.isFinite(val)) continue;
    avail += 1;
    const w = anyWeightPos ? Number(state.catWeights[cat.id] ?? 0) : 1;
    if (w > 0) {
      wSum += val * w;
      totalW += w;
    }
  }

  // If user zeroed out all available categories for this division, average available categories equally
  if (totalW === 0 && avail > 0) {
    for (const cat of ABUNDANCE_CATEGORIES) {
      const val = p[cat.id];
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

/* ==================== 30 DIRECT-FROM-SOURCE NATIONAL MAP LAYERS ==================== */
const MAP_LAYERS = [
  // ---- Group 1: Overall Index ----
  {
    id: "overall_index",
    group: "Overall Index",
    name: "\"How Are We Doing?\" — Physical Baseline Index (0–100)",
    shortName: "How Are We Doing?",
    scale: "index",
    fixedDomain: { min: 0, mid: 50, max: 100 },
    swatch: "#0f5c52",
    sourceLabel: "ABS, CER, AIHW, DSS & NPI Density (CC BY 4.0 / 2.5 AU)",
    sourceUrl: "https://data.api.abs.gov.au/",
    description:
      "Composite of physical and socio-economic indicators per electorate (ABS, CER, AIHW, DSS, and area-normalised NPI density), measuring local conditions rather than MPs or parties. Uses clipped p5–p95 scaling across 5 user-adjustable pillars.",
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

  // ---- Group 1B: Headline vs. Reality ----
  {
    id: "unemployment_payment_rate_pct",
    group: "Headline vs. Reality",
    name: "Unemployment-Payment Rate (JobSeeker + YA-Other % of Labour Force)",
    shortName: "Unemp. Payments %",
    scale: "pressure",
    swatch: "#be123c",
    sourceLabel: "DSS Sep 2026 ÷ JSA SALM Labour Force (CC BY 2.5 AU / 4.0)",
    sourceUrl: "https://data.gov.au/dataset/ds-dga-cff2ae8a-55e4-47db-a66d-e177fe0ac6a0",
    description:
      "Total DSS JobSeeker + Youth Allowance (Other) recipients divided by local SALM labour force. Captures part-time/1-hour casual earners and partial-capacity exemptions omitted from narrow ILO headline unemployment.",
    getUnit: () => "% of labour force",
    getValue(key) {
      const d = state.headlineVsReality?.by_division_key?.[key];
      return d && d.unemployment_payment_rate_pct != null ? Number(d.unemployment_payment_rate_pct) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 2)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 1)}%`;
    },
  },
  {
    id: "working_age_support_pct_residents",
    group: "Headline vs. Reality",
    name: "Broad Working-Age Income Support (% of Residents)",
    shortName: "Working-Age Support",
    scale: "pressure",
    swatch: "#9f1239",
    sourceLabel: "DSS Sep 2026 (JS + YA-Other + DSP + PPS + Carer) ÷ ABS ERP",
    sourceUrl: "https://data.gov.au/dataset/ds-dga-cff2ae8a-55e4-47db-a66d-e177fe0ac6a0",
    description:
      "Combined JobSeeker, Youth Allowance (Other), Disability Support Pension, Parenting Payment Single, and Carer Payment recipients per 100 residents (excluding Age Pension & Students). Includes recipients working part-time.",
    getUnit: () => "% of resident population",
    getValue(key) {
      const d = state.headlineVsReality?.by_division_key?.[key];
      return d && d.working_age_support_pct_residents != null ? Number(d.working_age_support_pct_residents) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}%`;
    },
  },
  {
    id: "bond_vs_cpi_rent_gap_pp",
    group: "Headline vs. Reality",
    name: "New-Lease Rent Surge vs. Official CPI Rent (+pp Gap)",
    shortName: "Bond vs. CPI Rent Gap",
    scale: "pressure",
    swatch: "#b45309",
    sourceLabel: "2026 State Rental Bonds (NSW/VIC/SA) vs. ABS 5-Yr CPI Rent",
    sourceUrl: "https://www.fairtrading.nsw.gov.au/about-fair-trading/data-and-statistics/rental-bond-data",
    description:
      "Percentage-point difference between 2021–2026 new-lease bond rent growth and 5-year ABS CPI Rent across the 94 NSW, VIC, and SA divisions with open bond registers (other states and territories are left blank).",
    getUnit: () => "pp above 5-yr CPI rent",
    getValue(key) {
      const d = state.headlineVsReality?.by_division_key?.[key];
      return d && d.bond_vs_cpi_rent_gap_pp != null ? Number(d.bond_vs_cpi_rent_gap_pp) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "No bond register" : `${val >= 0 ? "+" : ""}${fmtNum(val, 1)} pp`;
    },
    formatTick(val) {
      return `${val >= 0 ? "+" : ""}${fmtNum(val, 0)}pp`;
    },
  },
  {
    id: "local_rent_to_local_wage_pct",
    group: "Headline vs. Reality",
    name: "Local 2026 Rent vs. Local Median Wage (%)",
    shortName: "Rent / Local Wage",
    scale: "pressure",
    swatch: "#b91c1c",
    sourceLabel: "2026 Local Median Rent ÷ ATO FY 2023–24 Median Weekly Wage",
    sourceUrl: "https://data.gov.au/",
    description:
      "Local 2026 weekly median rent as a percentage of the electorate's ATO median weekly wage, comparing local rents with typical local pay.",
    getUnit: () => "% of local median wage",
    getValue(key) {
      const d = state.headlineVsReality?.by_division_key?.[key];
      return d && d.local_rent_to_local_wage_pct != null ? Number(d.local_rent_to_local_wage_pct) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}%`;
    },
  },
  {
    id: "mean_to_median_income_ratio",
    group: "Headline vs. Reality",
    name: "\"Average\" vs. Median Income Skew (Mean ÷ Median ×)",
    shortName: "Mean / Median Income",
    scale: "pressure",
    swatch: "#7c3aed",
    sourceLabel: "ATO Taxation Statistics FY 2023–24 (CC BY 4.0)",
    sourceUrl: "https://data.gov.au/",
    description:
      "Ratio of mean taxable income to median taxable income in each electorate. Higher ratios indicate that high earners pull the mean well above the median.",
    getUnit: () => "× median income",
    getValue(key) {
      const d = state.headlineVsReality?.by_division_key?.[key];
      return d && d.mean_to_median_income_ratio != null ? Number(d.mean_to_median_income_ratio) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 2)}×`;
    },
    formatTick(val) {
      return `${fmtNum(val, 1)}×`;
    },
  },

  // ---- Group 2: Housing Affordability & Living Floor ----
  {
    id: "rungs_affordable_30pct",
    group: "Housing Affordability & Living Floor",
    name: "Who Can Afford to Live Here (Rungs / 9 at 30%)",
    shortName: "Affordability Rungs",
    scale: "abundance",
    fixedDomain: { min: 0, mid: 4.5, max: 9 },
    swatch: "#0f766e",
    sourceLabel: "NSW/VIC/SA Open Bonds, ABS CPI & Fair Work / Services Australia (2026)",
    sourceUrl: "https://data.api.abs.gov.au/",
    description:
      "How many of 9 everyday income rungs (from solo JobSeeker to Nurse and Teacher) can afford local 2026 median rent. Affordable = rent at 30% or less of gross weekly pay (the standard ABS/AIHW housing-stress benchmark); over 30% = rental stress.",
    getUnit: () => "rungs of 9 affordable (rent ≤30% of pay)",
    getValue(key) {
      const d = state.housingLivingFloor?.by_division_key?.[key];
      return d && d.rungs_affordable_30pct != null ? Number(d.rungs_affordable_30pct) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 0)} / 9 rungs`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}/9`;
    },
  },
  {
    id: "min_wage_rent_share_pct",
    group: "Housing Affordability & Living Floor",
    name: "Minimum-Wage Rent Burden (% of $1,005/wk)",
    shortName: "Min-Wage Rent Burden",
    scale: "pressure",
    swatch: "#b91c1c",
    sourceLabel: "Fair Work Minimum Wage & 2026 Open Bonds / ABS CPI",
    sourceUrl: "https://www.fairwork.gov.au/pay-and-wages/minimum-wages",
    description:
      "Share of full-time National Minimum Wage ($1,004.90/wk) consumed by local 2026 median weekly rent. Above 30% indicates housing stress.",
    getUnit: () => "% of $1,005/wk",
    getValue(key) {
      const d = state.housingLivingFloor?.by_division_key?.[key];
      return d && d.min_wage_rent_share_pct != null ? Number(d.min_wage_rent_share_pct) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}%`;
    },
  },
  {
    id: "jobseeker_solo_rent_share_pct",
    group: "Housing Affordability & Living Floor",
    name: "JobSeeker Solo Rent Burden (% of $524/wk incl. CRA)",
    shortName: "JobSeeker Rent Burden",
    scale: "pressure",
    swatch: "#991b1b",
    sourceLabel: "Services Australia Sep 2026 Rates & 2026 Open Bonds / ABS CPI",
    sourceUrl: "https://www.servicesaustralia.gov.au/how-much-jobseeker-payment-you-can-get",
    description:
      "Share of solo JobSeeker + maximum Commonwealth Rent Assistance ($524.35/wk) consumed by local 2026 median rent. Over 100% means rent exceeds total weekly income.",
    getUnit: () => "% of $524/wk",
    getValue(key) {
      const d = state.housingLivingFloor?.by_division_key?.[key];
      return d && d.jobseeker_solo_rent_share_pct != null ? Number(d.jobseeker_solo_rent_share_pct) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}%`;
    },
  },
  {
    id: "rent_to_mortgage_pct",
    group: "Housing Affordability & Living Floor",
    name: "Rent vs. Local Mortgage Ratio (%)",
    shortName: "Rent vs. Mortgage",
    scale: "pressure",
    swatch: "#c2410c",
    sourceLabel: "ABS Census 2021 CED C21_G02_CED (CC BY 4.0)",
    sourceUrl: "https://data.api.abs.gov.au/",
    description:
      "Annualised local median rent expressed as a percentage of local median monthly mortgage repayment (Census G02). Values near or above 100% show renters paying roughly as much as existing mortgage holders.",
    getUnit: () => "% of median mortgage",
    getValue(key) {
      const d = state.housingLivingFloor?.by_division_key?.[key];
      return d && d.rent_to_mortgage_pct != null ? Number(d.rent_to_mortgage_pct) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}%`;
    },
  },
  {
    id: "high_rent_pct",
    group: "Housing Affordability & Living Floor",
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
    id: "high_mortgage_pct",
    group: "Housing Affordability & Living Floor",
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
    id: "social_housing_pct",
    group: "Housing Affordability & Living Floor",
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

  // ---- Group 3: Housing Supply, Population & Crowding ----
  {
    id: "housing_approvals_rate",
    group: "Housing Supply, Population & Crowding",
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
    id: "approvals_per_1k_residents",
    group: "Housing Supply, Population & Crowding",
    name: "New Homes Approved per 1,000 Residents",
    shortName: "Approvals / 1k Residents",
    scale: "abundance",
    swatch: "#0d9488",
    sourceLabel: "ABS BA_SA2 & ABS ERP 2025 (CC BY 4.0)",
    sourceUrl: "https://data.api.abs.gov.au/",
    description:
      "Rolling 12-month residential dwelling approvals per 1,000 estimated residents (2025 ERP), covering all 150 divisions including Bullwinkel.",
    getUnit: () => "approvals / 1k residents",
    getValue(key) {
      const d = state.housingLivingFloor?.by_division_key?.[key];
      return d && d.approvals_per_1k_residents != null ? Number(d.approvals_per_1k_residents) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)} / 1k`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}/1k`;
    },
  },
  {
    id: "new_residents_per_approved_home",
    group: "Housing Supply, Population & Crowding",
    name: "Population Growth vs. New Homes (New Residents / Approval)",
    shortName: "Residents per Approval",
    scale: "pressure",
    swatch: "#b45309",
    sourceLabel: "ABS Annual ERP (2024–2025) & ABS BA_SA2 (CC BY 4.0)",
    sourceUrl: "https://data.api.abs.gov.au/",
    description:
      "1-year Estimated Resident Population growth divided by 12-month dwelling approvals. Higher ratios indicate population growing faster than new homes are approved.",
    getUnit: () => "new residents / approval",
    getValue(key) {
      const d = state.housingLivingFloor?.by_division_key?.[key];
      return d && d.new_residents_per_approved_home != null ? Number(d.new_residents_per_approved_home) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 2)} / home`;
    },
    formatTick(val) {
      return `${fmtNum(val, 1)}`;
    },
  },
  {
    id: "higher_density_share",
    group: "Housing Supply, Population & Crowding",
    name: "Higher-Density Approvals (% attached)",
    shortName: "Higher-Density Share",
    scale: "abundance",
    swatch: "#0284c7",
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
    id: "people_per_occupied_dwelling",
    group: "Housing Supply, Population & Crowding",
    name: "People per Occupied Dwelling (Crowding)",
    shortName: "People / Dwelling",
    scale: "pressure",
    swatch: "#9a3412",
    sourceLabel: "ABS Census 2021 CED G01 & G36 (CC BY 4.0)",
    sourceUrl: "https://data.api.abs.gov.au/",
    description:
      "Total enumerated population divided by occupied private dwellings (Census 2021). Higher figures reflect larger household sizes or crowding pressure.",
    getUnit: () => "people / occupied dwelling",
    getValue(key) {
      const d = state.housingLivingFloor?.by_division_key?.[key];
      return d && d.people_per_occupied_dwelling != null ? Number(d.people_per_occupied_dwelling) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 2)}`;
    },
    formatTick(val) {
      return `${fmtNum(val, 1)}`;
    },
  },
  {
    id: "unoccupied_dwelling_pct",
    group: "Housing Supply, Population & Crowding",
    name: "Unoccupied Dwellings (%)",
    shortName: "Unoccupied Dwellings",
    scale: "pressure",
    swatch: "#b45309",
    sourceLabel: "ABS Census 2021 CED C21_G36_CED (CC BY 4.0)",
    sourceUrl: "https://data.api.abs.gov.au/",
    description:
      "Share of private dwellings unoccupied on Census night (includes holiday homes, short-stay rentals, dwellings between tenants/renovations, and vacant stock).",
    getUnit: () => "% of private dwellings",
    getValue(key) {
      const d = state.housingLivingFloor?.by_division_key?.[key];
      return d && d.unoccupied_dwelling_pct != null ? Number(d.unoccupied_dwelling_pct) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}%`;
    },
  },

  // ---- Group 4: Income, Tax & Labour ----
  {
    id: "median_taxable_income_aud",
    group: "Income, Tax & Labour",
    name: "Median Taxable Income (ATO FY 2023–24)",
    shortName: "Median Taxable Income",
    scale: "abundance",
    swatch: "#0f5c52",
    sourceLabel: "ATO Taxation Statistics FY 2023–24 Table 25 (CC BY 3.0 AU)",
    sourceUrl: "https://data.gov.au/",
    description:
      "Taxpayer-weighted median individual taxable income from ATO FY 2023–24 postcode tax statistics mapped across all 150 federal divisions.",
    getUnit: () => "AUD / year",
    getValue(key) {
      const d = state.incomeLabour?.by_division_key?.[key];
      return d && d.median_taxable_income_aud != null ? Number(d.median_taxable_income_aud) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : fmtAudExact(val);
    },
    formatTick(val) {
      return `$${Math.round(val / 1000)}k`;
    },
  },
  {
    id: "net_rent_loss_share_pct",
    group: "Income, Tax & Labour",
    name: "Landlord Negative Gearing (% of Rental Filers)",
    shortName: "Negative Gearing %",
    scale: "pressure",
    swatch: "#9f1239",
    sourceLabel: "ATO Taxation Statistics FY 2023–24 Table 6B (CC BY 3.0 AU)",
    sourceUrl: "https://data.gov.au/",
    description:
      "Share of individuals declaring rental income who reported a net rental loss (negatively geared) in ATO FY 2023–24 returns.",
    getUnit: () => "% of rental filers",
    getValue(key) {
      const d = state.incomeLabour?.by_division_key?.[key];
      return d && d.net_rent_loss_share_pct != null ? Number(d.net_rent_loss_share_pct) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}%`;
    },
  },
  {
    id: "unemployment_rate_pct",
    group: "Income, Tax & Labour",
    name: "Unemployment Rate (JSA SALM Jun 2026)",
    shortName: "Unemployment Rate",
    scale: "pressure",
    swatch: "#b91c1c",
    sourceLabel: "Jobs & Skills Australia SALM Jun 2026 (CC BY 4.0)",
    sourceUrl: "https://www.jobsandskills.gov.au/data/small-area-labour-markets",
    description:
      "Official smoothed Small Area Labour Markets (SALM Jun 2026) unemployment rate aggregated from SA2 unemployed & labour force counts across all 150 divisions.",
    getUnit: () => "% of labour force",
    getValue(key) {
      const d = state.incomeLabour?.by_division_key?.[key];
      return d && d.unemployment_rate_pct != null ? Number(d.unemployment_rate_pct) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 2)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 1)}%`;
    },
  },
  {
    id: "jobseeker_to_unemployed_ratio",
    group: "Income, Tax & Labour",
    name: "JobSeeker vs. Headline Unemployment Ratio (×)",
    shortName: "JobSeeker / Unemployed",
    scale: "pressure",
    swatch: "#be123c",
    sourceLabel: "DSS Sep 2026 vs. JSA SALM Jun 2026",
    sourceUrl: "https://data.gov.au/dataset/ds-dga-cff2ae8a-55e4-47db-a66d-e177fe0ac6a0",
    description:
      "Ratio of DSS JobSeeker recipients (Sep 2026) to headline SALM unemployed people (Jun 2026). Values above 1.0× reflect part-time workers and partial-capacity recipients who remain on JobSeeker.",
    getUnit: () => "× headline unemployed",
    getValue(key) {
      const d = state.incomeLabour?.by_division_key?.[key];
      return d && d.jobseeker_to_unemployed_ratio != null ? Number(d.jobseeker_to_unemployed_ratio) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 2)}×`;
    },
    formatTick(val) {
      return `${fmtNum(val, 1)}×`;
    },
  },
  {
    id: "concession_cards_per_100_residents",
    group: "Income, Tax & Labour",
    name: "Concession-Card Reliance (Cards per 100 Residents)",
    shortName: "Concession Cards / 100",
    scale: "pressure",
    swatch: "#9a3412",
    sourceLabel: "DSS Sep 2026 & ABS Population (CC BY 2.5 AU)",
    sourceUrl: "https://data.gov.au/dataset/ds-dga-cff2ae8a-55e4-47db-a66d-e177fe0ac6a0",
    description:
      "Total Pensioner Concession, Health Care, and Low Income Health Care Cards per 100 resident population.",
    getUnit: () => "cards / 100 residents",
    getValue(key) {
      const d = state.incomeLabour?.by_division_key?.[key];
      return d && d.concession_cards_per_100_residents != null ? Number(d.concession_cards_per_100_residents) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)} / 100`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}/100`;
    },
  },
  {
    id: "dss_rent_assistance",
    group: "Income, Tax & Labour",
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
    id: "seifa_irsad",
    group: "Income, Tax & Labour",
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
    id: "seifa_ieo_minus_ier",
    group: "Income, Tax & Labour",
    name: "Education vs. Wealth Split (SEIFA IEO − IER)",
    shortName: "SEIFA IEO − IER",
    scale: "diverging",
    swatch: "#3730a3",
    sourceLabel: "ABS SEIFA 2021 SA2→CED (CC BY 4.0)",
    sourceUrl: "https://data.api.abs.gov.au/",
    description:
      "Difference between the SEIFA Index of Education and Occupation (IEO) and the Index of Economic Resources (IER). Positive scores indicate higher education and occupation scores relative to household wealth; negative scores indicate the reverse.",
    getUnit: () => "IEO − IER index pts",
    getValue(key) {
      return getSeifaIeoMinusIer(key);
    },
    formatValue(val) {
      if (val === null || val === undefined) return "—";
      return `${val > 0 ? "+" : ""}${fmtNum(val, 1)}`;
    },
    formatTick(val) {
      return `${val > 0 ? "+" : ""}${fmtNum(val, 0)}`;
    },
  },
  {
    id: "gender_income_gap_pct",
    group: "Income, Tax & Labour",
    name: "Gender Income Gap (%)",
    shortName: "Gender Income Gap",
    scale: "pressure",
    swatch: "#b91c1c",
    sourceLabel: "ABS Census 2021 C21_G17_CED (CC BY 4.0)",
    sourceUrl: "https://data.api.abs.gov.au/",
    description:
      "Percentage difference between male and female median weekly personal income across all 150 federal divisions, computed as (Male median - Female median) / Male median.",
    getUnit: () => "% gap (lower is narrower)",
    getValue(key) {
      const pg = state.payGaps?.by_division_key?.[key];
      return pg && pg.gender_income_gap_pct != null ? Number(pg.gender_income_gap_pct) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}%`;
    },
  },
  {
    id: "income_gini_2024",
    group: "Income, Tax & Labour",
    name: "Income Inequality (Gini)",
    shortName: "Income Gini",
    scale: "pressure",
    swatch: "#c2410c",
    sourceLabel: "ABS Personal Income in Australia 2023-24 (CC BY 4.0)",
    sourceUrl: "https://www.abs.gov.au/statistics/labour/earnings-and-working-conditions/personal-income-australia",
    description:
      "Gini coefficient of total personal income (0 = complete equality, 1 = maximum concentration) weighted from SA2 to all 150 divisions from ABS Personal Income 2023-24.",
    getUnit: () => "Gini index (0 to 1)",
    getValue(key) {
      const pg = state.payGaps?.by_division_key?.[key];
      return pg && pg.income_gini_2024 != null ? Number(pg.income_gini_2024) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : fmtNum(val, 3);
    },
    formatTick(val) {
      return fmtNum(val, 2);
    },
  },
  {
    id: "capital_income_share_pct",
    group: "Income, Tax & Labour",
    name: "Capital vs. Wage Income Share (%)",
    shortName: "Capital Income Share",
    scale: "neutral",
    swatch: "#312e81",
    sourceLabel: "ABS Personal Income in Australia 2023-24 (CC BY 4.0)",
    sourceUrl: "https://www.abs.gov.au/statistics/labour/earnings-and-working-conditions/personal-income-australia",
    description:
      "Investment income (dividends, interest, net rent, and capital distributions) as a share of total personal income across all 150 divisions.",
    getUnit: () => "% of total income",
    getValue(key) {
      const pg = state.payGaps?.by_division_key?.[key];
      return pg && pg.capital_income_share_pct != null ? Number(pg.capital_income_share_pct) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}%`;
    },
  },
  {
    id: "seifa_irsad_score",
    group: "Income, Tax & Labour",
    name: "Socio-Economic Advantage (SEIFA IRSAD)",
    shortName: "SEIFA IRSAD Score",
    scale: "abundance",
    swatch: "#0f5c52",
    sourceLabel: "ABS SEIFA 2021 CED & SA2 (CC BY 4.0)",
    sourceUrl: "https://www.abs.gov.au/statistics/people/people-and-communities/socio-economic-indexes-areas-seifa-australia",
    description:
      "ABS Index of Relative Socio-economic Advantage and Disadvantage across all 150 electorates (national mean = 1,000; higher indicates greater relative advantage).",
    getUnit: () => "IRSAD score (mean 1000)",
    getValue(key) {
      const pg = state.payGaps?.by_division_key?.[key];
      if (pg && pg.seifa_irsad_score != null) return Number(pg.seifa_irsad_score);
      const sf = state.mobilityWaits?.by_division_key?.[key]?.seifa;
      const v = sf?.irsad_score ?? sf?.irsad ?? sf?.irsad_mean;
      return v != null ? Number(v) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : fmtNum(val, 0);
    },
    formatTick(val) {
      return fmtNum(val, 0);
    },
  },

  // ---- Group 5: Clean Energy & Environment ----
  {
    id: "solar_per_dwelling",
    group: "Clean Energy & Environment",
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
    group: "Clean Energy & Environment",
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
    id: "epbc_referrals_count",
    group: "Clean Energy & Environment",
    name: "EPBC Environmental Referrals (count)",
    shortName: "EPBC Referrals",
    scale: "neutral",
    swatch: "#475569",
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
    id: "npi_per_100sqkm",
    group: "Clean Energy & Environment",
    name: "Industrial Pollutant Density (NPI / 100 km²)",
    shortName: "NPI Density",
    scale: "pressure",
    logScale: true,
    swatch: "#7c2d12",
    sourceLabel: "DCCEEW National Pollutant Inventory & ABS Area (CC BY 4.0)",
    sourceUrl: "https://www.dcceew.gov.au/environment/protection/npi",
    description:
      "Density of National Pollutant Inventory reporting facilities per 100 km², adjusting for electorate land area.",
    getUnit: () => "facilities / 100 km²",
    getValue(key) {
      return getNpiPer100SqKm(key);
    },
    formatValue(val) {
      if (val === null || val === undefined) return "—";
      return val >= 10 ? `${fmtNum(val, 1)} / 100 km²` : `${fmtNum(val, 2)} / 100 km²`;
    },
    formatTick(val) {
      return val >= 10 ? `${fmtNum(val, 0)}` : `${fmtNum(val, 1)}`;
    },
  },

  // ---- Group 6: Mobility, Health & Parliament ----
  {
    id: "pad_asr_per_100k",
    group: "Mobility, Health & Parliament",
    name: "Potentially Avoidable Deaths (Age-Adjusted / 100k)",
    shortName: "Avoidable Deaths",
    scale: "pressure",
    swatch: "#991b1b",
    sourceLabel: "AIHW MORT Books SA3 (2020–2024, CC BY 4.0)",
    sourceUrl: "https://www.aihw.gov.au/reports/life-expectancy-deaths/mort-books/contents/mort-books",
    description:
      "Age-standardised rate of potentially avoidable deaths under age 75 per 100,000 residents (2020–2024 pooled). Adjusting for age allows electorates with older populations to be compared directly with younger ones.",
    getUnit: () => "age-adjusted deaths / 100k",
    getValue(key) {
      const d = state.medicareHealth?.by_division_key?.[key];
      return d && d.pad_asr_per_100k != null ? Number(d.pad_asr_per_100k) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)} / 100k`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}`;
    },
  },
  {
    id: "gp_avg_oop_aud",
    group: "Mobility, Health & Parliament",
    name: "Medicare GP Out-of-Pocket Gap ($ / visit, 2024–25)",
    shortName: "GP Gap Fee ($)",
    scale: "pressure",
    swatch: "#b45309",
    sourceLabel: "AIHW Medicare Across Local Areas SA3 (2024–25, CC BY 4.0)",
    sourceUrl: "https://www.aihw.gov.au/reports/primary-health-care/medicare-subsidised-gp-allied-health-specialist/data",
    description:
      "Average patient out-of-pocket gap fee per Medicare-subsidised GP attendance across all GP visits (including $0 bulk-billed visits), apportioned from 340 SA3s via 2025 population weights.",
    getUnit: () => "$ / GP visit",
    getValue(key) {
      const d = state.medicareHealth?.by_division_key?.[key];
      return d && d.gp_avg_oop_aud != null ? Number(d.gp_avg_oop_aud) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `$${fmtNum(val, 2)}/visit`;
    },
    formatTick(val) {
      return `$${fmtNum(val, 0)}`;
    },
  },
  {
    id: "specialist_avg_oop_aud",
    group: "Mobility, Health & Parliament",
    name: "Medicare Specialist Out-of-Pocket Gap ($ / visit, 2024–25)",
    shortName: "Specialist Gap ($)",
    scale: "pressure",
    swatch: "#be123c",
    sourceLabel: "AIHW Medicare Across Local Areas SA3 (2024–25, CC BY 4.0)",
    sourceUrl: "https://www.aihw.gov.au/reports/primary-health-care/medicare-subsidised-gp-allied-health-specialist/data",
    description:
      "Average patient out-of-pocket gap fee per Medicare-subsidised specialist attendance across all visits (2024–25). Nationally, Medicare covers 55.9% of specialist fees.",
    getUnit: () => "$ / specialist visit",
    getValue(key) {
      const d = state.medicareHealth?.by_division_key?.[key];
      return d && d.specialist_avg_oop_aud != null ? Number(d.specialist_avg_oop_aud) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `$${fmtNum(val, 2)}/visit`;
    },
    formatTick(val) {
      return `$${fmtNum(val, 0)}`;
    },
  },
  {
    id: "gp_services_per_person",
    group: "Mobility, Health & Parliament",
    name: "GP Attendances per Person (Annual, 2024–25)",
    shortName: "GP Visits / Person",
    scale: "neutral",
    swatch: "#475569",
    sourceLabel: "AIHW Medicare Across Local Areas SA3 (2024–25, CC BY 4.0)",
    sourceUrl: "https://www.aihw.gov.au/reports/primary-health-care/medicare-subsidised-gp-allied-health-specialist/data",
    description:
      "Average Medicare-subsidised GP attendances per resident per year (2024–25). Very low counts in remote electorates reflect GP scarcity rather than lower need.",
    getUnit: () => "GP visits / person / yr",
    getValue(key) {
      const d = state.medicareHealth?.by_division_key?.[key];
      return d && d.gp_services_per_person != null ? Number(d.gp_services_per_person) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 2)} / yr`;
    },
    formatTick(val) {
      return `${fmtNum(val, 1)}`;
    },
  },
  {
    id: "gp_fte_per_100k",
    group: "Mobility, Health & Parliament",
    name: "Clinical GPs per 100k Residents (NHWDS 2025)",
    shortName: "Clinical GPs / 100k",
    scale: "abundance",
    swatch: "#047857",
    sourceLabel: "DoHDA National Health Workforce Dataset SA3 (NHWDS 2025, CC BY 4.0)",
    sourceUrl: "https://hwd.health.gov.au/resources/information/datatool.html",
    description:
      "Employed Specialist General Practitioners (Clinical FTE, 40 hrs/wk = 1 FTE) per 100,000 residents by primary practice location, apportioned from 335 SA3s across all 150 divisions.",
    getUnit: () => "Clinical GP FTE / 100k",
    getValue(key) {
      const d = state.medicareHealth?.by_division_key?.[key];
      return d && d.gp_fte_per_100k != null ? Number(d.gp_fte_per_100k) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)} / 100k`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}`;
    },
  },
  {
    id: "gp_visits_per_gp_fte_per_week",
    group: "Mobility, Health & Parliament",
    name: "GP Workload (Weekly Resident Visits / Local GP FTE)",
    shortName: "GP Workload / Wk",
    scale: "pressure",
    swatch: "#c2410c",
    sourceLabel: "AIHW Medicare (2024–25) ÷ DoHDA NHWDS Clinical GP FTE (2025)",
    sourceUrl: "https://hwd.health.gov.au/resources/information/datatool.html",
    description:
      "Weekly Medicare-subsidised GP visits by division residents divided by local Clinical GP FTE. Higher ratios indicate fewer local GPs relative to resident visits, including outer-suburban and regional areas where patients travel to nearby clinics.",
    getUnit: () => "visits / GP FTE / wk",
    getValue(key) {
      const d = state.medicareHealth?.by_division_key?.[key];
      return d && d.gp_visits_per_gp_fte_per_week != null ? Number(d.gp_visits_per_gp_fte_per_week) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)} / wk`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}`;
    },
  },
  {
    id: "avg_age_est_years",
    group: "Mobility, Health & Parliament",
    name: "Average Resident Age (Years, Age Control)",
    shortName: "Average Age",
    scale: "neutral",
    swatch: "#475569",
    sourceLabel: "ABS Census 2021 CED G01/G02 & AIHW SA3 (CC BY 4.0)",
    sourceUrl: "https://data.api.abs.gov.au/",
    description:
      "Estimated average resident age per electorate (from 11 ABS Census age bands). Correlates strongly with crude mortality (r = +0.85), while age-standardised avoidable deaths show little correlation with age (r = +0.10).",
    getUnit: () => "years",
    getValue(key) {
      const d = state.medicareHealth?.by_division_key?.[key];
      return d && d.avg_age_est_years != null ? Number(d.avg_age_est_years) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)} yrs`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}y`;
    },
  },
  {
    id: "commute_active_public",
    group: "Mobility, Health & Parliament",
    name: "Active & Public Commute (% public transport/walk/cycle)",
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
    id: "car_locked_pct",
    group: "Mobility, Health & Parliament",
    name: "Car-Locked Workers (% Driving, Excl. WFH)",
    shortName: "Car-Locked Workers",
    scale: "pressure",
    swatch: "#c2410c",
    sourceLabel: "ABS Census 2021 CED C21_G62_CED (CC BY 4.0)",
    sourceUrl: "https://data.api.abs.gov.au/",
    description:
      "Share of all employed workers who both cannot work from home and commute by private car, computed as (1 − WFH%) × Car%. Measures structural car dependency.",
    getUnit: () => "% of employed workers",
    getValue(key) {
      return getCarLockedPct(key);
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
    group: "Mobility, Health & Parliament",
    name: "Disability Need for Assistance (%)",
    shortName: "Disability Need",
    scale: "neutral",
    swatch: "#475569",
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
  // ---- Group: Fuel, Food & Insurance (Cost of Living) ----
  {
    id: "ulp_median_cpl",
    group: "Fuel, Food & Insurance (Cost of Living)",
    name: "Unleaded Petrol Median Price (c/L)",
    shortName: "Unleaded Petrol (c/L)",
    scale: "pressure",
    swatch: "#b45309",
    sourceLabel: "WA FuelWatch, QLD FPP & NSW FuelCheck (CC BY 4.0 / Public Data)",
    sourceUrl: "https://www.aip.com.au/pricing/terminal-gate-prices",
    description:
      "Median station retail unleaded petrol (ULP/U91) price in cents per litre across 95 WA, QLD, NSW, and ACT electorates (4,739 stations mapped; VIC, SA, TAS, and NT left blank where no open station feed is published).",
    getUnit: () => "c/L",
    getValue(key) {
      const f = state.fuelExcise?.by_division_key?.[key];
      return f && f.station_data_available && f.ulp_median_cpl != null ? Number(f.ulp_median_cpl) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)} c/L`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}c`;
    },
  },
  {
    id: "ulp_margin_above_tgp_cpl",
    group: "Fuel, Food & Insurance (Cost of Living)",
    name: "Fuel Retail Margin Over Wholesale TGP (c/L)",
    shortName: "Fuel Retail Margin",
    scale: "pressure",
    swatch: "#b91c1c",
    sourceLabel: "State Fuel Registers vs. AIP Terminal Gate Price",
    sourceUrl: "https://www.aip.com.au/pricing/terminal-gate-prices",
    description:
      "Electorate median retail ULP price minus the state capital AIP Terminal Gate Price (which already includes 53.7 c/L federal excise and 10% GST). Shows local retail mark-up above wholesale across 95 WA, QLD, NSW, and ACT divisions.",
    getUnit: () => "c/L over TGP",
    getValue(key) {
      const f = state.fuelExcise?.by_division_key?.[key];
      return f && f.station_data_available && f.ulp_margin_above_tgp_cpl != null ? Number(f.ulp_margin_above_tgp_cpl) : null;
    },
    formatValue(val) {
      if (val === null || val === undefined) return "—";
      return `${val >= 0 ? "+" : ""}${fmtNum(val, 1)} c/L`;
    },
    formatTick(val) {
      return `${val >= 0 ? "+" : ""}${fmtNum(val, 0)}c`;
    },
  },
  {
    id: "food_vs_wage_gap_pp",
    group: "Fuel, Food & Insurance (Cost of Living)",
    name: "State Grocery Inflation Above Wages (5-Yr pp)",
    shortName: "Food vs. Wage Gap",
    scale: "pressure",
    swatch: "#b45309",
    sourceLabel: "ABS CPI Food & WPI (2021–2026 Q3, CC BY 4.0)",
    sourceUrl: "https://data.api.abs.gov.au/",
    description:
      "Percentage-point gap by which 5-year state capital Food CPI outpaced state Wage Price Index growth (2021–2026 Q3). Mapped across all 150 divisions by state because no open postcode supermarket price register exists.",
    getUnit: () => "pp above wages (5y)",
    getValue(key) {
      const div = state.dataset?.divisions?.[key];
      const stAbbr = Object.entries(STATE_FULL_NAMES).find(([, full]) => full === (div?.state || "").toLowerCase())?.[0];
      const row = stAbbr ? state.foodPrices?.by_state?.[stAbbr] : null;
      return row && row.food_vs_wage_gap_pp != null ? Number(row.food_vs_wage_gap_pp) : null;
    },
    formatValue(val) {
      if (val === null || val === undefined) return "—";
      return `${val >= 0 ? "+" : ""}${fmtNum(val, 1)} pp`;
    },
    formatTick(val) {
      return `${val >= 0 ? "+" : ""}${fmtNum(val, 1)}pp`;
    },
  },
  {
    id: "insurance_cpi_5y_pct",
    group: "Fuel, Food & Insurance (Cost of Living)",
    name: "State Insurance CPI 5-Year Surge (%)",
    shortName: "Insurance CPI (5y)",
    scale: "pressure",
    swatch: "#b91c1c",
    sourceLabel: "ABS CPI Insurance Sub-Group (2021–2026 Q3, CC BY 4.0)",
    sourceUrl: "https://data.api.abs.gov.au/",
    description:
      "Five-year state capital Consumer Price Index rise for insurance (home, car, and health combined, 2021–2026 Q3). Mapped by state across all 150 divisions.",
    getUnit: () => "% 5-yr CPI rise",
    getValue(key) {
      const div = state.dataset?.divisions?.[key];
      const stAbbr = Object.entries(STATE_FULL_NAMES).find(([, full]) => full === (div?.state || "").toLowerCase())?.[0];
      const row = stAbbr ? state.insurance?.cpi_insurance?.by_state?.[stAbbr] : null;
      return row && row.insurance_5y_pct != null ? Number(row.insurance_5y_pct) : null;
    },
    formatValue(val) {
      if (val === null || val === undefined) return "—";
      return `+${fmtNum(val, 1)}%`;
    },
    formatTick(val) {
      return `+${fmtNum(val, 0)}%`;
    },
  },
  {
    id: "home_insurance_claims_ratio_pct",
    group: "Fuel, Food & Insurance (Cost of Living)",
    name: "State Home Insurance Claims Payout Ratio (%)",
    shortName: "Home Claims Payout %",
    scale: "neutral",
    swatch: "#475569",
    sourceLabel: "APRA General Insurance Performance Statistics (Sep 2026)",
    sourceUrl: "https://www.apra.gov.au/statistics",
    description:
      "Incurred home and contents claims as a percentage of insurance revenue by state over the 4 quarters to September 2026 (APRA Householders class). Higher ratios reflect catastrophe claims years such as QLD and NT; lower ratios indicate wider insurer margins.",
    getUnit: () => "% paid in claims",
    getValue(key) {
      const div = state.dataset?.divisions?.[key];
      const stAbbr = Object.entries(STATE_FULL_NAMES).find(([, full]) => full === (div?.state || "").toLowerCase())?.[0];
      const row = stAbbr ? state.insurance?.general_insurance?.by_class?.home_and_contents?.by_state?.[stAbbr] : null;
      return row && row.claims_payout_ratio_pct != null ? Number(row.claims_payout_ratio_pct) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}%`;
    },
  },
  // ---- Group: Education & Schools (ACARA 2025 + ABS Census + ATO HELP) ----
  {
    id: "weighted_mean_icsea",
    group: "Education & Schools (ACARA 2025 + ABS)",
    name: "School Advantage (Weighted Mean ICSEA)",
    shortName: "School ICSEA",
    scale: "abundance",
    swatch: "#0f5c52",
    sourceLabel: "ACARA 2025 School Profile & Location (CC BY 4.0)",
    sourceUrl: "https://www.acara.edu.au/contact-us/acara-data-access",
    description:
      "Enrolment-weighted mean Index of Community Socio-Educational Advantage (ICSEA, national average = 1,000) across all schools located inside each electorate (9,755 schools mapped).",
    getUnit: () => "ICSEA score",
    getValue(key) {
      const ed = state.education?.by_division_key?.[key];
      return ed && ed.weighted_mean_icsea != null ? Number(ed.weighted_mean_icsea) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : fmtNum(val, 1);
    },
    formatTick(val) {
      return fmtNum(val, 0);
    },
  },
  {
    id: "icsea_sector_gap",
    group: "Education & Schools (ACARA 2025 + ABS)",
    name: "Public vs. Private School Gap (ICSEA pts)",
    shortName: "School Sector Gap",
    scale: "pressure",
    swatch: "#b91c1c",
    sourceLabel: "ACARA 2025 School Profile & Location (CC BY 4.0)",
    sourceUrl: "https://www.acara.edu.au/contact-us/acara-data-access",
    description:
      "Difference between enrolment-weighted non-government school mean ICSEA and government school mean ICSEA inside each electorate. Positive values indicate non-government schools draw from more advantaged backgrounds than local public schools.",
    getUnit: () => "ICSEA pts",
    getValue(key) {
      const ed = state.education?.by_division_key?.[key];
      return ed && ed.icsea_sector_gap != null ? Number(ed.icsea_sector_gap) : null;
    },
    formatValue(val) {
      if (val === null || val === undefined) return "—";
      return `${val >= 0 ? "+" : ""}${fmtNum(val, 1)} pts`;
    },
    formatTick(val) {
      return `${val >= 0 ? "+" : ""}${fmtNum(val, 0)}`;
    },
  },
  {
    id: "govt_enrolment_share_pct",
    group: "Education & Schools (ACARA 2025 + ABS)",
    name: "Public School Share (% of Enrolments)",
    shortName: "Public School Share",
    scale: "neutral",
    swatch: "#475569",
    sourceLabel: "ACARA 2025 School Profile & Location (CC BY 4.0)",
    sourceUrl: "https://www.acara.edu.au/contact-us/acara-data-access",
    description:
      "Share of full-time equivalent (FTE) school enrolments in government schools inside each electorate (balance is Catholic and Independent schools).",
    getUnit: () => "% of FTE students",
    getValue(key) {
      const ed = state.education?.by_division_key?.[key];
      return ed && ed.govt_enrolment_share_pct != null ? Number(ed.govt_enrolment_share_pct) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}%`;
    },
  },
  {
    id: "student_teacher_ratio_all",
    group: "Education & Schools (ACARA 2025 + ABS)",
    name: "Students per Teacher (All Schools)",
    shortName: "Students / Teacher",
    scale: "pressure",
    swatch: "#b45309",
    sourceLabel: "ACARA 2025 School Profile (CC BY 4.0)",
    sourceUrl: "https://www.acara.edu.au/contact-us/acara-data-access",
    description:
      "Total FTE student enrolments divided by total FTE teaching staff across all schools inside each electorate.",
    getUnit: () => "students / FTE",
    getValue(key) {
      const ed = state.education?.by_division_key?.[key];
      return ed && ed.student_teacher_ratio_all != null ? Number(ed.student_teacher_ratio_all) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 2)} : 1`;
    },
    formatTick(val) {
      return fmtNum(val, 1);
    },
  },
  {
    id: "student_teacher_ratio_govt",
    group: "Education & Schools (ACARA 2025 + ABS)",
    name: "Students per Teacher (Public Schools)",
    shortName: "Public Students / Teacher",
    scale: "pressure",
    swatch: "#b45309",
    sourceLabel: "ACARA 2025 School Profile (CC BY 4.0)",
    sourceUrl: "https://www.acara.edu.au/contact-us/acara-data-access",
    description:
      "Total government school FTE student enrolments divided by government school FTE teaching staff inside each electorate.",
    getUnit: () => "students / FTE",
    getValue(key) {
      const ed = state.education?.by_division_key?.[key];
      return ed && ed.student_teacher_ratio_govt != null ? Number(ed.student_teacher_ratio_govt) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 2)} : 1`;
    },
    formatTick(val) {
      return fmtNum(val, 1);
    },
  },
  {
    id: "bottom_sea_quarter_pct",
    group: "Education & Schools (ACARA 2025 + ABS)",
    name: "Bottom-Quarter Disadvantage Share (%)",
    shortName: "Bottom SEA Quarter",
    scale: "pressure",
    swatch: "#b91c1c",
    sourceLabel: "ACARA 2025 School Profile (CC BY 4.0)",
    sourceUrl: "https://www.acara.edu.au/contact-us/acara-data-access",
    description:
      "Enrolment-weighted share of students in the national bottom quarter of socio-educational advantage (SEA) across all schools inside each electorate (national benchmark = 25%).",
    getUnit: () => "% of students",
    getValue(key) {
      const ed = state.education?.by_division_key?.[key];
      return ed && ed.bottom_sea_quarter_pct != null ? Number(ed.bottom_sea_quarter_pct) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}%`;
    },
  },
  {
    id: "year12_completion_pct",
    group: "Education & Schools (ACARA 2025 + ABS)",
    name: "Year 12 Completion (% of Adults)",
    shortName: "Year 12 Completion",
    scale: "abundance",
    swatch: "#0f5c52",
    sourceLabel: "ABS Census 2021 CED C21_G16_CED (CC BY 4.0)",
    sourceUrl: "https://data.api.abs.gov.au/",
    description:
      "Share of residents aged 15 and over (not currently at school) who have completed Year 12 or equivalent (149 Census CEDs; Bullwinkel WA left blank).",
    getUnit: () => "% of adults 15+",
    getValue(key) {
      const ed = state.education?.by_division_key?.[key];
      return ed && ed.year12_completion_pct != null ? Number(ed.year12_completion_pct) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}%`;
    },
  },
  {
    id: "bachelor_plus_pct",
    group: "Education & Schools (ACARA 2025 + ABS)",
    name: "University Degree Share (Bachelor+ %)",
    shortName: "University Degree %",
    scale: "abundance",
    swatch: "#0284c7",
    sourceLabel: "ABS Census 2021 CED C21_G49_CED (CC BY 4.0)",
    sourceUrl: "https://data.api.abs.gov.au/",
    description:
      "Share of residents aged 15 and over holding a Bachelor degree, Graduate Diploma/Certificate, or Postgraduate degree (149 Census CEDs; Bullwinkel WA left blank).",
    getUnit: () => "% of adults 15+",
    getValue(key) {
      const ed = state.education?.by_division_key?.[key];
      return ed && ed.bachelor_plus_pct != null ? Number(ed.bachelor_plus_pct) : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}%`;
    },
  },
  {
    id: "help_debt_holders_pct",
    group: "Education & Schools (ACARA 2025 + ABS)",
    name: "HECS-HELP Debt Share (% of Taxpayers)",
    shortName: "HECS-HELP Debt %",
    scale: "pressure",
    swatch: "#7e22ce",
    sourceLabel: "ATO Taxation Statistics FY 2023–24 (CC BY 2.5 AU)",
    sourceUrl: "https://data.gov.au/",
    description:
      "Share of individual taxpayers holding a Higher Education Loan Program (HECS-HELP) debt balance in ATO FY 2023–24 postcode statistics across all 150 divisions.",
    getUnit: () => "% of taxpayers",
    getValue(key) {
      const il = state.incomeLabour?.by_division_key?.[key];
      if (!il || !il.taxpayers_count || il.help_debt_holders_count == null) return null;
      return (Number(il.help_debt_holders_count) / Number(il.taxpayers_count)) * 100;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}%`;
    },
  },
  {
    id: "spotlight_bills_aye_pct",
    group: "Mobility, Health & Parliament",
    name: "Parliamentary Votes: Pro-Abundance %",
    shortName: "Parliamentary Votes",
    scale: "abundance",
    fixedDomain: { min: 0, mid: 50, max: 100 },
    swatch: "#15803d",
    sourceLabel: "Official 2026 Parliament Vote Records (APH / OpenAustralia, CC BY-NC-ND 3.0 AU)",
    sourceUrl: "https://data.openaustralia.org/scrapedxml/representatives_debates/",
    description:
      "How every House MP voted across 32 scored pro/anti-abundance bills and policy motions over the last 12 months (48 items total). Voting No on an Anti-Abundance bill counts positively. Pick any bill or motion below to map all 150 seats.",
    getUnit: () => (getActiveSpotlightBill() ? "5-category roll-call vote" : "% pro-abundance (32 scored votes)"),
    getValue(key) {
      const mp = state.billsSpotlight?.by_division_key?.[key];
      if (!mp || mp.is_speaker) return null;
      const pct = mp.pro_abundance_pct !== undefined && mp.pro_abundance_pct !== null ? mp.pro_abundance_pct : mp.aye_pct;
      if (pct === null || pct === undefined) return null;
      return Number(pct);
    },
    formatValue(val) {
      if (val === null || val === undefined) return "—";
      return `${fmtNum(val, 1)}%`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}%`;
    },
  },
  {
    id: "vote_participation_pct",
    group: "Mobility, Health & Parliament",
    name: "House Roll-Call Participation (%)",
    shortName: "Roll-Call Votes",
    scale: "abundance",
    fixedDomain: { min: 0, mid: 50, max: 100 },
    swatch: "#6d28d9",
    sourceLabel: "Official Parliament Vote Records (APH / OpenAustralia, CC BY-NC-ND 3.0 AU)",
    sourceUrl: "https://data.openaustralia.org/scrapedxml/representatives_debates/",
    description:
      "Share of recent House of Representatives votes (rolling 12 months) in which the sitting MP's Aye or No vote is recorded in official Parliament records.",
    getUnit: () => "% of recorded votes",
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
  {
    id: "same_day_non_votes",
    group: "Mobility, Health & Parliament",
    name: "MP Sat Out (Same-Day Non-Votes)",
    shortName: "MP Sat Out",
    scale: "pressure",
    swatch: "#d97706",
    sourceLabel: "Official Parliament Vote Records (APH / OpenAustralia, CC BY-NC-ND 3.0 AU)",
    sourceUrl: "https://data.openaustralia.org/scrapedxml/representatives_debates/",
    description:
      "Count of recent House votes (rolling 12 months) where the sitting MP recorded at least one vote on that sitting day but was not recorded on that division (Speaker left blank because the Speaker does not vote in ordinary divisions).",
    getUnit: () => "divisions (same day)",
    getValue(key) {
      const v = state.directVotes?.by_division_key?.[key];
      if (!v || v.is_speaker || v.same_day_non_votes === null || v.same_day_non_votes === undefined) return null;
      return Number(v.same_day_non_votes);
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 0)} divisions`;
    },
    formatTick(val) {
      return fmtNum(val, 0);
    },
  },
];

function resolveLayerId(id) {
  const norm = String(id || "").trim().toLowerCase();
  if (norm === "npi_facilities_count") return "npi_per_100sqkm";
  if (norm === "battery_kwh_per_dwelling") return "battery_per_dwelling";
  if (norm === "active_public_commute_pct") return "commute_active_public";
  return norm;
}

function resolveTabId(tab) {
  const norm = String(tab || "").trim().toLowerCase();
  if (norm === "speeches" || norm === "speech" || norm === "hansard") return "hansard";
  if (norm === "votes" || norm === "vote" || norm === "parliament" || norm === "attention") return "votes";
  if (norm === "money" || norm === "donors" || norm === "tenders") return "money";
  if (norm === "planning" || norm === "da" || norm === "das" || norm === "councils") return "planning";
  return "physical";
}

function resolveDivisionKey(raw) {
  if (!raw || !state.dataset?.divisions) return null;
  const direct = String(raw).trim().toLowerCase();
  if (state.dataset.divisions[direct]) return direct;
  const slug = direct.replace(/[^a-z0-9]/g, "");
  if (state.dataset.divisions[slug]) return slug;
  return null;
}

function getSpotlightBillById(rawId) {
  const bills = state.billsSpotlight?.spotlight_bills;
  if (!rawId || !Array.isArray(bills)) return null;
  const norm = String(rawId).trim().toLowerCase();
  return bills.find((b) => String(b.id || "").toLowerCase() === norm) || null;
}

function getActiveSpotlightBill() {
  if (state.activeLayerId !== "spotlight_bills_aye_pct" || !state.activeSpotlightBillId) return null;
  return getSpotlightBillById(state.activeSpotlightBillId);
}

function getSpotlightBillTitle(b) {
  return String(b?.short_title || b?.title || b?.bill_title || "2026 Bill");
}

function formatSpotlightOutcome(b) {
  const raw = String(b?.outcome || b?.outcome_label || "").trim().toLowerCase();
  if (raw === "passed") return "Passed";
  if (raw === "amended") return "Amended";
  return "Voted down";
}

function getSpotlightStanceMeta(b) {
  const v = String(b?.verdict || "").toUpperCase();
  const label = b?.stance_label || (
    v === "PRO_ABUNDANCE"
      ? "Pro-abundance"
      : v === "ANTI_ABUNDANCE"
        ? "Anti-abundance"
        : v === "MIXED_TRADEOFF"
          ? "Mixed trade-off"
          : "Neutral / Outside scope"
  );
  if (v === "PRO_ABUNDANCE") {
    return {
      label,
      cardBg: "#f3faf5",
      cardBorder: "#bbf7d0",
      leftBorder: "#15803d",
      pillBg: "#dcfce7",
      pillColor: "#166534",
      pillBorder: "#86efac",
    };
  }
  if (v === "ANTI_ABUNDANCE") {
    return {
      label,
      cardBg: "#fdf4f4",
      cardBorder: "#fecaca",
      leftBorder: "#b91c1c",
      pillBg: "#fee2e2",
      pillColor: "#991b1b",
      pillBorder: "#fca5a5",
    };
  }
  if (v === "MIXED_TRADEOFF") {
    return {
      label,
      cardBg: "#fefaf0",
      cardBorder: "#fde68a",
      leftBorder: "#b45309",
      pillBg: "#fef3c7",
      pillColor: "#92400e",
      pillBorder: "#fcd34d",
    };
  }
  return {
    label,
    cardBg: "#f8fafc",
    cardBorder: "#e2e8f0",
    leftBorder: "#64748b",
    pillBg: "#f1f5f9",
    pillColor: "#334155",
    pillBorder: "#cbd5e1",
  };
}

function getSpotlightVoteForDivision(bill, divKey) {
  if (!bill || !divKey) return null;
  if (bill.votes_by_division_key && bill.votes_by_division_key[divKey]) {
    return bill.votes_by_division_key[divKey];
  }
  const mp = state.billsSpotlight?.by_division_key?.[divKey];
  if (!mp) return null;
  if (mp.votes && mp.votes[bill.id]) return mp.votes[bill.id];
  if (Array.isArray(mp.bills)) {
    const found = mp.bills.find((x) => x.id === bill.id);
    if (found && found.vote) return found.vote;
  }
  return null;
}

function resolveCategoryId(raw) {
  const norm = String(raw || "").trim().toLowerCase().replace(/[^a-z0-9_]/g, "");
  if (!norm) return null;
  if (ABUNDANCE_CATEGORIES.some((c) => c.id === norm)) return norm;
  const aliases = {
    employment: "income",
    work: "income",
    safety_net: "income",
    health: "medical",
    schools: "education",
    energy: "living_costs",
    fuel: "living_costs",
    fueltransport: "living_costs",
    transport: "living_costs",
    food: "living_costs",
    insurance: "living_costs",
    cost_of_living: "living_costs",
    environment: "parliament",
    water: "parliament",
    waterenvironment: "parliament",
  };
  return aliases[norm] || null;
}

function getCategoryById(catId) {
  const id = resolveCategoryId(catId);
  return ABUNDANCE_CATEGORIES.find((c) => c.id === id) || null;
}

function getCategoryForLayer(layerId) {
  const id = resolveLayerId(layerId);
  for (const cat of ABUNDANCE_CATEGORIES) {
    if (cat.scoredLayers.includes(id) || cat.contextLayers.includes(id)) return cat;
  }
  return null;
}

function makeCategoryVirtualLayer(cat) {
  return {
    id: `cat:${cat.id}`,
    isCategoryLayer: true,
    categoryId: cat.id,
    group: "Category Grade",
    name: `${cat.label} Grade (0–100)`,
    shortName: `${cat.short} (0–100)`,
    scale: "index",
    fixedDomain: { min: 0, mid: 50, max: 100 },
    swatch: "#0f5c52",
    sourceLabel: cat.sources,
    sourceUrl: cat.topicUrl,
    description: cat.summary,
    getUnit: () => "0–100 grade",
    getValue(key) {
      const v = state.categoryScores?.[cat.id]?.[key];
      return v !== undefined && v !== null && Number.isFinite(v) ? v : null;
    },
    formatValue(val) {
      return val === null || val === undefined ? "—" : `${fmtNum(val, 1)} / 100`;
    },
    formatTick(val) {
      return `${fmtNum(val, 0)}`;
    },
  };
}

function computeScoreExtremes(getValFn) {
  const divs = state.dataset?.divisions || {};
  let best = null;
  let worst = null;
  const vals = [];
  for (const [k, d] of Object.entries(divs)) {
    const v = getValFn(k);
    if (v === null || v === undefined || !Number.isFinite(Number(v))) continue;
    const num = Number(v);
    vals.push(num);
    if (!best || num > best.val) best = { key: k, name: d.division, state: d.state, val: num };
    if (!worst || num < worst.val) worst = { key: k, name: d.division, state: d.state, val: num };
  }
  vals.sort((a, b) => a - b);
  const median = vals.length ? vals[Math.floor((vals.length - 1) * 0.5)] : null;
  return { median, best, worst, count: vals.length };
}

function navigateToRoot(opts = {}) {
  state.navLevel = "root";
  state.activeCategoryId = null;
  state.activeLayerId = "overall_index";
  state.activeSpotlightBillId = null;
  refreshAll();
  if (!opts.silent) syncUrlState();
  if (opts.closeMobileSidebar && isMobileViewport()) closeMobileSidebar();
}

function navigateToCategory(catId, opts = {}) {
  const cat = getCategoryById(catId);
  if (!cat) return navigateToRoot(opts);
  state.navLevel = "category";
  state.activeCategoryId = cat.id;
  state.activeLayerId = `cat:${cat.id}`;
  state.activeSpotlightBillId = null;
  refreshAll();
  if (!opts.silent) syncUrlState();
  if (opts.closeMobileSidebar && isMobileViewport()) closeMobileSidebar();
}

function navigateToLeaf(layerId, opts = {}) {
  const resolved = resolveLayerId(layerId);
  if (resolved === "overall_index") return navigateToRoot(opts);
  const layer = MAP_LAYERS.find((l) => l.id === resolved);
  if (!layer) return navigateToRoot(opts);
  const cat = getCategoryForLayer(layer.id);
  state.navLevel = "leaf";
  state.activeCategoryId = cat ? cat.id : null;
  state.activeLayerId = layer.id;
  if (layer.id !== "spotlight_bills_aye_pct") {
    state.activeSpotlightBillId = null;
  } else if (opts.billId !== undefined) {
    const matched = opts.billId ? getSpotlightBillById(opts.billId) : null;
    state.activeSpotlightBillId = matched ? matched.id : null;
  }
  refreshAll();
  if (!opts.silent) syncUrlState();
  if (opts.closeMobileSidebar && isMobileViewport()) closeMobileSidebar();
  if (opts.closeMobileDrawer && isMobileViewport()) closeMobileDrawer();
}

function selectSpotlightBill(billId, opts = {}) {
  navigateToLeaf("spotlight_bills_aye_pct", {
    billId: billId || null,
    silent: opts.silent,
    closeMobileDrawer: opts.closeMobileDrawer,
  });
}

function getActiveLayer() {
  if (state.navLevel === "category" && state.activeCategoryId) {
    const cat = getCategoryById(state.activeCategoryId);
    if (cat) return makeCategoryVirtualLayer(cat);
  }
  const id = resolveLayerId(state.activeLayerId);
  return MAP_LAYERS.find((l) => l.id === id) || MAP_LAYERS[0];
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
  if (layer.scale === "diverging") {
    const maxAbs = Math.max(Math.abs(min), Math.abs(max), 1);
    return { min: -maxAbs, mid: 0, max: maxAbs, median: p50, count: vals.length };
  }
  if (layer.logScale) {
    const lMin = Math.log1p(Math.max(0, min));
    const lMax = Math.log1p(Math.max(0, max));
    const mid = Math.expm1((lMin + lMax) / 2);
    return { min, mid, max, median: p50, count: vals.length, logScale: true };
  }
  return { min, mid: (min + max) / 2, max, median: p50, count: vals.length };
}

function lerpRgbTuple(a, b, t) {
  const f = Math.max(0, Math.min(1, t));
  return [
    Math.round(a[0] + (b[0] - a[0]) * f),
    Math.round(a[1] + (b[1] - a[1]) * f),
    Math.round(a[2] + (b[2] - a[2]) * f),
  ];
}

function rgbForLayerValue(val, layer = getActiveLayer(), domain = state.activeDomain) {
  if (val === null || val === undefined || !Number.isFinite(val)) return [203, 213, 225];
  let t;
  if (layer?.logScale || domain?.logScale) {
    const lMin = Math.log1p(Math.max(0, domain.min));
    const lMax = Math.log1p(Math.max(0, domain.max));
    const lVal = Math.log1p(Math.max(0, Number(val)));
    t = Math.max(0, Math.min(1, (lVal - lMin) / Math.max(lMax - lMin, 1e-6)));
  } else {
    const span = domain.max - domain.min || 1;
    t = Math.max(0, Math.min(1, (val - domain.min) / span));
  }

  if (layer.scale === "index") {
    const s = Math.max(0, Math.min(100, t * 100));
    if (s <= 33) return lerpRgbTuple([185, 28, 28], [217, 119, 6], s / 33);
    if (s <= 67) return lerpRgbTuple([217, 119, 6], [2, 132, 199], (s - 33) / 34);
    return lerpRgbTuple([2, 132, 199], [21, 128, 61], (s - 67) / 33);
  }
  if (layer.scale === "neutral") {
    if (t < 0.5) return lerpRgbTuple([226, 232, 240], [100, 116, 139], t / 0.5);
    return lerpRgbTuple([100, 116, 139], [49, 46, 129], (t - 0.5) / 0.5);
  }
  if (layer.scale === "diverging") {
    const maxAbs = Math.max(Math.abs(domain.min), Math.abs(domain.max), 1e-6);
    const u = Math.max(-1, Math.min(1, val / maxAbs));
    if (u < 0) return lerpRgbTuple([243, 241, 234], [180, 83, 9], -u);
    return lerpRgbTuple([243, 241, 234], [55, 48, 163], u);
  }
  if (layer.scale === "pressure") {
    if (t < 0.55) return lerpRgbTuple([230, 242, 240], [217, 119, 6], t / 0.55);
    return lerpRgbTuple([217, 119, 6], [185, 28, 28], (t - 0.55) / 0.45);
  }
  if (t < 0.5) return lerpRgbTuple([232, 223, 201], [91, 163, 149], t / 0.5);
  return lerpRgbTuple([91, 163, 149], [15, 92, 82], (t - 0.5) / 0.5);
}

function colorForLayerValue(val, layer = getActiveLayer(), domain = state.activeDomain) {
  if (val === null || val === undefined || !Number.isFinite(val)) return "#cbd5e1";
  const [r, g, b] = rgbForLayerValue(val, layer, domain);
  return `rgb(${r}, ${g}, ${b})`;
}

function buildParlInfoDayUrl(isoDate) {
  const m = String(isoDate || "").match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if (!m) return "https://parlinfo.aph.gov.au/";
  return `https://parlinfo.aph.gov.au/parlInfo/search/display/display.w3p;adv=yes;orderBy=_fragment_number,doc_date-rev;page=0;query=Dataset%3Ahansardr,hansardr80%20Date%3A${m[3]}%2F${m[2]}%2F${m[1]};rec=0;resCount=Default`;
}

function resolveParliamentVoteUrl(primary, secondary) {
  const p = primary || {};
  const s = secondary || {};
  const candidate =
    p.citations?.aph_bill_url ||
    s.citations?.aph_bill_url ||
    p.aph_bill_url ||
    s.aph_bill_url ||
    p.citations?.hansard_url ||
    s.citations?.hansard_url ||
    p.citations?.url ||
    s.citations?.url ||
    p.hansard_url ||
    s.hansard_url ||
    p.openaustralia_url ||
    s.openaustralia_url ||
    "";
  if (candidate && !/openaustralia\.org\.au\/debates\/\?id=/i.test(candidate)) {
    return candidate;
  }
  const dt = p.date || s.date || "";
  return dt ? buildParlInfoDayUrl(dt) : "https://parlinfo.aph.gov.au/";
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

/* ==================== SIDEBAR HIERARCHICAL BREADCRUMB EXPLORER ==================== */
function renderBreadcrumbs() {
  const bcEl = document.getElementById("map-breadcrumbs");
  if (!bcEl) return;
  const cat = state.activeCategoryId ? getCategoryById(state.activeCategoryId) : null;
  const activeLayer = getActiveLayer();

  if (state.navLevel === "root") {
    bcEl.innerHTML = `<span class="crumb-current">Abundance</span>`;
    return;
  }
  if (state.navLevel === "category" && cat) {
    bcEl.innerHTML = `
      <button type="button" class="crumb-btn" data-crumb-root="true">Abundance</button>
      <span class="crumb-sep" aria-hidden="true">›</span>
      <span class="crumb-current">${escapeHtml(cat.label)}</span>
    `;
  } else {
    bcEl.innerHTML = `
      <button type="button" class="crumb-btn" data-crumb-root="true">Abundance</button>
      ${cat ? `<span class="crumb-sep" aria-hidden="true">›</span><button type="button" class="crumb-btn" data-crumb-cat="${escapeHtml(cat.id)}">${escapeHtml(cat.label)}</button>` : ""}
      <span class="crumb-sep" aria-hidden="true">›</span>
      <span class="crumb-current">${escapeHtml(activeLayer.shortName)}</span>
    `;
  }

  bcEl.querySelector("[data-crumb-root]")?.addEventListener("click", () => navigateToRoot());
  bcEl.querySelector("[data-crumb-cat]")?.addEventListener("click", (e) => {
    navigateToCategory(e.currentTarget.dataset.crumbCat);
  });
}

function renderReportFilterResults() {
  const resEl = document.getElementById("report-filter-results");
  if (!resEl) return;
  const q = String(state.reportFilterQuery || "").trim().toLowerCase();
  if (!q) {
    resEl.classList.add("hidden");
    resEl.innerHTML = "";
    return;
  }

  const hits = [];
  // Match root Abundance
  if ("abundance how are we doing overall index".includes(q)) {
    hits.push({ kind: "root", id: "overall_index", label: "How Are We Doing? (Overall 0–100)", path: "Abundance" });
  }
  // Match 6 categories
  for (const cat of ABUNDANCE_CATEGORIES) {
    const hay = `${cat.label} ${cat.short} ${cat.summary}`.toLowerCase();
    if (hay.includes(q)) {
      hits.push({ kind: "category", id: cat.id, label: `${cat.label} (0–100 Grade)`, path: `Abundance › ${cat.short}` });
    }
  }
  // Match all 57 leaf layers
  for (const l of MAP_LAYERS) {
    if (l.id === "overall_index") continue;
    const cat = getCategoryForLayer(l.id);
    const hay = `${l.name} ${l.shortName} ${l.id} ${l.description || ""} ${cat?.label || ""}`.toLowerCase();
    if (hay.includes(q)) {
      hits.push({
        kind: "leaf",
        id: l.id,
        label: l.name,
        path: `Abundance › ${cat ? cat.short : l.group}`,
      });
    }
  }

  resEl.classList.remove("hidden");
  if (!hits.length) {
    resEl.innerHTML = `<div class="muted" style="padding:6px 8px;font-size:11.5px">No reports matched "${escapeHtml(state.reportFilterQuery)}".</div>`;
    return;
  }

  resEl.innerHTML = hits
    .slice(0, 18)
    .map(
      (h) => `
      <button type="button" class="filter-hit-btn" data-hit-kind="${escapeHtml(h.kind)}" data-hit-id="${escapeHtml(h.id)}">
        <span><strong>${escapeHtml(h.label)}</strong><span class="filter-hit-path">${escapeHtml(h.path)}</span></span>
        <span aria-hidden="true">›</span>
      </button>`
    )
    .join("");

  resEl.querySelectorAll(".filter-hit-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const kind = btn.dataset.hitKind;
      const id = btn.dataset.hitId;
      state.reportFilterQuery = "";
      const inp = document.getElementById("report-filter-input");
      if (inp) inp.value = "";
      resEl.classList.add("hidden");
      if (kind === "root") navigateToRoot({ closeMobileSidebar: true });
      else if (kind === "category") navigateToCategory(id, { closeMobileSidebar: true });
      else navigateToLeaf(id, { closeMobileSidebar: true });
    });
  });
}

function updateLiveWeightCascades() {
  recomputeCascadingScores();
  updateLegendAndStats();
  updateMapStyles();

  // Update root/category summary pills in place without tearing down active slider DOM
  const overallEx = computeScoreExtremes((k) => computeOverallIndex(k).score);
  const rootMedEl = document.getElementById("explorer-root-median-pill");
  if (rootMedEl && overallEx.median !== null) {
    rootMedEl.textContent = `${fmtNum(overallEx.median, 1)} / 100`;
    rootMedEl.style.background = pillarScoreColor(overallEx.median);
  }
  const rootExtEl = document.getElementById("explorer-root-extremes");
  if (rootExtEl && overallEx.best && overallEx.worst) {
    rootExtEl.innerHTML = `<span>Highest: <strong>${escapeHtml(overallEx.best.name)}</strong> (${fmtNum(overallEx.best.val, 1)})</span><span>Lowest: <strong>${escapeHtml(overallEx.worst.name)}</strong> (${fmtNum(overallEx.worst.val, 1)})</span>`;
    linkDivisionMentionsInEl(rootExtEl);
  }

  for (const cat of ABUNDANCE_CATEGORIES) {
    const catEx = computeScoreExtremes((k) => state.categoryScores?.[cat.id]?.[k]);
    const pill = document.getElementById(`cat-grade-pill-${cat.id}`);
    if (pill && catEx.median !== null) {
      pill.textContent = `${fmtNum(catEx.median, 1)}`;
      pill.style.background = pillarScoreColor(catEx.median);
    }
  }

  if (state.navLevel === "category" && state.activeCategoryId) {
    const cat = getCategoryById(state.activeCategoryId);
    if (cat) {
      const catEx = computeScoreExtremes((k) => state.categoryScores?.[cat.id]?.[k]);
      const catPill = document.getElementById("explorer-cat-median-pill");
      if (catPill && catEx.median !== null) {
        catPill.textContent = `${fmtNum(catEx.median, 1)} / 100`;
        catPill.style.background = pillarScoreColor(catEx.median);
      }
      const catExtEl = document.getElementById("explorer-cat-extremes");
      if (catExtEl && catEx.best && catEx.worst) {
        catExtEl.innerHTML = `<span>Highest: <strong>${escapeHtml(catEx.best.name)}</strong> (${fmtNum(catEx.best.val, 1)})</span><span>Lowest: <strong>${escapeHtml(catEx.worst.name)}</strong> (${fmtNum(catEx.worst.val, 1)})</span>`;
        linkDivisionMentionsInEl(catExtEl);
      }
    }
  }

  if (state.selectedKey && state.dataset?.divisions?.[state.selectedKey]) {
    renderPhysicalTab(state.dataset.divisions[state.selectedKey]);
  }
  syncUrlState();
}

function renderRootExplorer(viewEl) {
  const overallEx = computeScoreExtremes((k) => computeOverallIndex(k).score);
  const wSum = ABUNDANCE_CATEGORIES.reduce((acc, c) => acc + Number(state.catWeights[c.id] ?? 0), 0);

  const cardsHtml = ABUNDANCE_CATEGORIES.map((cat) => {
    const catEx = computeScoreExtremes((k) => state.categoryScores?.[cat.id]?.[k]);
    const med = catEx.median;
    const col = pillarScoreColor(med);
    const w = Number(state.catWeights[cat.id] ?? 3);
    const pct = wSum > 0 ? Math.round((w / wSum) * 100) : Math.round(100 / ABUNDANCE_CATEGORIES.length);
    const countTxt = cat.contextLayers.length
      ? `${cat.scoredLayers.length} scored · ${cat.contextLayers.length} context`
      : `${cat.scoredLayers.length} scored reports`;

    return `
      <div class="cat-card">
        <div class="cat-card-top">
          <button type="button" class="cat-card-title-btn" data-open-cat="${escapeHtml(cat.id)}">${escapeHtml(cat.label)}</button>
          <span class="cat-card-right">
            <span class="grade-pill" id="cat-grade-pill-${escapeHtml(cat.id)}" style="background:${col}" title="National median ${escapeHtml(cat.short)} grade (0–100)">${med !== null ? fmtNum(med, 1) : "—"}</span>
            <button type="button" class="cat-explore-btn" data-open-cat="${escapeHtml(cat.id)}">Explore ›</button>
          </span>
        </div>
        <p class="cat-card-desc">${escapeHtml(cat.summary)} <span class="muted">(${escapeHtml(countTxt)})</span></p>
        <div class="inline-weight-row">
          <label for="cat-w-${escapeHtml(cat.id)}">Weight</label>
          <input id="cat-w-${escapeHtml(cat.id)}" type="range" min="0" max="5" step="1" value="${w}" data-cat-weight="${escapeHtml(cat.id)}" aria-label="Weight for ${escapeHtml(cat.label)}" />
          <span class="inline-weight-val" id="cat-w-val-${escapeHtml(cat.id)}">${pct}%</span>
        </div>
      </div>
    `;
  }).join("");

  viewEl.innerHTML = `
    <div class="explorer-summary-card">
      <div class="explorer-summary-head">
        <span class="explorer-summary-title">How Are We Doing? (Abundance)</span>
        <span class="grade-pill" id="explorer-root-median-pill" style="background:${pillarScoreColor(overallEx.median)}">${overallEx.median !== null ? `${fmtNum(overallEx.median, 1)} / 100` : "—"}</span>
      </div>
      <p class="explorer-summary-desc">
        Composite 0–100 baseline across 6 everyday categories (58 direct public-data reports). Drill into any category to inspect its 0–100 grade and tune sub-report sliders.
      </p>
      <div class="explorer-extremes" id="explorer-root-extremes">
        ${overallEx.best ? `<span>Highest: <strong>${escapeHtml(overallEx.best.name)}</strong> (${fmtNum(overallEx.best.val, 1)})</span>` : ""}
        ${overallEx.worst ? `<span>Lowest: <strong>${escapeHtml(overallEx.worst.name)}</strong> (${fmtNum(overallEx.worst.val, 1)})</span>` : ""}
      </div>
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
        <button type="button" class="share-anchor-btn" id="copy-root-link-btn"># Copy link</button>
        <button type="button" class="link-btn" id="reset-all-weights-btn">Reset all weights</button>
      </div>
    </div>
    <div class="explorer-list-head">
      <span class="section-label">6 Abundance Categories (0–100 Grades)</span>
      <span class="muted" style="font-size:10.5px">Median / 100</span>
    </div>
    <div class="cat-cards-list">${cardsHtml}</div>
  `;

  linkDivisionMentionsInEl(document.getElementById("explorer-root-extremes"));

  viewEl.querySelectorAll("[data-open-cat]").forEach((btn) => {
    btn.addEventListener("click", () => navigateToCategory(btn.dataset.openCat));
  });

  viewEl.querySelectorAll("[data-cat-weight]").forEach((slider) => {
    slider.addEventListener("input", (e) => {
      const cid = e.target.dataset.catWeight;
      state.catWeights[cid] = Number(e.target.value);
      const tot = ABUNDANCE_CATEGORIES.reduce((acc, c) => acc + Number(state.catWeights[c.id] ?? 0), 0);
      for (const c of ABUNDANCE_CATEGORIES) {
        const vEl = document.getElementById(`cat-w-val-${c.id}`);
        if (vEl) {
          const p = tot > 0 ? Math.round((Number(state.catWeights[c.id] ?? 0) / tot) * 100) : Math.round(100 / ABUNDANCE_CATEGORIES.length);
          vEl.textContent = `${p}%`;
        }
      }
      updateLiveWeightCascades();
    });
  });

  document.getElementById("reset-all-weights-btn")?.addEventListener("click", () => {
    state.catWeights = { ...DEFAULT_CAT_WEIGHTS };
    state.subWeights = makeDefaultSubWeights();
    recomputeCascadingScores();
    refreshAll();
    syncUrlState();
  });

  const copyRootBtn = document.getElementById("copy-root-link-btn");
  if (copyRootBtn) {
    copyRootBtn.addEventListener("click", () => {
      copyTextWithFeedback(copyRootBtn, buildShareUrl({ layer: "overall_index", includeView: true }), "# Copy link");
    });
  }
}

function renderCategoryExplorer(viewEl, cat) {
  const layerById = new Map(MAP_LAYERS.map((l) => [l.id, l]));
  const catEx = computeScoreExtremes((k) => state.categoryScores?.[cat.id]?.[k]);
  const subW = state.subWeights[cat.id] || {};
  const subSum = cat.scoredLayers.reduce((acc, lid) => acc + Number(subW[lid] ?? 2), 0);

  const scoredHtml = cat.scoredLayers
    .map((lid) => {
      const l = layerById.get(lid);
      if (!l) return "";
      const dom = computeLayerDomain(l);
      const medTxt = dom.median !== null ? l.formatTick(dom.median) : "—";
      const w = Number(subW[lid] ?? 2);
      const pct = subSum > 0 ? Math.round((w / subSum) * 100) : Math.round(100 / cat.scoredLayers.length);
      return `
        <div class="subreport-row">
          <div class="subreport-top">
            <button type="button" class="subreport-open-btn" data-open-leaf="${escapeHtml(l.id)}">
              <span>${escapeHtml(l.shortName)}</span>
              <span class="subreport-med">${escapeHtml(medTxt)} ›</span>
            </button>
          </div>
          <div class="inline-weight-row">
            <label for="sub-w-${escapeHtml(l.id)}">Score weight</label>
            <input id="sub-w-${escapeHtml(l.id)}" type="range" min="0" max="5" step="1" value="${w}" data-sub-cat="${escapeHtml(cat.id)}" data-sub-layer="${escapeHtml(l.id)}" aria-label="Weight for ${escapeHtml(l.name)}" />
            <span class="inline-weight-val" id="sub-w-val-${escapeHtml(l.id)}">${pct}%</span>
          </div>
        </div>
      `;
    })
    .join("");

  const contextHtml = cat.contextLayers.length
    ? `
      <div class="explorer-list-head">
        <span class="section-label">Descriptive Context (Unscored)</span>
      </div>
      <div class="subreport-list">
        ${cat.contextLayers
          .map((lid) => {
            const l = layerById.get(lid);
            if (!l) return "";
            const dom = computeLayerDomain(l);
            const medTxt = dom.median !== null ? l.formatTick(dom.median) : "—";
            return `
              <div class="subreport-row subreport-context-row">
                <button type="button" class="subreport-open-btn" data-open-leaf="${escapeHtml(l.id)}">
                  <span>${escapeHtml(l.shortName)}</span>
                  <span class="subreport-med">${escapeHtml(medTxt)} ›</span>
                </button>
              </div>
            `;
          })
          .join("")}
      </div>
    `
    : "";

  viewEl.innerHTML = `
    <div class="explorer-summary-card">
      <div class="explorer-summary-head">
        <span class="explorer-summary-title">${escapeHtml(cat.label)}</span>
        <span class="grade-pill" id="explorer-cat-median-pill" style="background:${pillarScoreColor(catEx.median)}">${catEx.median !== null ? `${fmtNum(catEx.median, 1)} / 100` : "—"}</span>
      </div>
      <p class="explorer-summary-desc">${escapeHtml(cat.summary)} Adjust sub-report sliders below to tune this category's 0–100 grade and cascade changes up into Abundance.</p>
      <div class="explorer-extremes" id="explorer-cat-extremes">
        ${catEx.best ? `<span>Highest: <strong>${escapeHtml(catEx.best.name)}</strong> (${fmtNum(catEx.best.val, 1)})</span>` : ""}
        ${catEx.worst ? `<span>Lowest: <strong>${escapeHtml(catEx.worst.name)}</strong> (${fmtNum(catEx.worst.val, 1)})</span>` : ""}
      </div>
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
        <a class="explorer-topic-link" href="${escapeHtml(cat.topicUrl)}">Read full ${escapeHtml(cat.short)} report →</a>
        <button type="button" class="share-anchor-btn" id="copy-cat-link-btn"># Copy link</button>
      </div>
    </div>

    <div class="explorer-list-head">
      <span class="section-label">Scored Sub-Reports (${cat.scoredLayers.length})</span>
      <button type="button" class="link-btn" id="reset-cat-weights-btn">Reset category weights</button>
    </div>
    <div class="subreport-list">${scoredHtml}</div>
    ${contextHtml}
  `;

  linkDivisionMentionsInEl(document.getElementById("explorer-cat-extremes"));

  viewEl.querySelectorAll("[data-open-leaf]").forEach((btn) => {
    btn.addEventListener("click", () => navigateToLeaf(btn.dataset.openLeaf, { closeMobileSidebar: true }));
  });

  viewEl.querySelectorAll("[data-sub-layer]").forEach((slider) => {
    slider.addEventListener("input", (e) => {
      const cid = e.target.dataset.subCat;
      const lid = e.target.dataset.subLayer;
      if (!state.subWeights[cid]) state.subWeights[cid] = {};
      state.subWeights[cid][lid] = Number(e.target.value);
      const tot = cat.scoredLayers.reduce((acc, id) => acc + Number(state.subWeights[cid][id] ?? 2), 0);
      for (const id of cat.scoredLayers) {
        const vEl = document.getElementById(`sub-w-val-${id}`);
        if (vEl) {
          const p = tot > 0 ? Math.round((Number(state.subWeights[cid][id] ?? 2) / tot) * 100) : Math.round(100 / cat.scoredLayers.length);
          vEl.textContent = `${p}%`;
        }
      }
      updateLiveWeightCascades();
    });
  });

  document.getElementById("reset-cat-weights-btn")?.addEventListener("click", () => {
    state.subWeights[cat.id] = {};
    for (const lid of cat.scoredLayers) state.subWeights[cat.id][lid] = 2;
    recomputeCascadingScores();
    refreshAll();
    syncUrlState();
  });

  const copyCatBtn = document.getElementById("copy-cat-link-btn");
  if (copyCatBtn) {
    copyCatBtn.addEventListener("click", () => {
      copyTextWithFeedback(copyCatBtn, buildShareUrl({ cat: cat.id, includeView: true }), "# Copy link");
    });
  }
}

function renderLeafExplorer(viewEl, layer, cat) {
  const layerById = new Map(MAP_LAYERS.map((l) => [l.id, l]));
  const siblings = cat ? [...cat.scoredLayers, ...cat.contextLayers] : [];
  const pillsHtml = siblings
    .map((lid) => {
      const l = layerById.get(lid);
      if (!l) return "";
      const isAct = l.id === layer.id;
      return `<button type="button" class="chip ${isAct ? "active" : ""}" data-open-leaf="${escapeHtml(l.id)}">${escapeHtml(l.shortName)}</button>`;
    })
    .join("");

  viewEl.innerHTML = `
    <div class="leaf-nav-bar">
      ${
        cat
          ? `<button type="button" class="back-cat-btn" data-back-cat="${escapeHtml(cat.id)}">← Back to ${escapeHtml(cat.short)} (0–100 grade)</button>`
          : `<button type="button" class="back-cat-btn" data-back-root="true">← Back to Abundance</button>`
      }
    </div>
    ${pillsHtml ? `<div class="sibling-pills">${pillsHtml}</div>` : ""}
  `;

  viewEl.querySelector("[data-back-cat]")?.addEventListener("click", (e) => {
    navigateToCategory(e.currentTarget.dataset.backCat);
  });
  viewEl.querySelector("[data-back-root]")?.addEventListener("click", () => navigateToRoot());
  viewEl.querySelectorAll("[data-open-leaf]").forEach((btn) => {
    btn.addEventListener("click", () => navigateToLeaf(btn.dataset.openLeaf, { closeMobileSidebar: true }));
  });
}

function renderLayerSelector() {
  renderBreadcrumbs();

  const filterInp = document.getElementById("report-filter-input");
  if (filterInp && !filterInp.dataset.bound) {
    filterInp.dataset.bound = "true";
    filterInp.addEventListener("input", (e) => {
      state.reportFilterQuery = e.target.value;
      renderReportFilterResults();
    });
  }
  renderReportFilterResults();

  const viewEl = document.getElementById("explorer-view");
  const infoCard = document.getElementById("layer-info-card");
  if (!viewEl) return;

  if (state.navLevel === "root") {
    infoCard?.classList.add("hidden");
    renderRootExplorer(viewEl);
    return;
  }

  if (state.navLevel === "category") {
    const cat = getCategoryById(state.activeCategoryId);
    if (cat) {
      infoCard?.classList.add("hidden");
      renderCategoryExplorer(viewEl, cat);
      return;
    }
  }

  const layer = getActiveLayer();
  const cat = getCategoryForLayer(layer.id);
  renderLeafExplorer(viewEl, layer, cat);
  infoCard?.classList.remove("hidden");
  renderLayerInfoCard();
}

function renderLayerInfoCard() {
  const card = document.getElementById("layer-info-card");
  const layer = getActiveLayer();

  let extraNote = "";
  let methodNote = "";
  if (layer.id === "housing_approvals_rate" || layer.id === "higher_density_share") {
    const bw = state.buildingApprovals?.window;
    const bns = state.buildingApprovals?.national_summary || {};
    const wTxt = bw ? `${bw.earliest_month || bw.start || "2025-10"} to ${bw.latest_month || bw.end || "2026-09"}` : "rolling 12 months";
    const totApp = bns.total_approvals_12m ?? bns.total_dwellings_approved_12m;
    extraNote = `Rolling 12-month ABS \`BA_SA2\` new dwelling approvals (${wTxt})${totApp ? ` — **${fmtNum(totApp)}** homes nationally` : ""}, spatially apportioned from SA2s onto all 150 divisions.`;
    methodNote = state.buildingApprovals?.methodology_note || "";
  } else if (layer.id === "solar_per_dwelling" || layer.id === "battery_per_dwelling") {
    const src = state.physicalEnergy?.source || {};
    extraNote = `Official CER small-scale rooftop solar PV (2001–present) & SRES battery storage (Jul 2025–present${src.battery_recent_12m_window ? `, recent window ${src.battery_recent_12m_window}` : ""}), mapped from **2,634** residential postcodes onto 150 divisions.`;
    methodNote = state.physicalEnergy?.methodology_note || "";
  } else if (layer.id === "high_rent_pct" || layer.id === "social_housing_pct" || layer.id === "high_mortgage_pct") {
    const pns = state.physicalHousing?.national_summary || {};
    extraNote = `Native ABS 2021 Census CED tables (\`C21_G37\`, \`C21_G38\`, \`C21_G40\`) across 149 divisions; thresholds **${pns.high_rent_threshold || "$550+/week"}** rent and **${pns.high_mortgage_threshold || "$3,000+/month"}** mortgage. Bullwinkel WA is marked \`null\` (created after 2021 Census).`;
    methodNote = state.physicalHousing?.methodology_note || "";
  } else if ((layer.id === "vote_participation_pct" || layer.id === "same_day_non_votes") && state.directVotes?.window) {
    const w = state.directVotes.window;
    const sum = state.directVotes.national_vote_breakdown_summary || {};
    if (layer.id === "same_day_non_votes") {
      extraNote = `Across **${state.directVotes.total_divisions || 199}** recorded votes (${w.sitting_days_with_divisions || 34} sitting days), non-Speaker MPs sat out **${fmtNum(sum.total_same_day_non_votes || 4397)}** votes on sitting days they otherwise voted (median **${fmtNum(sum.median_same_day_non_votes ?? 23, 0)}** per MP). House rules have no formal abstain vote and do not publish whip pairs in official vote records.`;
    } else {
      const paWin = state.parliamentAttention?.window;
      const attnPart = paWin?.total_speeches
        ? ` Indexed alongside **${fmtNum(paWin.total_speeches)}** floor speeches across **${paWin.sitting_days || 40}** sitting days (click any electorate → **MP Votes** tab for the 4-bucket breakdown and Attention chart).`
        : "";
      extraNote = `Direct roll-call window: ${w.earliest_date || "2026"} to ${w.latest_date || "2026"} (**${state.directVotes.total_divisions || 199}** House divisions).${attnPart}`;
    }
  } else if (layer.id === "epbc_referrals_count" || layer.id === "npi_per_100sqkm") {
    const ns = state.healthEnvIntegrity?.national_summary || {};
    const epTot = ns.epbc_referrals_mapped ?? ns.epbc_referrals_total;
    const npTot = ns.npi_facilities_mapped ?? ns.npi_facilities_total;
    if (layer.id === "epbc_referrals_count" && epTot !== undefined) {
      extraNote = `**${fmtNum(epTot)}** EPBC referrals (${ns.epbc_referrals_window || "2023–2026"}) spatially intersected across ${ns.divisions_with_epbc_referrals || 121} divisions.`;
    } else if (layer.id === "npi_per_100sqkm" && npTot !== undefined) {
      extraNote = `**${fmtNum(npTot)}** NPI industrial reporting facilities normalised by electorate land area (per 100 km²).`;
    }
  } else if (
    layer.id === "rungs_affordable_30pct" ||
    layer.id === "min_wage_rent_share_pct" ||
    layer.id === "jobseeker_solo_rent_share_pct" ||
    layer.id === "rent_to_mortgage_pct" ||
    layer.id === "approvals_per_1k_residents" ||
    layer.id === "new_residents_per_approved_home" ||
    layer.id === "people_per_occupied_dwelling" ||
    layer.id === "unoccupied_dwelling_pct"
  ) {
    const hns = state.housingLivingFloor?.national_summary || {};
    const sc = hns.rent_2026_source_counts || {};
    extraNote = `2026 rents: NSW bonds (${sc.nsw_fair_trading_2026_10 || 46}), VIC DFFH (${sc.vic_dffh_2026_06 || 38}), SA CBS (${sc.sa_cbs_2026_06 || 10}), ABS CPI-indexed (${sc.abs_c21_cpi_rent_indexed || 56}). National median 2026 rent: **$${fmtNum(hns.median_weekly_rent_2026_aud || 575)}/wk**.`;
    methodNote = state.housingLivingFloor?.methodology_note || "";
  } else if (
    layer.id === "median_taxable_income_aud" ||
    layer.id === "net_rent_loss_share_pct" ||
    layer.id === "unemployment_rate_pct" ||
    layer.id === "jobseeker_to_unemployed_ratio" ||
    layer.id === "concession_cards_per_100_residents"
  ) {
    const ins = state.incomeLabour?.national_summary || {};
    extraNote = `ATO FY ${ins.ato_income_year || "2023–24"} (${fmtNum(ins.taxpayers_total)} taxpayers) & JSA SALM ${ins.salm_quarter || "Jun-26"} (**${fmtNum(ins.unemployment_rate_pct, 2)}%** headline vs. **${fmtNum(ins.jobseeker_to_unemployed_ratio, 2)}×** JobSeeker ratio).`;
    methodNote = state.incomeLabour?.methodology_note || "";
  } else if (
    layer.id === "unemployment_payment_rate_pct" ||
    layer.id === "working_age_support_pct_residents" ||
    layer.id === "bond_vs_cpi_rent_gap_pp" ||
    layer.id === "local_rent_to_local_wage_pct" ||
    layer.id === "mean_to_median_income_ratio"
  ) {
    const hns = state.headlineVsReality?.national_summary || {};
    const lu = state.headlineVsReality?.national_macro?.labour_underutilisation || {};
    if (layer.id === "unemployment_payment_rate_pct") {
      extraNote = `Nationally **${fmtNum(hns.unemployment_payment_total)}** people receive JobSeeker + Youth Allowance (Other) (**${fmtNum(hns.unemployment_payment_rate_pct, 2)}%** of SALM labour force, **${fmtNum(hns.unemployment_payment_to_headline_ratio, 2)}×** SALM headline **${fmtNum(hns.headline_unemployment_salm_pct, 2)}%**). Broad ABS underutilisation (${lu.period || "2026-10"}): **${fmtNum(lu.underutilisation_rate_pct, 2)}%** (**${fmtNum(lu.underutilised_persons)}** people).`;
    } else if (layer.id === "working_age_support_pct_residents") {
      extraNote = `**${fmtNum(hns.working_age_support_total)}** Australians (**${fmtNum(hns.working_age_support_pct_residents, 2)}%** of total residents) receive working-age non-student income support (JobSeeker, YA-Other, DSP, Parenting Single, Carer). *Note: a modest share also work part-time hours.*`;
    } else if (layer.id === "bond_vs_cpi_rent_gap_pp") {
      extraNote = `Across the **${hns.direct_bond_divisions_count || 94}** open-bond divisions (NSW, VIC, SA), 2021–2026 new-lease bond rent growth sits a median **+${fmtNum(hns.median_bond_vs_cpi_rent_gap_pp, 1)} pp** above 5-year ABS CPI Rent. States and territories without open bond registers are left blank.`;
    } else if (layer.id === "local_rent_to_local_wage_pct") {
      extraNote = `Across all 150 divisions, local 2026 median rent equals a median **${fmtNum(hns.median_local_rent_to_local_wage_pct, 1)}%** of local ATO median weekly pay; over 5 years, the ABS Employee LCI (**+${fmtNum(hns.employee_lci_5y_pct, 1)}%**) rose **+${fmtNum(hns.lci_minus_wpi_pp, 1)} pp** faster than the WPI (**+${fmtNum(hns.wpi_5y_pct, 1)}%**).`;
    } else {
      extraNote = `Across 150 divisions, mean taxable income sits a median **${fmtNum(hns.median_mean_to_median_income_ratio, 2)}×** above median taxable income, well above what a typical local taxpayer earns.`;
    }
    methodNote = state.headlineVsReality?.methodology_note || "";
  } else if (
    layer.id === "pad_asr_per_100k" ||
    layer.id === "gp_avg_oop_aud" ||
    layer.id === "specialist_avg_oop_aud" ||
    layer.id === "gp_services_per_person" ||
    layer.id === "gp_fte_per_100k" ||
    layer.id === "gp_visits_per_gp_fte_per_week" ||
    layer.id === "avg_age_est_years"
  ) {
    const mns = state.medicareHealth?.national_summary || {};
    const mc = state.medicareHealth?.correlations || {};
    if (layer.id === "pad_asr_per_100k") {
      extraNote = `AIHW MORT 2020–2024: **${fmtNum(mns.pad_pct_of_premature, 1)}%** of deaths under 75 (**${fmtNum(mns.pad_deaths_5y_total)}** over 5 yrs) were potentially avoidable (median **${fmtNum(mns.median_division_pad_asr_per_100k, 1)}/100k**). Age-adjusted correlation with division age is **r = ${mc.avg_age_vs_pad_asr?.r >= 0 ? "+" : ""}${fmtNum(mc.avg_age_vs_pad_asr?.r, 2)}** vs. SEIFA advantage **r = ${fmtNum(mc.seifa_irsad_vs_pad_asr?.r, 2)}**.`;
    } else if (layer.id === "gp_avg_oop_aud") {
      extraNote = `AIHW FY 2024–25 across all **150** divisions: national average GP gap is **$${fmtNum(mns.gp_avg_oop_aud, 2)}/visit** (**$${fmtNum(mns.gp_annual_oop_per_patient_aud, 0)}/patient/yr**); Medicare covers **${fmtNum(mns.gp_medicare_coverage_pct, 1)}%** of total GP fees (averaged across both bulk-billed and privately billed visits).`;
    } else if (layer.id === "specialist_avg_oop_aud") {
      extraNote = `AIHW FY 2024–25: national average specialist gap is **$${fmtNum(mns.specialist_avg_oop_aud, 2)}/visit** (**$${fmtNum(mns.specialist_annual_oop_per_patient_aud, 0)}/patient/yr**); Medicare covers **${fmtNum(mns.specialist_medicare_coverage_pct, 1)}%** of total specialist fees.`;
    } else if (layer.id === "gp_services_per_person") {
      extraNote = `AIHW FY 2024–25: **${fmtNum(mns.gp_services_per_person, 2)}** Medicare-subsidised GP visits per person/year nationally (**${fmtNum(mns.gp_services_total)}** total services); correlation with division average age is **r = +${fmtNum(mc.avg_age_vs_gp_attendances?.r, 2)}** (Chronic Care Plans: **r = +${fmtNum(mc.avg_age_vs_chronic_plans?.r, 2)}**).`;
    } else if (layer.id === "gp_fte_per_100k") {
      extraNote = `NHWDS ${mns.nhwds_year || "2025"}: **${fmtNum(mns.gp_headcount_total)}** employed specialist GPs (**${fmtNum(mns.gp_fte_clinical_total, 0)}** Clinical FTE = **${fmtNum(mns.gp_fte_per_100k, 1)}/100k**, or 1 Clinical GP FTE per **${fmtNum(mns.residents_per_gp_fte)}** residents). Higher-SEIFA divisions attract more GPs (**r = +${fmtNum(mc.gp_fte_per_100k_vs_seifa_irsad?.r, 2)}**) and charge higher gaps (**r = +${fmtNum(mc.gp_fte_per_100k_vs_gp_oop_gap?.r, 2)}**).`;
    } else if (layer.id === "gp_visits_per_gp_fte_per_week") {
      extraNote = `National average **${fmtNum(mns.gp_visits_per_gp_fte_per_week, 1)}** resident Medicare GP visits per local Clinical GP FTE/week (strongly inverse to GP gap fees: **r = ${fmtNum(mc.gp_workload_vs_gp_oop_gap?.r, 2)}**). Reflects both local GP strain and cross-boundary commuting from outer suburbs to CBD/hub clinics.`;
    } else {
      extraNote = `Across all **150** divisions, average age strongly predicts **crude mortality** (**r = +${fmtNum(mc.avg_age_vs_crude_mortality?.r, 2)}**) yet drops to **r = +${fmtNum(mc.avg_age_vs_all_cause_asr?.r, 2)}** for age-standardised mortality and **r = +${fmtNum(mc.avg_age_vs_pad_asr?.r, 2)}** for potentially avoidable deaths.`;
    }
    methodNote = state.medicareHealth?.methodology_note || "";
  } else if (layer.id === "dss_rent_assistance") {
    extraNote = `Native quarterly DSS payment counts keyed directly by ABS 2024/2025 Commonwealth Electoral Division (no spatial interpolation).`;
    methodNote = state.equitySurvival?.dss_by_division?.methodology_note || "";
  } else if (
    layer.id === "seifa_irsad" ||
    layer.id === "seifa_ieo_minus_ier" ||
    layer.id === "commute_active_public" ||
    layer.id === "car_locked_pct" ||
    layer.id === "disability_assistance_pct"
  ) {
    if (layer.id === "seifa_irsad" || layer.id === "seifa_ieo_minus_ier") {
      extraNote = `Population-weighted ABS SEIFA 2021 scores (national mean **1,000**) aggregated from SA2s across all 150 divisions, including Bullwinkel WA.`;
    } else if (layer.id === "disability_assistance_pct") {
      extraNote = `Native ABS 2021 Census (\`C21_G18_CED\`) share of stated population needing assistance with core activities (149 divisions; Bullwinkel WA \`null\`).`;
    } else {
      extraNote = `ABS 2021 Census (\`C21_G62_CED\`) travel-to-work shares calculated over workers who physically travelled, so August 2021 work-from-home lockdowns do not skew transport mode shares.`;
    }
    methodNote = state.mobilityWaits?.methodology_note || "";
  } else if (
    layer.id === "weighted_mean_icsea" ||
    layer.id === "icsea_sector_gap" ||
    layer.id === "govt_enrolment_share_pct" ||
    layer.id === "student_teacher_ratio_all" ||
    layer.id === "student_teacher_ratio_govt" ||
    layer.id === "bottom_sea_quarter_pct" ||
    layer.id === "year12_completion_pct" ||
    layer.id === "bachelor_plus_pct" ||
    layer.id === "help_debt_holders_pct"
  ) {
    const edNat = state.education?.national_summary || {};
    const ins = state.incomeLabour?.national_summary || {};
    if (layer.id === "weighted_mean_icsea") {
      extraNote = `ACARA 2025 (**${fmtNum(edNat.schools_mapped || 9755)}** schools, **${fmtNum(Number(edNat.total_enrolments_fte || 4173085) / 1e6, 2)}M** FTE students): national enrolment-weighted mean ICSEA is **${fmtNum(edNat.weighted_mean_icsea || 1035.1, 1)}** (**${fmtNum(edNat.govt_mean_icsea || 1011.4, 1)}** public vs. **${fmtNum(edNat.non_govt_mean_icsea || 1075.2, 1)}** non-government).`;
    } else if (layer.id === "icsea_sector_gap") {
      extraNote = `Nationally, non-government schools average **+${fmtNum(edNat.icsea_sector_gap || 63.8, 1)}** ICSEA points above public schools, widening past +110 points in regional and remote electorates.`;
    } else if (layer.id === "govt_enrolment_share_pct") {
      extraNote = `Across Australia, **${fmtNum(edNat.govt_enrolment_share_pct || 62.9, 1)}%** of FTE students attend government schools and **${fmtNum(edNat.non_govt_enrolment_share_pct || 37.1, 1)}%** attend Catholic or Independent schools.`;
    } else if (layer.id === "student_teacher_ratio_all" || layer.id === "student_teacher_ratio_govt") {
      extraNote = `ACARA 2025 FTE enrolments divided by FTE teaching staff across **${fmtNum(edNat.schools_mapped || 9755)}** mapped schools (public mean **${fmtNum(edNat.student_teacher_ratio_govt || 12.87, 2)}** vs. non-government **${fmtNum(edNat.student_teacher_ratio_non_govt || 12.49, 2)}**).`;
    } else if (layer.id === "bottom_sea_quarter_pct") {
      extraNote = `Share of students in the national bottom socio-educational quarter (**${fmtNum(edNat.govt_bottom_sea_quarter_pct || 30.8, 1)}%** in public schools vs. **${fmtNum(edNat.non_govt_bottom_sea_quarter_pct || 14.5, 1)}%** in non-government schools).`;
    } else if (layer.id === "year12_completion_pct" || layer.id === "bachelor_plus_pct") {
      extraNote = `ABS 2021 Census Education (\`C21_G16_CED\`, \`C21_G49_CED\`) across 149 Census CEDs (Bullwinkel WA left blank until 2026 Census CED release).`;
    } else {
      extraNote = `ATO FY ${ins.ato_income_year || "2023–24"}: **${fmtNum(ins.help_debt_holders_total || 2349464)}** Australians hold **$${fmtNum(Number(ins.help_debt_total_aud || 66.89e9) / 1e9, 2)}B** in HECS-HELP debt.`;
    }
    methodNote = layer.id === "help_debt_holders_pct"
      ? (state.incomeLabour?.methodology_note || "")
      : (state.education?.methodology_note || "");
  } else if (
    layer.id === "ulp_median_cpl" ||
    layer.id === "ulp_margin_above_tgp_cpl"
  ) {
    const bw = state.fuelExcise?.bowser_breakdown_national || {};
    extraNote = `Across **4,739** stations in WA, QLD, NSW, and ACT, median ULP is **${fmtNum(bw.observed_median_retail_ulp_cpl || 199.9, 1)} c/L** (wholesale ex-tax **${fmtNum(bw.wholesale_ex_tax_cpl || 113.4, 1)}c** + federal excise **${fmtNum(bw.federal_excise_cpl || 53.7, 1)}c** + GST **${fmtNum(bw.gst_cpl || 18.2, 1)}c** + retail margin **${fmtNum(bw.gross_retail_margin_ex_gst_cpl || 14.6, 1)}c**). VIC, SA, TAS, and NT are left blank where open station CSVs are not published.`;
    methodNote = state.fuelExcise?.methodology_note || "";
  } else if (layer.id === "food_vs_wage_gap_pp") {
    extraNote = `ABS Food CPI rose **+25.5%** over 5 years vs. **+19.0%** WPI wages (**+6.5 pp** gap nationally). ABARES farm-gate wheat fell **-11.8%** while retail bread rose **+26.3%**, and NT remote baskets cost **+40.4%** more than urban supermarkets.`;
    methodNote = state.foodPrices?.methodology_note || "";
  } else if (layer.id === "insurance_cpi_5y_pct" || layer.id === "home_insurance_claims_ratio_pct") {
    const insNat = state.insurance?.national_summary || {};
    extraNote = `ABS Insurance CPI rose **+${fmtNum(insNat.cpi_insurance_5y_pct || 46.9, 1)}%** over 5 years (**+${fmtNum(insNat.insurance_vs_wage_gap_pp || 27.9, 1)} pp** above wages). APRA Home & Contents claims ratio averages **${fmtNum(insNat.home_contents_payout_ratio_pct || 67.2, 1)}%** nationally (QLD **133.2%** vs. NSW **42.1%**).`;
    methodNote = state.insurance?.methodology_note || "";
  } else if (layer.id === "spotlight_bills_aye_pct") {
    const bs = state.billsSpotlight;
    const gaps = bs?.absent_from_floor_gaps || {};
    if (!getActiveSpotlightBill()) {
      extraNote = gaps.note || `Across all **199** recorded House divisions over the last 12 months, **0** divisions covered supermarket pricing, direct rent caps, or general home, car, or life insurance.`;
    }
    methodNote = bs?.methodology_note || "";
  }

  let spotlightSelectorHtml = "";
  if (layer.id === "spotlight_bills_aye_pct" && Array.isArray(state.billsSpotlight?.spotlight_bills) && state.billsSpotlight.spotlight_bills.length) {
    const bills = state.billsSpotlight.spotlight_bills;
    const scoredTotal = Number(state.billsSpotlight?.window?.scored_pro_abundance_items || 32);
    const activeBill = getActiveSpotlightBill();
    const optsHtml = [
      `<option value="" ${!activeBill ? "selected" : ""}>All ${scoredTotal} Scored Votes (Pro-Abundance % across ${bills.length} reviewed)</option>`,
      ...bills.map((b) => {
        const sel = activeBill && activeBill.id === b.id ? "selected" : "";
        const sm = getSpotlightStanceMeta(b);
        return `<option value="${escapeHtml(b.id)}" ${sel}>[${escapeHtml(sm.label)}] ${escapeHtml(getSpotlightBillTitle(b))} (${escapeHtml(b.date)} · ${escapeHtml(formatSpotlightOutcome(b))})</option>`;
      }),
    ].join("");

    let billBoxHtml = "";
    if (activeBill) {
      const t = activeBill.totals || {};
      const sm = getSpotlightStanceMeta(activeBill);
      const outcomeLabel = formatSpotlightOutcome(activeBill);
      const polarityLine = activeBill.pro_abundance_vote === "aye"
        ? `<div style="margin-top:5px;font-size:11.5px;color:#166534"><strong>Pro-abundance vote:</strong> Aye</div>`
        : activeBill.pro_abundance_vote === "no"
          ? `<div style="margin-top:5px;font-size:11.5px;color:#166534"><strong>Pro-abundance vote:</strong> No (voting against protected everyday Australians)</div>`
          : "";
      const summaryText = activeBill.plain_summary || activeBill.question_plain || "";
      billBoxHtml = `
        <div class="spotlight-bill-box" style="background:${sm.cardBg};border:1px solid ${sm.cardBorder};border-left:4px solid ${sm.leftBorder};border-radius:6px;padding:9px 10px">
          <div class="spotlight-bill-box-head" style="display:flex;flex-wrap:wrap;gap:5px;align-items:center;justify-content:space-between;margin-bottom:6px">
            <span style="display:inline-block;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:700;background:${sm.pillBg};color:${sm.pillColor};border:1px solid ${sm.pillBorder}">${escapeHtml(sm.label)}</span>
            <span style="display:inline-block;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:700;background:#ffffff;color:#334155;border:1px solid #cbd5e1">${escapeHtml(outcomeLabel)} · ${escapeHtml(activeBill.date || "")}</span>
          </div>
          <div style="font-size:12px;line-height:1.45">${escapeHtml(summaryText)}</div>
          ${polarityLine}
          <div class="spotlight-bill-counts" style="margin-top:6px">
            <span style="color:#15803d"><strong>${fmtNum(t.aye, 0)} Aye</strong></span>
            <span>·</span>
            <span style="color:#b91c1c"><strong>${fmtNum(t.no, 0)} No</strong></span>
            <span>·</span>
            <span style="color:#b45309"><strong>${fmtNum(t.sat_out, 0)} Sat out*</strong></span>
            <span>·</span>
            <span style="color:#57534e">${fmtNum(t.absent, 0)} Absent</span>
            <span>·</span>
            <span style="color:#475569">${fmtNum(t.speaker, 0)} Speaker</span>
          </div>
          <div style="margin-top:6px;display:flex;flex-wrap:wrap;gap:10px;font-size:11.5px">
            <a href="${escapeHtml(resolveParliamentVoteUrl(activeBill))}" target="_blank" rel="noopener">Bill &amp; Hansard (APH) ↗</a>
            <a href="/topics/parliament#bill-${encodeURIComponent(activeBill.id)}">Full review &amp; arguments →</a>
          </div>
        </div>
      `;
    }
    spotlightSelectorHtml = `
      <div class="spotlight-selector-wrap">
        <label class="spotlight-selector-label" for="spotlight-bill-select">Inspect Any of the ${bills.length} Recent Bills &amp; Motions (Last 12 Months)</label>
        <select id="spotlight-bill-select" class="spotlight-bill-select" aria-label="Choose an individual recent bill or motion to map">${optsHtml}</select>
        ${billBoxHtml}
      </div>
    `;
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

  const extraNoteIsBlock = /\n|^\s*[-*]\s+|^\s*\d+\.\s+/m.test(extraNote);
  const extraNoteHtml = extraNote
    ? extraNoteIsBlock
      ? `<div class="evidence-debate md-body"><div class="md-label"><strong>Data note:</strong></div>${renderMarkdown(extraNote)}</div>`
      : `<div class="evidence-debate"><strong>Data note:</strong> ${renderInlineMarkdown(extraNote)}</div>`
    : "";

  const methodHtml = methodNote
    ? `<details class="weights-box method-box">
         <summary>Technical methodology</summary>
         <div class="md-body">${renderMarkdown(methodNote)}</div>
       </details>`
    : "";

  card.innerHTML = `
    <div class="evidence-head">
      <span class="evidence-kicker">Active Map Layer · ${escapeHtml(layer.getUnit())}</span>
      <button type="button" class="share-anchor-btn" id="copy-layer-link-btn" title="Copy direct link to this map layer"># Copy link</button>
    </div>
    <div class="evidence-tagline">${escapeHtml(layer.name)}</div>
    <p class="evidence-summary">${escapeHtml(layer.description)}</p>
    ${spotlightSelectorHtml}
    ${extraNoteHtml}
    ${methodHtml}
    ${weightsHtml}
    <div class="evidence-citations" style="margin-top:6px">
      <a href="${escapeHtml(layer.sourceUrl)}" target="_blank" rel="noopener">${escapeHtml(layer.sourceLabel)} ↗</a>
    </div>
  `;

  const spotlightSelect = document.getElementById("spotlight-bill-select");
  if (spotlightSelect) {
    spotlightSelect.addEventListener("change", (e) => {
      selectSpotlightBill(e.target.value || null);
    });
  }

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

  linkDivisionMentionsInEl(card);
}

/* ==================== AUTO-LINK ELECTORATE MENTIONS IN-PLACE ==================== */
const DIV_SKIP_TAGS = new Set([
  "A", "BUTTON", "SELECT", "OPTION", "INPUT", "TEXTAREA",
  "CODE", "PRE", "SCRIPT", "STYLE", "SVG", "H1", "H2",
]);

const DIV_PREFIX_GUARD_RE = /(?:Greater|City of|Shire of|Town of|Municipality of|Rest of|University of|Royal|Port|Mount|Mt\.?|St\.?|Saint|East|West|North|South|Inner|Outer|Central|Upper|Lower|Lake|Cape|Bay|Point|Hon\.?|Mr\.?|Mrs\.?|Ms\.?|Dr\.?|Senator|MP)\s+$/;
const DIV_SUFFIX_GUARD_RE = /^\s+(?:Grammar|State School|Primary School|High School|Secondary|College|School|Campus|Hospital|Clinic|Health|Council|City Council|Regional Council|Shire|Metro|Metropolitan|Airport|CBD|Harbour|River|Valley|Bay|Beach|Road|Street|Ave|Avenue|Highway|Station|Line|University|Institute|Bank|Court|Park|Gardens|Zoo|Museum|Theatre|Opera|Bridge|Water|Energy|Power|Police|Rail|Train|Tram|Bus|Ferry|Plains|Ranges|Peninsula|Island|Basin|determined|DAs|region|area|suburbs|suburb|city|branch|party|Labor|Liberal|Greens)\b/i;

let _divMentionIndex = null;

function getDivisionMentionIndex() {
  if (_divMentionIndex) return _divMentionIndex;
  const divs = state.dataset?.divisions;
  if (!divs) return null;
  const nameToKey = new Map();
  const names = [];
  const mpNamePairs = new Set();
  for (const [key, d] of Object.entries(divs)) {
    const nm = String(d?.division || "").trim();
    if (nm && nm.length >= 3) {
      nameToKey.set(nm, key);
      names.push(nm);
    }
    const repName = String(d?.representative?.name || "").trim();
    if (repName) {
      mpNamePairs.add(repName);
      const parts = repName.split(/\s+/);
      if (parts.length >= 2) {
        mpNamePairs.add(`${parts[0]} ${parts[parts.length - 1]}`);
      }
    }
  }
  names.sort((a, b) => b.length - a.length);
  const escaped = names.map((n) => n.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const re = new RegExp(`(?<![A-Za-z0-9'’\\-])(${escaped.join("|")})(?![A-Za-z0-9'’\\-])`, "g");
  _divMentionIndex = { re, nameToKey, mpNamePairs };
  return _divMentionIndex;
}

function isFalsePositiveDivisionMention(text, matchIdx, matchText) {
  const before = text.slice(Math.max(0, matchIdx - 32), matchIdx);
  const after = text.slice(matchIdx + matchText.length, matchIdx + matchText.length + 32);
  if (DIV_PREFIX_GUARD_RE.test(before)) return true;
  if (DIV_SUFFIX_GUARD_RE.test(after)) return true;
  // Never link when the match is part of a sitting MP's full name (e.g. "Tim Wilson", "Alex Hawke", "Monique Ryan")
  const idx = getDivisionMentionIndex();
  if (idx?.mpNamePairs?.size) {
    const windowStr = text.slice(Math.max(0, matchIdx - 24), matchIdx + matchText.length + 24);
    for (const full of idx.mpNamePairs) {
      if (full.includes(matchText) && windowStr.includes(full)) {
        return true;
      }
    }
  }
  return false;
}

function linkDivisionMentionsInEl(rootEl, opts = {}) {
  if (!rootEl || typeof document === "undefined" || typeof document.createTreeWalker !== "function") return;
  const idx = getDivisionMentionIndex();
  if (!idx) return;
  const excludeKey = opts.excludeKey || null;
  const excludeSelector =
    ".abbr-term, .abbr-wrap, .abbr-popover, .map-div-link, .drawer-header, .physical-section-head, .vote-card-title, .vote-abstain-title, .role-chip, #card-local-spread .spread-row";

  const walker = document.createTreeWalker(rootEl, 4 /* NodeFilter.SHOW_TEXT */);
  const textNodes = [];
  let node;
  while ((node = walker.nextNode())) {
    const val = node.nodeValue;
    if (!val || val.length < 3) continue;
    const parent = node.parentElement;
    if (!parent || DIV_SKIP_TAGS.has(parent.tagName)) continue;
    if (parent.closest && parent.closest("a, button, select, option, input, textarea, code, pre, " + excludeSelector)) {
      continue;
    }
    textNodes.push(node);
  }

  for (const tn of textNodes) {
    const text = tn.nodeValue;
    idx.re.lastIndex = 0;
    let m;
    let last = 0;
    let frag = null;

    while ((m = idx.re.exec(text)) !== null) {
      const matched = m[1];
      const divKey = idx.nameToKey.get(matched);
      if (!divKey) continue;
      if (excludeKey && divKey === excludeKey) continue;
      if (isFalsePositiveDivisionMention(text, m.index, matched)) continue;

      if (!frag) frag = document.createDocumentFragment();
      if (m.index > last) {
        frag.appendChild(document.createTextNode(text.slice(last, m.index)));
      }
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "map-div-link";
      btn.dataset.divLink = divKey;
      btn.title = `Inspect ${matched} on the Live Map`;
      btn.textContent = matched;
      frag.appendChild(btn);
      last = m.index + matched.length;
    }

    if (frag) {
      if (last < text.length) {
        frag.appendChild(document.createTextNode(text.slice(last)));
      }
      tn.parentNode?.replaceChild(frag, tn);
    }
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

  const hlfSum = state.housingLivingFloor?.national_summary || {};
  const ilSum = state.incomeLabour?.national_summary || {};
  const minWageAff = hlfSum.divisions_affordable_at_30pct?.minimum_wage;
  const medRent26 = hlfSum.median_weekly_rent_2026_aud;
  const salmUnemp = ilSum.unemployment_rate_pct;
  const negGearPct = ilSum.net_rent_loss_share_pct;

  el.innerHTML = `
    <div class="physical-mini-row">
      <span class="muted">2026 Median Rent (150 divs)</span>
      <strong>${medRent26 ? `$${fmtNum(medRent26, 0)}/wk` : "—"}</strong>
    </div>
    ${minWageAff !== undefined ? `<div class="physical-mini-row"><span class="muted">Min-Wage Affordable (≤30%)</span><strong>${minWageAff} / 150 divs</strong></div>` : ""}
    ${salmUnemp !== undefined ? `<div class="physical-mini-row"><span class="muted">Unemployment (SALM Jun-26)</span><strong>${fmtNum(salmUnemp, 2)}% (${fmtNum(ilSum.jobseeker_to_unemployed_ratio, 2)}× JS)</strong></div>` : ""}
    ${negGearPct !== undefined ? `<div class="physical-mini-row"><span class="muted">Landlords Neg. Geared (ATO)</span><strong>${fmtNum(negGearPct, 1)}% ($${fmtNum(Number(ilSum.rent_interest_deductions_total_aud || 0) / 1e9, 1)}B int.)</strong></div>` : ""}
    <div class="physical-mini-row">
      <span class="muted">12m Dwellings Approved (ABS)</span>
      <strong>${approvals12m}</strong>
    </div>
    <div class="physical-mini-row">
      <span class="muted">Rooftop Solar / Batteries (CER)</span>
      <strong>${solarGw} · ${battVal}</strong>
    </div>
    ${craTot ? `<div class="physical-mini-row"><span class="muted">Rent Assistance (DSS ${escapeHtml(state.equitySurvival?.dss_by_division?.quarter || "2026-09")})</span><strong>${fmtNum(craTot, 0)}</strong></div>` : ""}
    ${state.education?.national_summary?.schools_mapped ? `<div class="physical-mini-row"><span class="muted">Schools Mapped (ACARA 2025)</span><strong>${fmtNum(state.education.national_summary.schools_mapped, 0)} (${fmtNum(state.education.national_summary.govt_enrolment_share_pct, 1)}% public)</strong></div>` : ""}
    ${hospitals ? `<div class="physical-mini-row"><span class="muted">Public Hospitals (AIHW)</span><strong>${fmtNum(hospitals, 0)}</strong></div>` : ""}
    ${directDas ? `<div class="physical-mini-row"><span class="muted">Direct State/Council DAs</span><strong>${fmtNum(directDas, 0)}</strong></div>` : ""}
    ${attnBadge ? `<div class="physical-mini-row" style="flex-direction:column;gap:2px"><span class="muted">House Attention vs. Votes</span><span style="font-size:10.5px;color:var(--accent)">${escapeHtml(String(attnBadge).slice(0, 120))}</span></div>` : ""}
  `;
  linkDivisionMentionsInEl(el);
}

function updateLegendAndStats() {
  const layer = getActiveLayer();
  const domain = computeLayerDomain(layer);
  state.activeDomain = domain;

  const activeBill = layer.id === "spotlight_bills_aye_pct" ? getActiveSpotlightBill() : null;
  const titleEl = document.getElementById("legend-title");
  const barEl = document.getElementById("legend-bar");
  const ticksEl = document.getElementById("legend-ticks");
  const catEl = document.getElementById("legend-categorical");
  const nodataEl = document.getElementById("legend-nodata");

  if (activeBill) {
    const t = activeBill.totals || {};
    const sm = getSpotlightStanceMeta(activeBill);
    if (titleEl) titleEl.textContent = `[${sm.label}] ${getSpotlightBillTitle(activeBill)} (${formatSpotlightOutcome(activeBill)})`;
    barEl?.classList.add("hidden");
    ticksEl?.classList.add("hidden");
    nodataEl?.classList.add("hidden");
    if (catEl) {
      catEl.classList.remove("hidden");
      catEl.innerHTML = SPOTLIGHT_VOTE_ORDER.map((code) => {
        const m = SPOTLIGHT_VOTE_META[code];
        const cnt = t[code] ?? 0;
        return `<span class="legend-cat-item"><span class="legend-cat-swatch" style="background:${m.color}"></span>${escapeHtml(m.label)} (${fmtNum(cnt, 0)})</span>`;
      }).join("");
    }
    const statsEl = document.getElementById("national-stats");
    if (statsEl) {
      statsEl.innerHTML = `
        <div class="stat-box">
          <div class="stat-val" style="color:#15803d">${fmtNum(t.aye ?? 0, 0)}</div>
          <div class="stat-lbl">Aye</div>
        </div>
        <div class="stat-box">
          <div class="stat-val" style="color:#b91c1c">${fmtNum(t.no ?? 0, 0)}</div>
          <div class="stat-lbl">No</div>
        </div>
        <div class="stat-box">
          <div class="stat-val" style="color:#d97706">${fmtNum(t.sat_out ?? 0, 0)}</div>
          <div class="stat-lbl">Sat out*</div>
        </div>
      `;
    }
    return;
  }

  barEl?.classList.remove("hidden");
  ticksEl?.classList.remove("hidden");
  nodataEl?.classList.remove("hidden");
  catEl?.classList.add("hidden");

  if (titleEl) titleEl.textContent = `${layer.shortName} (${layer.getUnit()})`;
  barEl.classList.toggle("legend-index", layer.scale === "index");
  barEl.classList.toggle("legend-abundance", layer.scale === "abundance");
  barEl.classList.toggle("legend-pressure", layer.scale === "pressure");
  barEl.classList.toggle("legend-neutral", layer.scale === "neutral");
  barEl.classList.toggle("legend-diverging", layer.scale === "diverging");

  document.getElementById("legend-low").textContent = domain.count ? layer.formatTick(domain.min) : "—";
  document.getElementById("legend-mid").textContent = domain.count
    ? (layer.logScale ? `${layer.formatTick(domain.mid)} (log scale)` : layer.formatTick(domain.mid))
    : "—";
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

  const localHeatmapPane = state.map.createPane("localHeatmap");
  localHeatmapPane.style.zIndex = "424";
  localHeatmapPane.style.pointerEvents = "none";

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
  return ABUNDANCE_CATEGORIES.some(
    (cat) => Number(state.catWeights[cat.id]) !== Number(DEFAULT_CAT_WEIGHTS[cat.id])
  );
}

function buildShareUrl(opts = {}) {
  const params = new URLSearchParams();
  const catOpt = opts.cat !== undefined ? opts.cat : (state.navLevel === "category" ? state.activeCategoryId : null);
  const layerId = opts.layer !== undefined ? opts.layer : state.activeLayerId;
  const divKey = opts.division !== undefined ? opts.division : state.selectedKey;
  const tab = opts.tab !== undefined ? opts.tab : state.activeTab;
  const modal = opts.modal !== undefined ? opts.modal : (state.licensesOpen ? "licenses" : null);

  if (catOpt && (opts.layer === undefined || String(layerId).startsWith("cat:"))) {
    params.set("cat", catOpt);
  } else if (layerId && layerId !== "overall_index" && !String(layerId).startsWith("cat:")) {
    params.set("layer", layerId);
  }
  const billId = opts.bill !== undefined ? opts.bill : state.activeSpotlightBillId;
  if (layerId === "spotlight_bills_aye_pct" && billId) {
    params.set("bill", billId);
  }
  if (isCustomWeights()) {
    params.set("w", ABUNDANCE_CATEGORIES.map((cat) => Number(state.catWeights[cat.id] ?? 3)).join(","));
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
  const nextTab = resolveTabId(tab);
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
    // 1. Custom category weights (e.g. ?w=5,3,3,3,3,2)
    const wParam = params.get("w");
    if (wParam) {
      const parts = wParam.split(",").map((x) => Number(x));
      if (parts.length === ABUNDANCE_CATEGORIES.length && parts.every((n) => Number.isFinite(n) && n >= 0 && n <= 50)) {
        ABUNDANCE_CATEGORIES.forEach((cat, i) => {
          state.catWeights[cat.id] = parts[i];
        });
        recomputeCascadingScores();
      }
    }

    // 2. Active map view: ?cat=<catId>, ?layer=<layerId>, ?bill=<billId>, or ?report=votes
    const reportParam = (params.get("report") || params.get("open") || "").trim().toLowerCase();
    const drawerParam = (params.get("drawer") || "").trim().toLowerCase();
    const catParam = params.get("cat");
    const layerParam = params.get("layer");
    const billParam = params.get("bill");

    if (layerParam) {
      const resolved = resolveLayerId(layerParam);
      if (resolved === "overall_index") {
        state.navLevel = "root";
        state.activeCategoryId = null;
        state.activeLayerId = "overall_index";
      } else if (MAP_LAYERS.some((l) => l.id === resolved)) {
        const parentCat = getCategoryForLayer(resolved);
        state.navLevel = "leaf";
        state.activeCategoryId = parentCat ? parentCat.id : null;
        state.activeLayerId = resolved;
      }
    } else if (billParam && getSpotlightBillById(billParam)) {
      state.navLevel = "leaf";
      state.activeCategoryId = "parliament";
      state.activeLayerId = "spotlight_bills_aye_pct";
    } else if (catParam && getCategoryById(catParam)) {
      const matchedCat = getCategoryById(catParam);
      state.navLevel = "category";
      state.activeCategoryId = matchedCat.id;
      state.activeLayerId = `cat:${matchedCat.id}`;
    } else if (reportParam === "votes" || reportParam === "attention" || reportParam === "parliament") {
      state.navLevel = "leaf";
      state.activeCategoryId = "parliament";
      state.activeLayerId = "vote_participation_pct";
    } else {
      state.navLevel = "root";
      state.activeCategoryId = null;
      state.activeLayerId = "overall_index";
    }

    if (billParam) {
      const matchedBill = getSpotlightBillById(billParam);
      state.activeSpotlightBillId = matchedBill ? matchedBill.id : null;
    } else {
      state.activeSpotlightBillId = null;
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

    // 6. Selected electorate + tab (?division= or ?div=, ?tab=physical|votes|speeches|hansard|money|planning)
    //    Also supports report/open deep-links (?report=votes, ?open=votes, ?report=speeches, ?drawer=summary)
    let divKey = resolveDivisionKey(params.get("division") || params.get("div"));
    let tabParam = params.get("tab") ? resolveTabId(params.get("tab")) : null;
    let targetHash = hash;

    const reportTabMap = {
      votes: "votes",
      attention: "votes",
      parliament: "votes",
      speeches: "hansard",
      hansard: "hansard",
      money: "money",
      planning: "planning",
      da: "planning",
      das: "planning",
    };
    if (reportParam && reportTabMap[reportParam]) {
      if (!tabParam) tabParam = reportTabMap[reportParam];
      if (!divKey && state.dataset?.divisions) {
        divKey = state.dataset.divisions.canberra
          ? "canberra"
          : Object.keys(state.dataset.divisions)[0];
      }
      if (!targetHash && (reportParam === "votes" || reportParam === "attention" || reportParam === "parliament")) {
        targetHash = "sec-2026-house-attention-vs-bills";
      }
    }

    if (divKey && state.dataset?.divisions?.[divKey]) {
      selectDivision(divKey, true, { animate: false });
      switchDrawerTab(tabParam || "physical", { silent: true });
      if (targetHash) scrollToAnchorTarget(targetHash);
    } else if (drawerParam === "summary" || reportParam === "summary") {
      scrollToAnchorTarget("national-physical-summary");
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
function getMapBorderTier(zoom) {
  if (zoom <= 5) return 0;
  if (zoom <= 7) return 1;
  return 2;
}

function borderStyleForDivision(fillColor, isSelected) {
  if (isSelected) {
    return { color: "#181a1b", weight: 2.4, opacity: 1 };
  }
  const z = state.map ? state.map.getZoom() : 4;
  const isSvg = state.basemap === "svg";
  if (z <= 5) {
    return { color: isSvg ? "#ffffff" : "#475569", weight: 0.5, opacity: 0.33 };
  }
  if (z <= 7) {
    return { color: isSvg ? "#ffffff" : "#475569", weight: 0.75, opacity: 0.78 };
  }
  return { color: isSvg ? "#ffffff" : "#475569", weight: isSvg ? 1.1 : 1.0, opacity: 0.88 };
}

function styleFeature(feature) {
  const key = feature.properties.key;
  const layer = getActiveLayer();
  const isSelected = key === state.selectedKey;
  const activeBill = layer.id === "spotlight_bills_aye_pct" ? getActiveSpotlightBill() : null;
  if (activeBill) {
    const voteCode = getSpotlightVoteForDivision(activeBill, key);
    const meta = SPOTLIGHT_VOTE_META[voteCode];
    const fillColor = meta ? meta.color : "#cbd5e1";
    const border = borderStyleForDivision(fillColor, isSelected);
    return {
      fillColor,
      fillOpacity: meta ? (state.basemap === "svg" ? 0.84 : 0.60) : (state.basemap === "svg" ? 0.78 : 0.48),
      ...border,
    };
  }
  const val = layer.getValue(key);
  const fillColor = colorForLayerValue(val, layer, state.activeDomain);
  const fillOpacity =
    val === null
      ? (state.basemap === "svg" ? 0.78 : 0.48)
      : (state.basemap === "svg" ? 0.82 : 0.56);
  const border = borderStyleForDivision(fillColor, isSelected);

  return {
    fillColor,
    fillOpacity,
    ...border,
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

/* ==================== CLIPPED SUB-DIVISION HEAT-MAP OVERLAY ==================== */
const PROXY_HEATMAP_LAYERS = new Set(["solar_per_dwelling", "battery_per_dwelling", "housing_approvals_rate"]);

function getSubdivisionMetricSpec(layerId, subData) {
  if (!layerId) return null;
  const fromIdx = subData?.metric_grain_map?.[layerId];
  if (fromIdx) return fromIdx;
  if (layerId === "help_debt_holders_pct") {
    return {
      grain: "poa",
      field: "help_debt_holders_pct",
      label: "Postcode HECS-HELP Debt Share (% of Taxpayers)",
      unit: "%",
    };
  }
  if (layerId === "seifa_irsad_score") {
    return subData?.metric_grain_map?.seifa_irsad || {
      grain: "sa2",
      field: "seifa_irsad",
      label: "SA2 SEIFA Advantage/Disadvantage (IRSAD)",
      unit: "score",
    };
  }
  return null;
}

function grainBadgeLabel(grain) {
  if (grain === "sa2") return "SA2";
  if (grain === "poa") return "Postcode";
  if (grain === "sa3") return "SA3";
  if (grain === "school") return "Schools";
  if (grain === "fuel") return "Fuel Stations";
  return String(grain || "").toUpperCase();
}

function extractSubdivisionPoints(subData, spec) {
  if (!subData || !spec) return [];
  const arrKey = spec.grain === "school" ? "schools" : spec.grain;
  const rows = Array.isArray(subData[arrKey]) ? subData[arrKey] : [];
  const out = [];
  for (const item of rows) {
    const val = item?.m?.[spec.field];
    const lat = Number(item?.lat);
    const lon = Number(item?.lon);
    if (val === null || val === undefined || !Number.isFinite(Number(val))) continue;
    if (!Number.isFinite(lat) || !Number.isFinite(lon)) continue;
    let subtitle = grainBadgeLabel(spec.grain);
    let weight = 1000;
    if (spec.grain === "school") {
      subtitle = item.sector || "School";
      weight = Number(item.enrolments || 100);
    } else if (spec.grain === "fuel") {
      subtitle = [item.brand, item.suburb].filter(Boolean).join(" · ") || "Service Station";
      weight = 500;
    } else if (spec.grain === "sa2") {
      weight = Number(item.pop || 1000);
    } else if (spec.grain === "poa") {
      weight = Number(item.taxpayers || 1000);
    }
    out.push({
      name: item.name || item.code || "Local area",
      subtitle,
      lat,
      lon,
      val: Number(val),
      weight,
    });
  }
  return out;
}

function formatSubUnitVal(val, layer, spec) {
  if (val === null || val === undefined || !Number.isFinite(Number(val))) return "—";
  const v = Number(val);
  if (spec?.field === "solar_kw_per_taxpayer") return `${fmtNum(v, 2)} kW/taxpayer`;
  if (spec?.field === "battery_to_solar_pct") return `${fmtNum(v, 1)}% solar attach`;
  if (layer?.id === "housing_approvals_rate" && spec?.field === "approvals_per_1k_residents") {
    return `${fmtNum(v, 1)} / 1k res`;
  }
  if (layer?.id === "weighted_mean_icsea") return `ICSEA ${fmtNum(v, 0)}`;
  if (layer?.formatValue) return layer.formatValue(v);
  return `${fmtNum(v, 1)} ${spec?.unit || ""}`.trim();
}

function clearLocalHeatmapCanvas() {
  if (state.localHeatmapCanvas && state.localHeatmapCanvas.parentNode) {
    state.localHeatmapCanvas.parentNode.removeChild(state.localHeatmapCanvas);
  }
  state.localHeatmapCanvas = null;
  state.localHeatmapPoints = [];
  state.localHeatmapMeta = null;
}

function hideLocalSuburbTip() {
  const tip = document.getElementById("local-suburb-tip");
  if (tip) tip.classList.add("hidden");
}

function updateLocalHeatmapBar(spec, pointCount) {
  const bar = document.getElementById("local-heatmap-bar");
  if (!bar) return;
  if (!state.selectedKey) {
    bar.classList.add("hidden");
    bar.innerHTML = "";
    return;
  }
  bar.classList.remove("hidden");
  if (!spec || !pointCount) {
    bar.innerHTML = `<span class="heatmap-static-note">Electorate-level data only</span>`;
    return;
  }
  const on = Boolean(state.localHeatmapOn);
  const grainLbl = grainBadgeLabel(spec.grain);
  bar.innerHTML = `
    <button type="button" id="local-heatmap-toggle-btn" class="heatmap-toggle-btn ${on ? "active" : ""}" aria-pressed="${on ? "true" : "false"}">
      <span>Local heat-map: ${on ? "On" : "Off"}</span>
      <span class="heatmap-grain-tag">${escapeHtml(grainLbl)} · ${pointCount}</span>
    </button>
  `;
  document.getElementById("local-heatmap-toggle-btn")?.addEventListener("click", () => {
    state.localHeatmapOn = !state.localHeatmapOn;
    renderLocalHeatmap();
  });
}

async function ensureSubdivisionLoaded(divKey) {
  if (!divKey) return null;
  if (state.subdivisionCache[divKey]) return state.subdivisionCache[divKey];
  if (state.subdivisionCache[`__inflight_${divKey}`]) return null;
  state.subdivisionCache[`__inflight_${divKey}`] = true;
  try {
    const data = await fetchJsonWithRetry(`/api/subdivision/${encodeURIComponent(divKey)}`, 1);
    delete state.subdivisionCache[`__inflight_${divKey}`];
    if (data && data.available !== false) {
      state.subdivisionCache[divKey] = data;
      if (state.selectedKey === divKey) {
        renderLocalHeatmap();
        refreshLocalSpreadCard(divKey);
      }
      return data;
    }
  } catch {
    delete state.subdivisionCache[`__inflight_${divKey}`];
  }
  return null;
}

function traceGeoFeaturePath(ctx, geom, map, offsetX, offsetY) {
  if (!geom) return;
  const polys = geom.type === "Polygon"
    ? [geom.coordinates]
    : (geom.type === "MultiPolygon" ? geom.coordinates : []);
  ctx.beginPath();
  for (const poly of polys) {
    for (const ring of poly) {
      if (!Array.isArray(ring) || ring.length < 2) continue;
      for (let i = 0; i < ring.length; i++) {
        const pt = map.latLngToLayerPoint([ring[i][1], ring[i][0]]);
        const x = pt.x - offsetX;
        const y = pt.y - offsetY;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.closePath();
    }
  }
}

function renderLocalHeatmap() {
  if (!state.selectedKey || !state.map) {
    clearLocalHeatmapCanvas();
    updateLocalHeatmapBar(null, 0);
    hideLocalSuburbTip();
    return;
  }

  const divKey = state.selectedKey;
  const layer = getActiveLayer();
  const subData = state.subdivisionCache[divKey];
  if (!subData) {
    clearLocalHeatmapCanvas();
    ensureSubdivisionLoaded(divKey);
    return;
  }

  const spec = getSubdivisionMetricSpec(layer.id, subData);
  const pts = spec ? extractSubdivisionPoints(subData, spec) : [];
  updateLocalHeatmapBar(spec, pts.length);

  if (!state.localHeatmapOn || !spec || !pts.length) {
    clearLocalHeatmapCanvas();
    hideLocalSuburbTip();
    return;
  }

  const feature = state.layerByKey[divKey]?.feature;
  const pane = state.map.getPane?.("localHeatmap");
  if (!feature?.geometry || !pane || typeof document === "undefined") {
    clearLocalHeatmapCanvas();
    return;
  }

  // Project division rings to compute screen bounding box, clamped to visible map viewport (+24px pad)
  const polys = feature.geometry.type === "Polygon"
    ? [feature.geometry.coordinates]
    : (feature.geometry.type === "MultiPolygon" ? feature.geometry.coordinates : []);
  let fMinX = Infinity, fMinY = Infinity, fMaxX = -Infinity, fMaxY = -Infinity;
  for (const poly of polys) {
    const outer = poly[0] || [];
    for (let i = 0; i < outer.length; i++) {
      const p = state.map.latLngToLayerPoint([outer[i][1], outer[i][0]]);
      if (p.x < fMinX) fMinX = p.x;
      if (p.y < fMinY) fMinY = p.y;
      if (p.x > fMaxX) fMaxX = p.x;
      if (p.y > fMaxY) fMaxY = p.y;
    }
  }
  const mapSize = state.map.getSize();
  const vpTL = state.map.containerPointToLayerPoint([0, 0]);
  const vpBR = state.map.containerPointToLayerPoint([mapSize.x, mapSize.y]);
  const pad = 24;
  const minX = Math.floor(Math.max(fMinX - 4, vpTL.x - pad));
  const minY = Math.floor(Math.max(fMinY - 4, vpTL.y - pad));
  const maxX = Math.ceil(Math.min(fMaxX + 4, vpBR.x + pad));
  const maxY = Math.ceil(Math.min(fMaxY + 4, vpBR.y + pad));
  const cssW = maxX - minX;
  const cssH = maxY - minY;
  if (cssW < 8 || cssH < 8) {
    clearLocalHeatmapCanvas();
    return;
  }

  // Determine colour domain: match national legend domain except proxy-unit sub-metrics
  let heatDomain = state.activeDomain;
  if (PROXY_HEATMAP_LAYERS.has(layer.id) || !heatDomain || !Number.isFinite(heatDomain.min)) {
    const pVals = pts.map((p) => p.val);
    const pMin = Math.min(...pVals);
    const pMax = Math.max(...pVals);
    heatDomain = { min: pMin, mid: (pMin + pMax) / 2, max: pMax > pMin ? pMax : pMin + 1 };
  }

  // Fast internal IDW grid (up to 160x160 px, smoothly upscaled -> <8 ms render)
  const maxGrid = 160;
  const aspect = cssW / cssH;
  const gridW = Math.max(24, Math.round(aspect >= 1 ? maxGrid : maxGrid * aspect));
  const gridH = Math.max(24, Math.round(aspect >= 1 ? maxGrid / aspect : maxGrid));
  const scaleX = gridW / cssW;
  const scaleY = gridH / cssH;

  // Project sub-unit points into both layer-space and grid-space
  const projPts = pts.map((pt) => {
    const lp = state.map.latLngToLayerPoint([pt.lat, pt.lon]);
    const cp = state.map.latLngToContainerPoint([pt.lat, pt.lon]);
    return {
      ...pt,
      lx: lp.x - minX,
      ly: lp.y - minY,
      gx: (lp.x - minX) * scaleX,
      gy: (lp.y - minY) * scaleY,
      cx: cp.x,
      cy: cp.y,
    };
  });

  // Offscreen IDW pixel buffer (adaptive power=2.2 with smooth distance floor)
  const off = document.createElement("canvas");
  off.width = gridW;
  off.height = gridH;
  const offCtx = off.getContext("2d");
  const img = offCtx.createImageData(gridW, gridH);
  const data = img.data;
  const diag = Math.hypot(gridW, gridH);
  const epsSq = Math.max(3, (diag * 0.032) ** 2);
  const alpha = state.basemap === "osm" ? 196 : 220;
  const nPts = projPts.length;

  for (let y = 0; y < gridH; y++) {
    const rowOff = y * gridW * 4;
    for (let x = 0; x < gridW; x++) {
      let num = 0;
      let den = 0;
      for (let i = 0; i < nPts; i++) {
        const dx = x - projPts[i].gx;
        const dy = y - projPts[i].gy;
        const d2 = dx * dx + dy * dy + epsSq;
        const w = 1 / (d2 * Math.pow(d2, 0.1)); // power = 2.2 on distance (d2^1.1)
        num += projPts[i].val * w;
        den += w;
      }
      const interp = den > 0 ? num / den : projPts[0].val;
      const [r, g, b] = rgbForLayerValue(interp, layer, heatDomain);
      const idx = rowOff + x * 4;
      data[idx] = r;
      data[idx + 1] = g;
      data[idx + 2] = b;
      data[idx + 3] = alpha;
    }
  }
  offCtx.putImageData(img, 0, 0);

  // Create or reuse overlay canvas inside Leaflet localHeatmap pane
  let canvas = state.localHeatmapCanvas;
  if (!canvas || canvas.parentNode !== pane) {
    clearLocalHeatmapCanvas();
    canvas = document.createElement("canvas");
    canvas.className = "leaflet-zoom-hide local-heatmap-canvas";
    canvas.style.pointerEvents = "none";
    pane.appendChild(canvas);
    state.localHeatmapCanvas = canvas;
  }
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  canvas.width = Math.round(cssW * dpr);
  canvas.height = Math.round(cssH * dpr);
  canvas.style.width = `${cssW}px`;
  canvas.style.height = `${cssH}px`;
  L.DomUtil.setPosition(canvas, L.point(minX, minY));

  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, cssW, cssH);

  // 1) Clip strictly to exact electorate polygon rings (zero bleed outside border!)
  ctx.save();
  traceGeoFeaturePath(ctx, feature.geometry, state.map, minX, minY);
  ctx.clip("evenodd");
  ctx.imageSmoothingEnabled = true;
  ctx.imageSmoothingQuality = "high";
  ctx.drawImage(off, 0, 0, cssW, cssH);

  // 2) Draw crisp anchor dots for up to 80 sub-units (always keeping min/max + largest-weight)
  let dots = projPts;
  if (dots.length > 80) {
    const byVal = [...dots].sort((a, b) => a.val - b.val);
    const keep = new Set([byVal[0], byVal[byVal.length - 1]]);
    const byWeight = [...dots].sort((a, b) => b.weight - a.weight);
    for (const p of byWeight) {
      if (keep.size >= 80) break;
      keep.add(p);
    }
    dots = Array.from(keep);
  }
  for (let i = 0; i < dots.length; i++) {
    const p = dots[i];
    if (p.lx < -6 || p.lx > cssW + 6 || p.ly < -6 || p.ly > cssH + 6) continue;
    ctx.beginPath();
    ctx.arc(p.lx, p.ly, 3, 0, Math.PI * 2);
    ctx.fillStyle = "#181a1b";
    ctx.fill();
    ctx.lineWidth = 1.5;
    ctx.strokeStyle = "#ffffff";
    ctx.stroke();
  }
  ctx.restore();

  // 3) Re-stroke crisp dark electorate border cleanly on top of the gradient
  ctx.save();
  traceGeoFeaturePath(ctx, feature.geometry, state.map, minX, minY);
  ctx.strokeStyle = "#181a1b";
  ctx.lineWidth = 2.4;
  ctx.lineJoin = "round";
  ctx.stroke();
  ctx.restore();

  state.localHeatmapPoints = projPts;
  state.localHeatmapMeta = { divKey, spec, layer };
}

function handleLocalHeatmapPointer(e) {
  const meta = state.localHeatmapMeta;
  const pts = state.localHeatmapPoints;
  if (!state.localHeatmapOn || !meta || !pts || !pts.length || !e?.containerPoint) {
    hideLocalSuburbTip();
    return;
  }
  const px = e.containerPoint.x;
  const py = e.containerPoint.y;
  let best = null;
  let bestD2 = 34 * 34; // snap within 34px of a sub-unit anchor dot
  for (let i = 0; i < pts.length; i++) {
    const dx = pts[i].cx - px;
    const dy = pts[i].cy - py;
    const d2 = dx * dx + dy * dy;
    if (d2 < bestD2) {
      bestD2 = d2;
      best = pts[i];
    }
  }
  const tip = document.getElementById("local-suburb-tip");
  if (!tip) return;
  if (!best) {
    tip.classList.add("hidden");
    return;
  }
  const div = state.dataset?.divisions?.[meta.divKey];
  const divVal = meta.layer.getValue(meta.divKey);
  const divValStr = divVal !== null && divVal !== undefined ? meta.layer.formatValue(divVal) : "—";
  const localValStr = formatSubUnitVal(best.val, meta.layer, meta.spec);
  tip.innerHTML = `
    <strong>${escapeHtml(best.name)}</strong> <span class="muted">(${escapeHtml(best.subtitle)})</span>: <strong>${escapeHtml(localValStr)}</strong>
    <span class="tip-sub">${escapeHtml(div?.division || meta.divKey)} overall: ${escapeHtml(divValStr)}</span>
  `;
  tip.classList.remove("hidden");
}

function updateMapStyles() {
  if (!state.geoLayer) return;
  state.geoLayer.setStyle(styleFeature);
  if (state.selectedKey && state.layerByKey[state.selectedKey]) {
    state.layerByKey[state.selectedKey].bringToFront();
  }
  setSelectedDivisionOverlay(state.selectedKey);
  renderLocalHeatmap();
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
      metricText = `<span style="color:${pillarScoreColor(idx.score)}">Abundance ${fmtNum(idx.score, 1)} / 100</span> <span class="muted" style="font-weight:400;font-size:11px">(${idx.availablePillars}/${ABUNDANCE_CATEGORIES.length} categories)</span>`;
      const parts = ABUNDANCE_CATEGORIES.map((cat) => {
        const pv = idx.pillars[cat.id];
        return `${cat.short} ${pv !== null && pv !== undefined ? Math.round(pv) : "—"}`;
      });
      extraHoverHtml = `<div class="hover-pillars">${escapeHtml(parts.join(" · "))}</div>`;
    } else {
      metricText = `<span class="muted">Insufficient physical metrics</span>`;
    }
  } else if (layer.isCategoryLayer && layer.categoryId) {
    const cat = getCategoryById(layer.categoryId);
    if (val !== null && val !== undefined && cat) {
      metricText = `<span style="color:${pillarScoreColor(val)}">${escapeHtml(cat.short)} Grade ${fmtNum(val, 1)} / 100</span>`;
      const layerById = new Map(MAP_LAYERS.map((l) => [l.id, l]));
      const subParts = cat.scoredLayers
        .slice(0, 3)
        .map((lid) => {
          const sl = layerById.get(lid);
          const sv = sl ? sl.getValue(div.key) : null;
          return sl && sv !== null && sv !== undefined ? `${sl.shortName}: ${sl.formatValue(sv)}` : null;
        })
        .filter(Boolean);
      if (subParts.length) {
        extraHoverHtml = `<div class="hover-pillars">${escapeHtml(subParts.join(" · "))}</div>`;
      }
    } else {
      metricText = `<span class="muted">No category grade available</span>`;
    }
  } else if (layer.id === "spotlight_bills_aye_pct") {
    const activeBill = getActiveSpotlightBill();
    if (activeBill) {
      const code = getSpotlightVoteForDivision(activeBill, div.key);
      const meta = SPOTLIGHT_VOTE_META[code];
      const sm = getSpotlightStanceMeta(activeBill);
      if (meta) {
        metricText = `<span class="${meta.pillClass}">${escapeHtml(meta.pill)}</span> · ${escapeHtml(getSpotlightBillTitle(activeBill))}`;
        extraHoverHtml = `<div class="hover-pillars">${escapeHtml(sm.label)} · ${escapeHtml(activeBill.date || "")} · ${escapeHtml(formatSpotlightOutcome(activeBill))} (${activeBill.totals?.aye ?? 0} Aye / ${activeBill.totals?.no ?? 0} No)</div>`;
      } else {
        metricText = `<span class="muted">No vote record matched for this division</span>`;
      }
    } else {
      const mp = state.billsSpotlight?.by_division_key?.[div.key];
      if (mp?.is_speaker) {
        metricText = `<span class="vote-pill-speaker">SPEAKER</span> · Presides in Chair (Section 40)`;
      } else if (mp) {
        const proCnt = mp.pro_abundance_count ?? mp.aye_count;
        const proTot = mp.pro_abundance_scored_total ?? mp.spotlight_total;
        const proPct = mp.pro_abundance_pct ?? mp.aye_pct;
        metricText = `<span style="color:#15803d">${fmtNum(proCnt, 0)} / ${fmtNum(proTot, 0)} pro-abundance (${fmtNum(proPct, 1)}%)</span>`;
        extraHoverHtml = `<div class="hover-pillars">All ${fmtNum(mp.spotlight_total, 0)} reviewed: ${fmtNum(mp.aye_count, 0)} Aye · ${fmtNum(mp.no_count, 0)} No · ${fmtNum(mp.sat_out_count, 0)} Sat out* · ${fmtNum(mp.absent_count, 0)} Absent</div>`;
      } else {
        metricText = `<span class="muted">No 2026 spotlight record matched</span>`;
      }
    }
  } else if (val !== null && val !== undefined) {
    metricText = `<span style="color:var(--accent)">${escapeHtml(layer.formatValue(val))}</span> · ${escapeHtml(layer.shortName)}`;
    const pg = state.payGaps?.by_division_key?.[div.key];
    if (pg) {
      if (layer.id === "gender_income_gap_pct" && pg.male_median_weekly_aud != null && pg.female_median_weekly_aud != null) {
        extraHoverHtml = `<div class="hover-pillars">Male $${fmtNum(pg.male_median_weekly_aud, 0)}/wk vs. Female $${fmtNum(pg.female_median_weekly_aud, 0)}/wk ($${fmtNum(pg.gender_income_gap_weekly_aud, 0)}/wk gap)</div>`;
      } else if (layer.id === "income_gini_2024" && pg.top10_income_share_pct != null) {
        extraHoverHtml = `<div class="hover-pillars">Top 10% share ${fmtNum(pg.top10_income_share_pct, 1)}% · Top 1% ${fmtNum(pg.top1_income_share_pct, 1)}% · P80/P20 ${fmtNum(pg.p80_p20_ratio, 2)}x</div>`;
      } else if (layer.id === "capital_income_share_pct" && pg.investment_income_per_earner_2024 != null) {
        extraHoverHtml = `<div class="hover-pillars">Investment income $${fmtNum(pg.investment_income_per_earner_2024, 0)}/earner</div>`;
      } else if (layer.id === "seifa_irsad_score" && pg.seifa_irsad_decile != null) {
        extraHoverHtml = `<div class="hover-pillars">SEIFA Decile ${fmtNum(pg.seifa_irsad_decile, 0)} / 10</div>`;
      }
    }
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

function isMobileViewport() {
  if (typeof window === "undefined") return false;
  if (typeof window.matchMedia === "function") {
    return window.matchMedia("(max-width: 960px)").matches;
  }
  return (window.innerWidth || 1280) <= 960;
}

function updateMobileChrome() {
  const mobile = isMobileViewport();
  const layer = getActiveLayer();

  const fabName = document.getElementById("mobile-layers-fab-name");
  const activeSpotlightBill = layer.id === "spotlight_bills_aye_pct" ? getActiveSpotlightBill() : null;
  if (fabName) {
    if (state.navLevel === "root") fabName.textContent = "Abundance";
    else if (activeSpotlightBill) fabName.textContent = getSpotlightBillTitle(activeSpotlightBill);
    else fabName.textContent = layer.shortName;
  }

  const sidebar = document.getElementById("sidebar");
  const fabBtn = document.getElementById("mobile-layers-fab");
  const drawer = document.getElementById("drawer");
  const backdrop = document.getElementById("mobile-backdrop");
  const peek = document.getElementById("mobile-drawer-peek");
  const peekOpenBtn = document.getElementById("mobile-peek-open-btn");
  const peekTitle = document.getElementById("mobile-peek-title");
  const peekMetric = document.getElementById("mobile-peek-metric");

  if (!mobile) {
    state.mobileSidebarOpen = false;
    state.mobileDrawerOpen = false;
    sidebar?.classList.remove("mobile-open");
    drawer?.classList.remove("mobile-open");
    backdrop?.classList.remove("is-visible");
    peek?.classList.add("hidden");
    document.body?.classList?.remove("has-mobile-peek");
    fabBtn?.setAttribute("aria-expanded", "false");
    peekOpenBtn?.setAttribute("aria-expanded", "false");
    return;
  }

  const sidebarOpen = Boolean(state.mobileSidebarOpen);
  const drawerOpen = Boolean(state.selectedKey && state.mobileDrawerOpen);

  sidebar?.classList.toggle("mobile-open", sidebarOpen);
  fabBtn?.setAttribute("aria-expanded", sidebarOpen ? "true" : "false");

  drawer?.classList.toggle("mobile-open", drawerOpen);
  if (drawerOpen) drawer?.classList.remove("hidden");

  backdrop?.classList.toggle("is-visible", sidebarOpen || drawerOpen);
  backdrop?.setAttribute("aria-hidden", sidebarOpen || drawerOpen ? "false" : "true");

  const showPeek = Boolean(state.selectedKey && !drawerOpen && !sidebarOpen);
  if (peek) {
    peek.classList.toggle("hidden", !showPeek);
    if (state.selectedKey && state.dataset?.divisions?.[state.selectedKey]) {
      const div = state.dataset.divisions[state.selectedKey];
      if (peekTitle) peekTitle.textContent = `${div.division} (${div.state})`;
      if (peekMetric) {
        if (activeSpotlightBill) {
          const vCode = activeSpotlightBill.votes_by_division_key?.[div.key];
          const vMeta = SPOTLIGHT_VOTE_META[vCode];
          peekMetric.textContent = `${vMeta ? vMeta.label : "No data"} · ${activeSpotlightBill.bill_title}`;
        } else {
          const val = layer.getValue(div.key);
          const valStr = val !== null && val !== undefined ? layer.formatValue(val) : "No data";
          peekMetric.textContent = `${layer.shortName}: ${valStr}`;
        }
      }
    }
  }
  peekOpenBtn?.setAttribute("aria-expanded", drawerOpen ? "true" : "false");
  document.body?.classList?.toggle("has-mobile-peek", showPeek);
}

function openMobileSidebar() {
  state.mobileSidebarOpen = true;
  state.mobileDrawerOpen = false;
  updateMobileChrome();
}

function closeMobileSidebar() {
  state.mobileSidebarOpen = false;
  updateMobileChrome();
}

function openMobileDrawer() {
  if (!state.selectedKey) return;
  state.mobileSidebarOpen = false;
  state.mobileDrawerOpen = true;
  document.getElementById("drawer")?.classList.remove("hidden");
  updateMobileChrome();
}

function collapseMobileDrawer() {
  state.mobileDrawerOpen = false;
  updateMobileChrome();
}

function clearSelectedDivision() {
  document.getElementById("drawer")?.classList.add("hidden");
  state.selectedKey = null;
  state.mobileDrawerOpen = false;
  state.map?.invalidateSize(false);
  updateMapStyles();
  updateMobileChrome();
  syncUrlState();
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
  state.mobileSidebarOpen = false;
  state.mobileDrawerOpen = true;
  updateMobileChrome();
  state.map?.invalidateSize(false);

  if (zoomTo && state.layerByKey[key]) {
    const bounds = getPrimaryDivisionBounds(state.layerByKey[key]);
    if (isMobileViewport()) {
      const vh = window.innerHeight || 700;
      state.map.fitBounds(bounds, {
        maxZoom: 11,
        paddingTopLeft: [20, 62],
        paddingBottomRight: [20, Math.round(vh * 0.48)],
        animate: fitOpts.animate !== false,
      });
    } else {
      state.map.fitBounds(bounds, {
        maxZoom: 11,
        padding: [56, 56],
        animate: fitOpts.animate !== false,
      });
    }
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

  const hlf = state.housingLivingFloor?.by_division_key?.[div.key];
  const il = state.incomeLabour?.by_division_key?.[div.key];

  if (hlf) {
    const provLabel = RENT_SOURCE_LABELS[hlf.rent_2026_source] || hlf.rent_2026_source || "2026 Open Bonds / ABS CPI";
    lines.push("");
    lines.push("### Who Can Afford to Live Here? (2026 Rent vs. 9 Income Rungs)");
    lines.push(`- **Est. 2026 Weekly Rent:** $${fmtNum(hlf.est_weekly_rent_2026, 0)}/wk (${provLabel}) | **Rungs Affordable (≤30%):** ${hlf.rungs_affordable_30pct ?? "—"} / 9`);
    lines.push(`- **Minimum Wage ($1,005/wk):** ${fmtNum(hlf.min_wage_rent_share_pct, 1)}% of pay | **JobSeeker Solo ($524/wk incl. CRA):** ${fmtNum(hlf.jobseeker_solo_rent_share_pct, 1)}% of pay`);
    if (hlf.erp_2025) {
      lines.push(`- **2025 ERP:** ${fmtNum(hlf.erp_2025)} (+${fmtNum(hlf.erp_growth_1y)} / yr) | **New Residents per Approved Home:** ${fmtNum(hlf.new_residents_per_approved_home, 2)}`);
    }
  }

  if (il) {
    lines.push("");
    lines.push("### Income, Landlord Negative Gearing & Labour Market (ATO FY 2023–24 & JSA SALM Jun 2026)");
    lines.push(`- **Median Taxable Income:** ${fmtAudExact(il.median_taxable_income_aud)}/yr (Median Wage: $${fmtNum(il.median_weekly_wage_aud, 0)}/wk) | **Landlords Negatively Geared:** ${fmtNum(il.net_rent_loss_share_pct, 1)}% (Rental interest deductions: ${fmtAud(il.rent_interest_deductions_aud)})`);
    lines.push(`- **Headline Unemployment (SALM Jun 2026):** ${fmtNum(il.unemployment_rate_pct, 2)}% (${il.unemployment_rate_yoy_pp >= 0 ? "+" : ""}${fmtNum(il.unemployment_rate_yoy_pp, 2)}pp YoY) | **DSS JobSeeker:** ${fmtNum(il.dss_jobseeker_count)} (${fmtNum(il.jobseeker_to_unemployed_ratio, 2)}× headline) | **Concession Cards:** ${fmtNum(il.concession_cards_per_100_residents, 1)} / 100 residents`);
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

  const edDiv = state.education?.by_division_key?.[div.key];
  if (edDiv) {
    lines.push("");
    lines.push("### Education & Schools (ACARA 2025, ABS Census Education & PC RoGS 2026)");
    lines.push(
      `- **Schools Mapped:** ${fmtNum(edDiv.school_count)} (${fmtNum(edDiv.govt_school_count)} Govt, ${fmtNum(edDiv.catholic_school_count)} Catholic, ${fmtNum(edDiv.independent_school_count)} Independent) | **Public Enrolment Share:** ${fmtNum(edDiv.govt_enrolment_share_pct, 1)}%`
    );
    lines.push(
      `- **Mean ICSEA:** ${fmtNum(edDiv.weighted_mean_icsea, 1)} (Public ${fmtNum(edDiv.govt_mean_icsea, 1)} vs. Non-Govt ${fmtNum(edDiv.non_govt_mean_icsea, 1)}; Gap ${edDiv.icsea_sector_gap != null ? `${edDiv.icsea_sector_gap >= 0 ? "+" : ""}${fmtNum(edDiv.icsea_sector_gap, 1)}` : "—"}) | **Students / Teacher:** ${fmtNum(edDiv.student_teacher_ratio_all, 2)}`
    );
    if (edDiv.census_2021_available !== false && edDiv.year12_completion_pct != null) {
      lines.push(
        `- **Adult Attainment (Census 2021):** Year 12 ${fmtNum(edDiv.year12_completion_pct, 1)}% | Bachelor+ ${fmtNum(edDiv.bachelor_plus_pct, 1)}% | TAFE/Cert/Diploma ${fmtNum(edDiv.tafe_cert_diploma_pct, 1)}%`
      );
    }
  }

  const fuelDiv = state.fuelExcise?.by_division_key?.[div.key];
  const stCodeCit = Object.entries(STATE_FULL_NAMES).find(([, full]) => full === (div.state || "").toLowerCase())?.[0];
  const foodStCit = stCodeCit ? state.foodPrices?.by_state?.[stCodeCit] : null;
  const insStCit = stCodeCit ? state.insurance?.cpi_insurance?.by_state?.[stCodeCit] : null;
  if (fuelDiv || foodStCit || insStCit) {
    lines.push("");
    lines.push("### Fuel, Grocery & Insurance Pressure (WA/QLD/NSW Fuel, AIP TGP, ABS CPI, ABARES & APRA)");
    const parts = [];
    if (fuelDiv?.station_data_available && fuelDiv.ulp_median_cpl != null) {
      parts.push(`**ULP Petrol:** ${fmtNum(fuelDiv.ulp_median_cpl, 1)} c/L median (cheapest ${fmtNum(fuelDiv.ulp_min_cpl, 1)} c/L; +${fmtNum(fuelDiv.ulp_margin_above_tgp_cpl, 1)} c/L over TGP)`);
    } else if (fuelDiv?.state_tgp_ulp_cpl != null) {
      parts.push(`**State ULP Wholesale TGP:** ${fmtNum(fuelDiv.state_tgp_ulp_cpl, 1)} c/L (no open state station feed)`);
    }
    if (foodStCit) parts.push(`**${stCodeCit} Food CPI (5y):** +${fmtNum(foodStCit.food_overall_5y_pct, 1)}% (+${fmtNum(foodStCit.food_vs_wage_gap_pp, 1)} pp above wages)`);
    if (insStCit) parts.push(`**${stCodeCit} Insurance CPI (5y):** +${fmtNum(insStCit.insurance_5y_pct, 1)}%`);
    if (parts.length) lines.push(`- ${parts.join(" | ")}`);
  }

  if (v) {
    lines.push("");
    lines.push("### Direct 2026 House Roll-Call Votes (OpenAustralia / APH ParlParse XML)");
    const bsMp = state.billsSpotlight?.by_division_key?.[div.key];
    if (bsMp) {
      const totRev = bsMp.spotlight_total || 48;
      const scoredTot = bsMp.pro_abundance_scored_total || 32;
      const proCnt = bsMp.pro_abundance_count ?? bsMp.aye_count;
      const proPct = bsMp.pro_abundance_pct ?? bsMp.aye_pct;
      if (bsMp.is_speaker) {
        lines.push(`- **Parliamentary Votes (${totRev} reviewed 2026 bills & motions):** Speaker of the House (presides in Chair under Section 40; does not vote in ordinary divisions)`);
      } else {
        lines.push(`- **Parliamentary Votes (${totRev} reviewed 2026 bills & motions):** ${proCnt}/${scoredTot} pro-abundance votes (${fmtNum(proPct, 1)}%) | Across all ${totRev} items: ${bsMp.aye_count} Aye, ${bsMp.no_count} No, ${bsMp.sat_out_count} Sat out*, ${bsMp.absent_count} Absent`);
      }
    }
    const sameDay = v.same_day_non_votes ?? 0;
    const speakerCnt = v.speaker_non_votes ?? (v.is_speaker ? Math.max(0, (state.directVotes?.total_divisions || 199) - (v.votes_recorded || 0)) : 0);
    const fullDay = v.full_day_absences ?? Math.max(0, (state.directVotes?.total_divisions || 199) - (v.votes_recorded || 0) - sameDay - speakerCnt);
    lines.push(`- **2026 Roll-Call Breakdown (${state.directVotes?.total_divisions || 199} divisions):** ${v.aye_total} Aye | ${v.no_total} No | ${sameDay} Sat out* | ${fullDay} Absent | ${speakerCnt} Speaker${v.is_speaker ? " (Speaker of the House: does not vote in ordinary divisions)" : ""}`);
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
  lines.push("_Sources & Licences: ABS Building Approvals BA_SA2, Census 2021 (Housing, Education G15/G16/G49, Commute G62, Disability G18), SEIFA 2021, CPI (Food, Insurance, Rent), WPI & ASGS 2025 (CC BY 4.0); ACARA 2025 School Profile & Location (CC BY 4.0); Productivity Commission RoGS 2026 Part B (CC BY 4.0); WA FuelWatch, QLD FPP, NSW FuelCheck, AIP Terminal Gate Prices, BITRE Yearbook 2025 & ABARES (CC BY 4.0 / Public Official Data); APRA Insurance Statistics; AER CDR Energy, AEMO NEMWeb, CDR Open Banking & ACCC Measuring Broadband Australia Report 33; Clean Energy Regulator SRES & NGER (CC BY 4.0); DSS Payment Demographics (CC BY 2.5 AU); WGEA Corporate Gender Pay Gaps (CC BY 3.0 AU); AIHW MyHospitals, Medicare & MORT (CC BY 4.0); DoHDA NHWDS (CC BY 4.0); DCCEEW EPBC Act & NPI (CC BY 4.0); ATO Taxation Statistics, Fuel Excise/FTC & Corporate Tax Transparency (CC BY 2.5 / 3.0 AU); OAIC FOI (CC BY 3.0 AU); Parliament of Australia (APH Handbook & Register of Interests); OpenAustralia XML (CC BY-NC-ND 3.0 AU / CC BY-SA 2.5 AU); AEC (CC BY 4.0); AusTender OCDS (CC BY 4.0); Direct State & Council DA Portals (with council scrapers ported from github.com/planningalerts-scrapers — OpenAustralia Foundation); Right To Know; OpenStreetMap (ODbL)._");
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
  linkDivisionMentionsInEl(document.getElementById("tab-physical"), { excludeKey: div.key });
  linkDivisionMentionsInEl(document.getElementById("tab-votes"), { excludeKey: div.key });
  linkDivisionMentionsInEl(document.getElementById("tab-money"), { excludeKey: div.key });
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
          <span class="tag tag-cat">${idx.availablePillars}/${ABUNDANCE_CATEGORIES.length} categories</span>
        </div>
        <div class="scorecard-hero">
          <div>
            <span class="scorecard-score" style="color:${pillarScoreColor(idx.score)}">${fmtNum(idx.score, 1)}</span>
            <span class="muted" style="font-size:12px"> / 100</span>
          </div>
          <span class="muted" style="font-size:10.5px;text-align:right">Composite of physical &amp; socio-economic indicators<br/>(measures local conditions, not MPs or parties)</span>
        </div>
        <div class="scorecard-bars">${barsHtml}</div>
      </div>
    `;
  }

  const hlf = state.housingLivingFloor?.by_division_key?.[div.key];
  const il = state.incomeLabour?.by_division_key?.[div.key];
  const stateAbbr = hlf?.state_abbr || div.state;
  const stateMacro = state.housingLivingFloor?.state_macro_housing?.[stateAbbr] || state.housingLivingFloor?.state_macro_housing?.AUS;
  const rbaRates = state.housingLivingFloor?.rba_rates || stateMacro?.rba_rates || {};

  // 0b) "Who Can Afford to Live Here?" 9-Rung Visual Ladder
  let ladderHtml = "";
  if (hlf && Array.isArray(hlf.affordability_ladder) && hlf.affordability_ladder.length) {
    const provLabel = RENT_SOURCE_LABELS[hlf.rent_2026_source] || hlf.rent_2026_source || "2026 Rent Benchmark";
    const bondSub = hlf.rent_2026_bond_count ? ` · ${fmtNum(hlf.rent_2026_bond_count)} bonds` : "";
    const saPriceSub = hlf.sa_median_house_price_2026_q3
      ? ` · SA Q3 2026 median house: <strong>${fmtAud(hlf.sa_median_house_price_2026_q3)}</strong> (${fmtNum(hlf.sa_sales_count_2026_q3)} sales)`
      : "";

    const rowsHtml = hlf.affordability_ladder
      .map((rung) => {
        const share = Number(rung.rent_share_pct || 0);
        const left = Number(rung.left_after_rent_aud || 0);
        const barW = Math.min(100, Math.max(2, share));
        let badgeCls = "ok";
        let badgeTxt = "Affordable";
        let barCol = "#0f766e";
        if (share > 100) {
          badgeCls = "over";
          badgeTxt = "Exceeds 100%";
          barCol = "#b91c1c";
        } else if (!rung.affordable_30pct && share > 30) {
          badgeCls = "stressed";
          badgeTxt = "Stressed";
          barCol = share >= 60 ? "#b91c1c" : "#d97706";
        }
        const leftTxt = left < 0 ? `−$${fmtNum(Math.abs(left), 0)}/wk` : `$${fmtNum(left, 0)} left/wk`;
        return `
          <div class="ladder-row">
            <div>
              <div class="ladder-label">${escapeHtml(rung.label)}</div>
              <div class="ladder-sub">$${fmtNum(rung.weekly_aud, 0)}/wk income</div>
              <div class="ladder-bar-wrap" title="Vertical line marks 30% housing stress threshold">
                <div class="ladder-bar-30mark"></div>
                <div class="ladder-bar" style="width:${barW.toFixed(1)}%;background:${barCol}"></div>
              </div>
            </div>
            <div class="ladder-nums">
              <div class="ladder-pct" style="color:${barCol}">${fmtNum(share, 1)}%</div>
              <div class="ladder-left ${left < 0 ? "neg" : ""}">${leftTxt}</div>
            </div>
            <span class="ladder-badge ${badgeCls}">${badgeTxt}</span>
          </div>
        `;
      })
      .join("");

    ladderHtml = `
      <div class="physical-section-card">
        <div class="physical-section-head">
          <span class="physical-section-title">Who Can Afford to Live Here? (9-Rung Ladder)</span>
          <span class="tag tag-cat">${fmtNum(hlf.rungs_affordable_30pct, 0)} / 9 affordable (≤30% of pay)</span>
        </div>
        <div class="muted" style="font-size:11px;margin-bottom:4px">
          Local 2026 median rent: <strong style="color:var(--text)">$${fmtNum(hlf.est_weekly_rent_2026, 0)}/wk</strong> ·
          <span class="tag">${escapeHtml(provLabel)}${escapeHtml(bondSub)}</span>${saPriceSub}
        </div>
        <div class="muted" style="font-size:10.5px;margin-bottom:6px;line-height:1.4">
          Affordable = rent at 30% or less of gross weekly pay (the standard ABS/AIHW housing-stress benchmark); over 30% = rental stress.
        </div>
        <div class="ladder-table">${rowsHtml}</div>
        <div class="vote-meta">
          <span>ABS/AIHW 30% housing-stress benchmark · Services Australia Sep 2026, Fair Work &amp; ABS Earnings</span>
          <a href="https://www.fairwork.gov.au/pay-and-wages/minimum-wages" target="_blank" rel="noopener">Fair Work / ABS ↗</a>
        </div>
      </div>
    `;
  }

  // 0c) Rent vs. Mortgage, Income & Negative Gearing card
  let incomeNegHtml = "";
  if (il || hlf) {
    const gapVal = hlf?.monthly_rent_minus_mortgage_aud;
    const gapStr =
      gapVal !== null && gapVal !== undefined
        ? `${gapVal >= 0 ? "+" : "−"}$${fmtNum(Math.abs(gapVal), 0)}/mo vs mortgage`
        : "No 2021 Census baseline";
    const avgNetRent = il?.avg_net_rent_aud;
    const avgNetRentStr =
      avgNetRent !== null && avgNetRent !== undefined
        ? `${avgNetRent < 0 ? "−" : "+"}$${fmtNum(Math.abs(avgNetRent), 0)} avg net rent`
        : "—";

    incomeNegHtml = `
      <div class="physical-section-card">
        <div class="physical-section-head">
          <span class="physical-section-title">Rent vs. Mortgage, Income &amp; Negative Gearing</span>
          <span class="tag tag-cat">ATO FY 2023–24 &amp; ABS G02</span>
        </div>
        <div class="physical-kpi-grid">
          <div class="physical-kpi">
            <div class="physical-kpi-val warn">${hlf?.rent_to_mortgage_pct != null ? `${fmtNum(hlf.rent_to_mortgage_pct, 1)}%` : "—"}</div>
            <div class="physical-kpi-lbl">Rent vs. Local Mortgage Ratio</div>
            <div class="physical-kpi-sub">${escapeHtml(gapStr)}</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val accent">${il?.median_taxable_income_aud != null ? fmtAudExact(il.median_taxable_income_aud) : "—"}</div>
            <div class="physical-kpi-lbl">Median Taxable Income (ATO)</div>
            <div class="physical-kpi-sub">Median wage: ${il?.median_weekly_wage_aud != null ? `$${fmtNum(il.median_weekly_wage_aud, 0)}/wk` : "—"} (${fmtNum(il?.taxpayers_count)} filers)</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val warn">${il?.net_rent_loss_share_pct != null ? `${fmtNum(il.net_rent_loss_share_pct, 1)}%` : "—"}</div>
            <div class="physical-kpi-lbl">Landlords Negatively Geared</div>
            <div class="physical-kpi-sub">${fmtNum(il?.net_rent_loss_count)} of ${fmtNum(il?.net_rent_taxpayers_count)} rental filers (${escapeHtml(avgNetRentStr)})</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val">${il?.rent_interest_deductions_aud != null ? fmtAud(il.rent_interest_deductions_aud) : "—"}</div>
            <div class="physical-kpi-lbl">Rental Interest Deductions</div>
            <div class="physical-kpi-sub">HELP/HECS debt: ${fmtNum(il?.help_debt_holders_count)} holders (avg ${il?.help_debt_avg_aud ? fmtAudExact(il.help_debt_avg_aud) : "—"})</div>
          </div>
        </div>
        <div class="vote-meta">
          <span>ATO Taxation Statistics Tables 25 &amp; 6B (2,558 postcodes) · ABS C21_G02_CED</span>
          <a href="https://data.gov.au/" target="_blank" rel="noopener">ATO Tax Stats ↗</a>
        </div>
      </div>
    `;
  }

  // 0d) State Macro Housing Inflation (2021-Q3 -> 2026-Q3) + ABS LCI
  let macroHtml = "";
  if (stateMacro && stateMacro.pct_change_5y) {
    const ch = stateMacro.pct_change_5y;
    const fmtCh = (v) => (v === null || v === undefined ? "—" : `${Number(v) >= 0 ? "+" : ""}${fmtNum(v, 1)}%`);
    const priceCls = Number(ch.dwelling_price_pct) > 25 ? "neg-val" : (Number(ch.dwelling_price_pct) <= 5 ? "pos-val" : "");
    macroHtml = `
      <div class="physical-section-card">
        <div class="physical-section-head">
          <span class="physical-section-title">${escapeHtml(stateMacro.state)} Macro Housing Inflation (2021–2026 Q3)</span>
          <span class="tag tag-cat">ABS &amp; RBA F5/F6</span>
        </div>
        <div class="macro-delta-grid">
          <div class="macro-delta-box">
            <div class="macro-delta-val ${priceCls}">${fmtCh(ch.dwelling_price_pct)}</div>
            <div class="macro-delta-lbl">Dwelling Prices (5y)</div>
          </div>
          <div class="macro-delta-box">
            <div class="macro-delta-val neg-val">${fmtCh(ch.rent_cpi_pct)}</div>
            <div class="macro-delta-lbl">CPI Rents (5y)</div>
          </div>
          <div class="macro-delta-box">
            <div class="macro-delta-val pos-val">${fmtCh(ch.wage_wpi_pct)}</div>
            <div class="macro-delta-lbl">Wage Index WPI (5y)</div>
          </div>
        </div>
        <div class="data-row">
          <span>Mean Dwelling / Capital Median House (${escapeHtml(stateMacro.latest_quarter || "2026-Q3")})</span>
          <strong>${fmtAud(stateMacro.mean_dwelling_price_aud)}${stateMacro.median_house_price_capital_aud ? ` · Cap ${fmtAud(stateMacro.median_house_price_capital_aud)}` : ""}${stateMacro.median_house_price_regional_aud ? ` · Reg ${fmtAud(stateMacro.median_house_price_regional_aud)}` : ""}</strong>
        </div>
        <div class="data-row">
          <span>Est. 80% LVR 30-yr Mortgage (RBA F6 ${fmtNum(rbaRates.f6_new_oo_var_pct, 2)}% / F5 ${fmtNum(rbaRates.f5_discounted_oo_var_pct, 2)}%)</span>
          <strong>${stateMacro.new_purchase_monthly_mortgage_80lvr_aud ? `${fmtAudExact(stateMacro.new_purchase_monthly_mortgage_80lvr_aud)}/mo` : "—"}</strong>
        </div>
        <div class="data-row">
          <span>National ABS Living Cost Indexes (5y LCI)</span>
          <span>Employee <strong>${fmtCh(ch.lci_employee_pct)}</strong> · Pensioner <strong>${fmtCh(ch.lci_pensioner_pct)}</strong> · Transfer <strong>${fmtCh(ch.lci_transfer_pct)}</strong></span>
        </div>
        <div class="vote-meta">
          <span>ABS RES_DWELL, CPI, WPI, LCI · RBA Tables F5 &amp; F6</span>
          <a href="https://www.rba.gov.au/statistics/tables/" target="_blank" rel="noopener">RBA F5/F6 ↗</a>
        </div>
      </div>
    `;
  }

  // 1) Population vs. Dwellings, New Housing Supply & Missing Middle (ABS BA_SA2 + ERP + G36)
  let baHtml = "";
  if ((ba && ba.dwellings_approved_12m != null) || hlf?.erp_2025) {
    const rateTxt =
      ba?.approvals_per_1000_dwellings != null
        ? `${fmtNum(ba.approvals_per_1000_dwellings, 1)} / 1k dw`
        : "—";
    const resRateTxt =
      hlf?.approvals_per_1k_residents != null
        ? `${fmtNum(hlf.approvals_per_1k_residents, 1)} / 1k res`
        : "—";
    const thCount = ba?.townhouses_approved_12m;
    const totApp = Number(ba?.dwellings_approved_12m || 0);
    const thPct = thCount != null && totApp > 0 ? `${fmtNum((Number(thCount) / totApp) * 100, 1)}%` : "—";
    const mobWait = state.mobilityWaits?.by_division_key?.[div.key]?.da_wait_times;
    const preLodgeTxt =
      mobWait?.pre_lodgement_median_days != null
        ? ` · NSW pre-lodgement median: ${fmtNum(mobWait.pre_lodgement_median_days, 0)}d`
        : "";

    baHtml = `
      <div class="physical-section-card">
        <div class="physical-section-head">
          <span class="physical-section-title">Population vs. Dwellings &amp; Missing Middle</span>
          <span class="tag tag-cat">ABS BA_SA2, ERP &amp; G36</span>
        </div>
        <div class="physical-kpi-grid">
          <div class="physical-kpi">
            <div class="physical-kpi-val accent">${hlf?.erp_2025 ? fmtNum(hlf.erp_2025, 0) : "—"}</div>
            <div class="physical-kpi-lbl">2025 Resident Population (ERP)</div>
            <div class="physical-kpi-sub">1y growth: ${hlf?.erp_growth_1y != null ? `+${fmtNum(hlf.erp_growth_1y, 0)} (${fmtNum(hlf.erp_growth_1y_pct, 1)}%)` : "—"}</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val warn">${hlf?.new_residents_per_approved_home != null ? fmtNum(hlf.new_residents_per_approved_home, 2) : "—"}</div>
            <div class="physical-kpi-lbl">New Residents / Approved Home</div>
            <div class="physical-kpi-sub">${fmtNum(ba?.dwellings_approved_12m, 0)} homes (12m) · ${resRateTxt} · ${rateTxt}</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val">${fmtNum(ba?.houses_approved_12m, 0)} / ${fmtNum(ba?.other_residential_approved_12m, 0)}</div>
            <div class="physical-kpi-lbl">Houses vs. Attached (12m)</div>
            <div class="physical-kpi-sub">Missing-middle townhouses: ${fmtNum(thCount, 0)} (${thPct}) · HD: ${fmtNum(ba?.higher_density_share_pct, 1)}%</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val">${hlf?.people_per_occupied_dwelling != null ? fmtNum(hlf.people_per_occupied_dwelling, 2) : "—"}</div>
            <div class="physical-kpi-lbl">People / Occupied Dwelling</div>
            <div class="physical-kpi-sub">Unoccupied dwellings: ${hlf?.unoccupied_dwelling_pct != null ? `${fmtNum(hlf.unoccupied_dwelling_pct, 1)}% (${fmtNum(hlf.unoccupied_dwellings)})` : "—"}</div>
          </div>
        </div>
        <div class="vote-meta">
          <span>ABS BA_SA2 (${escapeHtml(ba?.latest_month || "2026-09")}), ERP 2025 &amp; Census G36${escapeHtml(preLodgeTxt)}</span>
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
    const battAttachPct =
      Number(e.solar_installs_total) > 0 && e.battery_installs_total != null
        ? (Number(e.battery_installs_total) / Number(e.solar_installs_total)) * 100
        : null;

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
            <div class="physical-kpi-sub">${fmtNum(e.battery_installs_total)} installs${battAttachPct != null ? ` · ${fmtNum(battAttachPct, 1)}% solar attach` : ""}</div>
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
          <strong>${escapeHtml(div.division)}</strong> is a newly created 2025 redistribution boundary with no direct 2021 Census CED baseline. 2021 Census tenure shares are left blank until 2026 Census CED figures are published (2025 ERP, 2026 rents, ATO, and SALM figures above are live).
        </p>
      </div>
    `;
  } else if (h && Number(h.total_dwellings) > 0) {
    const stateH = h.state_housing_dwellings;
    const commH = h.community_housing_dwellings;
    const socialSplit =
      stateH != null || commH != null
        ? `State ${fmtNum(stateH, 0)} · Community ${fmtNum(commH, 0)}`
        : `${fmtNum(h.social_housing_dwellings)} dwellings`;

    housingHtml = `
      <div class="physical-section-card">
        <div class="physical-section-head">
          <span class="physical-section-title">Housing Reality (Tenure &amp; Social Stock)</span>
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
            <div class="physical-kpi-sub">${fmtNum(h.social_housing_dwellings)} total · ${socialSplit}</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val warn">${fmtNum(h.high_rent_pct, 1)}%</div>
            <div class="physical-kpi-lbl">High-Rent Households (2021)</div>
            <div class="physical-kpi-sub">${escapeHtml(h.high_rent_threshold || "$550+/week")} · ${fmtNum(h.high_rent_dwellings)} renters</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val warn">${fmtNum(h.high_mortgage_pct, 1)}%</div>
            <div class="physical-kpi-lbl">High-Mortgage Households (2021)</div>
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
    const hospSummaryParts = [];
    if (hObj.ed_4hr_pct_avg != null) hospSummaryParts.push(`Avg ED ≤4hr: ${fmtNum(hObj.ed_4hr_pct_avg, 1)}%`);
    if (hObj.ed_seen_on_time_pct_avg != null) hospSummaryParts.push(`Avg ED seen on time: ${fmtNum(hObj.ed_seen_on_time_pct_avg, 1)}%`);
    if (hObj.elective_median_wait_days_avg != null) hospSummaryParts.push(`Avg elective wait: ${fmtNum(hObj.elective_median_wait_days_avg, 0)}d`);

    hospitalsHtml = `
      <div class="physical-section-card">
        <div class="physical-section-head">
          <span class="physical-section-title">Local Public Hospitals (${fmtNum(hCount)})</span>
          <span class="tag tag-cat">AIHW MyHospitals · CC BY 4.0</span>
        </div>
        ${hospSummaryParts.length ? `<div class="muted" style="font-size:11px;margin-bottom:6px">${escapeHtml(hospSummaryParts.join(" · "))}</div>` : ""}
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
                  const surgOnTime =
                    hosp.elective_on_time_pct !== undefined && hosp.elective_on_time_pct !== null
                      ? `Elective on time: ${fmtNum(hosp.elective_on_time_pct, 0)}%`
                      : "";
                  const perfLine = [ed4hr, edOnTime, surgMetric, surgOnTime, peer].filter(Boolean).join(" · ");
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
            : `<p class="muted" style="margin:0;font-size:11.5px">No public hospital is located inside ${escapeHtml(div.division)} (residents use nearby metropolitan or regional hospitals).</p>`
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
    const npiDens = getNpiPer100SqKm(div.key);
    const areaSqkm = Number(div.area_sqkm || 0);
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
            <div class="physical-kpi-val">${npiDens != null ? `${fmtNum(npiDens, npiDens >= 10 ? 1 : 2)} / 100 km²` : fmtNum(npCount)}</div>
            <div class="physical-kpi-lbl">NPI Facility Density</div>
            <div class="physical-kpi-sub">${fmtNum(npCount)} facilities${areaSqkm > 0 ? ` across ${fmtNum(areaSqkm, areaSqkm < 100 ? 1 : 0)} km²` : ""}</div>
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

  // 5b) Jobs, Unemployment & Safety Net (DEWR/JSA SALM Jun 2026 + DSS Sep 2026)
  const dssDiv = state.equitySurvival?.dss_by_division?.by_division_key?.[div.key];
  let dssHtml = "";
  if (dssDiv || il) {
    const qtr = il?.dss_quarter || state.equitySurvival?.dss_by_division?.quarter || "2026-09";
    const salmQ = il?.salm_quarter || "Jun-26";
    const yoyPp = il?.unemployment_rate_yoy_pp;
    const yoyStr = yoyPp != null ? `${yoyPp >= 0 ? "+" : ""}${fmtNum(yoyPp, 2)} pp YoY` : "";
    const js1y = il?.dss_jobseeker_1y_change_pct;
    const js1yStr = js1y != null ? `${js1y >= 0 ? "+" : ""}${fmtNum(js1y, 1)}% 1y` : "";
    const yaSplit =
      il?.youth_allowance_jobseeker != null && il?.youth_allowance_student != null
        ? `Youth Allow: ${fmtNum(il.youth_allowance_jobseeker)} JobSeeker (${fmtNum(il.youth_allowance_jobseeker_share_pct, 0)}%) vs. ${fmtNum(il.youth_allowance_student)} Student`
        : `Youth Allowance: ${fmtNum(dssDiv?.youth_allowance)}`;

    dssHtml = `
      <div class="physical-section-card">
        <div class="physical-section-head">
          <span class="physical-section-title">Jobs, Unemployment &amp; Safety Net</span>
          <span class="tag tag-cat">SALM ${escapeHtml(salmQ)} &amp; DSS ${escapeHtml(qtr)}</span>
        </div>
        <div class="physical-kpi-grid">
          <div class="physical-kpi">
            <div class="physical-kpi-val warn">${il?.unemployment_rate_pct != null ? `${fmtNum(il.unemployment_rate_pct, 2)}%` : "—"}</div>
            <div class="physical-kpi-lbl">SALM Unemployment (${escapeHtml(salmQ)})</div>
            <div class="physical-kpi-sub">${fmtNum(il?.unemployed_persons)} unemployed${yoyStr ? ` · ${yoyStr}` : ""}</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val warn">${fmtNum(il?.dss_jobseeker_count ?? dssDiv?.jobseeker)}</div>
            <div class="physical-kpi-lbl">DSS JobSeeker (${escapeHtml(qtr)})</div>
            <div class="physical-kpi-sub">${il?.jobseeker_to_unemployed_ratio != null ? `${fmtNum(il.jobseeker_to_unemployed_ratio, 2)}× SALM` : ""}${js1yStr ? ` · ${js1yStr}` : ""}</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val">${il?.concession_cards_per_100_residents != null ? `${fmtNum(il.concession_cards_per_100_residents, 1)} / 100` : "—"}</div>
            <div class="physical-kpi-lbl">Concession-Card Reliance</div>
            <div class="physical-kpi-sub">${fmtNum(il?.concession_cards_total)} cards (PCC + HCC + CSHC)</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val">${fmtNum(dssDiv?.rent_assistance)}</div>
            <div class="physical-kpi-lbl">Commonwealth Rent Assistance</div>
            <div class="physical-kpi-sub">DSP ${fmtNum(dssDiv?.disability_support_pension)} · Age Pension ${fmtNum(dssDiv?.age_pension)}</div>
          </div>
        </div>
        <div class="data-row">
          <span>Youth Allowance Split &amp; Carer / Single Parent</span>
          <span>${escapeHtml(yaSplit)}${dssDiv ? ` · Carer ${fmtNum(dssDiv.carer_payment)} · Single Parent ${fmtNum(dssDiv.parenting_payment_single)}` : ""}</span>
        </div>
        <div class="vote-meta">
          <span>Jobs &amp; Skills Australia SALM (${escapeHtml(salmQ)}) &amp; DSS Payment Demographics (${escapeHtml(qtr)})</span>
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
    const carLocked = getCarLockedPct(div.key);
    const ieoMinusIer = getSeifaIeoMinusIer(div.key);
    const hasWait = wt && wt.median_days !== null && wt.median_days !== undefined;
    const preLodgeStr = wt?.pre_lodgement_median_days != null ? ` · Pre-lodge ${fmtNum(wt.pre_lodgement_median_days, 0)}d` : "";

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
            <div class="physical-kpi-sub">Public transport ${fmtNum(cm.public_transit_pct, 1)}% · Walk/Bike ${fmtNum(cm.active_transport_pct, 1)}%${cm.wfh_pct != null ? ` · WFH ${fmtNum(cm.wfh_pct, 1)}%` : ""}</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val warn">${carLocked != null ? `${fmtNum(carLocked, 1)}%` : "—"}</div>
            <div class="physical-kpi-lbl">Car-Locked Workers</div>
            <div class="physical-kpi-sub">(1 − WFH) × Car ${fmtNum(cm.car_pct, 1)}% · Disability need: ${dis.need_assistance_pct != null ? `${fmtNum(dis.need_assistance_pct, 1)}%` : "—"}</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val">${irsad !== null && irsad !== undefined ? fmtNum(irsad, 0) : "—"}</div>
            <div class="physical-kpi-lbl">ABS SEIFA IRSAD${ieoMinusIer != null ? ` · IEO−IER ${ieoMinusIer >= 0 ? "+" : ""}${fmtNum(ieoMinusIer, 0)}` : ""}</div>
            <div class="physical-kpi-sub">${sf.ieo_score != null && sf.ier_score != null ? `IEO ${fmtNum(sf.ieo_score, 0)} vs. IER ${fmtNum(sf.ier_score, 0)}` : `AU mean 1,000${irsd != null ? ` · IRSD ${fmtNum(irsd, 0)}` : ""}`}</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val ${hasWait ? "warn" : ""}">${hasWait ? `${fmtNum(wt.median_days, 0)} days` : "—"}</div>
            <div class="physical-kpi-lbl">DA Median Approval Wait</div>
            <div class="physical-kpi-sub">${hasWait ? `P90 ${fmtNum(wt.p90_days, 0)}d${preLodgeStr} (${fmtNum(wt.determined_count ?? wt.sample_count ?? wt.count)} DAs)` : "NSW & Brisbane determined DAs"}</div>
          </div>
        </div>
        <div class="vote-meta">
          <span>ABS C21_G62_CED, C21_G18_CED, SEIFA 2021${hasWait ? ` · ${escapeHtml(wt.source || "Direct DA Portal")}` : ""}</span>
          <a href="https://data.api.abs.gov.au/" target="_blank" rel="noopener">ABS Data API ↗</a>
        </div>
      </div>
    `;
  }

  // 6) Representative & Accountability Links (APH Handbook + Register of Interests + Direct MP Contact)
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
  const mpContactLinks = [];
  if (pd?.mp_email) {
    mpContactLinks.push(`<a href="mailto:${escapeHtml(pd.mp_email)}">${escapeHtml(pd.mp_email)}</a>`);
  }
  if (pd?.mp_contact_form) {
    mpContactLinks.push(`<a href="${escapeHtml(pd.mp_contact_form)}" target="_blank" rel="noopener">APH Contact Form ↗</a>`);
  }
  if (pd?.mp_website) {
    mpContactLinks.push(`<a href="${escapeHtml(pd.mp_website)}" target="_blank" rel="noopener">MP Website ↗</a>`);
  }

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
        ${
          mpContactLinks.length
            ? `
        <div class="data-row">
          <span>Contact Your MP</span>
          <span class="vote-links">${mpContactLinks.join(" ")}</span>
        </div>`
            : ""
        }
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
            ? `<div class="quiet-ref">External reference: <a href="${escapeHtml(rep.tvfy_url)}" target="_blank" rel="noopener">They Vote For You profile ↗</a> (external voting summaries; not used in the map index).</div>`
            : ""
        }
      `
          : `<p class="muted" style="margin:0">No sitting MP matched for this division.</p>`
      }
    </div>
  `;

  // 2C) Headline vs. Reality Cross-Check (Electorate + State/National Macro + Blind Spots)
  let hvrHtml = "";
  const hvrDiv = state.headlineVsReality?.by_division_key?.[div.key];
  const hvrSt = state.headlineVsReality?.state_macro?.[div.state];
  const hvrNat = state.headlineVsReality?.national_macro || {};
  const hvrBlind = state.headlineVsReality?.blind_spots || [];
  if (hvrDiv) {
    const stLu = hvrSt?.labour || {};
    const stBa = hvrSt?.building_activity || {};
    const natBa = hvrNat.building_activity || {};
    const natGdp = hvrNat.gdp_per_capita || {};
    const waBk = hvrDiv.working_age_support_breakdown || {};
    const bondGapText =
      hvrDiv.bond_vs_cpi_rent_gap_pp != null
        ? `<strong>+${fmtNum(hvrDiv.observed_bond_rent_growth_pct, 1)}%</strong> new bonds vs. <strong>+${fmtNum(hvrDiv.state_cpi_rent_5y_pct, 1)}%</strong> CPI Rent (<span class="warn">+${fmtNum(hvrDiv.bond_vs_cpi_rent_gap_pp, 1)} pp</span>)`
        : `CPI Rent <strong>+${fmtNum(hvrDiv.state_cpi_rent_5y_pct, 1)}%</strong> <span class="muted">(no open state bond register)</span>`;

    hvrHtml = `
      <div class="physical-section-card hvr-card" id="card-headline-vs-reality">
        <div class="physical-section-head">
          <span class="physical-section-title">Headline vs. Reality Cross-Check</span>
          <span class="tag tag-cat">ABS · DSS · ATO · Bonds</span>
        </div>
        <div class="hvr-rows">
          <div class="hvr-row">
            <div class="hvr-label">Jobs &amp; Labour Slack</div>
            <div class="hvr-vals">
              <span>Headline SALM: <strong>${fmtNum(hvrDiv.headline_unemployment_rate_pct, 2)}%</strong> (${fmtNum(hvrDiv.headline_unemployed_persons)})</span>
              <span>Unemp. Payments (JS + YA-Other): <strong class="warn">${fmtNum(hvrDiv.unemployment_payment_rate_pct, 2)}%</strong> (${fmtNum(hvrDiv.unemployment_payment_count)} · ${fmtNum(hvrDiv.unemployment_payment_to_headline_ratio, 2)}×)</span>
              <span>Broad Working-Age Support: <strong>${fmtNum(hvrDiv.working_age_support_pct_residents, 1)}%</strong> of residents (${fmtNum(hvrDiv.working_age_support_count)}: JS ${fmtNum(waBk.jobseeker)}, YA-O ${fmtNum(waBk.youth_allowance_other)}, DSP ${fmtNum(waBk.disability_support_pension)}, PPS ${fmtNum(waBk.parenting_payment_single)}, Carer ${fmtNum(waBk.carer_payment)})</span>
              ${stLu.underutilisation_rate_pct != null ? `<span class="muted">${escapeHtml(div.state)} ABS Underutilisation (${escapeHtml(stLu.period || "")}, ${escapeHtml(stLu.series_type || "")}): <strong>${fmtNum(stLu.underutilisation_rate_pct, 2)}%</strong> (${fmtNum(stLu.unemployment_rate_pct, 2)}% unemp + ${fmtNum(stLu.underemployment_rate_pct, 2)}% underemp)</span>` : ""}
            </div>
          </div>
          <div class="hvr-row">
            <div class="hvr-label">Rents &amp; Local Pay</div>
            <div class="hvr-vals">
              <span>${bondGapText}</span>
              <span>Local 2026 rent ÷ local ATO median wage: <strong class="warn">${fmtNum(hvrDiv.local_rent_to_local_wage_pct, 1)}%</strong> ($${fmtNum(hvrDiv.est_weekly_rent_2026)}/wk vs. $${fmtNum(hvrDiv.median_weekly_wage_aud, 0)}/wk)</span>
              <span>"Average" income skew: <strong>${fmtNum(hvrDiv.mean_to_median_income_ratio, 2)}×</strong> (mean ${fmtAud(hvrDiv.mean_taxable_income_aud)} vs. median ${fmtAud(hvrDiv.median_taxable_income_aud)})</span>
            </div>
          </div>
          <div class="hvr-row">
            <div class="hvr-label">Cost Squeeze &amp; Builds</div>
            <div class="hvr-vals">
              <span>${escapeHtml(div.state)} 5-yr Employee LCI (incl. mortgage): <strong class="warn">+${fmtNum(hvrDiv.employee_lci_5y_pct, 1)}%</strong> vs. WPI <strong>+${fmtNum(hvrDiv.state_wpi_5y_pct, 1)}%</strong> (${hvrDiv.lci_minus_wpi_pp >= 0 ? "+" : ""}${fmtNum(hvrDiv.lci_minus_wpi_pp, 1)} pp gap)</span>
              ${stBa.dwellings_completed_4q != null ? `<span>${escapeHtml(div.state)} ABS Completions (${escapeHtml(stBa.rolling_4q_window || "4q")}): <strong>${fmtNum(stBa.dwellings_completed_4q)}</strong> completed vs. <strong>${fmtNum(stBa.dwellings_approved_12m)}</strong> approved (${fmtNum(stBa.dwellings_under_construction)} under construction)</span>` : ""}
              ${natBa.dwellings_completed_4q != null ? `<span class="muted">Australia: <strong>${fmtNum(natBa.dwellings_completed_4q)}</strong> completed/yr (${fmtNum(natBa.accord_delivery_pct, 1)}% of 240k Accord pace) · 5-yr GDP +${fmtNum(natGdp.five_year_gdp_pct, 1)}% vs. GDP/capita <strong>+${fmtNum(natGdp.five_year_gdp_per_capita_pct, 2)}%</strong></span>` : ""}
            </div>
          </div>
        </div>
        ${
          hvrBlind.length
            ? `<details class="weights-box method-box" style="margin-top:8px;margin-bottom:0">
                 <summary>2 Public Data Blind Spots (unreported nationally)</summary>
                 <div class="md-body">
                   <ul>
                     ${hvrBlind.map((b) => `<li><strong>${escapeHtml(b.title)}:</strong> ${escapeHtml(b.what_is_missing)}</li>`).join("")}
                   </ul>
                 </div>
               </details>`
            : ""
        }
      </div>
    `;
  }

  // 3B) Medicare Out-of-Pocket Gaps, Avoidable Mortality & Age Correlation (AIHW SA3 + ABS Census)
  let medicareHealthHtml = "";
  const mhDiv = state.medicareHealth?.by_division_key?.[div.key];
  const mhCorr = state.medicareHealth?.correlations || {};
  if (mhDiv) {
    const ratioBadge =
      mhDiv.mortality_rate_ratio_vs_aus != null
        ? `${fmtNum(mhDiv.mortality_rate_ratio_vs_aus, 2)}× Aust. avg`
        : "—";
    medicareHealthHtml = `
      <div class="physical-section-card" id="card-medicare-health">
        <div class="physical-section-head">
          <span class="physical-section-title">GP Workforce, Medicare Gaps &amp; Health Outcomes</span>
          <span class="tag tag-cat">AIHW 2024–25, NHWDS 2025 &amp; MORT · CC BY 4.0</span>
        </div>
        <div class="physical-kpi-grid">
          <div class="physical-kpi">
            <div class="physical-kpi-val ${mhDiv.gp_fte_per_100k < 85 ? "warn" : "accent"}">${fmtNum(mhDiv.gp_fte_per_100k, 1)}</div>
            <div class="physical-kpi-lbl">Clinical GPs / 100k (NHWDS)</div>
            <div class="physical-kpi-sub">${fmtNum(mhDiv.gp_headcount)} specialist GPs (${fmtNum(mhDiv.gp_fte_clinical, 0)} FTE) · 1 per ${fmtNum(mhDiv.residents_per_gp_fte)}</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val ${mhDiv.gp_visits_per_gp_fte_per_week > 140 ? "warn" : ""}">${fmtNum(mhDiv.gp_visits_per_gp_fte_per_week, 1)} / wk</div>
            <div class="physical-kpi-lbl">Resident Visits / Local GP FTE</div>
            <div class="physical-kpi-sub">${fmtNum(mhDiv.avg_clinical_hours_per_gp, 1)} clinical hrs/GP/wk · ${fmtNum(mhDiv.gp_services_per_person, 2)} visits/resident/yr</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val warn">$${fmtNum(mhDiv.gp_avg_oop_aud, 2)}</div>
            <div class="physical-kpi-lbl">Avg GP Gap Fee / Visit</div>
            <div class="physical-kpi-sub">$${fmtNum(mhDiv.gp_annual_oop_per_patient_aud, 0)}/patient/yr · Medicare covers ${fmtNum(mhDiv.gp_medicare_coverage_pct, 1)}%</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val warn">$${fmtNum(mhDiv.specialist_avg_oop_aud, 2)}</div>
            <div class="physical-kpi-lbl">Avg Specialist Gap / Visit</div>
            <div class="physical-kpi-sub">$${fmtNum(mhDiv.specialist_annual_oop_per_patient_aud, 0)}/patient/yr · Medicare covers ${fmtNum(mhDiv.specialist_medicare_coverage_pct, 1)}%</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val ${mhDiv.pad_asr_per_100k > 110 ? "warn" : "accent"}">${fmtNum(mhDiv.pad_asr_per_100k, 1)}</div>
            <div class="physical-kpi-lbl">Avoidable Deaths / 100k (Age-Adj)</div>
            <div class="physical-kpi-sub">${fmtNum(mhDiv.pad_pct_of_premature, 1)}% of &lt;75 deaths · All-cause ${ratioBadge}</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val">${fmtNum(mhDiv.avg_age_est_years, 1)} yrs</div>
            <div class="physical-kpi-lbl">Avg Resident Age (Median ${fmtNum(mhDiv.median_age_years, 0)})</div>
            <div class="physical-kpi-sub">${fmtNum(mhDiv.pct_aged_65_plus, 1)}% aged 65+ · Median death ${fmtNum(mhDiv.median_age_at_death_years, 1)} yrs</div>
          </div>
        </div>
        <div class="data-row" style="margin-top:6px">
          <span>Chronic &amp; Mental Health Access</span>
          <span><strong>${fmtNum(mhDiv.gp_chronic_mgmt_per_100, 1)}</strong> chronic plans · <strong>${fmtNum(mhDiv.gp_mental_health_per_100, 1)}</strong> GP mental health · <strong>${fmtNum(mhDiv.allied_mental_health_per_100, 1)}</strong> allied MH /100</span>
        </div>
        <div class="data-row">
          <span>Crude vs. Age-Standardised Mortality</span>
          <span>Crude <strong>${fmtNum(mhDiv.crude_mortality_per_100k, 0)}</strong>/100k → Age-adjusted <strong>${fmtNum(mhDiv.all_cause_asr_per_100k, 0)}</strong>/100k · PYLL &lt;75: <strong>${fmtNum(mhDiv.pyll_rate_per_1k, 1)}</strong>/1k</span>
        </div>
        <div class="muted" style="font-size:10.5px;margin-top:6px;line-height:1.45">
          <strong>150-division patterns:</strong> Average age correlates with crude deaths (<code>r = +${fmtNum(mhCorr.avg_age_vs_crude_mortality?.r, 2)}</code>) but not with age-standardised avoidable deaths (<code>r = +${fmtNum(mhCorr.avg_age_vs_pad_asr?.r, 2)}</code>), which track SEIFA disadvantage (<code>r = ${fmtNum(mhCorr.seifa_irsad_vs_pad_asr?.r, 2)}</code>). Clinical GPs/100k track higher SEIFA (<code>r = +${fmtNum(mhCorr.gp_fte_per_100k_vs_seifa_irsad?.r, 2)}</code>) and higher gaps (<code>r = +${fmtNum(mhCorr.gp_fte_per_100k_vs_gp_oop_gap?.r, 2)}</code>); GP workload tracks lower gaps (<code>r = ${fmtNum(mhCorr.gp_workload_vs_gp_oop_gap?.r, 2)}</code>).
        </div>
      </div>
    `;
  }

  // 3C) Education & Schools (ACARA 2025 + ABS Census Education + PC RoGS 2026)
  let educationHtml = "";
  const edDiv = state.education?.by_division_key?.[div.key];
  if (edDiv) {
    const stAbbr = edDiv.state || Object.entries(STATE_FULL_NAMES).find(([, full]) => full === (div.state || "").toLowerCase())?.[0] || "AUS";
    const rogs = state.education?.state_benchmarks?.[stAbbr] || state.education?.state_benchmarks?.AUS || null;
    const totSch = Number(edDiv.school_count || 0);
    const totEnr = Number(edDiv.total_enrolments_fte || 0);
    const govtShare = Number(edDiv.govt_enrolment_share_pct ?? 0);
    const nonGovtShare = Number(edDiv.non_govt_enrolment_share_pct ?? Math.max(0, 100 - govtShare));
    const cathCnt = Number(edDiv.catholic_school_count || 0);
    const indCnt = Number(edDiv.independent_school_count || 0);
    const cathIndTotal = Math.max(1, cathCnt + indCnt);
    const cathShareEst = nonGovtShare * (cathCnt / cathIndTotal);
    const indShareEst = Math.max(0, nonGovtShare - cathShareEst);
    const gapVal = edDiv.icsea_sector_gap;
    const gapStr = gapVal != null ? `${gapVal >= 0 ? "+" : ""}${fmtNum(gapVal, 1)} pts` : "—";
    const minSch = edDiv.icsea_min_school;
    const maxSch = edDiv.icsea_max_school;

    educationHtml = `
      <div class="physical-section-card" id="card-education-schools">
        <div class="physical-section-head">
          <span class="physical-section-title">Education &amp; Schools</span>
          <span class="tag tag-cat">ACARA 2025 · ABS · RoGS 2026</span>
        </div>
        <div class="edu-sector-bar" role="img" aria-label="School enrolment split: ${fmtNum(govtShare, 1)}% public, ${fmtNum(nonGovtShare, 1)}% non-government">
          <div class="edu-seg-govt" style="width:${Math.max(0, Math.min(100, govtShare)).toFixed(1)}%"></div>
          <div class="edu-seg-cath" style="width:${Math.max(0, Math.min(100, cathShareEst)).toFixed(1)}%"></div>
          <div class="edu-seg-ind" style="width:${Math.max(0, Math.min(100, indShareEst)).toFixed(1)}%"></div>
        </div>
        <div class="edu-sector-legend">
          <span><span class="edu-dot" style="background:#0f5c52"></span>Public: <strong>${fmtNum(edDiv.govt_school_count)}</strong> schools (${fmtNum(govtShare, 1)}% FTE)</span>
          <span><span class="edu-dot" style="background:#0284c7"></span>Catholic: <strong>${fmtNum(cathCnt)}</strong></span>
          <span><span class="edu-dot" style="background:#d97706"></span>Independent: <strong>${fmtNum(indCnt)}</strong> (${fmtNum(nonGovtShare, 1)}% non-govt · ${fmtNum(totEnr, 0)} FTE total)</span>
        </div>
        <div class="physical-kpi-grid">
          <div class="physical-kpi">
            <div class="physical-kpi-val accent">${edDiv.weighted_mean_icsea != null ? fmtNum(edDiv.weighted_mean_icsea, 1) : "—"}</div>
            <div class="physical-kpi-lbl">Weighted Mean ICSEA (${fmtNum(totSch)} schools)</div>
            <div class="physical-kpi-sub">Public ${edDiv.govt_mean_icsea != null ? fmtNum(edDiv.govt_mean_icsea, 1) : "—"} vs. Non-Govt ${edDiv.non_govt_mean_icsea != null ? fmtNum(edDiv.non_govt_mean_icsea, 1) : "—"}</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val ${gapVal != null && gapVal >= 60 ? "warn" : ""}">${gapStr}</div>
            <div class="physical-kpi-lbl">Public vs. Private ICSEA Gap</div>
            <div class="physical-kpi-sub">${minSch && maxSch ? `${fmtNum(minSch.icsea, 0)} – ${fmtNum(maxSch.icsea, 0)} school range` : "Non-Govt minus Public"}</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val ${edDiv.bottom_sea_quarter_pct != null && edDiv.bottom_sea_quarter_pct > 30 ? "warn" : ""}">${edDiv.bottom_sea_quarter_pct != null ? `${fmtNum(edDiv.bottom_sea_quarter_pct, 1)}%` : "—"}</div>
            <div class="physical-kpi-lbl">Bottom SEA Quarter Students</div>
            <div class="physical-kpi-sub">Public ${edDiv.govt_bottom_sea_quarter_pct != null ? `${fmtNum(edDiv.govt_bottom_sea_quarter_pct, 1)}%` : "—"} vs. Non-Govt ${edDiv.non_govt_bottom_sea_quarter_pct != null ? `${fmtNum(edDiv.non_govt_bottom_sea_quarter_pct, 1)}%` : "—"}</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val">${edDiv.student_teacher_ratio_all != null ? `${fmtNum(edDiv.student_teacher_ratio_all, 2)} : 1` : "—"}</div>
            <div class="physical-kpi-lbl">Students per Teacher (FTE)</div>
            <div class="physical-kpi-sub">Public ${edDiv.student_teacher_ratio_govt != null ? fmtNum(edDiv.student_teacher_ratio_govt, 2) : "—"} vs. Non-Govt ${edDiv.student_teacher_ratio_non_govt != null ? fmtNum(edDiv.student_teacher_ratio_non_govt, 2) : "—"}</div>
          </div>
        </div>
        ${
          minSch && maxSch
            ? `<div class="data-row">
                 <span>Lowest / Highest ICSEA School</span>
                 <span><strong>${escapeHtml(minSch.name)}</strong> (${escapeHtml(minSch.sector)}, ${fmtNum(minSch.icsea, 0)}) · <strong>${escapeHtml(maxSch.name)}</strong> (${escapeHtml(maxSch.sector)}, ${fmtNum(maxSch.icsea, 0)})</span>
               </div>`
            : ""
        }
        <div class="data-row">
          <span>Adult Attainment (Census 2021) &amp; Student Profile</span>
          <span>${
            edDiv.census_2021_available !== false && edDiv.year12_completion_pct != null
              ? `Year 12 <strong>${fmtNum(edDiv.year12_completion_pct, 1)}%</strong> · Bach+ <strong>${fmtNum(edDiv.bachelor_plus_pct, 1)}%</strong> · TAFE/Dip <strong>${fmtNum(edDiv.tafe_cert_diploma_pct, 1)}%</strong> · `
              : `<span class="muted">2021 Census left blank (new 2025 seat)</span> · `
          }Indigenous <strong>${fmtNum(edDiv.indigenous_student_pct, 1)}%</strong> · LBOTE <strong>${fmtNum(edDiv.lbote_student_pct, 1)}%</strong></span>
        </div>
        ${
          rogs
            ? `<div class="data-row">
                 <span>${escapeHtml(rogs.jurisdiction)} RoGS 2026 Public Funding / Student</span>
                 <span>Public <strong>${fmtAudExact(rogs.govt_per_student_aud)}</strong> (Fed ${fmtAudExact(rogs.govt_per_student_federal_aud)} + State ${fmtAudExact(rogs.govt_per_student_state_aud)}) · Non-Govt <strong>${fmtAudExact(rogs.non_govt_per_student_aud)}</strong> (Fed ${fmtAudExact(rogs.non_govt_per_student_federal_aud)} + State ${fmtAudExact(rogs.non_govt_per_student_state_aud)})</span>
               </div>
               <div class="data-row">
                 <span>${escapeHtml(rogs.jurisdiction)} Year 7/8→12 Retention &amp; Childcare</span>
                 <span>Retention <strong>${fmtNum(rogs.year12_retention_pct, 1)}%</strong> (Indigenous ${fmtNum(rogs.year12_retention_indigenous_pct, 1)}%) · 50-hr childcare median <strong>$${fmtNum(rogs.childcare_50hr_weekly_cost_aud, 0)}/wk</strong></span>
               </div>`
            : ""
        }
        <div class="vote-meta">
          <span>ACARA 2025 School Profile, ABS Census G15/G16/G49 &amp; PC RoGS 2026</span>
          <a href="https://www.acara.edu.au/contact-us/acara-data-access" target="_blank" rel="noopener">ACARA Data ↗</a>
        </div>
      </div>
    `;
  }

  // 3D) Fuel, Food & Insurance Pressure + Free Bill-Saving Tools CTA
  let costPressureHtml = "";
  const fDiv = state.fuelExcise?.by_division_key?.[div.key];
  const stAbbrCost =
    fDiv?.state_abbr ||
    Object.entries(STATE_FULL_NAMES).find(([, full]) => full === (div.state || "").toLowerCase())?.[0] ||
    "AUS";
  const foodSt = state.foodPrices?.by_state?.[stAbbrCost] || state.foodPrices?.by_state?.AUS;
  const insSt = state.insurance?.cpi_insurance?.by_state?.[stAbbrCost] || state.insurance?.cpi_insurance?.by_state?.AUS;
  const homeSt = state.insurance?.general_insurance?.by_class?.home_and_contents?.by_state?.[stAbbrCost];
  if (fDiv || foodSt || insSt) {
    const hasFuelStations = Boolean(fDiv?.station_data_available && fDiv.ulp_median_cpl != null);
    const cheapestSt = hasFuelStations && Array.isArray(fDiv.cheapest_stations) && fDiv.cheapest_stations[0] ? fDiv.cheapest_stations[0] : null;
    costPressureHtml = `
      <div class="physical-section-card" id="card-fuel-food-insurance">
        <div class="physical-section-head">
          <span class="physical-section-title">Fuel, Food &amp; Insurance Pressure</span>
          <span class="tag tag-cat">Fuel · ABS CPI · APRA</span>
        </div>
        <div class="physical-kpi-grid">
          <div class="physical-kpi">
            <div class="physical-kpi-val ${hasFuelStations && fDiv.ulp_margin_above_tgp_cpl > 18 ? "warn" : ""}">${hasFuelStations ? `${fmtNum(fDiv.ulp_median_cpl, 1)} c/L` : (fDiv?.state_tgp_ulp_cpl ? `${fmtNum(fDiv.state_tgp_ulp_cpl, 1)} c/L` : "—")}</div>
            <div class="physical-kpi-lbl">${hasFuelStations ? `Local ULP Median (${fDiv.station_count} servos)` : `${escapeHtml(stAbbrCost)} Wholesale TGP (ULP)`}</div>
            <div class="physical-kpi-sub">${
              hasFuelStations
                ? `+${fmtNum(fDiv.ulp_margin_above_tgp_cpl, 1)}c over TGP${cheapestSt ? ` · Low ${fmtNum(cheapestSt.price_cpl, 1)}c (${escapeHtml(cheapestSt.name)})` : ""}`
                : "No open state station feed yet"
            }</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val warn">${foodSt ? `+${fmtNum(foodSt.food_overall_5y_pct, 1)}%` : "—"}</div>
            <div class="physical-kpi-lbl">${escapeHtml(stAbbrCost)} Food CPI (5y)</div>
            <div class="physical-kpi-sub">${foodSt ? `+${fmtNum(foodSt.food_vs_wage_gap_pp, 1)} pp above wages (WPI +${fmtNum(foodSt.wpi_5y_pct, 1)}%)` : "ABS Food CPI"}</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val warn">${insSt ? `+${fmtNum(insSt.insurance_5y_pct, 1)}%` : "—"}</div>
            <div class="physical-kpi-lbl">${escapeHtml(stAbbrCost)} Insurance CPI (5y)</div>
            <div class="physical-kpi-sub">${insSt ? `+${fmtNum(insSt.insurance_vs_wage_gap_pp, 1)} pp above wages` : "ABS Insurance CPI"}</div>
          </div>
          <div class="physical-kpi">
            <div class="physical-kpi-val accent">${homeSt ? `${fmtNum(homeSt.claims_payout_ratio_pct, 1)}%` : "67.2%"}</div>
            <div class="physical-kpi-lbl">${escapeHtml(stAbbrCost)} Home Claims Payout</div>
            <div class="physical-kpi-sub">APRA 4q to Sep 2026 (AUS avg 67.2%)</div>
          </div>
        </div>
        <a class="drawer-save-cta" href="/save?div=${encodeURIComponent(div.key)}">
          <span>Open Free Bill-Saving Tools for ${escapeHtml(div.division)}</span>
          <span>&rarr;</span>
        </a>
      </div>
    `;
  }

  // 0B) Inside <Division> (Local Sub-Division Spread Card — populated synchronously if cached, else updated async)
  const localSpreadHtml = buildLocalSpreadCardHtml(div);

  el.innerHTML =
    scorecardHtml +
    localSpreadHtml +
    costPressureHtml +
    ladderHtml +
    incomeNegHtml +
    hvrHtml +
    baHtml +
    macroHtml +
    energyHtml +
    housingHtml +
    dssHtml +
    mobHtml +
    educationHtml +
    medicareHealthHtml +
    hospitalsHtml +
    envHtml +
    repHtml;
}

function buildLocalSpreadCardHtml(div) {
  if (!div) return "";
  const sub = state.subdivisionCache[div.key];
  if (!sub) {
    ensureSubdivisionLoaded(div.key);
    return `
      <div class="physical-section-card" id="card-local-spread">
        <div class="physical-section-head">
          <span class="physical-section-title">Inside ${escapeHtml(div.division)} (Local Spread)</span>
          <span class="tag tag-cat">SA2 · Postcode · SA3 · Schools</span>
        </div>
        <p class="muted" style="margin:0;font-size:11px">Loading suburb and school breakdown...</p>
      </div>
    `;
  }

  const spreads = sub.spreads || {};
  const layer = getActiveLayer();
  const spec = getSubdivisionMetricSpec(layer.id, sub);

  // Active layer internal range bar (when sub-divisional data exists for active layer)
  let activeSpreadHtml = "";
  if (spec) {
    const pts = extractSubdivisionPoints(sub, spec);
    if (pts.length >= 2) {
      let minPt = pts[0], maxPt = pts[0];
      for (const p of pts) {
        if (p.val < minPt.val) minPt = p;
        if (p.val > maxPt.val) maxPt = p;
      }
      const divVal = layer.getValue(div.key);
      const isProxy = PROXY_HEATMAP_LAYERS.has(layer.id);
      const span = maxPt.val - minPt.val;
      const markerPct =
        !isProxy && divVal != null && Number.isFinite(divVal) && span > 0
          ? Math.max(2, Math.min(98, ((divVal - minPt.val) / span) * 100))
          : 50;
      const barGrad =
        layer.scale === "pressure"
          ? "linear-gradient(90deg, #e6f2f0 0%, #d97706 55%, #b91c1c 100%)"
          : "linear-gradient(90deg, #e8dfc9 0%, #5ba395 50%, #0f5c52 100%)";

      activeSpreadHtml = `
        <div class="spread-active-box">
          <div class="spread-active-head">
            <span>Active layer: ${escapeHtml(layer.shortName)}</span>
            <span class="tag">${escapeHtml(grainBadgeLabel(spec.grain))} · ${pts.length} local units</span>
          </div>
          <div class="spread-range-bar">
            <div class="spread-range-fill" style="background:${barGrad}"></div>
            <div class="spread-range-marker" style="left:${markerPct.toFixed(1)}%" title="Electorate overall"></div>
          </div>
          <div class="spread-endpoints">
            <div class="spread-end-min">
              <strong>${escapeHtml(formatSubUnitVal(minPt.val, layer, spec))}</strong>
              <div class="muted">${escapeHtml(minPt.name)}</div>
            </div>
            <div class="spread-end-mid">
              ${!isProxy && divVal != null ? `<strong>${escapeHtml(layer.formatValue(divVal))}</strong><div>Overall</div>` : `<div>Range</div>`}
            </div>
            <div class="spread-end-max">
              <strong>${escapeHtml(formatSubUnitVal(maxPt.val, layer, spec))}</strong>
              <div class="muted">${escapeHtml(maxPt.name)}</div>
            </div>
          </div>
        </div>
      `;
    }
  }

  // Compute optional postcode 2026 rent spread directly from sub.poa if present
  let rentSpread = null;
  const rentPts = (sub.poa || []).filter((p) => p?.m?.median_weekly_rent_2026 != null && Number.isFinite(Number(p.m.median_weekly_rent_2026)));
  if (rentPts.length >= 2) {
    let rMin = rentPts[0], rMax = rentPts[0];
    for (const p of rentPts) {
      if (p.m.median_weekly_rent_2026 < rMin.m.median_weekly_rent_2026) rMin = p;
      if (p.m.median_weekly_rent_2026 > rMax.m.median_weekly_rent_2026) rMax = p;
    }
    rentSpread = {
      count: rentPts.length,
      min: { name: rMin.name, val: rMin.m.median_weekly_rent_2026 },
      max: { name: rMax.name, val: rMax.m.median_weekly_rent_2026 },
    };
  }

  const summaryRows = [];
  if (spreads.unemployment_rate_pct) {
    const s = spreads.unemployment_rate_pct;
    summaryRows.push({
      label: "Unemployment",
      sub: `SA2 · ${s.count}`,
      low: `${fmtNum(s.min.val, 1)}% (${s.min.name})`,
      high: `${fmtNum(s.max.val, 1)}% (${s.max.name})`,
    });
  }
  if (spreads.median_taxable_income_aud) {
    const s = spreads.median_taxable_income_aud;
    summaryRows.push({
      label: "Median Income",
      sub: `Postcode · ${s.count}`,
      low: `${fmtAudExact(s.min.val)} (${s.min.name})`,
      high: `${fmtAudExact(s.max.val)} (${s.max.name})`,
    });
  }
  if (spreads.weighted_mean_icsea) {
    const s = spreads.weighted_mean_icsea;
    summaryRows.push({
      label: "School ICSEA",
      sub: `Schools · ${s.count}`,
      low: `${fmtNum(s.min.val, 0)} (${s.min.name})`,
      high: `${fmtNum(s.max.val, 0)} (${s.max.name})`,
    });
  }
  if (spreads.approvals_per_1k_residents) {
    const s = spreads.approvals_per_1k_residents;
    summaryRows.push({
      label: "New Homes / 1k",
      sub: `SA2 · ${s.count}`,
      low: `${fmtNum(s.min.val, 1)} (${s.min.name})`,
      high: `${fmtNum(s.max.val, 1)} (${s.max.name})`,
    });
  }
  if (spreads.gp_avg_oop_aud) {
    const s = spreads.gp_avg_oop_aud;
    summaryRows.push({
      label: "GP Gap Fee",
      sub: `SA3 · ${s.count}`,
      low: `$${fmtNum(s.min.val, 2)} (${s.min.name})`,
      high: `$${fmtNum(s.max.val, 2)} (${s.max.name})`,
    });
  }
  if (rentSpread) {
    summaryRows.push({
      label: "2026 Bond Rent",
      sub: `Postcode · ${rentSpread.count}`,
      low: `$${fmtNum(rentSpread.min.val, 0)}/wk (${rentSpread.min.name})`,
      high: `$${fmtNum(rentSpread.max.val, 0)}/wk (${rentSpread.max.name})`,
    });
  }
  if (spreads.ulp_median_cpl) {
    const s = spreads.ulp_median_cpl;
    summaryRows.push({
      label: "Local Petrol (ULP)",
      sub: `Servos · ${s.count}`,
      low: `${fmtNum(s.min.val, 1)}c (${s.min.name})`,
      high: `${fmtNum(s.max.val, 1)}c (${s.max.name})`,
    });
  }

  return `
    <div class="physical-section-card" id="card-local-spread">
      <div class="physical-section-head">
        <span class="physical-section-title">Inside ${escapeHtml(div.division)} (Local Spread)</span>
        <span class="tag tag-cat">${(sub.sa2 || []).length} SA2 · ${(sub.poa || []).length} POA · ${(sub.schools || []).length} schools</span>
      </div>
      ${activeSpreadHtml}
      ${
        summaryRows.length
          ? `<div class="spread-table">
               ${summaryRows
                 .map(
                   (r) => `
                 <div class="spread-row">
                   <div class="spread-row-label">${escapeHtml(r.label)}<span>${escapeHtml(r.sub)}</span></div>
                   <div class="spread-row-vals"><strong>${escapeHtml(r.low)}</strong> → <strong>${escapeHtml(r.high)}</strong></div>
                 </div>`
                 )
                 .join("")}
             </div>`
          : `<p class="muted" style="margin:0;font-size:11px">Sub-division breakdown unavailable for this electorate.</p>`
      }
      <div class="vote-meta">
        <span>Hover or tap dots on the map to inspect local suburbs and schools</span>
        <span>${state.localHeatmapOn ? "Heat-map On" : "Heat-map Off"}</span>
      </div>
    </div>
  `;
}

function refreshLocalSpreadCard(divKey) {
  if (!divKey || divKey !== state.selectedKey) return;
  const div = state.dataset?.divisions?.[divKey];
  const card = document.getElementById("card-local-spread");
  if (!div || !card) return;
  const tmp = document.createElement("div");
  tmp.innerHTML = buildLocalSpreadCardHtml(div).trim();
  const next = tmp.firstElementChild;
  if (next && card.parentNode) {
    card.parentNode.replaceChild(next, card);
    decorateDrawerShareLinks();
  }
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
          const voteUrl = resolveParliamentVoteUrl(v);
          return `
            <div class="vote-card">
              <div class="vote-card-top">
                <div class="vote-card-title">${escapeHtml(v.heading || "House Division")}</div>
                <span class="${pillClass}">${escapeHtml(voteLabel)}</span>
              </div>
              <div class="vote-meta">
                <span>${escapeHtml(v.date || "")} · <span class="tag">${escapeHtml(TOPIC_LABELS[v.topic] || v.topic || "Other")}</span> · House Ayes: ${v.aye_count ?? "—"} / Noes: ${v.no_count ?? "—"}</span>
                <a href="${escapeHtml(voteUrl)}" target="_blank" rel="noopener">Hansard (APH) ↗</a>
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
              <strong>${escapeHtml(mpAttn.speaker_name || record.speaker_name || "Sitting MP")} (last 40 sitting days):</strong>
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
          <span class="physical-section-title">House Attention vs. Bills</span>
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
                 <strong>${escapeHtml(findings[0].title || "Key Finding")}:</strong> ${renderInlineMarkdown(findings[0].summary || findings[0].metric_label || "")}
               </div>`
            : ""
        }
        ${mpAttnHtml}
      </div>
    `;
  }

  const totalDivs = Number(dv.total_divisions || 199);
  const ayeCnt = Number(record.aye_total || 0);
  const noCnt = Number(record.no_total || 0);
  const sameDayCnt = Number(record.same_day_non_votes ?? 0);
  const speakerCnt = Number(
    record.speaker_non_votes ?? (record.is_speaker ? Math.max(0, totalDivs - ayeCnt - noCnt - sameDayCnt) : 0)
  );
  const fullDayCnt = Number(
    record.full_day_absences ?? Math.max(0, totalDivs - ayeCnt - noCnt - sameDayCnt - speakerCnt)
  );
  const showSpeakerBox = Boolean(record.is_speaker || speakerCnt > 0);
  const pctOf = (n) => (totalDivs > 0 ? (n / totalDivs) * 100 : 0);
  const daysVoted = record.sitting_days_voted;
  const daysTotal = record.sitting_days_with_divisions ?? dv.window?.sitting_days_with_divisions;
  const roleBadges = [];
  if (record.is_speaker) {
    roleBadges.push(`<span class="vote-role-badge vote-role-speaker">Speaker of the House: does not vote in ordinary divisions</span>`);
  }
  if (record.is_minister) {
    roleBadges.push(`<span class="vote-role-badge">Government Minister</span>`);
  }
  const standingNote =
    dv.standing_orders_note ||
    "Under House rules, recorded votes only list Aye and No. There is no formal abstain vote, and informal whip pairs are not published in official vote records. Sat out* counts votes on sitting days when the MP voted on other bills that same day; Absent counts full sitting days with no votes recorded; Speaker counts votes chaired by the Speaker (who only votes to break a tie).";

  const sameDayExamples = Array.isArray(record.same_day_non_vote_examples) ? record.same_day_non_vote_examples : [];
  const sameDayDrilldownHtml = sameDayCnt > 0 && sameDayExamples.length
    ? `
      <details class="vote-abstain-details">
        <summary>Inspect ${fmtNum(sameDayCnt)} divisions sat out (same sitting day)${sameDayExamples.length < sameDayCnt ? ` (showing ${sameDayExamples.length} most recent)` : ""}</summary>
        <div class="vote-abstain-list">
          ${sameDayExamples
            .map((ex) => {
              const exUrl = resolveParliamentVoteUrl(ex);
              return `
                <div class="vote-abstain-item">
                  <div class="vote-abstain-top">
                    <span class="vote-abstain-title">${escapeHtml(ex.title || "House Division")}</span>
                    <span class="tag">${escapeHtml(TOPIC_LABELS[ex.topic] || ex.topic || "Other")}</span>
                  </div>
                  <div class="vote-meta">
                    <span>${escapeHtml(ex.date || "")} · House Aye: ${ex.ayes ?? "—"} / No: ${ex.noes ?? "—"}</span>
                    <a href="${escapeHtml(exUrl)}" target="_blank" rel="noopener">Hansard (APH) ↗</a>
                  </div>
                </div>
              `;
            })
            .join("")}
        </div>
      </details>
    `
    : "";

  const breakdownHtml = `
    <div class="physical-section-card vote-breakdown-card" id="card-vote-breakdown">
      <div class="physical-section-head">
        <span class="physical-section-title">House Roll-Call Breakdown (${fmtNum(totalDivs)} Divisions)</span>
        <span class="tag tag-cat">${record.is_speaker ? "Speaker in Chair" : `${fmtNum(record.participation_pct, 1)}% voted`}</span>
      </div>
      <div class="vote-kpi-4 ${showSpeakerBox ? "vote-kpi-5" : ""}">
        <div class="vote-kpi-box" title="Recorded Aye votes">
          <div class="vote-kpi-num" style="color:#15803d">${fmtNum(ayeCnt)}</div>
          <div class="vote-kpi-lbl">Aye</div>
          <div class="vote-kpi-sub">${fmtNum(pctOf(ayeCnt), 1)}%</div>
        </div>
        <div class="vote-kpi-box" title="Recorded No votes">
          <div class="vote-kpi-num" style="color:#b91c1c">${fmtNum(noCnt)}</div>
          <div class="vote-kpi-lbl">No</div>
          <div class="vote-kpi-sub">${fmtNum(pctOf(noCnt), 1)}%</div>
        </div>
        <div class="vote-kpi-box" title="Present same sitting day, no vote recorded">
          <div class="vote-kpi-num" style="color:#d97706">${fmtNum(sameDayCnt)}</div>
          <div class="vote-kpi-lbl">Sat out*</div>
          <div class="vote-kpi-sub">Same sitting day</div>
        </div>
        <div class="vote-kpi-box" title="No votes recorded all sitting day">
          <div class="vote-kpi-num" style="color:#78716c">${fmtNum(fullDayCnt)}</div>
          <div class="vote-kpi-lbl">Absent</div>
          <div class="vote-kpi-sub">Full sitting day</div>
        </div>
        ${
          showSpeakerBox
            ? `<div class="vote-kpi-box" title="Presiding in the Chair; votes only to break a tie under Section 40 of the Constitution">
                 <div class="vote-kpi-num" style="color:#475569">${fmtNum(speakerCnt)}</div>
                 <div class="vote-kpi-lbl">Speaker</div>
                 <div class="vote-kpi-sub">In Chair</div>
               </div>`
            : ""
        }
      </div>
      <div class="vote-bar-4" role="img" aria-label="${ayeCnt} Aye, ${noCnt} No, ${sameDayCnt} sat out, ${fullDayCnt} absent, ${speakerCnt} Speaker out of ${totalDivs} divisions">
        <div class="vote-seg-aye" style="width:${pctOf(ayeCnt).toFixed(2)}%"></div>
        <div class="vote-seg-no" style="width:${pctOf(noCnt).toFixed(2)}%"></div>
        <div class="vote-seg-abstain" style="width:${pctOf(sameDayCnt).toFixed(2)}%"></div>
        <div class="vote-seg-absent" style="width:${pctOf(fullDayCnt).toFixed(2)}%"></div>
        <div class="vote-seg-speaker" style="width:${pctOf(speakerCnt).toFixed(2)}%"></div>
      </div>
      <div class="vote-context-row">
        ${
          daysVoted != null && daysTotal != null
            ? `<span>Recorded votes on <strong>${fmtNum(daysVoted)}</strong> of <strong>${fmtNum(daysTotal)}</strong> division sitting days</span>`
            : `<span><strong>${fmtNum(record.votes_recorded)}</strong> of <strong>${fmtNum(totalDivs)}</strong> divisions recorded</span>`
        }
        ${roleBadges.length ? `<div class="vote-role-row">${roleBadges.join("")}</div>` : ""}
      </div>
      <div class="vote-footnote">
        <strong>* Standing Orders note:</strong> ${escapeHtml(standingNote)}
      </div>
      ${sameDayDrilldownHtml}
    </div>
  `;

  // Build "2026 Bills & Motions Scorecard" card from bills_spotlight.json
  let spotlightCardHtml = "";
  const bs = state.billsSpotlight;
  const bsMp = bs?.by_division_key?.[div.key];
  if (bs && bs.available !== false && bsMp && Array.isArray(bsMp.bills) && bsMp.bills.length) {
    const billLookup = new Map((bs.spotlight_bills || []).map((b) => [b.id, b]));
    const totSpot = Number(bsMp.spotlight_total || bsMp.bills.length);
    const scoredTot = Number(bsMp.pro_abundance_scored_total || bs.window?.scored_pro_abundance_items || 32);
    const proCnt = bsMp.pro_abundance_count ?? bsMp.aye_count;
    const proPct = bsMp.pro_abundance_pct ?? bsMp.aye_pct;
    const headerTag = bsMp.is_speaker
      ? "Speaker in Chair"
      : `${fmtNum(proCnt, 0)} / ${fmtNum(scoredTot, 0)} Pro-abundance (${fmtNum(proPct, 1)}%)`;

    const summaryHtml = bsMp.is_speaker
      ? `<div class="notice" style="margin-bottom:8px">
           <strong>Speaker of the House (Section 40):</strong> Presides in the Chair across all ${fmtNum(totSpot, 0)} reviewed divisions and votes only to break a tie.
         </div>`
      : `<div class="spotlight-summary-grid">
           <div class="spotlight-summary-box">
             <div class="spotlight-summary-num" style="color:#15803d">${fmtNum(proCnt, 0)} of ${fmtNum(scoredTot, 0)}</div>
             <div class="spotlight-summary-lbl">Pro-abundance votes</div>
             <div class="spotlight-summary-sub">${fmtNum(proPct, 1)}% aligned across scored votes</div>
           </div>
           <div class="spotlight-summary-box">
             <div class="spotlight-summary-num" style="color:#334155">${fmtNum(totSpot, 0)} recent votes</div>
             <div class="spotlight-summary-lbl">Bills &amp; motions (last 12 months)</div>
             <div class="spotlight-summary-sub">${fmtNum(bsMp.aye_count, 0)} Aye · ${fmtNum(bsMp.no_count, 0)} No · ${fmtNum(bsMp.sat_out_count, 0)} Sat out* · ${fmtNum(bsMp.absent_count, 0)} Absent</div>
           </div>
         </div>
         <p class="spotlight-rule-note">
           Scored across <strong>${fmtNum(scoredTot, 0)}</strong> clear pro- or anti-abundance votes out of <strong>${fmtNum(totSpot, 0)}</strong> recent bills and motions (last 12 months). Voting <strong>No</strong> on an Anti-Abundance bill counts positively.
         </p>`;

    const billRowsHtml = bsMp.bills
      .map((item) => {
        const meta = SPOTLIGHT_VOTE_META[item.vote] || SPOTLIGHT_VOTE_META.absent;
        const full = billLookup.get(item.id) || {};
        const sm = getSpotlightStanceMeta(full);
        const titleTxt = getSpotlightBillTitle(full.id ? full : item);
        const summaryTxt = full.plain_summary || full.question_plain || "";
        const billUrl = resolveParliamentVoteUrl(full, item);
        const outcomeTxt = formatSpotlightOutcome(full.id ? full : item);
        const alignedBadge = item.aligned === true
          ? `<span style="font-size:10.5px;font-weight:700;color:#166534">· Pro-abundance side</span>`
          : item.aligned === false
            ? `<span style="font-size:10.5px;font-weight:700;color:#991b1b">· Against pro-abundance</span>`
            : "";
        return `
          <div class="spotlight-bill-row" style="background:${sm.cardBg};border:1px solid ${sm.cardBorder};border-left:4px solid ${sm.leftBorder};border-radius:6px;padding:8px 10px">
            <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:5px;margin-bottom:5px">
              <span style="display:inline-block;padding:1px 7px;border-radius:999px;font-size:10.5px;font-weight:700;background:${sm.pillBg};color:${sm.pillColor};border:1px solid ${sm.pillBorder}">${escapeHtml(sm.label)}</span>
              <span style="display:inline-block;padding:1px 7px;border-radius:999px;font-size:10.5px;font-weight:700;background:#ffffff;color:#334155;border:1px solid #cbd5e1">${escapeHtml(outcomeTxt)}</span>
            </div>
            <div class="spotlight-bill-row-top">
              <div class="spotlight-bill-title">${escapeHtml(titleTxt)}</div>
              <span class="${meta.pillClass}">${escapeHtml(meta.pill)}</span>
            </div>
            ${summaryTxt ? `<p class="spotlight-bill-q">${escapeHtml(summaryTxt)}</p>` : ""}
            <div class="spotlight-bill-actions">
              <span class="spotlight-bill-meta">${escapeHtml(full.date || item.date || "")} ${alignedBadge}</span>
              <span class="spotlight-bill-links">
                <button type="button" class="spotlight-map-btn" data-map-spotlight-bill="${escapeHtml(item.id)}">Map this bill</button>
                <a href="${escapeHtml(billUrl)}" target="_blank" rel="noopener">Bill &amp; Hansard (APH) ↗</a>
              </span>
            </div>
          </div>
        `;
      })
      .join("");

    spotlightCardHtml = `
      <div class="physical-section-card spotlight-scorecard" id="card-bills-spotlight">
        <div class="physical-section-head">
          <span class="physical-section-title">Parliamentary Votes (48 Reviewed)</span>
          <span class="tag tag-cat">${escapeHtml(headerTag)}</span>
        </div>
        ${summaryHtml}
        <div class="spotlight-bill-list">${billRowsHtml}</div>
      </div>
    `;
  }

  el.innerHTML = `
    <div class="notice">
      Raw 2026 House of Representatives roll-call votes extracted directly from official
      <strong>OpenAustralia / APH ParlParse XML</strong> (${escapeHtml(winStr)}, ${dv.total_divisions || 199} divisions). Each bill heading and recorded Aye/No vote is shown directly without weighting.
    </div>
    ${spotlightCardHtml}
    ${breakdownHtml}
    ${attentionHtml}
    <div class="pill-row">${topicChipsHtml}</div>
    ${rulesHtml}
    <div class="section-label">Recorded Roll-Call Divisions (${escapeHtml(TOPIC_LABELS[activeTopic] || activeTopic)} · ${filteredVotes.length})</div>
    ${votesListHtml}
  `;

  el.querySelectorAll("[data-map-spotlight-bill]").forEach((btn) => {
    btn.addEventListener("click", () => {
      selectSpotlightBill(btn.dataset.mapSpotlightBill, { closeMobileDrawer: true });
    });
  });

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

  el._triggerLoad = () => loadLocalFts(document.getElementById("hansard-query")?.value?.trim() || defaultQuery, currentScope);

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
        <p class="muted" style="font-size:10.5px;margin:0 0 6px">Exact-name matches between AEC disclosed returns and recent AusTender contract notices — see primary citations.</p>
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
               <p class="muted" style="font-size:10.5px;margin:0 0 6px">ABN matches between recent AusTender contract notices and ATO published corporate tax returns. Zero tax payable may reflect legitimate losses, deductions, or R&amp;D offsets — see ATO report.</p>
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
               <p class="muted" style="font-size:10.5px;margin:0 0 6px">11-digit ABN matches between recent AusTender contractors and WGEA published employer median total remuneration gender pay gaps (positive % = higher median male pay).</p>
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

/* ==================== TAB 5: COUNCIL DAs (DIRECT STATE & COUNCIL PORTALS ONLY) ==================== */
const STATE_PLANNING_PORTALS = {
  NSW: { name: "NSW Planning Portal (OnlineDA)", url: "https://www.planningportal.nsw.gov.au/datracker" },
  VIC: { name: "VIC SPEAR Public Applications", url: "https://www.spear.land.vic.gov.au/spear/app/public/applications" },
  QLD: { name: "Queensland Planning System & Council Trackers", url: "https://planning.statedevelopment.qld.gov.au/" },
  SA:  { name: "PlanSA Public Notifications Register", url: "https://plan.sa.gov.au/have_your_say/notified_developments/current_notified_developments" },
  WA:  { name: "WA Planning Online (DPLH)", url: "https://www.wa.gov.au/organisation/department-of-planning-lands-and-heritage" },
  ACT: { name: "ACT Planning & Land Authority DA Finder", url: "https://www.planning.act.gov.au/applications-and-assessments/development-applications" },
  TAS: { name: "PlanBuild Tasmania & Council Notices", url: "https://www.planbuild.tas.gov.au/" },
  NT:  { name: "NT Planning Notices Online (NTLIS)", url: "https://www.ntlis.nt.gov.au/planning-notices-online/notices#/index" },
};

function renderPlanningTab(div) {
  const el = document.getElementById("tab-planning");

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

  const stCode = Object.entries(STATE_FULL_NAMES).find(
    ([, full]) => full === (div.state || "").toLowerCase()
  )?.[0] || div.state;
  const portal = STATE_PLANNING_PORTALS[stCode] || STATE_PLANNING_PORTALS.NSW;
  const apps = Array.isArray(divDirect?.applications) ? divDirect.applications : [];

  let bodyHtml = "";
  if (!apps.length) {
    bodyHtml = `
      <div class="notice notice-warn">
        No direct council portal scraper is mapped inside <strong>${escapeHtml(div.division)}</strong> (${escapeHtml(div.state)}) yet
        (${natDas?.national_summary?.divisions_with_direct_das || 131}/150 divisions are covered directly across all 8 states &amp; territories).
        <div style="margin-top:8px;display:flex;flex-wrap:wrap;gap:10px">
          <a href="${escapeHtml(portal.url)}" target="_blank" rel="noopener">${escapeHtml(portal.name)} ↗</a>
          <a href="https://github.com/atikayda/baseline-abundance/blob/main/pipeline/ingest_national_das.py" target="_blank" rel="noopener">Contribute a council scraper on GitHub ↗</a>
        </div>
      </div>
    `;
  } else {
    const summaryPills = Object.entries(divDirect.category_counts || {})
      .filter(([, count]) => count > 0)
      .sort((a, b) => b[1] - a[1])
      .map(([cat, count]) => `<span class="tag tag-cat">${escapeHtml(cat)}: ${count}</span>`)
      .join("");

    bodyHtml = `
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
      <p class="muted" style="font-size:10.5px;margin-top:8px">
        Source: ${escapeHtml(directFeedLabel)} (queried directly from official state &amp; council portals; selected council scrapers ported from
        <a href="https://github.com/planningalerts-scrapers" target="_blank" rel="noopener">OpenAustralia Foundation's planningalerts-scrapers ↗</a>).
      </p>
    `;
  }

  el.innerHTML = `
    <div class="notice">
      Development Applications ingested directly from <strong>official state &amp; council open portals</strong> across all 8 states &amp; territories (council scraper patterns credited to <a href="https://github.com/planningalerts-scrapers" target="_blank" rel="noopener">planningalerts-scrapers ↗</a>).
    </div>
    ${activeFeedBadges ? `<div class="pill-row">${activeFeedBadges}</div>` : ""}
    <div id="planning-results">${bodyHtml}</div>
  `;
  state.planningLoadedFor = div.key;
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
    if (isMobileViewport()) closeMobileSidebar();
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
  if (state.selectedKey) {
    refreshLocalSpreadCard(state.selectedKey);
  }
  updateMobileChrome();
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

/* ==================== ON-DEVICE GEOLOCATION -> LOCALSTORAGE ONLY ==================== */
const SAVED_DIVISION_STORAGE_KEY = "openabundance_my_division";

function pointInRing(lon, lat, ring) {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const xi = ring[i][0], yi = ring[i][1];
    const xj = ring[j][0], yj = ring[j][1];
    const intersect = ((yi > lat) !== (yj > lat)) && (lon < ((xj - xi) * (lat - yi)) / ((yj - yi) || 1e-12) + xi);
    if (intersect) inside = !inside;
  }
  return inside;
}

function pointInPolygonRings(lon, lat, rings) {
  if (!Array.isArray(rings) || !rings.length) return false;
  if (!pointInRing(lon, lat, rings[0])) return false;
  for (let i = 1; i < rings.length; i++) {
    if (pointInRing(lon, lat, rings[i])) return false;
  }
  return true;
}

function findDivisionKeyForCoords(lat, lon, geojson) {
  if (!Number.isFinite(lat) || !Number.isFinite(lon) || !Array.isArray(geojson?.features)) return null;
  for (const feat of geojson.features) {
    const geom = feat?.geometry;
    const key = feat?.properties?.key;
    if (!geom || !key) continue;
    if (geom.type === "Polygon") {
      if (pointInPolygonRings(lon, lat, geom.coordinates)) return key;
    } else if (geom.type === "MultiPolygon") {
      for (const poly of geom.coordinates) {
        if (pointInPolygonRings(lon, lat, poly)) return key;
      }
    }
  }
  return null;
}

function setupMapLocateButton() {
  const btn = document.getElementById("map-locate-btn");
  const statusEl = document.getElementById("map-locate-status");
  if (!btn) return;

  const setStatus = (msg, isError = false) => {
    if (!statusEl) return;
    if (!msg) {
      statusEl.textContent = "";
      statusEl.classList.add("hidden");
      statusEl.classList.remove("is-error");
      return;
    }
    statusEl.textContent = msg;
    statusEl.classList.remove("hidden");
    statusEl.classList.toggle("is-error", isError);
  };

  btn.addEventListener("click", () => {
    if (!navigator?.geolocation?.getCurrentPosition) {
      setStatus("Geolocation is unavailable in this browser. Search or pick your electorate manually.", true);
      return;
    }
    btn.disabled = true;
    setStatus("Checking location on your device...");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        btn.disabled = false;
        const lat = Number(pos?.coords?.latitude);
        const lon = Number(pos?.coords?.longitude);
        const key = findDivisionKeyForCoords(lat, lon, state.geojson);
        if (!key || !state.dataset?.divisions?.[key]) {
          setStatus("Could not match an Australian federal electorate for those coordinates. Search manually above.", true);
          return;
        }
        try {
          window.localStorage?.setItem(SAVED_DIVISION_STORAGE_KEY, key);
        } catch (_err) {
          // Ignore private-browsing storage restrictions
        }
        const div = state.dataset.divisions[key];
        setStatus(`Matched ${div.division} on your device. Your location never leaves your browser and is never sent to our server.`);
        if (isMobileViewport()) closeMobileSidebar();
        selectDivision(key, true);
      },
      (err) => {
        btn.disabled = false;
        const msg = err?.code === 1
          ? "Location permission denied. Search or pick your electorate manually."
          : "Could not read device location. Search or pick your electorate manually.";
        setStatus(msg, true);
      },
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 300000 }
    );
  });
}

async function boot() {
  // Wave 1: core map geometry + primary physical & living-floor layers (5 concurrent requests)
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
      <p>Run the ingestion scripts in <code>pipeline/</code> first (see <code>README.md</code>).</p>
    </div>`;
    return;
  }

  // Wave 2: Wave 3 living floor, income/labour, headline-vs-reality, parliamentary & money (6 concurrent requests)
  const [hlfData, ilData, hvrData, pdData, moneyData, votesData] = await Promise.all([
    fetchJsonWithRetry("/api/housing-living-floor"),
    fetchJsonWithRetry("/api/income-labour"),
    fetchJsonWithRetry("/api/headline-vs-reality"),
    fetchJsonWithRetry("/data/parliament_direct.json"),
    fetchJsonWithRetry("/data/money_and_da.json"),
    fetchJsonWithRetry("/data/direct_votes.json"),
  ]);

  // Wave 3: direct DAs, health/env, medicare/MORT, education, equity/WGEA/NGER, mobility/waits & attention
  const [natDaData, heiData, mhData, edData, eqData, mobData, attnData] = await Promise.all([
    fetchJsonWithRetry("/data/national_direct_das.json"),
    fetchJsonWithRetry("/data/health_env_integrity.json"),
    fetchJsonWithRetry("/api/medicare-health"),
    fetchJsonWithRetry("/api/education"),
    fetchJsonWithRetry("/data/equity_survival.json"),
    fetchJsonWithRetry("/data/mobility_waits.json"),
    fetchJsonWithRetry("/data/parliament_attention.json"),
  ]);

  // Wave 4: Wave 5 fuel/excise, food prices, insurance, Wave 6 bills spotlight & Wave 8 pay gaps (5 compact requests)
  const [fuelData, foodData, insData, billsSpotlightData, payGapsData] = await Promise.all([
    fetchJsonWithRetry("/api/fuel-excise"),
    fetchJsonWithRetry("/api/food-prices"),
    fetchJsonWithRetry("/api/insurance"),
    fetchJsonWithRetry("/api/bills-spotlight"),
    fetchJsonWithRetry("/api/pay-gaps"),
  ]);

  state.dataset = dsData;
  state.geojson = gjData;
  state.physicalEnergy = energyData;
  state.physicalHousing = housingData;
  state.buildingApprovals = baData;
  state.housingLivingFloor = hlfData;
  state.incomeLabour = ilData;
  state.headlineVsReality = hvrData;
  state.medicareHealth = mhData;
  state.education = edData;
  state.fuelExcise = fuelData;
  state.foodPrices = foodData;
  state.insurance = insData;
  state.billsSpotlight = billsSpotlightData;
  state.payGaps = payGapsData;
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
      layer.on("click", (ev) => {
        if (key === state.selectedKey && state.localHeatmapOn && state.localHeatmapPoints.length) {
          handleLocalHeatmapPointer(ev);
          if (isMobileViewport() && !state.mobileDrawerOpen) {
            return;
          }
        }
        selectDivision(key, false);
      });
    },
  }).addTo(state.map);

  // Add Pure Vector SVG state borders, state watermarks, and capital/major city dots & labels
  initVectorOverlays();

  // Keep clipped sub-division heat-map synced across pan/zoom and live pointer hover
  state.map.on("moveend zoomend", renderLocalHeatmap);
  let lastBorderTier = getMapBorderTier(state.map.getZoom());
  state.map.on("zoomend", () => {
    const nextTier = getMapBorderTier(state.map.getZoom());
    if (nextTier !== lastBorderTier) {
      lastBorderTier = nextTier;
      if (state.geoLayer) state.geoLayer.setStyle(styleFeature);
    }
  });
  state.map.on("mousemove", handleLocalHeatmapPointer);
  state.map.on("mouseout", hideLocalSuburbTip);

  // Basemap switcher (Pure Vector SVG default vs OpenStreetMap ODbL)
  document.querySelectorAll("#basemap-switcher button").forEach((btn) => {
    btn.addEventListener("click", () => setBasemap(btn.dataset.basemap));
  });

  // Top-right Copy Map Link button
  const copyMapLinkBtn = document.getElementById("copy-map-link-btn");
  if (copyMapLinkBtn) {
    const defaultLinkHtml = copyMapLinkBtn.innerHTML;
    copyMapLinkBtn.addEventListener("click", () => {
      const url = buildShareUrl({ includeView: true, hash: window.location.hash });
      navigator.clipboard
        .writeText(url)
        .then(() => {
          copyMapLinkBtn.textContent = "Copied!";
          setTimeout(() => (copyMapLinkBtn.innerHTML = defaultLinkHtml), 1600);
        })
        .catch(() => {
          copyMapLinkBtn.textContent = "Copy failed";
          setTimeout(() => (copyMapLinkBtn.innerHTML = defaultLinkHtml), 1600);
        });
    });
  }

  // City quick-jump buttons
  document.querySelectorAll("[data-view]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const v = CITY_VIEWS[btn.dataset.view];
      if (v) state.map.setView(v.center, v.zoom);
      if (isMobileViewport()) closeMobileSidebar();
    });
  });

  // Mobile slide-over controls (left Layers panel + bottom Division sheet + backdrop + peek bar)
  document.getElementById("mobile-layers-fab")?.addEventListener("click", () => {
    if (state.mobileSidebarOpen) closeMobileSidebar();
    else openMobileSidebar();
  });
  document.getElementById("mobile-sidebar-close")?.addEventListener("click", closeMobileSidebar);
  document.getElementById("mobile-view-map-btn")?.addEventListener("click", closeMobileSidebar);
  document.getElementById("mobile-backdrop")?.addEventListener("click", () => {
    closeMobileSidebar();
    collapseMobileDrawer();
  });
  document.getElementById("mobile-sheet-handle")?.addEventListener("click", collapseMobileDrawer);
  document.getElementById("mobile-peek-open-btn")?.addEventListener("click", openMobileDrawer);
  document.getElementById("mobile-peek-clear-btn")?.addEventListener("click", clearSelectedDivision);

  // Drawer tabs & close (on mobile collapses to peek bar so map shows behind; on desktop closes & clears)
  document.getElementById("drawer-close").addEventListener("click", () => {
    if (isMobileViewport()) {
      collapseMobileDrawer();
    } else {
      clearSelectedDivision();
    }
  });

  document.querySelectorAll("#drawer-tabs button").forEach((btn) => {
    btn.addEventListener("click", () => switchDrawerTab(btn.dataset.tab));
  });

  // Delegated click handler for auto-linked electorate mentions inside /map
  document.addEventListener("click", (e) => {
    const linkBtn = e.target.closest?.(".map-div-link[data-div-link]");
    if (!linkBtn) return;
    const targetKey = linkBtn.dataset.divLink;
    if (targetKey && state.dataset?.divisions?.[targetKey]) {
      e.preventDefault();
      e.stopPropagation();
      if (isMobileViewport()) closeMobileSidebar();
      selectDivision(targetKey, true);
    }
  });

  // Escape key closes modal or active mobile slide-over panel
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    if (state.licensesOpen) {
      document.getElementById("close-licenses-btn")?.click();
      return;
    }
    if (isMobileViewport() && (state.mobileSidebarOpen || state.mobileDrawerOpen)) {
      closeMobileSidebar();
      collapseMobileDrawer();
    }
  });

  // Re-sync layout, Leaflet viewport, and clipped local heat-map on resize / orientation change
  const handleViewportResize = () => {
    updateMobileChrome();
    state.map?.invalidateSize(false);
    renderLocalHeatmap();
  };
  window.addEventListener("resize", handleViewportResize, { passive: true });
  window.addEventListener("orientationchange", () => setTimeout(handleViewportResize, 120));

  setupSearch();
  setupMapLocateButton();
  setupLicensesModal();
  refreshAll();
  applyUrlState();
  setTimeout(() => state.map?.invalidateSize(false), 120);

  window.addEventListener("hashchange", () => {
    if (window.location.hash) scrollToAnchorTarget(window.location.hash);
  });
}

boot();
