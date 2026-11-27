"""S4-SITE-037 内容管理权限与操作审计：三角色权限依赖项。

统一依赖项 require_site_permission(action)：所有后台写接口先验权，
未授权返回 403。角色与权限点见 ROLE_PERMISSIONS（矩阵文档见
docs/PERMISSION-MATRIX.md，由 scripts/verify_matrix.py 逐项核对一致）。
"""

from __future__ import annotations

from dataclasses import dataclass

# 全部后台写接口（AC3 参数化测试逐个覆盖）。
WRITE_ACTIONS = [
    "create_draft",
    "upload_media",
    "submit_review",
    "approve",
    "reject",
    "publish",
    "rollback",
    "configure_visit_slots",
    "retry_lead_sync",
    "handle_delete_request",
    "publish_privacy_policy",
]

# 审核动作：自审规则只约束这类动作（提交人不能审自己提交的同一版本）。
REVIEW_ACTIONS = frozenset({"approve", "reject"})

# 仅 site_admin 可做的管理动作。
ADMIN_ONLY_ACTIONS = frozenset(
    {
        "configure_visit_slots",
        "retry_lead_sync",
        "handle_delete_request",
        "publish_privacy_policy",
    }
)

ROLE_PERMISSIONS = {
    # site_editor：编辑草稿、上传媒体、提交审核。
    "site_editor": frozenset({"create_draft", "upload_media", "submit_review"}),
    # site_reviewer：审核通过或驳回、发布、回滚。
    "site_reviewer": frozenset({"approve", "reject", "publish", "rollback"}),
    # site_admin：以上全部，另含参观时段配置、线索同步重试、
    # 删除申请处理、隐私政策版本发布。
    "site_admin": frozenset(WRITE_ACTIONS),
}

ROLES = tuple(ROLE_PERMISSIONS)


class ForbiddenError(Exception):
    """权限拒绝：HTTP 403 的等价表示。"""

    status_code = 403

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


@dataclass(frozen=True)
class Actor:
    """调用方身份：只用虚构测试数据。"""

    user_id: str
    role: str
    ip: str = "203.0.113.10"


def require_site_permission(action: str, actor: Actor) -> None:
    """统一权限依赖项：未授权一律 403。

    未知角色、未知动作同样拒绝，不静默放行。
    """
    allowed = ROLE_PERMISSIONS.get(actor.role)
    if allowed is None or action not in allowed:
        raise ForbiddenError(
            f"forbidden: role {actor.role!r} may not call {action!r}"
        )
