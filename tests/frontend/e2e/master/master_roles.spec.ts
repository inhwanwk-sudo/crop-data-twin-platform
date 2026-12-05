// @trace FR-MASTER-01 FR-MASTER-02 FR-MASTER-03 FR-MASTER-04 FR-MASTER-05 FR-MASTER-06 FR-MASTER-07 FR-MASTER-08 FR-MASTER-09 FR-MASTER-10
// ROLE cases of the master-data screens (ADR-0057/0061/0166/0167, DDL 18 seed + DDL 23). MOCK MODE (see master_codes.spec.ts).
//  - CODE_MASTER_VIEW (all 7 roles, FIELD_WORKER since ADR-0167) opens SCR-MASTER-01/02/03 read-only;
//  - CODE_MASTER_MANAGE (FARM_OWNER, SYS_ADMIN) alone sees the add/edit/stop buttons (no permission -> hidden, not greyed);
//  - DATA_SOURCE_VIEW excludes FIELD_WORKER: SCR-MASTER-04 is absent from the screen links and the direct URL ends on /forbidden;
//  - nothing on these screens fetches 판매단가·입금액·손익.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import type { RoleCode } from '../menu/support/fakeBackend'
import { ALL_ROLES, CODES_URL, CROPS_URL, MANAGE_ROLES, SOURCES_URL, WORK_CODES_URL, dataRows, openScreen, selectCategory } from './support/helpers'
import { installMasterFake, type MasterFake } from './support/masterFake'

const WRITE_BUTTONS = /(대분류|상세코드|작물|품종|작업코드|소스) 추가|^수정$|사용 중지|사용 종료|사용 금지|작물 수정|품종 수정/

function spyMoney(page: Page): string[] {
  const hits: string[] = []
  page.on('request', (r) => {
    if (/\/api\/v1\/(sales|settlements|profit|payments|cost)/.test(r.url())) hits.push(r.url())
  })
  return hits
}

interface Screen {
  url: string
  /** What a viewer must see. */
  ready: (page: Page) => Promise<void>
  /** Add/edit buttons only a manager sees. */
  manageButtons: string[]
  /** Name of the screen link in the 기준정보 화면 bar (used when this screen is not the first one visited). */
  link: string
  /** Optional preparation before the buttons are looked at (e.g. pick a category). */
  prepare?: (page: Page) => Promise<void>
}

const SCREENS: Record<string, Screen> = {
  codes: {
    url: CODES_URL,
    ready: async (p) => expect(dataRows(p)).toHaveCount(12),
    manageButtons: ['대분류 추가'],
    link: '코드 관리',
  },
  codeDetails: {
    url: CODES_URL,
    ready: async (p) => expect(dataRows(p)).not.toHaveCount(0),
    manageButtons: ['상세코드 추가'],
    link: '코드 관리',
    prepare: async (p) => selectCategory(p, 'CULTIVATION_TYPE'),
  },
  crops: {
    url: CROPS_URL,
    ready: async (p) => expect(dataRows(p)).toHaveCount(5),
    manageButtons: ['작물 추가'],
    link: '작물·품종',
  },
  workCodes: {
    url: WORK_CODES_URL,
    ready: async (p) => expect(dataRows(p)).toHaveCount(2),
    manageButtons: ['작업코드 추가'],
    link: '작업코드',
  },
}

async function viewerSees(page: Page, fake: MasterFake, s: Screen, manager: boolean, first: boolean) {
  if (first) await openScreen(page, s.url)
  else await page.getByRole('navigation', { name: '기준정보 화면' }).getByRole('link', { name: s.link, exact: true }).click()
  await expect(page).toHaveURL(new RegExp(`${s.url}$`))
  await s.ready(page)
  await s.prepare?.(page)
  for (const b of s.manageButtons) {
    if (manager) await expect(page.getByRole('button', { name: b })).toBeEnabled()
    else await expect(page.getByRole('button', { name: b })).toHaveCount(0)
  }
  if (!manager) {
    await expect(page.getByText('조회 전용').first()).toBeVisible() // tells the viewer why no buttons are there
    await page.locator('table.master-table tbody tr').first().getByRole('button').click()
    await expect(page.getByRole('button', { name: WRITE_BUTTONS })).toHaveCount(0)
    expect(fake.writes).toEqual([])
  }
}

function roleCase(tc: string, title: string, screens: Array<keyof typeof SCREENS>, roles: RoleCode[] = ALL_ROLES) {
  for (const role of roles) {
    const manager = MANAGE_ROLES.includes(role)
    test(`${tc}-E2E: 화면 권한 — ${title}: ${role}는 ${manager ? '추가·수정 버튼이 보인다' : '조회만 가능하고 쓰기 버튼은 숨겨진다'}`, async ({ page }) => {
      test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
      const money = spyMoney(page)
      const fake = await installMasterFake(page, { role })
      for (const [i, key] of screens.entries()) await viewerSees(page, fake, SCREENS[key], manager, i === 0)
      expect(money).toEqual([])
      expect(await seriousA11yViolations(page)).toEqual([])
    })
  }
}

test.describe('ROLE: SCR-MASTER-01/02/03 (CODE_MASTER_VIEW / CODE_MASTER_MANAGE)', () => {
  roleCase('TC-FR-MASTER-01-21', 'SCR-MASTER-01·03', ['codes', 'workCodes'])
  roleCase('TC-FR-MASTER-02-12', 'SCR-MASTER-02 작물·품종', ['crops'])
  roleCase('TC-FR-MASTER-04-05', '변경 이력(상세코드)', ['codeDetails'])
  roleCase('TC-FR-MASTER-05-05', '상세코드 불변 식별자·표시명', ['codeDetails'])
  roleCase('TC-FR-MASTER-06-05', '대분류-상세코드 구조', ['codes'])
  roleCase('TC-FR-MASTER-07-10', '대분류 값 목록', ['codes'])
  roleCase('TC-FR-MASTER-08-05', '생육단계·비용항목 코드', ['codeDetails'])
  roleCase('TC-FR-MASTER-09-14', '확장 작물 코드', ['crops'])
  roleCase('TC-FR-MASTER-10-05', '재배방식 코드(잠정)', ['codeDetails'])
})

test.describe('ROLE: SCR-MASTER-04 (DATA_SOURCE_VIEW / DATA_SOURCE_MANAGE)', () => {
  for (const role of ALL_ROLES) {
    const manager = MANAGE_ROLES.includes(role)
    const denied = role === 'FIELD_WORKER'
    test(`TC-FR-MASTER-03-06-E2E: 화면 권한 — SCR-MASTER-04: ${role}는 ${denied ? '화면·링크가 없고 URL 직접 진입도 차단된다' : manager ? '소스 추가 버튼이 보인다' : '목록만 조회한다'}`, async ({ page }) => {
      const money = spyMoney(page)
      const fake = await installMasterFake(page, { role })
      await openScreen(page, SOURCES_URL)
      if (denied) {
        await expect(page).toHaveURL(/\/forbidden/)
        await expect(page.getByRole('heading', { level: 1, name: '접근 권한이 없습니다' })).toBeVisible()
        await expect(page.getByRole('button', { name: WRITE_BUTTONS })).toHaveCount(0)
        expect(fake.calls).toEqual([]) // not even the list is requested
        // The other master screens do not offer a link to it either.
        await page.goto(CODES_URL) // full reload: log in again through the redirect
        await page.getByLabel('사용자 ID').fill('farmer01')
        await page.getByLabel('비밀번호', { exact: true }).fill('password1')
        await page.getByRole('button', { name: '로그인' }).click()
        await expect(page.getByRole('navigation', { name: '기준정보 화면' })).toBeVisible()
        await expect(page.getByRole('navigation', { name: '기준정보 화면' }).getByRole('link', { name: '외부데이터 소스' })).toHaveCount(0)
      } else {
        await expect(page).toHaveURL(new RegExp(`${SOURCES_URL}$`))
        await expect(dataRows(page)).toHaveCount(3)
        const add = page.getByRole('button', { name: '소스 추가' })
        if (manager) await expect(add).toBeEnabled()
        else {
          await expect(add).toHaveCount(0)
          await expect(page.getByText('조회 전용').first()).toBeVisible()
          await dataRows(page).first().getByRole('button').click()
          await expect(page.getByRole('button', { name: WRITE_BUTTONS })).toHaveCount(0)
          expect(fake.writes).toEqual([])
        }
      }
      expect(money).toEqual([])
      expect(await seriousA11yViolations(page)).toEqual([])
    })
  }
})
