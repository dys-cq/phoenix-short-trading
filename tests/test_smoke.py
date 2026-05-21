# -*- coding: utf-8 -*-
"""
凤凰归巢烟雾测试（Smoke Test）
============================
覆盖核心模块的基础功能验证：
1. 模块可导入
2. SKILL.md frontmatter 合法
3. references 完整
4. 词典正确解析
5. 工具命令行入口可用
6. 网关初始化成功
"""

import os
import sys
import re
import importlib
from pathlib import Path

# 把项目根加入 path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


# ----------------------------------------
# 测试结果记录
# ----------------------------------------

class TestRunner:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.errors = []

    def run(self, name, fn):
        try:
            fn()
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
        print(f"通过: {self.passed}  失败: {self.failed}")
        if self.failed:
            print("\n失败详情:")
            for name, err in self.errors:
                print(f"  - {name}: {err}")
        print("=" * 60)
        return self.failed == 0


# ----------------------------------------
# 测试用例
# ----------------------------------------

def test_skill_md_frontmatter():
    """SKILL.md frontmatter 合法且字段完整"""
    skill = (PROJECT_ROOT / "SKILL.md").read_text(encoding="utf-8")
    assert skill.startswith("---\n"), "SKILL.md 必须以 frontmatter 开头"
    end = skill.find("\n---\n", 4)
    assert end > 0, "frontmatter 缺少结束标记"
    fm = skill[4:end]

    # 必填字段
    for required in ["name:", "description:", "version:"]:
        assert required in fm, f"frontmatter 缺少必填字段 {required}"

    # 校验 name 一致性
    name_match = re.search(r"^name:\s*(\S+)", fm, re.MULTILINE)
    assert name_match, "name 字段格式错误"
    assert name_match.group(1) == "phoenix-short-trading", \
        f"name 应为 phoenix-short-trading, 实际为 {name_match.group(1)}"

    # 校验 description 长度（必须有内容，不超过 1024 字符）
    desc_match = re.search(r"description:\s*(.+?)(?=\n\w+:|\nmetadata:)", fm, re.DOTALL)
    assert desc_match, "description 字段格式错误"
    desc = desc_match.group(1).strip()
    assert 20 < len(desc) < 1024, f"description 长度应在 20-1024 之间, 实际 {len(desc)}"

    # 必含 OpenClaw metadata
    assert "metadata:" in fm and "openclaw:" in fm, "缺少 metadata.openclaw 配置"


def test_required_files_exist():
    """标准 Skill 包必备文件存在"""
    required_files = [
        "SKILL.md",
        "README.md",
        "CHANGELOG.md",
        "REFERENCES.md",
        "requirements.txt",
        "pre_market.py",
        "tools/__init__.py",
        "tools/sina_data.py",
        "tools/xgt_data.py",
        "tools/news_data.py",
        "tools/theme_mapping.py",
        "tools/phoenix_scanner.py",
        "tools/data_gateway.py",
        "references/phoenix-rules.md",
        "references/data-contract.md",
        "references/theme-mapping.md",
        "references/schedule-setup.md",
    ]
    for rel in required_files:
        path = PROJECT_ROOT / rel
        assert path.exists(), f"缺失必需文件: {rel}"
        assert path.stat().st_size > 0, f"文件为空: {rel}"


def test_tools_importable():
    """tools 包能正确 import"""
    import tools
    assert hasattr(tools, "SinaData"), "tools 未导出 SinaData"
    assert hasattr(tools, "XgtData"), "tools 未导出 XgtData"
    assert hasattr(tools, "NewsScanner"), "tools 未导出 NewsScanner"
    assert hasattr(tools, "ThemeMapping"), "tools 未导出 ThemeMapping"
    assert hasattr(tools, "PhoenixScanner"), "tools 未导出 PhoenixScanner"
    assert hasattr(tools, "PhoenixCandidate"), "tools 未导出 PhoenixCandidate"
    assert hasattr(tools, "DataGateway"), "tools 未导出 DataGateway"


def test_data_gateway_init():
    """DataGateway 可初始化并报告状态"""
    from tools import DataGateway
    gw = DataGateway()
    status = gw.status()
    assert isinstance(status, dict)
    assert "prefer_akshare" in status
    assert "akshare_installed" in status
    assert status["last_source"] == "unknown"


def test_sina_data_code_conversion():
    """SinaData 代码转换覆盖各板块"""
    from tools import SinaData
    sd = SinaData()
    assert sd.convert_code("600000") == "sh600000", "沪市主板转换错误"
    assert sd.convert_code("000001") == "sz000001", "深市主板转换错误"
    assert sd.convert_code("300001") == "sz300001", "创业板转换错误"
    assert sd.convert_code("688001") == "sh688001", "科创板转换错误"
    assert sd.convert_code("sh600000") == "sh600000", "已格式化代码应保持"


def test_theme_mapping_loads():
    """题材词典正确解析"""
    from tools import ThemeMapping
    tm = ThemeMapping()
    themes = tm.themes()
    assert len(themes) >= 8, f"主题数应不少于 8，实际 {len(themes)}"

    # 验证至少 NVIDIA 题材完整
    nvidia = None
    for t in themes:
        if "NVIDIA" in t or "nvidia" in t.lower():
            nvidia = tm.get_theme(t)
            break
    assert nvidia is not None, "未找到 NVIDIA 题材"
    assert len(nvidia["keywords"]) > 5, "NVIDIA 关键词应至少 5 个"
    assert len(nvidia["all_stocks"]) > 0, "NVIDIA 标的列表不能为空"


def test_theme_mapping_keyword_match():
    """题材关键词匹配（含中英文混合）"""
    from tools import ThemeMapping
    tm = ThemeMapping()

    # 英文关键词
    hits_en = tm.match_news("NVIDIA Q3 earnings beat estimates")
    assert any("NVIDIA" in h["theme"] for h in hits_en), "英文 NVIDIA 关键词应命中"

    # 中文关键词
    hits_cn = tm.match_news("华为问界 M9 月度交付创新高")
    assert any("新能源车" in h["theme"] for h in hits_cn), "中文 问界 关键词应命中新能源车主题"

    # 单词边界测试 - "AI" 不应误匹配 "Maisy Ho"
    no_hit = tm.match_news("Maisy Ho memorial service")
    nvidia_hit = any("NVIDIA" in h["theme"] for h in no_hit)
    assert not nvidia_hit, "AI 关键词不应误匹配 'Maisy' 中的 ai"


def test_news_scanner_sources():
    """NewsScanner 数据源配置正确"""
    from tools.news_data import NEWS_SOURCES, NewsScanner
    assert len(NEWS_SOURCES) >= 16, f"RSS 源应至少 16 个，实际 {len(NEWS_SOURCES)}"

    # 必须有所有五大类
    categories = {s["category"] for s in NEWS_SOURCES.values()}
    assert "finance" in categories
    assert "macro" in categories
    assert "tech" in categories
    assert "china" in categories
    assert "general" in categories

    # NewsScanner 可初始化
    ns = NewsScanner()
    assert hasattr(ns, "scan_source")
    assert hasattr(ns, "get_overnight_digest")


def test_news_noise_filter():
    """噪声过滤器正确识别"""
    from tools.news_data import is_noise_news

    # 应被识别为噪声
    noise_cases = [
        {"title": "京东 5 月超级 18 狂促开启", "summary": ""},
        {"title": "《Arc Raiders》销量突破 1600 万份", "summary": ""},
        {"title": "AirPods 4 / Pro 3 耳机直降", "summary": "限时优惠预售到手价"},
        {"title": "新品评测：iPhone 17 上手体验", "summary": ""},
    ]
    for case in noise_cases:
        assert is_noise_news(case), f"应识别为噪声: {case['title']}"

    # 不应被识别为噪声
    non_noise_cases = [
        {"title": "NVIDIA Q3 earnings beat estimates", "summary": ""},
        {"title": "美联储宣布维持利率不变", "summary": ""},
        {"title": "比亚迪：累计建成 5979 座闪充站", "summary": ""},
    ]
    for case in non_noise_cases:
        assert not is_noise_news(case), f"不应识别为噪声: {case['title']}"


def test_phoenix_keywords_classification():
    """凤凰关键词五维分类完整"""
    from tools.news_data import PHOENIX_KEYWORDS
    for cat in ["macro", "tech", "china", "risk", "positive"]:
        assert cat in PHOENIX_KEYWORDS, f"缺少分类 {cat}"
        assert len(PHOENIX_KEYWORDS[cat]) >= 5, f"{cat} 关键词不应少于 5 个"


def test_phoenix_scanner_init():
    """PhoenixScanner 可初始化"""
    from tools.phoenix_scanner import PhoenixScanner, get_threshold
    scanner = PhoenixScanner()
    assert hasattr(scanner, "scan_codes")
    assert hasattr(scanner, "scan_from_limit_up")
    assert hasattr(scanner, "analyze_single")

    # 涨停阈值
    assert get_threshold("600000") == 9.8, "主板阈值应为 9.8%"
    assert get_threshold("300001") == 19.8, "创业板阈值应为 19.8%"
    assert get_threshold("688001") == 19.8, "科创板阈值应为 19.8%"
    assert get_threshold("600000", is_st=True) == 4.9, "ST 阈值应为 4.9%"


def test_references_have_h1():
    """references 文件都有 H1 标题"""
    refs = [
        "references/phoenix-rules.md",
        "references/data-contract.md",
        "references/theme-mapping.md",
        "references/schedule-setup.md",
    ]
    for rel in refs:
        content = (PROJECT_ROOT / rel).read_text(encoding="utf-8")
        first_line = content.split("\n")[0].strip()
        assert first_line.startswith("# "), f"{rel} 第一行应为 H1 标题"


def test_pre_market_script_runnable():
    """pre_market.py 至少能加载（不实际运行）"""
    import importlib.util
    spec = importlib.util.spec_from_file_location("pre_market", PROJECT_ROOT / "pre_market.py")
    module = importlib.util.module_from_spec(spec)
    # 只加载，不执行 main()
    spec.loader.exec_module(module)
    assert hasattr(module, "main"), "pre_market.py 应有 main() 函数"
    assert hasattr(module, "render_header"), "应有 render_header 函数"
    assert hasattr(module, "render_emotion_section"), "应有 render_emotion_section 函数"


def test_changelog_format():
    """CHANGELOG.md 包含合法版本记录"""
    content = (PROJECT_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    # 必须包含当前版本
    assert "[0.4.0]" in content, "CHANGELOG 应包含 0.4.0 版本"
    # 必须有"新增"或类似分类
    assert "新增" in content or "Added" in content, "CHANGELOG 应有变更分类"


# ----------------------------------------
# 主入口
# ----------------------------------------

def main():
    print("=" * 60)
    print("凤凰归巢 - 烟雾测试")
    print("=" * 60)

    runner = TestRunner()

    print("\n[1] Skill 包结构")
    runner.run("SKILL.md frontmatter 合法", test_skill_md_frontmatter)
    runner.run("必备文件存在", test_required_files_exist)
    runner.run("references 含 H1 标题", test_references_have_h1)
    runner.run("CHANGELOG 格式合法", test_changelog_format)

    print("\n[2] 工具模块可导入")
    runner.run("tools 包导出完整", test_tools_importable)
    runner.run("DataGateway 初始化", test_data_gateway_init)
    runner.run("SinaData 代码转换", test_sina_data_code_conversion)
    runner.run("NewsScanner 源配置", test_news_scanner_sources)
    runner.run("PhoenixScanner 初始化", test_phoenix_scanner_init)

    print("\n[3] 业务逻辑")
    runner.run("题材词典加载", test_theme_mapping_loads)
    runner.run("题材关键词匹配（中英文）", test_theme_mapping_keyword_match)
    runner.run("噪声过滤识别", test_news_noise_filter)
    runner.run("凤凰五维关键词完整", test_phoenix_keywords_classification)

    print("\n[4] 主入口脚本")
    runner.run("pre_market.py 可加载", test_pre_market_script_runnable)

    ok = runner.summary()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
