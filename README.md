# 文物修复协作台

文保单位、修复师和文物主管协同登记文物信息、评估病害程度、制定修复方案、跟踪修复实施并管理修复材料与影像档案。

这是一个前后端分离的管理平台：前端 Vue 3 + Vite + TypeScript，后端 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/views/ProcessReuseView.vue   工艺复用专用工作台（先例检索/确认书/发料）
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/routers/process_reuse.py  工艺复用确认书与发料路由
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/process_reuse.py  工艺复用领域规则
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 文物登记 | `relic_registry` | 文物 | 文物名称、年代、材质 |
| 病害评估 | `condition_eval` | 评估单 | 文物名称、病害类型、受损程度 |
| 修复方案 | `restoration_plan` | 方案 | 方案编号、文物名称、修复目标 |
| 修复实施 | `treatment` | 实施记录 | 修复部位、处理工艺、使用材料 |
| 材料管理 | `material` | 材料 | 材料名称、规格型号、供应商 |
| 环境监测 | `environment` | 监测记录 | 监测区域、温度、湿度 |
| 展出管理 | `exhibition` | 展品 | 展品名称、展出地点、起止日期 |
| 保险登记 | `insurance` | 保险单 | 保险单号、承保文物、保额 |
| 运输记录 | `transportation` | 运输单 | 运输编号、文物名称、起运地点 |
| 影像采集 | `photogrammetry` | 采集记录 | 采集对象、采集方式、分辨率 |
| 研究记录 | `research` | 研究课题 | 研究课题、研究文物、研究人员 |
| 借展管理 | `loan_manage` | 借展单 | 借展单位、借展文物、借展期限 |
| 专家会审 | `expert_review` | 会审记录 | 会审主题、参与专家、会审日期 |
| 档案归档 | `archive_doc` | 档案 | 档案编号、档案类型、关联文物 |
| 捐赠记录 | `donation` | 捐赠单 | 捐赠方、捐赠文物、评估价值 |
| 实训管理 | `internship` | 实训记录 | 实训主题、实训对象、指导教师 |
| 宣传教育 | `outreach` | 活动 | 活动主题、受众群体、活动形式 |
| 法规追踪 | `legal` | 法规 | 法规名称、发布机构、生效日期 |
| 资金管理 | `funding` | 资金单 | 资金编号、资金来源、拨付金额 |
| 风险防控 | `risk_control` | 防控记录 | 防控对象、风险类型、风险等级 |

## 约定

- 全部模块共享 `frontend/src/views/WorkbenchView.vue` 和一套资源路由。
- 后端各业务模块位于 `backend/app/services/`，业务字段及动作由各服务声明。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。

## 工艺复用（修复实施 → 材料管理）

修复实施工作台缺少从工艺记录检索可复用先例的入口，工艺复用工作台（导航「工艺复用」，
路由 `/process_reuse`）补齐这条链路：

- **先例检索** `GET /api/process-reuse/precedents`：按修复部位、处理工艺、验收结果筛选
  修复实施记录。只有「已验收」记录带 `reusable=true` 可作正式领用依据；待验试片等记录
  标记 `reference_only=true`，仅交选择人参考，不生成领用依据。
- **工艺复用确认书** `POST /api/process-reuse/confirmations`：一份确认书只覆盖本次修复
  部位及与先例相符的材料规格；待验试片、越权部位、材料不相符均拒绝且不落单。
- **规格更正** `POST /api/process-reuse/materials/{id}/correct-spec`：供货人更正规格后，
  引用该批次且未发料的在途确认书转为「规格冲突」；已发料历史申领保留开具当时的工艺与
  规格快照，翻页返回仍能查到引用编号。
- **发料回写** `POST /api/process-reuse/confirmations/{id}/issue`：材料管理按确认书校验
  批次（同名称、同当前规格、已入库、库存充足）才发料，结果回写修复待办；规格更正后未
  能领出的，可返回先例检索重新定位同条件用料。
- **领用查询** `GET /api/process-reuse/usage/{部位}`：查询该部位已使用的工艺（已发料
  确认书引用的先例编号）与当前可领批次。
