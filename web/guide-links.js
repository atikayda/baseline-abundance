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

  function attachAll() {
    // 1. Main essay sections (attach to section h2)
    document.querySelectorAll("section.essay-section[id]").forEach((sec) => {
      const h2 = sec.querySelector(".section-body > h2");
      if (!h2 || h2.querySelector(".guide-share-btn")) return;
      h2.classList.add("heading-linkable");
      h2.appendChild(makeLinkButton(sec.id, h2.textContent.trim()));
    });

    // 2. KPI callout, Figure boxes, Note box, Vitals panel
    document.querySelectorAll(".kpi-callout[id], .note-box[id], .vitals-panel[id], figure.figure-box[id]").forEach((box) => {
      const host =
        box.querySelector(":scope > .kpi-callout-label") ||
        box.querySelector(":scope > figcaption .figure-title") ||
        box.querySelector(":scope > h3") ||
        box.querySelector(":scope > strong");
      if (!host || box.querySelector(":scope > .guide-share-btn") || host.querySelector(".guide-share-btn")) return;
      if (host.tagName === "STRONG") {
        host.insertAdjacentElement("afterend", makeLinkButton(box.id, host.textContent.trim()));
      } else {
        host.classList.add("heading-linkable");
        host.appendChild(makeLinkButton(box.id, host.textContent.trim()));
      }
    });

    // 3. Everyday example rows, Bottleneck cells, How People Help steps
    document.querySelectorAll(".ruled-row[id], .bottleneck-cell[id], .steps-list li[id]").forEach((item) => {
      const h3 = item.querySelector("h3");
      if (!h3 || h3.querySelector(".guide-share-btn")) return;
      h3.classList.add("heading-linkable");
      h3.appendChild(makeLinkButton(item.id, h3.textContent.trim()));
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
      sum.appendChild(makeLinkButton(det.id, sum.textContent.trim(), true));
    });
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
    focusHashTarget();
    window.addEventListener("hashchange", focusHashTarget);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init, { once: true });
  } else {
    init();
  }
})();
