#!/usr/bin/env python3
"""Pre-commit and CI writing style linter for openabundance.au HTML pages.

Scans visible text plus reader-facing HTML attributes (`data-title`, `data-title-a`,
`data-title-b`, `data-caption`, `alt`, `aria-label`, `title`) across `web/**/*.html`,
ignoring `<script>`, `<style>`, and `<noscript>` blocks.

Usage:
    python3 scripts/check_writing_style.py            # Check all web/**/*.html
    python3 scripts/check_writing_style.py --staged   # Check only git-staged web/**/*.html
    python3 scripts/check_writing_style.py web/guide.html ...
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Iterable, List, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = REPO_ROOT / "web"

IGNORED_TAGS = {"script", "style", "noscript"}
INLINE_TAGS = {
    "a",
    "abbr",
    "b",
    "bdi",
    "bdo",
    "cite",
    "code",
    "data",
    "dfn",
    "em",
    "i",
    "kbd",
    "mark",
    "q",
    "s",
    "samp",
    "small",
    "span",
    "strong",
    "sub",
    "sup",
    "time",
    "u",
    "var",
    "wbr",
}
CHECKED_ATTRS = {
    "data-title",
    "data-title-a",
    "data-title-b",
    "data-caption",
    "alt",
    "aria-label",
    "title",
}

DOUBLE_NEGATIVE_RE = re.compile(
    r"\b(?:fell|dropped|down|declined?|cut|shortfall(?:\s+of)?|shrank|fall)\s+(?:by\s+)?[-\u2212][\d$]",
    re.IGNORECASE,
)

# (rule_id, compiled_regex)
RULES: List[Tuple[str, re.Pattern[str]]] = [
    ("em-dash", re.compile("\u2014")),
    ("ai-buzzword", re.compile(r"\bscoreboard\b", re.IGNORECASE)),
    ("ai-buzzword", re.compile(r"\bblind spots?\b", re.IGNORECASE)),
    ("ai-buzzword", re.compile(r"\baffordability cliff\b", re.IGNORECASE)),
    ("ai-buzzword", re.compile(r"\bpostcode lottery\b", re.IGNORECASE)),
    ("ai-buzzword", re.compile(r"\bdouble[- ]whammy\b", re.IGNORECASE)),
    ("ai-label", re.compile(r"\bplain[- ]english\b", re.IGNORECASE)),
    ("ai-label", re.compile(r"\bzoomed view:", re.IGNORECASE)),
    ("ai-label", re.compile(r"\bzoomed:", re.IGNORECASE)),
    ("ai-label", re.compile(r"\blocal spotlight:", re.IGNORECASE)),
    ("ai-buzzword", re.compile(r"\bhonest baseline\b", re.IGNORECASE)),
    ("ai-buzzword", re.compile(r"\bstark\b", re.IGNORECASE)),
    ("internal-jargon", re.compile(r"\bkeyless\b", re.IGNORECASE)),
    ("internal-jargon", re.compile(r"\bwaf\b", re.IGNORECASE)),
    ("internal-jargon", re.compile(r"\bpaywall\b", re.IGNORECASE)),
    ("internal-jargon", re.compile(r"\bhansard xml\b", re.IGNORECASE)),
    ("internal-jargon", re.compile(r"\bparlparse\b", re.IGNORECASE)),
    ("internal-jargon", re.compile(r"\bverbatim[- ]verified\b", re.IGNORECASE)),
    ("internal-jargon", re.compile(r"\bverified verbatim\b", re.IGNORECASE)),
    ("internal-jargon", re.compile(r"\bsqlite fts5\b", re.IGNORECASE)),
    ("internal-jargon", re.compile(r"\bqueued (?:bills|next)\b", re.IGNORECASE)),
    (
        "internal-process",
        re.compile(
            r"\b(?:trusting keyword|keyword filters?|simple keywords?|reading all voted|we read every|we audited|our audit|changelog)\b",
            re.IGNORECASE,
        ),
    ),
    ("ai-cliche", re.compile(r"\bhit harder\b", re.IGNORECASE)),
    ("ai-filler", re.compile(r"\bmeanwhile,", re.IGNORECASE)),
    ("ai-filler", re.compile(r"\bcrucially,", re.IGNORECASE)),
    ("ai-filler", re.compile(r"\bnotably,", re.IGNORECASE)),
    ("ai-filler", re.compile(r"\bultimately,", re.IGNORECASE)),
    ("ai-verb", re.compile(r"\bunderscores?\b", re.IGNORECASE)),
    ("ai-verb", re.compile(r"\breveals?\b", re.IGNORECASE)),
    ("ai-verb", re.compile(r"\bhighlights?\b", re.IGNORECASE)),
    ("ai-verb", re.compile(r"\bstands? out\b", re.IGNORECASE)),
    ("ai-cliche", re.compile(r"\bwidens? the divide\b", re.IGNORECASE)),
    ("ai-cliche", re.compile(r"\bdeepens? the divide\b", re.IGNORECASE)),
    ("ideology-term", re.compile(r"\bsocialis(?:m|t|ts)\b", re.IGNORECASE)),
    ("ideology-term", re.compile(r"\bcommunis(?:m|t|ts)\b", re.IGNORECASE)),
    ("ideology-term", re.compile(r"\bcapitalis(?:m|t|ts)\b", re.IGNORECASE)),
    ("ideology-term", re.compile(r"\bideolog(?:y|ies|ical|ically)\b", re.IGNORECASE)),
    ("ideology-term", re.compile(r"\bleft[- ]wing\b", re.IGNORECASE)),
    ("ideology-term", re.compile(r"\bright[- ]wing\b", re.IGNORECASE)),
    ("ideology-term", re.compile(r"\bparty platform\b", re.IGNORECASE)),
    (
        "us-spelling",
        re.compile(
            r"\b(?:standardize|normalize|prioritize|analyze|utilize|categorize|subsidize|privatize|optimize)[a-z]*\b",
            re.IGNORECASE,
        ),
    ),
    ("double-negative", DOUBLE_NEGATIVE_RE),
    (
        "judgement-term",
        re.compile(
            r"\b(?:good|bad)\s+(?:bill|law|policy|result|outcome)\b|\bhurts everyday\b|\b(?:dishonest|gouging|ripping off|shameful|immoral)\b",
            re.IGNORECASE,
        ),
    ),
]


def _make_snippet(text: str, start: int, end: int, radius: int = 38) -> str:
    lo = max(0, start - radius)
    hi = min(len(text), end + radius)
    chunk = re.sub(r"\s+", " ", text[lo:hi]).strip()
    prefix = "..." if lo > 0 else ""
    suffix = "..." if hi < len(text) else ""
    return f"{prefix}{chunk}{suffix}"


class StyleHTMLParser(HTMLParser):
    """Collects visible text chunks and reader-facing attributes with exact line numbers."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._ignore_depth = 0
        self.segments: List[Tuple[int, str, str]] = []  # (line_no, source_kind, text)
        self.blocks: List[Tuple[int, str]] = []  # (start_line_no, joined_inline_text)
        self._block_parts: List[str] = []
        self._block_line: int = 1

    def _flush_block(self) -> None:
        if not self._block_parts:
            return
        joined = "".join(self._block_parts)
        if joined.strip():
            self.blocks.append((self._block_line, joined))
        self._block_parts = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in IGNORED_TAGS:
            self._flush_block()
            self._ignore_depth += 1
            return
        if self._ignore_depth > 0:
            return
        if t not in INLINE_TAGS:
            self._flush_block()
        line_no, _ = self.getpos()
        for attr_name, attr_val in attrs:
            if not attr_val:
                continue
            if attr_name.lower() in CHECKED_ATTRS:
                self.segments.append((line_no, f"attr:{attr_name}", attr_val))

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in IGNORED_TAGS and self._ignore_depth > 0:
            self._ignore_depth -= 1
            return
        if self._ignore_depth == 0 and t not in INLINE_TAGS:
            self._flush_block()

    def handle_data(self, data: str) -> None:
        if self._ignore_depth > 0 or not data:
            return
        start_line, _ = self.getpos()
        if not self._block_parts and data.strip():
            self._block_line = start_line
        self._block_parts.append(data)
        if not data.strip():
            return
        lines = data.splitlines()
        for offset, line_text in enumerate(lines):
            if line_text.strip():
                self.segments.append((start_line + offset, "text", line_text))

    def close(self) -> None:
        super().close()
        self._flush_block()


def check_file(path: Path) -> List[Tuple[int, str, str, str, str]]:
    """Return list of `(line_no, rule_id, source_kind, matched, snippet)` violations."""
    raw = path.read_text(encoding="utf-8")
    parser = StyleHTMLParser()
    parser.feed(raw)
    parser.close()

    violations: List[Tuple[int, str, str, str, str]] = []
    seen_double_neg: set[Tuple[int, str]] = set()
    for line_no, source_kind, text in parser.segments:
        for rule_id, pattern in RULES:
            for match in pattern.finditer(text):
                matched = match.group(0)
                if matched == "\u2014":
                    matched_display = "U+2014 (em-dash)"
                else:
                    matched_display = matched
                if rule_id == "double-negative" and source_kind == "text":
                    seen_double_neg.add((line_no, re.sub(r"\s+", " ", matched).lower()))
                snippet = _make_snippet(text, match.start(), match.end())
                violations.append((line_no, rule_id, source_kind, matched_display, snippet))

    # Also catch double negatives spanning inline tags (e.g. `fell <span data-src="...">-1.0%</span>`)
    for block_start_line, block_text in parser.blocks:
        for match in DOUBLE_NEGATIVE_RE.finditer(block_text):
            line_no = block_start_line + block_text[: match.start()].count("\n")
            norm = re.sub(r"\s+", " ", match.group(0)).lower()
            if (line_no, norm) in seen_double_neg:
                continue
            seen_double_neg.add((line_no, norm))
            snippet = _make_snippet(block_text, match.start(), match.end())
            violations.append((line_no, "double-negative", "text", re.sub(r"\s+", " ", match.group(0)), snippet))
    return violations


def get_staged_html_files() -> List[Path]:
    proc = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACM"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        print(f"ERROR: git diff --cached failed: {proc.stderr.strip()}", file=sys.stderr)
        sys.exit(2)
    files: List[Path] = []
    for line in proc.stdout.splitlines():
        rel = line.strip()
        if not rel:
            continue
        p = (REPO_ROOT / rel).resolve()
        try:
            rel_to_web = p.relative_to(WEB_DIR.resolve())
        except ValueError:
            continue
        if rel_to_web.suffix.lower() == ".html" and p.exists():
            files.append(p)
    return sorted(files)


def resolve_targets(args: argparse.Namespace) -> List[Path]:
    if args.staged:
        return get_staged_html_files()
    if args.paths:
        out: List[Path] = []
        for raw in args.paths:
            p = Path(raw)
            if not p.is_absolute():
                p = (REPO_ROOT / p).resolve()
            if p.is_dir():
                out.extend(sorted(p.rglob("*.html")))
            elif p.exists():
                out.append(p)
        return sorted(set(out))
    if not WEB_DIR.exists():
        return []
    return sorted(WEB_DIR.rglob("*.html"))


def rel_display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT.resolve()))
    except ValueError:
        return str(path)


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check HTML files against WRITING_STYLE_GUIDE.md.")
    parser.add_argument(
        "--staged",
        action="store_true",
        help="Check only git-staged web/**/*.html files (for .git/hooks/pre-commit).",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        help="Optional explicit HTML files or directories to check (default: all web/**/*.html).",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    targets = resolve_targets(args)
    if not targets:
        mode = "staged HTML files" if args.staged else "HTML files"
        print(f"PASS (0 {mode} to check)")
        return 0

    total_violations = 0
    for path in targets:
        violations = check_file(path)
        if not violations:
            continue
        rel = rel_display(path)
        for line_no, rule_id, source_kind, matched, snippet in violations:
            total_violations += 1
            print(f'{rel}:{line_no}: [{rule_id}] ({source_kind}) "{matched}" | {snippet}')

    if total_violations > 0:
        print(
            f"\nFAIL ({total_violations} style violation(s) across {len(targets)} HTML file(s)). "
            "See WRITING_STYLE_GUIDE.md.",
            file=sys.stderr,
        )
        return 1

    print(f"PASS (0 violations across {len(targets)} HTML files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
