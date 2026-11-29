# Implementation Plan: Contest Compliance Audit

## Overview

The implementation language is Python for the backend and scripts, plus TypeScript for the frontend notice (detected during Clarify). The plan builds the Rule_Check scanner first, then applies data fixes (scam-check lists, seed names, eval cases, docs), then adds the external-service notice and payload guard, verifies the submission zip filter, and finally updates the README, CI and the Compliance_Report. Each step is wired into the previous one, and no code is left orphaned.

## Tasks

- [x] 1. Build the Rule_Check scanner
  - [x] 1.1 Create `backend/scripts/denylist.py` and `backend/scripts/rule_check.py`
    - Add `REAL_ENTITY_DENYLIST` (airlines, ticketing sites, cinema chains, booking hosts, real landmarks found in `seed.py`) and `ALLOWLIST` (`momo` with justification). Raise `ValueError` at import for empty terms.
    - Implement `fold`, `scan_text`, `scan_paths` and `main` with `Violation` and `Match` dataclasses. Reuse `scamcheck.fold` for case and diacritic folding.
    - Scan `backend/`, `frontend/src`, `contracts/`, `eval/`, `docs/` and `README.md`. Skip `.git`, `node_modules`, `.venv`, `dist`, binary files and the denylist module. Warn on stderr for unreadable files and continue.
    - Return exit code 1 on any violation outside the allowlist, otherwise 0.
    - _Requirements: 3.1, 3.2, 3.4, 8.2_

  - [x] 1.2 Write property test for Rule_Check scanning
    - Create `backend/tests/test_rule_check.py`. Add `hypothesis` to `backend/requirements-dev.txt` if missing.
    - **Property 3: Rule_Check deny-list scanning correctness**
    - **Validates: Requirements 3.1, 3.2, 8.2**

- [x] 2. Replace scam-check brand lists with fictional brands
  - [x] 2.1 Rewrite `OFFICIAL_DOMAINS` and `BRAND_KEYWORDS` in `backend/app/scamcheck.py`
    - Use fictional brands on `.example` domains. Keep the `momo` / `momo.vn` entry as the only Brand_Allowlist_Item. Leave detection logic unchanged.
    - _Requirements: 4.1, 4.2, 4.3_

  - [x] 2.2 Update existing scam-check tests and fixtures to the fictional brands
    - Locate the existing scam-check tests under `backend/tests/` and update fixtures. Confirm `brand_impersonation` still reports evidence quoted from the input.
    - _Requirements: 4.3, 4.4_

  - [x] 2.3 Write property test for list integrity
    - Add to a new `backend/tests/test_scamcheck_lists.py`.
    - **Property 5: Scam-check fictional domain/brand list integrity**
    - **Validates: Requirements 4.2**

  - [x] 2.4 Write property test for lookalike detection
    - Add to `backend/tests/test_scamcheck_lists.py`. Generate lookalikes by `o`→`0`, `l`→`1`, hyphen insertion and subdomain prefixing.
    - **Property 6: Brand-impersonation detection on lookalike domains**
    - **Validates: Requirements 4.3**

- [x] 3. Make catalog, eval and docs strictly synthetic
  - [x] 3.1 Replace real landmark and attraction names in `backend/app/seed.py`
    - Replace `TOUR_TEMPLATES` highlights with fictional names (for example "Vịnh Mây Xanh"). Keep city names used only as location keys. Confirm every catalog row comes from generation code.
    - Add the replaced real names to `REAL_ENTITY_DENYLIST`.
    - Describe any visible behavior change for the report.
    - _Requirements: 3.3, 3.5, 3.6, 8.6_

  - [x] 3.2 Update `eval/*.jsonl` and regenerate eval images
    - Apply the rename map to expected values in `eval/cases.jsonl`, `eval/cases_heldout.jsonl` and `eval/cases_phase2.jsonl`.
    - Review `eval/make_images.py` output for real logos, artists, posters or identity documents. Regenerate with fictional content if any are found.
    - _Requirements: 3.7, 8.4_

  - [x] 3.3 Propagate renamed entities to docs
    - Update `docs/guide-1page.md`, `docs/slides-outline.md`, `docs/video-script.md` and `contracts/examples/*`.
    - _Requirements: 3.2, 9.5_

  - [x] 3.4 Run Rule_Check on the repository and clear residual matches
    - Run `python backend/scripts/rule_check.py`. Fix every match outside the allowlist, or add a justified allowlist entry.
    - Run `pytest` in `backend` and confirm it passes with the new names.
    - _Requirements: 3.2, 3.3, 8.1, 8.3_

  - [x] 3.5 Write property test for rename propagation
    - Create `backend/tests/test_rename_propagation.py`. Generate rename maps and synthetic artifact texts.
    - **Property 13: Rename propagation to eval cases and docs**
    - **Validates: Requirements 8.4, 9.5**

- [x] 4. Review deep links
  - [x] 4.1 Review `backend/app/deeplinks.py` and every outbound URL in the Product
    - Ensure `transport_link`, `event_link`, `lodging_link` and `tour_link` return only generic search or internal-page hosts. Add commercial booking hosts to the denylist as URL-host variants. Record each destination for the report.
    - _Requirements: 5.1, 5.2_

  - [x] 4.2 Write property test for deep-link hosts
    - Create `backend/tests/test_deeplinks_safety.py`.
    - **Property 7: Deep-link generators never resolve to a real commercial domain**
    - **Validates: Requirements 5.2**

- [x] 5. External-service notice and payload guard
  - [x] 5.1 Add the external-service notice to the frontend chat-send path
    - Set `externalServiceNoticeShown` on the first text or image send in a session. Show a one-line notice that content is sent to DeepSeek.
    - Add a frontend test for the notice state.
    - _Requirements: 5.4_

  - [x] 5.2 Restrict outgoing LLM and weather payloads in `backend/app/agent.py`
    - Review the payload builders for `LLMClient` and the Open-Meteo request. Ensure they contain only conversation content, city and date, with no credentials, tokens or profile fields.
    - _Requirements: 5.3, 5.5_

  - [x] 5.3 Write property test for the notice state
    - Add to the frontend test suite.
    - **Property 8: External-service notice shown on send**
    - **Validates: Requirements 5.4**

  - [x] 5.4 Write property test for external payload content
    - Create `backend/tests/test_external_payload.py`. Use a fake `LLMClient` to capture payloads.
    - **Property 9: External-service payload excludes personal data beyond chat content**
    - **Validates: Requirements 5.5**

- [x] 6. Verify the submission package filter
  - [x] 6.1 Review and fix `scripts/make_submission_zip.ps1`
    - Confirm the script excludes `.env`, `backend/data/*.db` and API-key-shaped strings. Fix any gap found.
    - _Requirements: 6.7_

  - [x] 6.2 Write property test for forbidden-file exclusion
    - Create `backend/tests/test_submission_zip.py`. Run the script against synthetic temp trees through a thin pytest wrapper. Skip when PowerShell is unavailable.
    - **Property 11: Submission package excludes forbidden files**
    - **Validates: Requirements 6.7**

- [x] 7. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 8. README, CI and Compliance_Report
  - [x] 8.1 Update `README.md` declarations
    - Add the Data_Asset table (source, scope, lawful basis), Pre_Existing_Asset, open-source libraries with licenses, AI tools used in development and at runtime, the synthetic-data and simulated-payment statement, the first-commit date and the contest start date (13/11/2026).
    - Declare any commits dated before 13/11/2026 as Pre_Existing_Asset.
    - _Requirements: 6.1, 6.2, 6.3, 6.5, 6.6_

  - [x] 8.2 Add the Rule_Check step to `.github/workflows/ci.yml`
    - Run `python backend/scripts/rule_check.py` after checkout, before pytest.
    - _Requirements: 8.5_

  - [x] 8.3 Write `docs/compliance-audit.md`
    - Include the rule checklist with one Finding per obligation, the Data_Asset inventory, the `backend/data/*.db` personal-data inspection, External_Service entries, the Real_Entity scan results and the allowlist justifications.
    - Include the scam-check list review, the deep-link destinations, the dependency license table with conflict flags, and the Challenge_Brief theme, AI-core and Điều 18 assessments.
    - Include the verdict, the prioritized fix list with hour estimates, the changed file paths, any visible behavior changes, the Submission_Package checks, the deployment status, the post-Deadline freeze note, and a dated action plan ending at least 1 day before 03/12/2026.
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 2.1, 2.2, 2.3, 2.4, 2.5, 3.1, 3.4, 4.1, 5.1, 5.3, 6.4, 6.5, 6.6, 7.1, 7.2, 7.3, 7.4, 7.5, 7.7, 8.1, 8.6, 9.1, 9.2, 9.3, 9.4, 9.6, 9.7_

  - [x] 8.4 Write table-driven and property tests for report structure
    - Create `backend/tests/test_compliance_report.py`. Parse `docs/compliance-audit.md` for Properties 1, 2, 4, 10 and 14. Add generated `ReportModel` checks for Property 12.
    - **Property 1: Findings completeness and status validity**
    - **Property 2: Data inventory row validity**
    - **Property 4: Brand allowlist justification completeness**
    - **Property 10: Dependency license table completeness and conflict flagging**
    - **Property 12: Verdict consistency with findings and conditional required sections**
    - **Property 14: Action plan date-buffer invariant**
    - **Validates: Requirements 1.3, 1.4, 2.2, 2.3, 3.4, 6.4, 7.2, 7.6, 7.7, 9.7**

- [x] 9. Final checkpoint - Ensure all tests pass
  - Run `pytest` in `backend`, `npm test` and `npm run build` in `frontend`, and `python backend/scripts/rule_check.py`. Ensure all pass, ask the user if questions arise.
  - _Requirements: 8.2, 8.3_

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster MVP.
- Each task references specific requirements for traceability.
- Property tests validate the universal properties in the design. The report-structure tests (task 8.4) parse the actual report.
- Requirements 6.4 and 9.1 to 9.4 are audit review items, covered by task 8.3.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2", "2.1", "3.1", "4.1", "5.1", "5.2", "6.1"] },
    { "id": 2, "tasks": ["2.2", "3.2", "3.3", "4.2", "5.3", "5.4", "6.2"] },
    { "id": 3, "tasks": ["2.3", "3.4"] },
    { "id": 4, "tasks": ["2.4", "3.5"] },
    { "id": 5, "tasks": ["7"] },
    { "id": 6, "tasks": ["8.1", "8.2"] },
    { "id": 7, "tasks": ["8.3"] },
    { "id": 8, "tasks": ["8.4"] },
    { "id": 9, "tasks": ["9"] }
  ]
}
```
