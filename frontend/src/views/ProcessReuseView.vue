<template>
  <section class="page" data-module="process_reuse">
    <header class="page-head">
      <div>
        <h2>工艺复用</h2>
        <p class="page-desc">
          从工艺记录检索可复用先例，通过工艺复用确认书向材料管理申请同条件用料。
          正式申领只认已验收的工艺记录；待验试片仅供选择人参考，不生成领用依据。
        </p>
      </div>
      <div class="page-actions">
        <button class="btn" data-testid="refresh-confirmations" type="button" @click="loadConfirmations">
          刷新确认书
        </button>
      </div>
    </header>

    <div class="stat-row">
      <article class="stat-card">
        <span class="stat-label">检索到的先例</span>
        <strong class="stat-value">{{ precedents.total }}</strong>
      </article>
      <article class="stat-card">
        <span class="stat-label">可作正式依据（已验收）</span>
        <strong class="stat-value">{{ reusableCount }}</strong>
      </article>
      <article class="stat-card">
        <span class="stat-label">在途/冲突确认书</span>
        <strong class="stat-value">{{ openConfirmationCount }}</strong>
      </article>
    </div>

    <!-- 1. 先例检索：部位、工艺、验收结果筛选 -->
    <form class="filter-bar" data-testid="precedent-filter" @submit.prevent="loadPrecedents">
      <label class="filter-item">
        <span>修复部位</span>
        <input v-model="filters.part" data-testid="filter-part" placeholder="按修复部位检索" />
      </label>
      <label class="filter-item">
        <span>处理工艺</span>
        <input v-model="filters.process" data-testid="filter-process" placeholder="如：托裱" />
      </label>
      <label class="filter-item">
        <span>验收结果</span>
        <select v-model="filters.acceptance" data-testid="filter-acceptance">
          <option value="">全部结果</option>
          <option v-for="status in acceptanceOptions" :key="status" :value="status">{{ status }}</option>
        </select>
      </label>
      <button class="btn primary" data-testid="query-precedents" type="submit">检索先例</button>
      <button class="btn ghost" type="button" @click="resetFilters">重置条件</button>
    </form>

    <table class="data-table" data-testid="precedent-table">
      <thead>
        <tr>
          <th>工艺记录号</th>
          <th>修复部位</th>
          <th>处理工艺</th>
          <th>实际用料</th>
          <th>操作人员</th>
          <th>验收结果</th>
          <th>复用资格</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in precedents.items" :key="row.treatment_id"
            :data-testid="`precedent-row-${row.treatment_id}`" :data-reusable="String(row.reusable)">
          <td>{{ row.treatment_id }}</td>
          <td>{{ row.修复部位 }}</td>
          <td>{{ row.处理工艺 }}</td>
          <td>{{ row.使用材料 }}</td>
          <td>{{ row.操作人员 }}</td>
          <td>{{ row.验收结果 }}</td>
          <td>
            <span v-if="row.reusable" class="badge badge-ok">可作领用依据</span>
            <span v-else class="badge badge-ref" :title="row.reference_hint">仅参考·不生成领用依据</span>
          </td>
          <td class="row-actions">
            <button class="link" type="button" data-testid="select-precedent"
                    :disabled="!row.reusable" @click="openConfirmation(row)">
              工艺复用
            </button>
          </td>
        </tr>
        <tr v-if="!precedents.items.length">
          <td colspan="8" class="empty-state">没有匹配的工艺记录，请调整筛选条件</td>
        </tr>
      </tbody>
    </table>

    <!-- 2. 确认书清单 -->
    <h3 class="section-title">工艺复用确认书</h3>
    <table class="data-table" data-testid="confirmation-table">
      <thead>
        <tr>
          <th>确认书编号</th>
          <th>引用先例</th>
          <th>覆盖部位</th>
          <th>处理工艺</th>
          <th>材料规格（快照）</th>
          <th>批次号</th>
          <th>状态</th>
          <th>发料/冲突说明</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="item in confirmations.items" :key="item.id"
            :data-testid="`confirmation-row-${item.id}`" :data-status="item.status">
          <td>{{ item.确认书编号 }}</td>
          <td>#{{ item.先例工艺记录号 }}</td>
          <td>{{ item.修复部位 }}</td>
          <td>{{ item.处理工艺 }}</td>
          <td>{{ item.材料名称 }} / {{ item.材料规格 }}</td>
          <td>{{ item.材料批次号 }}</td>
          <td>
            <span :class="['badge', item.abnormal ? 'badge-warn' : 'badge-ok']">{{ item.status }}</span>
          </td>
          <td>{{ item.发料结果 || item.冲突说明 || '—' }}</td>
          <td class="row-actions">
            <button v-if="item.status !== '已发料'" class="link" type="button"
                    data-testid="issue-material" @click="openIssue(item)">
              办理发料
            </button>
            <span v-else class="muted-text">已回写待办</span>
          </td>
        </tr>
        <tr v-if="!confirmations.items.length">
          <td colspan="9" class="empty-state">尚未开具工艺复用确认书</td>
        </tr>
      </tbody>
    </table>

    <!-- 3. 已用工艺与当前可领批次查询 -->
    <h3 class="section-title">已使用工艺与当前可领批次</h3>
    <form class="filter-bar" data-testid="usage-filter" @submit.prevent="loadUsage">
      <label class="filter-item">
        <span>修复部位</span>
        <input v-model="usagePart" data-testid="usage-part" placeholder="输入修复部位，如：覆背镶口区" />
      </label>
      <button class="btn primary" data-testid="query-usage" type="submit">查询领用情况</button>
    </form>
    <div v-if="usage" class="usage-grid">
      <article class="stat-card">
        <span class="stat-label">{{ usage.修复部位 }} · 已使用工艺</span>
        <p v-for="used in usage.已使用工艺" :key="used.确认书编号" class="usage-line"
           :data-testid="`used-process-${used.先例工艺记录号}`">
          {{ used.确认书编号 }} 引用先例 #{{ used.先例工艺记录号 }}（{{ used.处理工艺 }}）
          ：{{ used.材料名称 }} {{ used.材料规格 }} / {{ used.材料批次号 }}
        </p>
        <p v-if="!usage.已使用工艺.length" class="muted-text">该部位暂无已发料的复用记录</p>
      </article>
      <article class="stat-card">
        <span class="stat-label">当前可领批次（已入库）</span>
        <p v-for="batch in usage.当前可领批次" :key="batch.材料记录号" class="usage-line"
           :data-testid="`available-batch-${batch.材料记录号}`">
          #{{ batch.材料记录号 }} {{ batch.材料名称 }} {{ batch.规格型号 }}
          / {{ batch.批次号 }} / 现存 {{ batch.现存数量 }}
        </p>
        <p v-if="!usage.当前可领批次.length" class="muted-text">暂无可领批次，请等待供货或调整规格</p>
      </article>
    </div>

    <!-- 开具确认书弹窗 -->
    <div v-if="showCreate" class="modal-backdrop" data-testid="confirmation-modal">
      <form class="modal" @submit.prevent="submitConfirmation">
        <h3>开具工艺复用确认书</h3>
        <p class="muted-text">
          先例 #{{ selected?.treatment_id }}（{{ selected?.处理工艺 }} · {{ selected?.修复部位 }}），
          实际用料：{{ selected?.使用材料 }}。确认书只覆盖本次修复部位及相符的材料规格。
        </p>
        <label class="create-field">
          <span>本次修复部位（只能用于该部位待办记录）</span>
          <input v-model="confirmationForm.target_part" data-testid="target-part" required />
        </label>
        <label class="create-field">
          <span>材料批次（材料记录号，需与先例用料同名称同规格）</span>
          <input v-model.number="confirmationForm.material_id" data-testid="material-id" type="number" min="1" required />
        </label>
        <label class="create-field">
          <span>申领数量</span>
          <input v-model.number="confirmationForm.quantity" data-testid="quantity" type="number" min="1" required />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="showCreate = false">取消</button>
          <button class="btn primary" data-testid="submit-confirmation" type="submit">提交确认书</button>
        </div>
      </form>
    </div>

    <!-- 发料弹窗：可在此触发供货人规格更正 -->
    <div v-if="showIssue" class="modal-backdrop" data-testid="issue-modal">
      <form class="modal" @submit.prevent="submitIssue">
        <h3>材料管理发料</h3>
        <p class="muted-text">
          {{ activeConfirmation?.确认书编号 }} 要求：{{ activeConfirmation?.材料名称 }}
          / {{ activeConfirmation?.材料规格 }}（批次 {{ activeConfirmation?.材料批次号 }}）
        </p>
        <label class="create-field">
          <span>校验申领批次（材料记录号）</span>
          <input v-model.number="issueForm.material_id" data-testid="issue-material-id"
                 type="number" min="1" required />
        </label>
        <label class="create-field">
          <span>供货人更正规格（留空表示不更正；更正后在途确认书转为规格冲突）</span>
          <input v-model="issueForm.new_spec" data-testid="correct-spec"
                 :placeholder="`当前规格：${activeConfirmation?.材料规格}`" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="showIssue = false">取消</button>
          <button class="btn ghost" data-testid="submit-correct-spec" type="button" @click="submitCorrection">
            仅更正规格
          </button>
          <button class="btn primary" data-testid="submit-issue" type="submit">继续办发料</button>
        </div>
      </form>
    </div>

    <footer class="page-foot">
      <span>先例 {{ precedents.total }} 条 · 确认书 {{ confirmations.total }} 份</span>
      <span v-if="message" :class="messageOk ? '' : 'error-text'" data-testid="reuse-message">{{ message }}</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import {
  createConfirmation,
  correctMaterialSpec,
  fetchUsage,
  issueMaterial,
  listConfirmations,
  searchPrecedents,
} from '@/api/process-reuse'
import type {
  ConfirmationPage,
  Precedent,
  PrecedentPage,
  ReuseConfirmation,
  UsageResult,
} from '@/api/process-reuse'

const acceptanceOptions = ['草稿', '进行中', '待验收', '已验收']

const filters = ref({ part: '', process: '', acceptance: '' })
const precedents = ref<PrecedentPage>({ items: [], total: 0, page: 1, size: 20 })
const confirmations = ref<ConfirmationPage>({ items: [], total: 0, page: 1, size: 20 })
const usagePart = ref('覆背镶口区')
const usage = ref<UsageResult | null>(null)
const message = ref('')
const messageOk = ref(true)

const showCreate = ref(false)
const showIssue = ref(false)
const selected = ref<Precedent | null>(null)
const activeConfirmation = ref<ReuseConfirmation | null>(null)
const confirmationForm = ref({ target_part: '', material_id: 0, quantity: 1 })
const issueForm = ref({ material_id: 0, new_spec: '' })

const reusableCount = computed(
  () => precedents.value.items.filter((item) => item.reusable).length,
)
const openConfirmationCount = computed(
  () => confirmations.value.items.filter((item) => item.status !== '已发料').length,
)

function notify(text: string, ok = true) {
  message.value = text
  messageOk.value = ok
}

async function loadPrecedents() {
  try {
    precedents.value = await searchPrecedents({
      part: filters.value.part || undefined,
      process: filters.value.process || undefined,
      acceptance: filters.value.acceptance || undefined,
    })
  } catch (error) {
    notify(error instanceof Error ? error.message : '先例检索失败', false)
  }
}

function resetFilters() {
  filters.value = { part: '', process: '', acceptance: '' }
  void loadPrecedents()
}

async function loadConfirmations() {
  try {
    confirmations.value = await listConfirmations()
  } catch (error) {
    notify(error instanceof Error ? error.message : '确认书读取失败', false)
  }
}

function openConfirmation(row: Precedent) {
  selected.value = row
  confirmationForm.value = { target_part: '', material_id: 0, quantity: 1 }
  showCreate.value = true
}

async function submitConfirmation() {
  if (!selected.value) return
  const result = await createConfirmation({
    treatment_id: selected.value.treatment_id,
    target_part: confirmationForm.value.target_part,
    material_id: confirmationForm.value.material_id,
    quantity: confirmationForm.value.quantity,
  })
  notify(result.message, result.ok)
  if (result.ok) {
    showCreate.value = false
    await loadConfirmations()
  }
}

function openIssue(item: ReuseConfirmation) {
  activeConfirmation.value = item
  issueForm.value = { material_id: item.材料记录号, new_spec: '' }
  showIssue.value = true
}

async function submitCorrection() {
  if (!activeConfirmation.value || !issueForm.value.new_spec.trim()) {
    notify('请先填写更正后的规格', false)
    return
  }
  const result = await correctMaterialSpec(
    activeConfirmation.value.材料记录号,
    issueForm.value.new_spec.trim(),
  )
  notify(result.message, result.ok)
  await loadConfirmations()
}

async function submitIssue() {
  if (!activeConfirmation.value) return
  // 供货人在发料前先更正了规格：先落规格更正，再继续办发料，
  // 由后端按确认书快照校验批次；规格不符会拦截领出。
  if (issueForm.value.new_spec.trim()) {
    const corrected = await correctMaterialSpec(
      activeConfirmation.value.材料记录号,
      issueForm.value.new_spec.trim(),
    )
    notify(corrected.message, corrected.ok)
    await loadConfirmations()
    if (!corrected.ok) return
  }
  const result = await issueMaterial(
    activeConfirmation.value.id,
    issueForm.value.material_id,
  )
  notify(result.message, result.ok)
  if (result.ok) {
    showIssue.value = false
  }
  await loadConfirmations()
  if (usage.value) await loadUsage()
}

async function loadUsage() {
  if (!usagePart.value.trim()) {
    notify('请输入要查询的修复部位', false)
    return
  }
  try {
    usage.value = await fetchUsage(usagePart.value.trim())
  } catch (error) {
    notify(error instanceof Error ? error.message : '领用情况查询失败', false)
  }
}

onMounted(async () => {
  await Promise.all([loadPrecedents(), loadConfirmations()])
})
</script>

<style scoped>
.section-title {
  margin: 20px 0 8px;
  font-size: 15px;
}
.badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 10px;
  font-size: 12px;
  white-space: nowrap;
}
.badge-ok {
  background: #dcfce7;
  color: #166534;
}
.badge-ref {
  background: #f1f5f9;
  color: #64748b;
}
.badge-warn {
  background: #fee2e2;
  color: #b42318;
}
.muted-text {
  color: var(--muted);
  font-size: 12px;
}
.usage-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}
.usage-line {
  font-size: 13px;
  margin: 6px 0;
}
select {
  padding: 6px 10px;
  border: 1px solid var(--border);
  border-radius: 6px;
  font-size: 13px;
}
</style>
