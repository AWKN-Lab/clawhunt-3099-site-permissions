# 权限矩阵（S4-SITE-037）

由 `src/permissions.py` 的 `ROLE_PERMISSIONS` 生成，
`scripts/verify_matrix.py` 逐格核对本文档与代码一致。

## 角色允许数

| 角色 | 允许数 |
| site_editor | 3 |
| site_reviewer | 4 |
| site_admin | 11 |

## 矩阵（Y = 允许，- = 拒绝 403）

| 动作 | site_editor | site_reviewer | site_admin |
| create_draft | Y | - | Y |
| upload_media | Y | - | Y |
| submit_review | Y | - | Y |
| approve | - | Y | Y |
| reject | - | Y | Y |
| publish | - | Y | Y |
| rollback | - | Y | Y |
| configure_visit_slots | - | - | Y |
| retry_lead_sync | - | - | Y |
| handle_delete_request | - | - | Y |
| publish_privacy_policy | - | - | Y |

## 自审规则

- 审核动作（approve / reject）：提交人不能审核自己提交的同一版本，
  site_admin 也不例外；未开启 `SITE_ALLOW_SELF_REVIEW` 时返回 403。
- 客户只有一名内容人员时，可通过环境变量 `SITE_ALLOW_SELF_REVIEW=true`
  放开，放行时审计记录标记 `self_review=1`。

## 审计

- 每个后台写接口成功调用后，`site_audit_log` 新增 1 条
  （actor_id、action、target_type、target_id、before_hash、after_hash、
  ip_hash、created_at）。
- 审计表只追加：应用账号无 UPDATE / DELETE 权限
  （见 `migrations/0001_create_site_audit_log.sql`）。
