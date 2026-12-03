/* openabundance.au — Save on Bills (/save) Interactive Utility
 * 100% live verified Australian open datasets:
 * AER CDR Energy PRD, AEMO NEMWeb, CDR Open Banking, WA/QLD/NSW/ACT Fuel + AIP TGP + ATO/BITRE,
 * ACCC Measuring Broadband Australia Report 33, APRA Insurance + ABS CPI, ABARES + NT Health.
 */

const SAVE_STATE = {
  divisions: null,
  billSavers: null,
  fuelExcise: null,
  foodPrices: null,
  insurance: null,
  selectedDivKey: "longman",
  selectedDistributor: "energex",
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
  return SAVE_STATE.divisions?.divisions?.[SAVE_STATE.selectedDivKey] || null;
}

function getSelectedStateAbbr() {
  const d = getSelectedDivision();
  const full = String(d?.state || "Queensland").toLowerCase();
  return STATE_ABBR_BY_NAME[full] || "QLD";
}

function updateSummaryBanner() {
  const { elec, mortgage, savings, fuel } = SAVE_STATE.totals;
  const total = Math.max(0, elec) + Math.max(0, mortgage) + Math.max(0, savings) + Math.max(0, fuel);
  const set = (id, v) => {
    const el = document.getElementById(id);
    if (el) el.textContent = v > 0 ? `${fmtAud(Math.round(v))}/yr` : "$0/yr";
  };
  set("sum-elec", elec);
  set("sum-mortgage", mortgage);
  set("sum-savings", savings);
  set("sum-fuel", fuel);
  set("sum-total", total);

  const mapLink = document.getElementById("save-open-map-link");
  const div = getSelectedDivision();
  if (mapLink && div) {
    mapLink.href = `/map?div=${encodeURIComponent(div.key)}`;
    mapLink.textContent = `Inspect ${div.division} on Live Map →`;
  }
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
  if (headEl && div) {
    headEl.textContent = `Cheapest local servos in ${div.division} (${stAbbr})`;
  }

  if (fDiv && fDiv.station_data_available && Array.isArray(fDiv.cheapest_stations) && fDiv.cheapest_stations.length) {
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

  // Excise vs FTC vs Roads Reconciliation
  const ex = fe.excise_and_roads || {};
  const ato = ex.ato_fy2024_25_excise || {};
  const ftc = Array.isArray(ex.ato_fy2024_25_ftc_by_industry) ? ex.ato_fy2024_25_ftc_by_industry : [];
  const bitre = ex.bitre_fy2023_24_roads_reconciliation || {};
  const spend = bitre.expenditure_by_tier_aud_m || {};
  const taxes = bitre.taxes_and_charges_aud_m || {};
  const exEl = document.getElementById("fuel-excise-table");
  if (exEl && ato.gross_petroleum_excise_aud_m) {
    const mining = ftc.find((x) => String(x.industry).toLowerCase().includes("mining"));
    exEl.innerHTML = `
      <div class="table-wrap">
        <table class="data-table">
          <tbody>
            <tr>
              <td><strong>ATO Gross Petroleum Excise (FY 2024–25)</strong><br/><span class="muted">Petrol $${fmtNum(ato.petrol_aud_m / 1000, 2)}B · Diesel $${fmtNum(ato.diesel_aud_m / 1000, 2)}B</span></td>
              <td class="num"><strong>$${fmtNum(ato.gross_petroleum_excise_aud_m / 1000, 2)}B</strong></td>
            </tr>
            <tr>
              <td><strong>Less Fuel Tax Credits Claimed (${fmtNum(ato.ftc_share_of_gross_pct, 1)}%)</strong><br/><span class="muted">${mining ? `Mining alone: $${fmtNum(mining.aud_m / 1000, 2)}B (${fmtNum(mining.share_pct, 1)}% of all FTC)` : ""}</span></td>
              <td class="num" style="color:var(--amber)"><strong>-$${fmtNum(ato.total_ftc_paid_aud_m / 1000, 2)}B</strong></td>
            </tr>
            <tr>
              <td><strong>Net Fuel Excise Retained (Consolidated Revenue)</strong><br/><span class="muted">Not hypothecated into a dedicated roads trust fund</span></td>
              <td class="num"><strong>$${fmtNum(ato.net_petroleum_excise_retained_aud_m / 1000, 2)}B</strong></td>
            </tr>
            <tr>
              <td><strong>All-Government Public Road Spend (BITRE FY 2023–24)</strong><br/><span class="muted">Commonwealth $${fmtNum(spend.commonwealth / 1000, 2)}B · States $${fmtNum(spend.state_territory / 1000, 2)}B · Councils $${fmtNum(spend.local_government / 1000, 2)}B</span></td>
              <td class="num"><strong>$${fmtNum(spend.total_public_road_spend / 1000, 2)}B</strong></td>
            </tr>
            <tr>
              <td><strong>Total Public Road Taxes (BITRE FY 2023–24)</strong><br/><span class="muted">Net road excise + rego + stamp duty (+ $${fmtNum(taxes.road_tolls_public_and_private / 1000, 2)}B tolls)</span></td>
              <td class="num"><strong>$${fmtNum(taxes.total_public_road_taxes / 1000, 2)}B</strong></td>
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

/* ==================== 5. INSURANCE PAYOUT RATIOS & INFLATION ==================== */
function renderInsurance() {
  const ins = SAVE_STATE.insurance;
  if (!ins) return;
  const stAbbr = getSelectedStateAbbr();
  const cpiSt = ins.cpi_insurance?.by_state?.[stAbbr] || ins.cpi_insurance?.by_state?.AUS;
  const homeSt = ins.general_insurance?.by_class?.home_and_contents?.by_state?.[stAbbr];

  const headEl = document.getElementById("ins-state-heading");
  if (headEl) headEl.textContent = `${stAbbr} insurance inflation vs. wages (2021–2026 Q3)`;

  const kpiEl = document.getElementById("ins-state-kpis");
  if (kpiEl && cpiSt) {
    kpiEl.innerHTML = `
      <div class="kpi-box">
        <div class="kpi-val bad">+${fmtNum(cpiSt.insurance_5y_pct, 1)}%</div>
        <div class="kpi-lbl">${stAbbr} Insurance CPI (5y)</div>
        <div class="kpi-sub">1y change: +${fmtNum(cpiSt.insurance_1y_pct, 1)}%</div>
      </div>
      <div class="kpi-box">
        <div class="kpi-val warn">+${fmtNum(cpiSt.insurance_vs_wage_gap_pp, 1)} pp</div>
        <div class="kpi-lbl">Faster Than Wages</div>
        <div class="kpi-sub">${stAbbr} WPI 5y: +${fmtNum(cpiSt.wpi_5y_pct, 1)}%</div>
      </div>
      <div class="kpi-box">
        <div class="kpi-val ${homeSt && homeSt.claims_payout_ratio_pct < 50 ? "warn" : "accent"}">${homeSt ? `${fmtNum(homeSt.claims_payout_ratio_pct, 1)}%` : "67.2%"}</div>
        <div class="kpi-lbl">${stAbbr} Home Claims Ratio</div>
        <div class="kpi-sub">National Home average: 67.2%</div>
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
                  <tr class="${k === stAbbr ? "row-best" : ""}">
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
    { lbl: "Home & Contents", sub: `AUS avg (${stAbbr}: ${homeSt ? fmtNum(homeSt.claims_payout_ratio_pct, 1) + "%" : "—"})`, val: gi.home_and_contents?.claims_payout_ratio_pct ?? 67.2, col: "#d97706" },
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

/* ==================== 6. FOOD INFLATION & STATE REBATES ==================== */
function renderFoodAndRebates() {
  const food = SAVE_STATE.foodPrices;
  const rebates = SAVE_STATE.billSavers?.state_rebates;
  const stAbbr = getSelectedStateAbbr();

  const fHead = document.getElementById("food-state-heading");
  if (fHead) fHead.textContent = `${stAbbr} grocery inflation & farm-gate vs. shelf prices`;

  if (food) {
    const fSt = food.by_state?.[stAbbr] || food.by_state?.AUS;
    const fKpis = document.getElementById("food-kpis");
    if (fKpis && fSt) {
      fKpis.innerHTML = `
        <div class="kpi-box">
          <div class="kpi-val warn">+${fmtNum(fSt.food_overall_5y_pct, 1)}%</div>
          <div class="kpi-lbl">${stAbbr} Food CPI (5y)</div>
          <div class="kpi-sub">1y change: +${fmtNum(fSt.food_overall_1y_pct, 1)}%</div>
        </div>
        <div class="kpi-box">
          <div class="kpi-val bad">+${fmtNum(fSt.food_vs_wage_gap_pp, 1)} pp</div>
          <div class="kpi-lbl">Above ${stAbbr} Wages</div>
          <div class="kpi-sub">WPI 5y: +${fmtNum(fSt.wpi_5y_pct, 1)}%</div>
        </div>
        <div class="kpi-box">
          <div class="kpi-val warn">+${fmtNum(food.regional_remote_basket?.nt_average?.remote_vs_supermarket_hfb_pct ?? 40.4, 1)}%</div>
          <div class="kpi-lbl">NT Remote Basket Gap</div>
          <div class="kpi-sub">$1,017 remote vs. $724 urban</div>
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
  if (rHead) rHead.textContent = `Official ${stAbbr} & national rebates, fare caps & PBS scripts`;

  const rList = document.getElementById("rebates-list");
  if (rList && rebates) {
    const stObj = rebates[stAbbr] || {};
    const nat = rebates.national || {};
    const cards = [];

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

  if (divSel && SAVE_STATE.divisions?.divisions) {
    const sorted = Object.values(SAVE_STATE.divisions.divisions).sort((a, b) =>
      a.division.localeCompare(b.division)
    );
    divSel.innerHTML = sorted
      .map((d) => {
        const st = STATE_ABBR_BY_NAME[String(d.state || "").toLowerCase()] || d.state;
        return `<option value="${escapeHtml(d.key)}">${escapeHtml(d.division)} (${escapeHtml(st)})</option>`;
      })
      .join("");
    divSel.value = SAVE_STATE.selectedDivKey;
  }

  if (distSel && SAVE_STATE.billSavers?.electricity_tariffs?.by_distributor) {
    const dists = Object.values(SAVE_STATE.billSavers.electricity_tariffs.by_distributor);
    distSel.innerHTML = dists
      .map((d) => `<option value="${escapeHtml(d.distributor)}">${escapeHtml(d.label)}</option>`)
      .join("");
    distSel.value = SAVE_STATE.selectedDistributor;
  }
}

function bindEvents() {
  document.getElementById("save-division-select")?.addEventListener("change", (e) => {
    SAVE_STATE.selectedDivKey = e.target.value;
    const stAbbr = getSelectedStateAbbr();
    SAVE_STATE.selectedDistributor = defaultDistributorForDivision(SAVE_STATE.selectedDivKey, stAbbr);
    const distSel = document.getElementById("save-distributor-select");
    if (distSel) distSel.value = SAVE_STATE.selectedDistributor;
    const params = new URLSearchParams(window.location.search);
    params.set("div", SAVE_STATE.selectedDivKey);
    history.replaceState(null, "", `/save?${params.toString()}${window.location.hash}`);
    renderAllCalculators();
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
}

async function bootSave() {
  const [divs, bs, fe, food, ins] = await Promise.all([
    fetch("/data/divisions_dataset.json").then((r) => (r.ok ? r.json() : null)),
    fetch("/api/bill-savers").then((r) => (r.ok ? r.json() : null)),
    fetch("/api/fuel-excise").then((r) => (r.ok ? r.json() : null)),
    fetch("/api/food-prices").then((r) => (r.ok ? r.json() : null)),
    fetch("/api/insurance").then((r) => (r.ok ? r.json() : null)),
  ]);

  SAVE_STATE.divisions = divs;
  SAVE_STATE.billSavers = bs;
  SAVE_STATE.fuelExcise = fe;
  SAVE_STATE.foodPrices = food;
  SAVE_STATE.insurance = ins;

  const params = new URLSearchParams(window.location.search);
  const rawDiv = (params.get("div") || params.get("division") || "").trim().toLowerCase().replace(/[^a-z0-9]/g, "");
  if (rawDiv && divs?.divisions?.[rawDiv]) {
    SAVE_STATE.selectedDivKey = rawDiv;
  } else if (divs?.divisions?.longman) {
    SAVE_STATE.selectedDivKey = "longman";
  } else if (divs?.divisions) {
    SAVE_STATE.selectedDivKey = Object.keys(divs.divisions)[0];
  }

  SAVE_STATE.selectedDistributor = defaultDistributorForDivision(
    SAVE_STATE.selectedDivKey,
    getSelectedStateAbbr()
  );

  populateSelectors();
  bindEvents();
  renderAllCalculators();
}

bootSave();
