# Form Component System — Vue 컴포넌트 설계 문서 v1.0

- **상태**: 설계 문서(Proposed, ADR-0125 결정5). 실제 `.vue` 소스 파일이 아니다 — `database/ddl`의 DDL과 달리, 이 프로젝트는 아직 `src/` 트리가 없는 설계 단계(CLAUDE.md)이고, 사용자가 이번 Form Component System 작업에서 Vue 결과물을 "설계 문서로 작성"하도록 확인했다. 구현 단계 승인 후 이 문서를 그대로 `.vue` SFC로 옮긴다.
- 원본 결정: `docs/DECISIONS.md` ADR-0125. 컴포넌트 선택 기준·상태 적용 범위의 근거는 `docs/design/ui/component_catalog.md`.
- 스타일은 이 문서가 정의하지 않는다 — `docs/design/ui/styles/{tokens,reset,typography,input,select,form}.css`의 클래스를 그대로 쓴다(CSS와 Vue가 각자 다른 색/크기를 정의하지 않도록).

## 0. 17개 요청 컴포넌트 → 6개 Vue 베이스 매핑

ADR-0125 결정5. 나머지(RadioGroup/SegmentedControl/Checkbox/Switch/PhotoUpload/FileUpload)는 네이티브 엘리먼트 + CSS 클래스만으로 충분히 단순해 전용 래퍼를 두지 않는다 — 화면에서는 `select.css`/`form.css`의 클래스를 직접 쓴 마크업으로 처리한다(과잉 추상화 방지).

| Vue 컴포넌트 | 감싸는 요청 컴포넌트 | 카탈로그 ID |
|---|---|---|
| `BaseInput` | TextInput, NumberInput | CMP-INP-001, 003 |
| `BaseSelect` | Select, SearchableSelect | CMP-SEL-001, 003 |
| `BaseTextarea` | Textarea | CMP-INP-002 |
| `UnitNumberInput` | QuantityInput, PercentInput, AreaInput | CMP-INP-004, 006, 007 |
| `MoneyInput` | MoneyInput(CurrencyInput) | CMP-INP-005 |
| `DateField` | DatePicker, DateRangePicker | CMP-DAT-001/002, 004 |

## 1. 공통 상태 Prop — 모든 컴포넌트가 받는다

8-상태(component_catalog.md §0.5)는 컴포넌트마다 개별 Boolean prop을 만들지 않고 **하나의 `state` prop**으로 받는다 — 상태는 서로 배타적이어야 하고(동시에 Error와 Disabled일 때 어느 CSS가 이기는지는 컴포넌트가 아니라 호출부가 결정해야 함, ADR-0125의 ERROR > LOCKED > DISABLED > READONLY > DEFAULT 우선순위), 여러 Boolean을 동시에 넘기면 그 순서 규칙을 컴포넌트 내부에 또 구현해야 한다.

```ts
type FormFieldState = 'default' | 'error' | 'disabled' | 'readonly' | 'locked' | 'loading';
// focused/filled는 상태 prop이 아니다 — 실제 DOM의 :focus-visible/:placeholder-shown이 그린다.

interface BaseFieldProps {
  modelValue: unknown;
  label: string;
  required?: boolean;           // 원칙3 — Label 옆 * 표시
  state?: FormFieldState;       // 기본 'default'
  errorMessage?: string;        // 원칙4 — 필드 바로 아래. state==='error'일 때만 의미 있음
  lockedMessage?: string;       // state==='locked'일 때 사유(🔒 + 문구, 항상 보임, 0.3)
  disabledMessage?: string;     // state==='disabled'일 때 사유(권한, 항상 보임, 0.3)
  helperText?: string;          // API 필드명 등 — .form-helper
  fieldMode?: 'edit' | 'view';  // 기본 'edit'. 'view'면 어떤 컴포넌트든 ViewField로 렌더링(ADR-0125 결정3)
}
```

`fieldMode: 'view'`는 모든 6개 컴포넌트가 최상위에서 똑같이 처리한다 — 내부 상태와 무관하게 `<div class="form-view-value">{{ displayValue }}</div>`만 그리고 조기 반환한다(각 컴포넌트가 따로 구현하지 않도록 공통 `useFieldView()` 컴포저블로 둔다).

## 2. BaseInput

TextInput(CMP-INP-001)·NumberInput(CMP-INP-003)을 감싼다.

```ts
interface BaseInputProps extends BaseFieldProps {
  type?: 'text' | 'number';     // NumberInput이면 'number' + inputmode="numeric"(모바일 숫자 키패드)
  modelValue: string | number;
  placeholder?: string;
  maxLength?: number;           // 사용자 ID 4~20자(SCR-ACCOUNT-05) 같은 제약
  pattern?: string;             // 영문 소문자·숫자 등
}
// Emits
interface BaseInputEmits {
  'update:modelValue': [value: string | number];
  blur: [event: FocusEvent];    // onBlur 형식 검사(카탈로그 공통 이벤트)
}
```

마크업 골격(`input.css` 클래스 그대로 사용):

```html
<div class="form-field">
  <label class="form-label">{{ label }}<span v-if="required" class="form-required" aria-hidden="true" /><span v-if="required" class="form-required-sr">필수</span></label>
  <input
    class="form-control"
    :class="{ 'is-error': state==='error', 'is-locked': state==='locked' }"
    :type="type" :inputmode="type==='number' ? 'numeric' : undefined"
    :disabled="state==='disabled'" :readonly="state==='readonly' || state==='locked'"
    :aria-invalid="state==='error'" :aria-describedby="state==='error' ? errorId : undefined"
    v-model="localValue" @blur="$emit('blur', $event)" />
  <p v-if="state==='error'" :id="errorId" class="form-error-msg">{{ errorMessage }}</p>
  <p v-else-if="state==='locked'" class="form-lock-msg">{{ lockedMessage }}</p>
  <p v-else-if="state==='disabled'" class="form-disabled-msg">※ {{ disabledMessage }}</p>
  <p v-if="helperText" class="form-helper">{{ helperText }}</p>
</div>
```

금지: Password(CMP-INP-010)·OTP(CMP-INP-011)는 BaseInput으로 감싸지 않는다 — 토글 아이콘·6칸 자동 포커스 이동이라는 별도 상호작용이 있어 혼동을 유발한다(카탈로그 CMP-INP-001 금지 규칙과 동일 판단). 이번 Phase에서는 두 컴포넌트에 대한 전용 Vue 래퍼를 설계하지 않는다(요청 범위 17종 밖) — 필요해지면 후속 ADR.

## 3. BaseSelect

Select(CMP-SEL-001)·SearchableSelect(CMP-SEL-003)을 감싼다. `searchable` prop으로 분기(§0.1 기준: 8개 이상이면 `searchable=true`로 호출 — 선택은 호출부 책임, 컴포넌트가 후보 수를 세어 자동 전환하지 않는다).

```ts
interface BaseSelectProps extends BaseFieldProps {
  options: Array<{ value: string; label: string }>;
  searchable?: boolean;         // true면 입력 가능 + 필터링(onInput), false면 고정 목록(onChange만)
  loading?: boolean;            // 옵션 비동기 조회 중(state와 별개 — 가치가 겹치지 않음)
}
interface BaseSelectEmits {
  'update:modelValue': [value: string];
  search: [query: string];      // searchable일 때만 발생
}
```

CSS: `.form-select`(+ `.form-select--searchable`), 패널은 `.form-select__panel`/`.form-select__option`. 모바일은 네이티브 `<select>` 또는 BottomSheet로 대체(§0.1) — `searchable && isMobile`이면 `CMP-SEL-006 BottomSheetSelector` 마크업으로 전환하는 분기를 컴포넌트 내부에 둔다(화면마다 다시 만들지 않도록).

## 4. BaseTextarea

Textarea(CMP-INP-002)만 감싼다.

```ts
interface BaseTextareaProps extends BaseFieldProps {
  modelValue: string;
  rows?: number;                // 기본 3행 이상(최소 높이 88px, input.css .form-textarea)
}
```
`class="form-control form-textarea"` 외 BaseInput과 동일한 상태/에러 처리 로직을 공유한다(내부적으로 BaseInput의 상태 렌더링 로직을 `useFieldState()` 컴포저블로 뽑아 공유 — 복붙하지 않는다).

## 5. UnitNumberInput

QuantityInput/PercentInput/AreaInput(CMP-INP-004/006/007)을 감싈다. 단위를 Input 안쪽 prefix(₩류) 또는 우측 suffix(그 외)로 통일한다(원칙5, `input.css` `.form-unit-group`).

```ts
interface UnitNumberInputProps extends BaseFieldProps {
  modelValue: number;
  unit: string;                 // 'cm' | '㎡' | '%' | 'kg' 등 — 자유 문자열(코드 마스터 단위 그대로)
  unitPosition?: 'prefix' | 'suffix'; // 기본 'suffix'. '₩'류만 'prefix'
  min?: number;
  max?: number;                 // PercentInput은 0/100 고정(카탈로그 CMP-INP-006)
}
```

`aria-label`에 라벨+단위를 함께 포함한다("초장, 센티미터" — 카탈로그 CMP-INP-004 요구사항 그대로, 단위 기호를 그냥 읽지 않고 전체 이름으로 음성 매핑하는 테이블을 컴포넌트 내부에 둔다: `{cm:'센티미터', '㎡':'제곱미터', '%':'퍼센트', kg:'킬로그램'}`).

## 6. MoneyInput

CurrencyInput(CMP-INP-005)만 감싼다. 전용 컴포넌트로 남기는 이유(ADR-0125 결정5): 천 단위 콤마 포맷(원칙6)이 입력 중(타이핑)과 표시 중(blur 후)에 다르게 동작해야 하고, FIELD_WORKER 역할의 `MASKED` 변형(ADR-0041)도 이 컴포넌트만의 책임이기 때문이다.

```ts
interface MoneyInputProps extends BaseFieldProps {
  modelValue: number;           // 원 단위 정수로 보관(표시만 포맷)
  masked?: boolean;             // true면 값 대신 '●●●●●●' 표시, 포커스해도 안 풀림(ADR-0041)
}
// 표시 포맷: new Intl.NumberFormat('ko-KR').format(value) + ' 원'
// 입력 포맷: 타이핑 중엔 raw 숫자만 받고, blur 시점에 포맷 문자열로 다시 그린다(focus 시 raw로 되돌림)
```

`class="form-control form-money"`(우측 정렬 모노스페이스, `input.css`). `masked`일 때는 `state`와 무관하게 항상 ViewField와 유사한 비활성 표시를 강제한다(§0.5 — Hidden이 아니라 자리만 유지한 마스킹, 카탈로그 CMP-INP-005 사용 규칙 그대로).

## 7. DateField

DatePicker(CMP-DAT-001/002)·DateRangePicker(CMP-DAT-004)를 감싼다. `range` prop으로 분기.

```ts
interface DateFieldProps extends BaseFieldProps {
  modelValue: string | null;                 // range=false: 'YYYY-MM-DD'
  rangeValue?: { start: string | null; end: string | null }; // range=true
  range?: boolean;
  variant: 'pastOnly' | 'futureAllowed';      // 원칙7 — 용도에 따라 구분, 기본값 없음(호출부가 반드시 지정)
}
```

- `variant==='pastOnly'`: 달력에서 오늘 이후 날짜를 비활성으로 그린다(조사일·발생일류, 기본값=오늘).
- `variant==='futureAllowed'`: 과거/미래 모두 선택 가능(계획일류).
- `range===true`일 때 `variant`는 두 입력 모두에 동일하게 적용한다(시작·종료 각각 다른 variant를 섞는 사례는 현재 화면 설계에 없음 — 생기면 `startVariant`/`endVariant`로 분리하는 후속 변경 필요).

모바일은 네이티브 `<input type="date">`로 대체(카탈로그 CMP-DAT-001 PC/모바일 차이 그대로).

## 8. 상태 우선순위 공통 로직(컴포저블)

6개 컴포넌트가 전부 같은 규칙을 쓰므로 한 곳에 둔다.

```ts
// useFieldState.ts (설계 의사코드 — 실제 구현은 구현 단계)
function resolveStateClass(state: FormFieldState): string {
  if (state === 'error') return 'is-error';
  if (state === 'locked') return 'is-locked';
  if (state === 'disabled') return 'is-disabled';
  if (state === 'readonly') return 'is-readonly';
  return '';
}
// ERROR > LOCKED > DISABLED > READONLY > DEFAULT (ADR-0125) — state prop 자체가 이미 단일값이므로
// 호출부가 우선순위를 미리 계산해 하나의 state만 넘긴다. 컴포넌트는 여러 Boolean을 조합하지 않는다.
```
