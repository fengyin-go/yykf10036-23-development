import { request } from './client'
import type { ActionResult } from '@/data/types'

/** 可复用工艺先例：由修复实施记录投影而来，待验试片仅作参考。 */
export type Precedent = {
  treatment_id: number
  修复部位: string
  处理工艺: string
  使用材料: string
  操作人员: string
  操作日期: string
  验收结果: string
  reusable: boolean
  reference_only: boolean
  reference_hint: string
}

export type PrecedentPage = {
  items: Precedent[]
  total: number
  page: number
  size: number
}

export type ReuseConfirmation = {
  id: number
  确认书编号: string
  status: string
  pending: boolean
  abnormal: boolean
  先例工艺记录号: number
  修复部位: string
  目标实施记录号: number
  处理工艺: string
  材料名称: string
  材料批次号: string
  材料记录号: number
  材料规格: string
  申领数量: number
  发料结果: string
  冲突说明: string
}

export type ConfirmationPage = {
  items: ReuseConfirmation[]
  total: number
  page: number
  size: number
}

export type MaterialBatch = {
  材料记录号: number
  材料名称: string
  规格型号: string
  批次号: string
  现存数量: number
}

export type UsageResult = {
  修复部位: string
  已使用工艺: Array<{
    确认书编号: string
    先例工艺记录号: number
    处理工艺: string
    材料名称: string
    材料规格: string
    材料批次号: string
  }>
  当前可领批次: MaterialBatch[]
}

async function readJson<T>(path: string): Promise<T> {
  const response = await request(path)
  if (!response.ok) throw new Error('工艺复用接口读取失败')
  return (await response.json()) as T
}

/** 先例检索：按修复部位、处理工艺、验收结果筛选可复用工艺记录。 */
export async function searchPrecedents(filters: {
  part?: string
  process?: string
  acceptance?: string
}): Promise<PrecedentPage> {
  const query = new URLSearchParams()
  if (filters.part) query.set('part', filters.part)
  if (filters.process) query.set('process', filters.process)
  if (filters.acceptance) query.set('acceptance', filters.acceptance)
  return readJson<PrecedentPage>(`/api/process-reuse/precedents?${query.toString()}`)
}

export async function listConfirmations(status?: string): Promise<ConfirmationPage> {
  const query = new URLSearchParams()
  if (status) query.set('status', status)
  return readJson<ConfirmationPage>(`/api/process-reuse/confirmations?${query.toString()}`)
}

/** 开具工艺复用确认书；待验试片或越权部位会被后端拒绝。 */
export async function createConfirmation(payload: {
  treatment_id: number
  target_part: string
  material_id: number
  quantity: number
}): Promise<ActionResult> {
  const response = await request('/api/process-reuse/confirmations', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
  return await response.json()
}

/** 供货人更正材料规格，在途确认书会同步转为规格冲突。 */
export async function correctMaterialSpec(
  materialId: number,
  newSpec: string,
): Promise<ActionResult & { affected_confirmations?: number[] }> {
  const response = await request(
    `/api/process-reuse/materials/${materialId}/correct-spec`,
    { method: 'POST', body: JSON.stringify({ new_spec: newSpec }) },
  )
  return await response.json()
}

/** 材料管理按确认书校验批次发料，结果回写修复待办。 */
export async function issueMaterial(
  confirmationId: number,
  materialId: number,
): Promise<ActionResult> {
  const response = await request(
    `/api/process-reuse/confirmations/${confirmationId}/issue`,
    { method: 'POST', body: JSON.stringify({ material_id: materialId }) },
  )
  return await response.json()
}

export async function fetchUsage(targetPart: string): Promise<UsageResult> {
  return readJson<UsageResult>(
    `/api/process-reuse/usage/${encodeURIComponent(targetPart)}`,
  )
}
