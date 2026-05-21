# -*- coding: utf-8 -*-
"""
统一测试入口
============
依次运行：
1. test_smoke.py     烟雾测试（结构 + 单元）
2. test_integration.py   集成测试（真实数据流）

用法：
    python tests/run_all.py
    python -m tests.run_all
"""

import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def run(name, script):
    print()
    print("█" * 60)
    print(f"  开始：{name}")
    print("█" * 60)
    result = subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "tests" / script)],
        cwd=str(PROJECT_ROOT),
    )
    return result.returncode == 0


def main():
    smoke_ok = run("烟雾测试", "test_smoke.py")
    integration_ok = run("集成测试", "test_integration.py")

    print()
    print("=" * 60)
    print("总结")
    print("=" * 60)
    print(f"  烟雾测试: {'✅ 通过' if smoke_ok else '❌ 失败'}")
    print(f"  集成测试: {'✅ 通过' if integration_ok else '❌ 失败'}")

    sys.exit(0 if (smoke_ok and integration_ok) else 1)


if __name__ == "__main__":
    main()
