<script setup lang="ts">
// @trace FR-LABOR-01 FR-LABOR-02 FR-LABOR-03 FR-LABOR-06 FR-LABOR-07
// 일당·도급 입력 안내 (ADR-0067, FR-LABOR-07). Static guidance of how labor is entered and costed; the example follows the farm's hours per day.
import { exampleConversion } from '../rules'

defineProps<{ perDay: number }>()
</script>

<template>
  <section class="lb-box" aria-label="일당·도급 입력 안내">
    <h2>일당·도급 입력 안내</h2>
    <ul>
      <li>인력 유형은 자가·가족·고용(일당)과 외주(도급)입니다. 작업일지에는 인력 유형, 유급 여부, 작업시간 또는 작업일수 중 하나만 입력해도 됩니다.</li>
      <li>일당(DAY): 인건비 = 작업일수 × 표준일당. 시간만 입력하면 하루 환산 시간으로 나누어 일수로 바꿉니다(예: {{ exampleConversion(perDay) }}).</li>
      <li>도급(JOB): 작업일지에서 도급 금액을 직접 입력합니다. 현금 기준과 경영원가 기준이 같은 금액이며 표준일당 대상이 아닙니다.</li>
      <li>무급 자가·가족 노동: 현금 기준 0원, 경영원가 기준은 표준일당을 적용합니다.</li>
      <li>표준일당이 없으면 인건비가 0으로 기록되고 경고가 표시됩니다. 작업 전에 단가를 등록해 주세요.</li>
      <li>단가를 바꿔도 과거 작업일지의 인건비는 그대로이고, 새 적용시작일부터 새 단가가 적용됩니다.</li>
    </ul>
  </section>
</template>
