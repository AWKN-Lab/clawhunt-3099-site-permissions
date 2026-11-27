#!/usr/bin/env python3
"""变异自证：两处关键守卫被删后，对应 AC 测试必须变红。

- A 相：原样跑全量 pytest，期望 exit 0。
- B1 相：复制整仓到临时目录，只把 site_editor 的权限点里加 approve，
  跑 tests/test_ac1_editor_approve.py，期望 exit != 0。
- B2 相：复制整仓到临时目录，只把 _write 里的审计 append 删掉，
  跑 tests/test_ac3_audit_rows.py，期望 exit != 0。
- C 相：原样重跑全量 pytest，期望 exit 0。
- 全程不改仓库内的源文件：前后各算一次 SHA256 并打印。
- 本脚本只打印结果；调用方把原始 stdout 存入 evidence/mutation-check-20261127.log。
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PERMISSIONS = os.path.join(ROOT, "src", "permissions.py")
ENDPOINTS = os.path.join(ROOT, "src", "endpoints.py")

MUTATION_B1_OLD = '"site_editor": frozenset({"create_draft", "upload_media", "submit_review"}),'
MUTATION_B1_NEW = '"site_editor": frozenset({"create_draft", "upload_media", "submit_review", "approve"}),'

MUTATION_B2_OLD = """        require_site_permission(action, actor)
        self.conn.append("""
MUTATION_B2_NEW = """        require_site_permission(action, actor)
        if False:
            self.conn.append("""


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def run(cmd: list[str], cwd: str) -> tuple[int, str]:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return proc.returncode, proc.stdout + proc.stderr


def mutated_copy(mutations: list[tuple[str, str, str]]) -> str:
    """复制整仓到临时目录并应用变异（path, old, new）。"""
    tmp = tempfile.mkdtemp(prefix="clawhunt-3099-mutation-")
    shutil.copytree(
        ROOT, tmp, dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(".venv", "__pycache__", ".git"),
    )
    for rel, old, new in mutations:
        path = os.path.join(tmp, rel)
        text = open(path, encoding="utf-8").read()
        assert old in text, f"mutation anchor not found in {rel}"
        open(path, "w", encoding="utf-8").write(text.replace(old, new, 1))
    return tmp


def main() -> int:
    perm_before = sha256(PERMISSIONS)
    endpoints_before = sha256(ENDPOINTS)
    print(f"permissions.py sha256 before: {perm_before}")
    print(f"endpoints.py sha256 before: {endpoints_before}")

    print("=== PHASE A: 原样全量 pytest ===")
    code_a, out_a = run([sys.executable, "-m", "pytest", "-q"], cwd=ROOT)
    print(out_a, end="")
    print(f"PHASE A exit={code_a}")
    if code_a != 0:
        print("MUTATION CHECK: FAIL (A 相本应全过)")
        return 1

    print("=== PHASE B1: 变异（site_editor 加 approve）跑 test_ac1 ===")
    tmp_b1 = mutated_copy([("src/permissions.py", MUTATION_B1_OLD, MUTATION_B1_NEW)])
    code_b1, out_b1 = run(
        [sys.executable, "-m", "pytest", "-q", "tests/test_ac1_editor_approve.py"],
        cwd=tmp_b1,
    )
    print(out_b1, end="")
    print(f"PHASE B1 exit={code_b1}")
    shutil.rmtree(tmp_b1, ignore_errors=True)
    if code_b1 == 0:
        print("MUTATION CHECK: FAIL (B1 相本应变红：editor approve 未被拦住)")
        return 1

    print("=== PHASE B2: 变异（删审计 append）跑 test_ac3 ===")
    tmp_b2 = mutated_copy([("src/endpoints.py", MUTATION_B2_OLD, MUTATION_B2_NEW)])
    code_b2, out_b2 = run(
        [sys.executable, "-m", "pytest", "-q", "tests/test_ac3_audit_rows.py"],
        cwd=tmp_b2,
    )
    print(out_b2, end="")
    print(f"PHASE B2 exit={code_b2}")
    shutil.rmtree(tmp_b2, ignore_errors=True)
    if code_b2 == 0:
        print("MUTATION CHECK: FAIL (B2 相本应变红：审计行未新增未被发现)")
        return 1

    print("=== PHASE C: 原样重跑全量 pytest ===")
    code_c, out_c = run([sys.executable, "-m", "pytest", "-q"], cwd=ROOT)
    print(out_c, end="")
    print(f"PHASE C exit={code_c}")
    if code_c != 0:
        print("MUTATION CHECK: FAIL (C 相本应全过)")
        return 1

    perm_after = sha256(PERMISSIONS)
    endpoints_after = sha256(ENDPOINTS)
    print(f"permissions.py sha256 after: {perm_after}")
    print(f"endpoints.py sha256 after: {endpoints_after}")
    if perm_before != perm_after or endpoints_before != endpoints_after:
        print("MUTATION CHECK: FAIL (源文件被变异脚本改动)")
        return 1

    print("MUTATION CHECK: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
