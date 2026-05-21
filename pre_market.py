# -*- coding: utf-8 -*-
"""
凤凰归巢 · 盘前简报
====================
整合所有工具，输出一份完整的盘前研究报告。

包含模块：
1. 隔夜外围消息摘要 + 题材映射
2. 本地市场情绪（涨停/跌停/连板/炸板/情绪评分）
3. 凤凰候选股扫描（从昨日涨停池自动挖掘）
4. 关注列表（自定义池）今日量价快照
5. 题材联动股的形态初筛

用法：
    # 完整简报（默认输出到 data/reports/YYYY-MM-DD.md + 终端打印）
    python pre_market.py

    # 只打印不保存文件
    python pre_market.py --no-save

    # 只保存不打印
    python pre_market.py --quiet

    # 指定关注列表
    python pre_market.py --watchlist watchlist.txt

    # 自定义时间窗口
    python pre_market.py --hours 12

定时任务（Windows 任务计划程序）：
    每个交易日 8:30 执行：
    python E:\\Quant-Investment\\phoenix-short-trading\\pre_market.py

定时任务（Linux/macOS cron）：
    30 8 * * 1-5 cd /path/to/phoenix && python pre_market.py
"""

import os
import sys
import argparse
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional

# 让脚本可以直接 python pre_market.py 运行
sys.path.insert(0, str(Path(__file__).resolve().parent))

from tools import SinaData, XgtData, NewsScanner, ThemeMapping  # noqa: E402
from tools.phoenix_scanner import PhoenixScanner, PhoenixCandidate  # noqa: E402
from tools.data_gateway import DataGateway  # noqa: E402


# ============================================
# 工具函数
# ============================================

def section(title: str, level: int = 2) -> str:
    """生成 markdown 标题"""
    prefix = "#" * level
    return f"\n{prefix} {title}\n"


def horizontal_rule() -> str:
    return "\n---\n"


def fmt_pct(v: float, plus_sign: bool = True) -> str:
    """格式化百分比"""
    sign = "+" if (plus_sign and v > 0) else ""
    return f"{sign}{v:.1f}%"


def safe_call(fn, *args, default=None, **kwargs):
    """安全调用，捕获异常"""
    try:
        return fn(*args, **kwargs)
    except Exception as e:
        print(f"  ⚠️ {fn.__qualname__} 失败: {e}", file=sys.stderr)
        return default


# ============================================
# 各模块报告生成
# ============================================

def render_header(now: datetime, last_trading_day: str = "") -> str:
    """报告头"""
    out = []
    out.append(f"# 凤凰归巢 · 盘前简报")
    out.append(f"\n生成时间：{now.strftime('%Y-%m-%d %H:%M:%S')} (北京时间)")
    if last_trading_day:
        out.append(f"参考交易日：{last_trading_day}")
    out.append("\n本报告仅为技术研究，不构成投资建议。")
    return "\n".join(out)


def render_news_section(news: NewsScanner, hours: int = 18) -> str:
    """模块 1：隔夜外围消息 + 题材映射"""
    out = [section("一、隔夜外围消息面", 2)]

    digest = safe_call(news.get_overnight_digest, hours=hours)
    if not digest:
        out.append("⚠️ 外围消息获取失败，跳过本节。")
        return "\n".join(out)

    out.append(f"**时间窗口**：最近 {digest['window_hours']} 小时")
    out.append(f"**全部新闻**：{digest['total_news']} 条")
    out.append(f"**情绪倾向**：**{digest['sentiment_hint']}**\n")

    for cat_key, label in [
        ('macro', '🏛️ 宏观政策'),
        ('tech', '🤖 科技龙头'),
        ('china', '🇨🇳 中国相关'),
        ('risk', '⚠️ 风险事件'),
        ('positive', '✅ 利多消息'),
    ]:
        items = digest.get(cat_key, [])
        if not items:
            continue
        out.append(f"### {label} ({len(items)}条)\n")
        for item in items[:5]:
            out.append(f"- **[{item.get('source_name', '?')}]** {item['title']}")
            if item.get('matched'):
                out.append(f"  - 命中: `{item['matched']}`")
        out.append("")

    # 题材映射
    themes = digest.get('themes', [])
    if themes:
        out.append(section("📌 题材联动（外围消息 → A股标的）", 3))
        for t in themes:
            out.append(f"\n**▶ {t['theme']}**")
            out.append(f"- 命中关键词：{', '.join(t['matched_keywords'])}")
            out.append(f"- 相关新闻数：{len(t['source_news'])}")
            stocks = t.get('stocks', [])
            if stocks:
                stock_str = ", ".join([f"{s['code']}{s['name']}" for s in stocks[:10]])
                if len(stocks) > 10:
                    stock_str += f" ... (共{len(stocks)}只)"
                out.append(f"- 候选标的：{stock_str}")

    return "\n".join(out)


def render_emotion_section(xgt: XgtData) -> str:
    """模块 2：本地市场情绪"""
    out = [section("二、本地市场情绪", 2)]

    score = safe_call(xgt.get_emotion_score)
    if not score:
        out.append("⚠️ 本地情绪数据获取失败，跳过本节。")
        return "\n".join(out)

    md = score['market_data']
    out.append(f"**emotion_state**：**{score['emotion_state']}**")
    out.append(f"**emotion_score**：**{score['emotion_score']}** 分（本地，未含外围修正）")
    out.append(f"**风险等级**：{score['risk_level']}")
    out.append(f"**仓位上限**：{score['position_limit']}")
    out.append(f"**允许模型**：{', '.join(score['allowed_patterns'])}\n")

    out.append(f"### 评分明细")
    for d in score['score_detail']:
        out.append(f"- {d}")

    out.append(f"\n### 市场数据")
    out.append(f"| 指标 | 数值 |")
    out.append(f"| --- | --- |")
    out.append(f"| 涨停家数 | {md['limit_up_count']} |")
    out.append(f"| 跌停家数 | {md['limit_down_count']} |")
    out.append(f"| 上涨家数 | {md['up_count']} |")
    out.append(f"| 下跌家数 | {md['down_count']} |")
    out.append(f"| 最高连板 | {md['max_board_height']} 板 |")
    out.append(f"| 炸板数 | {md['broken_board_count']} |")
    out.append(f"| 市场温度 | {md['market_temperature']:.1f} |")

    if score.get('board_distribution'):
        out.append(f"\n### 连板分布")
        bd = score['board_distribution']
        out.append("| 连板数 | 股票数 |")
        out.append("| --- | --- |")
        for days, count in bd.items():
            out.append(f"| {days}板 | {count} |")

    return "\n".join(out)


def render_phoenix_scan_section(scanner: PhoenixScanner) -> str:
    """模块 3：凤凰候选股扫描"""
    out = [section("三、凤凰候选股扫描", 2)]
    out.append("自动从今日涨停池筛选具备「二连板后回调」结构的标的。\n")

    candidates = safe_call(scanner.scan_from_limit_up, default=[])
    if not candidates:
        out.append("⚠️ 涨停池为空或扫描失败。")
        return "\n".join(out)

    groups = scanner.filter_valid(candidates)

    summary = []
    for cat in ["高位金凤凰", "腰部银凤凰", "低位火凤凰", "非标准", "失效"]:
        n = len(groups[cat])
        if n > 0:
            summary.append(f"{cat} {n}只")
    out.append(f"**扫描结果**：{', '.join(summary) if summary else '本次未找到候选'}\n")

    for cat, label in [
        ("高位金凤凰", "🥇 高位金凤凰（强势周期才允许）"),
        ("腰部银凤凰", "🥈 腰部银凤凰"),
        ("低位火凤凰", "🥉 低位火凤凰"),
    ]:
        items = groups[cat]
        if not items:
            continue
        out.append(f"\n### {label} ({len(items)}只)\n")
        out.append("| 代码 | 名称 | 二板日期 | 二板高 | 首板高 | 实体1/2 | 回调低 | 最新收 | 回调天 | 累计涨跌 | 最大振幅 | 平均量能 |")
        out.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
        for c in items:
            out.append(
                f"| {c.code} | {c.name} | {c.second_board_date} | "
                f"{c.second_board_high:.2f} | {c.first_board_high:.2f} | {c.first_board_mid:.2f} | "
                f"{c.pullback_low:.2f} | {c.latest_close:.2f} | {c.pullback_days} | "
                f"{fmt_pct(c.cum_drop_pct)} | {c.max_amplitude_pct:.1f}% | {c.avg_volume_ratio} |"
            )

    if groups["非标准"]:
        out.append(f"\n### ⚠️ 非标准形态 ({len(groups['非标准'])}只)\n")
        for c in groups["非标准"]:
            out.append(f"- **{c.name}({c.code})**：{c.notes}")

    if groups["失效"]:
        out.append(f"\n### ❌ 失效 ({len(groups['失效'])}只)\n")
        for c in groups["失效"]:
            out.append(f"- **{c.name}({c.code})**：{'; '.join(c.risk_flags)}")

    return "\n".join(out)


def render_watchlist_section(
    scanner: PhoenixScanner,
    watchlist: List[Dict],
) -> str:
    """模块 4：关注列表快照 + 凤凰形态初筛"""
    out = [section("四、关注列表快照", 2)]
    if not watchlist:
        out.append("（未配置关注列表，跳过）")
        return "\n".join(out)

    out.append(f"共 {len(watchlist)} 只股票")
    out.append("\n| 代码 | 名称 | 最新收 | 凤凰形态 | 备注 |")
    out.append("| --- | --- | --- | --- | --- |")

    codes = [s['code'] for s in watchlist]
    names = {s['code']: s.get('name', s['code']) for s in watchlist}
    candidates = scanner.scan_codes(codes, names=names, progress=False)

    cand_map = {c.code: c for c in candidates}

    for s in watchlist:
        code = s['code']
        name = s.get('name', code)
        c = cand_map.get(code)
        if not c:
            out.append(f"| {code} | {name} | -- | 数据不足 | -- |")
            continue
        cls = c.classification
        latest = f"{c.latest_close:.2f}" if c.latest_close else "--"
        notes = c.notes or "--"
        if c.risk_flags:
            notes = "; ".join(c.risk_flags)
        out.append(f"| {code} | {name} | {latest} | {cls} | {notes} |")

    return "\n".join(out)


def render_theme_phoenix_intersection(
    digest: Optional[Dict],
    scanner: PhoenixScanner,
) -> str:
    """模块 5：题材联动股的凤凰形态初筛（题材 ∩ 凤凰）"""
    out = [section("五、题材联动股的凤凰形态初筛", 2)]
    if not digest or not digest.get('themes'):
        out.append("（外围消息未命中题材，跳过）")
        return "\n".join(out)

    out.append("对外围命中的题材股做形态初筛，找出同时具备「题材热点」+「凤凰结构」的标的。\n")

    found_any = False
    for t in digest['themes']:
        stocks = t.get('stocks', [])
        if not stocks:
            continue

        names = {s['code']: s['name'] for s in stocks}
        codes = [s['code'] for s in stocks]
        # 限制每个主题最多分析 15 只，避免太慢
        codes = codes[:15]

        candidates = scanner.scan_codes(codes, names=names, progress=False)
        valid = [c for c in candidates if c.is_two_board and c.valid
                 and c.classification in ("高位金凤凰", "腰部银凤凰", "低位火凤凰")]

        if not valid:
            continue

        found_any = True
        out.append(f"\n### {t['theme']}\n")
        out.append("| 代码 | 名称 | 凤凰形态 | 二板日期 | 回调低 | 最新收 | 备注 |")
        out.append("| --- | --- | --- | --- | --- | --- | --- |")
        for c in valid:
            out.append(
                f"| {c.code} | {c.name} | {c.classification} | "
                f"{c.second_board_date} | {c.pullback_low:.2f} | {c.latest_close:.2f} | {c.notes} |"
            )

    if not found_any:
        out.append("（题材联动股中未发现具备凤凰结构的标的）")

    return "\n".join(out)


def render_footer() -> str:
    out = [horizontal_rule()]
    out.append("\n## 风险提示\n")
    out.append("- 本简报仅为技术研究，不构成任何投资建议")
    out.append("- A 股短线波动剧烈，凤凰归巢只是形态识别工具，不保证胜率")
    out.append("- 任何标的进入实际交易前，请独立验证：")
    out.append("  - 量比、开盘强弱是否支持")
    out.append("  - 失效位是否清晰")
    out.append("  - 当前情绪环境是否允许该形态（退潮期一票否决高位金凤凰）")
    out.append("- `emotion_state` 与 `emotion_score` 冲突时以 `emotion_state` 为准")
    out.append("- 数据可能因接口波动而不完整，重要决策请二次核实")
    return "\n".join(out)


# ============================================
# 主入口
# ============================================

def load_watchlist(path: str) -> List[Dict]:
    """加载关注列表（支持纯代码或 代码,名称 格式）"""
    if not os.path.exists(path):
        return []
    items = []
    with open(path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            parts = line.split(',', 1)
            code = parts[0].strip()
            name = parts[1].strip() if len(parts) > 1 else code
            if code:
                items.append({'code': code, 'name': name})
    return items


def main():
    parser = argparse.ArgumentParser(description="凤凰归巢盘前简报")
    parser.add_argument('--hours', type=int, default=18, help='外围消息时间窗口（小时）')
    parser.add_argument('--watchlist', help='关注列表文件（每行 代码,名称）')
    parser.add_argument('--output-dir', default='data/reports', help='报告输出目录')
    parser.add_argument('--no-save', action='store_true', help='不保存到文件')
    parser.add_argument('--quiet', action='store_true', help='不打印到终端')
    parser.add_argument('--skip-phoenix-scan', action='store_true', help='跳过凤凰扫描（速度快）')
    parser.add_argument('--skip-theme-intersect', action='store_true', help='跳过题材∩凤凰初筛')
    args = parser.parse_args()

    # 时间
    now = datetime.now()
    print(f"⏳ [{now.strftime('%H:%M:%S')}] 开始生成盘前简报...", file=sys.stderr)

    # 初始化工具
    xgt = XgtData()
    news = NewsScanner()
    gateway = DataGateway()
    scanner = PhoenixScanner(gateway=gateway, xgt=xgt)

    # 拉取外围摘要（题材映射在此一起做）
    print("⏳ 拉取外围消息...", file=sys.stderr)
    digest = safe_call(news.get_overnight_digest, hours=args.hours)

    sections = []

    # 头部
    sections.append(render_header(now))

    # 模块 1
    print("⏳ 渲染外围消息...", file=sys.stderr)
    if digest:
        # 重用已抓的 digest，避免重复请求
        out = [section("一、隔夜外围消息面", 2)]
        out.append(f"**时间窗口**：最近 {digest['window_hours']} 小时")
        out.append(f"**全部新闻**：{digest['total_news']} 条")
        if digest.get('noise_filtered', 0):
            out.append(f"**噪声过滤**：{digest['noise_filtered']} 条（电商促销/游戏/评测，不进入情绪分类）")
        out.append(f"**情绪倾向**：**{digest['sentiment_hint']}**\n")
        for cat_key, label in [
            ('macro', '🏛️ 宏观政策'),
            ('tech', '🤖 科技龙头'),
            ('china', '🇨🇳 中国相关'),
            ('risk', '⚠️ 风险事件'),
            ('positive', '✅ 利多消息'),
        ]:
            items = digest.get(cat_key, [])
            if not items:
                continue
            out.append(f"### {label} ({len(items)}条)\n")
            for item in items[:5]:
                out.append(f"- **[{item.get('source_name', '?')}]** {item['title']}")
                if item.get('matched'):
                    out.append(f"  - 命中: `{item['matched']}`")
            out.append("")
        themes = digest.get('themes', [])
        if themes:
            out.append(f"\n### 📌 题材联动（外围消息 → A股标的）\n")
            for t in themes:
                out.append(f"\n**▶ {t['theme']}**")
                out.append(f"- 命中关键词：{', '.join(t['matched_keywords'])}")
                out.append(f"- 相关新闻数：{len(t['source_news'])}")
                stocks = t.get('stocks', [])
                if stocks:
                    stock_str = ", ".join([f"{s['code']}{s['name']}" for s in stocks[:10]])
                    if len(stocks) > 10:
                        stock_str += f" ... (共{len(stocks)}只)"
                    out.append(f"- 候选标的：{stock_str}")
        sections.append("\n".join(out))
    else:
        sections.append(section("一、隔夜外围消息面", 2) + "\n⚠️ 外围消息获取失败")

    # 模块 2
    print("⏳ 拉取本地情绪...", file=sys.stderr)
    sections.append(render_emotion_section(xgt))

    # 模块 3
    if not args.skip_phoenix_scan:
        print("⏳ 扫描凤凰候选（来自涨停池）...", file=sys.stderr)
        sections.append(render_phoenix_scan_section(scanner))
    else:
        sections.append(section("三、凤凰候选股扫描", 2) + "\n（已跳过 --skip-phoenix-scan）")

    # 模块 4
    if args.watchlist:
        print(f"⏳ 分析关注列表 {args.watchlist}...", file=sys.stderr)
        wl = load_watchlist(args.watchlist)
        sections.append(render_watchlist_section(scanner, wl))

    # 模块 5
    if not args.skip_theme_intersect and digest and digest.get('themes'):
        print("⏳ 题材∩凤凰形态初筛...", file=sys.stderr)
        sections.append(render_theme_phoenix_intersection(digest, scanner))

    # 尾部
    sections.append(render_footer())

    # 拼装报告
    report = "\n".join(sections)

    # 输出
    if not args.quiet:
        print(report)

    # 保存
    if not args.no_save:
        out_dir = Path(args.output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        out_file = out_dir / f"{now.strftime('%Y-%m-%d')}.md"
        with open(out_file, 'w', encoding='utf-8') as f:
            f.write(report)
        print(f"\n✅ 报告已保存：{out_file}", file=sys.stderr)

    print(f"⏳ [{datetime.now().strftime('%H:%M:%S')}] 完成", file=sys.stderr)


if __name__ == "__main__":
    main()
