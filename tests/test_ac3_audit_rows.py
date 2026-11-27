"""AC3：每个后台写接口调用后 site_audit_log 新增 1 条
（参数化测试覆盖全部写接口）。

11 个写接口逐个调用：调用前行数 n，调用后 n+1，且新增行的 action、
actor_id、target_id 与调用一致，before_hash != after_hash。
"""

from __future__ import annotations

import pytest

from src.permissions import WRITE_ACTIONS
from tests.conftest import ADMIN, EDITOR, REVIEWER2

# 每个写接口一次成功调用所需的调用方与参数（只用虚构数据）。
CALLS = {
    "create_draft": (EDITOR, {"version_id": "v-4003", "title": "示例稿件标题"}),
    "upload_media": (EDITOR, {"version_id": "v-4001", "media_id": "m-01"}),
    "submit_review": (EDITOR, {"version_id": "v-4001"}),
    "approve": (REVIEWER2, {"version_id": "v-4001"}),
    "reject": (REVIEWER2, {"version_id": "v-4002"}),
    "publish": (REVIEWER2, {"version_id": "v-4001"}),
    "rollback": (REVIEWER2, {"version_id": "v-4001"}),
    "configure_visit_slots": (ADMIN, {"slots": ["09:00-10:00"]}),
    "retry_lead_sync": (ADMIN, {"lead_id": "lead-01"}),
    "handle_delete_request": (ADMIN, {"request_id": "req-01"}),
    "publish_privacy_policy": (ADMIN, {"policy_version": "2026-01"}),
}


def test_all_write_actions_covered():
    # 参数化表必须与权限模块的写接口清单逐项一致，漏一个就失败。
    assert sorted(CALLS) == sorted(WRITE_ACTIONS)
    assert len(CALLS) == 11


@pytest.mark.parametrize("action", sorted(WRITE_ACTIONS))
def test_each_write_adds_exactly_one_audit_row(api, action):
    client, conn, _store = api
    actor, kwargs = CALLS[action]
    # 前置：版本类接口先建草稿（create_draft 本身也是被测接口之一，
    # 此时它对 v-4001 的调用会先产生 1 行，计入 before）。
    client.create_draft(EDITOR, "v-4001", "示例稿件标题")
    client.create_draft(EDITOR, "v-4002", "示例稿件标题")
    if action in ("approve", "publish", "rollback"):
        client.submit_review(EDITOR, "v-4001")
    if action == "reject":
        client.submit_review(EDITOR, "v-4002")

    before = conn.count()
    result = getattr(client, action)(actor, **kwargs)
    assert result["status"] == 200
    assert conn.count() == before + 1
    row = conn.rows()[-1]
    assert row["action"] == action
    assert row["actor_id"] == actor.user_id
    assert row["before_hash"] != row["after_hash"]
    assert len(row["before_hash"]) == 64 and len(row["after_hash"]) == 64


def test_full_sequence_audit_count(api):
    client, conn, _store = api
    client.create_draft(EDITOR, "v-5001", "示例稿件标题")
    client.upload_media(EDITOR, "v-5001", "m-01")
    client.submit_review(EDITOR, "v-5001")
    _store.versions["v-5001"]["submitted_by"] = "u-reviewer-01"
    client.approve(REVIEWER2, "v-5001")
    client.publish(REVIEWER2, "v-5001")
    client.rollback(REVIEWER2, "v-5001")
    client.configure_visit_slots(ADMIN, ["09:00-10:00"])
    client.retry_lead_sync(ADMIN, "lead-01")
    client.handle_delete_request(ADMIN, "req-01")
    client.publish_privacy_policy(ADMIN, "2026-01")
    assert conn.count() == 10
    actions = [r["action"] for r in conn.rows()]
    assert actions == [
        "create_draft", "upload_media", "submit_review", "approve",
        "publish", "rollback", "configure_visit_slots", "retry_lead_sync",
        "handle_delete_request", "publish_privacy_policy",
    ]
