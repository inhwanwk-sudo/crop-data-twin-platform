# 추적성 매트릭스 — 00. 근거 자료 조사 (1단계, 읽기 전용)

작성일: 2026-11-07
범위: 요청받은 근거 자료 전체의 존재 여부 확인, 현재 ID 체계·DDL 테이블·FR 현황·Core/Extended 판정 근거 정리.
이 문서는 조사 결과만 담는다 — 매트릭스 작성(2단계)은 아래 "질문" 절에 대한 답을 받은 뒤 진행한다.

---

## 1. 근거 자료 존재 여부

### 1.1 요청받은 경로 중 실제로 없는 것

요청에 적힌 아래 경로는 **이 저장소에 존재하지 않는다**(직접 확인):

| 요청된 경로 | 확인 결과 |
|---|---|
| `draft/` (디렉터리 전체) | 없음 — 저장소 루트에 `draft/` 자체가 없다 |
| `draft/02.요구사항/` | 없음 |
| `requirements/README.md`, `requirements/mvp-scope-and-readiness.md`, `requirements/functional/DOM-*.md` | 없음 — `requirements/`라는 디렉터리가 저장소 전체에 없다 |
| `docs/01-analysis.md` | 없음 |
| `docs/02-design.md` | 없음 |
| `docs/domains/DOMAIN_LIST.md` | 없음 — `docs/domains/`라는 디렉터리 자체가 없다 |
| `docs/design/erd.md` | 없음 |
| `draft/03.화면목록`, `draft/04.화면설계서`, `draft/05.기능정의서` | 없음 |
| 구현된 코드·테스트 디렉터리 | 없음 — `backend/`, `frontend/`, `app/`, `src/`, 테스트 파일(`*.test.*`, `test_*.py` 등) 전부 저장소에 없음. `CLAUDE.md` 자체도 "현재 이 저장소에 애플리케이션 소스 코드가 전혀 없다"고 명시 |

**중요**: `docs/영농경영플랫폼_바이브코딩_개발로드맵_v2.docx` §4.3(프로젝트 파일 체계)은 위 경로들과 거의 같은 구조(`docs/00-project-charter.md`, `01-analysis.md`, `domains/DOMAIN_LIST.md`, `design/erd.md`, `02-design.md`, `03-implementation-plan.md`, `04-test-plan.md`, `05-deployment.md` 등)를 **계획안**으로 제시하고 있다. 즉 요청에 적힌 경로들은 이 로드맵 문서가 애초에 "이렇게 만들 것"이라고 제안했던 파일 체계이며, **실제로는 이 계획대로 만들어지지 않았다** — 실제 프로젝트는 아래 1.2절의 구조로 유기적으로 자리잡았다. 이 자체가 하나의 발견(로드맵 계획 vs 실제 운영의 괴리)이라 질문 3에서 다룬다.

### 1.2 실제로 존재하는 것 (대체 경로)

| 성격 | 요청에 없던 실제 경로 | 내용 |
|---|---|---|
| 요구사항(FR/NFR) | `docs/prd/영농경영플랫폼_요구사항정의서_v1.23.docx` (v1.21, v1.22도 보관) | PRD 전체가 **이 Word 문서 하나**에 있다. 도메인별 FR 표가 문서 안의 섹션으로 들어있고, 별도 Markdown `DOM-*.md` 파일로 쪼개져 있지 않다 |
| 결정 기록 | `docs/DECISIONS.md` (ADR), `docs/BUSINESS_MODEL_DECISIONS.md` (BMD) | 요청 경로와 일치 |
| 로드맵 | `docs/영농경영플랫폼_바이브코딩_개발로드맵_v2.docx` | 요청 경로와 일치. §4.3, §6.1, §6.2 모두 실존(§1.1 참고) |
| 설계 산출물 | `docs/design/` 아래 Permission매핑표·역할권한매트릭스·API명세(Core/Extended, `.md`)·화면설계명세서(Core/Extended, `.docx`)·화면점검_등록부·아키텍처_운영설계서·설계단계_방향및가이드. 서브폴더 `tools/`(점검 스크립트), `ui/`(컴포넌트 카탈로그·CSS 토큰), `wireframes/`(렌더 도구) | `erd.md`나 `02-design.md`라는 단일 파일은 없고, 주제별 문서 여러 개로 나뉘어 있다 |
| 화면/기능 | Artifact(claude.ai 호스팅 Design 캔버스, URL은 `CLAUDE.md`에 기록) 안의 `project/SCR-*.dc.html` 61개 + 화면설계명세서(위) | "화면목록"이라는 별도 파일은 없고, 화면설계명세서 §0.12 각 화면 섹션 + Artifact 와이어프레임이 사실상 화면목록 역할을 한다 |
| DB | `database/ddl/001_create_tables.sql` + `004~015` 애드덤/드래프트 15개 파일 | 요청 경로와 일치. **DDL 9~15는 2026-11-04에 live DB(`farm_db`)에 전부 적용 완료**(이 저장소에서는 드문 사례로, 이미 실제 DB에 반영돼 있다) |
| 구현 코드 | 없음 | — |

### 1.3 요청에 없었지만 저장소에 있는 것 (참고용, 추적성과 직접 관련 없음)

- `docs/baseline/traceability-matrix.csv` — git 기록에만 남아있고 작업 디렉터리에는 없음(삭제된 상태로 커밋 대기). 내용을 확인한 결과(2026-11-02, 별도 세션에서 조사) **REQ-001, REQ-BL-008 같은 완전히 다른 ID 체계**를 쓰는, 지금은 사라진 초기 구현 시도(실제 FastAPI 백엔드+AI 기능이 있었다가 전부 삭제된 흔적)의 산물이다. 지금의 FR 체계·23개 도메인과 무관하다 — 이번 매트릭스의 근거로 쓰지 않는다.
- `ex/` 디렉터리 — 와이어프레임을 PDF/HTML로 추출했던 과거 작업의 스크래치 산출물(`p00~p60_*.html`, `wf.html`, `wf_pdf.txt` 등). 추적성 작업과 무관.
- `Claude outputs/` — `CLAUDE.md`가 "분석 단계 이전 초안, `docs/analysis/`로 대체됨"이라 명시한 폴더. 참고용일 뿐 근거로 쓰지 않는다.
- `docs/analysis/` — 분석 단계 원자료(Wiki 최종본, 벼 상세판, 5W1H류 문서, 통합분석보고서, RDD 데이터딕셔너리 초안 등). `CLAUDE.md`가 "배경 참고용 — ADR/BMD와 충돌하면 ADR/BMD가 이긴다"고 명시. 로드맵 문서(§5.1)가 언급하는 "통합분석보고서 v1.1의 18개 Domain"이 바로 여기 있다.

---

## 2. FR 현황 (근거: PRD v1.23, 2026-11-04 기준 — 가장 최신)

- **FR 총수: 164건** (MVP-Core 128 / MVP-Extended 29 / POST-MVP 7)
- NFR: 25건 (전사공통 21 + 도메인특이 4)
- `[결정필요]` 태그가 붙은 FR: **0건** (전부 과거에 ADR/BMD로 해소됨, PRD §6.1)
- Core/Extended/POST-MVP는 **도메인 단위가 아니라 FR 단위**로 태그된다(BMD-0018). 한 도메인 안에 Core FR과 POST-MVP FR이 같이 있는 경우가 있다(아래 도메인별 표의 DOM-06·08·12·20·21·22).

### 23개 도메인 전체 목록 (PRD v1.23 §1, FR수는 §5 커버리지 표 기준)

| DOM | 도메인명 | FR수 | MVP | POST-MVP | Wave(도메인 전체가 속한 Wave, §1 "구분" 컬럼 기준) |
|---|---|---|---|---|---|
| DOM-01 | 기준정보 관리 | 10 | 10 | 0 | MVP-Core |
| DOM-02 | 농장·필지 관리 | 5 | 5 | 0 | MVP-Core |
| DOM-03 | 작형 관리 | 8 | 8 | 0 | MVP-Core |
| DOM-04 | 작업계획 관리 | 6 | 6 | 0 | MVP-Core |
| DOM-05 | 모바일 작업일지 | 10 | 10 | 0 | MVP-Core |
| DOM-06 | 자재 투입 관리 | 8 | 7 | 1 | MVP-Core (FR 1건은 POST-MVP) |
| DOM-07 | 인력 관리 | 7 | 7 | 0 | MVP-Core |
| DOM-08 | 장비 관리 | 7 | 6 | 1 | MVP-Core (FR 1건은 POST-MVP) |
| DOM-09 | 비용 관리 | 9 | 9 | 0 | MVP-Core |
| DOM-10 | 생육조사 관리 | 4 | 4 | 0 | MVP-Extended |
| DOM-11 | 병해충 관리 | 4 | 4 | 0 | MVP-Extended |
| DOM-12 | 재해·기상 리스크 관리 | 5 | 4 | 1 | MVP-Extended (FR 1건은 POST-MVP) |
| DOM-13 | 수확 관리 | 5 | 5 | 0 | MVP-Core |
| DOM-14 | 품질 관리 | 6 | 6 | 0 | MVP-Extended |
| DOM-15 | 저장·재고 관리 | 4 | 4 | 0 | MVP-Extended |
| DOM-16 | 판매 관리 | 8 | 8 | 0 | MVP-Core (예외: FR-SALE-03은 storage_lot 의존으로 Extended, BMD-0018) |
| DOM-17 | 정산 관리 | 6 | 6 | 0 | MVP-Core |
| DOM-18 | 손익분석·대시보드 | 9 | 9 | 0 | MVP-Core |
| DOM-19 | 인증·권한·감사 관리 | 29 | 29 | 0 | MVP-Core |
| DOM-20 | 외부데이터·라이선스 관리 | 3 | 2 | 1 | MVP-Extended (FR 1건은 POST-MVP) |
| DOM-21 | 농가데이터 거버넌스·동의관리 | 6 | 4 | 2 | **문서 간 불일치 — 질문 1 참고** |
| DOM-22 | 시장위험·판매의사결정 지원 | 4 | 3 | 1 | MVP-Extended (FR 1건은 POST-MVP) |
| DOM-23 | 메뉴·내비게이션 관리 | 1 | 1 | 0 | MVP-Core (2026-11-04 신설, ADR-0144) |

합계 10+5+8+6+10+8+7+7+9+4+4+5+5+6+4+8+6+9+29+3+6+4+1 = **164** (PRD 합계와 일치, 자체 검증 완료)

---

## 3. Core/Extended 판정 근거

- **1차 근거**: BMD-0018(2026-09-27) — "MVP Core"(원래 14개 도메인: DOM-01~09, 13, 16~19)와 "MVP Extended"(7개 도메인: DOM-10~12, 14, 15, 20, 22)를 **FR 단위**로 나눈다고 명시. 유일한 예외로 FR-SALE-03(저장 로트 배분 판매)이 도메인상 DOM-16(Core)에 속하지만 storage_lot 모델(DOM-15, Extended) 의존 때문에 Extended Wave로 함께 이동.
- **2차 근거**: BMD-0019(2026-10-05) — FR-CONSENT-01~04(DOM-21)를 POST-MVP에서 MVP로 승격.
- **3차 근거**: ADR-0144(2026-11-02 Accepted) + PRD v1.23(2026-11-04) — DOM-23(메뉴·내비게이션 관리) 신설, FR-MENU-01을 MVP-Core로 분류.
- DOM-23은 BMD-0018이 쓰여질 때(2026-09-27)는 존재하지 않았던 도메인이라, BMD-0018의 원래 "14개 Core 도메인" 목록에는 없다. PRD §1의 "구분" 컬럼에 "MVP-Core"로 직접 적혀 있어 이를 근거로 썼다.

---

## 4. 존재하는 ID 체계

| 층 | 체계 | 예시 | 비고 |
|---|---|---|---|
| ADR | `ADR-{4자리}` | ADR-0153 | `docs/DECISIONS.md`. 2026-11-07 기준 153건 Accepted/Superseded(템플릿 제외) |
| BMD | `BMD-{4자리}` | BMD-0020 | `docs/BUSINESS_MODEL_DECISIONS.md`. 20건(템플릿 제외) |
| 도메인 | `DOM-{2자리}` + 영문 짧은코드 | DOM-19 (AUTH, 단 3분할: ACCOUNT/AUTH/CLOSE_PERIOD) | PRD·Permission매핑표 양쪽에 있음. **도메인 번호와 영문코드가 1:1이 아닌 경우가 있다**(DOM-19가 대표적 — Permission 코드 네이밍에서는 3개로 쪼개진다) |
| FR/NFR | `FR-{도메인영문코드}-{2자리}`, `NFR-{2자리}` 또는 `NFR-{도메인영문코드}-{2자리}` | FR-WORK-03, NFR-05, NFR-WORK-01 | PRD. 영문코드는 도메인명과 다를 수 있음(예: DOM-05 모바일작업일지 → FR-WORK-xx) |
| Permission 코드 | `{도메인코드}_{동작}` | NAV_MENU_MANAGE, WORK_LOG_CREATE | Permission매핑표 v1.11. 70개 |
| 화면(Screen) | `SCR-{도메인영문코드}-{2자리}` (모바일은 `-M` 또는 `-M-{2자리}` 접미) | SCR-WORK-01, SCR-WORK-M-02 | 화면설계명세서 + Artifact. **요청에 적힌 `SCR-{DOM}-{nnn}`(도메인 "번호" 기반 3자리) 패턴과 다르다 — 질문 2 참고** |
| API | 없음(코드 체계 아님) — `METHOD /path` 그 자체가 식별자 | `POST /work-logs`, `GET /nav-menu-items` | API명세 Core/Extended. **"API-{DOM}-{nnn}" 같은 짧은 코드가 지금까지 한 번도 쓰인 적이 없다 — 질문 2 참고** |
| BE 서비스/기능 | 없음 | — | 코드가 없으므로 당연히 없음 |
| 테스트 | 없음 | — | 테스트 코드가 없으므로 당연히 없음 |
| DDL 테이블 | 그대로 소문자_스네이크케이스 | `work_log`, `nav_menu` | `database/ddl/`. live DB(`farm_db`)에 **74개 업무 테이블**(+PostGIS 시스템 객체 3개, 총 public 스키마 77개 relation) 존재 확인(2026-11-07, `psql`로 직접 조회) |

### 로드맵 문서(§6.1)가 제안한 과거 ID 체계와의 충돌

로드맵 §6.1은 `REQ-{도메인코드}-{순번}` 형식의 요구사항ID를 쓰도록 제안했고 §6.2 예시도 전부 `REQ-CYCLE-01`류다. **이 ID는 현재 PRD의 어디에도 없다** — 현재 PRD는 `FR-{도메인코드}-{순번}` 체계를 쓴다(`REQ-`가 아니라 `FR-`). §1.1에서 말한 "로드맵의 계획이 실제로 채택되지 않았다"는 사례 중 하나다.

---

## 5. DDL 테이블 전체 목록 (live `farm_db`, 2026-11-07 조회, 74개 업무 테이블)

```
access_log                   evidence_photo                observation_photo
ai_feedback                  farm_business                 payment_log
ai_response_log              farm_business_invitation       permission
app_user                     farm_business_verification     pest_disease_log
audit_log                    farm_data_policy               pesticide_detail
auth_refresh_token           fertilizer_detail              profit_summary
close_period                 field                          push_subscription
code_category                field_alias                    quality_test
code_detail                  field_assignment                quality_test_history
consent_log                  field_lease_contract            role_data_scope
cost_log                     growth_observation              role_permission
crop_cycle                   growth_stage                    sales_log
crop_cycle_history           growth_stage_photo              sales_lot_allocation
crop_master                  harvest_log                     sales_order
crop_variety                 input_usage                     sensor_data
dashboard_metric             inventory_txn                   sensor_device
data_source_registry         labor_rate_standard             settlement_log
disaster_log                 labor_usage                     storage_lot
drying_log                   market_risk_log                 user_farm_business
equipment_usage              material_detail                 user_farm_role
                              material_safety_stock           user_terms_consent_log
                              material_stock_txn              water_log
                              nav_menu                        weather_data
                                                               work_code
                                                               work_log
                                                               work_log_history
                                                               work_log_photo
                                                               work_plan
                                                               work_plan_history
```
(PostGIS 시스템 객체 `spatial_ref_sys`, `geometry_columns`, `geography_columns` 3개는 업무 테이블이 아니라 목록에서 제외)

주의: `growth_stage_photo`는 대응하는 FR이 없는 레거시 테이블로 API명세 Extended 각주에 명시돼 있다(ADR-0150 적용 범위에서도 제외됨) — 매트릭스 작성 시 "orphan 테이블"로 분류될 가능성이 높다.

---

## 6. 질문 (한 번에 모음 — "진행"이라고만 답하면 추천안대로 확정하고 계속함)

### 질문 1. DOM-21의 Core/Extended 경계가 PRD 안에서도 서로 다르다

PRD v1.23 §1(도메인 목록)의 "구분" 컬럼은 DOM-21을 **"신규 · POST-MVP"**(도메인 전체가 POST-MVP)로 적어 놓았다. 그런데 같은 PRD §5(커버리지 표)는 DOM-21의 FR 6건 중 **4건이 MVP**라고 적어 놓았다(BMD-0019가 FR-CONSENT-01~04를 MVP로 승격시킨 결정과 일치). 두 표가 서로 다르다 — [CONFLICT].

**추천안**: §5 커버리지 표(BMD-0019와 직접 일치) 쪽을 신뢰하고, DOM-21의 MVP FR 4건(FR-CONSENT-01~04로 추정)은 **MVP-Core**로 분류한다(BMD-0019의 동기 — "데이터가 쌓이기 시작하는 시점부터 동의 기록이 있어야 한다" — 가 Core 단계부터 필요하다는 의미이기 때문). 나머지 2건은 POST-MVP로 부록에 둔다. §1의 "구분" 컬럼 텍스트 자체는 수정하지 않는다(이 작업은 기존 문서 수정 금지).

### 질문 2. 화면·API의 [PROPOSED] ID 규칙이 이미 있는 체계와 겹친다

요청이 제시한 규칙은:
- 화면: `SCR-{DOM}-{nnn}` (도메인 **번호** 기반, 3자리)
- API: `API-{DOM}-{nnn} + "METHOD /path"`

그런데 이미 이 프로젝트 전체(ADR 153건, API명세, 화면설계명세서, Artifact 61개 화면)가 쓰는 실제 체계는:
- 화면: `SCR-{도메인 영문코드}-{nn}` (번호 아니라 **영문코드**, 2자리) — 예: `SCR-WORK-01`, `SCR-ACCOUNT-06`
- API: 짧은 코드 없이 `METHOD /path` 그 자체(예: `POST /work-logs/{id}/resolve-conflict`) — `API-{DOM}-{nnn}` 식 코드는 지금까지 한 번도 쓰인 적이 없다

요청 규칙의 "기존 ID가 있으면 그대로 쓴다"는 원칙을 따르면, 화면은 당연히 기존 `SCR-{영문코드}-{nn}`을 그대로 써야 한다(새 번호 체계를 만들면 안 됨). API는 조금 더 애매하다 — "API-ID"라는 개념 자체가 없었을 뿐, 엔드포인트 식별자(`METHOD /path`)는 이미 있다.

**추천안**:
- 화면 컬럼은 기존 `SCR-{영문코드}-{nn}`을 그대로 쓴다. 신규 화면이 필요한 경우(지금은 없음)에만 같은 패턴으로 `[PROPOSED]` 번호를 매긴다.
- API 컬럼은 **`API-{DOM}-{nnn}` 코드를 새로 만들지 않고, 기존 `METHOD /path` 표기를 그대로 ID로 쓴다** — 204개 기존 엔드포인트에 전부 새 코드를 붙이는 건 근거 없는 ID를 204개 만드는 셈이라, 요청의 "근거 없는 ID를 만들지 않는다" 원칙에 더 가깝다고 본다.
- BE 서비스(`SVC-{DOM}-{nnn}`)·테스트(`TC-{FR-ID}-{nn}`)는 코드/테스트가 전혀 없으므로 요청안 그대로 신규 제안하되, `{DOM}` 자리에는 **도메인 번호가 아니라 화면과 통일된 영문코드**를 쓴다(예: `SVC-WORK-001`, `TC-FR-WORK-03-01`) — 프로젝트 전체의 네이밍 관행과 맞추기 위해서다.

### 질문 3. 로드맵 문서(§4.3, §6.1, §6.2)를 매트릭스의 "컬럼 정의 근거"로 얼마나 신뢰할지

로드맵 문서는 18개 도메인·`REQ-` ID 체계를 전제로 쓰여 있고(§5.1, §6.2), 이는 지금의 23개 도메인·`FR-` 체계보다 훨씬 이전 버전이다(로드맵 §6.2 예시의 "구현완료/테스트완료" 상태도 실제로는 전부 거짓 — 현재 코드가 전혀 없다). `CLAUDE.md` 문서지도는 이 로드맵을 "프로세스용으로만 유효"(6단계 게이트 모델)라고 적어뒀지, 매트릭스 컬럼이나 ID 체계의 근거로 쓰라고 하지는 않았다.

**추천안**: 로드맵 §6.1의 **컬럼 구성 아이디어**(도메인/요구사항/BE·FE/DB/상태/담당이라는 틀)만 참고하고, 실제 컬럼명·ID 체계는 요청 메시지 자체가 이미 더 구체적으로 다시 정의해 줬으므로(위 "목표" 절의 컬럼표) 그걸 따른다. 로드맵의 18개 도메인·`REQ-` ID·예시 상태값은 전부 참고하지 않는다(이번 매트릭스에 영향 없음). `Decision_Ref` 컬럼에 로드맵 문서를 직접 인용하지 않고, 이 판단 자체를 `docs/traceability/00-inventory.md`(이 문서)에 기록으로만 남긴다.

### 질문 4. 자동 점검 스크립트(3단계)의 언어

로드맵 §4.1(확정 기술스택, 이번 조사에서는 상세히 읽지 않았으나 `CLAUDE.md`에 이미 요약돼 있음: FastAPI 백엔드, Vue3+TS+Vite 프런트엔드, PostgreSQL 15+PostGIS)과 이 저장소에서 지금까지 실제로 쓰인 점검 스크립트 전부(`docs/design/tools/*.py` — `design_check.py`, `role_check.py`, `role_matrix.py`)가 **Python**이다. Node.js도 와이어프레임 렌더링 검증(`docs/design/wireframes/tools/render.js`)에 쓰이고 있다.

**추천안**: `scripts/trace_check.py` — Python으로 간다. 이유: (1) 백엔드 자체가 FastAPI(Python)로 확정돼 있어 나중에 테스트 리포트(pytest JUnit XML)를 읽는 코드와 자연스럽게 묶인다, (2) 이 저장소의 기존 점검 도구 전부가 이미 Python이라 같은 패턴(`docs/design/tools/`)을 재사용할 수 있다.

### 질문 5. 행 단위를 "FR 1건 = 1행"으로 했을 때 DOM-19(FR 29건)가 매트릭스 전체의 18%를 차지한다 — 괜찮은가?

DOM-19(인증·권한·감사)는 FR이 29건으로 23개 도메인 중 가장 많고, 매트릭스에서 압도적으로 큰 블록이 된다. Permission매핑표는 이 도메인을 이미 ACCOUNT/AUTH/CLOSE_PERIOD 3개 권한 하위그룹으로 쪼개서 관리하고 있다.

**추천안**: 매트릭스 "Domain" 컬럼은 그대로 `DOM-19`로 두되(FR_ID 자체가 이미 FR-AUTH-xx/FR-ACCOUNT-xx 등으로 세분화돼 있을 가능성이 있어 보여서, 실제로 FR-ID들을 확인한 뒤 2단계에서 자연히 하위 그룹별로 보일 것이다), Markdown 요약표(2단계 산출물)에서 DOM-19만 별도로 ACCOUNT/AUTH/CLOSE_PERIOD 3줄로 나눠 보여주는 서브섹션을 추가한다.

---

**"진행"이라고만 답하면 질문 1~5 모두 위 추천안대로 확정하고 2단계(매트릭스 작성)로 넘어간다.**
