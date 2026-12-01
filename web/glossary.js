(() => {
  "use strict";

  // Plain-English glossary for civic, agency, and dataset abbreviations across openabundance.au.
  // Each entry has a canonical key, full expansion, and short plain-English explanation.
  const GLOSSARY = {
    ABN: {
      full: "Australian Business Number",
      desc: "Unique 11-digit identifier for registered Australian businesses, used to match public contracts, tax, emissions, and pay-gap records.",
    },
    ABS: {
      full: "Australian Bureau of Statistics",
      desc: "Australia's national statistical agency, publishing the Census, monthly building approvals, and socio-economic indexes.",
    },
    AEC: {
      full: "Australian Electoral Commission",
      desc: "Independent statutory agency that runs federal elections and publishes annual political donation disclosures.",
    },
    AIHW: {
      full: "Australian Institute of Health and Welfare",
      desc: "National agency publishing public hospital wait times (MyHospitals), preventable mortality, and health statistics.",
    },
    ANZSIC: {
      full: "Australian and New Zealand Standard Industrial Classification",
      desc: "Official industry classification codes used to group businesses and industrial facilities by sector.",
    },
    APH: {
      full: "Australian Parliament House",
      desc: "Official federal parliament portal publishing the Parliamentary Handbook, MP biographies, portfolios, and registers of interests.",
    },
    ASGS: {
      full: "Australian Statistical Geography Standard",
      desc: "The ABS geographic framework defining official statistical and electorate boundaries across Australia.",
    },
    ATO: {
      full: "Australian Taxation Office",
      desc: "Australia's federal revenue agency; publishes annual Corporate Tax Transparency reports for large entities.",
    },
    CED: {
      full: "Commonwealth Electoral Division",
      desc: "One of Australia's 150 federal House of Representatives electorates.",
    },
    CER: {
      full: "Clean Energy Regulator",
      desc: "Federal agency managing rooftop solar and battery registers (SRES) alongside corporate emissions reporting (NGER).",
    },
    CRA: {
      full: "Commonwealth Rent Assistance",
      desc: "Federal income-support payment helping eligible households with private rental housing costs.",
    },
    DA: {
      full: "Development Application",
      desc: "Formal application lodged with a local council or state planning portal to build, subdivide, or alter property.",
    },
    DCCEEW: {
      full: "Department of Climate Change, Energy, the Environment and Water",
      desc: "Federal department administering national environmental referrals (EPBC) and the National Pollutant Inventory (NPI).",
    },
    DSP: {
      full: "Disability Support Pension",
      desc: "Federal income-support payment for people with a permanent physical, intellectual, or psychiatric condition that limits work.",
    },
    DSS: {
      full: "Department of Social Services",
      desc: "Federal department publishing quarterly electorate counts for Rent Assistance, JobSeeker, DSP, and pensions.",
    },
    ED: {
      full: "Emergency Department",
      desc: "Public hospital emergency care; AIHW tracks the share of patients seen and completed within 4 hours.",
    },
    EPBC: {
      full: "Environment Protection and Biodiversity Conservation Act",
      desc: "Australia's national environmental law governing referrals and approvals for projects affecting protected habitats or species.",
    },
    FOI: {
      full: "Freedom of Information",
      desc: "Legal right to request official documents held by Australian government agencies.",
    },
    FTS5: {
      full: "Full-Text Search (SQLite FTS5)",
      desc: "Local full-text search index used on this site to search 2026 Hansard transcripts instantly.",
    },
    IRSAD: {
      full: "Index of Relative Socio-economic Advantage and Disadvantage",
      desc: "An ABS SEIFA score summarising area income, education, and occupation; 1,000 is the Australian average.",
    },
    IRSD: {
      full: "Index of Relative Socio-economic Disadvantage",
      desc: "An ABS SEIFA score measuring relative socio-economic disadvantage across areas; lower scores indicate greater disadvantage.",
    },
    KPI: {
      full: "Key Performance Indicator",
      desc: "A concrete, measurable benchmark used to check whether real-world delivery is improving or falling behind.",
    },
    NGER: {
      full: "National Greenhouse and Energy Reporting scheme",
      desc: "Mandatory annual federal register tracking greenhouse gas emissions and energy use by large Australian corporations.",
    },
    NPI: {
      full: "National Pollutant Inventory",
      desc: "Public federal register tracking industrial facilities that emit or transfer listed air, water, or land pollutants.",
    },
    OAIC: {
      full: "Office of the Australian Information Commissioner",
      desc: "Independent agency overseeing Freedom of Information (FOI) performance and privacy law compliance.",
    },
    OCDS: {
      full: "Open Contracting Data Standard",
      desc: "Open data standard used by AusTender to publish federal government procurement contracts.",
    },
    ODbL: {
      full: "Open Database License",
      desc: "Open data licence used by OpenStreetMap requiring attribution and open sharing of adapted map databases.",
    },
    OECD: {
      full: "Organisation for Economic Co-operation and Development",
      desc: "International economic body of 38 member countries (including Australia) that publishes the Better Life Index and comparative public-policy benchmarks.",
    },
    OSM: {
      full: "OpenStreetMap",
      desc: "Community-built, open-source map of the world used as an optional street context basemap here.",
    },
    PV: {
      full: "Photovoltaic",
      desc: "Solar panels that convert sunlight directly into electricity.",
    },
    SA2: {
      full: "Statistical Area Level 2",
      desc: "Medium-sized ABS neighbourhood unit (typically 3,000 to 25,000 residents) used for building approvals and Census stats.",
    },
    SEIFA: {
      full: "Socio-Economic Indexes for Areas",
      desc: "ABS rankings comparing relative socio-economic conditions across Australian areas (national average = 1,000).",
    },
    SEQ: {
      full: "South East Queensland",
      desc: "Region covering Greater Brisbane, Moreton Bay, Gold Coast, Sunshine Coast, Ipswich, and surrounding councils.",
    },
    SNIS: {
      full: "Sistema Nacional Integrado de Salud",
      desc: "Uruguay's National Integrated Health System, providing universal healthcare coverage.",
    },
    SRES: {
      full: "Small-scale Renewable Energy Scheme",
      desc: "Federal scheme that records rooftop solar and home battery installations by postcode.",
    },
    WGEA: {
      full: "Workplace Gender Equality Agency",
      desc: "Federal agency publishing annual employer gender pay gap figures for Australian organisations with 100 or more staff.",
    },
  };

  // Plural aliases map back to their canonical glossary key.
  const ALIASES = {
    ABNs: "ABN",
    CEDs: "CED",
    DAs: "DA",
    FOIs: "FOI",
    KPIs: "KPI",
    SA2s: "SA2",
  };

  const TOKENS = [...Object.keys(GLOSSARY), ...Object.keys(ALIASES)].sort(
    (a, b) => b.length - a.length
  );
  const TOKEN_RE = new RegExp(`\\b(${TOKENS.join("|")})\\b`, "g");

  const SKIP_TAGS = new Set([
    "SCRIPT",
    "STYLE",
    "NOSCRIPT",
    "CODE",
    "PRE",
    "TEXTAREA",
    "INPUT",
    "SELECT",
    "OPTION",
    "TITLE",
    "SVG",
    "MATH",
    "KBD",
  ]);

  const INTERACTIVE_SELECTOR = "a, button, summary, label";
  const BLOCK_SELECTOR =
    "p, li, td, th, h1, h2, h3, h4, blockquote, .card, .evidence-card, .metric-box, .pillar-btn, .attribution, .notice, .kpi-callout, .note-box, .license-item, .physical-mini-row, .stat-card";

  // Keep 'ED' strictly to hospital/emergency department phrasing to avoid false matches.
  function isValidMatch(token, fullText, matchIndex) {
    if (token !== "ED") return true;
    const before = fullText.slice(Math.max(0, matchIndex - 28), matchIndex);
    const after = fullText.slice(matchIndex + token.length, matchIndex + token.length + 28);
    return (
      /\b(hospital|public|emergency)\b/i.test(before) ||
      /^\s*(4-?hr|within|wait|patient|presentation|care|triage|on-time)/i.test(after)
    );
  }

  function resolveKey(token) {
    return ALIASES[token] || token;
  }

  function getBlockContainer(el) {
    return el.closest(BLOCK_SELECTOR) || el.parentElement || document.body;
  }

  function enhanceRoot(root) {
    if (!root || root.nodeType !== Node.ELEMENT_NODE) return;
    if (
      root.closest(".abbr-term, .abbr-popover, #hover-card, .leaflet-tooltip") ||
      SKIP_TAGS.has(root.tagName)
    ) {
      return;
    }

    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
      acceptNode(node) {
        if (!node.nodeValue || !TOKEN_RE.test(node.nodeValue)) {
          TOKEN_RE.lastIndex = 0;
          return NodeFilter.FILTER_REJECT;
        }
        TOKEN_RE.lastIndex = 0;

        const parent = node.parentElement;
        if (!parent) return NodeFilter.FILTER_REJECT;
        if (SKIP_TAGS.has(parent.tagName)) return NodeFilter.FILTER_REJECT;
        if (parent.closest(".abbr-term, .abbr-popover, #hover-card, .leaflet-tooltip, svg, code, pre")) {
          return NodeFilter.FILTER_REJECT;
        }
        return NodeFilter.FILTER_ACCEPT;
      },
    });

    const textNodes = [];
    let current;
    while ((current = walker.nextNode())) {
      textNodes.push(current);
    }

    // Track abbreviations already enhanced inside each logical block to avoid visual clutter.
    const seenByBlock = new WeakMap();

    for (const textNode of textNodes) {
      const parent = textNode.parentElement;
      if (!parent || !textNode.isConnected) continue;

      const block = getBlockContainer(parent);
      let seen = seenByBlock.get(block);
      if (!seen) {
        seen = new Set();
        block.querySelectorAll(".abbr-info[data-abbr]").forEach((btn) => {
          seen.add(btn.getAttribute("data-abbr"));
        });
        seenByBlock.set(block, seen);
      }

      const text = textNode.nodeValue;
      TOKEN_RE.lastIndex = 0;
      let match;
      let lastIdx = 0;
      let frag = null;
      const insideInteractive = Boolean(parent.closest(INTERACTIVE_SELECTOR));

      while ((match = TOKEN_RE.exec(text)) !== null) {
        const token = match[1];
        const key = resolveKey(token);
        if (!GLOSSARY[key]) continue;
        if (seen.has(key)) continue;
        if (!isValidMatch(token, text, match.index)) continue;

        seen.add(key);

        if (!frag) frag = document.createDocumentFragment();
        if (match.index > lastIdx) {
          frag.appendChild(document.createTextNode(text.slice(lastIdx, match.index)));
        }

        const wrap = document.createElement("span");
        wrap.className = "abbr-term";
        wrap.appendChild(document.createTextNode(token));

        const trigger = document.createElement(insideInteractive ? "span" : "button");
        trigger.className = "abbr-info";
        if (insideInteractive) {
          trigger.setAttribute("role", "button");
          trigger.setAttribute("tabindex", "0");
        } else {
          trigger.type = "button";
        }
        trigger.dataset.abbr = key;
        trigger.setAttribute("aria-label", `Explain ${key} (${GLOSSARY[key].full})`);
        trigger.setAttribute("aria-expanded", "false");
        trigger.setAttribute("aria-haspopup", "dialog");
        trigger.textContent = "i";

        wrap.appendChild(trigger);
        frag.appendChild(wrap);
        lastIdx = match.index + token.length;
      }

      if (frag) {
        if (lastIdx < text.length) {
          frag.appendChild(document.createTextNode(text.slice(lastIdx)));
        }
        parent.replaceChild(frag, textNode);
      }
    }
  }

  // Single shared floating popover attached to document.body
  let popoverEl = null;
  let activeTrigger = null;
  let pinned = false;
  let hideTimer = null;

  function ensurePopover() {
    if (popoverEl) return popoverEl;
    popoverEl = document.createElement("div");
    popoverEl.className = "abbr-popover";
    popoverEl.setAttribute("role", "dialog");
    popoverEl.setAttribute("aria-live", "polite");
    popoverEl.innerHTML =
      '<div class="abbr-popover-head">' +
      '  <span class="abbr-popover-code"></span>' +
      '  <button type="button" class="abbr-popover-close" aria-label="Close explanation">&times;</button>' +
      "</div>" +
      '<p class="abbr-popover-title"></p>' +
      '<p class="abbr-popover-desc"></p>';

    popoverEl.querySelector(".abbr-popover-close").addEventListener("click", (e) => {
      e.stopPropagation();
      closePopover();
    });

    popoverEl.addEventListener("pointerenter", (e) => {
      if (e.pointerType === "mouse") cancelHide();
    });

    popoverEl.addEventListener("pointerleave", (e) => {
      if (e.pointerType === "mouse" && !pinned) scheduleHide();
    });

    document.body.appendChild(popoverEl);
    return popoverEl;
  }

  function cancelHide() {
    if (hideTimer) {
      clearTimeout(hideTimer);
      hideTimer = null;
    }
  }

  function scheduleHide() {
    cancelHide();
    hideTimer = setTimeout(() => {
      if (!pinned) closePopover();
    }, 150);
  }

  function positionPopover(trigger) {
    const pop = ensurePopover();
    const rect = trigger.getBoundingClientRect();
    const margin = 12;
    const gap = 8;

    // Measure after content update
    const popRect = pop.getBoundingClientRect();
    const popW = popRect.width || 300;
    const popH = popRect.height || 110;

    let left = rect.left + rect.width / 2 - popW / 2;
    left = Math.max(margin, Math.min(window.innerWidth - popW - margin, left));

    let top = rect.bottom + gap;
    if (top + popH > window.innerHeight - margin && rect.top - gap - popH >= margin) {
      top = rect.top - gap - popH;
    } else if (top + popH > window.innerHeight - margin) {
      top = Math.max(margin, window.innerHeight - popH - margin);
    }

    pop.style.left = `${Math.round(left)}px`;
    pop.style.top = `${Math.round(top)}px`;
  }

  function openPopover(trigger, shouldPin) {
    const key = trigger.dataset.abbr;
    const entry = GLOSSARY[key];
    if (!entry) return;

    cancelHide();

    if (activeTrigger && activeTrigger !== trigger) {
      activeTrigger.setAttribute("aria-expanded", "false");
    }

    const pop = ensurePopover();
    pop.querySelector(".abbr-popover-code").textContent = key;
    pop.querySelector(".abbr-popover-title").textContent = entry.full;
    pop.querySelector(".abbr-popover-desc").textContent = entry.desc;

    activeTrigger = trigger;
    pinned = Boolean(shouldPin);
    trigger.setAttribute("aria-expanded", "true");

    pop.classList.add("is-open");
    positionPopover(trigger);
  }

  function closePopover() {
    cancelHide();
    if (activeTrigger) {
      activeTrigger.setAttribute("aria-expanded", "false");
      activeTrigger = null;
    }
    pinned = false;
    if (popoverEl) {
      popoverEl.classList.remove("is-open");
    }
  }

  function bindGlobalEvents() {
    // Desktop hover
    document.addEventListener(
      "pointerenter",
      (e) => {
        if (e.pointerType !== "mouse") return;
        const trigger = e.target.closest?.(".abbr-info");
        if (!trigger) return;
        if (!pinned || activeTrigger === trigger) {
          openPopover(trigger, false);
        }
      },
      true
    );

    document.addEventListener(
      "pointerleave",
      (e) => {
        if (e.pointerType !== "mouse") return;
        const trigger = e.target.closest?.(".abbr-info");
        if (!trigger) return;
        if (!pinned && activeTrigger === trigger) {
          scheduleHide();
        }
      },
      true
    );

    // Tap / click toggle (works on mobile & desktop, and prevents parent link/button/summary activation)
    document.addEventListener(
      "click",
      (e) => {
        const trigger = e.target.closest?.(".abbr-info");
        if (trigger) {
          e.preventDefault();
          e.stopPropagation();
          if (activeTrigger === trigger && pinned) {
            closePopover();
          } else {
            openPopover(trigger, true);
          }
          return;
        }
        if (popoverEl && popoverEl.contains(e.target)) {
          return;
        }
        if (activeTrigger) {
          closePopover();
        }
      },
      true
    );

    // Keyboard activation & Escape dismiss
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && activeTrigger) {
        const prev = activeTrigger;
        closePopover();
        prev.focus?.();
        return;
      }
      if (e.key === "Enter" || e.key === " ") {
        const trigger = e.target.closest?.(".abbr-info");
        if (trigger) {
          e.preventDefault();
          e.stopPropagation();
          if (activeTrigger === trigger && pinned) {
            closePopover();
          } else {
            openPopover(trigger, true);
          }
        }
      }
    });

    // Reposition on resize; dismiss unpinned hover or reposition pinned on scroll
    window.addEventListener(
      "resize",
      () => {
        if (activeTrigger) positionPopover(activeTrigger);
      },
      { passive: true }
    );

    window.addEventListener(
      "scroll",
      () => {
        if (!activeTrigger) return;
        if (!activeTrigger.isConnected) {
          closePopover();
          return;
        }
        const rect = activeTrigger.getBoundingClientRect();
        if (rect.bottom < 0 || rect.top > window.innerHeight) {
          closePopover();
        } else {
          positionPopover(activeTrigger);
        }
      },
      { passive: true, capture: true }
    );
  }

  function startObserver() {
    let pendingRoots = new Set();
    let scheduled = false;

    const flush = () => {
      scheduled = false;
      const roots = Array.from(pendingRoots);
      pendingRoots.clear();
      for (const node of roots) {
        if (node.isConnected) enhanceRoot(node);
      }
    };

    const observer = new MutationObserver((mutations) => {
      for (const m of mutations) {
        for (const added of m.addedNodes) {
          if (added.nodeType === Node.ELEMENT_NODE) {
            if (
              added.classList.contains("abbr-term") ||
              added.classList.contains("abbr-popover")
            ) {
              continue;
            }
            pendingRoots.add(added);
          } else if (added.nodeType === Node.TEXT_NODE && added.parentElement) {
            pendingRoots.add(added.parentElement);
          }
        }
      }
      if (pendingRoots.size && !scheduled) {
        scheduled = true;
        requestAnimationFrame(flush);
      }
    });

    observer.observe(document.body, { childList: true, subtree: true });
  }

  function init() {
    enhanceRoot(document.body);
    bindGlobalEvents();
    startObserver();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init, { once: true });
  } else {
    init();
  }
})();
