import { createRouter, createWebHistory } from 'vue-router'

import Overview from '@/views/Overview.vue'
import ProcessReuseView from '@/views/ProcessReuseView.vue'
import WorkbenchView from '@/views/WorkbenchView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview },
    // 工艺复用是修复实施工作台的专用入口，不走通用模块工作台。
    { path: '/process_reuse', name: 'process-reuse', component: ProcessReuseView },
    { path: '/:moduleKey', name: 'module', component: WorkbenchView, props: true },
  ],
})

export default router
