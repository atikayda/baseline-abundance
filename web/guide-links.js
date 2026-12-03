(() => {
  "use strict";

  // Adds subtle "# Link" copy buttons to every linkable section, example, essential,
  // bottleneck, benchmark row, vital signs panel, action step, and FAQ item on / (guide.html),
  // and handles incoming hash deep links (including auto-opening <details> FAQ items).

  function copyAnchor(id, btn) {
    const url = `${window.location.origin}${window.location.pathname}#${id}`;
    history.replaceState(null, "", `#${id}`);
    navigator.clipboard
      .writeText(url)
      .then(() => {
        const prev = btn.textContent;
        btn.textContent = "Copied";
        btn.classList.add("copied");
        setTimeout(() => {
          btn.textContent = prev;
          btn.classList.remove("copied");
        }, 1600);
      })
      .catch(() => {
        const prev = btn.textContent;
        btn.textContent = "Copy failed";
        setTimeout(() => (btn.textContent = prev), 1600);
      });
  }

  function makeLinkButton(id, label, insideSummary = false) {
    const el = document.createElement(insideSummary ? "span" : "button");
    el.className = "guide-share-btn";
    if (insideSummary) {
      el.setAttribute("role", "button");
      el.setAttribute("tabindex", "0");
    } else {
      el.type = "button";
    }
    el.textContent = "# Link";
    el.setAttribute("aria-label", `Copy direct link to ${label}`);
    el.title = `Copy direct link (#${id})`;

    const activate = (e) => {
      e.preventDefault();
      e.stopPropagation();
      copyAnchor(id, el);
    };
    el.addEventListener("click", activate);
    if (insideSummary) {
      el.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") activate(e);
      });
    }
    return el;
  }

  function wrapHeadingContent(el) {
    if (el.querySelector(":scope > .heading-linkable-text")) return;
    const span = document.createElement("span");
    span.className = "heading-linkable-text";
    while (el.firstChild) {
      span.appendChild(el.firstChild);
    }
    el.appendChild(span);
  }

  function attachAll() {
    // 1. Main essay sections (attach to section h2)
    document.querySelectorAll("section.essay-section[id]").forEach((sec) => {
      const h2 = sec.querySelector(".section-body > h2");
      if (!h2 || h2.querySelector(".guide-share-btn")) return;
      const label = h2.textContent.trim();
      wrapHeadingContent(h2);
      h2.classList.add("heading-linkable");
      h2.appendChild(makeLinkButton(sec.id, label));
    });

    // 2. KPI callout, Figure boxes, Note box, Vitals panel
    document.querySelectorAll(".kpi-callout[id], .note-box[id], .vitals-panel[id], figure.figure-box[id]").forEach((box) => {
      const host =
        box.querySelector(":scope > .kpi-callout-label") ||
        box.querySelector(":scope > figcaption .figure-title") ||
        box.querySelector(":scope > h3") ||
        box.querySelector(":scope > strong");
      if (!host || box.querySelector(":scope > .guide-share-btn") || host.querySelector(".guide-share-btn")) return;
      const label = host.textContent.trim();
      if (host.tagName === "STRONG") {
        host.insertAdjacentElement("afterend", makeLinkButton(box.id, label));
      } else {
        wrapHeadingContent(host);
        host.classList.add("heading-linkable");
        host.appendChild(makeLinkButton(box.id, label));
      }
    });

    // 3. Everyday example rows, Bottleneck cells, How People Help steps
    document.querySelectorAll(".ruled-row[id], .bottleneck-cell[id], .steps-list li[id]").forEach((item) => {
      const h3 = item.querySelector("h3");
      if (!h3 || h3.querySelector(".guide-share-btn")) return;
      const label = h3.textContent.trim();
      wrapHeadingContent(h3);
      h3.classList.add("heading-linkable");
      h3.appendChild(makeLinkButton(item.id, label));
    });

    // 4. Five Essentials rows & Global Benchmark table rows
    document.querySelectorAll(".essentials-table tr[id], .benchmarks-table tr[id]").forEach((row) => {
      const cell = row.querySelector("td.essential-name, td.bench-place");
      if (!cell || cell.querySelector(".guide-share-btn")) return;
      const firstLine = (cell.childNodes[0]?.textContent || cell.textContent).trim();
      const wrap = document.createElement("div");
      wrap.className = "row-link-wrap";
      wrap.appendChild(makeLinkButton(row.id, firstLine));
      cell.appendChild(wrap);
    });

    // 5. FAQ <details> items (span role="button" inside <summary> so it doesn't toggle accordion)
    document.querySelectorAll("details.faq-item[id]").forEach((det) => {
      const sum = det.querySelector("summary");
      if (!sum || sum.querySelector(".guide-share-btn")) return;
      const label = sum.textContent.trim();
      wrapHeadingContent(sum);
      sum.appendChild(makeLinkButton(det.id, label, true));
    });
  }

  // Exact 150 Australian Federal Electorates (ASGS 2025) -> canonical /map?div= keys
  const DIVISION_KEYS = {
    Adelaide: "adelaide", Aston: "aston", Ballarat: "ballarat", Banks: "banks", Barker: "barker",
    Barton: "barton", Bass: "bass", Bean: "bean", Bendigo: "bendigo", Bennelong: "bennelong",
    Berowra: "berowra", Blair: "blair", Blaxland: "blaxland", Bonner: "bonner", Boothby: "boothby",
    Bowman: "bowman", Braddon: "braddon", Bradfield: "bradfield", Brand: "brand", Brisbane: "brisbane",
    Bruce: "bruce", Bullwinkel: "bullwinkel", Burt: "burt", Calare: "calare", Calwell: "calwell",
    Canberra: "canberra", Canning: "canning", Capricornia: "capricornia", Casey: "casey", Chifley: "chifley",
    Chisholm: "chisholm", Clark: "clark", Cook: "cook", Cooper: "cooper", Corangamite: "corangamite",
    Corio: "corio", Cowan: "cowan", Cowper: "cowper", Cunningham: "cunningham", Curtin: "curtin",
    Dawson: "dawson", Deakin: "deakin", Dickson: "dickson", Dobell: "dobell", Dunkley: "dunkley",
    Durack: "durack", "Eden-Monaro": "edenmonaro", Fadden: "fadden", Fairfax: "fairfax", Farrer: "farrer",
    Fenner: "fenner", Fisher: "fisher", Flinders: "flinders", Flynn: "flynn", Forde: "forde",
    Forrest: "forrest", Fowler: "fowler", Franklin: "franklin", Fraser: "fraser", Fremantle: "fremantle",
    Gellibrand: "gellibrand", Gilmore: "gilmore", Gippsland: "gippsland", Goldstein: "goldstein", Gorton: "gorton",
    Grayndler: "grayndler", Greenway: "greenway", Grey: "grey", Griffith: "griffith", Groom: "groom",
    Hasluck: "hasluck", Hawke: "hawke", Herbert: "herbert", Hindmarsh: "hindmarsh", Hinkler: "hinkler",
    Holt: "holt", Hotham: "hotham", Hughes: "hughes", Hume: "hume", Hunter: "hunter",
    Indi: "indi", Isaacs: "isaacs", Jagajaga: "jagajaga", Kennedy: "kennedy", "Kingsford Smith": "kingsfordsmith",
    Kingston: "kingston", Kooyong: "kooyong", "La Trobe": "latrobe", Lalor: "lalor", Leichhardt: "leichhardt",
    Lilley: "lilley", Lindsay: "lindsay", Lingiari: "lingiari", Longman: "longman", Lyne: "lyne",
    Lyons: "lyons", Macarthur: "macarthur", Mackellar: "mackellar", Macnamara: "macnamara", Macquarie: "macquarie",
    Makin: "makin", Mallee: "mallee", Maranoa: "maranoa", Maribyrnong: "maribyrnong", Mayo: "mayo",
    McEwen: "mcewen", McMahon: "mcmahon", McPherson: "mcpherson", Melbourne: "melbourne", Menzies: "menzies",
    Mitchell: "mitchell", Monash: "monash", Moncrieff: "moncrieff", Moore: "moore", Moreton: "moreton",
    "New England": "newengland", Newcastle: "newcastle", Nicholls: "nicholls", "O'Connor": "oconnor", Oxley: "oxley",
    Page: "page", Parkes: "parkes", Parramatta: "parramatta", Paterson: "paterson", Pearce: "pearce",
    Perth: "perth", Petrie: "petrie", Rankin: "rankin", Reid: "reid", Richmond: "richmond",
    Riverina: "riverina", Robertson: "robertson", Ryan: "ryan", Scullin: "scullin", Shortland: "shortland",
    Solomon: "solomon", Spence: "spence", Sturt: "sturt", Swan: "swan", Sydney: "sydney",
    Tangney: "tangney", Wannon: "wannon", Warringah: "warringah", Watson: "watson", Wentworth: "wentworth",
    Werriwa: "werriwa", Whitlam: "whitlam", "Wide Bay": "widebay", Wills: "wills", Wright: "wright",
  };

  function escapeRegex(s) {
    return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }

  const DIV_NAMES_SORTED = Object.keys(DIVISION_KEYS).sort((a, b) => b.length - a.length);
  const DIV_RE = new RegExp(`\\b(${DIV_NAMES_SORTED.map(escapeRegex).join("|")})\\b`, "g");

  const DIV_SKIP_SELECTOR =
    "a, button, nav, footer, code, pre, script, style, svg, h1, h2, .abbr-term, .abbr-wrap, .abbr-popover, .glossary-popover, .heading-linkable, .div-mention-link";
  const DIV_PRE_BLOCK_RE =
    /\b(?:Greater|City of|University of|Rest of|Reserve|New South|South|Western|Northern|Australian Capital)\s+$/;
  const DIV_POST_BLOCK_RE =
    /^\s+(?:Grammar|Council|Metro|Airport|CBD|region|water|train|tram|Hospital|State School|Primary School|High School|College|Secondary|Steiner|Public School|Harbour|Opera|Bridge|River|Territory|Australia|Wales)\b/;

  function isLikelyElectorateMention(name, text, index) {
    if (index > 0 && /[-'\u2019A-Za-z0-9]/.test(text[index - 1])) return false;
    const end = index + name.length;
    if (end < text.length && /[-'\u2019A-Za-z0-9]/.test(text[end])) {
      // Allow possessive "'s" or hyphen only if not part of a compound word like "Melbourne-based"
      if (text[end] === "-") return false;
    }
    const before = text.slice(Math.max(0, index - 32), index);
    const after = text.slice(end, Math.min(text.length, end + 32));
    if (DIV_PRE_BLOCK_RE.test(before)) return false;
    if (DIV_POST_BLOCK_RE.test(after)) return false;
    return true;
  }

  function resolveContextLayer(el) {
    const tagged = el.closest("[data-map-layer]");
    if (tagged) {
      const lyr = (tagged.getAttribute("data-map-layer") || "").trim();
      if (lyr) return lyr;
    }
    const container = el.closest(
      ".basic-card, .hg-panel, .hg-callout, .hvr-item, figure.figure-box, .note-box, .bottleneck-cell"
    );
    if (container) {
      const siblingLink = container.querySelector('a[href*="/map?layer="]');
      if (siblingLink) {
        const href = siblingLink.getAttribute("href") || "";
        const m = href.match(/[?&]layer=([a-z0-9_]+)/i);
        if (m) return m[1];
      }
    }
    return null;
  }

  function linkElectorateMentions() {
    const main = document.querySelector("main") || document.body;
    if (!main) return;

    const walker = document.createTreeWalker(main, NodeFilter.SHOW_TEXT, {
      acceptNode(node) {
        if (!node.nodeValue || !DIV_RE.test(node.nodeValue)) {
          DIV_RE.lastIndex = 0;
          return NodeFilter.FILTER_REJECT;
        }
        DIV_RE.lastIndex = 0;
        const parent = node.parentElement;
        if (!parent || parent.closest(DIV_SKIP_SELECTOR)) {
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

    for (const textNode of textNodes) {
      const parent = textNode.parentElement;
      if (!parent || !textNode.isConnected) continue;
      if (parent.closest(DIV_SKIP_SELECTOR)) continue;

      const text = textNode.nodeValue;
      DIV_RE.lastIndex = 0;
      let match;
      let lastIdx = 0;
      let frag = null;

      while ((match = DIV_RE.exec(text)) !== null) {
        const name = match[1];
        const key = DIVISION_KEYS[name];
        if (!key) continue;
        if (!isLikelyElectorateMention(name, text, match.index)) continue;

        if (!frag) frag = document.createDocumentFragment();
        if (match.index > lastIdx) {
          frag.appendChild(document.createTextNode(text.slice(lastIdx, match.index)));
        }

        const layer = resolveContextLayer(parent);
        const a = document.createElement("a");
        a.className = "div-mention-link";
        a.href = layer ? `/map?div=${encodeURIComponent(key)}&layer=${encodeURIComponent(layer)}` : `/map?div=${encodeURIComponent(key)}`;
        a.title = `Inspect ${name} on the Live Map`;
        a.textContent = name;

        frag.appendChild(a);
        lastIdx = match.index + name.length;
      }

      if (frag) {
        if (lastIdx < text.length) {
          frag.appendChild(document.createTextNode(text.slice(lastIdx)));
        }
        parent.replaceChild(frag, textNode);
      }
    }
  }

  function focusHashTarget() {
    const id = window.location.hash.replace(/^#/, "").trim();
    if (!id) return;
    const target = document.getElementById(id);
    if (!target) return;

    const details = target.tagName === "DETAILS" ? target : target.closest("details");
    if (details) details.open = true;

    setTimeout(() => {
      target.scrollIntoView({ behavior: "smooth", block: "start" });
      target.classList.remove("guide-link-flash");
      void target.offsetWidth;
      target.classList.add("guide-link-flash");
    }, 40);
  }

  function init() {
    attachAll();
    linkElectorateMentions();
    focusHashTarget();
    window.addEventListener("hashchange", focusHashTarget);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init, { once: true });
  } else {
    init();
  }
})();
