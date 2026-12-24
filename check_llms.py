#!/usr/bin/env python3
"""korea-llms-txt-checker v1.0.0 - free 5-point teaser checker for llms.txt / HTML.

Checks (20 points each, 0-100):
  1. File exists and has content
  2. Price + currency amount mentioned
  3. VAT / tax and shipping fee keywords
  4. Refund / withdrawal keywords
  5. Heading structure (one H1 + at least one H2)

Python 3.9+ standard library only. MIT License.
Heuristic only - not legal advice; cannot guarantee AI citations or ranking.
Repo: https://github.com/gyubinh001/korea-llms-txt-checker
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

VERSION = "1.0.0"
MAX_BYTES = 1_000_000
DEFAULT_TIMEOUT = 10.0
REPO_URL = "https://github.com/gyubinh001/korea-llms-txt-checker"
FULL_KIT_URL = "https://gyubinh.gumroad.com/l/korea-ai-agent-readiness-kit"
USER_AGENT = f"korea-llms-txt-checker/{VERSION} (+{REPO_URL})"

PRICE_RE = re.compile(
    r"(?:₩|\$|¥|€|£|KRW|USD|JPY|EUR|CNY)\s?\d[\d,]*(?:\.\d+)?"
    r"|\d[\d,]*(?:\.\d+)?\s*(?:원|KRW|USD|JPY|EUR|CNY|달러|엔|위안)", re.I)
VAT_RE = re.compile(r"부가세|부가가치세|\bVAT\b|\btax\b|세금\s*포함", re.I)
SHIPPING_RE = re.compile(r"배송|도서산간|제주|\bshipping\b|\bdelivery\b", re.I)
REFUND_RE = re.compile(
    r"환불|반품|청약\s*철회|\bcancel(?:l?ation)?\b|\brefund(?:s|ed)?\b|\breturns?\b|\bwithdrawal\b", re.I)
LLMS_LINK_RE = re.compile(r"<link\b[^>]*href=[\"'][^\"']*llms\.txt[^\"']*[\"'][^>]*>", re.I)
GRADES = {100: ("A", "AI-ready"), 80: ("B", "Good - minor gaps"), 60: ("C", "Needs work"),
          40: ("D", "Weak"), 20: ("F", "Not machine-readable yet"), 0: ("F", "Not machine-readable yet")}


@dataclass
class Source:
    text: str
    label: str
    kind: str                  # "text" or "html"
    note: str = ""
    llms_found: bool = True
    truncated: bool = False


def looks_like_html(text: str) -> bool:
    head = text[:2000].lower()
    return any(tag in head for tag in ("<html", "<!doctype html", "<h1", "<body"))


def strip_html(text: str) -> str:
    text = re.sub(r"(?is)<(script|style)\b.*?</\1\s*>", " ", text)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def find_keywords(pattern: re.Pattern, text: str, limit: int = 3):
    seen, out = set(), []
    for match in pattern.finditer(text):
        word = re.sub(r"\s+", " ", match.group(0)).strip()
        if word.lower() not in seen:
            seen.add(word.lower())
            out.append(word)
            if len(out) >= limit:
                break
    return out


def heading_counts(text: str, kind: str):
    if kind == "html":
        return (len(re.findall(r"<h1\b[^>]*>", text, re.I)),
                len(re.findall(r"<h2\b[^>]*>", text, re.I)))
    return (len(re.findall(r"(?m)^#\s+\S", text)), len(re.findall(r"(?m)^##\s+\S", text)))


def _fetch(url: str, timeout: float):
    req = urllib.request.Request(url, headers={
        "User-Agent": USER_AGENT,
        "Accept": "text/plain, text/markdown, text/html;q=0.9, */*;q=0.5"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(MAX_BYTES + 1)
        charset = resp.headers.get_content_charset() or "utf-8"
        ctype = (resp.headers.get("Content-Type") or "").lower()
        final_url = resp.geturl()
    text = raw[:MAX_BYTES].decode(charset, errors="replace")
    kind = "html" if ("html" in ctype or looks_like_html(text)) else "text"
    return text, kind, final_url, len(raw) > MAX_BYTES


def load_source(target: str, timeout: float) -> Source:
    """Load text from stdin ('-'), an http(s) URL, or a local file."""
    if target == "-":
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        text = raw[:MAX_BYTES].decode("utf-8", errors="replace")
        return Source(text, "<stdin>", "html" if looks_like_html(text) else "text", truncated=len(raw) > MAX_BYTES)
    if re.match(r"^https?://", target, re.I):
        parsed = urllib.parse.urlparse(target)
        if parsed.path in ("", "/"):
            # A bare site URL: try /llms.txt first, then fall back to the homepage HTML.
            try:
                text, kind, final_url, truncated = _fetch(urllib.parse.urljoin(target, "/llms.txt"), timeout)
                src = Source(text, final_url, kind, truncated=truncated)
            except urllib.error.HTTPError as exc:
                text, kind, final_url, truncated = _fetch(target, timeout)
                src = Source(text, final_url, kind, note=f"/llms.txt returned HTTP {exc.code}; scanned the page HTML instead",
                             llms_found=False, truncated=truncated)
        else:
            text, kind, final_url, truncated = _fetch(target, timeout)
            src = Source(text, final_url, kind, truncated=truncated)
    else:
        with open(target, "rb") as fh:
            raw = fh.read(MAX_BYTES + 1)
        text = raw[:MAX_BYTES].decode("utf-8", errors="replace")
        is_html = target.lower().endswith((".html", ".htm")) or looks_like_html(text)
        src = Source(text, target, "html" if is_html else "text", truncated=len(raw) > MAX_BYTES)
    if src.kind == "html" and LLMS_LINK_RE.search(src.text):
        extra = "llms.txt <link> reference found in HTML"
        src.note = f"{src.note}; {extra}" if src.note else extra
    return src


def run_checks(src: Source):
    text = src.text
    plain = strip_html(text) if src.kind == "html" else text
    checks = []

    def add(cid, name, label, passed, detail):
        checks.append({"id": cid, "name": name, "label": label,
                       "passed": bool(passed), "points": 20 if passed else 0, "detail": detail})

    # 1. File exists and has content
    chars = len(plain.strip())
    if not src.llms_found:
        ok1, d1 = False, src.note or "llms.txt was not found"
    elif chars < 30:
        ok1, d1 = False, f"only {chars} characters of content"
    else:
        ok1, d1 = True, f"{chars:,} characters" + (" (truncated at 1 MB)" if src.truncated else "")
    add(1, "file_exists", "File exists and has content", ok1, d1)

    # 2. Price + currency amount
    price_hits = find_keywords(PRICE_RE, plain, 3)
    add(2, "price_currency", "Price & currency mentioned", price_hits,
        "found: " + ", ".join(f"'{w}'" for w in price_hits) if price_hits
        else "no price amount with a currency found (e.g. '39,000원', '₩39,000', 'USD 15')")

    # 3. VAT / tax and shipping keywords (both groups required)
    vat, ship = find_keywords(VAT_RE, plain, 2), find_keywords(SHIPPING_RE, plain, 2)
    parts = ([("VAT/tax: " + ", ".join(f"'{w}'" for w in vat))] if vat else []) + \
            ([("shipping: " + ", ".join(f"'{w}'" for w in ship))] if ship else [])
    if vat and ship:
        d3 = "; ".join(parts)
    elif vat:
        d3 = "; ".join(parts) + " - missing shipping fee info (배송비 / shipping)"
    elif ship:
        d3 = "; ".join(parts) + " - missing VAT/tax info (부가세 포함 여부 / VAT)"
    else:
        d3 = "missing both VAT/tax info (부가세 포함 여부 / VAT) and shipping fee info (배송비 / shipping)"
    add(3, "vat_shipping", "VAT / tax and shipping keywords", bool(vat and ship), d3)

    # 4. Refund / withdrawal keywords
    refund_hits = find_keywords(REFUND_RE, plain, 3)
    add(4, "refund_withdrawal", "Refund / withdrawal keywords", refund_hits,
        "found: " + ", ".join(f"'{w}'" for w in refund_hits) if refund_hits
        else "no refund / withdrawal keywords (환불, 반품, 청약철회, refund, return)")

    # 5. Heading structure (single H1 + at least one H2)
    h1, h2 = heading_counts(text, src.kind)
    if h1 == 1 and h2 >= 1:
        ok5, d5 = True, f"H1 x{h1}, H2 x{h2}"
    elif h1 == 0 and h2 == 0:
        ok5, d5 = False, "no H1/H2 headings found (use '# Title' + '## Section' in text, or <h1>/<h2> in HTML)"
    elif h1 > 1:
        ok5, d5 = False, f"multiple H1 headings (x{h1}) - use one H1; H2 x{h2}"
    elif h1 == 0:
        ok5, d5 = False, f"H2 x{h2} but no H1 title"
    else:
        ok5, d5 = False, f"H1 x{h1} but no H2 sections"
    add(5, "heading_structure", "Heading structure (one H1 + H2 sections)", ok5, d5)

    passed = sum(1 for c in checks if c["passed"])
    score = passed * 20
    grade, grade_note = GRADES.get(score, ("F", "Not machine-readable yet"))
    return checks, passed, score, grade, grade_note


def render_text(result: dict, footer: bool = True) -> str:
    lines = [f"korea-llms-txt-checker v{VERSION} - free 5-point llms.txt teaser",
             f"Source: {result['source']}  [{result['kind']}, {result['chars']:,} chars]"]
    if result.get("note"):
        lines.append(f"Note: {result['note']}")
    lines.append("")
    for c in result["checks"]:
        lines.append(f"  [{'PASS' if c['passed'] else 'FAIL'}] {c['id']}/5  {c['label']} - {c['detail']}")
    lines += ["", f"Score: {result['score']} / 100  -  Grade {result['grade']} ({result['grade_note']})"]
    if footer:
        lines += ["",
                  "This free checker covers 5 basics only: it does not generate files,",
                  "audit 14 GEO signals, or check dark patterns.",
                  f"Full Korea AI-Agent Readiness Kit ($15 one-time): {FULL_KIT_URL}",
                  f"Repo: {REPO_URL}"]
    return "\n".join(lines)


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(
        prog="check_llms.py",
        description="Free 5-point teaser checker for llms.txt / HTML pages (Korean e-commerce lens).")
    parser.add_argument("target", help="URL, local llms.txt / HTML file, or - for stdin")
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    parser.add_argument("--min-score", type=int, default=None, metavar="N", help="exit 1 if score < N (for CI)")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, metavar="SEC", help="HTTP timeout (default 10)")
    parser.add_argument("--no-footer", action="store_true", help="omit the footer lines")
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    args = parser.parse_args(argv)

    try:
        src = load_source(args.target, args.timeout)
    except urllib.error.HTTPError as exc:
        print(f"error: could not fetch {args.target}: HTTP {exc.code} {exc.reason}", file=sys.stderr)
        print("hint: pass the site root (python3 check_llms.py https://shop.example.com) "
              "to auto-try /llms.txt and fall back to the homepage.", file=sys.stderr)
        return 1
    except (urllib.error.URLError, OSError) as exc:
        print(f"error: could not read {args.target}: {exc}", file=sys.stderr)
        return 1

    checks, passed, score, grade, grade_note = run_checks(src)
    result = {"tool": "korea-llms-txt-checker", "version": VERSION, "source": src.label,
              "kind": src.kind, "chars": len(src.text), "note": src.note, "passed": passed,
              "total": 5, "score": score, "grade": grade, "grade_note": grade_note, "checks": checks}
    if args.json:
        print(json.dumps(result, ensure_ascii=True, indent=2))
    else:
        print(render_text(result, footer=not args.no_footer))
    if args.min_score is not None and score < args.min_score:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
