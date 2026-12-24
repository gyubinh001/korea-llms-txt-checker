# korea-llms-txt-checker

**A free, zero-dependency 5-point `llms.txt` checker for stores that want AI shopping agents to read them correctly — with Korean e-commerce keywords in mind.**

English · [한국어 요약](#한국어-요약) · [日本語 フルキット (Gumroad)](https://gyubinh.gumroad.com/l/korea-ai-agent-readiness-kit-ja) · [中文 完整套件 (Gumroad)](https://gyubinh.gumroad.com/l/korea-ai-agent-readiness-kit-zh)

One Python file, standard library only, no signup, no telemetry, no scraping. Point it at a URL, a local `llms.txt`, or an HTML page and get a 0–100 score in a second:

```bash
python3 check_llms.py https://your-store.example.com
```

```
korea-llms-txt-checker v1.0.0 - free 5-point llms.txt teaser
Source: samples/llms-good.txt  [text, 1,160 chars]

  [PASS] 1/5  File exists and has content - 1,159 characters
  [PASS] 2/5  Price & currency mentioned - found: '24,000원', '19,500원', '9,800원'
  [PASS] 3/5  VAT / tax and shipping keywords - VAT/tax: 'VAT', '부가세'; shipping: 'shipping', '제주'
  [PASS] 4/5  Refund / withdrawal keywords - found: 'Returns', 'refunds', 'Withdrawal'
  [PASS] 5/5  Heading structure (one H1 + H2 sections) - H1 x1, H2 x5

Score: 100 / 100  -  Grade A (AI-ready)
```

---

## Why this exists

AI shopping agents and AI answer engines increasingly read a store through a handful of machine-readable files — most commonly [`llms.txt`](https://llmstxt.org/) (an H1 title, a blockquote summary, H2 sections with links). When the basics are missing, an agent has to guess, or it quietly skips the store.

Korean stores tend to trip agents on a few specific things:

- **VAT is usually baked into the price** (부가세 포함) — an agent that assumes US-style tax-exclusive pricing misquotes the total.
- **Shipping is not just "free / flat"**: base fee, free-shipping threshold, and extra charges for Jeju / Ulleungdo / Dokdo / remote islands (제주·도서산간).
- **Withdrawal & refunds follow Korean e-commerce rules** (청약철회, 환불) — buyers and agents look for the 7-day withdrawal window and the refund timeline.
- **Headings and sections**: a single H1 plus clear H2 sections are what make the file parseable at all.

This checker gives you a quick, honest read on those five basics. It is a **teaser** — small on purpose.

## What it checks (20 points each, 100 total)

| # | Check | Passes when |
|---|-------|-------------|
| 1 | **File exists and has content** | The file / URL is reachable and has ≥ 30 non-whitespace characters (when a bare site URL has no `/llms.txt`, check 1 fails and the homepage HTML is scored instead) |
| 2 | **Price & currency** | A number is paired with a currency, e.g. `24,000원`, `₩24,000`, `$15`, `USD 15`, `¥2,300` |
| 3 | **VAT / tax and shipping keywords** | At least one VAT/tax keyword (`부가세`, `부가가치세`, `VAT`, `tax`, `세금 포함`) **and** one shipping keyword (`배송`, `도서산간`, `제주`, `shipping`, `delivery`) |
| 4 | **Refund / withdrawal keywords** | Any of `환불`, `반품`, `청약철회`, `refund`, `return(s)`, `withdrawal`, `cancellation` |
| 5 | **Heading structure** | Exactly one Markdown `# H1` (or `<h1>`) **and** at least one `## H2` (or `<h2>`) |

Grades: **100 A (AI-ready)** · **80 B (Good — minor gaps)** · **60 C (Needs work)** · **40 D (Weak)** · **0–20 F (Not machine-readable yet)**.

## Usage

Requirements: **Python 3.9+** (tested on 3.12). Nothing to install — no pip, no dependencies.

```bash
# 1) Clone (or just download check_llms.py — that is the whole tool)
git clone https://github.com/gyubinh001/korea-llms-txt-checker.git
cd korea-llms-txt-checker

# 2) Try the bundled fictional samples
python3 check_llms.py samples/llms-good.txt      # 100 / 100  Grade A
python3 check_llms.py samples/llms-weak.txt      #  20 / 100  Grade F
python3 check_llms.py samples/page-good.html     # HTML input works too

# 3) Check your own store
python3 check_llms.py https://your-store.example.com          # tries /llms.txt, falls back to the homepage HTML
python3 check_llms.py https://your-store.example.com/llms.txt # direct file
python3 check_llms.py ./public/llms.txt                       # local file
cat llms.txt | python3 check_llms.py -                        # stdin

# 4) Machine-readable output / CI gate
python3 check_llms.py https://your-store.example.com --json
python3 check_llms.py ./public/llms.txt --min-score 80        # exits 1 if the score is below 80
```

### Options

| Flag | What it does |
|------|--------------|
| `--json` | Print the full result (score, grade, each check with detail) as JSON |
| `--min-score N` | Exit with status 1 when the score is below N (useful in a build step) |
| `--timeout SEC` | HTTP timeout in seconds (default `10`) |
| `--no-footer` | Omit the footer lines (promo + repo URL) |
| `--version` | Print the version |

### How a bare URL is resolved

- `https://store.example.com` or `https://store.example.com/` → fetches `https://store.example.com/llms.txt` first.
  If that returns an HTTP error, it fetches the homepage and scores the HTML instead — and **check 1 fails honestly** with a note like `/llms.txt returned HTTP 404; scanned the page HTML instead`.
- Any URL with a path (`.../llms.txt`, `.../products/earbuds`) → fetched as given. HTML or plain text is detected automatically.
- Fetches are capped at **1 MB**, use a single request (no crawling of links), and send a descriptive `User-Agent`.

## Honest limitations

- **Keyword heuristics, not an LLM.** "Refund" in a sentence counts the same as a real refund policy. Read the result as a checklist prompt, not a verdict.
- **Korean + English keywords only.** Other languages will mostly fail checks 3–4 even if the info is there.
- **Doesn't follow links** or validate Schema.org / OpenAPI / MCP files. It does not check dark patterns.
- **Not legal advice** and **not a compliance audit**.
- **No guarantees**: a 100/100 here does not mean an AI will cite, rank or recommend your store.
- **Do not stuff keywords you don't actually offer.** Listing a refund policy or VAT statement that is not true can violate advertising rules (in Korea, 표시광고법) — write what you actually do.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

15 unittest cases cover the good/weak samples, HTML mode, stdin, JSON output, `--min-score` exit codes, and URL mode (a throwaway localhost server: `/llms.txt` found, 404 fallback to homepage, direct 404). No third-party packages and no outbound internet needed.

## Full version (optional) — Korea AI-Agent Readiness Kit, **$15 one-time**

This checker stays free and MIT-licensed. If you want the complete, production-ready toolkit behind it, there is a paid 5-module kit (single $15 price, commercial license included):

| Store | Link |
|-------|------|
| Gumroad · English | https://gyubinh.gumroad.com/l/korea-ai-agent-readiness-kit |
| Payhip · English | https://payhip.com/b/2Gp1D |
| Gumroad · 日本語 | https://gyubinh.gumroad.com/l/korea-ai-agent-readiness-kit-ja |
| Gumroad · 中文 | https://gyubinh.gumroad.com/l/korea-ai-agent-readiness-kit-zh |

Korean edition: Kmong (`크몽`) listing **#980003** — currently in review (planned as a single 19,000원 file once approved).

What the full kit adds over this free teaser:

1. **AI-readable generator** — one store JSON → `llms.txt`, Schema.org JSON-LD (VAT-included flag, Jeju/island shipping surcharge, `MerchantReturnPolicy`), OpenAPI 3.1, MCP tool manifest + validator.
2. **Trust receipt** — canonical JSON + SHA-256 tamper-evident receipt CLI.
3. **4 Korea-specific agent tools** — business-registration-number checksum, PII masking, withdrawal/refund deadline calculator (Korean holidays 2026–2028), terms risk scanner; MCP-compatible stdio JSON-RPC.
4. **GEO audit (14 items, 0–100)** — 14 positive signals, dark-pattern deductions (up to 20), and a self-contained interactive HTML report.
5. **3 Korean gap datasets** — cancellation & refund map, eligibility rules engine, auth/payment friction spec (fictional examples + 20 records verified from official public pages on 2026-12-23).
6. **Docs & QA** — 339 unit tests + browser QA, `LEGAL_RISK_REVIEW.md` (statutes checked on law.go.kr + 16 court precedents, 2026-12-23), commercial license.

All sample data in the kit is fictional, the code has no scraper or HTTP client, and the kit states plainly that it is general-purpose tooling, not legal advice.

## 한국어 요약

**무료 5항목 `llms.txt` 체커** — `check_llms.py` 파일 하나만 받아 Python 3.9+로 실행하면 끝입니다 (설치·의존성 없음).

```bash
python3 check_llms.py https://내스토어.example.com   # /llms.txt 시도 → 없으면 홈페이지 HTML 점검
python3 check_llms.py 내_llms.txt                    # 로컬 파일
python3 check_llms.py 내_llms.txt --json             # JSON 출력
```

점검 항목(각 20점, 총 100점): ① 파일 존재·내용 ② 가격·통화 표기 ③ 부가세·배송비 키워드 ④ 환불·청약철회 키워드 ⑤ 제목 구조(H1 1개 + H2).

- 이 체커는 **키워드 휴리스틱**이며 법률 자문이 아니고, AI 검색 인용·순위를 보장하지 않습니다. 실제로 제공하지 않는 조건을 키워드로만 채워 넣지 마세요(표시광고법 위반 위험).
- 전체 5모듈 키트(생성기 + GEO 14항목 리포트 + 신뢰 영수증 + 한국 특화 도구 4종 + 데이터셋 3종 + 판례 16건 법무 검토)는 **$15 단일가**: [Gumroad (EN)](https://gyubinh.gumroad.com/l/korea-ai-agent-readiness-kit) · [Payhip (EN)](https://payhip.com/b/2Gp1D) · [Gumroad (JA)](https://gyubinh.gumroad.com/l/korea-ai-agent-readiness-kit-ja) · [Gumroad (ZH)](https://gyubinh.gumroad.com/l/korea-ai-agent-readiness-kit-zh)
- 한국어판 전체 키트는 크몽 서비스 번호 `#980003`으로 심사 중입니다(승인 후 19,000원 단일 파일로 공개 예정).

## License

MIT — see [LICENSE](LICENSE). The sample files are fictional (`example.kr`). Issues and pull requests are welcome.
