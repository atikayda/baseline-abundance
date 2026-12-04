/* Verifiable Live Stats Hydrator & Clickable Dotted-Underlined Proof Popover
   Supports both:
     - data-stat="<registry_id>"             (computed formulas from /api/stats-registry)
     - data-src="<dataset_key>:<json_path>"  (direct official JSON values, lazily fetched)
   Pure vanilla JS (zero dependencies). Gracefully no-ops if /api/stats-registry
   is unavailable so static fallback HTML always stays readable. */
(function () {
  "use strict";

  let registryPromise = null;
  let cachedRegistry = null;
  const datasetPromises = new Map();
  const cachedDatasets = new Map();
  const resolvedSrcMap = new WeakMap();
  let popoverEl = null;
  let activeTrigger = null;
  let justOpenedUntil = 0;
  let globalListenersBound = false;

  function escapeHtml(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function safeHttpUrl(url) {
    const s = String(url || "").trim();
    return /^https?:\/\//i.test(s) ? s : "";
  }

  function safePipelinePath(raw) {
    const s = String(raw || "pipeline/build_stats_registry.py").trim().replace(/^\/+/, "");
    return /^[a-zA-Z0-9._/-]+$/.test(s) && !s.includes("..") ? s : "pipeline/build_stats_registry.py";
  }

  function fmtNumAu(n, decimals) {
    return Number(n).toLocaleString("en-AU", {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    });
  }

  function fmtGeneratedAt(iso) {
    if (!iso) return "";
    try {
      const d = new Date(iso);
      if (Number.isNaN(d.getTime())) return String(iso);
      return d.toLocaleDateString("en-AU", {
        day: "numeric",
        month: "short",
        year: "numeric",
        timeZone: "Australia/Sydney",
      });
    } catch {
      return String(iso);
    }
  }

  function fmtUtcDate(iso) {
    if (!iso) return "";
    const m = String(iso).match(/^(\d{4}-\d{2}-\d{2})/);
    if (m) return m[1];
    try {
      const d = new Date(iso);
      if (Number.isNaN(d.getTime())) return String(iso);
      return d.toISOString().slice(0, 10);
    } catch {
      return String(iso);
    }
  }

  function parseJsonPath(pathStr) {
    const tokens = [];
    const s = String(pathStr || "").trim();
    let i = 0;
    const n = s.length;
    while (i < n) {
      if (s[i] === ".") {
        i += 1;
        continue;
      }
      if (s[i] === "[") {
        const close = s.indexOf("]", i + 1);
        if (close === -1) break;
        const inner = s.slice(i + 1, close).trim();
        i = close + 1;
        const eqIdx = inner.indexOf("=");
        if (eqIdx !== -1) {
          const k = inner.slice(0, eqIdx).trim();
          let v = inner.slice(eqIdx + 1).trim();
          if ((v.startsWith('"') && v.endsWith('"')) || (v.startsWith("'") && v.endsWith("'"))) {
            v = v.slice(1, -1);
          }
          tokens.push({ type: "match", key: k, val: v });
        } else if (/^\d+$/.test(inner)) {
          tokens.push({ type: "index", idx: Number(inner) });
        } else {
          let prop = inner;
          if ((prop.startsWith('"') && prop.endsWith('"')) || (prop.startsWith("'") && prop.endsWith("'"))) {
            prop = prop.slice(1, -1);
          }
          tokens.push({ type: "prop", key: prop });
        }
      } else {
        let start = i;
        while (i < n && s[i] !== "." && s[i] !== "[") i += 1;
        const prop = s.slice(start, i).trim();
        if (prop) tokens.push({ type: "prop", key: prop });
      }
    }
    return tokens;
  }

  function resolveJsonPath(obj, pathStr) {
    if (obj == null || !pathStr) return undefined;
    const tokens = parseJsonPath(pathStr);
    let cur = obj;
    for (const tok of tokens) {
      if (cur == null) return undefined;
      if (tok.type === "prop") {
        cur = cur[tok.key];
      } else if (tok.type === "index") {
        if (!Array.isArray(cur) || tok.idx < 0 || tok.idx >= cur.length) return undefined;
        cur = cur[tok.idx];
      } else if (tok.type === "match") {
        if (!Array.isArray(cur)) return undefined;
        let found = cur.find((item) => item != null && String(item[tok.key]) === tok.val);
        if (found === undefined) {
          const low = tok.val.toLowerCase();
          found = cur.find((item) => item != null && String(item[tok.key] || "").trim().toLowerCase() === low);
        }
        cur = found;
      }
    }
    return cur;
  }

  function formatSrcValue(rawVal, attrs) {
    if (rawVal === null || rawVal === undefined) return "";
    const getA = (k) => (typeof attrs?.getAttribute === "function" ? attrs.getAttribute(k) : attrs?.[k]) || "";
    const fmt = String(getA("data-fmt")).trim().toLowerCase();
    const absFlag = String(getA("data-abs")).trim().toLowerCase() === "true";
    const scaleRaw = getA("data-scale");
    const prefix = getA("data-prefix");
    const suffix = getA("data-suffix");

    let val = rawVal;
    const scaleNum = scaleRaw !== "" ? parseFloat(scaleRaw) : NaN;
    if (Number.isFinite(scaleNum) && Number.isFinite(Number(val))) {
      val = Number(val) * scaleNum;
    }
    if (absFlag && Number.isFinite(Number(val)) && val !== "") {
      val = Math.abs(Number(val));
    }

    let formatted;
    if (fmt === "raw") {
      formatted = String(val);
    } else if (Number.isFinite(Number(val)) && val !== "") {
      const n = Number(val);
      const sign = n >= 0 ? "+" : "-";
      const negSign = n < 0 ? "-" : "";
      const absN = Math.abs(n);
      switch (fmt) {
        case "num0":
          formatted = fmtNumAu(n, 0);
          break;
        case "num1":
          formatted = fmtNumAu(n, 1);
          break;
        case "num2":
          formatted = fmtNumAu(n, 2);
          break;
        case "pct0":
          formatted = `${fmtNumAu(n, 0)}%`;
          break;
        case "pct1":
          formatted = `${fmtNumAu(n, 1)}%`;
          break;
        case "pct2":
          formatted = `${fmtNumAu(n, 2)}%`;
          break;
        case "spct1":
          formatted = `${sign}${fmtNumAu(absN, 1)}%`;
          break;
        case "aud0":
          formatted = `${negSign}$${fmtNumAu(absN, 0)}`;
          break;
        case "aud2":
          formatted = `${negSign}$${fmtNumAu(absN, 2)}`;
          break;
        case "aud_bn2": {
          const bn = absN >= 1e6 ? absN / 1e9 : absN;
          formatted = `${negSign}$${fmtNumAu(bn, 2)}B`;
          break;
        }
        case "aud_m1": {
          const mil = absN >= 1e4 ? absN / 1e6 : absN;
          formatted = `${negSign}$${fmtNumAu(mil, 1)}M`;
          break;
        }
        case "cpl1":
          formatted = `${fmtNumAu(n, 1)} c/L`;
          break;
        case "scpl1":
          formatted = `${sign}${fmtNumAu(absN, 1)} c/L`;
          break;
        case "pp1":
          formatted = `${fmtNumAu(n, 1)} pp`;
          break;
        case "spp1":
          formatted = `${sign}${fmtNumAu(absN, 1)} pp`;
          break;
        case "x1":
          formatted = `${fmtNumAu(n, 1)}\u00D7`;
          break;
        default:
          formatted = Number.isInteger(n) ? fmtNumAu(n, 0) : fmtNumAu(n, 1);
          break;
      }
    } else {
      formatted = String(val);
    }

    return `${prefix}${formatted}${suffix}`;
  }

  function humanisePathLabel(pathStr) {
    const parts = String(pathStr || "").split(".");
    const leaf = parts[parts.length - 1] || pathStr || "Official figure";
    return leaf
      .replace(/\[[^\]]*\]/g, "")
      .replace(/_/g, " ")
      .replace(/\b\w/g, (c) => c.toUpperCase())
      .trim();
  }

  function buildCitationText(statId, entry, generatedAt) {
    const label = entry?.label || statId || "Statistic";
    const display = entry?.display != null ? String(entry.display) : (entry?.value != null ? String(entry.value) : "N/A");
    const calc = entry?.calculation ? ` (${String(entry.calculation).trim()})` : "";
    const src = entry?.source ? String(entry.source).trim() : "Official Australian public record";
    const asOf = entry?.as_of ? ` (${String(entry.as_of).trim()})` : "";
    const genDate = fmtUtcDate(generatedAt || cachedRegistry?.generated_at);
    const computedPart = genDate ? `; Computed ${genDate} UTC` : "";
    return `${label}: ${display}${calc}. Source: ${src}${asOf}${computedPart}, via openabundance.au`;
  }

  function fetchRegistryOnce() {
    if (registryPromise) return registryPromise;
    if (typeof fetch !== "function") {
      registryPromise = Promise.resolve(null);
      return registryPromise;
    }
    registryPromise = fetch("/api/stats-registry", { credentials: "same-origin" })
      .then((res) => (res && res.ok ? res.json() : null))
      .then((data) => {
        if (data && typeof data === "object" && (data.stats || data.datasets)) {
          cachedRegistry = data;
          return data;
        }
        return null;
      })
      .catch(() => null);
    return registryPromise;
  }

  function fetchDatasetOnce(apiUrl) {
    if (!apiUrl) return Promise.resolve(null);
    if (cachedDatasets.has(apiUrl)) return Promise.resolve(cachedDatasets.get(apiUrl));
    if (datasetPromises.has(apiUrl)) return datasetPromises.get(apiUrl);
    if (typeof fetch !== "function") return Promise.resolve(null);

    const p = fetch(apiUrl, { credentials: "same-origin" })
      .then((res) => (res && res.ok ? res.json() : null))
      .then((data) => {
        if (data && typeof data === "object") {
          cachedDatasets.set(apiUrl, data);
          return data;
        }
        return null;
      })
      .catch(() => null);
    datasetPromises.set(apiUrl, p);
    return p;
  }

  function renderPopoverHtml(statId, entry, generatedAt) {
    if (!entry) return "";
    const isDirectSrc = entry.kind === "direct_src";
    const kicker = isDirectSrc ? "Direct official dataset value" : "How this figure was calculated";
    const label = entry.label || statId;
    const display = entry.display != null ? String(entry.display) : (entry.value != null ? String(entry.value) : "N/A");
    const formula = entry.formula ? String(entry.formula) : "";
    const calculation = entry.calculation ? String(entry.calculation) : "";
    const datasetPath = entry.dataset_path ? String(entry.dataset_path) : "";
    const rawValue = entry.raw_value != null ? String(entry.raw_value) : "";
    const inputs = Array.isArray(entry.inputs) ? entry.inputs : [];
    const scopeNote = entry.scope_note ? String(entry.scope_note) : "";
    const sourceLabel = entry.source ? String(entry.source) : "";
    const sourceUrl = safeHttpUrl(entry.source_url);
    const asOf = entry.as_of ? String(entry.as_of) : "";
    const genLabel = fmtGeneratedAt(generatedAt);
    const pipelineScript = safePipelinePath(entry.pipeline_script);
    const githubUrl = `https://github.com/atikayda/baseline-abundance/blob/main/${pipelineScript}`;

    const inputsRows = inputs
      .filter((item) => item && (item.label || item.value != null))
      .map((item) => {
        const iLabel = escapeHtml(item.label || "");
        const iVal = escapeHtml(item.value != null ? String(item.value) : "N/A");
        const iDs = item.dataset ? `<span class="stat-math-ds">${escapeHtml(item.dataset)}</span>` : "";
        return `
          <tr>
            <td>${iLabel}${iDs}</td>
            <td class="num">${iVal}</td>
          </tr>
        `;
      })
      .join("");

    const sourceHtml = sourceUrl
      ? `<a href="${escapeHtml(sourceUrl)}" target="_blank" rel="noopener">${escapeHtml(sourceLabel || sourceUrl)} &#8599;</a>`
      : sourceLabel
      ? `<span>${escapeHtml(sourceLabel)}</span>`
      : "";

    return `
      <div class="stat-math-head">
        <div class="stat-math-head-text">
          <div class="stat-math-kicker">${escapeHtml(kicker)}</div>
          <div class="stat-math-title-row">
            <h4 class="stat-math-title">${escapeHtml(label)}</h4>
            <span class="stat-math-value-pill">${escapeHtml(display)}</span>
          </div>
        </div>
        <button type="button" class="stat-math-close" aria-label="Close calculation details">&times;</button>
      </div>
      <div class="stat-math-body">
        ${
          datasetPath
            ? `<div>
                <div class="stat-math-section-label">Dataset &amp; field path</div>
                <div class="stat-math-code stat-math-calc">${escapeHtml(datasetPath)}</div>
              </div>`
            : ""
        }
        ${
          rawValue && rawValue !== display
            ? `<div>
                <div class="stat-math-section-label">Exact stored value</div>
                <div class="stat-math-code">${escapeHtml(rawValue)}</div>
              </div>`
            : ""
        }
        ${
          formula
            ? `<div>
                <div class="stat-math-section-label">Formula</div>
                <div class="stat-math-code">${escapeHtml(formula)}</div>
              </div>`
            : ""
        }
        ${
          calculation
            ? `<div>
                <div class="stat-math-section-label">Exact math</div>
                <div class="stat-math-code stat-math-calc">${escapeHtml(calculation)}</div>
              </div>`
            : ""
        }
        ${
          inputsRows
            ? `<div>
                <div class="stat-math-section-label">Raw inputs</div>
                <div class="stat-math-table-wrap">
                  <table class="stat-math-table">
                    <thead>
                      <tr>
                        <th>Input &amp; dataset</th>
                        <th class="num">Value</th>
                      </tr>
                    </thead>
                    <tbody>${inputsRows}</tbody>
                  </table>
                </div>
              </div>`
            : ""
        }
        ${
          scopeNote
            ? `<div>
                <div class="stat-math-section-label">Scope &amp; caveat</div>
                <div class="stat-math-scope">${escapeHtml(scopeNote)}</div>
              </div>`
            : ""
        }
      </div>
      <div class="stat-math-footer">
        ${sourceHtml ? `<div class="stat-math-source">Official source: ${sourceHtml}</div>` : ""}
        <div class="stat-math-meta">
          ${asOf ? `<span>Data period: ${escapeHtml(asOf)}</span>` : ""}
          ${genLabel ? `<span>Verified: ${escapeHtml(genLabel)}</span>` : ""}
        </div>
        <div class="stat-math-actions">
          <a class="stat-math-code-link" href="${escapeHtml(githubUrl)}" target="_blank" rel="noopener">Verify code on GitHub &#8599;</a>
          <button type="button" class="stat-math-copy-btn" data-stat-copy="${escapeHtml(statId)}">Copy citation</button>
        </div>
      </div>
    `;
  }

  function ensurePopoverEl() {
    if (popoverEl && popoverEl.isConnected) return popoverEl;
    if (typeof document === "undefined" || !document.body) return null;
    popoverEl = document.createElement("div");
    popoverEl.id = "stat-math-popover";
    popoverEl.className = "stat-math-popover";
    popoverEl.setAttribute("role", "dialog");
    popoverEl.setAttribute("aria-modal", "false");
    popoverEl.setAttribute("aria-label", "Calculation proof");
    popoverEl.hidden = true;
    document.body.appendChild(popoverEl);
    return popoverEl;
  }

  function dismissGlossaryPopoverIfOpen() {
    if (typeof document === "undefined") return;
    const gloss = document.querySelector(".abbr-popover");
    if (!gloss) return;
    const isVisible = !gloss.hidden && gloss.style.display !== "none" && gloss.offsetParent !== null;
    if (isVisible) {
      try {
        document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
      } catch {
        // Ignore in headless environments without KeyboardEvent constructor
      }
    }
  }

  function positionPopover(triggerEl) {
    if (!popoverEl || !triggerEl || typeof window === "undefined") return;
    if (window.innerWidth <= 640) {
      popoverEl.style.left = "";
      popoverEl.style.top = "";
      return;
    }

    const rect = triggerEl.getBoundingClientRect();
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const margin = 12;
    const gap = 8;

    const popW = Math.min(popoverEl.offsetWidth || 430, vw - margin * 2);
    const popH = popoverEl.offsetHeight || 320;

    let left = rect.left + rect.width / 2 - popW / 2;
    left = Math.max(margin, Math.min(vw - popW - margin, left));

    let top = rect.bottom + gap;
    if (top + popH > vh - margin && rect.top - gap - popH >= margin) {
      top = rect.top - gap - popH;
    } else {
      top = Math.max(margin, Math.min(vh - popH - margin, top));
    }

    popoverEl.style.left = `${Math.round(left)}px`;
    popoverEl.style.top = `${Math.round(top)}px`;
  }

  function closePopover(returnFocus) {
    const prev = activeTrigger;
    if (prev) {
      prev.setAttribute("aria-expanded", "false");
      activeTrigger = null;
    }
    if (popoverEl) {
      popoverEl.hidden = true;
      popoverEl.style.visibility = "";
    }
    if (returnFocus && prev && typeof prev.focus === "function") {
      try {
        prev.focus({ preventScroll: true });
      } catch {
        prev.focus();
      }
    }
  }

  function resolveEntryForTrigger(triggerEl, registry) {
    const reg = registry || cachedRegistry;
    const statId = (triggerEl.getAttribute("data-stat") || "").trim();
    if (statId && reg && reg.stats && reg.stats[statId]) {
      return { id: statId, entry: reg.stats[statId], generatedAt: reg.generated_at };
    }
    const srcInfo = resolvedSrcMap.get(triggerEl);
    if (srcInfo) {
      return { id: srcInfo.id, entry: srcInfo.entry, generatedAt: srcInfo.generatedAt || reg?.generated_at };
    }
    return null;
  }

  function openForTrigger(triggerEl, registry) {
    if (!triggerEl) return;
    const resolved = resolveEntryForTrigger(triggerEl, registry);
    if (!resolved || !resolved.entry) return;

    if (activeTrigger === triggerEl && popoverEl && !popoverEl.hidden) {
      closePopover(false);
      return;
    }

    closePopover(false);
    dismissGlossaryPopoverIfOpen();

    const pop = ensurePopoverEl();
    if (!pop) return;

    // Populate and position BEFORE revealing so the browser never paints or scrolls to an unpositioned dialog
    pop.style.visibility = "hidden";
    pop.style.left = "0px";
    pop.style.top = "0px";
    pop.innerHTML = renderPopoverHtml(resolved.id, resolved.entry, resolved.generatedAt);
    pop.hidden = false;
    activeTrigger = triggerEl;
    justOpenedUntil = Date.now() + 250;
    triggerEl.setAttribute("aria-expanded", "true");

    positionPopover(triggerEl);
    pop.style.visibility = "visible";

    const closeBtn = pop.querySelector(".stat-math-close");
    if (closeBtn) {
      closeBtn.addEventListener("click", (e) => {
        e.preventDefault();
        e.stopPropagation();
        closePopover(true);
      });
    }

    const copyBtn = pop.querySelector(".stat-math-copy-btn");
    if (copyBtn) {
      copyBtn.addEventListener("click", (e) => {
        e.preventDefault();
        e.stopPropagation();
        const citation = buildCitationText(resolved.id, resolved.entry, resolved.generatedAt);
        const showCopied = () => {
          copyBtn.textContent = "Copied!";
          setTimeout(() => {
            if (copyBtn.isConnected) copyBtn.textContent = "Copy citation";
          }, 1800);
        };
        if (typeof navigator !== "undefined" && navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
          navigator.clipboard.writeText(citation).then(showCopied).catch(showCopied);
        } else if (typeof document !== "undefined" && document.body) {
          try {
            const ta = document.createElement("textarea");
            ta.value = citation;
            ta.style.position = "fixed";
            ta.style.top = "0";
            ta.style.left = "0";
            ta.style.opacity = "0";
            document.body.appendChild(ta);
            try { ta.focus({ preventScroll: true }); } catch {}
            ta.select();
            document.execCommand("copy");
            document.body.removeChild(ta);
            showCopied();
          } catch {
            // Clipboard unavailable
          }
        }
      });
    }
  }

  function bindGlobalListeners() {
    if (globalListenersBound || typeof document === "undefined" || typeof window === "undefined") return;
    globalListenersBound = true;

    // Prevent browser focus-auto-scroll when clicking a dotted-underlined [tabindex="0"] stat
    document.addEventListener("mousedown", (e) => {
      const target = e.target;
      const trigger = target && typeof target.closest === "function" ? target.closest(".stat-verifiable") : null;
      if (trigger) {
        e.preventDefault();
      }
    });

    document.addEventListener("click", (e) => {
      const target = e.target;
      const trigger = target && typeof target.closest === "function" ? target.closest(".stat-verifiable") : null;
      if (trigger) {
        e.preventDefault();
        e.stopPropagation();
        openForTrigger(trigger, cachedRegistry);
        return;
      }
      if (activeTrigger && popoverEl && !popoverEl.hidden) {
        if (!popoverEl.contains(target)) {
          closePopover(false);
        }
      }
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && activeTrigger && popoverEl && !popoverEl.hidden) {
        e.preventDefault();
        closePopover(true);
        return;
      }
      if (e.key === "Enter" || e.key === " ") {
        const target = e.target;
        const trigger = target && typeof target.closest === "function" ? target.closest(".stat-verifiable") : null;
        if (trigger) {
          e.preventDefault();
          e.stopPropagation();
          openForTrigger(trigger, cachedRegistry);
        }
      }
    });

    if (typeof window.addEventListener === "function") {
      window.addEventListener(
        "resize",
        () => {
          if (activeTrigger && popoverEl && !popoverEl.hidden) {
            positionPopover(activeTrigger);
          }
        },
        { passive: true }
      );

      window.addEventListener(
        "scroll",
        () => {
          if (!activeTrigger || !popoverEl || popoverEl.hidden) return;
          if (Date.now() < justOpenedUntil) return;
          if (window.innerWidth <= 640) return;
          if (!activeTrigger.isConnected) {
            closePopover(false);
            return;
          }
          const rect = activeTrigger.getBoundingClientRect();
          if (rect.bottom < 0 || rect.top > window.innerHeight) {
            closePopover(false);
          } else {
            positionPopover(activeTrigger);
          }
        },
        { passive: true, capture: true }
      );
    }
  }

  function updateStatElementText(el, displayText) {
    const numSpan = typeof el.querySelector === "function" ? el.querySelector(":scope > .num") : null;
    if (numSpan) {
      numSpan.textContent = displayText;
      return;
    }
    el.textContent = displayText;
  }

  function isInsideLinkOrButton(el) {
    const tag = (el.tagName || "").toUpperCase();
    if (tag === "A" || tag === "BUTTON") return true;
    if (typeof el.closest === "function") {
      return Boolean(el.closest("a, button"));
    }
    return false;
  }

  function makeVerifiable(el, id, entry) {
    if (isInsideLinkOrButton(el)) return;
    if (el.classList && typeof el.classList.add === "function") {
      el.classList.add("stat-verifiable");
    }
    const display = entry.display != null ? String(entry.display) : (entry.value != null ? String(entry.value) : "");
    el.setAttribute("tabindex", "0");
    el.setAttribute("role", "button");
    el.setAttribute("aria-haspopup", "dialog");
    if (!el.getAttribute("aria-expanded")) {
      el.setAttribute("aria-expanded", "false");
    }
    el.setAttribute("title", "Click or tap for formula & official source");
    el.setAttribute("aria-label", `${display || entry.label || id}: click for calculation and official source`);
  }

  function hydrateDirectSrcElements(registry, scope, datasetsByKey) {
    if (!registry || !registry.datasets || !scope || typeof scope.querySelectorAll !== "function") return 0;
    const srcEls = Array.from(scope.querySelectorAll("[data-src]"));
    let count = 0;

    for (const el of srcEls) {
      const spec = (el.getAttribute("data-src") || "").trim();
      const colonIdx = spec.indexOf(":");
      if (colonIdx <= 0) continue;
      const dsKey = spec.slice(0, colonIdx).trim();
      const jsonPath = spec.slice(colonIdx + 1).trim();
      if (!dsKey || !jsonPath) continue;

      const dsMeta = registry.datasets[dsKey];
      const dsData = datasetsByKey ? datasetsByKey[dsKey] : null;
      if (!dsMeta || !dsData) continue;

      const rawVal = resolveJsonPath(dsData, jsonPath);
      if (rawVal === undefined || rawVal === null) continue;

      const display = formatSrcValue(rawVal, el);
      if (display !== "") {
        updateStatElementText(el, display);
      }

      const fileLabel = dsMeta.file || `${dsKey}.json`;
      const label = (el.getAttribute("data-label") || humanisePathLabel(jsonPath)).trim();
      const scopeNote = (el.getAttribute("data-note") || "").trim();
      const entry = {
        kind: "direct_src",
        label,
        value: Number.isFinite(Number(rawVal)) ? Number(rawVal) : rawVal,
        display,
        raw_value: rawVal,
        dataset_path: `${fileLabel} \u2192 ${jsonPath}`,
        scope_note: scopeNote,
        source: dsMeta.source || dsKey,
        source_url: dsMeta.source_url || "",
        as_of: dsMeta.as_of || "",
        pipeline_script: dsMeta.pipeline_script || "pipeline/build_stats_registry.py",
      };

      resolvedSrcMap.set(el, {
        id: spec,
        entry,
        generatedAt: dsData.generated_at || registry.generated_at,
      });
      makeVerifiable(el, spec, entry);
      if (el.dataset) el.dataset.statHydrated = "true";
      count += 1;
    }

    const srcBarEls = Array.from(scope.querySelectorAll("[data-src-bar]"));
    for (const bar of srcBarEls) {
      const spec = (bar.getAttribute("data-src-bar") || "").trim();
      const colonIdx = spec.indexOf(":");
      if (colonIdx <= 0) continue;
      const dsKey = spec.slice(0, colonIdx).trim();
      const jsonPath = spec.slice(colonIdx + 1).trim();
      const dsData = datasetsByKey ? datasetsByKey[dsKey] : null;
      if (!dsData) continue;
      const rawVal = resolveJsonPath(dsData, jsonPath);
      if (rawVal === undefined || rawVal === null || !Number.isFinite(Number(rawVal))) continue;
      const rawMax = parseFloat(bar.getAttribute("data-stat-max"));
      const maxVal = Number.isFinite(rawMax) && rawMax > 0 ? rawMax : 100;
      const pct = Math.max(0, Math.min(100, (Number(rawVal) / maxVal) * 100));
      if (bar.style) bar.style.width = `${pct.toFixed(1)}%`;
    }

    return count;
  }

  function hydrateStats(registry, root, datasetsByKey) {
    if (!registry || typeof registry !== "object") return 0;
    cachedRegistry = registry;
    const scope = root || (typeof document !== "undefined" ? document : null);
    if (!scope || typeof scope.querySelectorAll !== "function") return 0;

    let hydratedCount = 0;
    if (registry.stats && typeof registry.stats === "object") {
      const statEls = Array.from(scope.querySelectorAll("[data-stat]"));
      for (const el of statEls) {
        const statId = (el.getAttribute("data-stat") || "").trim();
        if (!statId) continue;
        const entry = registry.stats[statId];
        if (!entry) continue;

        if (entry.display != null) {
          updateStatElementText(el, String(entry.display));
        }
        makeVerifiable(el, statId, entry);
        if (el.dataset) el.dataset.statHydrated = "true";
        hydratedCount += 1;
      }

      const barEls = Array.from(scope.querySelectorAll("[data-stat-bar]"));
      for (const bar of barEls) {
        const statId = (bar.getAttribute("data-stat-bar") || "").trim();
        if (!statId) continue;
        const entry = registry.stats[statId];
        if (!entry || entry.value == null || !Number.isFinite(Number(entry.value))) continue;
        const rawMax = parseFloat(bar.getAttribute("data-stat-max"));
        const maxVal = Number.isFinite(rawMax) && rawMax > 0 ? rawMax : 100;
        const pct = Math.max(0, Math.min(100, (Number(entry.value) / maxVal) * 100));
        if (bar.style) {
          bar.style.width = `${pct.toFixed(1)}%`;
        }
      }
    }

    if (datasetsByKey && registry.datasets) {
      hydratedCount += hydrateDirectSrcElements(registry, scope, datasetsByKey);
    }

    bindGlobalListeners();
    return hydratedCount;
  }

  async function init() {
    if (typeof document === "undefined") return;
    const hasTargets =
      document.querySelector("[data-stat]") ||
      document.querySelector("[data-stat-bar]") ||
      document.querySelector("[data-src]") ||
      document.querySelector("[data-src-bar]");
    if (!hasTargets) return;

    const registry = await fetchRegistryOnce();
    if (!registry) return;

    hydrateStats(registry, document);

    // Lazily fetch ONLY the official datasets referenced by [data-src] / [data-src-bar] on this page
    if (registry.datasets && typeof registry.datasets === "object") {
      const neededKeys = new Set();
      for (const el of document.querySelectorAll("[data-src], [data-src-bar]")) {
        const spec = (el.getAttribute("data-src") || el.getAttribute("data-src-bar") || "").trim();
        const colonIdx = spec.indexOf(":");
        if (colonIdx > 0) {
          const dsKey = spec.slice(0, colonIdx).trim();
          if (registry.datasets[dsKey]?.api_url) neededKeys.add(dsKey);
        }
      }
      if (neededKeys.size > 0) {
        const keysArr = Array.from(neededKeys);
        const results = await Promise.all(keysArr.map((k) => fetchDatasetOnce(registry.datasets[k].api_url)));
        const dsByKey = {};
        keysArr.forEach((k, idx) => {
          if (results[idx]) dsByKey[k] = results[idx];
        });
        hydrateDirectSrcElements(registry, document, dsByKey);
      }
    }
  }

  if (typeof window !== "undefined") {
    window.OpenAbundanceLiveStats = {
      hydrate: hydrateStats,
      resolveJsonPath,
      formatSrcValue,
      renderPopoverHtml,
      buildCitationText,
      openForTrigger,
      close: closePopover,
      fetchRegistry: fetchRegistryOnce,
    };
  }

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", init, { once: true });
    } else {
      init();
    }
  }
})();
