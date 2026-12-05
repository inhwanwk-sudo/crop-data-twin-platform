<script setup lang="ts">
// @trace FR-GROW-01 FR-GROW-03 FR-GROW-04
// The input fields of a growth survey, shared by the mobile input (SCR-GROW-M-01) and the PC correction form (SCR-GROW-01): observation date (default today, not in the future),
// growth stage (GET /growth-stages), the seven measured values and the measuring method (extra_data.measure_method). The items the chosen stage REQUIRES (server list, provisional
// ADR-0078) carry a text badge '필수(잠정)' (never colour alone); the server's 422 sits under its field. The 0~100 heading-rate range and the stage table are the server's rules.
import { RIPENING_OPTIONS, type FormValues } from '../rules'
import type { StageOption } from '../types'

const props = defineProps<{ idPrefix: string; form: FormValues; errors: Record<string, string>; stages: StageOption[]; required: string[]; maxDate: string }>()
const emit = defineEmits<{ touch: [field: string] }>()
const isReq = (f: string) => props.required.includes(f)
const id = (n: string) => `${props.idPrefix}-${n}`
const err = (f: string) => props.errors[f]
const desc = (f: string) => (err(f) ? id(`${f}-error`) : undefined)
</script>

<template>
  <div class="growth-fields">
    <div class="gr-field">
      <label class="form-label form-label--required" :for="id('date')">조사일</label>
      <input :id="id('date')" v-model="form.observed_date" type="date" class="form-control" :max="maxDate" :class="{ 'is-error': !!err('observed_date') }" :aria-invalid="err('observed_date') ? 'true' : undefined" :aria-describedby="desc('observed_date')" @blur="emit('touch', 'observed_date')" />
      <p v-if="err('observed_date')" :id="id('observed_date-error')" class="form-error-msg">{{ err('observed_date') }}</p>
    </div>
    <div class="gr-field">
      <label class="form-label form-label--required" :for="id('stage')">생육단계</label>
      <select :id="id('stage')" v-model="form.growth_stage_detail_id" class="form-control" :class="{ 'is-error': !!err('growth_stage_detail_id') }" :aria-invalid="err('growth_stage_detail_id') ? 'true' : undefined" :aria-describedby="desc('growth_stage_detail_id')" @change="emit('touch', 'growth_stage_detail_id')">
        <option value="">생육단계 선택</option>
        <option v-for="s in stages" :key="s.growth_stage_detail_id" :value="s.growth_stage_detail_id">{{ s.name }}</option>
      </select>
      <p v-if="err('growth_stage_detail_id')" :id="id('growth_stage_detail_id-error')" class="form-error-msg">{{ err('growth_stage_detail_id') }}</p>
    </div>

    <div class="gr-field" :class="{ 'is-required': isReq('plant_height_cm') }">
      <div class="gr-field__head">
        <label class="form-label" :for="id('height')">초장(cm)</label>
        <span v-if="isReq('plant_height_cm')" class="gr-req">필수(잠정)</span>
      </div>
      <input :id="id('height')" v-model="form.plant_height_cm" type="text" inputmode="decimal" class="form-control" :class="{ 'is-error': !!err('plant_height_cm') }" :aria-required="isReq('plant_height_cm') ? 'true' : undefined" :aria-invalid="err('plant_height_cm') ? 'true' : undefined" :aria-describedby="desc('plant_height_cm')" @input="emit('touch', 'plant_height_cm')" />
      <p v-if="err('plant_height_cm')" :id="id('plant_height_cm-error')" class="form-error-msg">{{ err('plant_height_cm') }}</p>
    </div>
    <div class="gr-field" :class="{ 'is-required': isReq('tiller_count') }">
      <div class="gr-field__head">
        <label class="form-label" :for="id('tillers')">분얼수</label>
        <span v-if="isReq('tiller_count')" class="gr-req">필수(잠정)</span>
      </div>
      <input :id="id('tillers')" v-model="form.tiller_count" type="text" inputmode="numeric" class="form-control" :class="{ 'is-error': !!err('tiller_count') }" :aria-required="isReq('tiller_count') ? 'true' : undefined" :aria-invalid="err('tiller_count') ? 'true' : undefined" :aria-describedby="desc('tiller_count')" @input="emit('touch', 'tiller_count')" />
      <p v-if="err('tiller_count')" :id="id('tiller_count-error')" class="form-error-msg">{{ err('tiller_count') }}</p>
    </div>
    <div class="gr-field" :class="{ 'is-required': isReq('leaf_color') }">
      <div class="gr-field__head">
        <label class="form-label" :for="id('leaf')">엽색</label>
        <span v-if="isReq('leaf_color')" class="gr-req">필수(잠정)</span>
      </div>
      <input :id="id('leaf')" v-model="form.leaf_color" type="text" maxlength="100" class="form-control" :class="{ 'is-error': !!err('leaf_color') }" :aria-required="isReq('leaf_color') ? 'true' : undefined" :aria-invalid="err('leaf_color') ? 'true' : undefined" :aria-describedby="desc('leaf_color')" @input="emit('touch', 'leaf_color')" />
      <p v-if="err('leaf_color')" :id="id('leaf_color-error')" class="form-error-msg">{{ err('leaf_color') }}</p>
    </div>
    <div class="gr-field" :class="{ 'is-required': isReq('heading_date') }">
      <div class="gr-field__head">
        <label class="form-label" :for="id('hdate')">출수일</label>
        <span v-if="isReq('heading_date')" class="gr-req">필수(잠정)</span>
      </div>
      <input :id="id('hdate')" v-model="form.heading_date" type="date" class="form-control" :max="form.observed_date || maxDate" :class="{ 'is-error': !!err('heading_date') }" :aria-required="isReq('heading_date') ? 'true' : undefined" :aria-invalid="err('heading_date') ? 'true' : undefined" :aria-describedby="desc('heading_date')" @input="emit('touch', 'heading_date')" @blur="emit('touch', 'heading_date')" />
      <p v-if="err('heading_date')" :id="id('heading_date-error')" class="form-error-msg">{{ err('heading_date') }}</p>
    </div>
    <div class="gr-field" :class="{ 'is-required': isReq('heading_rate_pct') }">
      <div class="gr-field__head">
        <label class="form-label" :for="id('hrate')">출수율(%)</label>
        <span v-if="isReq('heading_rate_pct')" class="gr-req">필수(잠정)</span>
      </div>
      <input :id="id('hrate')" v-model="form.heading_rate_pct" type="text" inputmode="decimal" class="form-control" :class="{ 'is-error': !!err('heading_rate_pct') }" :aria-required="isReq('heading_rate_pct') ? 'true' : undefined" :aria-invalid="err('heading_rate_pct') ? 'true' : undefined" :aria-describedby="desc('heading_rate_pct')" @input="emit('touch', 'heading_rate_pct')" />
      <p v-if="err('heading_rate_pct')" :id="id('heading_rate_pct-error')" class="form-error-msg">{{ err('heading_rate_pct') }}</p>
    </div>
    <div class="gr-field" :class="{ 'is-required': isReq('ripening_status') }">
      <div class="gr-field__head">
        <label class="form-label" :for="id('ripening')">등숙상태</label>
        <span v-if="isReq('ripening_status')" class="gr-req">필수(잠정)</span>
      </div>
      <select :id="id('ripening')" v-model="form.ripening_status" class="form-control" :class="{ 'is-error': !!err('ripening_status') }" :aria-required="isReq('ripening_status') ? 'true' : undefined" :aria-invalid="err('ripening_status') ? 'true' : undefined" :aria-describedby="desc('ripening_status')" @change="emit('touch', 'ripening_status')">
        <option value="">선택 안 함</option>
        <option v-for="o in RIPENING_OPTIONS" :key="o.value" :value="o.value">{{ o.label }}</option>
      </select>
      <p v-if="err('ripening_status')" :id="id('ripening_status-error')" class="form-error-msg">{{ err('ripening_status') }}</p>
    </div>
    <fieldset class="gr-field" :class="{ 'is-required': isReq('lodging_yn') }" :aria-describedby="desc('lodging_yn')">
      <legend class="gr-field__head">
        <span class="form-label">도복여부</span>
        <span v-if="isReq('lodging_yn')" class="gr-req">필수(잠정)</span>
      </legend>
      <div class="gr-yn">
        <label class="growth-severity__opt" :class="{ 'is-on': form.lodging_yn === 'Y' }">
          <input v-model="form.lodging_yn" type="radio" :name="id('lodging')" value="Y" @change="emit('touch', 'lodging_yn')" />
          <span>예</span>
        </label>
        <label class="growth-severity__opt" :class="{ 'is-on': form.lodging_yn === 'N' }">
          <input v-model="form.lodging_yn" type="radio" :name="id('lodging')" value="N" @change="emit('touch', 'lodging_yn')" />
          <span>아니오</span>
        </label>
      </div>
      <p v-if="err('lodging_yn')" :id="id('lodging_yn-error')" class="form-error-msg">{{ err('lodging_yn') }}</p>
    </fieldset>
    <div class="gr-field">
      <label class="form-label" :for="id('method')">측정 방법</label>
      <input :id="id('method')" v-model="form.measure_method" type="text" maxlength="200" class="form-control" />
      <p class="growth-hint">어떻게 쟀는지 적어 두면 나중에 값을 비교하기 쉽습니다(예: 10포기 평균). 측정값으로 세지 않습니다.</p>
    </div>
  </div>
</template>
