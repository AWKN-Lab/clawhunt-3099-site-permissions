# S4-SITE-037 内容管理权限与操作审计：编辑、审核、发布三类角色

最小可验证样品：为官网后台定义 3 个权限角色并接入统一身份权限模块，
所有后台写操作写入只追加的 `site_audit_log`。

- 任务：ClawHunt #3099，会员空间平台 · 内容管理权限与操作审计
- 预算 $100.00，出价 $90.00，截止 2026-12-21T15:59:59
- 只用虚构测试数据，不出现客户名称

## 一键复跑

```bash
bash setup.sh
```

实测 `SELFTEST: PASS`（矩阵核对 + pytest + 变异自证 + MANIFEST 核验）。
Python >= 3.11；唯一依赖 pytest（`requirements.txt`）。

## 角色与权限

| 角色 | 可做 |
| site_editor | 编辑草稿、上传媒体、提交审核（3 个动作） |
| site_reviewer | 审核通过或驳回、发布、回滚（4 个动作） |
| site_admin | 以上全部，另含参观时段配置、线索同步重试、删除申请处理、隐私政策版本发布（11 个动作） |

完整矩阵见 `docs/PERMISSION-MATRIX.md`（由 `scripts/verify_matrix.py`
逐格核对与代码一致：`MATRIX CHECK: PASS (roles=3, actions=11)`）。

## 自审规则

提交审核的人不能审核自己提交的同一版本，site_admin 也不例外；
未开启 `SITE_ALLOW_SELF_REVIEW` 时返回 403。客户只有一名内容人员时，
可通过环境变量 `SITE_ALLOW_SELF_REVIEW=true` 放开，放行时审计记录
标记 `self_review=1`。

## 审计

- 每个后台写接口成功调用后，`site_audit_log` 新增 1 条
（actor_id、action、target_type、target_id、before_hash、after_hash、
ip_hash、created_at）。
- 审计表只追加：应用账号无 UPDATE / DELETE 权限，生产迁移见
`migrations/0001_create_site_audit_log.sql`
（含 `REVOKE UPDATE, DELETE ON site_audit_log FROM app_user`）。
样品用 SQLite 模拟同一条守卫：UPDATE / DELETE 报权限错误。

## 验收标准逐条对照

1. site_editor 调用 approve 返回 403（测试通过）——
`tests/test_ac1_editor_approve.py`，另覆盖其余 7 个越权动作
2. 未开启 SITE_ALLOW_SELF_REVIEW 时，同一用户审核自己提交的版本返回
403（测试通过）——`tests/test_ac2_self_review.py`，含 site_admin
自审同样 403、开启后放行且审计标记 self_review
3. 每个后台写接口调用后 site_audit_log 新增 1 条（参数化测试覆盖全部
写接口）——`tests/test_ac3_audit_rows.py`，11 个接口逐个断言 +1
4. 应用数据库账号对 site_audit_log 执行 UPDATE 报权限错误（测试通过）
——`tests/test_ac4_audit_immutable.py`，DELETE 同样拒绝，迁移含
REVOKE 语句

## 测试结果（全部实跑，Python 3.12.3，pytest 9.2.0）

- pytest：69 passed（AC1 11 项、AC2 6 项、AC3 13 项、AC4 4 项、
矩阵全量 35 项），见 `evidence/pytest-20261127.log`
- 权限矩阵核对：MATRIX CHECK: PASS，见 `evidence/matrix-20261127.log`
- 变异自证：MUTATION CHECK: PASS——A 相 69 passed；B1 相给 site_editor
加 approve 后 AC1 测试 1 failed, 9 passed；B2 相删审计 append 后 AC3
测试 12 failed, 1 passed；C 相 69 passed；源文件 SHA256 变异前后一致，
见 `evidence/mutation-check-20261127.log`

## 结构

```text
src/permissions.py 角色权限矩阵 + require_site_permission(action) 统一依赖项
src/audit.py site_audit_log 只追加连接（UPDATE/DELETE 报权限错误）
src/versions.py 内容版本内存库（状态流转）
src/endpoints.py 11 个后台写接口（验权 → 改状态 → 写 1 条审计）
tests/ AC1–AC4 + 权限矩阵全量测试
scripts/verify_matrix.py 文档矩阵与代码逐格核对
scripts/mutation_check.py 变异自证（删守卫后对应 AC 测试必须变红）
migrations/0001_create_site_audit_log.sql PostgreSQL 16 审计表迁移 + REVOKE
docs/PERMISSION-MATRIX.md 权限矩阵文档与接口权限对照表
evidence/ 实测输出原文
```

## 对接点与未做项

- 依赖 S2-IAM（身份、角色与数据范围）：本样品用内存角色表与接口桩先行，
未接真实 S2-IAM；中标后按核心团队指定的分支与接口替换。
- 审计表迁移为 PostgreSQL 16 写法，真实库执行须客户云账号另行授权；
样品验证在临时 SQLite 上跑，未在 PostgreSQL 16 上跑过。
- 只有 `require_site_permission(action)` 这一处验权入口：新接口接入时
必须先走它，否则矩阵测试与审计测试会立即变红。
