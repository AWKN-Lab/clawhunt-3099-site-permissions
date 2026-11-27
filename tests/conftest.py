"""共享夹具：只用虚构测试数据（虚构用户 ID 与 TEST-NET IP）。"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.audit import AppConnection  # noqa: E402
from src.endpoints import SiteAdminAPI  # noqa: E402
from src.permissions import Actor  # noqa: E402
from src.versions import VersionStore  # noqa: E402

EDITOR = Actor(user_id="u-editor-01", role="site_editor", ip="203.0.113.11")
REVIEWER = Actor(user_id="u-reviewer-01", role="site_reviewer", ip="203.0.113.12")
REVIEWER2 = Actor(user_id="u-reviewer-02", role="site_reviewer", ip="203.0.113.13")
ADMIN = Actor(user_id="u-admin-01", role="site_admin", ip="203.0.113.14")


@pytest.fixture()
def api():
    conn = AppConnection()
    store = VersionStore()
    yield SiteAdminAPI(conn, store, allow_self_review=False), conn, store
    conn.close()


@pytest.fixture()
def submitted(api):
    """一个已提交待审的版本：提交人是 REVIEWER（u-reviewer-01）。"""
    client, _conn, _store = api
    client.create_draft(EDITOR, "v-1001", "示例稿件标题")
    client.submit_review(EDITOR, "v-1001")
    # 提交人改记为 REVIEWER，以便测“同一用户审自己提交的版本”。
    _store.versions["v-1001"]["submitted_by"] = REVIEWER.user_id
    return api
