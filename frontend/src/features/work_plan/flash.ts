// @trace FR-PLAN-01 FR-PLAN-02 FR-PLAN-05
// One-shot success message handed from SCR-PLAN-02 to SCR-PLAN-01 ("저장 → SCR-PLAN-01 복귀"). Held in module memory only.
let message = ''
export function setFlash(text: string): void {
  message = text
}
export function takeFlash(): string {
  const m = message
  message = ''
  return m
}
