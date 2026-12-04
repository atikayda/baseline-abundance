(() => {
  "use strict";

  const DOMAIN_LABELS = {
    housing: "Housing",
    medical: "Medical & Health",
    energy: "Energy",
    pay_gaps_income: "Pay & Income",
    education: "Education",
    fuel_transport: "Fuel & Transport",
    insurance: "Insurance",
    employment: "Employment",
    integrity_democracy: "Integrity & Democracy",
    water_environment: "Water & Environment",
    food: "Food & Groceries",
    other_outside_scope: "Other",
  };

  const STANCE_CONFIG = {
    PRO_ABUNDANCE: {
      cls: "is-pro",
      filterLabel: "Pro-Abundance",
      subLabel: "Good for everyday Australians",
      defaultPill: "Pro-abundance",
      order: 1,
    },
    ANTI_ABUNDANCE: {
      cls: "is-anti",
      filterLabel: "Anti-Abundance",
      subLabel: "Hurts everyday Australians",
      defaultPill: "Anti-abundance",
      order: 2,
    },
    MIXED_TRADEOFF: {
      cls: "is-mixed",
      filterLabel: "Mixed trade-off",
      subLabel: "Upsides & downsides",
      defaultPill: "Mixed trade-off",
      order: 3,
    },
    PROCEDURAL_OR_NEUTRAL: {
      cls: "is-neutral",
      filterLabel: "Neutral",
      subLabel: "Outside everyday scope",
      defaultPill: "Neutral / Outside scope",
      order: 4,
    },
  };

  const PARTY_SHORT = {
    "Australian Labor Party": "Labor",
    "Liberal Party": "Liberal",
    "Liberal National Party": "LNP",
    "National Party": "Nationals",
    "Australian Greens": "Greens",
    Independent: "Independents",
    "Pauline Hanson's One Nation Party": "One Nation",
    "Centre Alliance": "Centre Alliance",
    "Katter's Australian Party": "KAP",
    SPK: "Speaker",
  };

  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function cleanText(str) {
    return String(str == null ? "" : str).replace(/\s*\u2014\s*/g, ", ");
  }

  function formatOutcome(item) {
    if (item && item.outcome_display) return cleanText(item.outcome_display);
    const raw = String(item?.outcome || item?.outcome_label || "").trim().toLowerCase();
    if (raw === "passed") return "Passed";
    if (raw === "amended") return "Amended";
    return "Voted down";
  }

  function outcomeFilterKey(item) {
    const disp = String(item?.outcome_display || "").trim().toLowerCase();
    if (disp.startsWith("became law") || disp.startsWith("passed")) return "passed";
    if (disp.includes("voted down") || disp.includes("stalled") || disp.includes("deferred")) return "defeated";
    const raw = String(item?.outcome || item?.outcome_label || "").trim().toLowerCase();
    if (raw === "passed") return "passed";
    if (raw === "amended") return "amended";
    return "defeated";
  }

  function formatDateAu(iso) {
    if (!iso) return "";
    const parts = String(iso).split("-");
    if (parts.length !== 3) return iso;
    const months = [
      "Jan", "Feb", "Mar", "Apr", "May", "Jun",
      "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
    ];
    const m = months[Number(parts[1]) - 1];
    if (!m) return iso;
    return `${Number(parts[2])} ${m} ${parts[0]}`;
  }

  function getDomainLabel(domain) {
    return DOMAIN_LABELS[domain] || "Other";
  }

  function getStanceMeta(verdict) {
    return STANCE_CONFIG[verdict] || STANCE_CONFIG.PROCEDURAL_OR_NEUTRAL;
  }

  function renderArgumentList(items, heading) {
    if (!Array.isArray(items) || !items.length) {
      return `
        <div class="bill-arg-col">
          <h5>${esc(heading)}</h5>
          <p class="bill-arg-empty">No separate floor speech recorded for this side.</p>
        </div>
      `;
    }
    const rows = items
      .map((a) => {
        const whoParts = [a.speaker, a.party ? PARTY_SHORT[a.party] || a.party : "", a.electorate]
          .filter(Boolean);
        const who = whoParts.join(" · ");
        const point = cleanText(a.point || "");
        const quote = cleanText(a.quote || "");
        const link = a.hansard_url
          ? `<a class="bill-arg-link" href="${esc(a.hansard_url)}" target="_blank" rel="noopener">Hansard &#8599;</a>`
          : "";
        return `
          <div class="bill-arg-item">
            ${who ? `<div class="bill-arg-who">${esc(who)} ${link}</div>` : ""}
            ${point ? `<p class="bill-arg-point">${esc(point)}</p>` : ""}
            ${quote ? `<blockquote class="bill-arg-quote">&ldquo;${esc(quote)}&rdquo;</blockquote>` : ""}
          </div>
        `;
      })
      .join("");
    return `
      <div class="bill-arg-col">
        <h5>${esc(heading)}</h5>
        ${rows}
      </div>
    `;
  }

  function renderPartyBreakdown(breakdown) {
    if (!breakdown || typeof breakdown !== "object") return "";
    const entries = Object.entries(breakdown)
      .filter(([party]) => party !== "SPK")
      .map(([party, counts]) => {
        const aye = Number(counts?.aye || 0);
        const no = Number(counts?.no || 0);
        const sat = Number(counts?.sat_out || 0);
        const abs = Number(counts?.absent || 0);
        const total = aye + no + sat + abs;
        return {
          party: PARTY_SHORT[party] || party,
          aye,
          no,
          sat,
          abs,
          total,
        };
      })
      .filter((r) => r.total > 0)
      .sort((a, b) => b.total - a.total);

    if (!entries.length) return "";
    const pills = entries
      .map((r) => {
        const bits = [];
        if (r.aye) bits.push(`<span class="bpb-aye">${r.aye} Aye</span>`);
        if (r.no) bits.push(`<span class="bpb-no">${r.no} No</span>`);
        if (r.sat) bits.push(`<span class="bpb-sat">${r.sat} Sat out*</span>`);
        if (r.abs) bits.push(`<span class="bpb-abs">${r.abs} Absent</span>`);
        return `<div class="bill-party-pill"><strong>${esc(r.party)}</strong><span>${bits.join(" · ")}</span></div>`;
      })
      .join("");

    return `
      <div class="bill-party-wrap">
        <h5>How parties voted</h5>
        <div class="bill-party-grid">${pills}</div>
      </div>
    `;
  }

  function renderCard(b) {
    const sm = getStanceMeta(b.verdict);
    const stancePillText = cleanText(b.stance_label || sm.defaultPill);
    const outcomeText = formatOutcome(b);
    const domainText = getDomainLabel(b.domain);
    const shortTitle = cleanText(b.short_title || b.title || "2026 Parliamentary Vote");
    const fullTitle = cleanText(b.title || "");
    const showFullTitle = fullTitle && fullTitle.toLowerCase() !== shortTitle.toLowerCase();
    const summary = cleanText(b.plain_summary || b.question_plain || "");
    const reasoning = cleanText(b.reasoning || "");
    const isMotion = b.item_type === "motion";

    const t = b.totals || {};
    const aye = Number(t.aye || 0);
    const no = Number(t.no || 0);
    const satOut = Number(t.sat_out || 0);
    const absent = Number(t.absent || 0);
    const speaker = Number(t.speaker || 0);
    const votingDenom = Math.max(1, aye + no + satOut + absent);

    const wAye = ((aye / votingDenom) * 100).toFixed(2);
    const wNo = ((no / votingDenom) * 100).toFixed(2);
    const wSat = ((satOut / votingDenom) * 100).toFixed(2);
    const wAbs = ((absent / votingDenom) * 100).toFixed(2);

    let polarityHtml = "";
    if (b.pro_abundance_vote === "aye") {
      polarityHtml = `<div class="bill-polarity-note"><span class="bill-polarity-dot"></span>Pro-abundance vote: <strong>Aye</strong></div>`;
    } else if (b.pro_abundance_vote === "no") {
      const noHint =
        b.verdict === "PRO_ABUNDANCE" && String(b.outcome_display || "").toLowerCase().includes("stalled")
          ? "(voting No opposed stalling this bill)"
          : "(voting against this measure protected everyday Australians)";
      polarityHtml = `<div class="bill-polarity-note"><span class="bill-polarity-dot"></span>Pro-abundance vote: <strong>No</strong> <span class="bill-polarity-hint">${esc(noHint)}</span></div>`;
    }
    const contextNote = cleanText(b.vote_context_note || "");
    const contextNoteHtml = contextNote ? `<p class="bill-context-note">${esc(contextNote)}</p>` : "";

    const c = b.citations || {};
    const citeLinks = [];
    if (c.aph_bill_url) {
      citeLinks.push(`<a href="${esc(c.aph_bill_url)}" target="_blank" rel="noopener">Official Bill (APH) &#8599;</a>`);
    }
    if (c.explanatory_memorandum_url) {
      citeLinks.push(`<a href="${esc(c.explanatory_memorandum_url)}" target="_blank" rel="noopener">Explanatory Memo &#8599;</a>`);
    }
    if (c.bills_digest_url) {
      citeLinks.push(`<a href="${esc(c.bills_digest_url)}" target="_blank" rel="noopener">Bills Digest &#8599;</a>`);
    }
    const hansardHref = c.hansard_url || c.url || "";
    if (hansardHref) {
      citeLinks.push(`<a href="${esc(hansardHref)}" target="_blank" rel="noopener">Hansard Debate &#8599;</a>`);
    }

    const mapHref = `/map?layer=spotlight_bills_aye_pct&bill=${encodeURIComponent(b.id)}`;
    const outKey = outcomeFilterKey(b);
    let resultKey = String(b.result_outcome || "").trim().toLowerCase();
    if (resultKey !== "good" && resultKey !== "bad" && resultKey !== "mixed" && resultKey !== "neutral") {
      resultKey = "neutral";
      if (b.pro_abundance_vote === "aye") {
        resultKey = outKey === "passed" ? "good" : "bad";
      } else if (b.pro_abundance_vote === "no") {
        resultKey = outKey === "defeated" ? "good" : "bad";
      }
    }
    const resultClass = resultKey === "good" ? "result-good" : resultKey === "bad" ? "result-bad" : "";

    return `
      <article class="bill-card-v2 ${sm.cls}${resultClass ? " " + resultClass : ""}" id="bill-${esc(b.id)}" data-verdict="${esc(b.verdict || "")}" data-domain="${esc(b.domain || "")}" data-outcome="${esc(outKey)}" data-result="${esc(resultKey)}">
        <div class="bill-card-v2-top">
          <div class="bill-card-v2-stance-wrap">
            <span class="stance-pill ${sm.cls}">${esc(stancePillText)}</span>
            <span class="stance-sublabel">${esc(sm.subLabel)}</span>
          </div>
          <div class="bill-card-v2-meta">
            <span class="bill-topic-chip">${esc(domainText)}</span>
            ${isMotion ? `<span class="bill-type-chip">Policy motion</span>` : ""}
            <span class="bill-date-chip">${esc(formatDateAu(b.date))}</span>
            <span class="outcome-pill-neutral">${esc(outcomeText)}</span>
          </div>
        </div>

        <h4 class="bill-card-v2-title">${esc(shortTitle)}</h4>
        ${showFullTitle ? `<p class="bill-official-title">${esc(fullTitle)}</p>` : ""}
        ${summary ? `<p class="bill-summary">${esc(summary)}</p>` : ""}
        ${polarityHtml}
        ${contextNoteHtml}

        <div class="bill-vote-wrap">
          <div class="bill-vote-bar" role="img" aria-label="House vote: ${aye} Aye, ${no} No, ${satOut} Sat out, ${absent} Absent${speaker ? `, ${speaker} Speaker` : ""}">
            ${aye ? `<span class="bill-seg bill-seg-aye" style="width:${wAye}%"></span>` : ""}
            ${no ? `<span class="bill-seg bill-seg-no" style="width:${wNo}%"></span>` : ""}
            ${satOut ? `<span class="bill-seg bill-seg-satout" style="width:${wSat}%"></span>` : ""}
            ${absent ? `<span class="bill-seg bill-seg-absent" style="width:${wAbs}%"></span>` : ""}
          </div>
          <div class="bill-vote-counts">
            <span class="vc-aye"><strong>${aye}</strong> Aye</span>
            <span class="vc-no"><strong>${no}</strong> No</span>
            <span class="vc-sat"><strong>${satOut}</strong> Sat out*</span>
            <span class="vc-abs"><strong>${absent}</strong> Absent</span>
            ${speaker ? `<span class="vc-spk">${speaker} Speaker</span>` : ""}
          </div>
        </div>

        <details class="bill-details-drawer">
          <summary>Why this rating? Arguments for &amp; against</summary>
          <div class="bill-details-body">
            ${reasoning ? `<p class="bill-reasoning"><strong>Why rated ${esc(stancePillText)}:</strong> ${esc(reasoning)}</p>` : ""}
            <div class="bill-args-grid">
              ${renderArgumentList(b.arguments_for, "Arguments for (Aye)")}
              ${renderArgumentList(b.arguments_against, "Arguments against (No)")}
            </div>
            ${renderPartyBreakdown(b.party_breakdown)}
          </div>
        </details>

        <div class="bill-card-v2-foot">
          <a class="bill-map-cta" href="${esc(mapHref)}">See how your MP voted &rarr;</a>
          <div class="bill-cite-links">${citeLinks.join("")}</div>
        </div>
      </article>
    `;
  }

  async function initExplorer(mount) {
    const apiUrl = mount.getAttribute("data-api") || "/api/bills-spotlight";
    let payload = null;
    try {
      const resp = await fetch(apiUrl, { headers: { Accept: "application/json" } });
      if (resp.ok) payload = await resp.json();
    } catch (_) {
      // Fallback handled below
    }
    if (!payload) {
      try {
        const resp2 = await fetch("/data/bills_spotlight.json", { headers: { Accept: "application/json" } });
        if (resp2.ok) payload = await resp2.json();
      } catch (_) {
        // Error state handled below
      }
    }

    const items = Array.isArray(payload?.spotlight_bills) ? payload.spotlight_bills : [];
    if (!items.length) {
      mount.innerHTML = `<p class="bills-explorer-empty">Unable to load the 2026 parliamentary bills record right now. Please refresh or view the <a href="/map?layer=spotlight_bills_aye_pct">Live Parliament Map</a>.</p>`;
      return;
    }

    const counts = {
      ALL: items.length,
      PRO_ABUNDANCE: items.filter((b) => b.verdict === "PRO_ABUNDANCE").length,
      ANTI_ABUNDANCE: items.filter((b) => b.verdict === "ANTI_ABUNDANCE").length,
      MIXED_TRADEOFF: items.filter((b) => b.verdict === "MIXED_TRADEOFF").length,
      PROCEDURAL_OR_NEUTRAL: items.filter((b) => b.verdict === "PROCEDURAL_OR_NEUTRAL").length,
    };

    const domainCounts = new Map();
    for (const b of items) {
      const d = b.domain || "other_outside_scope";
      domainCounts.set(d, (domainCounts.get(d) || 0) + 1);
    }
    const sortedDomains = Array.from(domainCounts.keys()).sort((a, b) => {
      if (a === "other_outside_scope") return 1;
      if (b === "other_outside_scope") return -1;
      return getDomainLabel(a).localeCompare(getDomainLabel(b));
    });

    const filterState = {
      verdict: "ALL",
      domain: "ALL",
      outcome: "ALL",
      query: "",
    };

    mount.innerHTML = `
      <div class="bills-filter-bar" role="region" aria-label="Filter reviewed 2026 bills and motions">
        <div class="bills-stance-pills" role="group" aria-label="Filter by stance">
          <button type="button" class="stance-filter-btn is-active" data-filter-verdict="ALL" aria-pressed="true">
            All <span class="stance-filter-count">(${counts.ALL})</span>
          </button>
          <button type="button" class="stance-filter-btn" data-filter-verdict="PRO_ABUNDANCE" aria-pressed="false">
            <span class="stance-dot is-pro" aria-hidden="true"></span>Pro-Abundance <span class="stance-filter-count">(${counts.PRO_ABUNDANCE})</span>
          </button>
          <button type="button" class="stance-filter-btn" data-filter-verdict="ANTI_ABUNDANCE" aria-pressed="false">
            <span class="stance-dot is-anti" aria-hidden="true"></span>Anti-Abundance <span class="stance-filter-count">(${counts.ANTI_ABUNDANCE})</span>
          </button>
          <button type="button" class="stance-filter-btn" data-filter-verdict="MIXED_TRADEOFF" aria-pressed="false">
            <span class="stance-dot is-mixed" aria-hidden="true"></span>Mixed trade-off <span class="stance-filter-count">(${counts.MIXED_TRADEOFF})</span>
          </button>
          <button type="button" class="stance-filter-btn" data-filter-verdict="PROCEDURAL_OR_NEUTRAL" aria-pressed="false">
            <span class="stance-dot is-neutral" aria-hidden="true"></span>Neutral <span class="stance-filter-count">(${counts.PROCEDURAL_OR_NEUTRAL})</span>
          </button>
        </div>

        <div class="bills-filter-controls">
          <label class="bills-control-field">
            <span class="sr-only">Filter by topic</span>
            <select class="bills-filter-select" id="bills-domain-filter" aria-label="Filter by topic">
              <option value="ALL">All topics (${items.length})</option>
              ${sortedDomains
                .map((d) => `<option value="${esc(d)}">${esc(getDomainLabel(d))} (${domainCounts.get(d)})</option>`)
                .join("")}
            </select>
          </label>

          <label class="bills-control-field">
            <span class="sr-only">Filter by outcome</span>
            <select class="bills-filter-select" id="bills-outcome-filter" aria-label="Filter by outcome">
              <option value="ALL">All outcomes</option>
              <option value="passed">Passed</option>
              <option value="defeated">Voted down</option>
            </select>
          </label>

          <label class="bills-control-field bills-search-field">
            <span class="sr-only">Search bills, topics, or keywords</span>
            <input
              type="search"
              id="bills-search-input"
              class="bills-search-input"
              placeholder="Search bills, topics, or keywords..."
              autocomplete="off"
            />
          </label>
        </div>

        <div class="bills-result-row">
          <p class="bills-result-count" id="bills-result-count" aria-live="polite"></p>
          <button type="button" class="bills-reset-btn hidden" id="bills-reset-btn">Clear filters</button>
        </div>
      </div>

      <div class="bills-explorer-grid" id="bills-explorer-grid"></div>
      <p class="bills-footnote">
        *Sat out: sitting MP recorded at least one vote on that sitting day, yet recorded neither Aye nor No on this division. The Speaker presides in the Chair (Section 40) and votes only to break a tie.
      </p>
    `;

    const gridEl = mount.querySelector("#bills-explorer-grid");
    const countEl = mount.querySelector("#bills-result-count");
    const resetBtn = mount.querySelector("#bills-reset-btn");
    const domainSel = mount.querySelector("#bills-domain-filter");
    const outcomeSel = mount.querySelector("#bills-outcome-filter");
    const searchInp = mount.querySelector("#bills-search-input");
    const stanceBtns = Array.from(mount.querySelectorAll("[data-filter-verdict]"));

    function renderList() {
      const q = filterState.query.trim().toLowerCase();
      const filtered = items.filter((b) => {
        if (filterState.verdict !== "ALL" && b.verdict !== filterState.verdict) return false;
        if (filterState.domain !== "ALL" && (b.domain || "other_outside_scope") !== filterState.domain) return false;
        if (filterState.outcome !== "ALL" && outcomeFilterKey(b) !== filterState.outcome) return false;
        if (q) {
          const hay = [
            b.short_title,
            b.title,
            b.stance_label,
            getDomainLabel(b.domain),
            b.plain_summary,
            b.reasoning,
            b.bill_id,
          ]
            .filter(Boolean)
            .join(" ")
            .toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      });

      const hasFilter =
        filterState.verdict !== "ALL" ||
        filterState.domain !== "ALL" ||
        filterState.outcome !== "ALL" ||
        q.length > 0;

      if (countEl) {
        countEl.textContent = `Showing ${filtered.length} of ${items.length} reviewed 2026 bills & motions`;
      }
      if (resetBtn) {
        resetBtn.classList.toggle("hidden", !hasFilter);
      }

      if (!filtered.length) {
        gridEl.innerHTML = `<div class="bills-explorer-empty">No bills or motions match those filters. Try clearing your search or selecting another stance.</div>`;
        return;
      }

      gridEl.innerHTML = filtered.map(renderCard).join("");
    }

    stanceBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        filterState.verdict = btn.getAttribute("data-filter-verdict") || "ALL";
        stanceBtns.forEach((b) => {
          const active = b === btn;
          b.classList.toggle("is-active", active);
          b.setAttribute("aria-pressed", active ? "true" : "false");
        });
        renderList();
      });
    });

    domainSel?.addEventListener("change", () => {
      filterState.domain = domainSel.value || "ALL";
      renderList();
    });

    outcomeSel?.addEventListener("change", () => {
      filterState.outcome = outcomeSel.value || "ALL";
      renderList();
    });

    searchInp?.addEventListener("input", () => {
      filterState.query = searchInp.value || "";
      renderList();
    });

    resetBtn?.addEventListener("click", () => {
      filterState.verdict = "ALL";
      filterState.domain = "ALL";
      filterState.outcome = "ALL";
      filterState.query = "";
      if (domainSel) domainSel.value = "ALL";
      if (outcomeSel) outcomeSel.value = "ALL";
      if (searchInp) searchInp.value = "";
      stanceBtns.forEach((b) => {
        const active = b.getAttribute("data-filter-verdict") === "ALL";
        b.classList.toggle("is-active", active);
        b.setAttribute("aria-pressed", active ? "true" : "false");
      });
      renderList();
    });

    renderList();

    // Preserve cross-page deep links like /topics/parliament#bill-tax_reform_no1_negative_gearing_workers
    const hash = window.location.hash || "";
    if (hash.startsWith("#bill-")) {
      const target = document.getElementById(hash.slice(1));
      if (target) {
        const drawer = target.querySelector(".bill-details-drawer");
        if (drawer) drawer.open = true;
        requestAnimationFrame(() => {
          target.scrollIntoView({ behavior: "smooth", block: "start" });
        });
      }
    }
  }

  function boot() {
    const mount = document.getElementById("parliament-bills-explorer");
    if (mount) initExplorer(mount);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot, { once: true });
  } else {
    boot();
  }
})();
