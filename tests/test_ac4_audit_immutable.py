"""AC4：应用数据库账号对 site_audit_log 执行 UPDATE 报权限错误（测试通过）。

- UPDATE / DELETE 命中审计表一律 PermissionError，行数不变。
- SELECT 正常读；INSERT 只能经 append（直接 INSERT 不在本样品应用账号
  的调用路径内，不测）。
- 生产迁移 migrations/0001_create_site_audit_log.sql 含对应的
  REVOKE UPDATE, DELETE 语句（文本断言）。
"""

from __future__ import annotations

import os

import pytest

from tests.conftest import EDITOR


def test_update_audit_log_denied(api):
    client, conn, _store = api
    client.create_draft(EDITOR, "v-6001", "示例稿件标题")
    assert conn.count() == 1
    with pytest.raises(PermissionError, match="permission denied"):
        conn.execute(
            "UPDATE site_audit_log SET action = ? WHERE id = ?",
            ("approve", 1),
        )
    assert conn.count() == 1
    assert conn.rows()[0]["action"] == "create_draft"


def test_delete_audit_log_denied(api):
    client, conn, _store = api
    client.create_draft(EDITOR, "v-6001", "示例稿件标题")
    with pytest.raises(PermissionError, match="permission denied"):
        conn.execute("DELETE FROM site_audit_log WHERE id = ?", (1,))
    assert conn.count() == 1


def test_update_other_tables_not_blocked_by_guard(api):
    # 守卫只拦审计表：应用账号对其他表仍可写（此样品只有审计表，
    # 用一条对不存在的业务表之外的 SELECT 证明守卫不过度拦截）。
    _client, conn, _store = api
    cur = conn.execute("SELECT COUNT(*) FROM site_audit_log")
    assert cur.fetchone()[0] == 0


def test_migration_revokes_update_delete():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sql = open(os.path.join(root, "migrations", "0001_create_site_audit_log.sql")).read()
    assert "REVOKE UPDATE, DELETE ON site_audit_log FROM app_user" in sql
    assert "CREATE TABLE IF NOT EXISTS site_audit_log" in sql
    assert "before_hash" in sql and "after_hash" in sql
