#!/usr/bin/env python3
"""核对 docs/PERMISSION-MATRIX.md 与 src/permissions.py 的矩阵逐格一致。

- 从代码读 ROLE_PERMISSIONS，生成期望的矩阵行。
- 逐行检查文档含有该行；角色允许数同样核对。
- 只打印结果；调用方把原始 stdout 存入 evidence/matrix-20261127.log。
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.permissions import ROLE_PERMISSIONS, ROLES, WRITE_ACTIONS  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def expected_rows() -> list[str]:
    rows = []
    for action in WRITE_ACTIONS:
        cells = [
            "Y" if action in ROLE_PERMISSIONS[role] else "-"
            for role in ROLES
        ]
        rows.append(f"| {action} | " + " | ".join(cells) + " |")
    return rows


def main() -> int:
    doc_path = os.path.join(ROOT, "docs", "PERMISSION-MATRIX.md")
    doc = open(doc_path, encoding="utf-8").read()
    failures = []
    for row in expected_rows():
        if row not in doc:
            failures.append(f"missing row: {row}")
    for role in ROLES:
        expect = f"| {role} | {len(ROLE_PERMISSIONS[role])} |"
        if expect not in doc:
            failures.append(f"missing count row: {expect}")
    if failures:
        print("MATRIX CHECK: FAIL")
        for failure in failures:
            print(f"  {failure}")
        return 1
    print(
        "MATRIX CHECK: PASS "
        f"(roles={len(ROLES)}, actions={len(WRITE_ACTIONS)})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
