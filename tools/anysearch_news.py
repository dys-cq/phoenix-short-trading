# -*- coding: utf-8 -*-
"""
AnySearch 新闻获取模块
=====================
基于 AnySearch API 获取财经新闻，作为 news_data.py 的补充数据源。

优势：
- 覆盖更广泛的新闻源
- 可以搜索特定主题的新闻
- 响应速度快（平均 3-5s）

用法：
    from tools.anysearch_news import AnySearchNews

    news = AnySearchNews()
    
    # 获取财经新闻
    finance_news = news.get_finance_news(limit=10)
    
    # 搜索特定主题
    ai_news = news.search_topic("AI 人工智能 概念股")
    
    # 获取隔夜新闻摘要
    digest = news.get_overnight_digest(hours=18)
"""

import os
import sys
import json
import logging
import subprocess
from typing import Dict, List, Optional
from datetime import datetime, timezone, timedelta

logger = logging.getLogger(__name__)

# AnySearch CLI 路径
ANYSEARCH_CLI = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    '..', '..', 'anysearch', 'scripts', 'anysearch_cli.py'
)

# 如果找不到，尝试默认路径
if not os.path.exists(ANYSEARCH_CLI):
    ANYSEARCH_CLI = r"C:\Users\Administrator\AppData\Local\hermes\skills\anysearch\scripts\anysearch_cli.py"


class AnySearchNews:
    """AnySearch 新闻获取"""
    
    def __init__(self, timeout: int = 30):
        """
        初始化 AnySearch 新闻源
        
        Args:
            timeout: 请求超时时间（秒）
        """
        self.timeout = timeout
        
    def _run_anysearch(self, command: str, *args) -> Optional[str]:
        """执行 AnySearch CLI 命令"""
        try:
            cmd = [sys.executable, ANYSEARCH_CLI, command] + list(args)
            result = subprocess.run(
                cmd, 
                capture_output=True, 
                text=True, 
                timeout=self.timeout
            )
            if result.returncode == 0:
                return result.stdout
            else:
                logger.warning(f"AnySearch CLI error: {result.stderr}")
                return None
        except subprocess.TimeoutExpired:
            logger.warning(f"AnySearch CLI timeout after {self.timeout}s")
            return None
        except Exception as e:
            logger.error(f"AnySearch CLI exception: {e}")
            return None
    
    def _parse_news_results(self, text: str) -> List[Dict]:
        """解析 AnySearch 搜索结果为新闻列表"""
        import re
        
        news_items = []
        
        if not text:
            return news_items
        
        # 按 ### 分割结果
        sections = re.split(r'###\s+\d+\.\s+', text)
        
        for section in sections[1:]:  # 跳过第一个空section
            try:
                lines = section.strip().split('\n')
                if not lines:
                    continue
                
                # 第一行是标题
                title = lines[0].strip()
                
                # 解析 URL 和摘要
                url = ''
                summary = ''
                
                for line in lines[1:]:
                    line = line.strip()
                    if line.startswith('- **URL**:'):
                        url = line.replace('- **URL**:', '').strip()
                    elif line.startswith('- ') and not line.startswith('- **URL**'):
                        summary = line[2:].strip()
                
                # 提取来源
                source_name = 'AnySearch'
                source_match = re.search(r'\*\*(\w+(?:\s+\w+)?)\*\*', title)
                if source_match:
                    source_name = source_match.group(1)
                
                # 清理标题
                title = re.sub(r'\*\*[^*]+\*\*', '', title).strip()
                title = re.sub(r'\s+', ' ', title)
                
                if title:
                    news_items.append({
                        'title': title,
                        'summary': summary[:500],  # 限制摘要长度
                        'link': url,
                        'source_name': source_name,
                        'source': 'anysearch',
                        'published': datetime.now(timezone.utc).isoformat(),
                        'published_dt': datetime.now(timezone.utc),
                    })
            except Exception as e:
                logger.debug(f"Parse news section error: {e}")
                continue
        
        return news_items
    
    def get_finance_news(self, limit: int = 10) -> List[Dict]:
        """
        获取财经新闻
        
        Args:
            limit: 返回条数
            
        Returns:
            新闻列表
        """
        try:
            output = self._run_anysearch(
                'search', '今日财经新闻 股市 市场',
                '--domain', 'finance', '--sub_domain', 'finance.news',
                '--max_results', str(limit)
            )
            
            if output:
                return self._parse_news_results(output)
            return []
        except Exception as e:
            logger.error(f"AnySearch finance news error: {e}")
            return []
    
    def get_a_stock_news(self, limit: int = 10) -> List[Dict]:
        """
        获取 A 股新闻
        
        Args:
            limit: 返回条数
            
        Returns:
            新闻列表
        """
        try:
            output = self._run_anysearch(
                'batch_search',
                '--query', 'A股 涨停 跌停 市场情绪',
                '--query', 'A股 题材 热点 概念股',
                '--query', '沪深两市 行情 走势'
            )
            
            if output:
                return self._parse_news_results(output)
            return []
        except Exception as e:
            logger.error(f"AnySearch A-stock news error: {e}")
            return []
    
    def get_global_news(self, limit: int = 10) -> List[Dict]:
        """
        获取全球财经新闻
        
        Args:
            limit: 返回条数
            
        Returns:
            新闻列表
        """
        try:
            output = self._run_anysearch(
                'batch_search',
                '--query', 'US stock market today',
                '--query', 'Federal Reserve interest rate',
                '--query', 'gold price oil price',
                '--query', 'China economy news'
            )
            
            if output:
                return self._parse_news_results(output)
            return []
        except Exception as e:
            logger.error(f"AnySearch global news error: {e}")
            return []
    
    def search_topic(self, topic: str, limit: int = 10) -> List[Dict]:
        """
        搜索特定主题的新闻
        
        Args:
            topic: 搜索主题
            limit: 返回条数
            
        Returns:
            新闻列表
        """
        try:
            output = self._run_anysearch(
                'search', topic,
                '--max_results', str(limit)
            )
            
            if output:
                return self._parse_news_results(output)
            return []
        except Exception as e:
            logger.error(f"AnySearch topic search error: {e}")
            return []
    
    def get_overnight_digest(self, hours: int = 18) -> Dict:
        """
        获取隔夜新闻摘要
        
        Args:
            hours: 时间窗口（小时）
            
        Returns:
            摘要字典
        """
        try:
            # 并行获取各类新闻
            finance_news = self.get_finance_news(10)
            global_news = self.get_global_news(10)
            
            # 合并新闻
            all_news = finance_news + global_news
            
            # 按关键词分类
            categorized = {
                'macro': [],
                'tech': [],
                'china': [],
                'risk': [],
                'positive': []
            }
            
            # 关键词定义
            keywords = {
                'macro': ['Fed', 'Federal Reserve', 'inflation', 'CPI', 'rate cut', 'rate hike', 
                         'FOMC', 'GDP', 'recession', 'Powell', '美联储', '通胀', '降息', '加息'],
                'tech': ['NVIDIA', 'AI', 'chip', 'semiconductor', 'OpenAI', 'Tesla', 'Apple', 
                        'Microsoft', 'Google', '英伟达', '苹果', '特斯拉', '大模型', '算力'],
                'china': ['China', 'PBOC', 'Xi', 'Beijing', 'Hong Kong', 'tariff', 'trade war',
                         'A-share', '央行', '港股', 'A股', '关税'],
                'risk': ['war', 'sanction', 'crash', 'plunge', 'tumble', 'crisis', 'default',
                        '战争', '制裁', '危机', '违约', '暴跌'],
                'positive': ['surge', 'rally', 'soar', 'breakthrough', 'record high', 'beat estimates',
                           '突破', '创新高', '超预期', '上调']
            }
            
            for item in all_news:
                text = (item.get('title', '') + ' ' + item.get('summary', '')).lower()
                
                for cat, kws in keywords.items():
                    matched = False
                    for kw in kws:
                        if kw.lower() in text:
                            categorized[cat].append(item)
                            matched = True
                            break
                    if matched:
                        break
            
            # 计算情绪倾向
            risk_count = len(categorized['risk'])
            positive_count = len(categorized['positive'])
            
            if risk_count >= 3 and risk_count > positive_count:
                sentiment_hint = "外围偏空，建议降低仓位上限"
            elif positive_count >= 3 and positive_count > risk_count + 1:
                sentiment_hint = "外围偏多，可适度积极"
            else:
                sentiment_hint = "外围中性，按技术面执行"
            
            return {
                'window_hours': hours,
                'cutoff': (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat(),
                'macro': categorized['macro'][:5],
                'tech': categorized['tech'][:5],
                'china': categorized['china'][:5],
                'risk': categorized['risk'][:5],
                'positive': categorized['positive'][:5],
                'total_news': len(all_news),
                'noise_filtered': 0,
                'sentiment_hint': sentiment_hint,
                'source': 'anysearch'
            }
        except Exception as e:
            logger.error(f"AnySearch overnight digest error: {e}")
            return {
                'window_hours': hours,
                'cutoff': (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat(),
                'macro': [],
                'tech': [],
                'china': [],
                'risk': [],
                'positive': [],
                'total_news': 0,
                'noise_filtered': 0,
                'sentiment_hint': '数据获取失败',
                'source': 'anysearch'
            }


if __name__ == '__main__':
    # 测试
    logging.basicConfig(level=logging.INFO)
    
    news = AnySearchNews()
    
    print("=== AnySearch 新闻模块测试 ===\n")
    
    # 测试1: 获取财经新闻
    print("1. 获取财经新闻...")
    finance = news.get_finance_news(5)
    print(f"   获取到 {len(finance)} 条新闻")
    if finance:
        print(f"   示例: {finance[0].get('title', 'N/A')[:50]}...")
    
    # 测试2: 获取 A 股新闻
    print("\n2. 获取 A 股新闻...")
    a_stock = news.get_a_stock_news(5)
    print(f"   获取到 {len(a_stock)} 条新闻")
    if a_stock:
        print(f"   示例: {a_stock[0].get('title', 'N/A')[:50]}...")
    
    # 测试3: 获取全球新闻
    print("\n3. 获取全球新闻...")
    global_news = news.get_global_news(5)
    print(f"   获取到 {len(global_news)} 条新闻")
    if global_news:
        print(f"   示例: {global_news[0].get('title', 'N/A')[:50]}...")
    
    # 测试4: 获取隔夜摘要
    print("\n4. 获取隔夜摘要...")
    digest = news.get_overnight_digest(18)
    print(f"   总新闻数: {digest.get('total_news', 0)}")
    print(f"   情绪倾向: {digest.get('sentiment_hint', 'N/A')}")
    print(f"   宏观: {len(digest.get('macro', []))} 条")
    print(f"   科技: {len(digest.get('tech', []))} 条")
    print(f"   中国: {len(digest.get('china', []))} 条")
    print(f"   风险: {len(digest.get('risk', []))} 条")
    print(f"   利多: {len(digest.get('positive', []))} 条")
