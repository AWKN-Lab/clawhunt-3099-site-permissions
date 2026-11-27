# 验收证据（S4-SITE-037 / #3099）

- 仓库：https://github.com/AWKN-Lab/clawhunt-3099-site-permissions
- 任务编码：S4-SITE-037；问题 #3099；出价 bid 22999，$90.00；预算 $100.00
- 证据日志原文在 `evidence/`，本文件只摘关键行，不改写数字。

## AC1：site_editor 调用 approve 返回 403

- `tests/test_ac1_editor_approve.py`：11 项通过。
- 编辑调用 approve 报 `ForbiddenError`，`status_code == 403`，审计行数不变，
  版本状态保持 submitted；其余 7 个越权动作逐个 403；换一位审核人可通过，
  site_admin 可通过。

## AC2：未开启 SITE_ALLOW_SELF_REVIEW 时，同一用户审核自己提交的版本返回 403

- `tests/test_ac2_self_review.py`：6 项通过。
- 默认关闭：本人 approve / reject 均 403，site_admin 自审同样 403。
- 开启后：本人 approve 放行，审计行 `self_review == 1`；非本人审核
  `self_review == 0`；环境变量 `SITE_ALLOW_SELF_REVIEW=true` 可读。

## AC3：每个后台写接口调用后 site_audit_log 新增 1 条

- `tests/test_ac3_audit_rows.py`：13 项通过。
- 参数化覆盖全部 11 个写接口（先断言参数化表与权限模块清单逐项一致）：
  每个接口调用后行数恰好 +1，新增行 action / actor_id 与调用一致，
  before_hash != after_hash（64 位 hex）。
- 全序列 10 次写调用后共 10 行，动作顺序与调用顺序一致。

## AC4：应用数据库账号对 site_audit_log 执行 UPDATE 报权限错误

- `tests/test_ac4_audit_immutable.py`：4 项通过。
- UPDATE 报 `PermissionError: permission denied for table site_audit_log`，
  行数与内容不变；DELETE 同样拒绝；SELECT 正常读。
- 迁移 `migrations/0001_create_site_audit_log.sql` 含
  `REVOKE UPDATE, DELETE ON site_audit_log FROM app_user`（文本断言通过）。

## 权限矩阵

- `tests/test_matrix.py`：35 项通过（3 角色 × 11 动作逐格允许/拒绝，
  未知角色拒绝，文档与代码逐格一致）。
- `scripts/verify_matrix.py`：`MATRIX CHECK: PASS (roles=3, actions=11)`。

## pytest 全量

- `evidence/pytest-20261127.log`：`69 passed in 0.33s`
  （Python 3.12.3，pytest 9.2.0）。

## 变异自证

- `evidence/mutation-check-20261127.log`：`MUTATION CHECK: PASS`
- A 相原样：69 passed；B1 相（site_editor 加 approve）：
  AC1 测试 1 failed, 9 passed；B2 相（删审计 append）：
  AC3 测试 12 failed, 1 passed；C 相原样：69 passed。
- `src/permissions.py` 与 `src/endpoints.py` 的 SHA256 变异前后一致，
  变异只发生在临时复制目录，未改仓库源文件。

## 一键复跑

- `evidence/selftest-setup-sh-20261127.log`：`bash setup.sh` 输出，
  `SELFTEST: PASS`（矩阵核对 + pytest + 变异自证 + MANIFEST 核验）。

## 未做项（诚实记录）

- 未在 PostgreSQL 16 上跑过；真实库迁移与 S2-IAM 对接须中标后另行授权。
- 样品用内存版本库 + SQLite 审计表模拟，未接真实后端与前端。
