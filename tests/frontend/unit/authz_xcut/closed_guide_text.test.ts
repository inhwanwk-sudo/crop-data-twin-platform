// @trace FR-AUTH-22 FR-WORK-09
// WO-327: the screens' closed-period wording is recognised so the reopen-request link can be attached; ordinary errors are not.
import { describe, expect, it } from 'vitest'
import { isClosedGuideText } from '@/features/close_period/guidance'
import { CLOSED_PERIOD_GUIDE as COST } from '@/features/cost/errors'
import { CLOSED_PERIOD_GUIDE as SALES } from '@/features/sales/errors'
import { CLOSED_SETTLEMENT, CLOSED_PAYMENT } from '@/features/settlement/errors'
import { CLOSED_REASON } from '@/features/work_log_admin/rules'

describe('TC-FR-WORK-09-04-UNIT: isClosedGuideText', () => {
  it('recognises the guidance of the PC screens', () => {
    for (const t of [COST, SALES, CLOSED_SETTLEMENT, CLOSED_PAYMENT, CLOSED_REASON, '마감된 월의 기록입니다. 마감 해제(재오픈) 요청이 필요합니다.']) expect(isClosedGuideText(t), t).toBe(true)
  })
  it('leaves other errors alone', () => {
    for (const t of ['이 작업을 할 권한이 없습니다.', '다른 곳에서 먼저 바뀌었습니다. 화면을 새로고침한 뒤 다시 시도해 주세요.', '네트워크 연결을 확인해 주세요.']) expect(isClosedGuideText(t), t).toBe(false)
  })
})
