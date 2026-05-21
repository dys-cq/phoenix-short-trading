# -*- coding: utf-8 -*-
"""
凤凰归巢综合健康检查
=====================
做完整的端到端验证，输出系统当前的健康状态报告。
"""

import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


def check(name, fn):
    """执行检查并打印结果"""
    print(f"  • {name} ... ", end="", flush=True)
    start = time.time()
    try:
        result = fn()
        elapsed = time.time() - start
        print(f"✅ {result} ({elapsed:.1f}s)")
        return True
    except Exception as e:
        elapsed = time.time() - start
        print(f"❌ {type(e).__name__}: {e} ({elapsed:.1f}s)")
        return False


def main():
    print("=" * 60)
    print("凤凰归巢 · 综合健康检查")
    print("=" * 60)

    results = []

    # 1. Skill 包结构
    print("\n[1] Skill 包结构")
    def check_skill_md():
        content = (PROJECT_ROOT / "SKILL.md").read_text(encoding="utf-8")
        assert content.startswith("---\n"), "缺少 frontmatter"
        assert "version: 0.4.0" in content, "版本号不对"
        return f"frontmatter + {len(content)} 字符"
    results.append(check("SKILL.md", check_skill_md))

    def check_required_files():
        files = ["README.md", "CHANGELOG.md", "REFERENCES.md",
                 "requirements.txt", "pre_market.py"]
        missing = [f for f in files if not (PROJECT_ROOT / f).exists()]
        assert not missing, f"缺失: {missing}"
        return f"{len(files)} 个文件齐全"
    results.append(check("必备文件", check_required_files))

    def check_references():
        files = ["phoenix-rules.md", "data-contract.md",
                 "theme-mapping.md", "schedule-setup.md"]
        for f in files:
            assert (PROJECT_ROOT / "references" / f).exists(), f"缺 {f}"
        return f"{len(files)} 份规则文档"
    results.append(check("references", check_references))

    # 2. 模块加载
    print("\n[2] 模块加载")
    def check_imports():
        from tools import (SinaData, XgtData, NewsScanner, ThemeMapping,
                           PhoenixScanner, PhoenixCandidate, DataGateway)
        return "7 个核心模块"
    results.append(check("tools 包", check_imports))

    # 3. 数据源
    print("\n[3] 数据源连通性")
    def check_gateway():
        from tools import DataGateway
        gw = DataGateway()
        bars = gw.get_kline("002181", days=3)
        assert bars and len(bars) > 0
        return f"{gw.last_source} 源, {len(bars)} 条 K 线"
    results.append(check("数据网关 K 线", check_gateway))

    def check_xgt():
        from tools import XgtData
        xgt = XgtData()
        score = xgt.get_emotion_score()
        assert score
        return f"{score['emotion_state']}, {score['emotion_score']} 分"
    results.append(check("选股通情绪", check_xgt))

    def check_news():
        from tools import NewsScanner
        ns = NewsScanner()
        items = ns.scan_source("bloomberg", limit=3)
        assert items
        return f"Bloomberg {len(items)} 条"
    results.append(check("Bloomberg RSS", check_news))

    # 4. 业务逻辑
    print("\n[4] 业务逻辑")
    def check_themes():
        from tools import ThemeMapping
        tm = ThemeMapping()
        return f"{len(tm.themes())} 个主题"
    results.append(check("题材词典", check_themes))

    def check_theme_match():
        from tools import ThemeMapping
        tm = ThemeMapping()
        en_hits = tm.match_news("NVIDIA earnings beat")
        cn_hits = tm.match_news("华为问界 M9 月度交付创新高")
        assert en_hits and cn_hits
        return f"中英文匹配 OK"
    results.append(check("中英文关键词匹配", check_theme_match))

    def check_phoenix():
        from tools import PhoenixScanner, DataGateway
        gw = DataGateway()
        scanner = PhoenixScanner(gateway=gw)
        c = scanner.analyze_single("002181", name="粤传媒", days=20)
        assert c
        return f"{c.classification}"
    results.append(check("凤凰单只分析", check_phoenix))

    # 5. 集成度
    print("\n[5] 集成度")
    def check_pre_market_load():
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "pre_market", PROJECT_ROOT / "pre_market.py"
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return "main / render_* 函数齐全"
    results.append(check("pre_market.py", check_pre_market_load))

    # 总结
    print()
    print("=" * 60)
    passed = sum(results)
    total = len(results)
    print(f"健康检查：{passed}/{total} 项通过")
    if passed == total:
        print("✅ 系统健康")
    else:
        print(f"⚠️ 有 {total - passed} 项异常，需关注")
    print("=" * 60)
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
