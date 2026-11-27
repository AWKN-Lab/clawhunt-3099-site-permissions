"""11 个后台写接口：每个接口统一走 require_site_permission(action) 验权，
成功后恰好写 1 条 site_audit_log。

自审规则：审核动作（approve / reject）上，提交人不能审自己提交的
同一版本，site_admin 也不例外；只有环境变量 SITE_ALLOW_SELF_REVIEW=true
时放行，放行时审计记录标记 self_review=1。
"""

from __future__ import annotations

import os

from src.audit import AppConnection
from src.permissions import (
    REVIEW_ACTIONS,
    Actor,
    ForbiddenError,
    require_site_permission,
)
from src.versions import VersionStore


def allow_self_review_from_env() -> bool:
    return os.environ.get("SITE_ALLOW_SELF_REVIEW", "").lower() == "true"


class SiteAdminAPI:
    """官网后台写接口（样品实现：内存版本库 + SQLite 审计表）。"""

    def __init__(
        self,
        conn: AppConnection,
        store: VersionStore,
        *,
        allow_self_review: bool | None = None,
    ) -> None:
        self.conn = conn
        self.store = store
        self.allow_self_review = (
            allow_self_review
            if allow_self_review is not None
            else allow_self_review_from_env()
        )

    # -- 通用写路径 -----------------------------------------------------
    def _write(
        self,
        actor: Actor,
        action: str,
        target_type: str,
        target_id: str,
        before_state: object,
        after_state: object,
        *,
        self_review: bool = False,
    ) -> dict:
        require_site_permission(action, actor)
        self.conn.append(
            actor_id=actor.user_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            before_state=before_state,
            after_state=after_state,
            ip=actor.ip,
            self_review=self_review,
        )
        return {"status": 200, "action": action, "target_id": target_id}

    def _review_guard(self, actor: Actor, action: str, version_id: str) -> bool:
        """自审检查：返回本次是否属于放行的自审（供审计标记）。

        同一用户审自己提交的版本且未开启 SITE_ALLOW_SELF_REVIEW 时报 403。
        """
        if action not in REVIEW_ACTIONS:
            return False
        version = self.store.get(version_id)
        is_self = actor.user_id == version["submitted_by"]
        if is_self and not self.allow_self_review:
            raise ForbiddenError(
                "forbidden: reviewer may not review a version "
                "submitted by themselves"
            )
        return bool(is_self and self.allow_self_review)

    # -- 编辑类（site_editor） ------------------------------------------
    def create_draft(self, actor: Actor, version_id: str, title: str) -> dict:
        require_site_permission("create_draft", actor)
        before: dict = {}
        created = self.store.create(version_id, actor.user_id, title)
        return self._write(
            actor, "create_draft", "version", version_id, before, created
        )

    def upload_media(self, actor: Actor, version_id: str, media_id: str) -> dict:
        require_site_permission("upload_media", actor)
        before = self.store.snapshot(version_id)
        after = dict(before, media_id=media_id)
        return self._write(
            actor, "upload_media", "version", version_id, before, after
        )

    def submit_review(self, actor: Actor, version_id: str) -> dict:
        require_site_permission("submit_review", actor)
        before = self.store.snapshot(version_id)
        after = self.store.set_status(version_id, "submitted")
        return self._write(
            actor, "submit_review", "version", version_id, before, after
        )

    # -- 审核类（site_reviewer） ----------------------------------------
    def approve(self, actor: Actor, version_id: str) -> dict:
        require_site_permission("approve", actor)
        self_review = self._review_guard(actor, "approve", version_id)
        before = self.store.snapshot(version_id)
        after = self.store.set_status(version_id, "approved")
        return self._write(
            actor, "approve", "version", version_id, before, after,
            self_review=self_review,
        )

    def reject(self, actor: Actor, version_id: str) -> dict:
        require_site_permission("reject", actor)
        self_review = self._review_guard(actor, "reject", version_id)
        before = self.store.snapshot(version_id)
        after = self.store.set_status(version_id, "rejected")
        return self._write(
            actor, "reject", "version", version_id, before, after,
            self_review=self_review,
        )

    def publish(self, actor: Actor, version_id: str) -> dict:
        require_site_permission("publish", actor)
        before = self.store.snapshot(version_id)
        after = self.store.set_status(version_id, "published")
        return self._write(
            actor, "publish", "version", version_id, before, after
        )

    def rollback(self, actor: Actor, version_id: str) -> dict:
        require_site_permission("rollback", actor)
        before = self.store.snapshot(version_id)
        after = self.store.set_status(version_id, "rolled_back")
        return self._write(
            actor, "rollback", "version", version_id, before, after
        )

    # -- 管理类（仅 site_admin） ----------------------------------------
    def configure_visit_slots(self, actor: Actor, slots: list) -> dict:
        require_site_permission("configure_visit_slots", actor)
        before = dict(self.store.settings)
        self.store.settings["visit_slots"] = list(slots)
        after = dict(self.store.settings)
        return self._write(
            actor, "configure_visit_slots", "settings", "visit_slots",
            before, after,
        )

    def retry_lead_sync(self, actor: Actor, lead_id: str) -> dict:
        require_site_permission("retry_lead_sync", actor)
        before = {"lead_id": lead_id, "sync": "failed"}
        after = {"lead_id": lead_id, "sync": "retried"}
        return self._write(
            actor, "retry_lead_sync", "lead", lead_id, before, after
        )

    def handle_delete_request(self, actor: Actor, request_id: str) -> dict:
        require_site_permission("handle_delete_request", actor)
        before = {"request_id": request_id, "status": "pending"}
        after = {"request_id": request_id, "status": "handled"}
        return self._write(
            actor, "handle_delete_request", "delete_request", request_id,
            before, after,
        )

    def publish_privacy_policy(self, actor: Actor, policy_version: str) -> dict:
        require_site_permission("publish_privacy_policy", actor)
        before = dict(self.store.settings)
        self.store.settings["privacy_policy"] = policy_version
        after = dict(self.store.settings)
        return self._write(
            actor, "publish_privacy_policy", "settings", "privacy_policy",
            before, after,
        )
