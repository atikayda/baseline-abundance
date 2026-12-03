(() => {
  "use strict";

  // Glossary of civic, agency, and dataset abbreviations used across openabundance.au.
  // Each entry has a canonical key, full expansion, and short explanation.
  const GLOSSARY = {
    ABN: {
      full: "Australian Business Number",
      desc: "Unique 11-digit identifier for registered Australian businesses, used to match public contracts, tax, emissions, and pay-gap records.",
    },
    ABS: {
      full: "Australian Bureau of Statistics",
      desc: "Australia's national statistical agency, publishing the Census, monthly building approvals, and socio-economic indexes.",
    },
    ACARA: {
      full: "Australian Curriculum, Assessment and Reporting Authority",
      desc: "Independent statutory authority publishing national school data, including ICSEA, enrolments, and teaching staff across Australian schools.",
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
    ASR: {
      full: "Age-Standardised Rate",
      desc: "Mortality or health rate adjusted to a standard age structure so areas with older populations can be compared fairly with younger areas.",
    },
    ATO: {
      full: "Australian Taxation Office",
      desc: "Australia's federal revenue agency; publishes annual Corporate Tax Transparency and postcode individual income/rental taxation statistics.",
    },
    AWE: {
      full: "Average Weekly Earnings",
      desc: "ABS survey measuring average gross weekly earnings for full-time and all Australian employees.",
    },
    BOM: {
      full: "Bureau of Meteorology",
      desc: "Australia's national weather, climate, and water agency, publishing basin-level catchment storage and river flow data.",
    },
    CBD: {
      full: "Central Business District",
      desc: "Main commercial centre of an Australian city.",
    },
    CBS: {
      full: "Consumer and Business Services (SA)",
      desc: "South Australian government agency publishing official private residential rental bond statistics.",
    },
    CED: {
      full: "Commonwealth Electoral Division",
      desc: "One of Australia's 150 federal House of Representatives electorates.",
    },
    CER: {
      full: "Clean Energy Regulator",
      desc: "Federal agency managing rooftop solar and battery registers (SRES) alongside corporate emissions reporting (NGER).",
    },
    CPI: {
      full: "Consumer Price Index",
      desc: "ABS quarterly measure of consumer price inflation across Australian capital cities, including rents paid by tenants.",
    },
    CRA: {
      full: "Commonwealth Rent Assistance",
      desc: "Federal income-support payment helping eligible households with private rental housing costs.",
    },
    CSHC: {
      full: "Commonwealth Seniors Health Card",
      desc: "Federal concession card helping eligible retirees with cheaper medicines and healthcare.",
    },
    DA: {
      full: "Development Application",
      desc: "Formal application lodged with a local council or state planning portal to build, subdivide, or alter property.",
    },
    DCCEEW: {
      full: "Department of Climate Change, Energy, the Environment and Water",
      desc: "Federal department administering national environmental referrals (EPBC) and the National Pollutant Inventory (NPI).",
    },
    DEWR: {
      full: "Department of Employment and Workplace Relations",
      desc: "Federal department overseeing employment services, skills, and workplace relations (parent portfolio of Jobs and Skills Australia).",
    },
    DFFH: {
      full: "Department of Families, Fairness and Housing (VIC)",
      desc: "Victorian government department publishing the quarterly Victorian Rental Report from residential bond lodgements.",
    },
    DoHDA: {
      full: "Department of Health, Disability and Ageing",
      desc: "Australian Government health department publishing national health workforce (NHWDS) and Medicare datasets.",
    },
    DPLH: {
      full: "Department of Planning, Lands and Heritage (WA)",
      desc: "Western Australian state planning department publishing Region Scheme applications and planning areas via SLIP.",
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
    ERP: {
      full: "Estimated Resident Population",
      desc: "Official ABS annual population count for each Australian area, used to compare population growth against new housing approvals.",
    },
    FOI: {
      full: "Freedom of Information",
      desc: "Legal right to request official documents held by Australian government agencies.",
    },
    FTE: {
      full: "Full-Time Equivalent",
      desc: "Standardised workforce measure combining full-time and part-time hours into full-time equivalents (for NHWDS medical practitioners, 1.0 FTE equals 40 hours per week).",
    },
    FTS5: {
      full: "Full-Text Search (SQLite FTS5)",
      desc: "Local full-text search index used on this site to search 2026 Hansard transcripts instantly.",
    },
    GDP: {
      full: "Gross Domestic Product",
      desc: "Total value of goods and services produced in Australia. Aggregate GDP can grow from population growth even while GDP per person stalls or falls.",
    },
    GP: {
      full: "General Practitioner",
      desc: "Community primary-care medical doctor providing general medical consultations, preventative care, and referrals.",
    },
    HCC: {
      full: "Health Care Card",
      desc: "Centrelink concession card providing cheaper medicines and healthcare concessions for eligible low-income households.",
    },
    "HECS-HELP": {
      full: "Higher Education Contribution Scheme and Higher Education Loan Program",
      desc: "Australian income-contingent student loan scheme covering university tuition fees, repaid through the tax system above the income threshold.",
    },
    HECS: {
      full: "Higher Education Contribution Scheme",
      desc: "Australian government student loan scheme for university tuition fees, repaid through the tax system above the income threshold.",
    },
    HELP: {
      full: "Higher Education Loan Program",
      desc: "Umbrella scheme covering Australian income-contingent student loans, including HECS-HELP, FEE-HELP, and SA-HELP.",
    },
    ICSEA: {
      full: "Index of Community Socio-Educational Advantage",
      desc: "ACARA scale measuring the socio-educational background of a school's student body, where 1,000 is the national average.",
    },
    IEO: {
      full: "Index of Education and Occupation",
      desc: "An ABS SEIFA index summarising local educational qualifications and occupational skill levels.",
    },
    IER: {
      full: "Index of Economic Resources",
      desc: "An ABS SEIFA index summarising household income, housing wealth, and financial resources in an area.",
    },
    ILO: {
      full: "International Labour Organization",
      desc: "UN agency setting the standard labour-force survey definitions used by the ABS (where working 1 paid hour counts as employed).",
    },
    IRSAD: {
      full: "Index of Relative Socio-economic Advantage and Disadvantage",
      desc: "An ABS SEIFA score summarising area income, education, and occupation; 1,000 is the Australian average.",
    },
    IRSD: {
      full: "Index of Relative Socio-economic Disadvantage",
      desc: "An ABS SEIFA score measuring relative socio-economic disadvantage across areas; lower scores indicate greater disadvantage.",
    },
    JSA: {
      full: "Jobs and Skills Australia",
      desc: "Independent federal agency providing workforce analysis and quarterly Small Area Labour Markets (SALM) unemployment estimates.",
    },
    KPI: {
      full: "Key Performance Indicator",
      desc: "A measurable indicator used to track whether public services and infrastructure are keeping up.",
    },
    LBOTE: {
      full: "Language Background Other Than English",
      desc: "Students who speak, or whose parents speak, a language other than English at home, as reported by ACARA.",
    },
    LCI: {
      full: "Living Cost Indexes",
      desc: "ABS quarterly index tracking changes in out-of-pocket living costs (including mortgage interest charges) by household type.",
    },
    LGA: {
      full: "Local Government Area",
      desc: "Official geographic boundary of a local city, town, or regional council.",
    },
    LULUCF: {
      full: "Land Use, Land-Use Change and Forestry",
      desc: "Greenhouse gas inventory category covering land clearing and forest regrowth carbon sinks; included in Australia's headline net Paris figures.",
    },
    LVR: {
      full: "Loan-to-Value Ratio",
      desc: "Percentage of a property's purchase price borrowed as a mortgage (for example, 80% LVR means a 20% deposit).",
    },
    MORT: {
      full: "Mortality Over Regions and Time (AIHW)",
      desc: "Official AIHW regional mortality dataset tracking all-cause deaths, premature deaths, and potentially avoidable deaths across Australia.",
    },
    NGER: {
      full: "National Greenhouse and Energy Reporting scheme",
      desc: "Mandatory annual federal register tracking greenhouse gas emissions and energy use by large Australian corporations.",
    },
    NHWDS: {
      full: "National Health Workforce Dataset",
      desc: "Official Department of Health, Disability and Ageing dataset combining AHPRA practitioner registrations and annual workforce surveys by location, specialty, and FTE.",
    },
    NPI: {
      full: "National Pollutant Inventory",
      desc: "Public federal register tracking industrial facilities that emit or transfer listed air, water, or land pollutants.",
    },
    NTLIS: {
      full: "Northern Territory Land Information System",
      desc: "Northern Territory Government portal publishing territory-wide development and planning exhibition notices.",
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
    PAD: {
      full: "Potentially Avoidable Deaths",
      desc: "Deaths under age 75 from conditions considered preventable or treatable through timely primary care, screening, or hospital treatment.",
    },
    PC: {
      full: "Productivity Commission",
      desc: "Australian Government independent research and advisory body publishing the annual Report on Government Services (RoGS).",
    },
    PCC: {
      full: "Pensioner Concession Card",
      desc: "Centrelink concession card providing eligible pensioners discounts on medicines, healthcare, and household bills.",
    },
    PHC: {
      full: "Primary Health Care",
      desc: "AIHW reporting series covering Medicare-subsidised GP, specialist, and allied health services across local areas.",
    },
    POA: {
      full: "Postal Area",
      desc: "ABS statistical geography approximating Australia Post postcodes for mapping Census, ATO, and energy datasets.",
    },
    PPS: {
      full: "Parenting Payment Single",
      desc: "Services Australia income support payment for single principal carers of young children.",
    },
    PV: {
      full: "Photovoltaic",
      desc: "Solar panels that convert sunlight directly into electricity.",
    },
    PYLL: {
      full: "Potential Years of Life Lost",
      desc: "Years of life lost when deaths occur before age 75, measured per 1,000 residents.",
    },
    RBA: {
      full: "Reserve Bank of Australia",
      desc: "Australia's central bank; sets the official cash rate and publishes average owner-occupier and investor housing loan rates.",
    },
    RoGS: {
      full: "Report on Government Services",
      desc: "Annual Productivity Commission benchmark comparing state, territory, and federal public services including schools, childcare, and health.",
    },
    SA2: {
      full: "Statistical Area Level 2",
      desc: "Medium-sized ABS neighbourhood unit (typically 3,000 to 25,000 residents) used for building approvals, SALM unemployment, and Census stats.",
    },
    SA3: {
      full: "Statistical Area Level 3",
      desc: "Regional ABS area (340 across Australia, typically 30,000 to 130,000 residents) used by AIHW for local Medicare and mortality reporting.",
    },
    SALM: {
      full: "Small Area Labour Markets",
      desc: "Quarterly Jobs and Skills Australia dataset estimating local unemployment rates and labour force counts across Australian SA2s and LGAs.",
    },
    SEA: {
      full: "Socio-Educational Advantage",
      desc: "The four student background quarters (bottom to top) reported by ACARA for every Australian school.",
    },
    SEIFA: {
      full: "Socio-Economic Indexes for Areas",
      desc: "ABS rankings comparing relative socio-economic conditions across Australian areas (national average = 1,000).",
    },
    SEQ: {
      full: "South East Queensland",
      desc: "Region covering Greater Brisbane, Moreton Bay, Gold Coast, Sunshine Coast, Ipswich, and surrounding councils.",
    },
    SLIP: {
      full: "Shared Location Information Platform (WA)",
      desc: "Western Australian Government open spatial data platform hosting official planning and land datasets.",
    },
    SNIS: {
      full: "Sistema Nacional Integrado de Salud",
      desc: "Uruguay's National Integrated Health System, providing universal healthcare coverage.",
    },
    SPEAR: {
      full: "Streamlined Planning through Electronic Applications and Referrals",
      desc: "Victorian Government statewide electronic planning portal covering 82 Victorian councils.",
    },
    SRES: {
      full: "Small-scale Renewable Energy Scheme",
      desc: "Federal scheme that records rooftop solar and home battery installations by postcode.",
    },
    TAFE: {
      full: "Technical and Further Education",
      desc: "Public vocational education and training institutes across Australian states and territories.",
    },
    WFH: {
      full: "Work From Home",
      desc: "Share of employed residents who worked from home on Census day.",
    },
    WGEA: {
      full: "Workplace Gender Equality Agency",
      desc: "Federal agency publishing annual employer gender pay gap figures for Australian organisations with 100 or more staff.",
    },
    WPI: {
      full: "Wage Price Index",
      desc: "ABS quarterly index measuring changes in hourly wage rates across Australia, used to compare pay growth against housing costs.",
    },
  };

  // Plural aliases map back to their canonical glossary key.
  const ALIASES = {
    ABNs: "ABN",
    CBDs: "CBD",
    CEDs: "CED",
    DAs: "DA",
    FOIs: "FOI",
    GPs: "GP",
    KPIs: "KPI",
    LGAs: "LGA",
    POAs: "POA",
    SA2s: "SA2",
    SA3s: "SA3",
  };

  function escapeRegex(s) {
    return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }

  const TOKENS = [...Object.keys(GLOSSARY), ...Object.keys(ALIASES)].sort(
    (a, b) => b.length - a.length
  );
  const TOKEN_RE = new RegExp(`\\b(${TOKENS.map(escapeRegex).join("|")})\\b`, "g");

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
