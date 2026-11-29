# Design Document

## Overview

This feature produces a compliance audit of the Product against `the_le_cuoc_thi.md` and `momo_techday_2026.md`, with emphasis on data-usage articles (Điều 11, 12.2-12.5, 28, 31). The work has two halves:

1. **Audit artifact**: `docs/compliance-audit.md`, a structured Markdown report containing a rule checklist, a Data_Asset inventory, a Real_Entity scan, an acceptability verdict, and a dated fix plan.
2. **Repository fixes**: code and data changes so the Product satisfies the checklist, plus a reusable `Rule_Check` script (`backend/scripts/rule_check.py`) that enforces "no Real_Entity names outside the allowlist" going forward, wired into CI.

The audit is produced largely by document review (reading source files, git history, and the two rule documents), which is not itself unit-testable. What *is* testable and must be built as real, exercised code is the `Rule_Check` scanner, the scam-check fictional-brand lists, the deep-link generators, the submission-zip exclusion filter, and the renamed catalog/eval/docs consistency. The design below separates "audit narrative" (human/LLM judgment, produced once) from "mechanisms" (code with properties that must hold for all valid inputs, covered by tests).

## Architecture

```
contest-compliance-audit/
├─ docs/compliance-audit.md          (the Compliance_Report, written by the Auditor)
├─ backend/scripts/
│  ├─ rule_check.py                  (new) Real_Entity deny-list scanner, CLI + importable function
│  └─ denylist.py                    (new) Real_Entity deny list + Brand_Allowlist_Item list (data only)
├─ backend/app/scamcheck.py          (edited) OFFICIAL_DOMAINS / BRAND_KEYWORDS -> fictional brands, *.example domains
├─ backend/app/seed.py               (edited) TOUR_TEMPLATES highlights -> fictional place names where real landmarks were used
├─ backend/app/deeplinks.py          (edited, if needed) ensure link targets are generic search engines or internal pages, never a named real booking site
├─ backend/tests/test_rule_check.py  (new) property + example tests for Rule_Check
├─ backend/tests/test_scamcheck.py   (edited) fixtures updated to fictional brands; new property tests for lookalike detection
├─ eval/*.jsonl                      (edited) expected values updated to match renamed catalog entities
├─ docs/guide-1page.md, slides-outline.md, video-script.md  (edited) renamed entities propagated
├─ README.md                         (edited) Data_Asset table, Pre_Existing_Asset/OSS/AI-tool declarations, first-commit date
├─ scripts/make_submission_zip.ps1   (reviewed, edited if needed) forbidden-file exclusion kept intact and verified
└─ .github/workflows/ci.yml          (edited) add a step running rule_check.py
```

Data flow for the Rule_Check mechanism (the only runtime mechanism this feature adds):

```
denylist.py (Real_Entity terms, Brand_Allowlist_Item terms)
        │
        ▼
rule_check.py: walk repo file set → fold/normalize text → regex match against deny terms
        │
        ▼
for each match: is matched term in Brand_Allowlist_Item? 
        │                               │
        no                              yes
        ▼                               ▼
  record violation (file, line,    record as skipped (not a violation)
  matched term)                     
        │
        ▼
exit code = 0 if no violations else 1; print violations to stdout
```

## Components and Interfaces

### 1. `backend/scripts/denylist.py` (new)

Pure data module, no I/O:

```python
# Real_Entity names that must not appear outside ALLOWLIST. Case/diacritic-insensitive match.
REAL_ENTITY_DENYLIST: tuple[str, ...] = (
    "vietjet", "vietnam airlines", "bamboo airways", "traveloka", "agoda", "booking.com",
    "ticketbox", "cgv", "galaxy cinema", "vexere", "futa bus", "duong sat viet nam",
    # ... real landmark / attraction names found during the audit (e.g. "ha long", "trang an", ...)
)

# Real_Entity names the Product is allowed to reference, with justification.
ALLOWLIST: dict[str, str] = {
    "momo": "Contest organizer brand; Product is a MoMo TechDay 2026 submission.",
}
```

`REAL_ENTITY_DENYLIST` is seeded from the audit's Real_Entity scan (Requirement 3.1) and is the single source of truth that both the report's Finding list and the automated scanner share.

### 2. `backend/scripts/rule_check.py` (new)

```python
def fold(text: str) -> str: ...                       # reuse scamcheck.fold (lowercase, strip diacritics, same length)
def scan_text(text: str, denylist=REAL_ENTITY_DENYLIST, allowlist=ALLOWLIST) -> list[Match]: ...
def scan_paths(paths: list[Path]) -> list[Violation]:  # file, line_no, matched_term
def main(argv: list[str]) -> int: ...                  # CLI entry; returns 1 if any Violation, else 0
```

`Violation` and `Match` are small dataclasses: `(path, line_no, term, excerpt)`. `scan_paths` walks the repository excluding `.git`, `node_modules`, `.venv`, `dist`, binary files, and the denylist module itself (to avoid the deny list flagging its own entries); it checks `backend/`, `frontend/src`, `contracts/`, `eval/`, `docs/`, `README.md`.

CLI usage: `python backend/scripts/rule_check.py` → prints violations, exits non-zero on any match outside the allowlist. Wired into `.github/workflows/ci.yml` as a step after checkout, before or alongside pytest.

### 3. `backend/app/scamcheck.py` (edited)

`OFFICIAL_DOMAINS` and `BRAND_KEYWORDS` are rewritten to fictional brand names mapped to reserved example domains (RFC 2606 `.example` TLD, e.g. `momopay.example`, `vietsky.example`), except the `momo.vn` → `MoMo` entry, which is the Brand_Allowlist_Item and is justified in the Compliance_Report. `analyze_url`'s detection logic (`_lookalike`, `registered_domain`, keyword matching) is unchanged — only the data changes, so `brand_impersonation` detection still fires on lookalikes of the new fictional domains.

### 4. `backend/app/seed.py` (edited)

`TOUR_TEMPLATES` highlight lists currently include real landmark names (e.g. "vịnh Hạ Long", "Tràng An", "Hang Múa", "chợ nổi Cái Răng", "địa đạo Củ Chi", "Bà Nà", "cầu Vàng", "lăng tẩm", "đèo Hải Vân", "phố cổ Hội An"). The audit (Requirement 3.6) classifies each: city names used only as location keys (`"da nang"`, `"hue"`) are not Real_Entity names requiring replacement; named landmarks/attractions used as sellable content are replaced with fictional equivalents (e.g. "Vịnh Mây Xanh", "Thành cổ Đất Nung", "Chợ nổi Dòng Sông Mẫu") unless the Compliance_Report records an explicit allowlist justification. `VENUES` entries already use the word "Mẫu" (sample) and are treated as already-fictional.

### 5. `backend/app/deeplinks.py` (reviewed)

Current deep links resolve to `https://www.google.com/search?q=...` or `https://www.google.com/travel/flights?q=...` — a generic search engine, not a named real booking/ticketing site, so Requirement 5.2's trigger condition does not currently apply. The audit records this finding as Compliant with evidence, and the design keeps the generator functions' contract unchanged: `transport_link`, `event_link`, `lodging_link`, `tour_link` must never return a host from the Real_Entity denylist's commercial-site set (added to `REAL_ENTITY_DENYLIST` as a URL-host variant for the property test).

### 6. External-service notice (Requirement 5.4)

A small, pure helper is added to the frontend chat-send path (or reused if one exists) that sets a `externalServiceNoticeShown` flag to `true` the first time a user sends a message or image in a session, driving a one-line UI notice ("Nội dung được gửi tới DeepSeek API"). Backend-side, `backend/app/agent.py`'s request-building function is reviewed so that the payload sent to `LLMClient` contains only the conversation messages (text/image content the user supplied) and no stored personal fields (e.g. no auth password hash, no admin token) — Requirement 5.5.

### 7. `scripts/make_submission_zip.ps1` (reviewed)

Existing script already excludes `.env` and scans for leaked keys (per README). The audit re-verifies the exclusion list also covers `backend/data/*.db` and adds any gap found. The property test treats the exclusion logic as a pure function over a file-path list (extracted from the script's filter predicate re-implemented in Python/Pester-equivalent for testing, or tested via a thin pytest wrapper that shells out to the script against a synthetic temp directory).

## Data Models

**Finding** (row in the Compliance_Report's checklist/inventory tables):
```
{ id: str, rule_ref: str, area: str, evidence: str,
  severity: "Blocker" | "Major" | "Minor",
  status: "Compliant" | "Non-compliant" | "Needs-confirmation" }
```

**DataAssetRow**:
```
{ asset: str, source: str, scope: str,
  lawful_basis: "public" | "licensed" | "consented" | "anonymized" | "synthetic" | None }
```

**BrandAllowlistItem**:
```
{ term: str, justification: str }
```

**ReportModel** (the parts of the report that are machine-checkable):
```
{ findings: list[Finding], data_assets: list[DataAssetRow],
  allowlist: list[BrandAllowlistItem],
  verdict: "Acceptable after fixes" | "Not acceptable",
  fixes: list[{ priority: int, description: str, effort_hours: float }],
  replacement_idea: { theme: str, target_user: str, synthetic_data_statement: str, scope: str } | None,
  action_plan: list[{ task: str, date: date }] }
```

This `ReportModel` is not necessarily a runtime class shipped in `backend/app/` — it is the schema the audit document's tables conform to, and it is what the property tests in "Correctness Properties" construct synthetically (random instances) to check the *rules* (e.g. verdict/findings consistency), independent of the one specific report instance written for this audit.

**Violation / Match** (Rule_Check):
```
{ path: str, line_no: int, term: str, excerpt: str }
```

## Error Handling

- `rule_check.py` must not crash on binary files, non-UTF-8 files, or missing files; it skips unreadable files with a warning to stderr and continues, so CI failures are always real matches, never tool errors.
- `scan_text` treats an empty or whitespace-only deny term as a configuration error (`ValueError`) at import time (fails fast rather than matching everything).
- Scam-check `analyze_url`/`check` behavior is unchanged except for data; existing error handling (empty-text `ValueError`) is preserved.
- The audit explicitly records (as Findings, not code) any item where evidence is inconclusive, using status `Needs-confirmation`, so the report never silently drops an obligation (Requirement 1.4).

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Findings completeness and status validity

For all checklist obligations listed in a Compliance_Report, there exists exactly one Finding referencing that obligation, and that Finding's `status` is one of `Compliant`, `Non-compliant`, `Needs-confirmation`.

**Validates: Requirements 1.3, 1.4**

### Property 2: Data inventory row validity

For any Data_Asset inventory row, if `lawful_basis` is set it is one of `public`, `licensed`, `consented`, `anonymized`, `synthetic`; and for any row where `source` or `lawful_basis` is empty/undetermined, the corresponding Finding's `severity` is `Blocker`.

**Validates: Requirements 2.2, 2.3**

### Property 3: Rule_Check deny-list scanning correctness

For any text corpus and any deny-list term planted at a known file and line, `scan_paths` reports a `Violation` with that exact file and line; for any corpus containing only terms from `ALLOWLIST` or no deny-list terms at all, `scan_paths` returns no violations; and `main()` exits non-zero if and only if `scan_paths` returns at least one violation whose term is not in `ALLOWLIST`.

**Validates: Requirements 3.1, 3.2, 8.2**

### Property 4: Brand allowlist justification completeness

For all entries in the Brand_Allowlist_Item list of a Compliance_Report, the `justification` field is non-empty.

**Validates: Requirements 3.4**

### Property 5: Scam-check fictional domain/brand list integrity

For all `(keyword, domain)` pairs in `BRAND_KEYWORDS` and all `(domain, label)` pairs in `OFFICIAL_DOMAINS` after the fix, either the entry is the declared Brand_Allowlist_Item (`momo`/`momo.vn`) or the domain's registrable TLD is a reserved example TLD and the label/keyword does not match any term in `REAL_ENTITY_DENYLIST`.

**Validates: Requirements 4.2**

### Property 6: Brand-impersonation detection on lookalike domains

For any fictional brand keyword `k` in `BRAND_KEYWORDS` and any lookalike host constructed from `k` by character substitution (`o`→`0`, `l`→`1`), hyphen insertion, or subdomain prefixing such that the resulting registrable domain differs from the official domain for `k`, `analyze_url` on that host reports an issue with code `brand_impersonation` and an `evidence` excerpt drawn from the input host.

**Validates: Requirements 4.3**

### Property 7: Deep-link generators never resolve to a real commercial domain

For any valid synthetic `(mode, origin, dest, date)`, `(title, city)`, `(name, city)` input, the host of the URL returned by `transport_link`, `event_link`, `lodging_link`, or `tour_link` is never a member of the real-commercial-domain set in `REAL_ENTITY_DENYLIST`.

**Validates: Requirements 5.2**

### Property 8: External-service notice shown on send

For any chat session, after the first user message or image is sent, the `externalServiceNoticeShown` state is `true`, regardless of the message's text or image content.

**Validates: Requirements 5.4**

### Property 9: External-service payload excludes personal data beyond chat content

For any conversation state and any outgoing payload built for the `LLMClient` or the Open-Meteo request, the payload's fields are a subset of `{conversation messages' text/image content, city, date}` and contain no stored credential, token, or user-profile field.

**Validates: Requirements 5.5**

### Property 10: Dependency license table completeness and conflict flagging

For all dependencies parsed from `backend/requirements.txt` and `frontend/package.json`, the Compliance_Report's dependency table contains a row for that dependency with a non-empty `license` field; and for all rows whose `license` is in the defined conflicting-license set, the row is flagged.

**Validates: Requirements 6.4**

### Property 11: Submission package excludes forbidden files

For any synthetic source tree containing files matching `.env`, `*.db`, or a planted API-key-shaped string, `make_submission_zip.ps1`'s resulting archive contains none of those files/strings; for a tree without them, the archive is built unchanged.

**Validates: Requirements 6.7**

### Property 12: Verdict consistency with findings and conditional required sections

For any `ReportModel` instance: if `verdict = "Not acceptable"` then there exists at least one Finding with `severity = "Blocker"` that is marked unresolvable before the Deadline, and `replacement_idea` is not `None` and has non-empty `theme`, `target_user`, `synthetic_data_statement`, and `scope`; if `verdict = "Acceptable after fixes"` then every Finding with `severity = "Blocker"` is marked resolvable, `fixes` is sorted ascending by `priority`, and every fix has `effort_hours > 0`.

**Validates: Requirements 7.2, 7.6, 7.7**

### Property 13: Rename propagation to eval cases and docs

For any rename map `{old_name -> new_name}` produced by the Real_Entity fix pass, and for any target artifact in `{eval/*.jsonl, docs/guide-1page.md, docs/slides-outline.md, docs/video-script.md}` that contained `old_name` before the fix, after the fix the artifact's text contains `new_name` and does not contain `old_name`.

**Validates: Requirements 8.4, 9.5**

### Property 14: Action plan date-buffer invariant

For all action items in the Compliance_Report's dated action plan, the item's date is no later than `Deadline` minus 1 day.

**Validates: Requirements 9.7**

## Testing Strategy

**Unit/example tests** (specific scenarios, not varying systematically):
- Checklist contains the six named obligation areas from Requirement 1.2 (one example check over the written report).
- `backend/data/*.db` inspected for personal-data columns (one-time inspection, recorded as a Finding, not a test).
- README contains the Data_Asset table, Pre_Existing_Asset/OSS/AI-tool sections, synthetic-data statement, and first-commit vs. contest-start dates (structural presence checks).
- `.github/workflows/ci.yml` contains a step invoking `rule_check.py`.
- `pytest` (backend) and `npm test && npm run build` (frontend) pass after fixes are applied — run as a verification gate, not written as new tests.
- Scam-check existing unit tests (`test_scamcheck.py`) updated to use the new fictional domains/brands as fixtures.

**Property tests** (minimum 100 iterations each, using the backend's existing `hypothesis`-style or manual randomized-input harness — add `hypothesis` to `requirements-dev.txt` if not already present):
- Property 3 (Rule_Check scanning) — generate random file trees with planted deny terms at random lines, random casing/diacritics, random allowlisted terms mixed in.
- Property 6 (brand-impersonation detection) — generate random lookalike transformations of each `BRAND_KEYWORDS` entry.
- Property 7 (deep-link host safety) — generate random city/title/name/date combinations across all four generator functions.
- Property 9 (external payload content) — generate random conversation histories and user profiles, assert payload field set.
- Property 11 (submission zip exclusion) — generate random synthetic file trees with and without forbidden files.
- Property 12 (verdict consistency) — generate random `ReportModel` instances (random findings, random verdict) and check the conditional invariants.
- Property 13 (rename propagation) — generate random rename maps and synthetic artifact texts containing the old names.

Each property test is tagged **Feature: contest-compliance-audit, Property N: <short title>** and references the corresponding design property. Properties 1, 2, 4, 10, and 14 are lower-value for 100+ iteration randomized testing because the underlying input space (one report instance's parsed tables) is small and finite in practice; these are implemented as parametrized table-driven tests over the actual parsed report content (still automated, still assertion-based, run alongside the property tests) rather than hypothesis-style generators, while Properties 3, 6, 7, 9, 11, 12, and 13 get full property-based treatment with 100+ random iterations since their input spaces (arbitrary text, arbitrary domains, arbitrary file trees, arbitrary report model instances) are large and varying input meaningfully changes behavior.
