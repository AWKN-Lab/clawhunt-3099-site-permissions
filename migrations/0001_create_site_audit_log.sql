-- S4-SITE-037 site_audit_log：只追加审计表（PostgreSQL 16）。
-- 业务表通用字段约定见任务描述；本迁移只建审计表。
-- 应用账号 app_user：只能 INSERT 与 SELECT；UPDATE / DELETE 已收回。
-- 审计行由后端接口在写操作成功后写入（actor_id、action、target_type、
-- target_id、before_hash、after_hash、ip_hash、created_at）。

CREATE TABLE IF NOT EXISTS site_audit_log (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    actor_id TEXT NOT NULL,
    action TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_id TEXT NOT NULL,
    before_hash TEXT NOT NULL,
    after_hash TEXT NOT NULL,
    ip_hash TEXT NOT NULL,
    self_review BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_site_audit_log_target
    ON site_audit_log (target_type, target_id, created_at);
CREATE INDEX IF NOT EXISTS idx_site_audit_log_actor
    ON site_audit_log (actor_id, created_at);

-- 审计表只追加：收回应用账号的 UPDATE 与 DELETE 权限。
-- AC4 的等价验证见 tests/test_ac4_audit_immutable.py
-- （样品用 SQLite 模拟同一条守卫：UPDATE / DELETE 报权限错误）。
REVOKE UPDATE, DELETE ON site_audit_log FROM app_user;
GRANT SELECT, INSERT ON site_audit_log TO app_user;
