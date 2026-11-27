"""内容版本内存库：只做权限与审计样品的状态载体。

版本状态流转：draft -> submitted -> approved -> published，
submitted -> rejected，published -> rolled_back。
"""

from __future__ import annotations


class VersionStore:
    """版本字典：version_id -> {submitted_by, status, title}。"""

    def __init__(self) -> None:
        self.versions: dict[str, dict] = {}
        self.settings: dict[str, object] = {}

    def create(self, version_id: str, submitted_by: str, title: str) -> dict:
        if version_id in self.versions:
            raise ValueError(f"version {version_id!r} already exists")
        self.versions[version_id] = {
            "version_id": version_id,
            "submitted_by": submitted_by,
            "status": "draft",
            "title": title,
        }
        return dict(self.versions[version_id])

    def get(self, version_id: str) -> dict:
        if version_id not in self.versions:
            raise KeyError(f"version {version_id!r} not found")
        return self.versions[version_id]

    def snapshot(self, version_id: str) -> dict:
        """审计用快照：返回副本，调用方改库不影响已记哈希。"""
        return dict(self.get(version_id))

    def set_status(self, version_id: str, status: str) -> dict:
        self.get(version_id)["status"] = status
        return dict(self.versions[version_id])
