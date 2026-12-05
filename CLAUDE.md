# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

무안지역 영농경영플랫폼 (Crop Data Twin Platform) — a farm management system for Muan-region rice (and
later onion/garlic/sweet potato/pepper) growers. One-line definition (see `docs/DECISIONS.md`): it twins a
real farm's fields, crop cycles, work, inputs, growth, risk, harvest, quality, storage, sales, settlement
and profit into data connected by a single `crop_cycle_id`, to answer "what field, what crop, how grown,
what was spent, what was earned, what to change next year."

**Current state (2026-12-04): Gate 4 (구현) is implemented — `backend/` (FastAPI), `frontend/` (Vue 3 PWA), `tests/`, `database/` exist. MVP 157 FR: Core 126/128 + Extended 27/29 Done; FR-AUTH-05·25·DISASTER-02·STORE-03 are Done candidates (state in `docs/traceability/matrix.csv`). Gate 4 verdict is '조건부 완료' (see `docs/orchestration/results/FINAL-REPORT-GATE4.md`); Gate 5 (배포·운영 DB 적용) needs the user's explicit approval phrase. **Production DB: `farm_db` `public` has DDL 1~29 applied (DDL 19~29 on 2026-12-05 with the user's explicit approval; 79 base tables, backup under `D:/WKS/backups`, report `docs/orchestration/results/PROD-DDL-APPLY-2026-12-05.md`). Deployment (starting app/worker/web services) still needs the user's explicit approval — never deploy on your own.** Orchestration state: `docs/orchestration/STATE.md`, `HANDOFF.md`, `DEFECTS.md`. Nothing has ever been pushed; never push unless asked.**

## The one rule that matters most here

**All decisions live in `docs/DECISIONS.md` (ADR, technical) and `docs/BUSINESS_MODEL_DECISIONS.md` (BMD,
business) — nowhere else.** Every other document (PRD, DDL, future code) must cite an ADR/BMD ID as its
source, never invent a decision inline. This was violated once mid-project (a decision was hand-written
into the PRD with an undefined tag and no ADR backing it, which produced an internal contradiction between
two requirements) and had to be un-done. When a new decision is needed:
1. Write the ADR or BMD entry first (Accepted/Proposed/Rejected/Superseded, with 문맥/결정/결정이유/영향).
2. Only then update downstream docs (PRD, DDL) to cite it.
3. Never delete a superseded ADR/BMD — mark it `Superseded`, link the replacement, keep the text for history.

As of 2026-11-14: 157 ADRs (`ADR-0001`–`ADR-0157`; all `Accepted`), one `Superseded`; ADR-0057 partially superseded by
ADR-0061) and 21 BMDs (`BMD-0001`–`BMD-0021`; all `Accepted`; BMD-0021 is the physical-AI-ready consent model paired with ADR-0154). The requirements doc (`docs/prd/`, currently
`v1.23` as of 2026-11-04, 164 FR / 25 NFR) has zero open `[결정필요]` items — every FR cites the ADR/BMD that decided it. FR
priority is three-tiered: `MVP-Core` (126 FR — the transactional backbone, incl. user signup FR-AUTH-26~28
and FR-PROFIT-09 breakeven), `MVP-Extended` (29 FR, 7 observation/risk/quality domains, implemented after
Core per BMD-0018), and `POST-MVP` (7 FR).

**Screen-by-screen design review (2026-10-05~10-07)**: all 56 MVP screens at that time (Core 40 incl. new SCR-ACCOUNT-05
signup screen, Extended 16) were checked field-by-field against business need and against the API/DDL, in
8 batches (묶음 A~H), tracked in `docs/design/영농경영플랫폼_화면점검_등록부_v0.9.docx` (the register — a
point-in-time finding log, not a decision source; every finding that required a decision was first written
up as an ADR). That review produced ADR-0090–ADR-0110 (login identifier = user_id not phone, signup flow,
representative/대표자 as an account attribute, field assignment, cash/management cost basis, sales channel
codes, breakeven definition, season-close and reopen-approval controls, AI-advice data minimization,
disaster/disposal evidence-photo rules, quality-grade-change pricing, etc.) — read those before touching
auth, account/representative, cost, sales, closing, or Extended-observation logic. The register's batches
are now all 승인 (approved) and every one of the 56 wireframe screens has been patched with its findings
(2026-10-10); only the real-DB `migration` work the register points to (DDL 9/10/11, all still drafts
pending dry-run + approval) is still open.

## Document map

| Path | Role | Authoritative? |
|---|---|---|
| `docs/DECISIONS.md` | ADR log — technical decisions | **Yes — source of truth** |
| `docs/BUSINESS_MODEL_DECISIONS.md` | BMD log — business/product decisions | **Yes — source of truth** |
| `docs/DATA_SOURCE_LICENSE_POLICY.md` | External public-data license handling rules | Yes |
| `docs/prd/영농경영플랫폼_요구사항정의서_v1.23.docx` | Requirements (FR/NFR), derived from ADR/BMD. v1.23 (2026-11-04): adds new DOM-23(메뉴·내비게이션 관리, MENU) + FR-MENU-01, at the user's direct request, formalizing ADR-0144's deliberately-left-"proposed" scope (§1 domain list, §5 coverage table, totals 163→164 FR / MVP-Core 127→128 updated). v1.22 (2026-10-18): FR-AUTH-29 (SYS_ADMIN user search), §5 totals corrected 151→163. v1.21 (2026-10-07): adds FR-AUTH-26/27/28 (signup, phone OTP, password reset/unlock) and FR-PROFIT-09 (breakeven qty/price, target gap); reworks FR-AUTH-07/11/21/22, FR-SALE-01/04, FR-COST-01, FR-MATERIAL-03, FR-PLAN-02, FR-WORK-03/10, FR-PEST-02, FR-RISK-01, FR-DISASTER-01, FR-STORE-04, FR-QUAL-04 per the screen-review register (ADR-0090~0110). **Older PRD snapshots (v1.1–v1.20) were deleted 2026-10-10** at the user's request, but v1.21/v1.22 are being kept alongside v1.23 per a 2026-11-04 instruction to stop deleting old versions of this family going forward; history lives in this file's own 변경 이력 table and in `docs/DECISIONS.md` | Yes, current is v1.23 (older versions from 2026-11-04 onward are kept, not deleted) |
| `docs/design/` | All design-stage (설계 단계) deliverables — Permission map, API specs, screen design specs, screen-review register — moved out of `docs/` root into this subfolder on 2026-09-30. PRD stays in `docs/prd/` (its own established folder); DDL stays in `database/ddl/` (code, not a doc); ADR/BMD logs and the cross-stage roadmap stay at `docs/` root. **Pruning policy has flip-flopped twice in 24 hours — current rule as of 2026-11-04 is "keep everything, delete nothing," full stop**, for every file family in this folder and in `docs/prd/` (Permission map, 역할권한매트릭스, screen-design specs, PRD, API spec `.md` files). History: 2026-11-03 "latest-only" was applied broadly (older 화면설계명세서 `_vN` snapshots, v1.17–v1.29 Core and v1.9–v1.13 Extended, were deleted that day), then reversed again the same day at the user's explicit instruction, and reversed a second time on 2026-11-04 when the user said "기존 성과물은 삭제하지 말고 유지하고 별도 버전을 올려" while asking for `NAV_MENU_MANAGE`/FR-MENU-01 to be formalized across PRD/Permission맵/역할매트릭스/API spec/screen-spec — that instruction is being treated as the standing rule going forward, not a one-off, until the user says otherwise. DDL files under `database/ddl/` were never touched by any of this churn — sequential migrations, never deleted | — |
| `docs/design/영농경영플랫폼_화면점검_등록부_v0.9.docx` | The screen-by-screen review register (all 56 screens, batches A–H, all 승인/approved). A finding log, not a decision source — every finding needing a decision has a matching ADR (ADR-0090–0110) before being marked 반영. Older `v0.1`–`v0.8` were deleted 2026-10-10; this file's own 변경 이력 table carries that history | Yes, for review status — not a decision source |
| `docs/design/영농경영플랫폼_Permission매핑표_v1.11.docx` | Current. v1.11 (2026-11-04): adds `NAV_MENU_MANAGE` (FARM_OWNER·SYS_ADMIN only, FR-MENU-01, new DOM-23 section) — formalizes what ADR-0144 had deliberately left as "proposed", at the user's direct request. 70 codes. v1.10 (2026-10-07): adds `ACCOUNT_PASSWORD_RESET`, `ACCOUNT_UNLOCK`, `FIELD_ASSIGN`; `CLOSE_PERIOD_REOPEN` gains SYS_ADMIN (sole-owner reopen path, ADR-0109); season-close restricted to FARM_OWNER (ADR-0102); maps FR-AUTH-26/27/28 and FR-PROFIT-09. v1.10 is kept alongside v1.11 per the 2026-11-04 "stop deleting old versions" instruction | Yes, current is v1.11 (v1.10 kept, not deleted) |
| `docs/design/영농경영플랫폼_역할권한매트릭스_v1.10.docx` | Current. v1.10 (2026-11-04): adds `NAV_MENU_MANAGE` row, FO+SA marked, matching Permission매핑표 v1.11. Also fixed a pre-existing bug where the in-document Title paragraph still said "v1.8" despite the file being named v1.9. `role_matrix.py` parses this file directly (Table 1) as the sole source for role assignment — rerun it after any edit to this docx to regenerate `out/matrix_v110.json`, then `role_check.py`. v1.9 is kept alongside v1.10 (not deleted) | Yes, current is v1.10 (v1.9 kept, not deleted) |
| Artifact `https://claude.ai/artifact/FhQJsfzvM1rXv8LjRwNHJi` | Wireframe canvas "MVP 화면 와이어프레임 (Core+Extended)", Design-type artifact with per-screen `project/SCR-*.dc.html` files + `canvas.json`. **Partially current as of 2026-10-10**: login/account/role/closing screens (SCR-COMMON-01[-M], SCR-ACCOUNT-01~04[-M], new SCR-ACCOUNT-05 signup, SCR-AUTHROLE-01, SCR-CLOSE-01/02 — 11 files) were patched to match the register; the other ~44 screens (home, master data, field, cycle, plan, work, material/labor/equipment/cost, harvest, sales/settlement/profit, and all Extended screens) still reflect the pre-review design and need the same patch pass. Local HTML wireframe sources were deleted earlier in the project; this artifact is the only copy — always `action: "read"` the current published version before editing, since other writers may have published newer versions | Yes, but incompletely current — check which screens before relying on it |
| `docs/design/영농경영플랫폼_아키텍처_운영설계서_v1.2.docx` | **Approved 2026-11-14 (user chose option A: refresh, then approve); v1.2 closes the three implementation-time decisions via ADR-0157 (Idempotency-Key store, `file_id` mapping, test tooling/CI).** v1.1 refreshed the status, reference versions, login identifier (`user_id`), FR-WORK-10 (now in PRD v1.23), links every NFR to its test-case ID, and reclassifies the open items; the technical design itself is unchanged. v1.0 is kept. PostgreSQL 15.18, JWT 15 min / refresh 14 days with rotation, Argon2id, Compose 4 services (web, api, worker, db), nightly `pg_dump`, RTO 8 h / RPO 24 h, APScheduler jobs, upload volume with relative keys, IndexedDB offline outbox, VAPID web push. Still open for implementation time: antivirus scanning (excluded from MVP), NFR-04~08 measurement, Docker availability on the dev machine | Yes — approved |
| `database/ddl/009_draft_adr0081_0087.sql` (DDL 9) | Converts the *existing* live `access_log`/`auth_refresh_token` tables (not create new ones) to the ADR-0081 shape, plus `app_user.phone_verified_at`, `user_terms_consent_log`. **Applied to the live `farm_db` 2026-11-04** (all affected tables were 0 rows at apply time — no backfill/mapping was needed) | Yes — applied |
| `database/ddl/010_migration_app_user_pk.sql` (DDL 10) | Renames `app_user`'s PK to `app_user_id`, adds the real `user_id` (login identifier, ADR-0090), adds `farm_business.representative_user_id` and drops `farm_business.representative_name` (ADR-0094), converts `field.owner_id` to a `user_id` reference (ADR-0094/B-27). **Applied to the live `farm_db` 2026-11-04** | Yes — applied |
| `database/ddl/011_draft_adr0104_0106_0108_0110.sql` (DDL 11) | `field_assignment` (ADR-0108, work-plan assignee candidates), `cost_log.recognition_basis` CASH/MANAGEMENT (ADR-0110), unified `evidence_photo` table replacing `disaster_log.evidence_photo_url` and `inventory_txn.evidence_photo_url` (ADR-0104/0106), `disaster_log.damaged_area_m2` NOT NULL (ADR-0104). **Applied to the live `farm_db` 2026-11-04**, after DDL 9 and 10 | Yes — applied |
| `database/ddl/012_draft_adr0144_navmenu.sql` (DDL 12) | `nav_menu` table (ADR-0144) + seed data (7 groups, 25 submenus from ADR-0143's hardcoded Sidebar GROUPS). **Applied to the live `farm_db` 2026-11-04** | Yes — applied |
| `database/ddl/013_draft_adr0147_0148_worklog_actual.sql` (DDL 13) | `work_log.actual_qty`/`actual_unit` (ADR-0147), `work_log.sync_conflict_data` JSONB (ADR-0148). **Applied to the live `farm_db` 2026-11-04** | Yes — applied |
| `database/ddl/014_draft_adr0150_photo_channel.sql` (DDL 14) | `upload_channel` column on `work_log_photo`/`observation_photo`/`evidence_photo` (ADR-0150). **Applied to the live `farm_db` 2026-11-04**, after DDL 11 (needs `evidence_photo`) | Yes — applied |
| `database/ddl/015_draft_adr0153_diff_hooks.sql` (DDL 15) | `work_log.input_method`/`raw_input_text`/`extraction_confidence` + new `field_alias` table (ADR-0153/BMD-0020 differentiation-roadmap schema hooks — unused by any screen/API until the features are built post-MVP). Fixed a bug found right before applying (`field_alias.created_by`/`updated_by`/`cancelled_by` wrongly referenced `app_user(user_id)`, which is TEXT after DDL 10 — corrected to `app_user(app_user_id)`). **Applied to the live `farm_db` 2026-11-04**, after DDL 10 | Yes — applied |

**All DDL drafts (9–15) were applied to the live `farm_db` on 2026-11-04** at the user's direct request and with credentials given in-chat. Every affected table was 0 rows at apply time, so every guarded NOT-NULL/backfill check in these scripts passed trivially — this was not yet tested against real pilot data. (The earlier session's leftover throwaway schema `dryrun_ddl9_10` was dropped on 2026-11-14.) `database/ddl/001_create_tables.sql` is still the base-schema source of truth for a *from-scratch* build; a fresh build must also run DDL 4–18 in order to reach current live-DB parity (it does **not** yet fold DDL 9–18 into itself — doing that is still a to-do, kept separate from this live-DB application for now). **Update 2026-11-14: DDL 16–18 were applied too** (consent-model hooks, the ADR-0156 schema gap fill, and the master-code/permission seed). Post-apply checks matched the design: 77 base tables, code_category 12 / code_detail 106 / crop_master 5 / work_code 28 / permission 71 / role_permission 189 / role_data_scope 7, 26 sub-menus. The leftover throwaway schema `dryrun_ddl9_10` (69 tables, no references from `public`) was dropped on 2026-11-14; the DB now has only `public` (plus PostGIS `topology`). **DDL 19** (`019_draft_adr0157_idempotency.sql`, the `idempotency_key` table) is a draft: verified in a throwaway DB, not applied to the live `farm_db`.
| `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.25.md` | Current (full version history v1.9–v1.25 kept on disk — this `.md` family was never subject to the docx-pruning policy above). v1.25 (2026-11-04): §14.2 `nav-menu-items` FR-ID/Permission columns flipped from "(제안)"/`NAV_MENU_MANAGE(제안)` to the now-formal `FR-MENU-01`/`NAV_MENU_MANAGE`, since PRD v1.23 and Permission매핑표 v1.11 made them official; scope line gains DOM-23. Each intermediate version (v1.18–v1.24) added its own register/ADR-driven endpoint changes — see the file's own header changelog for the full chain back to v1.9 | Yes, current version only (of a full kept history) |
| `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.8.md` | Current. v1.8 (2026-10-07): adds a `0.0.7` change section (growth-stage codes, AI-advice data minimization + reviewer≠requester, disaster end_date optional + multi-photo, quality grade-change pending list + no retroactive sale pricing, storage disposal multi-photo + pending list, crop-level weighted unit cost) | Yes, current version only |
| `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.32.docx` | Current. Older `_vN` v1.17–v1.29 were deleted 2026-11-03 per the folder-level "latest only" policy above, but **that policy was then reversed again the same day** at the user's explicit instruction ("기존 성과물은 삭제하지 말고 유지") for this document going forward — v1.31 is kept alongside v1.32, not deleted. v1.32 (2026-11-04): re-syncs all 43 screens' "API 호출" footnote citations to Core API v1.25 (bumped from v1.24 when that spec version absorbed ADR-0144's formalization) and notes SCR-MENU-01's `NAV_MENU_MANAGE` is no longer "제안". v1.31 (2026-11-02): cross-document audit correction — §1 화면목록 요약표·API↔화면 대응표·CRUD 매핑표 had never been updated after ADR-0117 restructured the ACCOUNT screens; fixed SCR-ACCOUNT-01/02/04/06 | Yes, current is v1.32 (v1.31 kept, not deleted) |
| `docs/design/영농경영플랫폼_화면설계명세서_MVP-Extended_v1.14.docx` | Current — older `_vN` (v1.9–v1.13) deleted 2026-11-03 per the folder-level policy above; this file's own §0.1 변경 이력 table is the only surviving record of that history. v1.14 (2026-11-02): cross-document audit correction — each screen's 'API 호출' footnote citing the Extended API spec version was stale (v1.8) in 17 places; bumped to current (v1.9). No new decisions | Yes, current version only |
| `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.26.md` + `영농경영플랫폼_API명세_MVP-Extended_v1.10.md` | **Current as of 2026-11-14 (ADR-0156)**; v1.25/v1.9 kept. Core v1.26 adds field `drainage_type`/`address`/`lot_number`, plots (`/fields/{id}/plots`, `/plots/{id}`), field owner change, OTP provider admin API + `GET /auth/otp-provider-notice`, `profit_rate_pct` + `subsidy_breakdown`, fixes the login field name (`user_id`), and promotes 4 endpoints that lived only in a change log into the endpoint tables. Extended v1.10 adds disaster `symptom_detail_id` | Yes |
| `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.33.docx` + `…Extended_v1.15.docx` | **Current as of 2026-11-14 (ADR-0156)**; v1.32/v1.14 kept. 59 screens (Core 42 + Extended 17): SCR-MASTER-05 (OTP provider admin) is new; SCR-FIELD-01/CYCLE-01/PROFIT-01/ACCOUNT-05/DISASTER-01·M-01 revised; five screen-field/API name mismatches fixed | Yes |
| `docs/design/영농경영플랫폼_Permission매핑표_v1.12.docx` + `영농경영플랫폼_역할권한매트릭스_v1.11.docx` | **Current as of 2026-11-14**; v1.11/v1.10 kept. 71 codes: adds `OTP_PROVIDER_MANAGE` (SYS_ADMIN only, FR-AUTH-27) | Yes |
| `database/ddl/016_…`, `017_draft_adr0156_gap_fill.sql`, `018_seed_adr0156_master_data.sql` | **Applied to the live `farm_db` on 2026-11-14** (farm_db_admin; `public` schema backed up first; target tables were empty). 016: consent-model hooks (ADR-0154). 017: schema gap fill (drainage/address/lot_number, `field_plot`, `otp_provider_config`, `profit_summary` columns, `disaster_log.symptom_detail_id`, nav_menu row). 018: master-code/work-code/permission/data-scope seed (the DDL had no seed data before). A from-scratch build of 001 + 004–018 in a throwaway PostgreSQL 15.18 passed | Yes — applied |
| `docs/design/영농경영플랫폼_테스트전략_v1.0.md` + `docs/traceability/test_cases.csv` (+ generated `영농경영플랫폼_테스트케이스정의서_v1.0.md`) | Test strategy and the case catalog (ADR-0155). **Approved 2026-11-14 (ADR-0157)**; tooling/CI fixed (pytest+httpx, Vitest, Playwright, k6, axe-core, GitHub Actions). Gate 4 still needs its own approval phrase | Yes — approved |
| `docs/design/영농경영플랫폼_설계단계_방향및가이드_v1.1.docx` | Design-stage plan and sequencing (v1.1: adds BMD-0018 Core/Extended phasing rule — ERD/Permission done in one pass, API/screens/traceability phased Core-then-Extended) | Yes, for process |
| `docs/design/영농경영플랫폼_설계단계_방향및가이드_v1.0.docx` | Superseded by v1.1 | No — historical |
| `docs/영농경영플랫폼_바이브코딩_개발로드맵_v2.docx` | Overall 6-gate dev process (기획→분석→설계→구현→테스트→배포), covers every stage — stays at `docs/` root, not moved into `docs/design/` | Yes, for process |
| `docs/analysis/**` | Source domain material (Wiki 최종본, 벼 상세판, 5W1H docs, integrated analysis reports, RDD data-dictionary drafts) | **Background only** — where it conflicts with an ADR/BMD, the ADR/BMD wins |
| `Claude outputs/**` | Earlier draft analyses, superseded by files under `docs/analysis/` | No |
| `database/ddl/001_create_tables.sql` | DB schema (69 tables + PostGIS `spatial_ref_sys`) | Yes — rewritten in design Task 1 (2026-09-27) against all ADRs, verified against a live PostgreSQL 15+PostGIS instance; extended with a Task 3-A addendum (`material_stock_txn`, `labor_rate_standard`, 2026-09-28) a Task 4-A doc-only note (ADR-0053: equipment cost sub-codes via existing `code_detail` hierarchy, no schema change), and an ADR-0054 addendum (`farm_business_invitation.status` += `CANCELLED`; `cost_log.allocation_group_id` + index; both live-verified) and an ADR-0055/0056 addendum (header items 12–18: `observation_photo`, inventory/quality/sales/data-source columns) and ADR-0057 DDL 3 (header item 19: cancel columns on 13 tables), ADR-0060 DDL 4 (`disaster_log.incident_location`, `harvest_log.weighing_slip_photo_url`, `audit_log.actor_role`; `004_addendum_adr0060.sql`, applied 2026-10-05), ADR-0066/0067 DDL 5 (`005_addendum`), ADR-0072 DDL 6 (`006_addendum`, applied 2026-10-05), ADR-0077·0078 DDL 7 (`007_draft_adr0076_0078.sql`, applied 2026-10-05), ADR-0080 DDL 8 (`008_draft_adr0080.sql`, applied 2026-10-05), each verified by a from-scratch build in a throwaway schema matching the live DB column-for-column. |
| `docs/baseline/`, `docs/wiki/` | Empty placeholders | — |

All `.docx` files are binary; read them with a python-docx extraction script (see any earlier session's
scratchpad for the pattern), not the `Read` tool directly.

## Key architectural decisions already locked in (don't re-litigate without a new ADR)

- **Identifier scheme (ADR-0006, ADR-0050)**: `crop_cycle_id` is a single, human-readable, immutable
  composed string — `{재배연도}-{필지코드}-{작물코드}-{품종코드}-{재배방식코드}-{작형순번 4자리}` — used
  consistently everywhere (no separate UUID + display-code split; that hybrid was decided and then reversed).
  Changing a core identity attribute means issuing a *new* crop_cycle_id, never mutating the old one.
- **Storage/sales/settlement are separate event models** (ADR-0003, ADR-0014): `storage_lot`/`inventory_txn`,
  `sales_order`(optional)/`sales_log`, `settlement_log`/`payment_log` — never collapse these into one log.
- **Work tracking is 3-tier** (ADR-0004): standard work code → `work_plan` (planned) → `work_log` (actual),
  1:N plan-to-actual.
- **Per-work-type data structure rule** (ADR-0046): a work type gets its own detail table only if it needs
  KPI aggregation, time-series query, server-side validation, or cross-domain FK — otherwise it's absorbed
  into common `work_log` + `input_usage`/`labor_usage`/`equipment_usage` (ADR-0005) + JSONB `extra_data`.
- **Org/account model** (ADR-0030–0032, 0044): `farm_business` (not a bare `farm` table) with 5 entity
  types incl. `FARM_STARTUP_PREP` for pre-registration users; external IDs (주민등록번호 etc.) are never
  the internal key; users↔farm_business is N:M via membership+role.
- **Permission model** (ADR-0031, 0040, 0041): `Role → Permission → Menu/Screen/API/Data Scope`, naming
  `{도메인코드}_{동작}`; effective permission = intersection (role ∩ account scope ∩ data scope ∩ status),
  never a union — a user with two roles still can't unilaterally approve both sides of a sale+settlement.
- **Tech stack, not yet scaffolded** (ADR-0009/BMD-0009): Vue 3 + TypeScript + Vite (PC Web admin + mobile
  PWA field input), FastAPI, PostgreSQL 15.18 + PostGIS (ADR-0088), Docker Compose.
- **23 Business Domains** (DOM-01…DOM-23) are the FR organizing unit; see PRD §1 for the full list. DOM-23 (메뉴·내비게이션 관리, MENU) was added 2026-11-04 — it doesn't fit the original 22-domain crop-lifecycle framing (it's a platform UI/ops concern, ADR-0144), but the PRD's FR-ID scheme needed a domain code for FR-MENU-01 so it got its own.
- **MVP is phased Core→Extended** (BMD-0018): `MVP-Core` (DOM-01~09, 13, 16~19 — the plan→work→cost→
  harvest→sell→settle→profit backbone) is implemented and validated before `MVP-Extended` (DOM-10~12, 14,
  15, 20, 22 — growth/pest/disaster/quality/storage/market-risk/external-data). `FR-SALE-03` (lot-split
  sales) is the one exception that moved to Extended because it depends on `storage_lot`; Core sales use
  the simplified direct-deduction model in `FR-SALE-06` instead. Work-plan reassignment is `work_plan`-only
  (ADR-0051, not `work_log`), and overdue-plan / market-risk push alerts are folded into DOM-04/DOM-22
  rather than a new notification domain (ADR-0052).
- **No physical delete; three correction patterns** (ADR-0019, ADR-0054): business records are never
  DELETEd. Corrections use (A) status cancel (`sales_log`/`settlement_log`/invitation), (B) edit-before-close
  with `reason` + `audit_log` before/after, or (C) effective-date versioning (`labor_rate_standard`). Closed
  periods reject all of these with `409`. Cancelling an already-CONFIRMED sale/settlement is FARM_OWNER-only
  (`*_CANCEL` codes), separate from who may confirm (sale: FARM_OWNER, SALES_MANAGER; settlement: also
  ACCOUNT_MANAGER). Material/labor/equipment usage edits cascade to their auto-generated `cost_log` rows
  (and material stock deduction) in one transaction; shared-cost allocations are re-allocated as a whole group.
  The same rules extend to Extended records; lot-based sales reserve stock (OUTBOUND) at registration and restore it
  on edit/cancel.
- **Monthly close is farm-level** (ADR-0069, ADR-0070, ADR-0073): `POST /farm-businesses/{id}/close-monthly` locks, for a `YYYY-MM`, work logs, input/labor/equipment usage, cost logs, sales (`sold_at`), settlement confirm/cancel (by the sale's `sold_at`) and payments (`paid_at`) of all crop cycles in that month. Season close stays per crop cycle (`close-season`).
- **Invitations expire 6 days after sending** (ADR-0072): `farm_business_invitation.expires_at`; expiry is checked when the invitation is acted on (lazy), not by a batch job.
- **Row-level CRUD standard** (ADR-0057, row button layout revised by ADR-0061): every screen showing row data has
  생성 on top; row click = detail view; each row shows one primary action plus a "더보기" menu. D is always a cancel
  in the data sense (never a delete); its UI label is the business-specific name (e.g. 판매 취소, 정산 취소, 적용 종료), not "취소" — mapped per table to status cancel, deactivation, offset
  ADJUSTMENT, effective-date end, role revoke, or (13 tables without a status column) `cancelled_at`/`cancelled_by`/
  `cancel_reason` (DDL 3). Close-period reopen requests have no reject/cancel (decided 2026-09-30). Cancelled rows drop out of every aggregate. Unavailable actions stay
  visible but disabled with a reason; roles lacking the permission don't see them. Requesters can't approve their
  own quality-grade change or disposal.
- **API common rules & state model** (ADR-0058, ADR-0059): `/api/v1` prefix; standard error body; state-change audit fields;
  `Idempotency-Key` and `updated_at` optimistic lock on money/approval APIs only; current resource, status and permission
  names are kept, the improvement guide's names are display aliases only.
- **Extended profit/sales rules** (ADR-0055): storage/disaster losses are shown as `loss_factors`, never subtracted
  from net profit again; a crop cycle with any `storage_lot` must sell via lot allocation, otherwise the Core
  direct-deduction model; KPI 상품화율/불량률 come from `harvest_log` (raw-qty denominator).

## Working process

Follow the 6-gate model in the roadmap doc: 기획 → 분석 → 설계 → 구현 → 테스트 → 배포. Each gate needs an
explicit user approval phrase before the next gate starts (e.g. "분석 단계 승인. 설계로 넘어가자."). Within
a gate, propose a plan/outline first and get it confirmed before generating the actual deliverable — this
has been the working pattern throughout the project and the user has explicitly asked for design-stage
deliverables (ERD, API spec, screens, code) to be built only on direct instruction, not proactively.

**Implementation completion rule (ADR-0155, 2026-11-14 user instruction)**: the test strategy and case
definitions come *before* implementation — Gate 4 does not start until `docs/design/영농경영플랫폼_테스트전략_v1.0.md`
and the case catalog are approved. An FR counts as implemented **only** when every case defined for it in
`docs/traceability/test_cases.csv` (SSOT; `docs/design/영농경영플랫폼_테스트케이스정의서_v1.0.md` is its generated
view) passes in the latest JUnit report, with `@trace FR-xxx`, the TC-ID in the test name, and Evidence (commit/PR).
skip/delete/weaken is not allowed without a recorded reason. NFR cases are the release gate. Traceability lives
in `docs/traceability/matrix.csv` (SSOT) + `docs/TRACEABILITY_MATRIX.md`; `scripts/trace_check.py` recomputes
statuses and `scripts/trace_render.py` regenerates the Markdown views.

Deliverables meant for the user to review are produced as `.docx` (via python-docx) in `docs/design/` (design-stage
Task 1–4 outputs: Permission map, API specs, screen design specs, design-stage guide) or `docs/analysis/`
(analysis-stage material), matching the existing file-naming convention (`영농경영플랫폼_<주제>_v<N.N>.docx`).
PRD stays in `docs/prd/`; ADR/BMD logs and the roadmap doc stay at `docs/` root.
Screen design specifically is planned as a Word spec (fields/validation/permissions) *plus* an Artifact
HTML wireframe for actual layout review — the two are meant to stay 1:1 linked by screen ID.

## Commands

Run from the repo root unless noted. Never write to the production `farm_db` `public` schema (tests use throwaway `test_<hex>` schemas; `python -m app.db.sweep` lists/drops orphans, `--drop` only when no pytest is running).

- Backend tests: `python -m pytest tests/backend tests/qa tests/nfr/sec tests/nfr/ops --tb=short` (single process, ~45 min); lint `ruff check backend tests/backend tests/qa scripts/ci_select_tests.py scripts/nfr_gate.py`, types `mypy app` (cwd `backend/`).
- Frontend (cwd `frontend/`): `npm test` (vitest), `npm run typecheck`, `npm run build`; Playwright mock E2E `PW_PORT=<port> PW_WORKERS=2 npx playwright test <folder>` with `PW_JUNIT_FILE`/`PW_OUTPUT_DIR` set (no `--reporter` CLI arg); real-backend `*.real.ts` specs run one file at a time through a driver (login IP limit).
- Traceability: `python scripts/trace_check.py [--write]`, `python scripts/trace_render.py [--check]`; NFR gate `python scripts/nfr_gate.py`.
- Performance (local only): `python tests/nfr/perf/run_k6.py` (k6 at `D:/WKS/tools/k6/...`, outside the repo).
