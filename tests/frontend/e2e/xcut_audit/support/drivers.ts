// WO-502 audit drivers: one entry per correction / cancel / end action that exists on a built screen. Each driver reuses the feature's own
// fake backend and the selectors its own spec already proves (accessible names are the contract). The role sets come from the DDL 18 seed
// (Permission map v1.12) via rolesWith(); mayAct marks rights that depend on row ownership.
import { expect, type Page } from '@playwright/test'
import { login } from '../../menu/support/helpers'
import { ALL_ROLES, rolesWith, type Driver, type RoleCode } from './engine'
import { C1 as COST_C1, R_MANUAL } from '../../cost/support/fakeCost'
import { detail as costDetail, enter as costEnter, pickCycle as costPick, rowOf as costRow } from '../../cost/support/helpers'
import { F_A02, installFakeField } from '../../field/support/fakeField'
import { C1 as PLAN_C1, P1 as PLAN_P1, installFakePlan } from '../../work_plan/support/fakePlan'
import { installFakeWorkLog } from '../../work_log_admin/support/fakeWorkLog'
import { C1 as HARV_C1 } from '../../harvest/support/fakeHarvest'
import { enter as harvestEnter, pickCycle as harvestPick, roleRegion as harvestRegion } from '../../harvest/support/helpers'
import { C1 as SALE_C1, installFakeSales } from '../../sales/support/fakeSales'
import { installFakeSettle, ST_EMPTY, ST_PART } from '../../settlement/support/fakeSettle'
import { enter as disasterEnter, detail as disasterDetail, listReady as disasterReady, openRow as disasterRow, region as disasterRegion } from '../../disaster/support/helpers'
import { C1 as DIS_C1 } from '../../disaster/support/fakeDisaster'
import { enter as growthEnter, listReady as growthReady, openRow as growthRow, region as growthRegion } from '../../growth/support/helpers'
import { enter as pestEnter, listReady as pestReady, openRow as pestRow, roleRegion as pestRegion } from '../../pest/support/helpers'
import { enter as qualityEnter, openTest, pickCycle as qualityPick, qualityReady, region as qualityRegion, testDetail, testRow } from '../../quality/support/helpers'
import { C1 as STORE_C1 } from '../../storage/support/fakeStorage'
import { enter as storageEnter, entryForm, listReady as storageReady, lotRow } from '../../storage/support/helpers'
import { installFakeInvitation, inv, newStore } from '../../invitation/support/fakeInvitation'
import { installFakeFarmBusiness } from '../../farm_business/support/fakeFarmBusiness'
import { detail as accountDetail, openAccounts, openTab, selectFarm } from '../../farm_business/support/helpers'
import { installFakeLabor } from '../../labor/support/fakeLabor'
import { dialog as riskDialog, detail as riskDetail, enter as riskEnter, listReady as riskReady, openRow as riskRow } from '../../market_risk/support/helpers'

const esc = (t: string) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
const region = (page: Page, name: string) => page.getByRole('region', { name })
const except = (list: RoleCode[], ...out: RoleCode[]) => list.filter((r) => !out.includes(r))
const rest = (...groups: RoleCode[][]) => ALL_ROLES.filter((r) => !groups.some((g) => g.includes(r)))

/** Generic split: allow = write holders, viewOnly = view holders that cannot write, blocked = everyone else. */
function roles(view: string, write: string, over: { allow?: RoleCode[]; mayAct?: RoleCode[]; viewOnly?: RoleCode[] } = {}) {
  const may = over.mayAct ?? []
  const allow = over.allow ?? except(rolesWith(write), ...may)
  const viewOnly = over.viewOnly ?? except(rolesWith(view), ...allow, ...may)
  return { allow, viewOnly, blocked: rest(allow, viewOnly, may), mayAct: may }
}

const readyAs = async (page: Page, role: RoleCode, url: string, installer: (p: Page) => Promise<unknown>) => {
  await installer(page)
  await login(page, url)
}

// ---- SCR-COST-01 -------------------------------------------------------------------------------------------------------------------------
const costOpen = async (page: Page) => {
  await costPick(page, COST_C1)
  await costRow(page, /기타비용.*수기.*경영원가.*100,000원/).getByRole('button').first().click()
  await expect(costDetail(page)).toBeVisible()
}
const costCommon = {
  scr: ['SCR-COST-01'],
  ...roles('COST_VIEW', 'COST_CREATE'),
  urlRe: /\/cost$/,
  goto: async (page: Page, role: RoleCode) => {
    await costEnter(page, role, { url: '/cost' })
  },
  select: costOpen,
  prep: true,
  money: true,
}
export const costCancel: Driver = {
  ...costCommon,
  id: 'COST-CANCEL',
  action: '비용 취소',
  kind: 'cancel',
  probe: async (page) => costDetail(page).getByRole('button', { name: '비용 취소', exact: true }),
  reasonLabel: '취소 사유',
  submit: '취소 확정',
  request: { method: 'POST', path: new RegExp(`^/cost-logs/${R_MANUAL}/cancel$`) },
  afterMode: 'toggle',
  after: async (page) => {
    await expect(costRow(page, /기타비용.*수기.*100,000원/)).toHaveCount(0)
    await page.getByLabel('취소된 비용 포함').check()
    await page.getByRole('button', { name: '조회', exact: true }).click()
    await expect(costRow(page, /기타비용.*수기.*100,000원.*취소/)).toHaveCount(1)
  },
}
export const costCorrect: Driver = {
  ...costCommon,
  id: 'COST-CORRECT',
  action: '비용 수정(정정)',
  kind: 'correct',
  probe: async (page) => costDetail(page).getByRole('button', { name: '수정', exact: true }),
  prepare: async (page) => {
    await page.getByRole('form', { name: '비용 정정' }).getByLabel('금액(원)').fill('110000')
  },
  reasonLabel: '정정 사유',
  submit: '정정 저장',
  request: { method: 'PATCH', path: new RegExp(`^/cost-logs/${R_MANUAL}$`) },
  afterMode: 'stays',
  after: async (page) => {
    await expect(costRow(page, /기타비용.*수기.*110,000원/)).toHaveCount(1)
  },
}

// ---- SCR-FIELD-01 / SCR-FIELD-02 -------------------------------------------------------------------------------------------------------------
const fieldRoles = roles('FIELD_VIEW', 'FIELD_UPDATE')
async function fieldGoto(page: Page, role: RoleCode, url = '/fields') {
  await installFakeField(page, { role })
  await login(page, url)
}
const fieldDetail = (page: Page) => region(page, '필지 상세')
async function selectField(page: Page, name: string) {
  await page.getByRole('row', { name: new RegExp(esc(name)) }).getByRole('button', { name, exact: true }).click()
  await expect(fieldDetail(page).getByRole('heading', { level: 2, name })).toBeVisible()
}
export const fieldEnd: Driver = {
  id: 'FIELD-END',
  closable: false, // monthly close locks work/usage/cost/sales/settlement/payments (ADR-0069/0070/0073), never fields, plots, leases, invitations or roles
  scr: ['SCR-FIELD-01'],
  action: '사용 종료',
  kind: 'end',
  ...fieldRoles,
  urlRe: /\/fields$/,
  goto: (p, r) => fieldGoto(p, r),
  select: (p) => selectField(p, '뒷밭'),
  probe: async (p) => fieldDetail(p).getByRole('button', { name: '사용 종료', exact: true }),
  reasonLabel: '사용 종료 사유',
  submit: '사용 종료 확정',
  request: { method: 'POST', path: /^\/fields\/[^/]+\/cancel$/ },
  afterMode: 'toggle',
  after: async (page) => {
    await expect(page.getByRole('row', { name: /뒷밭/ })).toHaveCount(0)
    await page.getByLabel('취소 포함').check()
    await page.getByRole('button', { name: '조회', exact: true }).click()
    await expect(page.getByRole('row', { name: /뒷밭/ })).toContainText('사용 종료')
  },
}
export const fieldEdit: Driver = {
  id: 'FIELD-CORRECT',
  closable: false,
  scr: ['SCR-FIELD-01'],
  action: '필지 수정',
  kind: 'correct',
  ...fieldRoles,
  urlRe: /\/fields$/,
  goto: (p, r) => fieldGoto(p, r),
  select: (p) => selectField(p, '앞논'),
  probe: async (p) => fieldDetail(p).getByRole('button', { name: '수정', exact: true }),
  prepare: async (p) => {
    await p.getByLabel('필지명', { exact: true }).fill('앞논(감사)')
  },
  reasonLabel: '변경 사유',
  submit: '저장',
  request: { method: 'PATCH', path: /^\/fields\/[^/]+$/ },
  afterMode: 'stays',
  after: async (p) => {
    await expect(p.getByRole('row', { name: /앞논\(감사\)/ })).toBeVisible()
  },
}
export const plotCancel: Driver = {
  id: 'PLOT-CANCEL',
  closable: false,
  scr: ['SCR-FIELD-01'],
  action: '구획 취소',
  kind: 'cancel',
  ...roles('FIELD_VIEW', 'FIELD_CREATE'),
  urlRe: /\/fields$/,
  goto: (p, r) => fieldGoto(p, r),
  select: (p) => selectField(p, '앞논'),
  probe: async (p) => region(p, '재배구획').getByRole('button', { name: '구획 B 취소', exact: true }),
  reasonLabel: '구획 취소 사유',
  submit: '구획 취소 확정',
  request: { method: 'POST', path: /^\/plots\/[^/]+\/cancel$/ },
  afterMode: 'hidden',
}
export const leaseCancel: Driver = {
  id: 'LEASE-CANCEL',
  closable: false,
  scr: ['SCR-FIELD-02'],
  action: '계약 취소',
  kind: 'cancel',
  ...roles('FIELD_LEASE_MANAGE', 'FIELD_LEASE_MANAGE', { viewOnly: [] }),
  urlRe: /\/fields\/[^/]+\/leases$/,
  goto: (p, r) => fieldGoto(p, r, `/fields/${F_A02}/leases`),
  select: async (p) => {
    await p.getByRole('row', { name: /2028-03-31/ }).getByRole('button', { name: '김임대' }).click()
    await expect(region(p, '계약 상세')).toBeVisible()
  },
  probe: async (p) => region(p, '계약 상세').getByRole('button', { name: '계약 취소', exact: true }),
  reasonLabel: '계약 취소 사유',
  submit: '계약 취소 확정',
  request: { method: 'POST', path: /^\/lease-contracts\/[^/]+\/cancel$/ },
  afterMode: 'toggle',
  after: async (p) => {
    await expect(p.getByRole('row', { name: /2028-03-31/ })).toHaveCount(0)
    await p.getByLabel('취소 포함').check()
    await expect(p.getByRole('row', { name: /2028-03-31/ })).toContainText('취소됨')
  },
}
export const leaseEdit: Driver = {
  ...leaseCancel,
  id: 'LEASE-CORRECT',
  action: '계약 수정',
  kind: 'correct',
  probe: async (p) => region(p, '계약 상세').getByRole('button', { name: '계약 수정', exact: true }),
  prepare: async (p) => {
    await p.getByLabel('계약종료일').fill('2031-03-31')
  },
  reasonLabel: '변경 사유',
  submit: '저장',
  request: { method: 'PATCH', path: /^\/lease-contracts\/[^/]+$/ },
  afterMode: 'stays',
  after: async (p) => {
    await expect(p.getByRole('row', { name: /2031-03-31/ })).toBeVisible()
  },
}

// ---- SCR-PLAN-01 ------------------------------------------------------------------------------------------------------------------------
const planDetail = (page: Page) => region(page, '작업계획 상세')
export const planCancel: Driver = {
  id: 'PLAN-CANCEL',
  scr: ['SCR-PLAN-01'],
  action: '계획 취소',
  kind: 'cancel',
  ...roles('WORK_PLAN_VIEW', 'WORK_PLAN_UPDATE'),
  urlRe: /\/work-plans$/,
  goto: (p, r) => readyAs(p, r, '/work-plans', (x) => installFakePlan(x, { role: r })),
  select: async (p) => {
    await p.getByLabel('작형', { exact: true }).selectOption(PLAN_C1)
    await p.getByRole('button', { name: '조회' }).click()
    await region(p, '작업계획 목록').getByRole('button', { name: '보식', exact: true }).click()
    await expect(planDetail(p).getByRole('heading', { level: 2, name: '보식' })).toBeVisible()
  },
  probe: async (p) => planDetail(p).getByRole('button', { name: '계획 취소', exact: true }),
  reasonLabel: '취소 사유',
  submit: '계획 취소 확정',
  request: { method: 'POST', path: /^\/work-plans\/[^/]+\/cancel$/ },
  afterMode: 'toggle',
  after: async (p) => {
    await expect(region(p, '작업계획 목록').getByRole('button', { name: '보식', exact: true })).toHaveCount(0)
    await p.getByLabel('상태', { exact: true }).selectOption({ label: '취소' })
    await p.getByRole('button', { name: '조회' }).click()
    await expect(region(p, '작업계획 목록').getByRole('button', { name: '보식', exact: true })).toBeVisible()
  },
}

export const planEdit: Driver = {
  id: 'PLAN-EDIT',
  scr: ['SCR-PLAN-02'],
  action: '일정 변경 저장',
  kind: 'correct',
  allow: rolesWith('WORK_PLAN_UPDATE'),
  viewOnly: [],
  blocked: rest(rolesWith('WORK_PLAN_UPDATE')),
  urlRe: /\/work-plans\/[^/]+\/edit$/,
  goto: (p, r) => readyAs(p, r, `/work-plans/${PLAN_P1}/edit?crop_cycle_id=${PLAN_C1}`, (x) => installFakePlan(x, { role: r })),
  select: async (p) => {
    await expect(p.getByRole('heading', { level: 1, name: '작업계획 수정(일정 변경)' })).toBeVisible()
  },
  noOpen: true,
  probe: async (p) => p.getByRole('button', { name: '일정 변경 저장', exact: true }),
  prepare: async (p) => {
    await p.getByLabel('예정일').fill('2027-05-14')
  },
  reasonLabel: '변경 사유',
  submit: '일정 변경 저장',
  request: { method: 'PATCH', path: /^\/work-plans\/[^/]+$/ },
  afterMode: 'stays',
}

// ---- SCR-WORK-01 ------------------------------------------------------------------------------------------------------------------------
const workPanel = (page: Page) => region(page, '작업일지 상세')
const workRoles = roles('WORK_LOG_VIEW', 'WORK_PLAN_UPDATE')
const workCommon = {
  scr: ['SCR-WORK-01'],
  ...workRoles,
  urlRe: /\/work-logs$/,
  goto: (p: Page, r: RoleCode) => readyAs(p, r, '/work-logs', (x) => installFakeWorkLog(x, { role: r })),
  select: async (p: Page) => {
    await region(p, '작업일지 목록').getByRole('button', { name: '파종', exact: true }).click()
    await expect(workPanel(p)).toBeVisible()
  },
}
export const workCancel: Driver = {
  ...workCommon,
  id: 'WORK-CANCEL',
  action: '기록 취소',
  kind: 'cancel',
  probe: async (p) => workPanel(p).getByRole('button', { name: '기록 취소', exact: true }),
  reasonLabel: '취소 사유',
  submit: '기록 취소 확정',
  request: { method: 'POST', path: /^\/work-logs\/[^/]+\/cancel$/ },
  reasonKey: 'reason',
  afterMode: 'toggle',
  after: async (p) => {
    await expect(workPanel(p)).toContainText('취소됨')
    await expect(region(p, '작업일지 목록').getByRole('button', { name: '파종', exact: true })).toHaveCount(0)
    await p.getByRole('form', { name: '작업일지 조회 조건' }).getByLabel('취소 포함').check()
    await p.getByRole('button', { name: '조회', exact: true }).click()
    await expect(region(p, '작업일지 목록').getByRole('row').filter({ has: p.getByRole('button', { name: '파종', exact: true }) })).toContainText('취소됨')
  },
}
export const workCorrect: Driver = {
  ...workCommon,
  id: 'WORK-CORRECT',
  action: '작업일지 정정',
  kind: 'correct',
  probe: async (p) => workPanel(p).getByRole('button', { name: '정정', exact: true }),
  prepare: async (p) => {
    await p.getByRole('form', { name: '작업일지 정정' }).getByLabel('작업내용').fill('못자리 파종 (감사 정정)')
  },
  reasonLabel: '정정 사유',
  submit: '정정 저장',
  request: { method: 'PATCH', path: /^\/work-logs\/[^/]+$/ },
  // WO-501 contract note: the work-log PATCH reads `reason` and `change_reason` (backend/app/modules/work_log_edit/schemas.py); the screen sends `reason`.
  afterMode: 'stays',
}

// ---- SCR-HARV-01 ------------------------------------------------------------------------------------------------------------------------
const harvDetail = (page: Page) => harvestRegion(page, '수확 기록 상세')
const harvCommon = {
  scr: ['SCR-HARV-01'],
  ...roles('HARVEST_VIEW', 'HARVEST_CREATE', { mayAct: ['FIELD_WORKER'] }),
  urlRe: /\/harvest$/,
  goto: async (p: Page, r: RoleCode) => {
    await harvestEnter(p, '/harvest', r)
  },
  select: async (p: Page) => {
    await harvestPick(p, HARV_C1)
    await harvestRegion(p, '수확 기록').getByRole('button', { name: '2027-10-18', exact: true }).click()
    await expect(harvDetail(p)).toBeVisible()
  },
}
export const harvestCancel: Driver = {
  ...harvCommon,
  id: 'HARVEST-CANCEL',
  action: '수확 취소',
  kind: 'cancel',
  probe: async (p) => harvDetail(p).getByRole('button', { name: '수확 취소', exact: true }),
  reasonLabel: '취소 사유',
  submit: '취소 확정',
  request: { method: 'POST', path: /^\/harvest-logs\/[^/]+\/cancel$/ },
  afterMode: 'stays',
  after: async (p) => {
    await expect(harvestRegion(p, '수확 기록').getByRole('row', { name: /2027-10-18/ })).toContainText('취소됨')
  },
}
export const harvestCorrect: Driver = {
  ...harvCommon,
  id: 'HARVEST-CORRECT',
  action: '수확 정정',
  kind: 'correct',
  probe: async (p) => harvDetail(p).getByRole('button', { name: '수정', exact: true }),
  prepare: async (p) => {
    await p.getByRole('form', { name: '수확 정정' }).getByLabel('원물수확량', { exact: true }).fill('4800')
  },
  reasonLabel: '정정 사유',
  submit: '정정 저장',
  request: { method: 'PATCH', path: /^\/harvest-logs\/[^/]+$/ },
  afterMode: 'stays',
}

// ---- SCR-SALE-02 -------------------------------------------------------------------------------------------------------------------------
const saleList = (page: Page) => region(page, '판매 목록')
const saleDetail = (page: Page) => region(page, '판매 상세')
export const saleCancel: Driver = {
  id: 'SALE-CANCEL',
  scr: ['SCR-SALE-02'],
  action: '판매 취소',
  kind: 'cancel',
  allow: ['FARM_OWNER'],
  viewOnly: [],
  blocked: ['FIELD_WORKER', 'CONSULTANT', 'SYS_ADMIN'],
  mayAct: ['FARM_MANAGER', 'SALES_MANAGER', 'ACCOUNT_MANAGER'],
  urlRe: /\/sales$/,
  goto: (p, r) => readyAs(p, r, '/sales', (x) => installFakeSales(x, { role: r })),
  select: async (p) => {
    await p.getByLabel('작형', { exact: true }).selectOption(SALE_C1)
    await expect(saleList(p).getByRole('row').nth(1)).toBeVisible()
    await saleList(p).getByRole('button', { name: '목포공판장', exact: true }).click()
    await expect(saleDetail(p).getByRole('heading', { level: 2, name: '목포공판장' })).toBeVisible()
  },
  probe: async (p) => saleDetail(p).getByRole('button', { name: '판매 취소', exact: true }),
  reasonLabel: '취소 사유',
  submit: '판매 취소 실행',
  request: { method: 'POST', path: /^\/sales-logs\/[^/]+\/cancel$/ },
  afterMode: 'stays',
  after: async (p) => {
    await expect(saleList(p).getByRole('row', { name: /목포공판장/ })).toContainText('취소')
  },
  prep: true,
  money: true,
}

// ---- SCR-SETTLE-01 / SCR-SETTLE-02 ---------------------------------------------------------------------------------------------------------
const settleDetail = (page: Page) => region(page, '정산 상세')
export const settlementCancel: Driver = {
  id: 'SETTLEMENT-CANCEL',
  scr: ['SCR-SETTLE-01'],
  action: '정산 취소',
  kind: 'cancel',
  allow: ['FARM_OWNER'], // SETTLEMENT_CANCEL = FARM_OWNER only (ADR-0054); the account manager confirms but does not cancel
  viewOnly: ['ACCOUNT_MANAGER'],
  blocked: ['FARM_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'CONSULTANT', 'SYS_ADMIN'],
  urlRe: /\/settlements(\?.*)?$/,
  goto: (p, r) => readyAs(p, r, `/settlements?settlement_id=${ST_EMPTY}`, (x) => installFakeSettle(x, { role: r })),
  select: async (p) => {
    await expect(settleDetail(p)).toContainText('확정')
  },
  probe: async (p) => settleDetail(p).getByRole('button', { name: '정산 취소', exact: true }),
  reasonLabel: '취소 사유',
  submit: '정산 취소 실행',
  request: { method: 'POST', path: /^\/settlements\/[^/]+\/cancel$/ },
  afterMode: 'stays',
  after: async (p) => {
    await expect(settleDetail(p)).toContainText('취소')
    await expect(settleDetail(p).getByRole('button', { name: '정산 취소', exact: true })).toHaveCount(0)
  },
  prep: true,
  money: true,
}
export const paymentCancel: Driver = {
  id: 'PAYMENT-CANCEL',
  scr: ['SCR-SETTLE-02'],
  action: '입금 취소',
  kind: 'cancel',
  allow: ['ACCOUNT_MANAGER', 'FARM_OWNER'],
  viewOnly: [],
  blocked: ['FARM_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'CONSULTANT', 'SYS_ADMIN'],
  urlRe: /\/settlements\/payments(\?.*)?$/,
  goto: (p, r) => readyAs(p, r, `/settlements/payments?settlement_id=${ST_PART}`, (x) => installFakeSettle(x, { role: r })),
  select: async (p) => {
    await expect(region(p, '입금 이력')).toBeVisible()
  },
  probe: async (p) => {
    const row = region(p, '입금 이력').getByRole('row', { name: /계좌이체/ })
    await row.getByRole('button', { name: '더보기' }).click()
    return row.getByRole('button', { name: '입금 취소', exact: true })
  },
  reasonLabel: '취소 사유',
  submit: '입금 취소 실행',
  request: { method: 'POST', path: /^\/payments\/[^/]+\/cancel$/ },
  afterMode: 'stays',
  after: async (p) => {
    await expect(region(p, '입금 이력').getByRole('row', { name: /600,000/ })).toContainText('취소')
  },
  prep: true,
  money: true,
}

// ---- Extended screens ---------------------------------------------------------------------------------------------------------------------
export const disasterCancel: Driver = {
  id: 'DISASTER-CANCEL',
  scr: ['SCR-DISASTER-01'],
  action: '재해 기록 취소',
  kind: 'cancel',
  ...roles('DISASTER_VIEW', 'DISASTER_CREATE', { mayAct: ['FIELD_WORKER'] }),
  urlRe: /\/disaster$/,
  goto: async (p, r) => {
    await disasterEnter(p, '/disaster', r)
  },
  select: async (p) => {
    await disasterReady(p)
    await p.getByLabel('작형', { exact: true }).selectOption(DIS_C1)
    await p.getByRole('button', { name: '조회' }).click()
    await disasterRow(p, '2027-08-01')
  },
  probe: async (p) => disasterDetail(p).getByRole('button', { name: '재해 기록 취소', exact: true }),
  reasonLabel: '취소 사유',
  submit: '취소 확정',
  request: { method: 'POST', path: /^\/disaster-logs\/[^/]+\/cancel$/ },
  afterMode: 'stays',
  after: async (p) => {
    await expect(disasterRegion(p, '재해 기록').getByRole('row', { name: /2027-08-01/ })).toContainText('취소됨')
  },
  money: true,
}
export const growthCancel: Driver = {
  id: 'GROWTH-CANCEL',
  scr: ['SCR-GROW-01'],
  action: '생육조사 취소',
  kind: 'cancel',
  ...roles('GROWTH_VIEW', 'GROWTH_CREATE', { allow: ['FARM_OWNER', 'FARM_MANAGER'], viewOnly: ['CONSULTANT'] }),
  blocked: ['FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'SYS_ADMIN'],
  urlRe: /\/growth$/,
  goto: async (p, r) => {
    await growthEnter(p, '/growth', r)
  },
  select: async (p) => {
    await growthReady(p)
    await growthRow(p, '2027-10-05')
  },
  probe: async (p) => growthRegion(p, '생육조사 상세').getByRole('button', { name: '생육조사 취소', exact: true }),
  reasonLabel: '취소 사유',
  submit: '취소 확정',
  request: { method: 'POST', path: /^\/growth-observations\/[^/]+\/cancel$/ },
  afterMode: 'stays',
  after: async (p) => {
    await expect(growthRegion(p, '생육조사 기록').getByRole('row', { name: /2027-10-05/ })).toContainText('취소됨')
  },
}
export const growthCorrect: Driver = {
  ...growthCancel,
  id: 'GROWTH-CORRECT',
  action: '생육조사 정정',
  kind: 'correct',
  select: async (p) => {
    await growthReady(p)
    await growthRow(p, '2027-07-10')
  },
  probe: async (p) => growthRegion(p, '생육조사 상세').getByRole('button', { name: '정정', exact: true }),
  prepare: async (p) => {
    await p.getByRole('form', { name: '생육조사 정정' }).getByLabel('초장(cm)').fill('50')
  },
  reasonLabel: '정정 사유',
  submit: '정정 저장',
  request: { method: 'PATCH', path: /^\/growth-observations\/[^/]+$/ },
  afterMode: 'stays',
  after: undefined,
}
export const pestCancel: Driver = {
  id: 'PEST-CANCEL',
  scr: ['SCR-PEST-01'],
  action: '병해충 기록 취소',
  kind: 'cancel',
  ...roles('PEST_DISEASE_VIEW', 'PEST_DISEASE_CREATE', { allow: ['FARM_OWNER', 'FARM_MANAGER'], viewOnly: ['CONSULTANT'] }),
  blocked: ['FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'SYS_ADMIN'],
  urlRe: /\/pest$/,
  goto: async (p, r) => {
    await pestEnter(p, '/pest', r)
  },
  select: async (p) => {
    await pestReady(p)
    await pestRow(p, '2027-10-14')
  },
  probe: async (p) => pestRegion(p, '병해충 상세').getByRole('button', { name: '병해충 기록 취소', exact: true }),
  reasonLabel: '취소 사유',
  submit: '취소 확정',
  request: { method: 'POST', path: /^\/pest-logs\/[^/]+\/cancel$/ },
  afterMode: 'stays',
  after: async (p) => {
    await expect(pestRegion(p, '병해충 발생 기록').getByRole('row', { name: /2027-10-14/ })).toContainText('취소됨')
  },
}
export const qualityCancel: Driver = {
  id: 'QUALITY-CANCEL',
  scr: ['SCR-QUAL-01'],
  action: '품질검사 취소',
  kind: 'cancel',
  ...roles('QUALITY_VIEW', 'QUALITY_CREATE'),
  urlRe: /\/quality$/,
  goto: async (p, r) => {
    await qualityEnter(p, '/quality', r)
  },
  select: async (p) => {
    await qualityReady(p)
    await qualityPick(p)
    await openTest(p, '2027-09-25')
  },
  probe: async (p) => testDetail(p).getByRole('button', { name: '품질검사 취소', exact: true }),
  reasonLabel: '취소 사유',
  submit: '취소 확정',
  request: { method: 'POST', path: /^\/quality-tests\/[^/]+\/cancel$/ },
  afterMode: 'stays',
  after: async (p) => {
    await expect(testRow(p, '2027-09-25')).toContainText('취소됨')
  },
  money: true,
}
export const storageLotCancel: Driver = {
  id: 'STORAGE-LOT-CANCEL',
  scr: ['SCR-STORE-01'],
  action: '저장 로트 취소',
  kind: 'cancel',
  ...roles('STORAGE_VIEW', 'STORAGE_CREATE', { allow: ['FARM_OWNER', 'FARM_MANAGER'], mayAct: ['FIELD_WORKER'] }),
  urlRe: /\/storage(\?.*)?$/,
  goto: async (p, r) => {
    await storageEnter(p, `/storage?cycle=${STORE_C1}`, r)
  },
  // a lot with only its INBOUND event is the one the server cancels (LOT-A has other events and answers 409): register L-NEW first
  select: async (p) => {
    await storageReady(p)
    await entryForm(p).getByLabel('로트코드', { exact: true }).fill('L-NEW')
    await entryForm(p).getByLabel('입고량(kg)', { exact: true }).fill('100')
    await entryForm(p).getByRole('button', { name: '입고 등록', exact: true }).click()
    await expect(lotRow(p, 'L-NEW')).toBeVisible()
  },
  probe: async (p) => lotRow(p, 'L-NEW').getByRole('button', { name: '저장 로트 취소', exact: true }),
  roleSelect: async (p) => {
    await storageReady(p)
    await expect(lotRow(p, 'LOT-A')).toBeVisible()
  },
  roleProbe: async (p) => lotRow(p, 'LOT-A').getByRole('button', { name: '저장 로트 취소', exact: true }),
  reasonLabel: '취소 사유',
  submit: '취소 확정',
  request: { method: 'POST', path: /^\/storage-lots\/[^/]+\/cancel$/ },
  afterMode: 'hidden',
  after: async (p) => {
    await expect(lotRow(p, 'L-NEW')).toHaveCount(0)
  },
  closable: true,
  money: true,
}
export const riskCancel: Driver = {
  id: 'RISK-CANCEL',
  scr: ['SCR-RISK-01'],
  action: '기록 취소',
  kind: 'cancel',
  ...roles('MARKET_RISK_VIEW', 'MARKET_RISK_CREATE'),
  urlRe: /\/market-risk$/,
  goto: async (p, r) => {
    await riskEnter(p, '/market-risk', r)
  },
  select: async (p) => {
    await riskReady(p)
    await riskRow(p, '2027-10-12')
  },
  probe: async (p) => riskDetail(p).getByRole('button', { name: '기록 취소', exact: true }),
  scope: (p) => riskDialog(p, '시장위험 기록 취소'),
  reasonLabel: '사유',
  submit: '기록 취소',
  request: { method: 'POST', path: /^\/market-risks\/[^/]+\/cancel$/ },
  afterMode: 'hidden',
  money: true,
}

// ---- SCR-ACCOUNT-03 / SCR-ACCOUNT-01 (FR-AUTH-05: 계정 화면은 삭제 대신 취소·회수) ---------------------------------------------------------
const invDetail = (page: Page) => region(page, '초대 상세')
export const invitationCancel: Driver = {
  id: 'INVITATION-CANCEL',
  closable: false,
  scr: ['SCR-ACCOUNT-03'],
  action: '초대 취소',
  kind: 'cancel',
  allow: rolesWith('ACCOUNT_INVITE'),
  viewOnly: [],
  blocked: rest(rolesWith('ACCOUNT_INVITE')),
  urlRe: /\/account\/invitations$/,
  goto: (p, r) => readyAs(p, r, '/account/invitations', (x) => installFakeInvitation(x, { store: newStore([inv({ invited_phone_number: '010-****-7001' })]), role: r })),
  select: async (p) => {
    await p.getByRole('row').filter({ hasText: '010-****-7001' }).getByRole('button', { name: '010-****-7001' }).click()
    await expect(invDetail(p)).toBeVisible()
  },
  probe: async (p) => invDetail(p).getByRole('button', { name: '초대 취소', exact: true }),
  reasonLabel: '취소 사유',
  submit: '초대 취소 확정',
  request: { method: 'POST', path: /^\/invitations\/[^/]+\/cancel$/ },
  afterMode: 'stays',
  after: async (p) => {
    await expect(p.getByRole('row').filter({ hasText: '010-****-7001' })).toContainText('초대 취소')
  },
}
const memberLine = (page: Page) => accountDetail(page).getByRole('list', { name: '구성원·역할 목록' }).getByRole('listitem').filter({ hasText: '이구성' })
export const roleRevoke: Driver = {
  id: 'ROLE-REVOKE',
  closable: false,
  scr: ['SCR-ACCOUNT-01', 'SCR-AUTHROLE-01'],
  action: '역할 회수',
  kind: 'revoke',
  allow: ['FARM_OWNER', 'SYS_ADMIN'],
  viewOnly: [],
  // ACCOUNT_MANAGER opens the screen but has no 구성원·역할 tab (AUTH_ROLE_GRANT): covered by account_roles.spec, so no opener assertion here.
  mayAct: ['ACCOUNT_MANAGER'],
  blocked: ['FARM_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'CONSULTANT'],
  urlRe: /\/account\/farm-businesses$/,
  goto: async (p, r) => {
    await installFakeFarmBusiness(p, { role: r, platformAdmin: r === 'SYS_ADMIN' })
    await openAccounts(p)
  },
  select: async (p) => {
    await selectFarm(p)
    await openTab(p, '구성원·역할')
  },
  probe: async (p) => memberLine(p).getByRole('button', { name: '역할 회수' }),
  reasonLabel: '회수 사유',
  submit: '회수 확정',
  request: { method: 'POST', path: /^\/users\/[^/]+\/roles\/[^/]+\/revoke$/ },
  afterMode: 'stays',
  after: async (p) => {
    await expect(memberLine(p)).toContainText('회수됨')
  },
}

export const pestCorrect: Driver = {
  ...pestCancel,
  id: 'PEST-CORRECT',
  action: '병해충 정정',
  kind: 'correct',
  select: async (p) => {
    await pestReady(p)
    await pestRow(p, '2027-10-10')
  },
  probe: async (p) => pestRegion(p, '병해충 상세').getByRole('button', { name: '정정', exact: true }),
  prepare: async (p) => {
    await p.getByRole('form', { name: '병해충 정정' }).getByRole('radio', { name: '높음' }).check({ force: true })
  },
  reasonLabel: '정정 사유',
  submit: '정정 저장',
  request: { method: 'PATCH', path: /^\/pest-logs\/[^/]+$/ },
  afterMode: 'stays',
  after: undefined,
}
export const disasterCorrect: Driver = {
  ...disasterCancel,
  id: 'DISASTER-CORRECT',
  action: '재해 정정',
  kind: 'correct',
  probe: async (p) => disasterDetail(p).getByRole('button', { name: '정정', exact: true }),
  prepare: async (p) => {
    await p.getByRole('form', { name: '재해 정정' }).getByLabel('피해면적(㎡)', { exact: true }).fill('1500')
  },
  reasonLabel: '정정 사유',
  submit: '정정 저장',
  request: { method: 'PATCH', path: /^\/disaster-logs\/[^/]+$/ },
  afterMode: 'stays',
  after: undefined,
}
export const laborEnd: Driver = {
  id: 'LABOR-END',
  closable: false, // a rate version is not a period-locked record
  scr: ['SCR-LABOR-01'],
  action: '적용 종료',
  kind: 'end',
  allow: rolesWith('LABOR_MANAGE'),
  viewOnly: [],
  blocked: rest(rolesWith('LABOR_MANAGE')),
  urlRe: /\/labor$/,
  goto: (p, r) => readyAs(p, r, '/labor', (x) => installFakeLabor(x, { role: r })),
  select: async (p) => {
    await region(p, '표준단가 목록').getByRole('button', { name: '가족 2027-01-01', exact: true }).click()
    await expect(region(p, '표준단가 상세')).toBeVisible()
  },
  probe: async (p) => region(p, '표준단가 상세').getByRole('button', { name: '적용 종료', exact: true }),
  reasonLabel: '종료 사유',
  submit: '적용 종료 확정',
  request: { method: 'POST', path: /^\/labor\/standard-rates\/[^/]+\/end$/ },
  afterMode: 'stays',
  after: async (p) => {
    await expect(region(p, '표준단가 목록').getByRole('row').filter({ has: p.getByRole('button', { name: '가족 2027-01-01', exact: true }) })).toContainText('종료')
  },
}

export const DRIVERS: Driver[] = [
  costCancel, costCorrect, fieldEnd, fieldEdit, plotCancel, leaseCancel, leaseEdit, planCancel, planEdit, workCancel, workCorrect,
  harvestCancel, harvestCorrect, saleCancel, settlementCancel, paymentCancel, disasterCancel, growthCancel, growthCorrect, pestCancel,
  qualityCancel, storageLotCancel, riskCancel, invitationCancel, roleRevoke, pestCorrect, disasterCorrect, laborEnd,
]
