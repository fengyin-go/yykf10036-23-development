"""业务路由汇总：所有模块共用一套资源路由，由领域服务完成分派。"""
from __future__ import annotations

from app.routers import cross_module, process_reuse, resource

# 固定前缀的自定义路由必须在 resource（含 /api/{module} 动态路径）之前注册，
# 否则 /api/process-reuse/* 与 /api/cross/* 会被动态路径抢先匹配。
ROUTERS = [cross_module, process_reuse, resource]
