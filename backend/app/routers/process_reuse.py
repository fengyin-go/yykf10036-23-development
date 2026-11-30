"""工艺复用路由：先例检索、确认书开具、规格更正、发料与领用查询。

路径统一挂在 /api/process-reuse 下，并在资源动态路由 /api/{module} 之前注册，
避免被通用资源路由抢先匹配。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.services.process_reuse import ProcessReuseService

router = APIRouter(prefix="/api/process-reuse", tags=["工艺复用"])
service = ProcessReuseService()


class ConfirmationPayload(BaseModel):
    treatment_id: int
    target_part: str
    material_id: int
    quantity: int = Field(default=1, ge=1)


class SpecCorrectionPayload(BaseModel):
    new_spec: str
    reason: str | None = None


class IssuePayload(BaseModel):
    material_id: int


@router.get("/precedents")
def search_precedents(
    part: str | None = None,
    process: str | None = None,
    acceptance: str | None = None,
    page: int = 1,
    size: int = 20,
) -> dict[str, Any]:
    """按修复部位、处理工艺、验收结果检索可复用工艺先例。"""
    return service.search_precedents(
        part=part, process=process, acceptance=acceptance, page=page, size=size)


@router.post("/confirmations")
def create_confirmation(payload: ConfirmationPayload) -> dict[str, Any]:
    """开具工艺复用确认书；待验试片或越权部位会被拒绝。"""
    return service.create_confirmation(payload.model_dump())


@router.get("/confirmations")
def list_confirmations(status: str | None = None, page: int = 1, size: int = 20) -> dict[str, Any]:
    """确认书分页清单，历史申领保留原工艺与材料规格快照。"""
    return service.list_confirmations(status=status, page=page, size=size)


@router.get("/confirmations/{confirmation_id}")
def get_confirmation(confirmation_id: int) -> dict[str, Any]:
    entry = service.get_confirmation(confirmation_id)
    if entry is None:
        return {"ok": False, "message": f"确认书 {confirmation_id} 不存在"}
    return entry


@router.post("/materials/{material_id}/correct-spec")
def correct_spec(material_id: int, payload: SpecCorrectionPayload) -> dict[str, Any]:
    """供货人更正材料规格，在途确认书同步转为规格冲突。"""
    return service.correct_material_spec(
        material_id, payload.new_spec, reason=payload.reason or "")


@router.post("/confirmations/{confirmation_id}/issue")
def issue_material(confirmation_id: int, payload: IssuePayload) -> dict[str, Any]:
    """材料管理按确认书校验批次并发料，发料结果回写修复待办。"""
    return service.issue_material(confirmation_id, payload.material_id)


@router.get("/usage/{target_part}")
def used_process_and_batches(target_part: str) -> dict[str, Any]:
    """查询某部位已使用的工艺与当前可领批次。"""
    return service.used_process_and_batches(target_part)
