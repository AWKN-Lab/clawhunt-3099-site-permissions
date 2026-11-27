"""AC2：未开启 SITE_ALLOW_SELF_REVIEW 时，同一用户审核自己提交的版本返回 403。

- 默认（allow_self_review=False）：提交人本人 approve / reject 均 403，
  site_admin 也不例外（ADMIN 以提交人身份审自己的版本同样 403）。
- 开启后（allow_self_review=True）：本人审核放行，审计行标记 self_review=1。
"""

from __future__ import annotations

import pytest

from src.audit import AppConnection
from src.endpoints import SiteAdminAPI
from src.permissions import Actor, ForbiddenError
from src.versions import VersionStore
from tests.conftest import ADMIN, EDITOR, REVIEWER


def test_self_approve_forbidden_when_flag_off(submitted):
    api, conn, _store = submitted
    before = conn.count()
    with pytest.raises(ForbiddenError) as exc:
        api.approve(REVIEWER, "v-1001")
    assert exc.value.status_code == 403
    assert conn.count() == before
    assert _store.get("v-1001")["status"] == "submitted"


def test_self_reject_forbidden_when_flag_off(submitted):
    api, _conn, _store = submitted
    with pytest.raises(ForbiddenError) as exc:
        api.reject(REVIEWER, "v-1001")
    assert exc.value.status_code == 403
    assert _store.get("v-1001")["status"] == "submitted"


def test_self_review_forbidden_even_for_admin():
    conn = AppConnection()
    store = VersionStore()
    try:
        api = SiteAdminAPI(conn, store, allow_self_review=False)
        api.create_draft(ADMIN, "v-3001", "示例稿件标题")
        api.submit_review(ADMIN, "v-3001")
        with pytest.raises(ForbiddenError) as exc:
            api.approve(ADMIN, "v-3001")
        assert exc.value.status_code == 403
        assert store.get("v-3001")["status"] == "submitted"
    finally:
        conn.close()


def test_self_approve_allowed_when_flag_on_and_marked(submitted):
    _api, conn, store = submitted
    api = SiteAdminAPI(conn, store, allow_self_review=True)
    result = api.approve(REVIEWER, "v-1001")
    assert result["status"] == 200
    assert store.get("v-1001")["status"] == "approved"
    rows = [r for r in conn.rows() if r["action"] == "approve"]
    assert len(rows) == 1
    assert rows[0]["self_review"] == 1


def test_non_self_approve_not_marked_self_review(submitted):
    from tests.conftest import REVIEWER2

    api, conn, _store = submitted
    api.approve(REVIEWER2, "v-1001")
    rows = [r for r in conn.rows() if r["action"] == "approve"]
    assert len(rows) == 1
    assert rows[0]["self_review"] == 0


def test_flag_reads_env_variable(monkeypatch):
    monkeypatch.setenv("SITE_ALLOW_SELF_REVIEW", "true")
    conn = AppConnection()
    store = VersionStore()
    try:
        api = SiteAdminAPI(conn, store)  # 不传参，从环境变量读
        assert api.allow_self_review is True
        api.create_draft(EDITOR, "v-3002", "示例稿件标题")
        api.submit_review(EDITOR, "v-3002")
        store.versions["v-3002"]["submitted_by"] = REVIEWER.user_id
        assert api.approve(REVIEWER, "v-3002")["status"] == 200
    finally:
        conn.close()
