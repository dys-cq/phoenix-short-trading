# -*- coding: utf-8 -*-
"""
外围消息面扫描工具
=====================
基于 RSS 抓取国际财经媒体头条，作为凤凰归巢技能的"外围消息辅助"模块。

设计原则：
- 只取消息面"修正因子"，不替代技术面分类
- 优先抓取与 A 股短线相关的：美股大势、美联储/政策、科技龙头动向、地缘
- 输出结构化结果，便于 LLM 提炼成情绪分修正

主要用途（凤凰归巢技能）：
- 隔夜美股 / 全球市场动向
- 重大政策、宏观数据
- 美股科技龙头新闻
- 关键词搜索（例如 "Fed"、"NVIDIA"、"China"）

用法：
    from tools.news_data import NewsScanner

    ns = NewsScanner()

    # 拉取所有可用源的最新新闻
    news = ns.scan_all(limit=10)

    # 单源
    bloomberg = ns.scan_source("bloomberg", limit=15)

    # 关键词过滤（例如查找隔夜与 A 股相关的新闻）
    hits = ns.search_keywords(["Fed", "NVIDIA", "China", "tariff"], limit=5)

    # 凤凰归巢专用：隔夜外围摘要
    digest = ns.get_overnight_digest()
"""

import time
import logging
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Optional, Iterable

import feedparser

logger = logging.getLogger(__name__)

# 可选依赖：AnySearch（如果用户没装就跳过这一层）
try:
    from .anysearch_news import AnySearchNews
    HAS_ANYSEARCH = True
except ImportError:
    try:
        from anysearch_news import AnySearchNews
        HAS_ANYSEARCH = True
    except ImportError:
        HAS_ANYSEARCH = False


# ============================================
# 数据源配置（仅保留实测稳定的源）
# ============================================

NEWS_SOURCES = {
    # 综合财经（核心源）
    'bloomberg': {
        'name': 'Bloomberg 彭博社',
        'rss': 'https://feeds.bloomberg.com/markets/news.rss',
        'category': 'finance',
        'priority': 1,
    },
    'cnbc': {
        'name': 'CNBC',
        'rss': 'https://www.cnbc.com/id/100003114/device/rss/rss.html',
        'category': 'finance',
        'priority': 1,
    },
    'marketwatch': {
        'name': 'MarketWatch',
        'rss': 'https://feeds.marketwatch.com/marketwatch/topstories',
        'category': 'finance',
        'priority': 2,
    },
    'yahoo': {
        'name': 'Yahoo Finance',
        'rss': 'https://finance.yahoo.com/news/rssindex',
        'category': 'finance',
        'priority': 2,
    },
    'ft': {
        'name': 'Financial Times',
        'rss': 'https://www.ft.com/rss/home',
        'category': 'finance',
        'priority': 2,
    },
    'investing': {
        'name': 'Investing.com',
        'rss': 'https://www.investing.com/rss/news.rss',
        'category': 'finance',
        'priority': 3,
    },
    'seekingalpha': {
        'name': 'Seeking Alpha',
        'rss': 'https://seekingalpha.com/market_currents.xml',
        'category': 'finance',
        'priority': 3,
    },

    # 宏观政策
    'fed': {
        'name': 'Federal Reserve',
        'rss': 'https://www.federalreserve.gov/feeds/press_all.xml',
        'category': 'macro',
        'priority': 1,
    },

    # 科技 / AI 专项（新增，来自 ai-cast 项目）
    'techcrunch_ai': {
        'name': 'TechCrunch AI',
        'rss': 'https://techcrunch.com/category/artificial-intelligence/feed/',
        'category': 'tech',
        'priority': 1,
    },
    'venturebeat_ai': {
        'name': 'VentureBeat AI',
        'rss': 'https://venturebeat.com/category/ai/feed/',
        'category': 'tech',
        'priority': 1,
    },
    'huggingface_blog': {
        'name': 'Hugging Face Blog',
        'rss': 'https://huggingface.co/blog/feed.xml',
        'category': 'tech',
        'priority': 2,
    },
    'google_ai': {
        'name': 'Google AI Blog',
        'rss': 'https://blog.google/technology/ai/rss/',
        'category': 'tech',
        'priority': 2,
    },

    # 中国相关（英文 + 中文）
    'scmp': {
        'name': 'SCMP Business',
        'rss': 'https://www.scmp.com/rss/2/feed',
        'category': 'china',
        'priority': 2,
    },
    'ithome': {
        'name': 'IT之家',
        'rss': 'https://www.ithome.com/rss/',
        'category': 'china',
        'priority': 2,
    },

    # 综合
    'bbc': {
        'name': 'BBC Business',
        'rss': 'https://feeds.bbci.co.uk/news/business/rss.xml',
        'category': 'general',
        'priority': 3,
    },
    'npr': {
        'name': 'NPR Business',
        'rss': 'https://feeds.npr.org/1006/rss.xml',
        'category': 'general',
        'priority': 3,
    },
}

# 凤凰归巢关心的关键词分类
PHOENIX_KEYWORDS = {
    'macro': ['Fed', 'Federal Reserve', 'inflation', 'CPI', 'rate cut',
              'rate hike', 'jobs report', 'GDP', 'recession', 'Powell',
              '美联储', '鲍威尔', '通胀', '降息', '加息', '非农'],
    'tech': ['NVIDIA', 'AI', 'chip', 'semiconductor', 'OpenAI', 'Tesla',
             'Apple', 'Microsoft', 'Google', 'Amazon', 'Meta',
             '英伟达', '苹果', '特斯拉', '华为', '小米', '比亚迪',
             '大模型', '算力', 'DeepSeek', '通义', 'Qwen', 'Kimi',
             '机器人', '自动驾驶', '智驾'],
    'china': ['China', 'PBOC', 'Xi', 'Beijing', 'yuan', 'Hong Kong',
              'tariff', 'trade war', 'A-share',
              '央行', '港股', 'A股', '关税', '贸易战'],
    'risk': ['war', 'sanction', 'crash', 'plunge', 'tumble', 'crisis',
             'default', 'bankruptcy',
             '战争', '制裁', '危机', '违约', '破产', '暴跌'],
    'positive': ['surge', 'rally', 'soar', 'breakthrough', 'record high',
                 'beat estimates', 'upgrade',
                 '突破', '创新高', '超预期', '上调'],
}

# 噪声新闻识别（命中任一即跳过情绪五分类，但仍可进入题材联动）
# 主要针对中文科技媒体（IT之家）和综合源（BBC/NPR）的产品促销、游戏发布、产品评测等噪声
NOISE_PATTERNS = {
    # 标题前缀正则（书名号开头通常是游戏/影视）
    'prefix_regex': [r'^《'],

    # 强噪声子串（标题或摘要前 80 字命中即视为噪声）
    'substrings': [
        # 电商促销
        '京东', '淘宝', '618', '双11', '双12', '红包', '秒杀', '神券',
        '促销', '限时优惠', '优惠券', '满减', '折扣',
        # 游戏 / 娱乐
        'Steam', 'PlayStation', 'Nintendo', 'Switch', 'Xbox',
        '上线手游', '游戏销量', '新作上线', '主机游戏',
        '影视', '综艺', '演唱会',
        # 产品评测
        '开箱', '评测', '上手体验', '首发评测', '对比测评',
        # 数码周边促销特征
        '预售', '到手价', '神价', '历史新低',
    ],
}


def is_noise_news(item: Dict) -> bool:
    """
    判断一条新闻是否属于噪声（与 A 股短线情绪无关的促销 / 游戏 / 评测内容）

    - 命中即不进入情绪五分类（macro/tech/china/risk/positive）
    - 但仍可进入题材联动（题材词典关键词更精准，不会误杀）
    """
    import re
    title = item.get('title', '') or ''
    summary = item.get('summary', '') or ''

    # 标题正则
    for pat in NOISE_PATTERNS['prefix_regex']:
        if re.match(pat, title):
            return True

    # 子串检查（标题 + 摘要前 80 字）
    haystack = title + ' ' + summary[:80]
    for s in NOISE_PATTERNS['substrings']:
        if s in haystack:
            return True

    return False


# ============================================
# 主类
# ============================================

class NewsScanner:
    """外围消息面扫描器"""

    def __init__(self, timeout: int = 15, retry: int = 2, use_anysearch: bool = True):
        self.timeout = timeout
        self.retry = retry
        self.use_anysearch = use_anysearch and HAS_ANYSEARCH
        
        if self.use_anysearch:
            logger.info("AnySearch 新闻补充已启用")

    # ----------------------------------------
    # 单源抓取
    # ----------------------------------------

    def scan_source(self, source_key: str, limit: int = 10) -> List[Dict]:
        """
        扫描单个新闻源

        Args:
            source_key: 源标识（bloomberg/cnbc/...）
            limit: 返回条数

        Returns:
            List[Dict]: 每条新闻包含 title/link/summary/published/source/source_name
        """
        if source_key not in NEWS_SOURCES:
            logger.warning(f"未知新闻源: {source_key}")
            return []

        cfg = NEWS_SOURCES[source_key]
        url = cfg['rss']

        for attempt in range(self.retry):
            try:
                feed = feedparser.parse(url, request_headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                })
                if not feed.entries:
                    if attempt < self.retry - 1:
                        time.sleep(1)
                        continue
                    return []

                items = []
                for entry in feed.entries[:limit]:
                    # 解析时间
                    pub = None
                    if hasattr(entry, 'published_parsed') and entry.published_parsed:
                        pub = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
                    elif hasattr(entry, 'updated_parsed') and entry.updated_parsed:
                        pub = datetime(*entry.updated_parsed[:6], tzinfo=timezone.utc)

                    # 摘要
                    summary = ''
                    if hasattr(entry, 'summary'):
                        summary = entry.summary
                    elif hasattr(entry, 'description'):
                        summary = entry.description
                    # 简单去 HTML
                    summary = self._strip_html(summary)
                    if len(summary) > 300:
                        summary = summary[:300] + '...'

                    items.append({
                        'title': getattr(entry, 'title', ''),
                        'link': getattr(entry, 'link', ''),
                        'summary': summary,
                        'published': pub.isoformat() if pub else '',
                        'published_dt': pub,
                        'source': source_key,
                        'source_name': cfg['name'],
                        'category': cfg['category'],
                    })
                return items

            except Exception as e:
                logger.error(f"扫描 {source_key} 失败: {e}")
                if attempt < self.retry - 1:
                    time.sleep(1)

        return []

    # ----------------------------------------
    # 多源抓取
    # ----------------------------------------

    def scan_all(
        self,
        sources: Optional[List[str]] = None,
        limit: int = 10,
        category: Optional[str] = None,
        max_priority: int = 3,
    ) -> Dict[str, List[Dict]]:
        """
        扫描多个新闻源

        Args:
            sources: 指定源列表，为 None 时按 category/max_priority 自动选
            limit: 每源条数
            category: 分类过滤 (finance/macro/china/general)
            max_priority: 优先级上限（1=核心，2=次要，3=补充）

        Returns:
            Dict[源key, List[新闻]]
        """
        if sources is None:
            sources = [
                k for k, v in NEWS_SOURCES.items()
                if v['priority'] <= max_priority
                and (category is None or v['category'] == category)
            ]

        results = {}
        for s in sources:
            items = self.scan_source(s, limit)
            if items:
                results[s] = items
        return results

    # ----------------------------------------
    # 关键词搜索
    # ----------------------------------------

    def search_keywords(
        self,
        keywords: Iterable[str],
        sources: Optional[List[str]] = None,
        limit: int = 30,
        case_sensitive: bool = False,
    ) -> List[Dict]:
        """
        在新闻标题/摘要中搜索关键词

        Args:
            keywords: 关键词列表
            sources: 限定源，None 表示所有 priority<=2 的源
            limit: 每源扫描的条数
            case_sensitive: 是否区分大小写

        Returns:
            List[Dict]: 命中的新闻，附加 matched_keywords 字段
        """
        results = self.scan_all(sources=sources, limit=limit, max_priority=2)
        kws = list(keywords)

        hits = []
        seen = set()  # 去重（按 title+link）
        for source_key, items in results.items():
            for item in items:
                title = item['title'] if case_sensitive else item['title'].lower()
                summary = item['summary'] if case_sensitive else item['summary'].lower()
                text = title + ' ' + summary

                if case_sensitive:
                    matched = [k for k in kws if k in text]
                else:
                    matched = [k for k in kws if self._kw_match(text, k)]

                if matched:
                    key = (item['title'], item['link'])
                    if key in seen:
                        continue
                    seen.add(key)
                    item_copy = dict(item)
                    item_copy['matched_keywords'] = matched
                    hits.append(item_copy)

        # 按发布时间倒序
        hits.sort(key=lambda x: x.get('published_dt') or datetime.min.replace(tzinfo=timezone.utc),
                  reverse=True)
        return hits

    # ----------------------------------------
    # 凤凰归巢专用：隔夜外围摘要
    # ----------------------------------------

    @staticmethod
    def _kw_match(text_lower: str, kw: str) -> bool:
        """
        关键词匹配：长度<=4 的全英文缩写（如 AI/CPI/GDP/Fed）走单词边界匹配，
        避免在 "Maisy Ho" 中误命中 "AI"。中文关键词直接做 substring 匹配。
        """
        import re
        kw_lower = kw.lower()
        # 中文关键词不走单词边界匹配（\b 不识别中文字符边界）
        is_ascii = all(ord(c) < 128 for c in kw_lower)
        if is_ascii and len(kw) <= 4:
            return bool(re.search(rf'\b{re.escape(kw_lower)}\b', text_lower))
        return kw_lower in text_lower

    def get_overnight_digest(
        self,
        hours: int = 18,
        per_category: int = 5,
        with_themes: bool = True,
    ) -> Dict:
        """
        获取隔夜外围消息摘要（凤凰归巢盘前/盘中辅助）

        筛选最近 N 小时内的新闻，按四个维度分类输出：
        - macro:    宏观政策（美联储、CPI、就业等）
        - tech:     科技龙头（英伟达、特斯拉、AI 等）
        - china:    中国相关
        - risk:     风险事件（战争、危机、暴跌等）
        - positive: 利多消息

        Args:
            hours: 时间窗口，默认 18 小时
            per_category: 每个维度返回的条数
            with_themes: 是否联动 references/theme-mapping.md 给出 A 股题材映射

        Returns:
            Dict: {
                'window_hours', 'cutoff', 'macro', 'tech', 'china', 'risk',
                'positive', 'sentiment_hint', 'themes' (可选)
            }
            其中 themes = [
                {'theme': '主题名', 'matched_keywords': [...],
                 'stocks': [{'code', 'name', 'sub_boards'}, ...],
                 'source_news': [新闻条目列表]}
            ]
        """
        # 抓取核心源（RSS）
        core_sources = [
            # 财经核心
            'bloomberg', 'cnbc', 'marketwatch',
            # 宏观
            'fed',
            # 科技专项（AI 题材联动关键）
            'techcrunch_ai', 'venturebeat_ai', 'huggingface_blog', 'google_ai',
            # 中港中文
            'scmp', 'ithome',
            # 补充
            'investing',
        ]
        results = self.scan_all(sources=core_sources, limit=20)

        # 时间窗口过滤
        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        all_items = []
        for items in results.values():
            for item in items:
                pub = item.get('published_dt')
                if pub is None or pub >= cutoff:
                    all_items.append(item)

        # AnySearch 补充（并行获取，扩大覆盖范围）
        if HAS_ANYSEARCH:
            try:
                anysearch_news = AnySearchNews()
                anysearch_digest = anysearch_news.get_overnight_digest(hours)
                
                # 合并 AnySearch 结果
                for category in ['macro', 'tech', 'china', 'risk', 'positive']:
                    for item in anysearch_digest.get(category, []):
                        # 添加来源标记
                        item['source'] = 'anysearch'
                        item['source_name'] = f"AnySearch ({item.get('source_name', 'unknown')})"
                        all_items.append(item)
                
                logger.info(f"AnySearch 补充: {anysearch_digest.get('total_news', 0)} 条新闻")
            except Exception as e:
                logger.warning(f"AnySearch 补充失败: {e}")

        # 噪声过滤：电商促销 / 游戏 / 产品评测等不进入情绪五分类
        # 但保留在 all_items 中，仍可参与题材联动
        non_noise_items = [it for it in all_items if not is_noise_news(it)]
        noise_count = len(all_items) - len(non_noise_items)

        # 关键词分类（只对非噪声新闻分类）
        categorized = {cat: [] for cat in PHOENIX_KEYWORDS.keys()}
        for item in non_noise_items:
            text = (item['title'] + ' ' + item['summary']).lower()
            for cat, kws in PHOENIX_KEYWORDS.items():
                for kw in kws:
                    if self._kw_match(text, kw):
                        # 标记命中的关键词
                        item_copy = dict(item)
                        item_copy['matched'] = kw
                        categorized[cat].append(item_copy)
                        break  # 同一条新闻同一个分类只入一次

        # 去重 + 排序
        for cat in categorized:
            seen = set()
            uniq = []
            for it in categorized[cat]:
                k = it['title']
                if k in seen:
                    continue
                seen.add(k)
                uniq.append(it)
            uniq.sort(key=lambda x: x.get('published_dt') or datetime.min.replace(tzinfo=timezone.utc),
                      reverse=True)
            categorized[cat] = uniq[:per_category]

        # 生成情绪倾向提示（简单规则，仅作参考）
        risk_count = len(categorized['risk'])
        positive_count = len(categorized['positive'])
        if risk_count >= 3 and risk_count > positive_count:
            sentiment_hint = "外围偏空，建议降低仓位上限"
        elif positive_count >= 3 and positive_count > risk_count + 1:
            sentiment_hint = "外围偏多，可适度积极"
        else:
            sentiment_hint = "外围中性，按技术面执行"

        result = {
            'window_hours': hours,
            'cutoff': cutoff.isoformat(),
            'macro': categorized['macro'],
            'tech': categorized['tech'],
            'china': categorized['china'],
            'risk': categorized['risk'],
            'positive': categorized['positive'],
            'total_news': len(all_items),
            'noise_filtered': noise_count,
            'sentiment_hint': sentiment_hint,
        }

        # 题材映射（联动 references/theme-mapping.md）
        if with_themes:
            try:
                from .theme_mapping import ThemeMapping
            except ImportError:
                from theme_mapping import ThemeMapping

            try:
                tm = ThemeMapping()
                theme_hits: Dict[str, Dict] = {}  # theme_name -> {matched_keywords, stocks, source_news}

                for item in all_items:
                    text = item['title'] + ' ' + item['summary']
                    matches = tm.match_news(text)
                    for m in matches:
                        tn = m['theme']
                        if tn not in theme_hits:
                            theme_hits[tn] = {
                                'theme': tn,
                                'matched_keywords': set(),
                                'stocks': m['stocks'],
                                'source_news': [],
                            }
                        theme_hits[tn]['matched_keywords'].update(m['matched_keywords'])
                        # 只保留关键字段，避免输出过大
                        theme_hits[tn]['source_news'].append({
                            'title': item['title'],
                            'source_name': item['source_name'],
                            'published': item['published'],
                            'link': item['link'],
                        })

                # set → sorted list, 去重新闻
                themes = []
                for tn, info in theme_hits.items():
                    info['matched_keywords'] = sorted(info['matched_keywords'])
                    # 新闻去重 + 截断
                    seen_titles = set()
                    uniq_news = []
                    for n in info['source_news']:
                        if n['title'] in seen_titles:
                            continue
                        seen_titles.add(n['title'])
                        uniq_news.append(n)
                    info['source_news'] = uniq_news[:5]  # 每个主题最多保留 5 条新闻
                    themes.append(info)

                # 按命中新闻数量倒序排
                themes.sort(key=lambda x: len(x['source_news']), reverse=True)
                result['themes'] = themes
            except Exception as e:
                logger.warning(f"题材映射失败: {e}")
                result['themes'] = []
        else:
            result['themes'] = []

        return result

    # ----------------------------------------
    # 工具方法
    # ----------------------------------------

    @staticmethod
    def _strip_html(text: str) -> str:
        """简单去 HTML 标签"""
        import re
        text = re.sub(r'<[^>]+>', '', text or '')
        text = re.sub(r'\s+', ' ', text).strip()
        # 处理常见HTML实体
        text = text.replace('&amp;', '&').replace('&lt;', '<') \
                   .replace('&gt;', '>').replace('&quot;', '"') \
                   .replace('&#39;', "'").replace('&nbsp;', ' ')
        return text


# ============================================
# 命令行入口
# ============================================

if __name__ == "__main__":
    import sys
    import json

    ns = NewsScanner()

    if len(sys.argv) < 2:
        print("用法:")
        print("  python news_data.py sources                  # 列出可用源")
        print("  python news_data.py scan <source> [limit]    # 扫描单源")
        print("  python news_data.py all [limit]              # 扫描核心源")
        print("  python news_data.py search <kw1,kw2,...>     # 关键词搜索")
        print("  python news_data.py digest [hours]           # 隔夜外围摘要")
        sys.exit(0)

    cmd = sys.argv[1]

    if cmd == "sources":
        print("可用新闻源:")
        for k, v in NEWS_SOURCES.items():
            print(f"  [{v['priority']}] {k:<14} {v['name']:<30} ({v['category']})")

    elif cmd == "scan":
        source = sys.argv[2] if len(sys.argv) > 2 else 'bloomberg'
        limit = int(sys.argv[3]) if len(sys.argv) > 3 else 10
        items = ns.scan_source(source, limit)
        print(f"\n[{source}] {len(items)} 条新闻\n")
        for i, item in enumerate(items, 1):
            print(f"{i}. [{item['published'][:16]}] {item['title']}")
            if item['summary']:
                print(f"   {item['summary'][:120]}")
            print(f"   {item['link']}\n")

    elif cmd == "all":
        limit = int(sys.argv[2]) if len(sys.argv) > 2 else 5
        results = ns.scan_all(limit=limit, max_priority=2)
        for source, items in results.items():
            cfg = NEWS_SOURCES[source]
            print(f"\n=== {cfg['name']} ({len(items)}条) ===")
            for item in items:
                print(f"  [{item['published'][:16]}] {item['title']}")

    elif cmd == "search":
        if len(sys.argv) < 3:
            print("请提供关键词，逗号分隔")
            sys.exit(1)
        keywords = [k.strip() for k in sys.argv[2].split(',')]
        hits = ns.search_keywords(keywords)
        print(f"\n搜索 {keywords}: 命中 {len(hits)} 条\n")
        for i, item in enumerate(hits[:20], 1):
            print(f"{i}. [{item['source_name']}] {item['title']}")
            print(f"   命中: {item['matched_keywords']}")
            print(f"   {item['link']}\n")

    elif cmd == "digest":
        hours = int(sys.argv[2]) if len(sys.argv) > 2 else 18
        digest = ns.get_overnight_digest(hours=hours)
        print(f"\n=== 隔夜外围消息摘要（最近{hours}小时）===")
        print(f"截止时间: {digest['cutoff']}")
        print(f"全部新闻: {digest['total_news']} 条")
        if digest.get('noise_filtered', 0):
            print(f"噪声过滤: {digest['noise_filtered']} 条（电商促销/游戏/评测等）")
        print(f"情绪提示: {digest['sentiment_hint']}\n")

        for cat_key, cat_label in [
            ('macro', '🏛️  宏观政策'),
            ('tech', '🤖 科技龙头'),
            ('china', '🇨🇳 中国相关'),
            ('risk', '⚠️  风险事件'),
            ('positive', '✅ 利多消息'),
        ]:
            items = digest[cat_key]
            print(f"\n{cat_label} ({len(items)}条)")
            print("-" * 60)
            for item in items:
                print(f"  • [{item['source_name']}] {item['title']}")
                print(f"    命中: {item['matched']}")

        # 题材映射输出
        themes = digest.get('themes', [])
        if themes:
            print(f"\n\n📌 题材映射（外围消息 → A股标的）")
            print("=" * 60)
            for t in themes:
                print(f"\n  ▶ {t['theme']}")
                print(f"    命中关键词: {', '.join(t['matched_keywords'])}")
                print(f"    相关新闻 ({len(t['source_news'])}条):")
                for n in t['source_news'][:3]:
                    print(f"      · [{n['source_name']}] {n['title']}")
                print(f"    候选标的 ({len(t['stocks'])}只): " +
                      ", ".join([f"{s['code']}{s['name']}" for s in t['stocks'][:8]]) +
                      ("..." if len(t['stocks']) > 8 else ""))

    else:
        print(f"未知命令: {cmd}")
