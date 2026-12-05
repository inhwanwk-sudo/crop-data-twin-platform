// @trace FR-AUTH-05 FR-AUTH-25
// WO-502 negative controls: the audit engine must DETECT a violation, otherwise a green audit proves nothing. Each case builds a tiny page (served through the dev server's
// origin, answered by page.route) that breaks exactly one rule and checks that the engine reports it: R1 a 삭제 button, R2 a cancel that is sent without a reason (and one that
// drops the reason from the body), R4 a closed-period answer without the reopen guidance, R5 a role that sees an enabled action it must not have.
import { test, expect, type Page } from '@playwright/test'
import { closedProblems, deleteLabels, reasonProblems, roleProblems, type Driver } from './support/engine'

const HTML = (opts: { deleteLabel?: boolean; sendWithoutReason?: boolean; dropReason?: boolean; closedGuidance?: boolean; closeFormOnError?: boolean }) => `
<main>
  <button id="open" type="button">기록 취소</button>
  ${opts.deleteLabel ? '<button type="button">삭제</button>' : ''}
  <form id="f" hidden>
    <label for="why">취소 사유</label><textarea id="why" aria-required="true"></textarea>
    <button id="go" type="submit">취소 확정</button>
  </form>
  <div id="msg" role="status"></div>
  <div id="err"></div>
</main>
<script>
  const f = document.getElementById('f'); const why = document.getElementById('why')
  document.getElementById('open').onclick = () => { f.hidden = false }
  f.onsubmit = async (e) => {
    e.preventDefault()
    const reason = why.value.trim()
    if (!${opts.sendWithoutReason ? 'true' : 'false'} && reason === '') { why.setAttribute('aria-invalid', 'true'); document.getElementById('err').textContent = '사유를 입력해 주세요.'; return }
    const r = await fetch('/api/v1/things/1/cancel', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(${opts.dropReason ? '{}' : '{ reason }'}) })
    if (r.ok) { document.getElementById('msg').textContent = '취소했습니다' }
    else { ${opts.closeFormOnError ? "f.hidden = true; why.value = ''" : ''}; const b = await r.json(); const a = document.createElement('div'); a.setAttribute('role', 'alert'); a.textContent = ${opts.closedGuidance ? "b.message + ' 재오픈 요청 절차를 따르세요.'" : 'b.message'}; document.body.appendChild(a) }
  }
</script>`

async function mount(page: Page, opts: Parameters<typeof HTML>[0], answer: { status: number; body: unknown } = { status: 200, body: {} }) {
  await page.route('**/api/v1/things/1/cancel', (route) => route.fulfill({ status: answer.status, contentType: 'application/json', body: JSON.stringify(answer.body) }))
  await page.goto('/login')
  await page.setContent(HTML(opts))
}

const driver = (over: Partial<Driver> = {}): Driver => ({
  id: 'SELFTEST',
  scr: ['SCR-TEST'],
  action: '기록 취소',
  kind: 'cancel',
  allow: ['FARM_OWNER'],
  viewOnly: ['CONSULTANT'],
  blocked: [],
  urlRe: /\/login$/,
  goto: async () => undefined,
  select: async () => undefined,
  probe: async (p) => p.getByRole('button', { name: '기록 취소', exact: true }),
  reasonLabel: '취소 사유',
  submit: '취소 확정',
  request: { method: 'POST', path: /^\/things\/1\/cancel$/ },
  afterMode: 'stays',
  ...over,
})

test.describe('WO-502 engine negative controls', () => {
  test('control: a conforming page passes R1/R2 and R4', async ({ page }) => {
    const d = driver({ goto: (p) => mount(p, { closedGuidance: true }) })
    expect(await reasonProblems(page, d, 'FARM_OWNER')).toEqual([])
    expect(await deleteLabels(page)).toEqual([])
    const page2 = await page.context().newPage()
    const d2 = driver({ goto: (p) => mount(p, { closedGuidance: true }, { status: 409, body: { error_code: 'CLOSED_PERIOD', message: '마감된 기간입니다', field_errors: [] } }) })
    expect(await closedProblems(page2, d2, 'FARM_OWNER')).toEqual([])
  })

  test('R1: a 삭제 button is found', async ({ page }) => {
    await mount(page, { deleteLabel: true })
    expect((await deleteLabels(page)).length).toBe(1)
    const problems = await reasonProblems(page, driver({ goto: (p) => mount(p, { deleteLabel: true }) }), 'FARM_OWNER')
    expect(problems.join(' ')).toContain('R1')
  })

  test('R2: a request sent without a reason is reported', async ({ page }) => {
    const problems = await reasonProblems(page, driver({ goto: (p) => mount(p, { sendWithoutReason: true }) }), 'FARM_OWNER')
    expect(problems.join(' ')).toMatch(/R2/)
  })

  test('R2: a request body without the reason is reported', async ({ page }) => {
    const problems = await reasonProblems(page, driver({ goto: (p) => mount(p, { dropReason: true }) }), 'FARM_OWNER')
    expect(problems.join(' ')).toContain('요청 본문에 사유')
  })

  test('R4: a closed-period answer without the reopen guidance is reported', async ({ page }) => {
    const d = driver({ goto: (p) => mount(p, { closedGuidance: false }, { status: 409, body: { error_code: 'CLOSED_PERIOD', message: '마감된 기간입니다', field_errors: [] } }) })
    const problems = await closedProblems(page, d, 'FARM_OWNER')
    expect(problems.join(' ')).toContain('R4')
  })

  test('R5 (WO-439): a closed-period answer that closes the form and loses the typed reason is reported', async ({ page }) => {
    const d = driver({ goto: (p) => mount(p, { closedGuidance: true, closeFormOnError: true }, { status: 409, body: { error_code: 'CLOSED_PERIOD', message: '마감된 기간입니다', field_errors: [] } }) })
    const problems = await closedProblems(page, d, 'FARM_OWNER')
    expect(problems.join(' ')).toContain('R5')
    expect(problems.join(' ')).not.toContain('R4')
  })

  test('R5: a view-only role that sees an ENABLED action is reported', async ({ page }) => {
    const d = driver({ goto: (p) => mount(p, {}) })
    const problems = await roleProblems(page, d, 'CONSULTANT')
    expect(problems.join(' ')).toContain('R5')
  })

  test('R5: a blocked role that stays on the screen is reported', async ({ page }) => {
    const d = driver({ blocked: ['SALES_MANAGER'], allow: [], viewOnly: [], goto: (p) => mount(p, {}) })
    const problems = await roleProblems(page, d, 'SALES_MANAGER')
    expect(problems.join(' ')).toContain('R5')
  })
})
