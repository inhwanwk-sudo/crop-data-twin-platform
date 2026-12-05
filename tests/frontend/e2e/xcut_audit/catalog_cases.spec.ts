// @trace FR-AUTH-05 FR-AUTH-25
// WO-502: the four FE cases of docs/traceability/test_cases.csv for FR-AUTH-05 / FR-AUTH-25, each built on the audit engine (support/engine.ts):
//   TC-FR-AUTH-05-02(E2E) SCREEN  SCR-ACCOUNT-01/02/03   삭제 요청을 제한하고 비활성화·취소로 처리하는 계정 화면 흐름
//   TC-FR-AUTH-05-03(E2E) ROLE    화면 권한(ADR-0061)    권한 없는 역할은 메뉴·버튼 숨김 또는 사유와 함께 비활성, 직접 URL 차단, FIELD_WORKER에 판매단가·손익 미노출
//   TC-FR-AUTH-25-89(E2E) SCREEN  SCR-FIELD-01/02, PLAN-01/02, WORK-01, COST-01, HARV-01, SALE-02 (PD-17)   정정·취소에 사유 입력 필수, 마감 기간 거부 안내
//   TC-FR-AUTH-25-90(E2E) ROLE    화면 권한              위 05-03과 같은 권한 규약을 정정·취소 화면에서
// Each case collects the problems of every involved screen and fails with the list, so one run shows every violating screen. MOCK MODE (feature fakes).
// Duplicates: no other E2E carries these four TC-IDs (grep over tests/ at WO-502 time), nothing to merge.
import { test, expect } from '@playwright/test'
import { ALL_ROLES, closedProblems, reasonProblems, roleProblems, type Driver } from './support/engine'
import * as D from './support/drivers'

const byId = (...ids: string[]): Driver[] => ids.map((id) => D.DRIVERS.find((d) => d.id === id)!)

const ACCOUNT = byId('INVITATION-CANCEL', 'ROLE-REVOKE')
// SCR-FIELD-01/02, SCR-PLAN-01/02, SCR-WORK-01, SCR-COST-01, SCR-HARV-01, SCR-SALE-02 (the screens of TC-FR-AUTH-25-89)
const CORRECTION_SCREENS = byId(
  'FIELD-END', 'FIELD-CORRECT', 'PLOT-CANCEL', 'LEASE-CANCEL', 'LEASE-CORRECT', 'PLAN-CANCEL', 'PLAN-EDIT', 'WORK-CANCEL', 'WORK-CORRECT',
  'COST-CANCEL', 'COST-CORRECT', 'HARVEST-CANCEL', 'HARVEST-CORRECT', 'SALE-CANCEL',
)

async function eachDriver(browser: import('@playwright/test').Browser, viewport: { width: number; height: number } | null, drivers: Driver[], run: (page: import('@playwright/test').Page, d: Driver) => Promise<string[]>) {
  const problems: string[] = []
  for (const d of drivers) {
    const page = await browser.newPage({ viewport: viewport ?? undefined, locale: 'ko-KR' })
    try {
      problems.push(...(await run(page, d)))
    } finally {
      await page.close()
    }
  }
  return problems
}

test.describe('FR-AUTH-05 / FR-AUTH-25 화면 규약', () => {
  test('TC-FR-AUTH-05-02-E2E: 계정 화면(SCR-ACCOUNT-01·03, 02는 01로 흡수)은 삭제 대신 취소·회수로 처리한다 — 삭제 라벨 없음·사유 필수·기록은 취소됨으로 남는다', async ({ browser, page }) => {
    test.setTimeout(240_000)
    const problems = await eachDriver(browser, page.viewportSize(), ACCOUNT, async (p, d) => {
      const out = await reasonProblems(p, d, d.allow[0])
      if (out.length === 0 && d.after) {
        try {
          await d.after(p)
        } catch (e) {
          out.push(`R3 ${d.id}: ${String((e as Error).message).split(/[\r\n]/)[0]}`)
        }
      }
      return out
    })
    expect(problems).toEqual([])
  })

  test('TC-FR-AUTH-05-03-E2E: 화면 권한 — 권한 없는 역할은 계정 화면의 취소·회수 동작이 보이지 않고 URL 직접 진입도 막히며, FIELD_WORKER에는 금액 문구가 없다', async ({ browser, page }) => {
    test.setTimeout(300_000)
    const problems: string[] = []
    for (const role of ALL_ROLES) {
      problems.push(...(await eachDriver(browser, page.viewportSize(), ACCOUNT, (p, d) => roleProblems(p, d, role))))
    }
    expect(problems).toEqual([])
  })

  test('TC-FR-AUTH-25-89-E2E: 정정·취소는 사유 입력이 필수이고(없으면 전송 0) 마감 기간 거부는 재오픈 요청 절차를 안내한다 — SCR-FIELD-01·02, PLAN-01·02, WORK-01, COST-01, HARV-01, SALE-02', async ({ browser, page }) => {
    test.setTimeout(600_000)
    const reasons = await eachDriver(browser, page.viewportSize(), CORRECTION_SCREENS, (p, d) => reasonProblems(p, d, d.allow[0]))
    const closed = await eachDriver(browser, page.viewportSize(), CORRECTION_SCREENS, (p, d) => closedProblems(p, d, d.allow[0]))
    expect([...reasons, ...closed]).toEqual([])
  })

  test('TC-FR-AUTH-25-90-E2E: 화면 권한 — 정정·취소 동작은 권한 있는 역할에만 활성, 조회 역할은 숨김 또는 사유와 함께 비활성, 권한 없는 역할은 직접 URL도 막히고 FIELD_WORKER에는 금액 문구가 없다', async ({ browser, page }) => {
    test.setTimeout(900_000)
    const problems: string[] = []
    for (const role of ALL_ROLES) {
      problems.push(...(await eachDriver(browser, page.viewportSize(), CORRECTION_SCREENS, (p, d) => roleProblems(p, d, role))))
    }
    expect(problems).toEqual([])
  })
})
