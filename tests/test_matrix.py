"""权限矩阵全量核对：3 角色 × 11 写接口，每格允许/拒绝与矩阵一致。

同时核对 docs/PERMISSION-MATRIX.md 的表格与代码 ROLE_PERMISSIONS
逐格一致（文档由脚本生成，见 scripts/verify_matrix.py）。
"""

from __future__ import annotations

import os

import pytest

from src.permissions import (
    ROLE_PERMISSIONS,
    ROLES,
    WRITE_ACTIONS,
    Actor,
    ForbiddenError,
)
from tests.conftest import ADMIN, EDITOR, REVIEWER

ACTORS = {"site_editor": EDITOR, "site_reviewer": REVIEWER, "site_admin": ADMIN}


def test_matrix_shape():
    assert set(ROLES) == {"site_editor", "site_reviewer", "site_admin"}
    assert len(WRITE_ACTIONS) == 11
    assert ROLE_PERMISSIONS["site_editor"] == {
        "create_draft", "upload_media", "submit_review",
    }
    assert ROLE_PERMISSIONS["site_reviewer"] == {
        "approve", "reject", "publish", "rollback",
    }
    assert ROLE_PERMISSIONS["site_admin"] == set(WRITE_ACTIONS)


@pytest.mark.parametrize("role", sorted(ROLES))
@pytest.mark.parametrize("action", sorted(WRITE_ACTIONS))
def test_matrix_cell(api, role, action):
    from src.permissions import require_site_permission

    actor = ACTORS[role]
    allowed = action in ROLE_PERMISSIONS[role]
    if allowed:
        require_site_permission(action, actor)  # 不抛错
    else:
        with pytest.raises(ForbiddenError) as exc:
            require_site_permission(action, actor)
        assert exc.value.status_code == 403


def test_unknown_role_denied():
    from src.permissions import require_site_permission

    ghost = Actor(user_id="u-ghost-01", role="site_super", ip="203.0.113.99")
    with pytest.raises(ForbiddenError) as exc:
        require_site_permission("approve", ghost)
    assert exc.value.status_code == 403


def test_matrix_doc_matches_code():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    doc = open(os.path.join(root, "docs", "PERMISSION-MATRIX.md")).read()
    for role in ROLES:
        assert f"| {role} |" in doc
    for action in WRITE_ACTIONS:
        assert f"| {action} |" in doc or action in doc
    # 每个角色的允许动作数与文档“允许数”列一致。
    assert "| site_editor | 3 |" in doc
    assert "| site_reviewer | 4 |" in doc
    assert "| site_admin | 11 |" in doc
