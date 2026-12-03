#!/usr/bin/env python3
"""
Audit script for openabundance.au verifiable sourced numbers.

Scans web/guide.html and web/topics/*.html (or explicit HTML paths) to verify:
  1. Every <span class="...num..."> carries (directly or on an enclosing element)
     one of:
       - data-stat="<registry_id>"
       - data-src="<dataset_key>:<json_path>"
       - data-literal="true" (strictly for non-metric labels: section numbers,
         calendar years, statutory thresholds, 150 electorates, etc.)
  2. Every bare empirical number in visible text nodes (headings, paragraphs,
     captions, table cells, lists, etc. outside <script>/<style>/<title>/<head>/<svg>
     and outside any ancestor carrying data-stat, data-src, or data-literal="true")
     is bound rather than hardcoded.
  3. Every data-stat="<id>" exists in data/processed/stats_registry.json["stats"].
  4. Every data-src="<dataset_key>:<json_path>" resolves live against
     data/processed/<file> to a non-None value (supporting dot paths, integer
     indices [0], and [key=value] array filters).

Exit code:
  0 when 100% of .num spans AND bare empirical numbers are sourced AND all refs resolve.
  1 otherwise.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
REGISTRY_PATH = PROC / "stats_registry.json"

VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}
IGNORED_TAGS = {"script", "style", "noscript", "title", "head", "svg"}

SEGMENT_RE = re.compile(r"([^.\[]+)|\[([^\]]+)\]")

# Matches bare empirical numeric tokens in visible prose, headings, tables, and captions.
BARE_NUM_RE = re.compile(
    r"(?:"
    r"[+-]?\$[\d,]+(?:\.\d+)?(?:[kMBT])?(?:/(?:wk|yr|mo|hr|day|L|kWh|MWh|student|visit|earner|dwelling|dw))?"
    r"|[+-]?\d+(?:\.\d+)?%"
    r"|[+-]\d+(?:\.\d+)?\s*(?:pp|pts?|c\u2060?/\u2060?L|kW(?:/dw)?|kWh(?:/dw)?|Mt|GW|MW|M|B|k)\b"
    r"|\d+(?:\.\d+)?\s*(?:c\u2060?/\u2060?L|kW(?:/dw)?|kWh(?:/dw)?|Mt|pp)\b"
    r"|\d+(?:\.\d+)?[×x](?=\s|$|[),.;:])"
    r"|\d{1,3}(?:,\d{3})+(?:\.\d+)?"
    r"|\d+\.\d+"
    r")"
)

FIXED_PCT_LITERALS = {"30%", "50%", "100%"}
FIXED_CURRENCY_LITERALS = {"$0/kWh", "$0/MWh"}
LICENSE_OR_TABLE_PREFIX_RE = re.compile(
    r"(?:CC\s+BY(?:-NC-ND|-SA)?\s+|Table\s+|Tables\s+|Part\s+|Section\s+|RoGS\s+|v|[A-Za-z]\d*[A-Za-z]?)$",
    re.IGNORECASE,
)
PER_UNIT_PREFIX_RE = re.compile(r"(?:\bper\s+|/\s*|\bnearest\s+)$", re.IGNORECASE)
BENCHMARK_1000_AFTER_RE = re.compile(
    r"^\s*(?:dwellings|residents|customers|people|persons|average|national\s+average|mean|benchmark)\b",
    re.IGNORECASE,
)


def is_fixed_non_data_token(tok: str, text: str, start: int, end: int) -> bool:
    """Return True only for fixed non-data statutory constants, versions, or unit labels."""
    clean = tok.strip()
    before = text[max(0, start - 28):start]
    after = text[end:min(len(text), end + 32)]

    # Fixed statutory/definition thresholds
    if clean in FIXED_PCT_LITERALS or clean in FIXED_CURRENCY_LITERALS:
        return True

    # Calendar years or quarter/semester codes if matched partially
    if re.fullmatch(r"(?:19\d\d|20[0-3]\d)", clean):
        return True

    # License versions (CC BY 4.0 / 3.0 / 2.5) and Table / RoGS IDs (Table 3.4, 4A.32)
    if re.fullmatch(r"\d+\.\d+", clean):
        if LICENSE_OR_TABLE_PREFIX_RE.search(before):
            return True
        # Second decimal of semver like 1.0.0
        if before.endswith(".") or after.startswith("."):
            return True

    # "per 1,000 dwellings", "per 100,000 residents", "ICSEA 1,000 average", "nearest $1,000"
    if clean in ("1,000", "$1,000", "100,000"):
        if PER_UNIT_PREFIX_RE.search(before) or BENCHMARK_1000_AFTER_RE.search(after):
            return True
        if clean == "1,000" and re.search(r"\bICSEA\b", before, re.IGNORECASE):
            return True

    return False


def make_snippet(text: str, start: int, end: int, radius: int = 34) -> str:
    lo = max(0, start - radius)
    hi = min(len(text), end + radius)
    chunk = re.sub(r"\s+", " ", text[lo:hi]).strip()
    pre = "..." if lo > 0 else ""
    suf = "..." if hi < len(text) else ""
    return f"{pre}{chunk}{suf}"


def resolve_json_path(obj: Any, path_expr: str) -> Tuple[bool, Any, str]:
    """Resolve dot path, [int], and [key=value] selectors against parsed JSON."""
    cur = obj
    expr = path_expr.strip()
    if not expr:
        return False, None, "empty path"

    tokens: List[Tuple[str, str]] = []
    for m in SEGMENT_RE.finditer(expr):
        if m.group(1) is not None:
            tokens.append(("key", m.group(1)))
        else:
            tokens.append(("bracket", m.group(2)))

    if not tokens:
        return False, None, f"unparseable path '{expr}'"

    for kind, tok in tokens:
        if kind == "key":
            if isinstance(cur, dict) and tok in cur:
                cur = cur[tok]
            else:
                return False, None, f"missing key '{tok}'"
        else:
            t = tok.strip()
            if "=" in t:
                k, v = t.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if not isinstance(cur, list):
                    return False, None, f"filter [{t}] applied to non-list"
                matched = None
                for item in cur:
                    if isinstance(item, dict) and str(item.get(k, "")).strip() == v:
                        matched = item
                        break
                if matched is None:
                    return False, None, f"no array element matched [{k}={v}]"
                cur = matched
            elif re.fullmatch(r"-?\d+", t):
                idx = int(t)
                if not isinstance(cur, list) or idx < -len(cur) or idx >= len(cur):
                    return False, None, f"index [{idx}] out of range"
                cur = cur[idx]
            else:
                key_clean = t.strip('"').strip("'")
                if isinstance(cur, dict) and key_clean in cur:
                    cur = cur[key_clean]
                else:
                    return False, None, f"missing bracket key '{key_clean}'"

    if cur is None:
        return False, None, "resolved to null/None"
    return True, cur, ""


class NumberAuditParser(HTMLParser):
    def __init__(self, filepath: Path) -> None:
        super().__init__(convert_charrefs=True)
        self.filepath = filepath
        self.stack: List[Dict[str, Any]] = []
        self.in_ignored = 0
        self.stat_refs: List[Tuple[int, str]] = []
        self.src_refs: List[Tuple[int, str]] = []
        self.num_spans: List[Dict[str, Any]] = []
        self.active_num_stack: List[Dict[str, Any]] = []
        self.bare_unsourced: List[Dict[str, Any]] = []

    def _has_ancestor_binding(self) -> Optional[str]:
        for frame in reversed(self.stack):
            attrs = frame["attrs"]
            if attrs.get("data-stat"):
                return "stat"
            if attrs.get("data-src"):
                return "src"
            if attrs.get("data-literal") == "true":
                return "literal"
        return None

    def handle_starttag(self, tag: str, attrs_list: List[Tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        if t in IGNORED_TAGS:
            self.in_ignored += 1
        attrs = {k.lower(): (v or "") for k, v in attrs_list}
        line = self.getpos()[0]

        if self.in_ignored == 0:
            if attrs.get("data-stat"):
                self.stat_refs.append((line, attrs["data-stat"].strip()))
            if attrs.get("data-src"):
                self.src_refs.append((line, attrs["data-src"].strip()))

            classes = attrs.get("class", "").split()
            is_num_span = (t == "span" and "num" in classes)
            if is_num_span:
                if attrs.get("data-stat"):
                    bind = "stat"
                elif attrs.get("data-src"):
                    bind = "src"
                elif attrs.get("data-literal") == "true":
                    bind = "literal"
                else:
                    bind = self._has_ancestor_binding() or "unsourced"
                rec = {"line": line, "binding": bind, "text": []}
                self.num_spans.append(rec)
                if t not in VOID_TAGS:
                    self.active_num_stack.append(rec)
            else:
                rec = None
        else:
            rec = None

        if t not in VOID_TAGS:
            self.stack.append({"tag": t, "attrs": attrs, "num_rec": rec})

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in IGNORED_TAGS and self.in_ignored > 0:
            self.in_ignored -= 1
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i]["tag"] == t:
                popped = self.stack[i:]
                del self.stack[i:]
                for fr in popped:
                    if fr.get("num_rec") is not None and fr["num_rec"] in self.active_num_stack:
                        self.active_num_stack.remove(fr["num_rec"])
                break

    def handle_data(self, data: str) -> None:
        if self.in_ignored > 0 or not data:
            return
        if self.active_num_stack:
            for rec in self.active_num_stack:
                rec["text"].append(data)
            return

        if not data.strip():
            return
        if self._has_ancestor_binding() is not None:
            return

        start_line = self.getpos()[0]
        tag_name = self.stack[-1]["tag"] if self.stack else "text"
        for offset, line_text in enumerate(data.splitlines()):
            if not line_text.strip():
                continue
            for m in BARE_NUM_RE.finditer(line_text):
                tok = m.group(0)
                if is_fixed_non_data_token(tok, line_text, m.start(), m.end()):
                    continue
                self.bare_unsourced.append(
                    {
                        "line": start_line + offset,
                        "tag": tag_name,
                        "token": tok,
                        "snippet": make_snippet(line_text, m.start(), m.end()),
                    }
                )


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify sourced numbers across openabundance.au guide pages.")
    parser.add_argument("--summary", action="store_true", help="Print per-file summary table and first 5 bare samples.")
    parser.add_argument("files", nargs="*", help="Optional HTML file paths (defaults to web/guide.html + web/topics/*.html).")
    args = parser.parse_args()

    if not REGISTRY_PATH.exists():
        print(f"ERROR: Missing {REGISTRY_PATH}. Run python3 pipeline/build_stats_registry.py first.", file=sys.stderr)
        return 1

    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    reg_stats = registry.get("stats") or {}
    reg_datasets = registry.get("datasets") or {}
    dataset_cache: Dict[str, Any] = {}

    if args.files:
        targets = [Path(f) if Path(f).is_absolute() else (ROOT / f) for f in args.files]
    else:
        targets = [ROOT / "web" / "guide.html"] + sorted((ROOT / "web" / "topics").glob("*.html"))

    total_stat = 0
    total_src = 0
    total_lit = 0
    total_unsourced_num = 0
    total_unsourced_bare = 0
    total_broken = 0

    for fp in targets:
        rel = fp.relative_to(ROOT) if fp.is_relative_to(ROOT) else fp
        p = NumberAuditParser(fp)
        p.feed(fp.read_text(encoding="utf-8"))

        broken_here: List[str] = []
        for line, sid in p.stat_refs:
            if sid not in reg_stats:
                broken_here.append(f"  {rel}:{line} BROKEN data-stat=\"{sid}\" (not in stats_registry.json)")

        for line, expr in p.src_refs:
            if ":" not in expr:
                broken_here.append(f"  {rel}:{line} INVALID data-src=\"{expr}\" (expected '<dataset>:<path>')")
                continue
            dkey, jpath = expr.split(":", 1)
            dkey = dkey.strip()
            jpath = jpath.strip()
            meta = reg_datasets.get(dkey)
            if not meta:
                broken_here.append(f"  {rel}:{line} BROKEN data-src=\"{expr}\" (unknown dataset '{dkey}')")
                continue
            if dkey not in dataset_cache:
                dfp = PROC / meta["file"]
                if not dfp.exists():
                    broken_here.append(f"  {rel}:{line} BROKEN data-src=\"{expr}\" (missing file {meta['file']})")
                    continue
                dataset_cache[dkey] = json.loads(dfp.read_text(encoding="utf-8"))
            ok, _, err = resolve_json_path(dataset_cache[dkey], jpath)
            if not ok:
                broken_here.append(f"  {rel}:{line} BROKEN data-src=\"{expr}\" ({err})")

        c_stat = sum(1 for s in p.num_spans if s["binding"] == "stat")
        c_src = sum(1 for s in p.num_spans if s["binding"] == "src")
        c_lit = sum(1 for s in p.num_spans if s["binding"] == "literal")
        unsourced_num = [s for s in p.num_spans if s["binding"] == "unsourced"]
        unsourced_bare = p.bare_unsourced

        total_stat += c_stat
        total_src += c_src
        total_lit += c_lit
        total_unsourced_num += len(unsourced_num)
        total_unsourced_bare += len(unsourced_bare)
        total_broken += len(broken_here)

        print(
            f"{str(rel):34s} | num_unsourced={len(unsourced_num):3d} bare_text={len(unsourced_bare):3d} "
            f"| num_spans={len(p.num_spans):3d} (stat={c_stat:2d}, src={c_src:2d}, lit={c_lit:2d}) "
            f"| refs(stat={len(p.stat_refs):2d}, src={len(p.src_refs):3d}, broken={len(broken_here)})"
        )

        if args.summary:
            for item in unsourced_bare[:5]:
                print(
                    f"    bare {rel}:{item['line']} <{item['tag']}> \"{item['token']}\" | {item['snippet']}"
                )
        else:
            for b in broken_here:
                print(b)
            for s in unsourced_num:
                txt = " ".join("".join(s["text"]).split())
                print(f"  {rel}:{s['line']} UNSOURCED <span class=\"num\">{txt}</span>")
            for item in unsourced_bare:
                print(
                    f"  {rel}:{item['line']} BARE_TEXT <{item['tag']}> \"{item['token']}\" | {item['snippet']}"
                )

    print("-" * 122)
    if total_unsourced_num == 0 and total_unsourced_bare == 0 and total_broken == 0:
        print(
            f"PASS (100% sourced across {len(targets)} HTML files: "
            f"stat={total_stat}, src={total_src}, literal={total_lit}, bare_text=0, broken=0)"
        )
        return 0
    print(
        f"FAIL (num_unsourced={total_unsourced_num}, bare_text={total_unsourced_bare}, broken={total_broken} "
        f"across {len(targets)} HTML files; stat={total_stat}, src={total_src}, literal={total_lit})"
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
