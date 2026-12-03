/* openabundance.au — Save on Bills (/save) Interactive Utility
 * 100% live verified Australian open datasets:
 * AER CDR Energy PRD, AEMO NEMWeb, CDR Open Banking, WA/QLD/NSW/ACT Fuel + AIP TGP + ATO/BITRE,
 * ACCC Measuring Broadband Australia Report 33, APRA Insurance + ABS CPI, ABARES + NT Health.
 */

const SAVED_DIVISION_STORAGE_KEY = "openabundance_my_division";
const SAVE_TAB_ORDER = ["electricity", "mortgage", "fuel", "broadband", "insurance", "rebates"];
const SAVE_TAB_ALIASES = {
  electricity: "electricity",
  solar: "electricity",
  energy: "electricity",
  mortgage: "mortgage",
  banking: "mortgage",
  savings: "mortgage",
  fuel: "fuel",
  petrol: "fuel",
  excise: "fuel",
  broadband: "broadband",
  internet: "broadband",
  nbn: "broadband",
  insurance: "insurance",
  health: "insurance",
  rebates: "rebates",
  groceries: "rebates",
  food: "rebates",
};

const SAVE_STATE = {
  divisions: null,
  billSavers: null,
  fuelExcise: null,
  foodPrices: null,
  insurance: null,
  insuranceProviders: null,
  geojsonCache: null,
  activeTab: "electricity",
  selectedDivKey: null,
  selectedDistributor: "",
  dailyKwh: 19,
  shiftKwh: 6.5,
  mortBalance: 550000,
  mortRate: 7.05,
  mortYears: 25,
  savBalance: 25000,
  savRate: 2.0,
  fuelLitres: 50,
  nbnTier: "100_mbps",
  nbnTech: "Fibre to the Premises",
  phiState: "NSW",
  phiHousehold: "Single",
  phiTier: "Gold",
  phiFundAccess: "Open",
  phiFundSort: "payout_ratio_pct",
  lifeChannel: "group_super",
  lifeCover: "TPD",
  totals: { elec: 0, mortgage: 0, savings: 0, fuel: 0 },
};

const STATE_ABBR_BY_NAME = {
  "new south wales": "NSW",
  victoria: "VIC",
  queensland: "QLD",
  "south australia": "SA",
  "western australia": "WA",
  tasmania: "TAS",
  "australian capital territory": "ACT",
  "northern territory": "NT",
};

const REGIONAL_QLD_ERGON = new Set([
  "capricornia", "dawson", "flynn", "herbert", "hinkler", "kennedy", "leichhardt", "maranoa", "widebay",
]);
const NSW_ENDEAVOUR = new Set([
  "banks", "chifley", "cunningham", "fowler", "greenway", "hughes", "lindsay", "macarthur", "macquarie", "mcmahon", "mitchell", "parramatta", "werriwa", "whitlam",
]);
const NSW_ESSENTIAL = new Set([
  "calare", "cowper", "edenmonaro", "farrer", "gilmore", "hunter", "lyne", "newengland", "page", "parkes", "paterson", "richmond", "riverina",
]);
const VIC_CITIPOWER = new Set(["cooper", "higgins", "kooyong", "macnamara", "melbourne", "wills"]);
const VIC_UNITED = new Set(["bruce", "chisholm", "dunkley", "flinders", "goldstein", "hotham", "isaacs", "menzies"]);
const VIC_JEMENA = new Set(["calwell", "fraser", "gellibrand", "maribyrnong", "scullin"]);
const VIC_AUSNET = new Set(["aston", "casey", "deakin", "gippsland", "indi", "jadjaga", "jagajaga", "latrobe", "mcewen", "monash", "nicholls"]);

function defaultDistributorForDivision(divKey, stateAbbr) {
  if (stateAbbr === "QLD") return REGIONAL_QLD_ERGON.has(divKey) ? "ergon" : "energex";
  if (stateAbbr === "NSW") {
    if (NSW_ESSENTIAL.has(divKey)) return "essential";
    if (NSW_ENDEAVOUR.has(divKey)) return "endeavour";
    return "ausgrid";
  }
  if (stateAbbr === "VIC") {
    if (VIC_CITIPOWER.has(divKey)) return "citipower";
    if (VIC_UNITED.has(divKey)) return "united";
    if (VIC_JEMENA.has(divKey)) return "jemena";
    if (VIC_AUSNET.has(divKey)) return "ausnet";
    return "powercor";
  }
  if (stateAbbr === "SA") return "sapn";
  if (stateAbbr === "TAS") return "tasnetworks";
  if (stateAbbr === "ACT") return "evoenergy";
  if (stateAbbr === "WA") return "wa_regulated";
  return "nt_regulated";
}

function escapeHtml(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function fmtNum(val, dec = 0) {
  if (val === null || val === undefined || !Number.isFinite(Number(val))) return "—";
  return Number(val).toLocaleString("en-AU", { minimumFractionDigits: dec, maximumFractionDigits: dec });
}

function fmtAud(val, dec = 0) {
  if (val === null || val === undefined || !Number.isFinite(Number(val))) return "—";
  const n = Number(val);
  const sign = n < 0 ? "-" : "";
  return `${sign}$${Math.abs(n).toLocaleString("en-AU", { minimumFractionDigits: dec, maximumFractionDigits: dec })}`;
}

function getSelectedDivision() {
  if (!SAVE_STATE.selectedDivKey) return null;
  return SAVE_STATE.divisions?.divisions?.[SAVE_STATE.selectedDivKey] || null;
}

function getSelectedStateAbbr() {
  const d = getSelectedDivision();
  if (!d) return null;
  const full = String(d.state || "").toLowerCase();
  return STATE_ABBR_BY_NAME[full] || null;
}

function readSavedDivisionKey() {
  try {
    const raw = window.localStorage?.getItem(SAVED_DIVISION_STORAGE_KEY);
    if (!raw) return null;
    const norm = String(raw).trim().toLowerCase().replace(/[^a-z0-9]/g, "");
    return norm || null;
  } catch (_err) {
    return null;
  }
}

function writeSavedDivisionKey(key) {
  try {
    if (key) {
      window.localStorage?.setItem(SAVED_DIVISION_STORAGE_KEY, key);
    } else {
      window.localStorage?.removeItem(SAVED_DIVISION_STORAGE_KEY);
    }
  } catch (_err) {
    // Ignore storage restrictions
  }
}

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

function updateLocateControlsUI() {
  const clearBtn = document.getElementById("save-clear-btn");
  if (clearBtn) {
    clearBtn.classList.toggle("hidden", !SAVE_STATE.selectedDivKey);
  }
}

function setLocateStatus(msg, tone = "default") {
  const el = document.getElementById("save-locate-status");
  if (!el) return;
  el.textContent = msg;
  el.classList.toggle("is-matched", tone === "matched");
  el.classList.toggle("is-error", tone === "error");
}

function updateSummaryBanner() {
  const { elec, mortgage, savings, fuel } = SAVE_STATE.totals;
  const total = Math.max(0, elec) + Math.max(0, mortgage) + Math.max(0, savings) + Math.max(0, fuel);
  const set = (id, v, emptyText = "$0/yr") => {
    const el = document.getElementById(id);
    if (!el) return;
    if (v === null) {
      el.textContent = emptyText;
    } else {
      el.textContent = v > 0 ? `${fmtAud(Math.round(v))}/yr` : "$0/yr";
    }
  };
  set("sum-elec", SAVE_STATE.selectedDistributor ? elec : null, "Pick network");
  set("sum-mortgage", mortgage);
  set("sum-savings", savings);
  set("sum-fuel", SAVE_STATE.selectedDivKey ? fuel : null, "Pick electorate");
  set("sum-total", total);

  const mapLink = document.getElementById("save-open-map-link");
  const div = getSelectedDivision();
  if (mapLink) {
    if (div) {
      mapLink.href = `/map?div=${encodeURIComponent(div.key)}`;
      mapLink.textContent = `Inspect ${div.division} on Live Map →`;
    } else {
      mapLink.href = "/map";
      mapLink.textContent = "Inspect on Live Map →";
    }
  }
  updateLocateControlsUI();
}

/* ==================== 1. ELECTRICITY TOU & SOLAR-SPONGE ==================== */
function computeTouAnnualBill(plan, dailyKwh, shiftKwh) {
  const supplyAnnual = (Number(plan.supply_c_day || 0) / 100) * 365;
  const effShift = Math.min(dailyKwh * 0.85, Math.max(0, shiftKwh));
  const baseKwh = Math.max(0, dailyKwh - effShift);

  // Typical Australian residential profile for unshifted load: 32% peak, 40% shoulder, 28% off-peak
  const peakKwh = baseKwh * 0.32;
  const shoulderKwh = baseKwh * 0.40;
  const baseOffpeakKwh = baseKwh * 0.28;

  const peakRate = Number(plan.peak_c_kwh ?? plan.shoulder_c_kwh ?? 35);
  const shoulderRate = Number(plan.shoulder_c_kwh ?? peakRate);
  const offpeakRate = Number(plan.offpeak_c_kwh ?? shoulderRate);
  const spongeRate = plan.solar_sponge_c_kwh !== null && plan.solar_sponge_c_kwh !== undefined
    ? Number(plan.solar_sponge_c_kwh)
    : offpeakRate;

  const dailyUsageCents =
    peakKwh * peakRate +
    shoulderKwh * shoulderRate +
    baseOffpeakKwh * offpeakRate +
    effShift * spongeRate;

  return supplyAnnual + (dailyUsageCents / 100) * 365;
}

function computeFlatAnnualBill(usageCentsKwh, supplyCentsDay, dailyKwh) {
  return ((Number(supplyCentsDay || 0) + Number(usageCentsKwh || 0) * dailyKwh) / 100) * 365;
}

function renderElectricity() {
  const byDist = SAVE_STATE.billSavers?.electricity_tariffs?.by_distributor || {};
  const dist = byDist[SAVE_STATE.selectedDistributor];
  const kpiEl = document.getElementById("elec-kpi-strip");
  const tblEl = document.getElementById("elec-plans-table");
  const shiftNote = document.getElementById("elec-shift-summary");

  const dailyKwh = SAVE_STATE.dailyKwh;
  const effShift = Math.min(dailyKwh * 0.85, SAVE_STATE.shiftKwh);
  if (shiftNote) {
    shiftNote.textContent = `Shifting ${fmtNum(effShift, 1)} kWh/day (${fmtNum((effShift / dailyKwh) * 100, 0)}% of daily use) into midday solar-sponge or off-peak hours; remaining ${fmtNum(dailyKwh - effShift, 1)} kWh/day split across evening peak (32%), shoulder (40%), and off-peak (28%).`;
  }

  if (!SAVE_STATE.selectedDistributor) {
    SAVE_STATE.totals.elec = 0;
    if (kpiEl) kpiEl.innerHTML = "";
    if (tblEl) {
      tblEl.innerHTML = `
        <div class="notice-box">
          <strong>Select your electorate above (or tap ⌖) to see your electricity network's Solar Sharer and Time-of-Use plans.</strong>
          You can also choose any of the 15 Australian electricity distribution networks directly from the dropdown above.
        </div>
      `;
    }
    renderAemoChart("NSW1");
    updateSummaryBanner();
    return;
  }

  if (!dist || dist.market_type === "regulated" || !dist.flat_median_c_kwh) {
    SAVE_STATE.totals.elec = 0;
    if (kpiEl) kpiEl.innerHTML = "";
    if (tblEl) {
      tblEl.innerHTML = `
        <div class="notice-box warn">
          <strong>${escapeHtml(dist?.label || SAVE_STATE.selectedDistributor)} operates under regulated retail tariffs.</strong>
          ${escapeHtml(dist?.regulated_note || "Competitive CDR retail market offers are limited in this network.")}
        </div>
      `;
    }
    renderAemoChart(dist?.nem_region || null);
    updateSummaryBanner();
    return;
  }

  const flatMedianBill = computeFlatAnnualBill(dist.flat_median_c_kwh, dist.flat_supply_c_day, dailyKwh);
  const flatPlans = Array.isArray(dist.flat_plans) ? dist.flat_plans : [];
  const touPlans = Array.isArray(dist.tou_plans) ? dist.tou_plans : [];

  const flatScored = flatPlans.map((p) => ({
    ...p,
    estAnnual: computeFlatAnnualBill(p.usage_c_kwh, p.supply_c_day, dailyKwh),
  })).sort((a, b) => a.estAnnual - b.estAnnual);

  const touScored = touPlans.map((p) => ({
    ...p,
    estAnnual: computeTouAnnualBill(p, dailyKwh, effShift),
  })).sort((a, b) => a.estAnnual - b.estAnnual);

  const cheapestFlat = flatScored[0] || null;
  const bestTou = touScored[0] || null;
  const bestBill = bestTou ? Math.min(bestTou.estAnnual, cheapestFlat ? cheapestFlat.estAnnual : Infinity) : (cheapestFlat?.estAnnual ?? flatMedianBill);
  const annualSaving = Math.max(0, flatMedianBill - bestBill);
  SAVE_STATE.totals.elec = annualSaving;

  if (kpiEl) {
    kpiEl.innerHTML = `
      <div class="kpi-box">
        <div class="kpi-val">${fmtAud(Math.round(flatMedianBill))}/yr</div>
        <div class="kpi-lbl">Local Flat Median</div>
        <div class="kpi-sub">${fmtNum(dist.flat_median_c_kwh, 2)}c/kWh · ${fmtNum(dist.flat_supply_c_day, 1)}c/day</div>
      </div>
      <div class="kpi-box">
        <div class="kpi-val accent">${bestTou ? `${fmtAud(Math.round(bestTou.estAnnual))}/yr` : "—"}</div>
        <div class="kpi-lbl">Best Live ToU / Sponge</div>
        <div class="kpi-sub">${bestTou ? `${escapeHtml(bestTou.brand)} (${bestTou.solar_sponge_c_kwh != null ? `${fmtNum(bestTou.solar_sponge_c_kwh, 1)}c midday` : `${fmtNum(bestTou.offpeak_c_kwh, 1)}c off-peak`})` : "No ToU plan"}</div>
      </div>
      <div class="kpi-box">
        <div class="kpi-val good">${fmtAud(Math.round(annualSaving))}/yr</div>
        <div class="kpi-lbl">Estimated Saving</div>
        <div class="kpi-sub">${fmtAud(Math.round(annualSaving / 4))}/quarter vs. local flat median</div>
      </div>
    `;
  }

  const rows = [
    ...touScored.slice(0, 4).map((p) => ({ kind: "ToU / Sponge", ...p })),
    ...flatScored.slice(0, 2).map((p) => ({ kind: "Flat Rate", ...p })),
  ].sort((a, b) => a.estAnnual - b.estAnnual);

  if (tblEl) {
    tblEl.innerHTML = `
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Retailer &amp; Plan (${escapeHtml(dist.label)})</th>
              <th>Rates (c/kWh, GST incl.)</th>
              <th class="num">Est. Annual</th>
            </tr>
          </thead>
          <tbody>
            ${rows
              .map((p, i) => {
                const rateStr =
                  p.kind === "Flat Rate"
                    ? `Flat ${fmtNum(p.usage_c_kwh, 2)}c · Supply ${fmtNum(p.supply_c_day, 1)}c/d`
                    : `${p.solar_sponge_c_kwh != null ? `Midday ${fmtNum(p.solar_sponge_c_kwh, 1)}c` : `Off-peak ${fmtNum(p.offpeak_c_kwh, 1)}c`} · Peak ${fmtNum(p.peak_c_kwh, 1)}c · Supply ${fmtNum(p.supply_c_day, 1)}c/d`;
                return `
                  <tr class="${i === 0 ? "row-best" : ""}">
                    <td><strong>${escapeHtml(p.brand)}</strong><br/><span class="muted">${escapeHtml(p.plan_name)}</span></td>
                    <td><span class="badge ${p.solar_sponge_c_kwh === 0 ? "good" : ""}">${escapeHtml(p.kind)}</span><br/><span class="muted">${escapeHtml(rateStr)}</span></td>
                    <td class="num"><strong>${fmtAud(Math.round(p.estAnnual))}</strong></td>
                  </tr>
                `;
              })
              .join("")}
          </tbody>
        </table>
      </div>
    `;
  }

  renderAemoChart(dist.nem_region);
  updateSummaryBanner();
}

function renderAemoChart(nemRegion) {
  const aemo = SAVE_STATE.billSavers?.aemo_wholesale_24h;
  const reg = nemRegion ? aemo?.by_region?.[nemRegion] : null;
  const titleEl = document.getElementById("aemo-chart-title");
  const metaEl = document.getElementById("aemo-chart-meta");
  const chartEl = document.getElementById("aemo-bar-chart");
  const noteEl = document.getElementById("aemo-chart-note");

  if (!reg || !Array.isArray(reg.hourly_avg_mwh)) {
    if (titleEl) titleEl.textContent = "24-hour AEMO wholesale spot price curve (NEM regions only)";
    if (metaEl) metaEl.textContent = "WA and NT run separate grids outside the National Electricity Market";
    if (chartEl) chartEl.innerHTML = `<div class="muted" style="grid-column:1/-1;align-self:center;text-align:center">Select an NSW, QLD, VIC, SA, TAS, or ACT distributor to view live NEM wholesale curves.</div>`;
    if (noteEl) noteEl.textContent = "";
    return;
  }

  const hrs = reg.hourly_avg_mwh;
  const maxAbs = Math.max(100, ...hrs.map((v) => Math.abs(v)));
  if (titleEl) titleEl.textContent = `24-hour AEMO wholesale spot price curve (${nemRegion})`;
  if (metaEl) metaEl.textContent = `Averaged across ${escapeHtml((aemo.dates_averaged || []).join(", "))} (${fmtNum(reg.intervals_sampled)} intervals)`;

  if (chartEl) {
    chartEl.innerHTML = hrs
      .map((v, hr) => {
        const cls = v < 0 ? "neg" : (v < 40 ? "low" : (v < 95 ? "mid" : "peak"));
        const hPct = Math.max(6, Math.min(100, (Math.abs(v) / maxAbs) * 100));
        const hrLbl = hr % 3 === 0 ? `${String(hr).padStart(2, "0")}` : "";
        return `
          <div class="aemo-col" title="${String(hr).padStart(2, "0")}:00 average: ${v >= 0 ? "+" : ""}$${fmtNum(v, 2)}/MWh">
            <div class="aemo-bar ${cls}" style="height:${hPct.toFixed(1)}%"></div>
            <span class="aemo-hr">${hrLbl}</span>
          </div>
        `;
      })
      .join("");
  }

  if (noteEl) {
    noteEl.textContent = `${nemRegion} averaged ${reg.midday_avg_mwh >= 0 ? "+" : ""}$${fmtNum(reg.midday_avg_mwh, 2)}/MWh at midday (10:00 to 15:00) versus +$${fmtNum(reg.evening_peak_avg_mwh, 2)}/MWh in the evening peak (17:00 to 21:00), with ${reg.negative_price_hours_count} negative-price hours (${fmtNum(reg.negative_intervals_pct, 1)}% of 5-minute intervals below $0). Green bars = negative wholesale price hours.`;
  }
}

/* ==================== 2. MORTGAGE & SAVINGS LOYALTY TAX ==================== */
function monthlyRepayment(principal, annualRatePct, years) {
  if (principal <= 0 || years <= 0) return 0;
  const n = years * 12;
  const r = annualRatePct / 100 / 12;
  if (r <= 0) return principal / n;
  return (principal * (r * Math.pow(1 + r, n))) / (Math.pow(1 + r, n) - 1);
}

function renderBanking() {
  const br = SAVE_STATE.billSavers?.banking_rates;
  if (!br || !Array.isArray(br.lenders)) return;

  const bal = Math.max(0, Number(SAVE_STATE.mortBalance) || 0);
  const curRate = Math.max(0, Number(SAVE_STATE.mortRate) || 0);
  const yrs = Math.max(1, Math.min(30, Number(SAVE_STATE.mortYears) || 25));
  const savBal = Math.max(0, Number(SAVE_STATE.savBalance) || 0);
  const savRate = Math.max(0, Number(SAVE_STATE.savRate) || 0);

  const curMo = monthlyRepayment(bal, curRate, yrs);
  const lendersByMort = [...br.lenders]
    .filter((l) => l.best_oo_variable_pct != null)
    .sort((a, b) => a.best_oo_variable_pct - b.best_oo_variable_pct);
  const bestMort = lendersByMort[0];
  const bestMo = bestMort ? monthlyRepayment(bal, bestMort.best_oo_variable_pct, yrs) : curMo;
  const mortSaveMo = Math.max(0, curMo - bestMo);
  const mortSaveYr = mortSaveMo * 12;

  const lendersBySav = [...br.lenders]
    .filter((l) => l.best_savings_max_pct != null)
    .sort((a, b) => b.best_savings_max_pct - a.best_savings_max_pct);
  const bestSav = lendersBySav[0];
  const savBoostYr = bestSav ? Math.max(0, (savBal * (bestSav.best_savings_max_pct - savRate)) / 100) : 0;

  SAVE_STATE.totals.mortgage = mortSaveYr;
  SAVE_STATE.totals.savings = savBoostYr;

  const kpiEl = document.getElementById("mort-headline-kpis");
  if (kpiEl) {
    kpiEl.innerHTML = `
      <div class="kpi-box">
        <div class="kpi-val good">${fmtAud(Math.round(mortSaveYr))}/yr</div>
        <div class="kpi-lbl">Mortgage Refinance Saving</div>
        <div class="kpi-sub">${fmtAud(Math.round(mortSaveMo))}/mo vs. ${bestMort ? `${escapeHtml(bestMort.lender)} ${fmtNum(bestMort.best_oo_variable_pct, 2)}%` : "lowest CDR"}</div>
      </div>
      <div class="kpi-box">
        <div class="kpi-val good">${fmtAud(Math.round(savBoostYr))}/yr</div>
        <div class="kpi-lbl">Extra Cash Interest</div>
        <div class="kpi-sub">Up to ${bestSav ? `${fmtNum(bestSav.best_savings_max_pct, 2)}% (${escapeHtml(bestSav.lender)})` : "—"} vs. ${fmtNum(savRate, 2)}%</div>
      </div>
    `;
  }

  const mortTbl = document.getElementById("mort-lender-table");
  if (mortTbl) {
    mortTbl.innerHTML = `
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Lender &amp; Product (OO P&amp;I &le;80% LVR)</th>
              <th class="num">Rate</th>
              <th class="num">Saving / yr</th>
            </tr>
          </thead>
          <tbody>
            ${lendersByMort
              .map((l, i) => {
                const mo = monthlyRepayment(bal, l.best_oo_variable_pct, yrs);
                const diffYr = (curMo - mo) * 12;
                return `
                  <tr class="${i === 0 ? "row-best" : ""}">
                    <td><strong>${escapeHtml(l.lender)}</strong><br/><span class="muted">${escapeHtml(l.best_oo_product || "")}</span></td>
                    <td class="num"><strong>${fmtNum(l.best_oo_variable_pct, 2)}%</strong>${l.best_oo_comparison_pct ? `<br/><span class="muted">cmp ${fmtNum(l.best_oo_comparison_pct, 2)}%</span>` : ""}</td>
                    <td class="num">${diffYr > 0 ? `<strong style="color:var(--green)">+${fmtAud(Math.round(diffYr))}</strong>` : `<span class="muted">${fmtAud(Math.round(diffYr))}</span>`}</td>
                  </tr>
                `;
              })
              .join("")}
          </tbody>
        </table>
      </div>
    `;
  }

  const savTbl = document.getElementById("sav-lender-table");
  if (savTbl) {
    savTbl.innerHTML = `
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Savings Account</th>
              <th>Type</th>
              <th class="num">Max Rate</th>
              <th class="num">Extra / yr</th>
            </tr>
          </thead>
          <tbody>
            ${lendersBySav
              .slice(0, 6)
              .map((l) => {
                const isNoHoops = l.best_savings_rate_type === "ongoing_base" || (l.best_savings_base_pct >= 5.0);
                const extraYr = Math.max(0, (savBal * (l.best_savings_max_pct - savRate)) / 100);
                const typeLbl = isNoHoops
                  ? "Ongoing base (no hoops)"
                  : (l.best_savings_rate_type === "intro_total" ? "Introductory" : "Conditional bonus");
                return `
                  <tr class="${isNoHoops ? "row-best" : ""}">
                    <td><strong>${escapeHtml(l.lender)}</strong><br/><span class="muted">${escapeHtml(l.best_savings_product || "")}</span></td>
                    <td><span class="badge ${isNoHoops ? "good" : ""}">${typeLbl}</span></td>
                    <td class="num"><strong>${fmtNum(l.best_savings_max_pct, 2)}%</strong></td>
                    <td class="num"><strong style="color:var(--green)">+${fmtAud(Math.round(extraYr))}</strong></td>
                  </tr>
                `;
              })
              .join("")}
          </tbody>
        </table>
      </div>
    `;
  }

  updateSummaryBanner();
}

/* ==================== 3. FUEL, WHOLESALE MARGIN & EXCISE TRUTH ==================== */
function renderFuel() {
  const fe = SAVE_STATE.fuelExcise;
  if (!fe) return;
  const div = getSelectedDivision();
  const stAbbr = getSelectedStateAbbr();
  const fDiv = fe.by_division_key?.[SAVE_STATE.selectedDivKey];
  const litresWk = SAVE_STATE.fuelLitres;

  const headEl = document.getElementById("fuel-div-heading");
  const kpiEl = document.getElementById("fuel-div-kpis");
  const tblEl = document.getElementById("fuel-stations-table");
  if (headEl) {
    headEl.textContent = div
      ? `Cheapest local servos in ${div.division} (${stAbbr})`
      : "Cheapest local servos (select your electorate above)";
  }

  if (!div) {
    SAVE_STATE.totals.fuel = 0;
    const bwNat = fe.bowser_breakdown_national || {};
    if (kpiEl) {
      kpiEl.innerHTML = `
        <div class="kpi-box">
          <div class="kpi-val accent">${bwNat.observed_median_retail_ulp_cpl ? `${fmtNum(bwNat.observed_median_retail_ulp_cpl, 1)} c/L` : "199.9 c/L"}</div>
          <div class="kpi-lbl">National Median ULP</div>
          <div class="kpi-sub">4,739 live WA/QLD/NSW/ACT servos</div>
        </div>
        <div class="kpi-box">
          <div class="kpi-val">${bwNat.federal_excise_cpl ? `${fmtNum(bwNat.federal_excise_cpl, 1)} c/L` : "53.7 c/L"}</div>
          <div class="kpi-lbl">Federal Fuel Excise</div>
          <div class="kpi-sub">Indexed from 3 Aug 2026</div>
        </div>
        <div class="kpi-box">
          <div class="kpi-val">${bwNat.gross_retail_margin_ex_gst_cpl ? `+${fmtNum(bwNat.gross_retail_margin_ex_gst_cpl, 1)} c/L` : "+14.6 c/L"}</div>
          <div class="kpi-lbl">Median Margin Over TGP</div>
          <div class="kpi-sub">Retailer gross margin ex-GST</div>
        </div>
      `;
    }
    if (tblEl) {
      tblEl.innerHTML = `
        <div class="notice-box">
          <strong>Select your electorate above (or tap ⌖)</strong> to see cheapest local servos, your electricity network's Solar Sharer plans, and state rebates.
        </div>
      `;
    }
  } else if (fDiv && fDiv.station_data_available && Array.isArray(fDiv.cheapest_stations) && fDiv.cheapest_stations.length) {
    const spreadMinMed = Math.max(0, Number(fDiv.ulp_median_cpl || 0) - Number(fDiv.ulp_min_cpl || 0));
    const saveYr = (spreadMinMed / 100) * litresWk * 52;
    SAVE_STATE.totals.fuel = saveYr;

    if (kpiEl) {
      kpiEl.innerHTML = `
        <div class="kpi-box">
          <div class="kpi-val accent">${fmtNum(fDiv.ulp_min_cpl, 1)} c/L</div>
          <div class="kpi-lbl">Cheapest Local ULP</div>
          <div class="kpi-sub">Median ${fmtNum(fDiv.ulp_median_cpl, 1)} c/L (${fDiv.station_count} servos)</div>
        </div>
        <div class="kpi-box">
          <div class="kpi-val ${fDiv.ulp_margin_above_tgp_cpl > 18 ? "warn" : ""}">+${fmtNum(fDiv.ulp_margin_above_tgp_cpl, 1)} c/L</div>
          <div class="kpi-lbl">Median Margin Over TGP</div>
          <div class="kpi-sub">${stAbbr} wholesale TGP: ${fmtNum(fDiv.state_tgp_ulp_cpl, 1)} c/L</div>
        </div>
        <div class="kpi-box">
          <div class="kpi-val good">${fmtAud(Math.round(saveYr))}/yr</div>
          <div class="kpi-lbl">Cheapest vs. Median</div>
          <div class="kpi-sub">At ${litresWk} L/week (${fmtNum(spreadMinMed, 1)} c/L gap)</div>
        </div>
      `;
    }

    if (tblEl) {
      tblEl.innerHTML = `
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Station &amp; Suburb</th>
                <th class="num">ULP (c/L)</th>
                <th class="num">Over TGP</th>
              </tr>
            </thead>
            <tbody>
              ${fDiv.cheapest_stations
                .slice(0, 5)
                .map(
                  (s, i) => `
                <tr class="${i === 0 ? "row-best" : ""}">
                  <td><strong>${escapeHtml(s.name)}</strong><br/><span class="muted">${escapeHtml([s.brand, s.suburb, s.postcode].filter(Boolean).join(" · "))}</span></td>
                  <td class="num"><strong>${fmtNum(s.price_cpl, 1)}c</strong></td>
                  <td class="num">${s.margin_cpl != null ? `${s.margin_cpl >= 0 ? "+" : ""}${fmtNum(s.margin_cpl, 1)}c` : "—"}</td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      `;
    }
  } else {
    SAVE_STATE.totals.fuel = 0;
    const reb = SAVE_STATE.billSavers?.state_rebates?.[stAbbr]?.fuel_checker;
    if (kpiEl) {
      kpiEl.innerHTML = `
        <div class="kpi-box">
          <div class="kpi-val">${fDiv?.state_tgp_ulp_cpl ? `${fmtNum(fDiv.state_tgp_ulp_cpl, 1)} c/L` : "—"}</div>
          <div class="kpi-lbl">${stAbbr} Wholesale TGP (ULP)</div>
          <div class="kpi-sub">AIP Terminal Gate Price (incl. excise &amp; GST)</div>
        </div>
        <div class="kpi-box">
          <div class="kpi-val">${fDiv?.state_tgp_diesel_cpl ? `${fmtNum(fDiv.state_tgp_diesel_cpl, 1)} c/L` : "—"}</div>
          <div class="kpi-lbl">${stAbbr} Wholesale TGP (Diesel)</div>
          <div class="kpi-sub">Daily capital benchmark</div>
        </div>
        <div class="kpi-box">
          <div class="kpi-val">No open feed</div>
          <div class="kpi-lbl">Station API Status</div>
          <div class="kpi-sub">WA, QLD, NSW &amp; ACT publish open station data</div>
        </div>
      `;
    }
    if (tblEl) {
      tblEl.innerHTML = `
        <div class="notice-box warn">
          <strong>${escapeHtml(stAbbr)} does not yet publish an open station-level fuel CSV/API without registration.</strong>
          Compare prices against the ${stAbbr} wholesale Terminal Gate Price (${fDiv?.state_tgp_ulp_cpl ? `${fmtNum(fDiv.state_tgp_ulp_cpl, 1)} c/L` : "AIP TGP"}) using the official state portal${reb ? `: <a href="${escapeHtml(reb.url)}" target="_blank" rel="noopener">${escapeHtml(reb.name)} ↗</a>` : "."}
        </div>
      `;
    }
  }

  // Bowser Dollar Breakdown
  const bw = fe.bowser_breakdown_national || {};
  const bowserEl = document.getElementById("fuel-bowser-breakdown");
  if (bowserEl && bw.observed_median_retail_ulp_cpl) {
    const tot = Number(bw.observed_median_retail_ulp_cpl);
    const pct = (v) => ((Number(v || 0) / tot) * 100).toFixed(1);
    bowserEl.innerHTML = `
      <div class="bowser-bar" role="img" aria-label="Bowser breakdown of ${fmtNum(tot, 1)} cents per litre">
        <div class="bowser-seg-wholesale" style="width:${pct(bw.wholesale_ex_tax_cpl)}%"></div>
        <div class="bowser-seg-excise" style="width:${pct(bw.federal_excise_cpl)}%"></div>
        <div class="bowser-seg-gst" style="width:${pct(bw.gst_cpl)}%"></div>
        <div class="bowser-seg-margin" style="width:${pct(bw.gross_retail_margin_ex_gst_cpl)}%"></div>
      </div>
      <div class="bowser-legend">
        <div class="bowser-legend-item"><span class="swatch bowser-seg-wholesale"></span>Wholesale ex-tax: <strong>${fmtNum(bw.wholesale_ex_tax_cpl, 1)} c/L</strong> (${pct(bw.wholesale_ex_tax_cpl)}%)</div>
        <div class="bowser-legend-item"><span class="swatch bowser-seg-excise"></span>Federal excise: <strong>${fmtNum(bw.federal_excise_cpl, 1)} c/L</strong> (${pct(bw.federal_excise_cpl)}%)</div>
        <div class="bowser-legend-item"><span class="swatch bowser-seg-gst"></span>GST (10%): <strong>${fmtNum(bw.gst_cpl, 1)} c/L</strong> (${pct(bw.gst_cpl)}%)</div>
        <div class="bowser-legend-item"><span class="swatch bowser-seg-margin"></span>Gross retail margin: <strong>${fmtNum(bw.gross_retail_margin_ex_gst_cpl, 1)} c/L</strong> (${pct(bw.gross_retail_margin_ex_gst_cpl)}%)</div>
      </div>
      <p class="calc-note" style="margin-top:0">National median retail ULP: <strong>${fmtNum(tot, 1)} c/L</strong> (total tax share: <strong>${fmtNum(bw.total_tax_share_pct, 1)}%</strong>; excise indexed to ${fmtNum(bw.federal_excise_cpl, 1)} c/L from ${escapeHtml(bw.excise_effective_from || "3 Aug 2026")}).</p>
    `;
  }

  // Excise vs FTC vs Roads Running-Total Ledger (Part A ATO FY 2024-25 + Part B BITRE FY 2023-24)
  const ex = fe.excise_and_roads || {};
  const ato = ex.ato_fy2024_25_excise || {};
  const ftc = Array.isArray(ex.ato_fy2024_25_ftc_by_industry) ? ex.ato_fy2024_25_ftc_by_industry : [];
  const bitre = ex.bitre_fy2023_24_roads_reconciliation || {};
  const spend = bitre.expenditure_by_tier_aud_m || {};
  const taxes = bitre.taxes_and_charges_aud_m || {};
  const exEl = document.getElementById("fuel-excise-table");
  if (exEl && ato.gross_petroleum_excise_aud_m) {
    const findFtc = (needle) => ftc.find((x) => String(x.industry).toLowerCase().includes(needle));
    const miningM = Number(findFtc("mining")?.aud_m || 0);
    const transportM = Number(findFtc("transport")?.aud_m || 0);
    const agM = Number(findFtc("agriculture")?.aud_m || 0);
    const totalFtcM = Number(ato.total_ftc_paid_aud_m || 0);
    const otherFtcM = Math.max(0, totalFtcM - miningM - transportM - agM);
    const grossExciseM = Number(ato.gross_petroleum_excise_aud_m || 0);
    const netExciseM = Number(ato.net_petroleum_excise_retained_aud_m || (grossExciseM - totalFtcM));
    const rateCpl = ex.statutory_rates_2026_27?.petrol_diesel_excise_cpl ?? bw.federal_excise_cpl ?? 53.7;

    const netRoadExciseM = Number(taxes.commonwealth_net_road_petroleum_excise || 0);
    const cthSpendM = Number(spend.commonwealth || 0);
    const runAfterCthM = netRoadExciseM - cthSpendM;
    const regoM = Number(taxes.state_vehicle_registration_fees || 0);
    const stampM = Number(taxes.state_vehicle_stamp_duty || 0);
    const licParkM = Number(taxes.state_drivers_licence_fees || 0) + Number(taxes.state_parking_levies || 0);
    const pmvM = Number(taxes.commonwealth_pmv_customs_duty || 0);
    const otherTaxesM = regoM + stampM + licParkM + pmvM;
    const runAfterOtherTaxM = runAfterCthM + otherTaxesM;
    const stateSpendM = Number(spend.state_territory || 0);
    const runAfterStateM = runAfterOtherTaxM - stateSpendM;
    const localSpendM = Number(spend.local_government || 0);
    const runAfterLocalM = runAfterStateM - localSpendM;
    const tollsM = Number(taxes.road_tolls_public_and_private || 0);
    const runWithTollsM = runAfterLocalM + tollsM;

    const fmtSignedB = (m, forceSign = true) => {
      const b = Number(m || 0) / 1000;
      const sign = b < 0 ? "-" : (forceSign ? "+" : "");
      return `${sign}$${fmtNum(Math.abs(b), 2)}B`;
    };

    exEl.innerHTML = `
      <div class="table-wrap">
        <table class="data-table ledger-table">
          <thead>
            <tr>
              <th>Line item</th>
              <th class="num">Amount</th>
              <th class="num">Running total</th>
            </tr>
          </thead>
          <tbody>
            <tr class="ledger-group-row">
              <td colspan="3">Part A: Federal Fuel Excise Ledger (ATO FY 2024-25)</td>
            </tr>
            <tr>
              <td><strong>Gross petroleum excise collected</strong> (${fmtNum(rateCpl, 1)} c/L)<br/><span class="muted">Petrol $${fmtNum(ato.petrol_aud_m / 1000, 2)}B · Diesel $${fmtNum(ato.diesel_aud_m / 1000, 2)}B</span></td>
              <td class="num ledger-in">${fmtSignedB(grossExciseM)}</td>
              <td class="num">${fmtSignedB(grossExciseM, false)}</td>
            </tr>
            <tr class="ledger-subtotal">
              <td>Less: Fuel Tax Credits refunded (${fmtNum(ato.ftc_share_of_gross_pct, 1)}%)<br/><span class="muted" style="font-weight:400">Mining $${fmtNum(miningM / 1000, 2)}B, Transport $${fmtNum(transportM / 1000, 2)}B, Agriculture $${fmtNum(agM / 1000, 2)}B, Construction &amp; Other $${fmtNum(otherFtcM / 1000, 2)}B · Net enters Consolidated Revenue</span></td>
              <td class="num ledger-out">${fmtSignedB(-totalFtcM)}</td>
              <td class="num ledger-bal-pos">${fmtSignedB(netExciseM, false)}</td>
            </tr>
            <tr class="ledger-group-row">
              <td colspan="3">Part B: All-Government Road Taxes vs. Road Spend (BITRE Yearbook 2025, FY 2023-24)</td>
            </tr>
            <tr>
              <td><strong>Net road-related fuel excise</strong></td>
              <td class="num ledger-in">${fmtSignedB(netRoadExciseM)}</td>
              <td class="num">${fmtSignedB(netRoadExciseM)}</td>
            </tr>
            <tr class="ledger-subtotal">
              <td>Less: Commonwealth direct road spend<br/><span class="muted" style="font-weight:400">Federal excise surplus over direct Commonwealth road spend</span></td>
              <td class="num ledger-out">${fmtSignedB(-cthSpendM)}</td>
              <td class="num ledger-bal-pos">${fmtSignedB(runAfterCthM)}</td>
            </tr>
            <tr>
              <td>Plus: State rego ($${fmtNum(regoM / 1000, 2)}B), vehicle stamp duty ($${fmtNum(stampM / 1000, 2)}B), licences &amp; parking ($${fmtNum(licParkM / 1000, 2)}B), PMV customs ($${fmtNum(pmvM / 1000, 2)}B)</td>
              <td class="num ledger-in">${fmtSignedB(otherTaxesM)}</td>
              <td class="num">${fmtSignedB(runAfterOtherTaxM)}</td>
            </tr>
            <tr>
              <td>Less: State &amp; Territory road spend</td>
              <td class="num ledger-out">${fmtSignedB(-stateSpendM)}</td>
              <td class="num">${fmtSignedB(runAfterStateM)}</td>
            </tr>
            <tr class="ledger-subtotal">
              <td>Less: Local council road spend<br/><span class="muted" style="font-weight:400">All-government net shortfall (public road spend exceeds public road taxes)</span></td>
              <td class="num ledger-out">${fmtSignedB(-localSpendM)}</td>
              <td class="num ledger-bal-neg">${fmtSignedB(runAfterLocalM)}</td>
            </tr>
            <tr class="ledger-memo">
              <td>Memo: Private &amp; public road tolls collected separately</td>
              <td class="num">${fmtSignedB(tollsM)}</td>
              <td class="num">${fmtSignedB(runWithTollsM)} if included</td>
            </tr>
          </tbody>
        </table>
      </div>
    `;
  }

  updateSummaryBanner();
}

/* ==================== 4. NBN SPEED-FOR-DOLLAR CHECKER ==================== */
function renderBroadband() {
  const mba = SAVE_STATE.billSavers?.broadband_mba;
  if (!mba) return;
  const tier = SAVE_STATE.nbnTier;
  const tech = SAVE_STATE.nbnTech;
  const list = tier === "overall"
    ? (mba.by_rsp_fixed_line_overall || [])
    : (mba.by_tier?.[tier] || mba.by_rsp_fixed_line_overall || []);
  const sorted = [...list].sort((a, b) => Number(b.busy_hour_dl_pct || 0) - Number(a.busy_hour_dl_pct || 0));

  const warnEl = document.getElementById("nbn-tech-warning");
  const isHighTier = ["100_mbps", "250_mbps", "500_mbps", "750_mbps", "1000_mbps"].includes(tier);
  if (warnEl) {
    if (tech === "Fibre to the Node" && isHighTier) {
      warnEl.innerHTML = `<div class="notice-box warn"><strong>FTTN copper line warning:</strong> ACCC testing found <strong>10.7%</strong> of FTTN services are underperforming and copper lines often cap below 100 Mbps. Check your actual attainable line sync speed before paying for NBN 100 or higher, or check if your address qualifies for a free NBN FTTP fibre upgrade.</div>`;
    } else if (tech === "Fixed Wireless" && isHighTier) {
      warnEl.innerHTML = `<div class="notice-box warn"><strong>Fixed Wireless warning:</strong> ACCC testing measured Fixed Wireless at <strong>83.8%</strong> of plan speed during busy evening hours with <strong>17.0%</strong> underperforming services. Avoid overpaying for top-tier plans unless your local tower has confirmed capacity.</div>`;
    } else {
      warnEl.innerHTML = "";
    }
  }

  const tblEl = document.getElementById("nbn-isp-table");
  if (tblEl) {
    tblEl.innerHTML = `
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>ISP (Ranked by Evening Peak Download)</th>
              <th class="num">Busy-Hour DL %</th>
              <th class="num">Busy-Hour UL %</th>
              <th class="num">Latency</th>
              <th class="num">Underperforming</th>
              <th class="num">Tested Homes</th>
            </tr>
          </thead>
          <tbody>
            ${sorted
              .map((r, i) => {
                const uCls = Number(r.underperforming_pct) <= 3 ? "good" : (Number(r.underperforming_pct) >= 10 ? "bad" : "warn");
                return `
                  <tr class="${i === 0 ? "row-best" : ""}">
                    <td><strong>${escapeHtml(r.rsp)}</strong></td>
                    <td class="num"><strong>${fmtNum(r.busy_hour_dl_pct, 1)}%</strong></td>
                    <td class="num">${fmtNum(r.busy_hour_ul_pct, 1)}%</td>
                    <td class="num">${fmtNum(r.latency_ms, 1)} ms</td>
                    <td class="num"><span class="badge ${uCls}">${fmtNum(r.underperforming_pct, 1)}%</span></td>
                    <td class="num">${fmtNum(r.sample_count)}</td>
                  </tr>
                `;
              })
              .join("")}
          </tbody>
        </table>
      </div>
    `;
  }

  const techStrip = document.getElementById("nbn-tech-strip");
  if (techStrip && Array.isArray(mba.by_technology)) {
    techStrip.innerHTML = mba.by_technology
      .map((t) => {
        const isAct = t.technology === tech;
        return `
          <div class="tech-card ${isAct ? "active" : ""}">
            <strong>${escapeHtml(t.technology)}</strong>
            <div class="muted">Peak DL: <strong>${fmtNum(t.busy_hour_dl_pct, 1)}%</strong></div>
            <div class="muted">Latency: ${fmtNum(t.latency_ms, 1)} ms · Underperf: ${fmtNum(t.underperforming_pct, 1)}%</div>
          </div>
        `;
      })
      .join("");
  }
}

/* ==================== 5. INSURANCE PAYOUT RATIOS, POLICY FINDER & APRA TABLES ==================== */
function renderPrivateHealthFinder() {
  const ip = SAVE_STATE.insuranceProviders;
  const php = ip?.private_health_pricing;
  const kpiEl = document.getElementById("phi-finder-kpis");
  const tblEl = document.getElementById("phi-finder-table");
  const noteEl = document.getElementById("phi-finder-note");
  const metaEl = document.getElementById("phi-snapshot-meta");
  if (!php) return;

  if (metaEl) {
    metaEl.textContent = `PrivateHealth.gov.au snapshot: ${php.snapshot_date || "2026-12-01"} (${fmtNum(php.eligible_general_public_products || 16137)} open policies, ${php.open_insurers_count || 23} open funds)`;
  }

  const st = SAVE_STATE.phiState || "NSW";
  const hh = SAVE_STATE.phiHousehold || "Single";
  const tier = SAVE_STATE.phiTier || "Gold";
  const bucket = php.by_state?.[st]?.[hh]?.[tier];
  const hhLabel = hh === "SingleParent" ? "Single Parent" : hh;

  if (!bucket) {
    if (kpiEl) kpiEl.innerHTML = "";
    if (tblEl) tblEl.innerHTML = `<p class="muted">No open hospital policies found for ${escapeHtml(st)} ${escapeHtml(hhLabel)} ${escapeHtml(tier)}.</p>`;
    return;
  }

  if (kpiEl) {
    kpiEl.innerHTML = `
      <div class="kpi-box">
        <div class="kpi-val">${fmtAud(bucket.median_monthly_aud, 2)}/mo</div>
        <div class="kpi-lbl">${escapeHtml(st)} ${escapeHtml(hhLabel)} ${escapeHtml(tier)} Median</div>
        <div class="kpi-sub">${fmtNum(bucket.policy_count, 0)} open policies (range ${fmtAud(bucket.min_monthly_aud, 0)} to ${fmtAud(bucket.max_monthly_aud, 0)}/mo)</div>
      </div>
      <div class="kpi-box">
        <div class="kpi-val accent">${fmtAud(bucket.min_monthly_aud, 2)}/mo</div>
        <div class="kpi-lbl">Cheapest Open Policy</div>
        <div class="kpi-sub">${fmtAud(Math.round(bucket.min_monthly_aud * 12))}/yr pre-rebate base rate</div>
      </div>
      <div class="kpi-box">
        <div class="kpi-val good">${fmtAud(bucket.annual_spread_aud, 0)}/yr</div>
        <div class="kpi-lbl">Median vs. Cheapest Spread</div>
        <div class="kpi-sub">Before income-tested Australian Government rebate</div>
      </div>
    `;
  }

  const list = Array.isArray(bucket.cheapest_policies) ? bucket.cheapest_policies : [];
  if (tblEl) {
    tblEl.innerHTML = `
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Insurer</th>
              <th>Policy Name</th>
              <th class="num">Excess</th>
              <th class="num">Monthly</th>
              <th class="num">Annual</th>
              <th>Portal</th>
            </tr>
          </thead>
          <tbody>
            ${list
              .slice(0, 6)
              .map(
                (p, i) => `
              <tr class="${i === 0 ? "row-best" : ""}">
                <td><strong>${escapeHtml(p.insurer)}</strong>${p.is_not_for_profit ? `<br/><span class="badge good">Not-for-profit</span>` : ""}</td>
                <td>${escapeHtml(p.product_name)}</td>
                <td class="num">${p.excess_aud != null ? fmtAud(p.excess_aud, 0) : "$0"}</td>
                <td class="num"><strong>${fmtAud(p.monthly_aud, 2)}</strong></td>
                <td class="num">${fmtAud(p.annual_aud, 0)}</td>
                <td>${p.url ? `<a href="${escapeHtml(p.url)}" target="_blank" rel="noopener">Site ↗</a>` : "—"}</td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>
    `;
  }

  if (noteEl) {
    const actNote = (st === "ACT" || st === "NSW") && php.act_pricing_note ? ` ${php.act_pricing_note}` : "";
    noteEl.textContent = `${php.rebate_note || "Prices shown are pre-rebate base monthly rates (before the income-tested Australian Government Rebate, Lifetime Health Cover loading, or youth discounts)."}${actNote}`;
  }
}

function renderApraHealthFunds() {
  const phf = SAVE_STATE.insuranceProviders?.private_health_funds_apra;
  const sumEl = document.getElementById("phi-funds-summary");
  const tblEl = document.getElementById("phi-funds-table");
  if (!phf || !Array.isArray(phf.insurers)) return;

  const nfp = phf.summary_by_fund_type?.not_for_profit;
  const fp = phf.summary_by_fund_type?.for_profit;
  if (sumEl && nfp && fp) {
    sumEl.textContent = `Weighted average payout: Not-for-profit ${fmtNum(nfp.weighted_payout_ratio_pct, 1)}% vs. For-profit ${fmtNum(fp.weighted_payout_ratio_pct, 1)}% (${phf.reporting_period || "FY 2024-25"})`;
  }

  const access = SAVE_STATE.phiFundAccess || "Open";
  const sortKey = SAVE_STATE.phiFundSort || "payout_ratio_pct";
  const asc = sortKey === "management_expense_ratio_pct";
  const filtered = phf.insurers.filter((x) => access === "All" || x.membership_access === access);
  const sorted = [...filtered].sort((a, b) => {
    const av = Number(a[sortKey] ?? (asc ? 999 : -999));
    const bv = Number(b[sortKey] ?? (asc ? 999 : -999));
    return asc ? av - bv : bv - av;
  });

  if (tblEl) {
    tblEl.innerHTML = `
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Health Fund (${sorted.length})</th>
              <th>Type &amp; Access</th>
              <th class="num">Overall Payout</th>
              <th class="num">Hospital</th>
              <th class="num">Extras</th>
              <th class="num">Mgmt Expense</th>
              <th class="num">Share</th>
            </tr>
          </thead>
          <tbody>
            ${sorted
              .map(
                (f, i) => `
              <tr class="${i < 3 ? "row-best" : ""}">
                <td><strong>${escapeHtml(f.insurer)}</strong></td>
                <td><span class="badge ${f.is_not_for_profit ? "good" : ""}">${escapeHtml(f.fund_type)}</span> <span class="badge">${escapeHtml(f.membership_access)}</span></td>
                <td class="num"><strong>${fmtNum(f.payout_ratio_pct, 1)}%</strong></td>
                <td class="num">${f.hospital_payout_ratio_pct != null ? `${fmtNum(f.hospital_payout_ratio_pct, 1)}%` : "—"}</td>
                <td class="num">${f.extras_payout_ratio_pct != null ? `${fmtNum(f.extras_payout_ratio_pct, 1)}%` : "—"}</td>
                <td class="num">${f.management_expense_ratio_pct != null ? `${fmtNum(f.management_expense_ratio_pct, 1)}%` : "—"}</td>
                <td class="num">${f.market_share_revenue_pct != null ? `${fmtNum(f.market_share_revenue_pct, 1)}%` : "—"}</td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>
    `;
  }
}

function renderApraLifeInsurers() {
  const li = SAVE_STATE.insuranceProviders?.life_insurers_apra;
  const kpiEl = document.getElementById("life-headline-strip");
  const tblEl = document.getElementById("life-insurers-table");
  const metaEl = document.getElementById("life-period-meta");
  if (!li || !li.by_channel) return;

  if (metaEl && li.reporting_period) {
    metaEl.textContent = `APRA Life Insurance Claims & Disputes (${li.reporting_period})`;
  }

  const chKey = SAVE_STATE.lifeChannel || "group_super";
  const covKey = SAVE_STATE.lifeCover || "TPD";
  const chLabels = {
    group_super: "Group Super",
    individual_advised: "Individual Advised",
    individual_non_advised: "Direct Non-Advised",
  };
  const covLabels = { Death: "Death", TPD: "TPD", DII: "Income Protection" };

  const cur = li.by_channel?.[chKey]?.by_cover?.[covKey];
  const grpRef = li.by_channel?.group_super?.by_cover?.[covKey]?.industry_total;
  const dirRef = li.by_channel?.individual_non_advised?.by_cover?.[covKey]?.industry_total;
  const ind = cur?.industry_total;

  if (kpiEl && ind) {
    kpiEl.innerHTML = `
      <div class="kpi-box">
        <div class="kpi-val ${ind.admitted_pct >= 90 ? "good" : ind.admitted_pct < 80 ? "bad" : "warn"}">${fmtNum(ind.admitted_pct, 1)}%</div>
        <div class="kpi-lbl">${escapeHtml(chLabels[chKey])} ${escapeHtml(covLabels[covKey])} Admitted</div>
        <div class="kpi-sub">${fmtNum(ind.finalised_claims, 0)} finalised claims (Group Super: ${fmtNum(grpRef?.admitted_pct, 1)}% vs. Direct: ${fmtNum(dirRef?.admitted_pct, 1)}%)</div>
      </div>
      <div class="kpi-box">
        <div class="kpi-val">${ind.avg_decision_days != null ? `${fmtNum(ind.avg_decision_days, 0)} days` : "—"}</div>
        <div class="kpi-lbl">Average Decision Time</div>
        <div class="kpi-sub">Group Super: ${fmtNum(grpRef?.avg_decision_days, 0)}d vs. Direct: ${fmtNum(dirRef?.avg_decision_days, 0)}d</div>
      </div>
      <div class="kpi-box">
        <div class="kpi-val ${ind.dispute_rate_per_100k > 50 ? "bad" : ""}">${ind.dispute_rate_per_100k != null ? `${fmtNum(ind.dispute_rate_per_100k, 1)} / 100k` : "—"}</div>
        <div class="kpi-lbl">Disputes per 100k Lives</div>
        <div class="kpi-sub">${fmtNum(ind.disputes_lodged, 0)} disputes lodged</div>
      </div>
    `;
  }

  const rows = Array.isArray(cur?.insurers) ? [...cur.insurers].sort((a, b) => Number(b.admitted_pct ?? -1) - Number(a.admitted_pct ?? -1)) : [];
  if (tblEl) {
    tblEl.innerHTML = rows.length
      ? `
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Life Insurer</th>
                <th class="num">Claims Admitted</th>
                <th class="num">Avg Decision</th>
                <th class="num">Disputes / 100k</th>
                <th class="num">Finalised Claims</th>
              </tr>
            </thead>
            <tbody>
              ${rows
                .map(
                  (r, i) => `
                <tr class="${i === 0 ? "row-best" : ""}">
                  <td><strong>${escapeHtml(r.insurer)}</strong><br/><span class="muted">${escapeHtml(r.legal_name || "")}</span></td>
                  <td class="num"><strong>${r.admitted_pct != null ? `${fmtNum(r.admitted_pct, 1)}%` : "—"}</strong></td>
                  <td class="num">${r.avg_decision_days != null ? `${fmtNum(r.avg_decision_days, 0)} days` : "—"}</td>
                  <td class="num">${r.dispute_rate_per_100k != null ? fmtNum(r.dispute_rate_per_100k, 1) : "—"}</td>
                  <td class="num">${fmtNum(r.finalised_claims, 0)}</td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      `
      : `<p class="muted">No insurer-level records available for this channel and cover type.</p>`;
  }
}

function renderInsurance() {
  const ins = SAVE_STATE.insurance;
  if (ins) {
    const stAbbr = getSelectedStateAbbr();
    const cpiRow = (stAbbr && ins.cpi_insurance?.by_state?.[stAbbr]) || ins.cpi_insurance?.by_state?.AUS;
    const homeSt = stAbbr ? ins.general_insurance?.by_class?.home_and_contents?.by_state?.[stAbbr] : null;
    const natHomeRatio = ins.general_insurance?.by_class?.home_and_contents?.claims_payout_ratio_pct ?? 67.2;

    const headEl = document.getElementById("ins-state-heading");
    if (headEl) {
      headEl.textContent = stAbbr
        ? `${stAbbr} insurance inflation vs. All 8 Capitals (2021 to 2026 Q3)`
        : "Australian insurance inflation (All 8 Capitals, 2021 to 2026 Q3)";
    }

    const kpiEl = document.getElementById("ins-state-kpis");
    if (kpiEl && cpiRow) {
      const scopeLbl = stAbbr || "AUS";
      kpiEl.innerHTML = `
        <div class="kpi-box">
          <div class="kpi-val bad">+${fmtNum(cpiRow.insurance_5y_pct, 1)}%</div>
          <div class="kpi-lbl">${scopeLbl} Insurance CPI (5y)</div>
          <div class="kpi-sub">1y change: +${fmtNum(cpiRow.insurance_1y_pct, 1)}%</div>
        </div>
        <div class="kpi-box">
          <div class="kpi-val warn">+${fmtNum(cpiRow.insurance_vs_wage_gap_pp, 1)} pp</div>
          <div class="kpi-lbl">Faster Than Wages</div>
          <div class="kpi-sub">${scopeLbl} WPI 5y: +${fmtNum(cpiRow.wpi_5y_pct, 1)}%</div>
        </div>
        <div class="kpi-box">
          <div class="kpi-val ${homeSt && homeSt.claims_payout_ratio_pct < 50 ? "warn" : "accent"}">${homeSt ? `${fmtNum(homeSt.claims_payout_ratio_pct, 1)}%` : `${fmtNum(natHomeRatio, 1)}%`}</div>
          <div class="kpi-lbl">${stAbbr ? `${stAbbr} Home Claims Ratio` : "National Home Claims Ratio"}</div>
          <div class="kpi-sub">${stAbbr ? `National Home average: ${fmtNum(natHomeRatio, 1)}%` : "QLD 133.2% vs. NSW 42.1%"}</div>
        </div>
      `;
    }

    const stTbl = document.getElementById("ins-state-table");
    if (stTbl && ins.cpi_insurance?.by_state) {
      const order = ["SA", "QLD", "VIC", "NSW", "TAS", "WA", "NT", "ACT"];
      const homeBySt = ins.general_insurance?.by_class?.home_and_contents?.by_state || {};
      stTbl.innerHTML = `
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>State / Capital</th>
                <th class="num">5y Insurance CPI</th>
                <th class="num">Home Payout Ratio</th>
              </tr>
            </thead>
            <tbody>
              ${order
                .filter((k) => ins.cpi_insurance.by_state[k])
                .map((k) => {
                  const row = ins.cpi_insurance.by_state[k];
                  const h = homeBySt[k];
                  return `
                    <tr class="${stAbbr && k === stAbbr ? "row-best" : ""}">
                      <td><strong>${escapeHtml(k)}</strong> <span class="muted">(${escapeHtml(row.capital_city)})</span></td>
                      <td class="num"><strong>+${fmtNum(row.insurance_5y_pct, 1)}%</strong></td>
                      <td class="num">${h ? `${fmtNum(h.claims_payout_ratio_pct, 1)}%` : "—"}</td>
                    </tr>
                  `;
                })
                .join("")}
            </tbody>
          </table>
        </div>
      `;
    }

    const gi = ins.general_insurance?.by_class || {};
    const phi = ins.private_health_insurance?.performance_4q || {};
    const life = ins.life_insurance?.claims_paid_ratios_jun2026_pct || {};
    const bars = [
      { lbl: "CTP Motor", sub: "Compulsory third party", val: gi.ctp_motor?.claims_payout_ratio_pct ?? 93.8, col: "#15803d" },
      { lbl: "Health Hospital", sub: "Private health (APRA)", val: phi.hospital_payout_ratio_pct ?? 85.8, col: "#0f5c52" },
      { lbl: "Group Super Life (TPD)", sub: "Through super fund", val: life["Group Super"]?.TPD ?? 84.7, col: "#0f766e" },
      { lbl: "Group Super Life (Death)", sub: "Through super fund", val: life["Group Super"]?.Death ?? 75.0, col: "#0284c7" },
      { lbl: "Domestic Motor (Car)", sub: "Comprehensive / third party", val: gi.domestic_motor?.claims_payout_ratio_pct ?? 68.9, col: "#0284c7" },
      { lbl: "Home & Contents", sub: stAbbr ? `AUS avg (${stAbbr}: ${homeSt ? fmtNum(homeSt.claims_payout_ratio_pct, 1) + "%" : "—"})` : "AUS average across all states", val: natHomeRatio, col: "#d97706" },
      { lbl: "Direct Retail Life (Death)", sub: "Non-advised direct", val: life["Individual Non-Advised"]?.Death ?? 41.7, col: "#b45309" },
      { lbl: "Direct Funeral Cover", sub: "Non-advised direct", val: life["Individual Non-Advised"]?.Funeral ?? 37.6, col: "#b91c1c" },
      { lbl: "Direct Accident Cover", sub: "Non-advised direct", val: life["Individual Non-Advised"]?.Accident ?? 18.1, col: "#b91c1c" },
      { lbl: "Lenders Mortgage (LMI)", sub: "Protects the bank, not buyer", val: gi.lenders_mortgage?.claims_payout_ratio_pct ?? 12.3, col: "#991b1b" },
    ];

    const barEl = document.getElementById("ins-payout-bars");
    if (barEl) {
      barEl.innerHTML = bars
        .map(
          (b) => `
        <div class="payout-row">
          <div class="payout-lbl">${escapeHtml(b.lbl)}<span class="payout-sub">${escapeHtml(b.sub)}</span></div>
          <div class="payout-track"><div class="payout-fill" style="width:${Math.min(100, b.val).toFixed(1)}%;background:${b.col}"></div></div>
          <div class="payout-num">${fmtNum(b.val, 1)}c</div>
        </div>`
        )
        .join("");
    }
  }

  renderPrivateHealthFinder();
  renderApraHealthFunds();
  renderApraLifeInsurers();
}

/* ==================== 6. FOOD INFLATION (ALL 8 CAPITALS) & STATE REBATES ==================== */
function renderFoodAndRebates() {
  const food = SAVE_STATE.foodPrices;
  const rebates = SAVE_STATE.billSavers?.state_rebates;
  const stAbbr = getSelectedStateAbbr();

  const fHead = document.getElementById("food-state-heading");
  if (fHead) {
    fHead.textContent = stAbbr
      ? `${stAbbr} grocery inflation vs. All 8 Capitals & farm-gate prices`
      : "Australian grocery inflation (All 8 Capitals) & farm-gate prices";
  }

  if (food) {
    const fRow = (stAbbr && food.by_state?.[stAbbr]) || food.by_state?.AUS;
    const scopeLbl = stAbbr || "AUS";
    const fKpis = document.getElementById("food-kpis");
    if (fKpis && fRow) {
      fKpis.innerHTML = `
        <div class="kpi-box">
          <div class="kpi-val warn">+${fmtNum(fRow.food_overall_5y_pct, 1)}%</div>
          <div class="kpi-lbl">${scopeLbl} Food CPI (5y)</div>
          <div class="kpi-sub">1y change: +${fmtNum(fRow.food_overall_1y_pct, 1)}%</div>
        </div>
        <div class="kpi-box">
          <div class="kpi-val bad">+${fmtNum(fRow.food_vs_wage_gap_pp, 1)} pp</div>
          <div class="kpi-lbl">Above ${scopeLbl} Wages</div>
          <div class="kpi-sub">WPI 5y: +${fmtNum(fRow.wpi_5y_pct, 1)}%</div>
        </div>
        <div class="kpi-box">
          <div class="kpi-val warn">+${fmtNum(food.regional_remote_basket?.nt_average?.remote_vs_supermarket_hfb_pct ?? 40.4, 1)}%</div>
          <div class="kpi-lbl">NT Remote Basket Gap</div>
          <div class="kpi-sub">$1,017 remote vs. $724 urban</div>
        </div>
      `;
    }

    const capEl = document.getElementById("food-capitals-table");
    if (capEl && food.by_state) {
      const capOrder = ["QLD", "SA", "WA", "NSW", "TAS", "VIC", "NT", "ACT"];
      const capRows = capOrder
        .filter((k) => food.by_state[k])
        .map((k) => ({ code: k, ...food.by_state[k] }))
        .sort((a, b) => Number(b.food_overall_5y_pct || 0) - Number(a.food_overall_5y_pct || 0));
      const maxPct = Math.max(30, ...capRows.map((r) => Number(r.food_overall_5y_pct || 0)));

      capEl.innerHTML = `
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>All 8 Capitals (5y Food CPI vs. Wages)</th>
                <th class="num">5y Food CPI</th>
                <th class="num">Gap Over Wages</th>
              </tr>
            </thead>
            <tbody>
              ${capRows
                .map((r) => {
                  const w = Math.min(100, (Number(r.food_overall_5y_pct || 0) / maxPct) * 100);
                  return `
                    <tr class="${stAbbr && r.code === stAbbr ? "row-best" : ""}">
                      <td><strong>${escapeHtml(r.code)}</strong> <span class="muted">(${escapeHtml(r.capital_city)})</span></td>
                      <td class="num">
                        <div class="mini-bar-cell">
                          <div class="mini-bar-track"><div class="mini-bar-fill" style="width:${w.toFixed(1)}%"></div></div>
                          <strong>+${fmtNum(r.food_overall_5y_pct, 1)}%</strong>
                        </div>
                      </td>
                      <td class="num"><strong>+${fmtNum(r.food_vs_wage_gap_pp, 1)} pp</strong></td>
                    </tr>
                  `;
                })
                .join("")}
            </tbody>
          </table>
        </div>
      `;
    }

    const comms = food.farm_gate_vs_retail?.commodities || [];
    const fTbl = document.getElementById("food-farm-table");
    if (fTbl && comms.length) {
      fTbl.innerHTML = `
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>ABARES Farm-Gate vs. Retail Shelf (4 yrs)</th>
                <th class="num">Farm-Gate</th>
                <th class="num">Retail CPI</th>
              </tr>
            </thead>
            <tbody>
              ${comms
                .map(
                  (c) => `
                <tr>
                  <td><strong>${escapeHtml(c.farm_commodity)}</strong> vs. ${escapeHtml(c.retail_cpi_label)}</td>
                  <td class="num" style="color:${c.farm_4y_pct < 0 ? "var(--green)" : "var(--text)"}"><strong>${c.farm_4y_pct >= 0 ? "+" : ""}${fmtNum(c.farm_4y_pct, 1)}%</strong></td>
                  <td class="num" style="color:var(--red)"><strong>${c.retail_4y_pct >= 0 ? "+" : ""}${fmtNum(c.retail_4y_pct, 1)}%</strong></td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      `;
    }

    const remNote = document.getElementById("food-remote-note");
    if (remNote && food.transparency_gap) {
      remNote.textContent = `Data gap: ${food.transparency_gap.headline}. Unlike fuel, electricity, and banking, major supermarkets do not publish an open unit-pricing API.`;
    }
  }

  const rHead = document.getElementById("rebates-state-heading");
  if (rHead) {
    rHead.textContent = stAbbr
      ? `Official ${stAbbr} & national rebates, fare caps & PBS scripts`
      : "Official national rebates, PBS scripts & state portals";
  }

  const rList = document.getElementById("rebates-list");
  if (rList && rebates) {
    const stObj = stAbbr ? (rebates[stAbbr] || {}) : {};
    const nat = rebates.national || {};
    const cards = [];

    if (!stAbbr) {
      cards.push({
        title: "Select your electorate above (or tap ⌖) for state rebates & fare caps",
        body: "State energy rebates, concessions portals, public transport fare caps, and state fuel price checkers will appear here once you select your federal electorate.",
        url: null,
        linkText: "",
      });
    } else {
      if (stObj.concessions_finder) {
        cards.push({
          title: `${stAbbr} Concessions & Rebates Finder`,
          body: stObj.energy_rebates || "Check energy rebates, rates concessions, and cost-of-living payments.",
          url: stObj.concessions_finder.url,
          linkText: `${stObj.concessions_finder.name} ↗`,
        });
      }
      if (stObj.public_transport_cap) {
        cards.push({
          title: `${stAbbr} Public Transport Fare Cap`,
          body: stObj.public_transport_cap,
          url: stObj.concessions_finder?.url || null,
          linkText: "Official state concessions portal ↗",
        });
      }
      if (stObj.fuel_checker) {
        cards.push({
          title: `${stAbbr} Official Fuel Price Checker`,
          body: "Compare live station prices against wholesale terminal prices before filling up.",
          url: stObj.fuel_checker.url,
          linkText: `${stObj.fuel_checker.name} ↗`,
        });
      }
    }
    for (const ec of nat.energy_comparison || []) {
      cards.push({
        title: ec.name,
        body: ec.note,
        url: ec.url,
        linkText: "Compare electricity & gas plans ↗",
      });
    }
    if (nat.pbs_medicines) {
      cards.push({
        title: nat.pbs_medicines.name || "PBS 60-Day Prescriptions",
        body: nat.pbs_medicines.note || "Ask your GP whether your regular PBS medicines qualify for 60-day dispensing (halving annual dispensing co-payments).",
        url: nat.pbs_medicines.url,
        linkText: "Check PBS 60-day eligible medicines ↗",
      });
    }
    if (nat.private_health) {
      cards.push({
        title: nat.private_health.name,
        body: nat.private_health.note,
        url: nat.private_health.url,
        linkText: "Compare all registered health policies ↗",
      });
    }

    rList.innerHTML = cards
      .map(
        (c) => `
      <div class="rebate-card">
        <strong>${escapeHtml(c.title)}</strong>
        <p>${escapeHtml(c.body)}</p>
        ${c.url ? `<a href="${escapeHtml(c.url)}" target="_blank" rel="noopener">${escapeHtml(c.linkText)}</a>` : ""}
      </div>`
      )
      .join("");
  }
}

function renderAllCalculators() {
  renderElectricity();
  renderBanking();
  renderFuel();
  renderBroadband();
  renderInsurance();
  renderFoodAndRebates();
}

function populateSelectors() {
  const divSel = document.getElementById("save-division-select");
  const distSel = document.getElementById("save-distributor-select");
  const phiStSel = document.getElementById("phi-state-select");

  if (divSel && SAVE_STATE.divisions?.divisions) {
    const sorted = Object.values(SAVE_STATE.divisions.divisions).sort((a, b) =>
      a.division.localeCompare(b.division)
    );
    divSel.innerHTML = [
      `<option value="">Select your federal electorate (150 divisions)</option>`,
      ...sorted.map((d) => {
        const st = STATE_ABBR_BY_NAME[String(d.state || "").toLowerCase()] || d.state;
        return `<option value="${escapeHtml(d.key)}">${escapeHtml(d.division)} (${escapeHtml(st)})</option>`;
      }),
    ].join("");
    divSel.value = SAVE_STATE.selectedDivKey || "";
  }

  if (distSel && SAVE_STATE.billSavers?.electricity_tariffs?.by_distributor) {
    const dists = Object.values(SAVE_STATE.billSavers.electricity_tariffs.by_distributor);
    distSel.innerHTML = [
      `<option value="">Select an electricity network (15 zones)</option>`,
      ...dists.map((d) => `<option value="${escapeHtml(d.distributor)}">${escapeHtml(d.label)}</option>`),
    ].join("");
    distSel.value = SAVE_STATE.selectedDistributor || "";
  }

  if (phiStSel) {
    phiStSel.value = SAVE_STATE.phiState || "NSW";
  }
  updateLocateControlsUI();
}

function applyDivisionSelection(divKey, opts = {}) {
  const validKey = divKey && SAVE_STATE.divisions?.divisions?.[divKey] ? divKey : null;
  SAVE_STATE.selectedDivKey = validKey;

  const divSel = document.getElementById("save-division-select");
  if (divSel) divSel.value = validKey || "";

  const stAbbr = getSelectedStateAbbr();
  if (validKey && stAbbr) {
    SAVE_STATE.selectedDistributor = defaultDistributorForDivision(validKey, stAbbr);
    SAVE_STATE.phiState = stAbbr;
  } else {
    SAVE_STATE.selectedDistributor = "";
    SAVE_STATE.phiState = "NSW";
  }

  const distSel = document.getElementById("save-distributor-select");
  if (distSel) distSel.value = SAVE_STATE.selectedDistributor;
  const phiStSel = document.getElementById("phi-state-select");
  if (phiStSel) phiStSel.value = SAVE_STATE.phiState;

  if (opts.persist !== false) {
    writeSavedDivisionKey(validKey);
  }
  if (opts.syncUrl !== false) {
    const params = new URLSearchParams(window.location.search);
    if (validKey) {
      params.set("div", validKey);
    } else {
      params.delete("div");
      params.delete("division");
    }
    const qs = params.toString();
    history.replaceState(null, "", `/save${qs ? `?${qs}` : ""}${window.location.hash}`);
  }
  renderAllCalculators();
}

async function handleOnDeviceLocate() {
  const btn = document.getElementById("save-locate-btn");
  if (!navigator?.geolocation?.getCurrentPosition) {
    setLocateStatus("Geolocation is unavailable in this browser. Pick your electorate manually above.", "error");
    return;
  }
  if (btn) btn.disabled = true;
  setLocateStatus("Matching your electorate on this device...", "default");

  navigator.geolocation.getCurrentPosition(
    async (pos) => {
      try {
        const lat = Number(pos?.coords?.latitude);
        const lon = Number(pos?.coords?.longitude);
        if (!SAVE_STATE.geojsonCache) {
          // Fetch static public boundaries only: ZERO coordinates ever sent to the server
          SAVE_STATE.geojsonCache = await fetch("/data/electorates.geojson").then((r) => (r.ok ? r.json() : null));
        }
        const key = findDivisionKeyForCoords(lat, lon, SAVE_STATE.geojsonCache);
        if (!key || !SAVE_STATE.divisions?.divisions?.[key]) {
          setLocateStatus("Could not match an Australian federal electorate for those coordinates. Pick manually above.", "error");
          return;
        }
        applyDivisionSelection(key, { persist: true, syncUrl: true });
        const d = getSelectedDivision();
        const st = getSelectedStateAbbr();
        setLocateStatus(
          `Matched ${d?.division || key} (${st || ""}) on your device. Your location never leaves your browser and is never sent to our server.`,
          "matched"
        );
      } catch (_err) {
        setLocateStatus("Could not load electorate boundaries for on-device lookup. Pick your electorate manually above.", "error");
      } finally {
        if (btn) btn.disabled = false;
      }
    },
    (err) => {
      if (btn) btn.disabled = false;
      const msg = err?.code === 1
        ? "Location permission denied. Pick your electorate manually above."
        : "Could not read device location. Pick your electorate manually above.";
      setLocateStatus(msg, "error");
    },
    { enableHighAccuracy: false, timeout: 10000, maximumAge: 300000 }
  );
}

function bindEvents() {
  document.getElementById("save-division-select")?.addEventListener("change", (e) => {
    const val = e.target.value || null;
    applyDivisionSelection(val, { persist: true, syncUrl: true });
    if (val) {
      const d = getSelectedDivision();
      setLocateStatus(`Saved ${d?.division || val} on this device (localStorage only, no cookies or tracking).`, "matched");
    } else {
      setLocateStatus("Cleared saved electorate. Showing national All 8 Capitals benchmarks.", "default");
    }
  });

  document.getElementById("save-locate-btn")?.addEventListener("click", handleOnDeviceLocate);

  document.getElementById("save-clear-btn")?.addEventListener("click", () => {
    applyDivisionSelection(null, { persist: true, syncUrl: true });
    setLocateStatus("Cleared saved electorate. Showing national All 8 Capitals benchmarks.", "default");
  });

  document.getElementById("save-distributor-select")?.addEventListener("change", (e) => {
    SAVE_STATE.selectedDistributor = e.target.value;
    renderElectricity();
  });

  document.querySelectorAll("#elec-presets [data-kwh]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const kwh = Number(btn.dataset.kwh);
      SAVE_STATE.dailyKwh = kwh;
      document.querySelectorAll("#elec-presets [data-kwh]").forEach((b) => b.classList.toggle("active", b === btn));
      const rng = document.getElementById("elec-daily-kwh");
      if (rng) rng.value = String(kwh);
      const valEl = document.getElementById("elec-daily-kwh-val");
      if (valEl) valEl.textContent = `${fmtNum(kwh, 1)} kWh/d`;
      renderElectricity();
    });
  });

  document.getElementById("elec-daily-kwh")?.addEventListener("input", (e) => {
    SAVE_STATE.dailyKwh = Number(e.target.value);
    const valEl = document.getElementById("elec-daily-kwh-val");
    if (valEl) valEl.textContent = `${fmtNum(SAVE_STATE.dailyKwh, 1)} kWh/d`;
    document.querySelectorAll("#elec-presets [data-kwh]").forEach((b) => b.classList.remove("active"));
    renderElectricity();
  });

  const recalcShift = () => {
    let sum = 0;
    document.querySelectorAll("#elec-shift-loads input[type='checkbox']").forEach((cb) => {
      if (cb.checked) sum += Number(cb.dataset.shiftKwh || 0);
    });
    SAVE_STATE.shiftKwh = sum;
    renderElectricity();
  };
  document.querySelectorAll("#elec-shift-loads input[type='checkbox']").forEach((cb) => {
    cb.addEventListener("change", recalcShift);
  });

  document.getElementById("mort-balance")?.addEventListener("input", (e) => {
    SAVE_STATE.mortBalance = Number(e.target.value || 0);
    renderBanking();
  });
  document.getElementById("mort-rate")?.addEventListener("input", (e) => {
    SAVE_STATE.mortRate = Number(e.target.value || 0);
    renderBanking();
  });
  document.getElementById("mort-years")?.addEventListener("input", (e) => {
    SAVE_STATE.mortYears = Number(e.target.value || 25);
    renderBanking();
  });
  document.getElementById("sav-balance")?.addEventListener("input", (e) => {
    SAVE_STATE.savBalance = Number(e.target.value || 0);
    renderBanking();
  });
  document.getElementById("sav-rate")?.addEventListener("input", (e) => {
    SAVE_STATE.savRate = Number(e.target.value || 0);
    const el = document.getElementById("sav-rate-val");
    if (el) el.textContent = `${fmtNum(SAVE_STATE.savRate, 2)}%`;
    renderBanking();
  });

  document.getElementById("fuel-litres")?.addEventListener("input", (e) => {
    SAVE_STATE.fuelLitres = Number(e.target.value || 50);
    const el = document.getElementById("fuel-litres-val");
    if (el) el.textContent = `${SAVE_STATE.fuelLitres} L/wk`;
    renderFuel();
  });

  document.getElementById("nbn-tier-select")?.addEventListener("change", (e) => {
    SAVE_STATE.nbnTier = e.target.value;
    renderBroadband();
  });
  document.getElementById("nbn-tech-select")?.addEventListener("change", (e) => {
    SAVE_STATE.nbnTech = e.target.value;
    renderBroadband();
  });

  // Private Health Policy Finder & APRA Insurance Tables
  document.getElementById("phi-state-select")?.addEventListener("change", (e) => {
    SAVE_STATE.phiState = e.target.value || "NSW";
    renderPrivateHealthFinder();
  });
  document.getElementById("phi-household-select")?.addEventListener("change", (e) => {
    SAVE_STATE.phiHousehold = e.target.value || "Single";
    renderPrivateHealthFinder();
  });
  document.getElementById("phi-tier-select")?.addEventListener("change", (e) => {
    SAVE_STATE.phiTier = e.target.value || "Gold";
    renderPrivateHealthFinder();
  });

  document.querySelectorAll("#phi-funds-access-chips [data-fund-access]").forEach((btn) => {
    btn.addEventListener("click", () => {
      SAVE_STATE.phiFundAccess = btn.dataset.fundAccess || "Open";
      document.querySelectorAll("#phi-funds-access-chips [data-fund-access]").forEach((b) =>
        b.classList.toggle("active", b === btn)
      );
      renderApraHealthFunds();
    });
  });
  document.getElementById("phi-funds-sort")?.addEventListener("change", (e) => {
    SAVE_STATE.phiFundSort = e.target.value || "payout_ratio_pct";
    renderApraHealthFunds();
  });

  document.getElementById("life-channel-select")?.addEventListener("change", (e) => {
    SAVE_STATE.lifeChannel = e.target.value || "group_super";
    renderApraLifeInsurers();
  });
  document.getElementById("life-cover-select")?.addEventListener("change", (e) => {
    SAVE_STATE.lifeCover = e.target.value || "TPD";
    renderApraLifeInsurers();
  });
}

function resolveSaveTab(raw) {
  const clean = String(raw || "")
    .replace(/^#/, "")
    .trim()
    .toLowerCase();
  return SAVE_TAB_ALIASES[clean] || "electricity";
}

function activateSaveTab(rawTabId, opts = {}) {
  const tabId = resolveSaveTab(rawTabId);
  SAVE_STATE.activeTab = tabId;

  let activeBtn = null;
  document.querySelectorAll(".save-tab[data-tab]").forEach((btn) => {
    const isAct = btn.dataset.tab === tabId;
    btn.classList.toggle("active", isAct);
    btn.setAttribute("aria-selected", isAct ? "true" : "false");
    btn.setAttribute("tabindex", isAct ? "0" : "-1");
    if (isAct) activeBtn = btn;
  });

  document.querySelectorAll('.calc-section[role="tabpanel"]').forEach((sec) => {
    const isAct = sec.id === tabId;
    sec.hidden = !isAct;
  });

  document.querySelectorAll(".savings-item-btn[data-jump-tab]").forEach((btn) => {
    btn.classList.toggle("is-active-tab", btn.dataset.jumpTab === tabId);
  });

  if (opts.updateHash !== false) {
    const nextUrl = `/save${window.location.search}#${tabId}`;
    if (`${window.location.pathname}${window.location.search}${window.location.hash}` !== nextUrl) {
      history.replaceState(null, "", nextUrl);
    }
  }

  if (opts.focusTab && activeBtn?.focus) {
    activeBtn.focus();
  }
  if (activeBtn?.scrollIntoView && opts.scrollTabIntoView !== false) {
    try {
      activeBtn.scrollIntoView({ block: "nearest", inline: "nearest" });
    } catch (_err) {
      // Ignore in non-DOM test environments
    }
  }
  if (opts.scrollToBar) {
    const bar = document.getElementById("save-tabs-bar");
    if (bar?.scrollIntoView) {
      try {
        bar.scrollIntoView({ behavior: "smooth", block: "start" });
      } catch (_err) {
        // Ignore
      }
    }
  }
}

function bindTabEvents() {
  const tablist = document.querySelector('.save-tabs[role="tablist"]');
  document.querySelectorAll(".save-tab[data-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      activateSaveTab(btn.dataset.tab, { updateHash: true });
    });
  });

  document.querySelectorAll(".savings-item-btn[data-jump-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      activateSaveTab(btn.dataset.jumpTab, { updateHash: true, scrollToBar: true });
    });
  });

  tablist?.addEventListener("keydown", (e) => {
    const curIdx = SAVE_TAB_ORDER.indexOf(SAVE_STATE.activeTab);
    if (curIdx === -1) return;
    let nextIdx = null;
    if (e.key === "ArrowRight") nextIdx = (curIdx + 1) % SAVE_TAB_ORDER.length;
    else if (e.key === "ArrowLeft") nextIdx = (curIdx - 1 + SAVE_TAB_ORDER.length) % SAVE_TAB_ORDER.length;
    else if (e.key === "Home") nextIdx = 0;
    else if (e.key === "End") nextIdx = SAVE_TAB_ORDER.length - 1;
    if (nextIdx !== null) {
      e.preventDefault();
      activateSaveTab(SAVE_TAB_ORDER[nextIdx], { updateHash: true, focusTab: true });
    }
  });

  window.addEventListener("hashchange", () => {
    if (window.location.hash) {
      activateSaveTab(window.location.hash, { updateHash: false });
    }
  });
}

async function bootSave() {
  // Activate URL hash tab immediately (supports #electricity, #mortgage, #banking, #fuel, #broadband, #internet, #nbn, #insurance, #rebates, #groceries)
  activateSaveTab(resolveSaveTab(window.location.hash), { updateHash: false, scrollTabIntoView: false });
  bindTabEvents();

  const [divs, bs, fe, food, ins, insProv] = await Promise.all([
    fetch("/data/divisions_dataset.json").then((r) => (r.ok ? r.json() : null)),
    fetch("/api/bill-savers").then((r) => (r.ok ? r.json() : null)),
    fetch("/api/fuel-excise").then((r) => (r.ok ? r.json() : null)),
    fetch("/api/food-prices").then((r) => (r.ok ? r.json() : null)),
    fetch("/api/insurance").then((r) => (r.ok ? r.json() : null)),
    fetch("/api/insurance-providers").then((r) => (r.ok ? r.json() : null)),
  ]);

  SAVE_STATE.divisions = divs;
  SAVE_STATE.billSavers = bs;
  SAVE_STATE.fuelExcise = fe;
  SAVE_STATE.foodPrices = food;
  SAVE_STATE.insurance = ins;
  SAVE_STATE.insuranceProviders = insProv;

  // Start empty unless ?div= is explicitly in URL OR a saved choice exists in localStorage (NEVER default to Longman!)
  const params = new URLSearchParams(window.location.search);
  const rawDiv = (params.get("div") || params.get("division") || "").trim().toLowerCase().replace(/[^a-z0-9]/g, "");
  const savedDiv = readSavedDivisionKey();

  if (rawDiv && divs?.divisions?.[rawDiv]) {
    SAVE_STATE.selectedDivKey = rawDiv;
  } else if (savedDiv && divs?.divisions?.[savedDiv]) {
    SAVE_STATE.selectedDivKey = savedDiv;
  } else {
    SAVE_STATE.selectedDivKey = null;
  }

  const stAbbr = getSelectedStateAbbr();
  if (SAVE_STATE.selectedDivKey && stAbbr) {
    SAVE_STATE.selectedDistributor = defaultDistributorForDivision(SAVE_STATE.selectedDivKey, stAbbr);
    SAVE_STATE.phiState = stAbbr;
  } else {
    SAVE_STATE.selectedDistributor = "";
    SAVE_STATE.phiState = "NSW";
  }

  populateSelectors();
  bindEvents();
  renderAllCalculators();
}

bootSave();
