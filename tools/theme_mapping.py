# -*- coding: utf-8 -*-
"""
题材映射解析器
================
从 references/theme-mapping.md 解析"外围关键词 → A股标的"映射，
供 tools/news_data.py 在新闻扫描时联动查表。

格式约定（与 theme-mapping.md 严格对齐）：
- `## ` 开头是主题
- `**关键词**: a, b, c` 行是该主题的外围关键词
- `### ` 开头是子板块
- 子板块下的 markdown 表格 `| 代码 | 名称 |` 是标的清单

用法：
    from tools.theme_mapping import ThemeMapping

    tm = ThemeMapping()                        # 默认读 references/theme-mapping.md
    print(tm.themes())                         # 列出所有主题
    print(tm.lookup_by_keyword('NVIDIA'))      # 根据关键词查标的
    print(tm.match_news("NVIDIA Blackwell..")) # 整段文本匹配
"""

import os
import re
from pathlib import Path
from typing import Dict, List, Optional, Set


DEFAULT_PATH = Path(__file__).resolve().parent.parent / "references" / "theme-mapping.md"


class ThemeMapping:
    """题材映射词典"""

    def __init__(self, file_path: Optional[str] = None):
        self.file_path = Path(file_path) if file_path else DEFAULT_PATH
        # 解析结果
        self._themes: Dict[str, Dict] = {}
        self._keyword_index: Dict[str, List[str]] = {}  # keyword(lower) -> [theme_name, ...]
        self._load()

    # ----------------------------------------
    # 解析
    # ----------------------------------------

    def _load(self):
        """解析 theme-mapping.md"""
        if not self.file_path.exists():
            return

        with open(self.file_path, "r", encoding="utf-8") as f:
            text = f.read()

        # 按 `## 主题` 切分（跳过 H1 与文档说明）
        # 用正则切分，保留主题名
        # 注意：必须只匹配二级标题（## 但不是 ### 或 ####）
        sections = re.split(r"^## (?!#)([^\n]+)\n", text, flags=re.MULTILINE)
        # sections[0] 是文件头部说明（H1 + 介绍），sections[1] 是第一个主题名，sections[2] 是其内容...

        for i in range(1, len(sections), 2):
            theme_name = sections[i].strip()
            content = sections[i + 1] if i + 1 < len(sections) else ""

            # 跳过非主题节（如"词典维护说明"等纯文档章节）
            if "**关键词**" not in content:
                continue

            theme = self._parse_theme(theme_name, content)
            if theme:
                self._themes[theme_name] = theme
                # 建立关键词倒排索引
                for kw in theme["keywords"]:
                    kw_lower = kw.lower()
                    self._keyword_index.setdefault(kw_lower, []).append(theme_name)

    def _parse_theme(self, theme_name: str, content: str) -> Optional[Dict]:
        """解析单个主题"""
        # 关键词
        kw_match = re.search(r"\*\*关键词\*\*\s*[:：]\s*(.+)", content)
        if not kw_match:
            return None
        keywords = [k.strip() for k in kw_match.group(1).split(",") if k.strip()]

        # 过滤掉文档说明里被误识别的"关键词"行（如包含反引号、中文标点等）
        keywords = [k for k in keywords if not any(c in k for c in "`（）()")]
        if not keywords:
            return None

        # 子板块（### 开头）
        sub_sections = re.split(r"^### ([^\n]+)\n", content, flags=re.MULTILINE)
        sub_boards: Dict[str, List[Dict]] = {}

        # sub_sections[0] 是关键词行 + 介绍，跳过
        for j in range(1, len(sub_sections), 2):
            board_name = sub_sections[j].strip()
            board_content = sub_sections[j + 1] if j + 1 < len(sub_sections) else ""
            stocks = self._parse_table(board_content)
            if stocks:
                sub_boards[board_name] = stocks

        # 必须至少有一个子板块且至少有一只标的，否则视为文档说明节
        if not sub_boards:
            return None

        return {
            "name": theme_name,
            "keywords": keywords,
            "sub_boards": sub_boards,
            "all_stocks": self._flatten_stocks(sub_boards),
        }

    @staticmethod
    def _parse_table(text: str) -> List[Dict]:
        """从 markdown 表格中提取 [{code, name}, ...]"""
        stocks = []
        seen = set()
        for line in text.split("\n"):
            line = line.strip()
            if not line.startswith("|"):
                continue
            # 跳过表头与分隔符行
            if re.match(r"^\|\s*-+", line):
                continue
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) < 2:
                continue
            code, name = cells[0], cells[1]
            # 表头行（"代码"/"名称"）跳过
            if not re.match(r"^\d{6}$", code):
                continue
            if code in seen:
                continue
            seen.add(code)
            stocks.append({"code": code, "name": name})
        return stocks

    @staticmethod
    def _flatten_stocks(sub_boards: Dict[str, List[Dict]]) -> List[Dict]:
        """汇总所有子板块的标的，去重"""
        all_stocks = []
        seen = set()
        for board_name, stocks in sub_boards.items():
            for s in stocks:
                if s["code"] in seen:
                    # 标记多板块
                    for existing in all_stocks:
                        if existing["code"] == s["code"]:
                            existing["sub_boards"].add(board_name)
                    continue
                seen.add(s["code"])
                all_stocks.append({
                    "code": s["code"],
                    "name": s["name"],
                    "sub_boards": {board_name},
                })
        # set → list
        for s in all_stocks:
            s["sub_boards"] = sorted(s["sub_boards"])
        return all_stocks

    # ----------------------------------------
    # 查询
    # ----------------------------------------

    def themes(self) -> List[str]:
        """所有主题名"""
        return list(self._themes.keys())

    def get_theme(self, theme_name: str) -> Optional[Dict]:
        """获取指定主题完整数据"""
        return self._themes.get(theme_name)

    def keywords_of(self, theme_name: str) -> List[str]:
        """获取主题的关键词列表"""
        theme = self._themes.get(theme_name)
        return list(theme["keywords"]) if theme else []

    def stocks_of(self, theme_name: str, board: Optional[str] = None) -> List[Dict]:
        """获取主题或子板块的标的清单"""
        theme = self._themes.get(theme_name)
        if not theme:
            return []
        if board:
            return list(theme["sub_boards"].get(board, []))
        return list(theme["all_stocks"])

    def lookup_by_keyword(self, keyword: str) -> List[Dict]:
        """
        根据单个关键词查询命中的主题

        Returns:
            List[Dict]: [{theme: 主题名, matched_keyword: ..., stocks: [...]}, ...]
        """
        kw_lower = keyword.lower()
        results = []

        # 长度 ≤4 的英文缩写需要单词边界匹配；中文/混合直接 substring
        is_ascii = all(ord(c) < 128 for c in kw_lower)
        if is_ascii and len(keyword) <= 4:
            pattern = re.compile(rf"\b{re.escape(kw_lower)}\b")
            for indexed_kw, theme_names in self._keyword_index.items():
                if pattern.search(indexed_kw) or kw_lower == indexed_kw:
                    for tn in theme_names:
                        results.append({
                            "theme": tn,
                            "matched_keyword": indexed_kw,
                            "stocks": self.stocks_of(tn),
                        })
        else:
            for indexed_kw, theme_names in self._keyword_index.items():
                if kw_lower in indexed_kw or indexed_kw in kw_lower:
                    for tn in theme_names:
                        results.append({
                            "theme": tn,
                            "matched_keyword": indexed_kw,
                            "stocks": self.stocks_of(tn),
                        })

        # 主题去重
        seen = set()
        uniq = []
        for r in results:
            if r["theme"] in seen:
                continue
            seen.add(r["theme"])
            uniq.append(r)
        return uniq

    def match_news(self, text: str) -> List[Dict]:
        """
        根据一段新闻文本，匹配命中的题材

        Args:
            text: 新闻标题 + 摘要拼接

        Returns:
            List[Dict]: [{theme, matched_keywords, stocks}, ...]
        """
        text_lower = text.lower()
        theme_hits: Dict[str, Set[str]] = {}

        for kw_lower, theme_names in self._keyword_index.items():
            # 长度 ≤4 的英文缩写走单词边界；中文/混合直接 substring
            is_ascii = all(ord(c) < 128 for c in kw_lower)
            if is_ascii and len(kw_lower) <= 4:
                if not re.search(rf"\b{re.escape(kw_lower)}\b", text_lower):
                    continue
            else:
                if kw_lower not in text_lower:
                    continue
            for tn in theme_names:
                theme_hits.setdefault(tn, set()).add(kw_lower)

        results = []
        for theme_name, matched_kws in theme_hits.items():
            results.append({
                "theme": theme_name,
                "matched_keywords": sorted(matched_kws),
                "stocks": self.stocks_of(theme_name),
            })
        return results


# ============================================
# 命令行入口
# ============================================

if __name__ == "__main__":
    import sys
    import json

    tm = ThemeMapping()

    if len(sys.argv) < 2:
        print("用法:")
        print("  python theme_mapping.py list                  # 所有主题")
        print("  python theme_mapping.py show <主题名>          # 主题详情")
        print("  python theme_mapping.py lookup <关键词>        # 关键词查表")
        print("  python theme_mapping.py match <文本>           # 文本匹配")
        sys.exit(0)

    cmd = sys.argv[1]

    if cmd == "list":
        themes = tm.themes()
        print(f"共 {len(themes)} 个主题:\n")
        for t in themes:
            theme = tm.get_theme(t)
            kws = ", ".join(theme["keywords"][:5])
            n_stocks = len(theme["all_stocks"])
            n_boards = len(theme["sub_boards"])
            print(f"  • {t}")
            print(f"    关键词({len(theme['keywords'])}): {kws}...")
            print(f"    {n_boards} 个子板块, {n_stocks} 只标的")

    elif cmd == "show":
        theme_name = " ".join(sys.argv[2:])
        # 模糊匹配主题名
        for t in tm.themes():
            if theme_name.lower() in t.lower():
                theme_name = t
                break
        theme = tm.get_theme(theme_name)
        if not theme:
            print(f"未找到主题: {theme_name}")
            sys.exit(1)
        print(f"=== {theme['name']} ===")
        print(f"关键词: {', '.join(theme['keywords'])}")
        print(f"\n子板块 ({len(theme['sub_boards'])}):")
        for board, stocks in theme["sub_boards"].items():
            print(f"\n  [{board}] ({len(stocks)}只)")
            for s in stocks:
                print(f"    {s['code']}  {s['name']}")

    elif cmd == "lookup":
        kw = sys.argv[2]
        results = tm.lookup_by_keyword(kw)
        if not results:
            print(f"关键词 '{kw}' 未命中任何主题")
        else:
            print(f"关键词 '{kw}' 命中 {len(results)} 个主题:\n")
            for r in results:
                print(f"  • {r['theme']}  (实际匹配: {r['matched_keyword']})")
                print(f"    标的({len(r['stocks'])}): " +
                      ", ".join([f"{s['code']}{s['name']}" for s in r['stocks'][:8]]) +
                      ("..." if len(r['stocks']) > 8 else ""))

    elif cmd == "match":
        text = " ".join(sys.argv[2:])
        results = tm.match_news(text)
        if not results:
            print("未命中任何主题")
        else:
            print(f"命中 {len(results)} 个主题:\n")
            for r in results:
                print(f"  • {r['theme']}")
                print(f"    命中关键词: {r['matched_keywords']}")
                print(f"    标的({len(r['stocks'])}): " +
                      ", ".join([f"{s['code']}{s['name']}" for s in r['stocks'][:6]]) +
                      ("..." if len(r['stocks']) > 6 else ""))
                print()

    else:
        print(f"未知命令: {cmd}")
