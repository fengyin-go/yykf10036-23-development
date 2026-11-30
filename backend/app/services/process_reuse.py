"""工艺复用领域服务：从工艺记录检索可复用先例，开具工艺复用确认书并衔接材料申领发料。

业务规则（与修复实施工作台的约定保持一致）：

1. 先例检索只面向修复实施（treatment）记录，支持按修复部位、处理工艺、验收结果筛选。
   只有「已验收」的工艺记录能成为正式申领依据；其余状态（如只做了试片的待验收记录）
   仅作为选择人参考，标记 reference_only，不生成领用依据。
2. 一份工艺复用确认书只覆盖本次修复部位以及与先例相符的材料规格；把确认书提交到
   其他部位属于越权提交，直接拒绝。
3. 供货人可以更正材料规格。更正只作用于未发料的在途确认书：在途确认书标记为
   规格冲突；已经发料的历史申领原样保留其当时的工艺与材料规格快照。
4. 发料按确认书校验申领批次（同材料、同规格、已入库），校验通过才发料，
   发料结果回写修复待办；规格更正后未能领出时，可返回先例检索重新定位。
"""
from __future__ import annotations

from typing import Any

from app.store import store

ACCEPTED_STATUS = "已验收"
# 修复实施里仍可承接本次领用的待办状态
OPEN_TREATMENT_STATUSES = ("草稿", "进行中", "待验收")
CONFIRMATION_STATUSES = ("在途", "规格冲突", "已发料", "已拒绝")
PAPER_MATERIAL_NAME = "普通纸"


class ProcessReuseService:
    """工艺复用确认书与先例检索、发料联动的领域服务。"""

    MODULE = "process_reuse"
    ENTITY = "工艺复用确认书"

    # -- 先例检索 --------------------------------------------------------

    def search_precedents(
        self,
        *,
        part: str | None = None,
        process: str | None = None,
        acceptance: str | None = None,
        page: int = 1,
        size: int = 20,
    ) -> dict[str, Any]:
        """按修复部位、处理工艺、验收结果检索可复用工艺记录。

        返回的每条记录都带 reusable（能否作为正式领用依据）与 reference_only 标记。
        """
        rows = list(store.rows("treatment"))
        if part:
            rows = [r for r in rows if part in str(r.get("修复部位", ""))]
        if process:
            rows = [r for r in rows if process in str(r.get("处理工艺", ""))]
        if acceptance:
            rows = [r for r in rows if str(r.get("status", "")) == acceptance]

        items: list[dict[str, Any]] = []
        for row in rows:
            accepted = row.get("status") == ACCEPTED_STATUS
            items.append({
                "treatment_id": row.get("id"),
                "修复部位": row.get("修复部位", ""),
                "处理工艺": row.get("处理工艺", ""),
                "使用材料": row.get("使用材料", ""),
                "操作人员": row.get("操作人员", ""),
                "操作日期": row.get("操作日期", ""),
                "验收结果": row.get("status", ""),
                "reusable": accepted,
                "reference_only": not accepted,
                "reference_hint": "" if accepted else "待验试片仅作选择人参考，不生成领用依据",
            })

        total = len(items)
        start = (page - 1) * size
        return {"items": items[start:start + size], "total": total, "page": page, "size": size}

    # -- 确认书开具 ------------------------------------------------------

    def create_confirmation(self, payload: dict[str, Any]) -> dict[str, Any]:
        treatment_id = payload.get("treatment_id")
        target_part = str(payload.get("target_part") or "").strip()
        material_id = payload.get("material_id")

        precedent = store.find("treatment", int(treatment_id)) if treatment_id is not None else None
        if precedent is None:
            return self._fail(f"工艺记录 {treatment_id} 不存在，无法开具确认书")
        # 规则1：正式申领只认已验收的工艺记录，待验试片不生成领用依据。
        if precedent.get("status") != ACCEPTED_STATUS:
            return self._fail(
                f"工艺记录 {treatment_id} 验收结果为「{precedent.get('status')}」，"
                "待验试片只能参考，不能作为正式申领依据"
            )
        if not target_part:
            return self._fail("缺少本次修复部位，确认书必须限定适用部位")

        # 规则2：确认书只覆盖本次修复部位，提交到其他部位按越权拒绝。
        target_treatment = self._find_open_treatment_by_part(target_part)
        if target_treatment is None:
            return self._fail(
                f"修复部位「{target_part}」没有处于待办状态的修复记录，"
                "确认书不得用于其他部位，属于越权提交，已拒绝"
            )

        material = store.find("material", int(material_id)) if material_id is not None else None
        if material is None:
            return self._fail(f"材料批次 {material_id} 不存在")
        if material.get("status") != "已入库":
            return self._fail(f"材料批次 {material_id} 当前状态为「{material.get('status')}」，未入库不能申领")

        precedent_material = str(precedent.get("使用材料", ""))
        if precedent_material not in str(material.get("材料名称", "")):
            return self._fail(
                f"所选材料「{material.get('材料名称')}」与先例实际用料「{precedent_material}」不相符"
            )

        rows = store.rows(self.MODULE)
        next_id = max((int(r.get("id", 0)) for r in rows), default=0) + 1
        confirmation = {
            "id": next_id,
            "确认书编号": f"PRC-{next_id:04d}",
            "status": "在途",
            "pending": True,
            "abnormal": False,
            "先例工艺记录号": precedent.get("id"),
            "修复部位": target_part,
            "目标实施记录号": target_treatment.get("id"),
            "处理工艺": precedent.get("处理工艺", ""),
            "材料名称": material.get("材料名称", ""),
            "材料批次号": material.get("批次号", ""),
            "材料记录号": material.get("id"),
            "材料规格": material.get("规格型号", ""),
            "申领数量": int(payload.get("quantity") or 1),
            "发料结果": "",
            "冲突说明": "",
        }
        rows.append(confirmation)
        return {"ok": True, "message": "工艺复用确认书已开具，等待材料管理发料", "entry": confirmation}

    def list_confirmations(self, *, status: str | None = None, page: int = 1, size: int = 20) -> dict[str, Any]:
        """分页返回确认书；历史申领保留开具当时的工艺与规格快照，翻页回来仍能查到引用编号。"""
        rows = list(store.rows(self.MODULE))
        if status:
            rows = [r for r in rows if r.get("status") == status]
        total = len(rows)
        start = (page - 1) * size
        return {"items": rows[start:start + size], "total": total, "page": page, "size": size}

    def get_confirmation(self, confirmation_id: int) -> dict[str, Any] | None:
        return store.find(self.MODULE, confirmation_id)

    # -- 规格更正 --------------------------------------------------------

    def correct_material_spec(self, material_id: int, new_spec: str, *, reason: str = "") -> dict[str, Any]:
        """供货人更正材料规格。

        更正后：材料批次本身更新为新规格；所有引用该批次、尚未发料的在途确认书
        转为「规格冲突」；已发料的历史确认书保留原规格快照不变。
        """
        material = store.find("material", material_id)
        if material is None:
            return self._fail(f"材料批次 {material_id} 不存在")
        new_spec = str(new_spec or "").strip()
        if not new_spec:
            return self._fail("更正后的规格不能为空")

        old_spec = str(material.get("规格型号", ""))
        if old_spec == new_spec:
            return {"ok": True, "message": "新规格与当前规格一致，无需更正", "entry": material}

        material["规格型号"] = new_spec
        logs = store.rows("material_spec_correction")
        logs.append({
            "id": max((int(r.get("id", 0)) for r in logs), default=0) + 1,
            "材料记录号": material_id,
            "材料名称": material.get("材料名称", ""),
            "批次号": material.get("批次号", ""),
            "原规格": old_spec,
            "更正规格": new_spec,
            "更正原因": reason or "供货人更正纸张规格",
        })

        affected: list[int] = []
        for confirmation in store.rows(self.MODULE):
            if confirmation.get("材料记录号") == material_id and confirmation.get("status") in ("在途", "规格冲突"):
                confirmation["status"] = "规格冲突"
                confirmation["abnormal"] = True
                confirmation["冲突说明"] = (
                    f"供货人已将该批次规格由「{old_spec}」更正为「{new_spec}」，"
                    "请返回先例检索重新定位同条件用料"
                )
                affected.append(int(confirmation["id"]))

        message = f"材料 {material_id} 规格已更正为「{new_spec}」"
        if affected:
            message += f"；{len(affected)} 份在途确认书转为规格冲突：{', '.join(f'#{i}' for i in affected)}"
        return {"ok": True, "message": message, "entry": material, "affected_confirmations": affected}

    # -- 发料 ------------------------------------------------------------

    def issue_material(self, confirmation_id: int, material_id: int) -> dict[str, Any]:
        """材料管理按工艺复用确认书校验申领批次并发料，结果回写修复待办。"""
        confirmation = store.find(self.MODULE, confirmation_id)
        if confirmation is None:
            return self._fail(f"确认书 {confirmation_id} 不存在")
        if confirmation.get("status") == "已发料":
            return self._fail(f"确认书 {confirmation_id} 已发料，不能重复领用")

        material = store.find("material", int(material_id))
        if material is None:
            return self._fail(f"材料批次 {material_id} 不存在")
        if material.get("status") != "已入库":
            return self._fail(f"批次 {material_id} 状态为「{material.get('status')}」，不可发料")

        # 规则3：规格更正后确认书持有的是旧规格，与批次当前规格不符则拒绝领出。
        if str(material.get("规格型号", "")) != str(confirmation.get("材料规格", "")):
            confirmation["status"] = "规格冲突"
            confirmation["abnormal"] = True
            confirmation["冲突说明"] = (
                f"确认书规格「{confirmation.get('材料规格')}」与批次当前规格"
                f"「{material.get('规格型号')}」不符，未能领出，请返回先例重新定位"
            )
            return self._fail(
                f"规格不符已拦截：确认书要求「{confirmation.get('材料规格')}」，"
                f"批次 {material_id} 当前为「{material.get('规格型号')}」，未能领出"
            )

        if str(material.get("材料名称", "")) != str(confirmation.get("材料名称", "")):
            return self._fail("申领批次的材料名称与确认书不符，已拒绝发料")

        quantity = int(confirmation.get("申领数量", 1))
        stock = int(material.get("现存数量", 0))
        if stock < quantity:
            return self._fail(f"批次 {material_id} 现存 {stock}，不足申领数量 {quantity}")

        # 发料：按数量扣减库存；库存清零时批次才转为已领用。
        material["现存数量"] = stock - quantity
        if stock - quantity == 0:
            material["status"] = "已领用"
            material["pending"] = False
        confirmation["status"] = "已发料"
        confirmation["pending"] = False
        confirmation["abnormal"] = False
        confirmation["发料结果"] = (
            f"已按批次 {material.get('批次号')}（{material.get('规格型号')}）发料 {quantity} 份"
        )
        confirmation["冲突说明"] = ""

        # 发料结果回写修复待办。
        target = store.find("treatment", int(confirmation.get("目标实施记录号")))
        if target is not None:
            target["工艺复用确认书"] = confirmation.get("确认书编号")
            target["复用先例记录号"] = confirmation.get("先例工艺记录号")
            target["发料回写"] = confirmation["发料结果"]

        return {"ok": True, "message": confirmation["发料结果"], "entry": confirmation}

    # -- 查询：已使用工艺与当前可领批次 ----------------------------------

    def used_process_and_batches(self, target_part: str) -> dict[str, Any]:
        """按部位查询已使用的工艺（已发料确认书引用的先例）与当前可领的同条件批次。"""
        confirmations = [
            c for c in store.rows(self.MODULE)
            if c.get("修复部位") == target_part and c.get("status") == "已发料"
        ]
        used_processes = [
            {
                "确认书编号": c.get("确认书编号"),
                "先例工艺记录号": c.get("先例工艺记录号"),
                "处理工艺": c.get("处理工艺"),
                "材料名称": c.get("材料名称"),
                "材料规格": c.get("材料规格"),
                "材料批次号": c.get("材料批次号"),
            }
            for c in confirmations
        ]
        available_batches = [
            {
                "材料记录号": m.get("id"),
                "材料名称": m.get("材料名称", ""),
                "规格型号": m.get("规格型号", ""),
                "批次号": m.get("批次号", ""),
                "现存数量": m.get("现存数量", 0),
            }
            for m in store.rows("material")
            if m.get("status") == "已入库" and m.get("材料名称") == PAPER_MATERIAL_NAME
        ]
        return {
            "修复部位": target_part,
            "已使用工艺": used_processes,
            "当前可领批次": available_batches,
        }

    # -- 内部辅助 --------------------------------------------------------

    def _find_open_treatment_by_part(self, part: str) -> dict[str, Any] | None:
        for row in store.rows("treatment"):
            if row.get("修复部位") == part and row.get("status") in OPEN_TREATMENT_STATUSES:
                return row
        return None

    @staticmethod
    def _fail(message: str) -> dict[str, Any]:
        return {"ok": False, "message": message, "entry": None}
