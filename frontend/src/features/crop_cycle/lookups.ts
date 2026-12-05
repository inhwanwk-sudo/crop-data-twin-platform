// @trace FR-CYCLE-01 FR-CYCLE-08
// Names for the codes a cycle row carries (crop, variety, cultivation type, field, plot). Reads the master-data and field
// APIs the user is allowed to call; a lookup that fails or is not permitted simply leaves its names out and the screens
// fall back to the codes (never an error page for a missing label). Provisional (DRAFT) codes are marked (PD-15).
import { listFields, listPlots } from '@/features/field/api'
import type { FieldRecord, PlotRecord } from '@/features/field/types'
import { listAllByGroup, listCrops, listSelectableByGroup, listVarieties } from '@/features/master/api'
import type { CodeDetail, Crop, Variety } from '@/features/master/types'
import type { CycleNames } from './rules'
import type { CycleRecord } from './types'

export interface NameBook {
  crops: Map<string, Crop>
  varieties: Map<string, Variety>
  cultivation: Map<string, CodeDetail>
  fields: Map<string, FieldRecord>
}

export const emptyBook = (): NameBook => ({ crops: new Map(), varieties: new Map(), cultivation: new Map(), fields: new Map() })

async function quiet<T>(p: Promise<T>, fallback: T): Promise<T> {
  try {
    return await p
  } catch {
    return fallback
  }
}

/** Loads the names the given cycles need. `master` = CODE_MASTER_VIEW, `fields` = FIELD_VIEW. */
export async function loadNameBook(opts: { master: boolean; fields: boolean; farmId: string | null }, cycles: CycleRecord[]): Promise<NameBook> {
  const book = emptyBook()
  const tasks: Array<Promise<void>> = []
  if (opts.master) {
    tasks.push(
      quiet(listCrops(), []).then((rows) => rows.forEach((c) => book.crops.set(c.crop_id, c))),
      quiet(listAllByGroup('CULTIVATION_TYPE'), []).then((rows) => rows.forEach((d) => book.cultivation.set(d.detail_code, d))),
    )
    const cropIds = [...new Set(cycles.map((c) => c.crop_id))]
    for (const id of cropIds) tasks.push(quiet(listVarieties(id), []).then((rows) => rows.forEach((v) => book.varieties.set(v.variety_id, v))))
  }
  if (opts.fields && opts.farmId) tasks.push(quiet(listFields(opts.farmId, true), []).then((rows) => rows.forEach((f) => book.fields.set(f.field_id, f))))
  await Promise.all(tasks)
  return book
}

export function namesOf(c: CycleRecord, book: NameBook): CycleNames {
  return {
    crop: book.crops.get(c.crop_id)?.name,
    variety: c.variety_id ? book.varieties.get(c.variety_id)?.variety_name : undefined,
    cultivation: book.cultivation.get(c.cultivation_type)?.detail_name,
  }
}

export const fieldName = (id: string, book: NameBook): string | null => book.fields.get(id)?.name ?? null

export interface Choices {
  fields: FieldRecord[]
  crops: Crop[]
  cultivation: CodeDetail[]
}

/** The pick lists of the registration form: usable fields, crops that are not cancelled, selectable cultivation types. */
export async function loadChoices(farmId: string): Promise<Choices> {
  const [fields, crops, cultivation] = await Promise.all([listFields(farmId, false), listCrops(), listSelectableByGroup('CULTIVATION_TYPE')])
  return { fields: fields.filter((f) => !f.cancelled_at), crops: crops.filter((c) => !c.cancelled_at), cultivation }
}

/** Varieties of a crop that may be chosen for new input (a deprecated one may not). */
export async function loadVarietyChoices(cropId: string): Promise<Variety[]> {
  return (await listVarieties(cropId)).filter((v) => v.review_status !== 'DEPRECATED')
}

export async function loadPlotChoices(fieldId: string): Promise<PlotRecord[]> {
  return (await listPlots(fieldId)).filter((p) => !p.cancelled_at)
}

/** "(잠정)" for a provisional (DRAFT) code (PD-15: shown, never hidden). */
export const provisional = (status: string | null | undefined): string => (status === 'DRAFT' ? '(잠정)' : '')
