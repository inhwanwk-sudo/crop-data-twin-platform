// @trace FR-WORK-01
// NFR-WORK-01 (ADR-0009: field input within about 1 minute). TC-NFR-WORK-01-01(UX) says 'field users, 5 measurements, average <= 60 s'. That needs real people on real phones,
// so the case is SKIPPED with its reason (the NFR gate counts a skip as not passing) and the 5-run sheet is ops_checks/work_log_input_time_checklist.md (PD-18).
// LOCAL-WORK-01 (auxiliary, NOT the case): on the 390x844 touch viewport the shortest path of SCR-WORK-M-01 is counted in user actions and timed with a script. A script is a LOWER bound
// of human time, never evidence for the 60 s criterion. Numbers are printed for the RESULT.
import { test, expect } from '@playwright/test'
import { C1, WC1 } from '../work_log_mobile/support/fakeWork'
import { NEW, enter, formReady } from '../work_log_mobile/support/helpers'

test.skip('TC-NFR-WORK-01-01-UX: 현장 사용자 5회 측정 평균 60초 이내', { annotation: { type: 'skip-reason', description: '현장 사용자 5회 측정 필요 - ops_checks 수동 점검표, PD-18' } }, async () => {
  // reason: field users measure 5 times on their own phones (Android and iOS) - ops_checks/work_log_input_time_checklist.md, PD-18
})

test('LOCAL-WORK-01: 모바일 최단 경로(작형 선택 → 작업코드 선택 → 저장)의 조작 수와 스크립트 소요 시간(참고용 하한)', async ({ page, isMobile }) => {
  test.skip(!isMobile, 'measured on the 390x844 touch viewport only')
  const fake = await enter(page, NEW)
  await formReady(page)
  expect(page.viewportSize()).toEqual({ width: 390, height: 844 })
  const started = Date.now()
  let actions = 0
  await page.getByLabel('작형').selectOption(C1); actions++
  await page.getByLabel('작업코드').selectOption(WC1); actions++
  await page.getByRole('button', { name: /^(저장|임시저장)$/ }).click(); actions++
  await expect.poll(() => fake.logs.length).toBe(1)
  const seconds = (Date.now() - started) / 1000
  console.log(`LOCAL-WORK-01 actions=${actions} script_seconds=${seconds.toFixed(2)} (lower bound, not a measurement of people)`)
  expect(actions).toBeLessThanOrEqual(3) // the default path is 3 steps (WorkLogQuickPage header comment, ADR-0009)
  expect(seconds).toBeLessThan(60)
})
