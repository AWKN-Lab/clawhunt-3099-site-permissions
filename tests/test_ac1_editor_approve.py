"""AC1：site_editor 调用 approve 返回 403（测试通过）。

site_editor 的权限点只有 create_draft / upload_media / submit_review，
approve / reject / publish / rollback 与 4 个管理动作一律 403，
且被拒绝的调用不写审计行。
"""

from __future__ import annotations

import pytest

from src.permissions import ForbiddenError
from tests.conftest import ADMIN, EDITOR, REVIEWER, REVIEWER2


def test_editor_approve_returns_403(submitted):
    api, conn, _store = submitted
    before = conn.count()
    with pytest.raises(ForbiddenError) as exc:
        api.approve(EDITOR, "v-1001")
    assert exc.value.status_code == 403
    assert conn.count() == before  # 被拒绝的调用不写审计
    assert _store.get("v-1001")["status"] == "submitted"  # 状态未变


@pytest.mark.parametrize(
    "action",
    ["reject", "publish", "rollback", "configure_visit_slots",
     "retry_lead_sync", "handle_delete_request", "publish_privacy_policy"],
)
def test_editor_other_privileged_actions_return_403(api, action):
    client, conn, _store = api
    client.create_draft(EDITOR, "v-2001", "示例稿件标题")
    before = conn.count()
    kwargs = {"version_id": "v-2001"}
    if action == "configure_visit_slots":
        kwargs = {"slots": ["09:00-10:00"]}
    elif action in ("retry_lead_sync",):
        kwargs = {"lead_id": "lead-01"}
    elif action in ("handle_delete_request",):
        kwargs = {"request_id": "req-01"}
    elif action in ("publish_privacy_policy",):
        kwargs = {"policy_version": "2026-01"}
    with pytest.raises(ForbiddenError) as exc:
        getattr(client, action)(EDITOR, **kwargs)
    assert exc.value.status_code == 403
    assert conn.count() == before


def test_reviewer_can_approve_other_users_version(submitted):
    api, conn, _store = submitted
    # 对照：同一版本换一位审核人（REVIEWER2）可以通过。
    result = api.approve(REVIEWER2, "v-1001")
    assert result["status"] == 200
    assert _store.get("v-1001")["status"] == "approved"


def test_admin_can_approve(submitted):
    api, _conn, _store = submitted
    result = api.approve(ADMIN, "v-1001")
    assert result["status"] == 200
    assert _store.get("v-1001")["status"] == "approved"
    # REVIEWER 本人不在此列：自审另见 test_ac2。
    assert REVIEWER.user_id == "u-reviewer-01"
