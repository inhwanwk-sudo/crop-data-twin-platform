# 영농경영플랫폼 UI 컴포넌트 카탈로그 v1.0

- **상태**: 승인됨(사용자 승인 2026-10-10). 구조적 근거 ADR-0111은 Proposed(승인 대기) — 승인 전까지 확정 기술 기준이 아니다(CLAUDE.md 운영 원칙).
- **개별 컴포넌트 사용·금지 규칙의 근거는 전부 Accepted ADR과 현행 화면설계서(Core v1.17·Extended v1.9) 절만 인용한다.** ADR-0111은 3층 구조·상태 11종·기본값+예외 원칙의 틀만 제공한다.
- [추정] 표시 항목은 현재 명세에 직접 쓰이는 화면이 없어 카탈로그 완비성을 위해 채운 것이다(CMP-INP-009 YesNo, CMP-SEL-007 MultiChip — 2026-10-10 사용자 확인 결과 완비성을 위해 유지, 실제 화면에 쓰이기 전까지는 참고용).
- 원본 결정: `docs/DECISIONS.md` ADR-0111. 검토 배경: `docs/baseline/설계단계_영농경영플랫폼_UIUX_API_화면설계_와이어프레임_검토결과.docx`.

## 0.0 5-Layer UI 아키텍처(ADR-0133, 파일 구조는 ADR-0134)

화면마다 새 CSS를 만들지 않기 위해, 모든 스타일은 다음 5계층 중 하나에만 속한다. 위 레이어가 아래 레이어를 참조하고, 그 반대는 없다.

| Layer | 정의 | 파일 |
|---|---|---|
| Design Token | 색상·Spacing·Radius·Typography·Z-index 원자값 | `styles/tokens.css` |
| Base Component | 업무 의미 없는 범용 UI 조각 | `styles/{reset,typography,utilities}.css`, `styles/components/{button,input,select}.css` |
| Domain Component | 업무 데이터 의미를 담는 단일 위젯 | `styles/components/{table,card,badge}.css`(DataTable·Card·StatusBadge) |
| UI Pattern | Base+Domain을 화면 단위로 조합한 레이아웃 | `styles/{layout,responsive}.css`, `styles/components/form.css`, `styles/patterns/{master-detail,dashboard,analytics,workflow,approval,mobile-entry}.css` |
| Page | 60개 `SCR-*.dc.html` — Pattern(템플릿)을 고르고 콘텐츠만 채운다, 자체 `<style>` 없음 | Artifact `project/SCR-*.dc.html` |

`styles/components/{modal,drawer,navigation,toolbar}.css`, `styles/patterns/calendar.css`는 사용자가 요청한 권장 구조에 맞춰 경로만 예약해 둔 빈 파일이다 — 해당 UI를 다루는 ADR이 아직 없다(ADR-0134).

ADR-0111의 "3층 구조(Pattern→Component→Field Binding)"는 **Page 레이어 안에서** 화면 필드 하나가 어느 Component에 묶이는지를 다루는 더 좁은 축이다 — 이 5-Layer를 대체하지 않는다. 전체 60개 화면의 Pattern 분류·전파 현황표는 `docs/DECISIONS.md` ADR-0133을, CSS 파일 재구성·중복 제거 상세는 ADR-0134를 참조한다.

## 0. 공통 결정 규칙

### 0.1 선택형 컴포넌트 선택 기준표

| 후보 수·환경 | 컴포넌트 | 근거 |
|---|---|---|
| 2개, 상태/관찰값 표시, 모바일 입력 | **Segmented** | 검토결과 §7(도복여부), SCR-GROW-M-01 필드정의(ADR-0078) |
| 2~5개, PC, 값 자체가 업무 의미를 갖는 고정값 | **Radio** | SCR-FIELD-01 '소유형태'(OWNED/LEASED), SCR-ACCOUNT-01 '경영체 유형' |
| 2~7개, 변경 드문 고정 목록(코드마스터 소분류) | **Select** | SCR-MATERIAL-01 '거래구분', SCR-COST-01 '기준'(현금/경영원가) |
| 8개 이상이거나 계속 늘어나는 목록 | **SearchableSelect** | SCR-PEST-01 '병해충'(코드 수 많음), SCR-PLAN-02 '담당자'(ADR-0096·0108) |
| 상위값에 따라 하위 목록이 달라짐(대분류→상세) | **Cascade** | SCR-MASTER-01 코드 대분류→상세(`parent_detail_id`), SCR-MATERIAL-01 대분류(ADR-0077)→상세 |
| 자유 입력 허용 + 기존 값 제안(강제 아님) | **Autocomplete** | SCR-MATERIAL-01 '품목명'(자유텍스트+기존 표기 제안, ADR-0077) |
| 모바일, 핵심 선택 1개(화면 전환 없이 시트로) | **BottomSheet 변형**(Select/SearchableSelect 공통) | SCR-WORK-M-01 '작형' 선택 |
| 여러 개를 동시에 고름 | **MultiChip** | [추정] 현재 명세에 다중선택 필드 직접 사례 없음. 향후 화면 확장 대비 정의 |

> 모바일 현장화면은 2~5개 후보일 때 **PC용 Radio/Select보다 Segmented를 우선**한다(터치 영역이 커서 한 번에 고르기 쉽다) — DISASTER-M-01 "재해유형"(5종), GROW-M-01 "생육단계"(4종)가 이 기준으로 Segmented로 바뀌었다(ADR-0131).

### 0.2 날짜·숫자 Variant 선택 규칙

- **날짜**: 기본값=오늘·미래 불가(조사일·발생일류, SCR-GROW-M-01) → `DatePicker(variant=PastOnly)`. 미래 허용(계획일) → `DatePicker(variant=FutureAllowed)`. 시작~종료 두 값(계약기간, 조회기간) → `DateRangePicker`. `YYYY-MM` 하나(마감 연월, SCR-CLOSE-01) → `MonthPicker`.
- **숫자**: 화폐단위(₩) → `CurrencyInput`. 물리단위(kg/㎡/cm) 동반 → `UnitNumberInput`. 0~100 범위 → `PercentInput`. 면적(㎡) → `AreaInput`. 정수이고 1 단위 증감이 자연스러운 적은 범위(분얼수) → `IntegerStepper`. 그 외 일반 숫자 → `NumberInput`.

### 0.3 비활성 사유 표시 규칙

모든 컴포넌트의 `DISABLED`·`LOCKED` 상태는 PC 툴팁만으로 사유를 전달하지 않는다. **모바일에서도 보이는 인라인 문구**(필드 아래 또는 버튼 옆 고정 텍스트)를 항상 병행한다 — 터치 환경엔 호버가 없기 때문이다. 문구는 기존 화면설계서의 `rowTips`/`hint` 문구를 그대로 쓴다(새 문구를 만들지 않음).

### 0.4 ADR 인용 범위

아래 표의 '근거'는 Accepted ADR 또는 화면설계서 절만 인용한다. ADR-0111(이 카탈로그의 구조적 근거, Proposed)은 개별 행에는 인용하지 않는다.

### 0.5 Form Component System 공통 상태 규칙(ADR-0125)

Input 계열(§1·§2·§3·§4) 공통 상태 8종: DEFAULT·FOCUSED·FILLED·ERROR·DISABLED·READONLY·**LOCKED**·LOADING. 개별 컴포넌트는 이 중 일부만 적용(각 행의 '상태 적용' 열 참고).

- **DISABLED**(권한 없음)과 **LOCKED**(마감된 기간 등 업무 상태로 일시 불가, ADR-0057·0069·0073)는 색을 다르게 쓴다 — DISABLED는 주황(권한 요청이 다음 행동), LOCKED는 중립 회색+🔒(재오픈 요청이 다음 행동). 둘 다 사유 캡션을 항상 보이게 병행한다(0.3).
- **READONLY**(서버 계산값, CMP-INP-012)는 사유 캡션이 없다 — 원래부터 입력 대상이 아니기 때문이다.
- 여러 상태가 겹치면 **ERROR > LOCKED > DISABLED > READONLY > DEFAULT** 순으로 보인다.
- **조회/수정 모드**: 상세 화면에서 식별자를 구성하는 값처럼 레코드 수명 동안 다시 못 바꾸는 필드는 Input Box 대신 `CMP-DIS-004 ViewField`(§7)로 보인다 — READONLY(서버 계산)와 달리 "한 번은 사용자가 입력했지만 그 이후 못 바꾸는 값"일 때 쓴다(ADR-0006·0050).

### 0.6 Table / Master-Detail 공통 규칙(ADR-0126)

- **DataTable 기본 모양**: 세로 Grid Border 없음, 행 사이 Horizontal line만. Header는 중립 배경으로 Body와 대비. 행 높이 최소 44px, 본문 13~14px. Hover는 실제 CSS `:hover`(행 전체가 클릭 블록이라 ADR-0125의 "정적 div라 가상 클래스가 안 걸린다"는 한계를 안 받는다).
- **Selected Row**: Soft Green 배경(`--color-primary-subtle`) + 좌측 Accent bar(`--color-primary`, 3px). 배경만으로 표시하지 않는다(색각 이상 고려).
- **행 Action**: ADR-0061 그대로 — 행마다 버튼 반복 금지, 주 Action 1개 + `CMP-CTN-010 MoreActionMenu`. 주 Action이 전혀 없는 화면(모든 Action이 저빈도)은 MoreActionMenu 하나만 둔다(SCR-STORE-01 선례).
- **Master-Detail 상세패널의 조회/수정 모드**: `CMP-CTN-001`의 상세 패널 본문은 ADR-0125의 `fieldMode`를 그대로 쓴다 — 기본은 `view`(Label/Value, Input Box 아님), "수정" Action을 누르면 `edit`(Label/Input)으로 바뀐다는 전제다. 모든 Master-Detail 화면이 기계적으로 `view` 기본이어야 하는 건 아니다 — 그 상세 패널이 "기존 값을 보는 것"이 아니라 "매번 새로 등록하는 것"(예: 재고 트랜잭션)이면 처음부터 `edit`가 맞다.
- **모바일은 DataTable을 쓰지 않는다** — `CMP-CTN-009 MobileCardList`로 대체한다(§0.1처럼 선택 기준이 아니라 플랫폼 기준: PC=DataTable, 모바일=MobileCardList, 함께 쓰지 않는다).
- **반응형 Breakpoint(ADR-0132)**: `CMP-CTN-001`의 PC 2열 비율은 고정이 아니다 — Desktop(1024~1439px, Wide 1440px+ 포함) 62:38, Tablet(768~1023px)은 Detail 비율을 축소(68:32)해 목록 쪽에 폭을 더 준다. Mobile(0~767px)은 여전히 2-pane 동시 노출을 쓰지 않고 별도 화면으로 전환한다(ADR-0126 유지). 세 Breakpoint 모두 `docs/design/ui/styles/{layout,responsive,master-detail}.css`가 정의한다 — Artifact 와이어프레임 Artboard는 고정 크기를 유지하므로 이 표는 구현 단계 선행 참조용이다.
- **Tablet 터치타깃(ADR-0136)**: Touch Target 44px 플로어(`--touch-target-mobile`)는 Mobile(0~767px)만이 아니라 **Tablet(768~1023px)까지** 적용한다(`components/{input,select,table,button,form}.css`). Tablet이 항상 터치 기기는 아니지만, 터치 Tablet에 작은 버튼을 두는 실패가 비터치 Tablet에 큰 버튼을 두는 것보다 비용이 훨씬 커서(비대칭) 포함 쪽으로 정했다. 레이아웃 전용 규칙(패딩 축소 등 좁은 화면 전용 미학)은 Mobile 767px에만 남긴다.

### 0.7 Accessibility 연결 규칙(ADR-0136, 구현 단계 적용 — 정적 와이어프레임엔 실제 DOM 없음)

- **Form Label 연결**: 모든 `.form-control`/`.form-select`/`.form-date`는 바로 위 `.form-label`과 네이티브 `<label for>`+`id`(기본) 또는 `aria-labelledby`(SegmentedControl 등 커스텀 컴포넌트)로 프로그램적으로 연결한다.
- **Error 연결**: `is-error` 상태인 필드는 `aria-invalid="true"` + `aria-describedby`로 그 `.form-error-msg`의 `id`를 가리킨다.
- **아이콘 전용 버튼 라벨**: Sidebar 토글은 이미 `navToggleLabel`로 `aria-label`이 있다(변경 없음). Pagination `‹`/`›`는 각각 "이전 페이지"/"다음 페이지" `aria-label`을 추가한다(현재 전 템플릿 공통 공백 — ADR-0136이 규칙만 정하고 Live 템플릿 마크업 삽입은 별도 작업으로 분리).
- **Dropdown/Select 키보드**: `ArrowDown`/`ArrowUp` 옵션 이동, `Enter` 확정, `Escape` 닫기(포커스 트리거 복귀), `Home`/`End` 처음/끝 이동, `Tab`은 패널을 닫고 다음 요소로. SearchableSelect는 필터링된 목록에도 동일 적용.

---

## 1. 입력 — 텍스트·숫자

| CMP ID / Variant | 상태 적용 | 크기 기준 | PC/모바일 차이 | 키보드·스크린리더 | 이벤트 | 사용(근거) | 금지 |
|---|---|---|---|---|---|---|---|
| CMP-INP-001 TextInput | DEFAULT·FOCUSED·FILLED·ERROR·DISABLED·READONLY | 입력높이 44px(모바일)·본문 16px | 동일 | `aria-label` 또는 연결된 `<label>`, 오류 시 `aria-invalid="true"` + `aria-describedby`로 오류문구 연결 | onBlur(형식검사), onChange | 필지명·자재명 등 단문 문자열(SCR-FIELD-01 필드정의) | 8자 이상·패턴 제약 있는 ID·비밀번호에 사용 금지(→ CMP-INP-010/011) |
| CMP-INP-002 TextArea | 동일+EMPTY | 최소높이 88px(모바일), 16px | 동일 | 동일 | onBlur | 비고·사유·조치내용(SCR-SETTLE-02 '사유', SCR-FIELD-02 '계약 비고'); 대분류 설명(SCR-MASTER-01, ADR-0116) | 단문 필드에 사용 금지(과도한 세로 공간) |
| CMP-INP-003 NumberInput | DEFAULT·FOCUSED·FILLED·ERROR·DISABLED·CONDITIONAL | 44px, 숫자 키패드(`inputmode="numeric"`) | 모바일은 숫자 키패드 강제 | `aria-valuemin/max` 있으면 명시 | onBlur(범위검사) | 일반 수량(SCR-MATERIAL-01 '수량') | 단위·화폐·백분율 있는 값에 사용 금지(0.2 참조) |
| CMP-INP-004 UnitNumberInput | 동일 | 동일, 단위 접미 고정 표시(음성 낭독 시 단위까지 읽음) | 모바일은 단위를 입력칸 안쪽 우측에 고정 | 단위를 `aria-label`에 포함("초장, 센티미터") | onBlur | 초장(cm)·피해면적(㎡)(SCR-GROW-M-01, SCR-DISASTER-M-01) | 금액에 사용 금지(→ CurrencyInput) |
| CMP-INP-005 CurrencyInput | DEFAULT·FOCUSED·FILLED·ERROR·DISABLED·**MASKED** | 동일, 3자리 콤마 자동 | 동일 | `aria-label`에 "원" 포함 | onBlur | 임차료·금액(SCR-FIELD-02 '임차료') | FIELD_WORKER 노출 시 `MASKED`로 강제 전환(ADR-0041, FR-AUTH-04) — Hidden이 아니라 자리만 유지한 마스킹인지 화면별 확인 필요 |
| CMP-INP-006 PercentInput | DEFAULT·FOCUSED·FILLED·ERROR·DISABLED·CONDITIONAL | 동일, 숫자 키패드 | 동일 | `aria-valuemin=0 aria-valuemax=100` | onBlur(0~100 검사) | 출수율(SCR-GROW-M-01, ADR-0078) | 소수점 자리수 제한 없는 일반 비율에 과용 금지 |
| CMP-INP-007 AreaInput | 동일 | 동일 | 동일 | 단위 "제곱미터" 낭독 | onBlur | 필지 면적(SCR-FIELD-01) | — |
| CMP-INP-008 IntegerStepper | DEFAULT·FOCUSED·FILLED·DISABLED·CONDITIONAL | 버튼 44px×44px | 모바일은 +/- 큰 버튼, PC는 입력+스피너 | 증감 버튼에 `aria-label="증가"/"감소"`, 값은 `aria-live="polite"`로 변경 알림 | onIncrement/onDecrement/onBlur | 분얼수(SCR-GROW-M-01) | 두 자리 이상 큰 수에 사용 금지(일반 NumberInput) |
| CMP-INP-009 YesNo | DEFAULT·ERROR·DISABLED | 라디오 버튼 24px, 레이블 16px | PC 전용(인라인 두 개 라디오). 모바일 동등 선택은 CMP-SEL-101 Segmented 사용 | 라디오그룹 `role="radiogroup"` | onChange | [추정] 현재 명세에 직접 사례 없음(PC 전용 단순 예/아니오가 필요할 때의 대체) | 모바일 입력에 사용 금지(→ Segmented) |
| CMP-INP-010 Password | DEFAULT·FOCUSED·FILLED·ERROR | 44px, 표시 토글 아이콘 포함 | 동일 | 토글 버튼 `aria-label="비밀번호 표시"`, `aria-pressed` | onBlur | 비밀번호(SCR-COMMON-01, 8자 이상·확인 입력 없이 토글, ADR-0092 결정 9) | 확인 입력 필드를 별도로 추가 금지(결정 9) |
| CMP-INP-011 OTP | DEFAULT·FOCUSED·ERROR·LOCKED | 44px×6칸, 숫자 키패드 | 모바일은 `autocomplete="one-time-code"`로 자동채움(A-23) | 칸 이동은 자동 포커스, `aria-label="인증번호 N번째 칸"` | onComplete | 휴대폰 인증번호(SCR-ACCOUNT-05, ADR-0093) | 6칸 외 자유 길이 입력 금지 |
| CMP-INP-012 ReadOnlyComputed | READONLY | 44px, 배경색으로 구분 | 동일 | `aria-readonly="true"` | 없음(표시만) | 정산금액(서버 계산, SCR-SETTLE-01 — "정산금액은 서버가 계산") | 사용자가 직접 고칠 수 있는 값에 사용 금지 |

## 2. 입력 — 날짜·토글

| CMP ID / Variant | 상태 적용 | 크기 기준 | PC/모바일 차이 | 키보드·스크린리더 | 이벤트 | 사용(근거) | 금지 |
|---|---|---|---|---|---|---|---|
| CMP-DAT-001 DatePicker(PastOnly) | DEFAULT·FILLED·ERROR·DISABLED | 44px, 달력 팝업 | 모바일은 네이티브 날짜 선택기 | 달력 그리드 방향키 이동, `aria-label` 날짜 전체 낭독 | onChange | 조사일·발생일(SCR-GROW-M-01 "미래 선택 불가") | 계획일 등 미래 허용 필드에 사용 금지 |
| CMP-DAT-002 DatePicker(FutureAllowed) | 동일 | 동일 | 동일 | 동일 | onChange | 작형 시작 예정일류(등록부 B-21) | 조사일 등 과거 전용 필드에 사용 금지 |
| CMP-DAT-003 MonthPicker | DEFAULT·FILLED·DISABLED·LOCKED | 동일, `YYYY-MM` | 동일 | 월 단위 방향키 이동 | onChange | 마감 연월(SCR-CLOSE-01) | 일(day) 단위가 필요한 필드에 사용 금지 |
| CMP-DAT-004 DateRangePicker | DEFAULT·FILLED·ERROR | 동일, 두 필드 묶음 | 모바일은 시작→종료 2단계 시트 | 시작/종료 각각 `aria-label` 구분 | onChange(start/end) | 계약기간(SCR-FIELD-02), 조회기간(등록부 A-07) | 단일 날짜 필드에 사용 금지 |
| CMP-TGL-001 Switch | DEFAULT·FILLED·DISABLED | 44px×24px 트랙 | 동일 | `role="switch"` `aria-checked` | onChange(즉시 저장) | 푸시 알림 전체 on/off(SCR-NOTIF-M-02, 등록부 A-14 기본안) | 저장 버튼이 별도로 있는 폼 안의 필드에 사용 금지(즉시반영 전용) |
| CMP-TGL-002 Checkbox | DEFAULT·ERROR·DISABLED | 24px 박스, 44px 탭 영역 | 동일 | `aria-checked`, 레이블 클릭 가능 | onChange | 이용약관·개인정보 동의(SCR-ACCOUNT-05, ADR-0092) | 3지 선택 이상에 사용 금지 |
| CMP-SEL-101 Segmented | DEFAULT·FILLED·DISABLED·CONDITIONAL | 버튼 1개당 최소 88px×44px | 모바일 전용 권장(큰 탭 영역) | `role="radiogroup"`, 각 버튼 `aria-pressed` | onChange | 도복여부·등숙상태(SCR-GROW-M-01, ADR-0078), 발생정도 경미/보통/심함(검토결과 §11, SCR-PEST-M-01) | 후보 4개 이상에 사용 금지(→ Select) |

## 3. 선택

| CMP ID / Variant | 상태 적용 | 크기 기준 | PC/모바일 차이 | 키보드·스크린리더 | 이벤트 | 사용(근거) | 금지 |
|---|---|---|---|---|---|---|---|
| CMP-SEL-001 Select | DEFAULT·FILLED·ERROR·DISABLED·LOADING·EMPTY | 44px | 모바일은 네이티브 picker 또는 BottomSheet 변형 | `role="listbox"`, 방향키 이동, 타이핑 점프 | onChange | 재배방식(4종), 거래구분(SCR-MATERIAL-01) | 8개 이상에 사용 금지(0.1 표) |
| CMP-SEL-002 Radio | 동일(LOADING 제외) | 선택지당 44px 탭 영역 | 동일 | `role="radiogroup"` | onChange | 소유형태(OWNED/LEASED, SCR-FIELD-01) | 6개 이상에 사용 금지 |
| CMP-SEL-003 SearchableSelect | DEFAULT·FOCUSED·FILLED·ERROR·DISABLED·LOADING·EMPTY | 44px, 입력+목록 | 모바일은 전체화면 검색 시트 | 입력 중 `aria-live` 결과 수 안내 | onInput(검색)/onChange | 병해충(GG-09), 담당자(ADR-0096·0108) | 후보 7개 이하 고정 목록에 과용 금지 |
| CMP-SEL-004 Cascade | DEFAULT·FILLED·DISABLED | 44px×2단 | 모바일은 상위 선택 후 하위 시트 전환 | 상위 변경 시 하위 `aria-live` 갱신 안내 | onChange(상위)→옵션 재조회 | 코드 대분류→상세(SCR-MASTER-01) | 1단만 있는 선택에 사용 금지 |
| CMP-SEL-005 Autocomplete | DEFAULT·FOCUSED·FILLED·ERROR | 44px | 동일 | 제안 목록 `aria-autocomplete="list"` | onInput(제안 조회)/onBlur(값 확정) | 자재 품목명(SCR-MATERIAL-01, 강제 차단 없음) | 값이 코드 목록으로 고정돼야 하는 필드에 사용 금지(→ Select/SearchableSelect) |
| CMP-SEL-006 BottomSheetSelector | DEFAULT·FILLED·DISABLED | 시트 내 항목당 44px | 모바일 전용(PC는 CMP-SEL-001/003로 대체) | 시트 열림 시 포커스 이동, `Esc`/바깥탭으로 닫힘 | onOpen/onChange | 작형 선택(SCR-WORK-M-01) | PC 화면에 사용 금지 |
| CMP-SEL-007 MultiChip | DEFAULT·FILLED·DISABLED | 칩 44px 높이 | 동일 | 칩 각각 삭제 버튼 `aria-label` | onAdd/onRemove | [추정] 현재 명세에 다중선택 필드 없음 | 단일 선택 필드에 사용 금지 |

## 4. 파일·위치

| CMP ID / Variant | 상태 적용 | 크기 기준 | PC/모바일 차이 | 키보드·스크린리더 | 이벤트 | 사용(근거) | 금지 |
|---|---|---|---|---|---|---|---|
| CMP-FIL-001 PhotoCapture(Single) | DEFAULT·FILLED·LOADING·ERROR | 썸네일 88px, 버튼 44px. 입력 전 CTA는 72px 이상(PhotoCTA, 원칙8, ADR-0131) | 모바일은 카메라 직접 호출, PC는 파일 선택 | 업로드 진행률 `aria-live` | onCapture/onUpload | 계근표 사진 1장(SCR-HARV-M-01, DDL 4) | 여러 장이 필요한 증빙에 사용 금지(→ Multi) |
| CMP-FIL-002 PhotoCapture(Multi, max5) | DEFAULT·FILLED·LOADING·ERROR·EMPTY | 동일, 그리드 배열. 입력 전 CTA는 72px 이상(PhotoCTA, 원칙8, ADR-0131) | 동일 | 각 사진 삭제 버튼 `aria-label` | onCapture/onRemove/onUpload | 재해·폐기 증빙 최대 5장(ADR-0104·0106, DDL 11 `evidence_photo`), WORK-M-01/PEST-M-01/DISASTER-M-01/STORE-M-01/GROW-M-01 — `cards` 배열의 `photoCta:true` 플래그로 대형 촬영 버튼 렌더링(ADR-0131) | 1장 전용 필드(계근표)에 과용 금지 |
| CMP-FIL-003 FileAttach | DEFAULT·FILLED·LOADING·ERROR | 44px 버튼 | 동일 | `aria-label="파일 첨부"` | onSelect/onUpload | 계약서 사본(등록부 B-15), 검증 증빙(SCR-ACCOUNT-02) | 사진 전용 증빙(현장성 필요)에 사용 금지(→ PhotoCapture) |
| CMP-FIL-004 MapPoint | DEFAULT·FILLED·DISABLED | 지도 최소 240px 높이, 확대/이동 버튼 44px | 모바일은 전체화면 지도, PC는 인라인 | 좌표 직접 입력 필드를 지도와 병행 제공(키보드 전용 사용자용) | onPinDrop/onCoordInput | 필지 위치(SCR-FIELD-01, 등록부 B-11 — 지도 점찍기+좌표 직접입력 모두 허용) | 좌표 입력 대체 수단 없이 지도만 제공 금지(B-11 결정 위반) |

## 5. 복합

| CMP ID / Variant | 상태 적용 | 크기 기준 | PC/모바일 차이 | 키보드·스크린리더 | 이벤트 | 사용(근거) | 금지 |
|---|---|---|---|---|---|---|---|
| CMP-CPX-001 LineItemList | DEFAULT·EMPTY·LOADING·LOCKED | 행 높이 44px | 모바일은 카드형 1열 | 행별 `role="row"`, 추가/삭제 버튼 `aria-label` | onAddRow/onRemoveRow/onChangeCell | 자재·인력·장비 사용내역(SCR-WORK-M-01 Expandable 영역) | 단일 값 입력에 과용 금지 |
| CMP-CPX-002 AllocationTable | DEFAULT·ERROR(합계불일치)·LOCKED | 동일 | PC 전용(모바일은 미지원, 공동배분은 PC 업무) | 합계 불일치 시 `aria-live="assertive"`로 즉시 안내 | onChangeAmount→합계 재계산 | 공동배분 비용(SCR-COST-02, DG-16) | 대상 작형 1개뿐인 비용에 사용 금지(→ 단일 입력) |
| CMP-CPX-003 DiffViewer | READONLY | 좌/우 분할 또는 상하 비교 | 모바일은 상하 스택 | 변경분 `aria-label="이전 값/새 값"` | 없음(표시만) | 동기화 충돌 비교(SCR-WORK-M-02), 품질등급 변경 전후(SCR-QUAL-02, `diffItems` 배열로 실제 배선, ADR-0130) | 단순 단일 값 표시에 사용 금지 |
| CMP-CPX-004 ApprovalPanel | DEFAULT·LOCKED(본인요청) | 버튼 44px | 동일 | 승인/반려 버튼 명확한 `aria-label` | onApprove/onReject | 정산·품질등급·폐기·마감 재오픈 승인(ADR-0056, ADR-0102). `detailActions`의 "승인"/"반려"로 끝나는 라벨(복합 라벨 "재오픈 승인" 포함)을 자동으로 모아 하단 전용 카드에 `[반려](outline+danger) [승인](filled+neutral)` 순서로 배치(ADR-0130) — 승인만 있는 화면(SCR-CLOSE-02)은 반려 없이 승인 하나만 | 요청자 본인에게는 항상 LOCKED(서버 403과 1:1 대응, ADR-0102 결정). 일반 "수정"류 Action과 같은 줄에 섞지 않는다 |
| CMP-CPX-005 KpiCard | READONLY·LOADING·EMPTY | 최소 120px×80px, 값 24~28px(`--font-kpi-size`) | 모바일은 가로 스크롤 카드 | 수치는 `aria-label`에 단위 포함, Delta 방향은 색만이 아니라 ▲▼ 기호 병기 | 없음(표시만) | 손익분기·목표편차(ADR-0101), 작물 단위 가중평균 원가(ADR-0107), Dashboard/경영분석 화면 6개(ADR-0129) — 값 아래 선택적 Delta 줄(`delta`/`deltaLabel`/`deltaDirection`, 예: "전월 대비 ▲8%") | 사용자가 조작 가능한 값에 사용 금지(항상 READONLY). 화면당 3~5개로 제한(ADR-0129 원칙1) |
| CMP-CPX-006 Chart | READONLY·LOADING·EMPTY | 최소 높이 160px | 모바일은 세로 폭에 맞춰 축소, 범례는 하단 | 대체 텍스트로 수치 표 동시 제공(`aria-describedby`) | onHover(툴팁) | 채널별 순수익 비교(SCR-SALE-03), 비용·손익 구성비(SCR-COST-01·SCR-PROFIT-01), 작형 비교(SCR-GROW-02, ADR-0129) — `composition`(구성비 스택 바)·`comparison`(항목별 비교 막대) 2변형, 색상은 Design Token 6종 순환(ADR-0118, 신규 토큰 금지) | 수치 표를 대체하지 않고 차트만 제공 금지(텍스트 대체 필수). 7개 이상 카테고리 비교 금지(토큰 순환 한도) |
| CMP-CPX-007 WorkflowStepper | DEFAULT(done/current/upcoming) | 단계 원 24px, 연결선 2px | 모바일은 세로 스택 | 전체를 `nav aria-label="진행 단계"`, 현재 단계 `aria-current="step"` | 없음(표시만) | self-service 레코드 전이 흐름(SCR-SALE-02 "판매 등록→판매 확정→정산→입금 완료", SCR-SETTLE-01, ADR-0130) — 현재 단계의 전이 Action(`transition:true`)을 Stepper 바로 아래 전용 CTA로 분리 배치 | 다른 사람이 심사하는 승인 게이트에 사용 금지(→ CMP-CPX-004 ApprovalPanel). 5단계 초과 금지(가로 폭) |
| CMP-CPX-008 AuditTimeline | READONLY·EMPTY | 점 10px, 세로 연결선 | 동일(좁으면 라벨 줄바꿈) | 시간 역순 목록을 `ol`로, 각 항목 `aria-label`에 시각·행위자·행위 포함 | 없음(표시만) | 상태 전이 이력(SCR-SALE-02/SETTLE-01/QUAL-02/STORE-03/CLOSE-02, ADR-0130) — `{time, actor, action, reason}` 배열, 실제 `audit_log` 실시간 조회 없이 대표 이력만(ADR-0058 감사 필드의 첫 시각화) | 이력이 없는 신규 레코드에 빈 타임라인 강제 금지(→ EmptyState) |
| CMP-CPX-009 PhotoReviewModal | DEFAULT(닫힘)·OPEN·EMPTY | 카드 560px(최대 92vw), 썸네일 3열 그리드 | PC 전용(모바일은 사진 첨부·조회 모두 CMP-FIL-002 인라인으로 처리, 모달 띄우지 않음) | 오버레이는 `role="dialog" aria-modal="true"`, 열릴 때 포커스를 닫기 버튼으로, `Esc`로 닫힘(구현 단계 반영 — 정적 와이어프레임은 클릭 토글만) | onOpen/onClose/onAddPhoto | 사진 첨부 목록(work_log_photo/observation_photo/evidence_photo)을 PC에서 그리드로 리뷰(ADR-0150). 트리거는 상세 패널의 "사진 보기" 요약 행, 각 썸네일에 업로드 채널(MOBILE/PC) 배지. 대상 화면 5개: SCR-WORK-01·SCR-GROW-01·SCR-PEST-01·SCR-DISASTER-01·SCR-STORE-03. **카탈로그엔 ReasonModal·ConfirmModal(CMP-CTN-002/003)이 먼저 있었지만 60개 화면 전수에서 한 번도 실제로 쓰인 적이 없다(ADR-0134)** — 이 컴포넌트가 실제 템플릿(`_TemplatePC_v3`)에 배선·사용되는 첫 Modal이다 | 다른 용도(폼 입력, 확인창 등)에 모달을 새로 쓰려면 별도 ADR 필요(ReasonModal·ConfirmModal처럼 "정의만 있고 안 쓰는" 상태를 늘리지 않는다). 페이지 전환으로 충분한 경우(전체 화면 전환) 모달 대신 기존 패널 전환 패턴을 쓴다 |

## 6. 컨테이너·피드백

| CMP ID / Variant | 상태 적용 | 크기 기준 | PC/모바일 차이 | 키보드·스크린리더 | 이벤트 | 사용(근거) | 금지 |
|---|---|---|---|---|---|---|---|
| CMP-CTN-001 ListDetailPanel | DEFAULT·LOADING·EMPTY | — | PC는 좌목록+우상세 2열, 모바일은 목록→상세 전체화면 전환 | 상세 패널 열림 시 포커스 이동 | onSelectRow | 거의 모든 목록/상세 화면(ADR-0061 "행 클릭=상세"). 상세 패널 본문은 CMP-INP/SEL/DAT 등이 `fieldMode:'view'`면 조회(Label/Value), 아니면 수정(Label/Input) — ADR-0125·0126 | — |
| CMP-CTN-002 ReasonModal | DEFAULT·ERROR(사유 미입력) | 입력창 TextArea 포함 | 모바일은 전체화면 시트 | 모달 열림 시 포커스 트랩, `Esc` 닫기 | onSubmit(사유 필수 검증) | 정정·취소 사유 입력(ADR-0057 "사유 필수") | 사유 필수가 아닌 Action에 사용 금지(일반 ConfirmModal 사용) |
| CMP-CTN-003 ConfirmModal | DEFAULT | — | 모바일은 하단 고정 버튼(CMP-BTN-001 `lg`) | 포커스 트랩, 기본 포커스는 '취소' | onConfirm/onCancel | 상태 전이 확인창(ADR-0061 "확인 창에서 영향 설명", SCR-CYCLE-01). 확인 버튼은 CMP-BTN-001 `filled+neutral`(또는 위험 전이면 `filled+danger`), 취소는 `outline+neutral`(ADR-0123) | 사유 입력이 필요한 Action에 사용 금지(→ ReasonModal) |
| CMP-CTN-004 BottomSheet | DEFAULT | — | 모바일 전용 | 열림 시 포커스 이동, 바깥 탭으로 닫힘 | onOpen/onClose | 작형 변경 시트(0.5 맥락헤더 "탭하면 작형 변경 시트") | PC 화면에 사용 금지 |
| CMP-CTN-005 Collapsible | DEFAULT(접힘)·FILLED(펼침) | 헤더 44px | 동일 | `aria-expanded` | onToggle | 자재/인력/장비 접힌 영역(SCR-WORK-M-01), 단계별 수량(SCR-HARV-M-01) | 항상 보여야 하는 필수 입력에 사용 금지 |
| CMP-CTN-006 Tabs | DEFAULT | 탭 44px | 동일 | `role="tablist"`, 방향키 이동 | onChangeTab | 비용 등록 공동배분/보조금/기타 탭(SCR-COST-02); 대분류 관리/상세코드 관리 탭(SCR-MASTER-01, ADR-0116) | 2개 미만 구분에 사용 금지 |
| CMP-CTN-007 DataTable | DEFAULT·HOVER·SELECTED·EMPTY·LOADING | 행 높이 최소 44px, 본문 13~14px(`--font-table-size`) | 모바일은 표 대신 CMP-CTN-009 MobileCardList로 대체 | 행은 `role="row"`, 선택된 행은 `aria-selected="true"` | onRowClick(=상세 열기) | 모든 목록/Master-Detail 화면의 표(SCR-FIELD-01 레퍼런스, ADR-0126) — Header/Body 대비, 세로선 없는 Horizontal line, Hover, Selected Row(Soft Green bg+좌측 Accent) | 행마다 조회/수정/취소 버튼 반복 금지(ADR-0061) — 주 Action 1개+CMP-CTN-010 MoreActionMenu만 허용 |
| CMP-CTN-008 Pagination | DEFAULT·DISABLED(첫/끝 페이지) | 버튼 36px(모바일 44px, 번호 최대 3개로 축소) | PC/모바일 모두 번호형 Pagination(ADR-0128) — 무한 스크롤은 화면마다 선택 가능한 대안으로만 남김 | `aria-label="페이지 이동"`, 현재 페이지 `aria-current="page"` | onPageChange | DataTable·MobileCardList 전부(4개 템플릿 공통, ADR-0128) — `totalCount` prop으로 건수를 받는다(캡션 문구 파싱은 하위호환용) | 페이지가 1개뿐인 목록(`totalCount` ≤ 20)에 표시 금지. 원래 수가 적은 기준정보·승인대기 목록에 억지로 큰 건수를 넣지 않는다 |
| CMP-CTN-009 MobileCardList | DEFAULT·EMPTY·LOADING | 카드 높이 최소 44px | 모바일 전용(PC는 CMP-CTN-007 DataTable) | 카드 전체가 `role="button"`, `›` 아이콘은 장식용(`aria-hidden`) | onCardTap(=상세 열기) | 모바일 목록 화면 전체(`_TemplateMobile_v2` 기존 `cards` 패턴 공식화, ADR-0126) | PC 화면에 사용 금지(→ DataTable) |
| CMP-CTN-010 MoreActionMenu | DEFAULT | 항목당 최소 36px | 동일(모바일은 BottomSheet로 펼쳐도 됨) | `role="menu"`, 항목은 `role="menuitem"`, 방향키 이동 | onOpen/onSelect | 저빈도 행/상세 Action(SCR-STORE-01 "정정"·"취소" — 주 Action이 없을 때는 전부 이 메뉴에, ADR-0061) | 자주 쓰는 주 Action을 여기 숨기지 않는다(그건 CMP-BTN-001로 바로 노출) |
| CMP-FDB-001 Toast | — | — | 동일 | `aria-live="polite"` | 자동 사라짐(3초) | 저장 완료 안내 | 오류·필수 확인에 사용 금지(→ InlineError/ConfirmModal) |
| CMP-FDB-002 InlineError | ERROR | 12px 보조 텍스트 | 동일 | `aria-describedby`로 입력과 연결 | — | 필드 검증 오류(예: "출수율은 0~100 사이로 입력해 주세요") | 필드와 떨어진 위치에 표시 금지 |
| CMP-FDB-003 Banner | DISABLED 계열 | — | 모바일에서도 항상 표시(0.3 규칙) | `role="status"` 또는 `role="alert"`(차단성 여부에 따라) | — | 마감된 기간 재오픈 안내(ADR-0057), Extended 비활성 표시(ADR-0075) | 사라지는 Toast로 대체 금지(지속 노출 필요) |
| CMP-FDB-004 EmptyState | EMPTY | — | 동일 | 안내 문구를 `aria-label`로 명시 | — | 목록 0건 안내 | 로딩 중 상태에 사용 금지(→ Skeleton) |
| CMP-FDB-005 Skeleton | LOADING | — | 동일 | `aria-busy="true"` | — | 데이터 조회 중 | 1초 미만 로딩에 과용 금지(깜빡임) |
| CMP-FDB-006 ExceptionBanner | DEFAULT(warning/danger) | — | 동일, 모바일에서도 항상 표시 | `role="alert"`(danger) 또는 `role="status"`(warning) | — | Dashboard 화면의 예외·이상·지연 신호(SCR-HOME-PC-01 승인대기, SCR-PROFIT-01 손실요인, SCR-RISK-01 위험등급 '높음' — ADR-0129 원칙7), KPI 카드보다 항상 먼저 배치 | 정상 상태 안내에 사용 금지(그건 Toast/Notice). 화면당 남발 금지 — 진짜 예외가 있을 때만 |

## 7. 표시

| CMP ID / Variant | 상태 적용 | 크기 기준 | PC/모바일 차이 | 키보드·스크린리더 | 이벤트 | 사용(근거) | 금지 |
|---|---|---|---|---|---|---|---|
| CMP-DIS-001 StatusBadge | 화면 상태값에 대응(READONLY) | 높이 24px, 본문 14px(예외) | 동일 | 색만으로 구분하지 않고 텍스트+아이콘 병기(`aria-label`) | — | 작형/판매/정산 상태(DDL CHECK 값, 공통 규칙). **6-Bucket(ADR-0130)**: Neutral(예정 ○)·Info(진행중 ◐)·Success(완료/확정/승인 ✓)·Warning(대기/지연 ◷)·Danger(반려/실패/취소 ✕)·Slate(마감 ■, Neutral과 구분되는 채움 배경) | 색상만으로 상태 구분 금지. 6-Bucket 밖의 임의 색 추가 금지 |
| CMP-DIS-002 ContextHeader | LOCKED(마감) 포함 | PC 1행, 모바일 1행+보조줄 | ADR-0062 그대로(A/B/C/D 그룹) | 현재 맥락을 `aria-label`로 전체 낭독 가능 | onTapChangeCycle(모바일) | 계정·필지·작형·생육단계·상태(ADR-0062) | 제외 대상 화면(로그인 등)에 표시 금지 |
| CMP-DIS-003 Breadcrumb | READONLY | 높이 20px, 본문 11px | PC 전용(모바일은 좌측 서랍 메뉴로 대체, 표시 안 함) | 경로 전체를 `nav aria-label="breadcrumb"`로 낭독, 각 구간은 링크(마지막 구간만 현재 페이지로 비활성) | onClickCrumb(상위 구간 이동) | 전역 메뉴 경로 1단계 표시(예: "영농관리 > 필지 관리"), 헤더 1곳에만 — 본문에 중복 표시 금지(ADR-0115) | 제외 대상 화면(로그인 등)에 표시 금지. 2곳 이상 중복 표시 금지 |
| CMP-DIS-004 ViewField | READONLY | Label 아래 본문 14px, Input Box 없음 | 동일 | `aria-readonly="true"`, 값과 Label을 하나의 `aria-label`로 묶어 낭독 | 없음(표시만) | 상세 화면에서 레코드 수명 동안 다시 못 바꾸는 식별자 구성 필드(SCR-CYCLE-02 재배연도·필지·재배방식 — crop_cycle_id 불변, ADR-0006·0050) — Input 계열(§1~§4) 어떤 컴포넌트든 `fieldMode: 'view'`일 때 이 표시로 대체된다(ADR-0125) | 서버 계산값(CMP-INP-012)이나 아직 수정 가능한 값에 과용 금지(0.5) |

## 8. 액션 (Action)

| CMP ID / Variant | 상태 적용 | 크기 기준 | PC/모바일 차이 | 키보드·스크린리더 | 이벤트 | 사용(근거) | 금지 |
|---|---|---|---|---|---|---|---|
| CMP-BTN-001 Button | DEFAULT·HOVER·ACTIVE·DISABLED·LOADING(명세만, 미연결) | `sm` 28px / `md` 36px / `lg` 44px(ADR-0123) | `sm`은 PC 전용(마우스 정밀도 전제, 터치타깃 32px 미만 예외). 모바일은 `lg`만 사용(터치타깃 44px와 일치) | `aria-disabled`(DISABLED), `aria-busy`(LOADING, 미연결), 아이콘 전용은 `title`/`aria-label` 필수 | onClick | 모든 Action 버튼(상세패널·목록헤더·필터·행·모바일 하단 CTA) — Weight(filled/outline)×Intent(neutral/danger) 조합으로 기존 Primary/Secondary/Danger 전부 표현(ADR-0121·ADR-0123) | Hover 효과 없이 filled+outline만 교체 금지(실제 `:hover`/`:active` 가상 클래스로 구현, ADR-0123 결정3) |
| CMP-BTN-002 IconButton | DEFAULT·HOVER·ACTIVE·DISABLED | CMP-BTN-001과 동일 Size, 정사각형(`.btn-icon`) | 동일 | `title`/`aria-label` 필수(라벨 텍스트가 없어 ADR-0119 Tooltip 적용기준 2번 대상) | onClick | 사이드바 접기/펼치기(`md`) | 라벨 텍스트가 있는 일반 버튼에 아이콘만 쓰는 축약 금지(혼동 유발) |
