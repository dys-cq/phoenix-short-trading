# -*- coding: utf-8 -*-
"""
凤凰归巢集成测试
================
真实调用各个数据源，验证端到端工作流。

需要网络访问：
- akshare（新浪源）
- 选股通公开 API
- RSS 源（Bloomberg/CNBC 等）

如某个网络源临时不可用，相应测试会被跳过（不算失败）。
"""

import os
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


class TestRunner:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.skipped = 0
        self.errors = []

    def run(self, name, fn):
        try:
            result = fn()
            if result == "skip":
                self.skipped += 1
                print(f"  ⏭️  {name} (skipped)")
            else:
                self.passed += 1
                print(f"  ✅ {name}")
        except AssertionError as e:
            self.failed += 1
            self.errors.append((name, str(e)))
            print(f"  ❌ {name}: {e}")
        except Exception as e:
            self.failed += 1
            self.errors.append((name, f"{type(e).__name__}: {e}"))
            print(f"  ❌ {name}: {type(e).__name__}: {e}")

    def summary(self):
        print()
        print("=" * 60)
        print(f"通过: {self.passed}  失败: {self.failed}  跳过: {self.skipped}")
        if self.errors:
            print("\n失败详情:")
            for name, err in self.errors:
                print(f"  - {name}: {err}")
        print("=" * 60)
        return self.failed == 0


# ----------------------------------------
# 测试用例
# ----------------------------------------

def test_sina_kline():
    """SinaData 拉取真实 K 线"""
    from tools import SinaData
    sd = SinaData()
    bars = sd.get_kline("002181", days=5)
    assert bars is not None and len(bars) > 0, "应返回非空 K 线"
    bar = bars[-1]
    for f in ["day", "open", "high", "low", "close", "volume"]:
        assert f in bar, f"K 线字段缺失: {f}"
    assert bar["close"] > 0, "收盘价应大于 0"


def test_data_gateway_kline():
    """DataGateway 拉取 K 线（akshare 优先）"""
    from tools import DataGateway
    gw = DataGateway()
    bars = gw.get_kline("002181", days=5)
    assert bars is not None and len(bars) > 0, "网关应返回非空 K 线"
    assert gw.last_source in ("akshare", "sina"), \
        f"last_source 应为 akshare 或 sina，实际 {gw.last_source}"

    # 验证 amount_note 标记存在
    assert "amount_note" in bars[-1], "K 线应含 amount_note"
    assert bars[-1]["amount_note"] in ("real", "estimated", "missing")


def test_data_gateway_cache():
    """DataGateway 缓存有效"""
    from tools import DataGateway
    gw = DataGateway()
    bars1 = gw.get_kline("600386", days=5)
    if not bars1:
        return "skip"
    source1 = gw.last_source

    # 第二次调用应命中缓存
    bars2 = gw.get_kline("600386", days=5)
    assert gw.last_source == "cache", \
        f"第二次调用应命中缓存，实际 {gw.last_source}"
    assert bars1 == bars2, "缓存返回应与原始一致"


def test_xgt_emotion():
    """选股通情绪评分"""
    from tools import XgtData
    xgt = XgtData()
    score = xgt.get_emotion_score()
    if not score:
        return "skip"  # API 可能临时不可用

    assert "emotion_state" in score
    assert "emotion_score" in score
    assert score["emotion_state"] in ("退潮期", "冰点", "正常期", "强势周期")
    assert -100 <= score["emotion_score"] <= 100


def test_xgt_limit_up():
    """选股通涨停池"""
    from tools import XgtData
    xgt = XgtData()
    pool = xgt.get_limit_up()
    if not pool:
        return "skip"
    assert isinstance(pool, list)
    if pool:
        item = pool[0]
        for f in ["code", "name", "limit_up_days"]:
            assert f in item, f"涨停股字段缺失: {f}"


def test_news_scanner_single_source():
    """NewsScanner 拉取单源新闻"""
    from tools import NewsScanner
    ns = NewsScanner()
    items = ns.scan_source("bloomberg", limit=5)
    if not items:
        return "skip"  # 网络可能临时不可用
    assert len(items) > 0
    item = items[0]
    for f in ["title", "link", "summary", "source_name"]:
        assert f in item


def test_news_overnight_digest():
    """NewsScanner 隔夜摘要含完整字段"""
    from tools import NewsScanner
    ns = NewsScanner()
    digest = ns.get_overnight_digest(hours=48)
    if not digest or digest["total_news"] == 0:
        return "skip"

    for cat in ["macro", "tech", "china", "risk", "positive"]:
        assert cat in digest, f"缺少分类 {cat}"
        assert isinstance(digest[cat], list)

    assert "sentiment_hint" in digest
    assert "themes" in digest
    assert "noise_filtered" in digest


def test_phoenix_scanner_single():
    """PhoenixScanner 单只分析"""
    from tools import PhoenixScanner, DataGateway
    gw = DataGateway()
    scanner = PhoenixScanner(gateway=gw)

    # 用一个真实数据
    candidate = scanner.analyze_single("002181", name="粤传媒", days=20)
    if not candidate:
        return "skip"
    assert candidate.code == "002181"
    assert candidate.classification in (
        "高位金凤凰", "腰部银凤凰", "低位火凤凰",
        "非标准", "失效", "二连板后无回调数据"
    )
    assert candidate.latest_close > 0


def test_phoenix_scanner_batch():
    """PhoenixScanner 批量分析"""
    from tools import PhoenixScanner, DataGateway
    gw = DataGateway()
    scanner = PhoenixScanner(gateway=gw)

    codes = ["002181", "603390"]
    results = scanner.scan_codes(codes, days=20, sleep=0.2, progress=False)
    if not results:
        return "skip"
    assert len(results) > 0
    groups = scanner.filter_valid(results)
    assert isinstance(groups, dict)


def test_pre_market_skip_heavy():
    """pre_market.py 跳过两个重模块（轻量验证）"""
    import subprocess
    result = subprocess.run(
        [sys.executable, "pre_market.py",
         "--skip-phoenix-scan", "--skip-theme-intersect",
         "--no-save", "--quiet"],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        timeout=120,
        encoding="utf-8",
        errors="replace",
    )
    # 退出码 0 即视为通过（可能因网络问题 stderr 有 warning，但应能完成）
    assert result.returncode == 0, \
        f"pre_market.py 退出码非 0: {result.returncode}\nstderr: {result.stderr[:500]}"


# ----------------------------------------
# 主入口
# ----------------------------------------

def main():
    print("=" * 60)
    print("凤凰归巢 - 集成测试（需要网络）")
    print("=" * 60)

    runner = TestRunner()

    print("\n[1] 行情数据")
    runner.run("SinaData 拉 K 线", test_sina_kline)
    runner.run("DataGateway 拉 K 线", test_data_gateway_kline)
    runner.run("DataGateway 缓存", test_data_gateway_cache)

    print("\n[2] 市场情绪")
    runner.run("选股通情绪评分", test_xgt_emotion)
    runner.run("选股通涨停池", test_xgt_limit_up)

    print("\n[3] 外围消息")
    runner.run("NewsScanner 单源", test_news_scanner_single_source)
    runner.run("NewsScanner 隔夜摘要", test_news_overnight_digest)

    print("\n[4] 凤凰扫描")
    runner.run("PhoenixScanner 单只", test_phoenix_scanner_single)
    runner.run("PhoenixScanner 批量", test_phoenix_scanner_batch)

    print("\n[5] 主入口脚本")
    runner.run("pre_market.py 轻量运行", test_pre_market_skip_heavy)

    ok = runner.summary()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
