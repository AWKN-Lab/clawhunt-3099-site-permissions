"""site_audit_log：只追加审计表（应用账号视角）。

- 表结构与生产迁移一致，见 migrations/0001_create_site_audit_log.sql。
- 应用账号只能 INSERT（经 append）与 SELECT；UPDATE / DELETE 一律拒绝，
  与生产库里 REVOKE UPDATE, DELETE ON site_audit_log FROM app_user 等价。
  本样品用 SQLite 模拟：AppConnection.execute 在 SQL 层拦截针对
  site_audit_log 的 UPDATE / DELETE，报 PermissionError。
- 每行含 before_hash / after_hash（目标状态的 SHA256），self_review 标记
  SITE_ALLOW_SELF_REVIEW=true 下放行的自审。
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from typing import Any

AUDIT_TABLE = "site_audit_log"

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS {AUDIT_TABLE} (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_id TEXT NOT NULL,
    action TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_id TEXT NOT NULL,
    before_hash TEXT NOT NULL,
    after_hash TEXT NOT NULL,
    ip_hash TEXT NOT NULL,
    self_review INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def hash_state(state: Any) -> str:
    """目标状态的规范哈希：JSON 排序键后取 SHA256。"""
    canonical = json.dumps(state, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class AppConnection:
    """应用数据库账号的连接：审计表只追加，UPDATE / DELETE 拒绝。"""

    def __init__(self, path: str = ":memory:") -> None:
        self._conn = sqlite3.connect(path)
        self._conn.execute(SCHEMA)
        self._conn.commit()

    def append(
        self,
        *,
        actor_id: str,
        action: str,
        target_type: str,
        target_id: str,
        before_state: Any,
        after_state: Any,
        ip: str,
        self_review: bool = False,
    ) -> int:
        cur = self._conn.execute(
            f"""INSERT INTO {AUDIT_TABLE}
                (actor_id, action, target_type, target_id,
                 before_hash, after_hash, ip_hash, self_review)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                actor_id,
                action,
                target_type,
                target_id,
                hash_state(before_state),
                hash_state(after_state),
                hashlib.sha256(ip.encode("utf-8")).hexdigest(),
                1 if self_review else 0,
            ),
        )
        self._conn.commit()
        return int(cur.lastrowid)

    def execute(self, sql: str, params: tuple = ()):
        """应用账号执行 SQL：命中审计表的 UPDATE / DELETE 报权限错误。"""
        normalized = " ".join(sql.strip().split()).upper()
        if AUDIT_TABLE.upper() in normalized and (
            normalized.startswith("UPDATE") or normalized.startswith("DELETE")
        ):
            raise PermissionError(
                "permission denied for table site_audit_log "
                "(app account has no UPDATE/DELETE on site_audit_log)"
            )
        cur = self._conn.execute(sql, params)
        self._conn.commit()
        return cur

    def count(self) -> int:
        cur = self._conn.execute(f"SELECT COUNT(*) FROM {AUDIT_TABLE}")
        return int(cur.fetchone()[0])

    def rows(self) -> list[dict]:
        cur = self._conn.execute(
            f"""SELECT id, actor_id, action, target_type, target_id,
                       before_hash, after_hash, ip_hash, self_review
                FROM {AUDIT_TABLE} ORDER BY id"""
        )
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]

    def close(self) -> None:
        self._conn.close()
