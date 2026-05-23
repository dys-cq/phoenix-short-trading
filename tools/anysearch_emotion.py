# -*- coding: utf-8 -*-
"""
AnySearch 情绪数据获取模块
=========================
基于 AnySearch API 获取 A 股市场情绪数据，作为 xgt_data.py 的主要数据源。

优势：
- 响应速度快（平均 3-5s）
- 稳定可靠
- 覆盖多个数据源

返回字段：
- limit_up_count: 涨停家数
- limit_down_count: 跌停家数
- up_count: 上涨家数
- down_count: 下跌家数
- max_continuous_height: 最高连板高度
- continuous_count: 连板股数量
- broken_count: 炸板数量
- market_temperature: 市场温度
"""

import os
import sys
import re
import json
import logging
import subprocess
from typing import Dict, List, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

# AnySearch CLI 路径
ANYSEARCH_CLI = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    '..', '..', 'anysearch', 'scripts', 'anysearch_cli.py'
)

# 如果找不到，尝试默认路径
if not os.path.exists(ANYSEARCH_CLI):
    ANYSEARCH_CLI = r"C:\Users\Administrator\AppData\Local\hermes\skills\anysearch\scripts\anysearch_cli.py"


class AnySearchEmotion:
    """AnySearch 情绪数据获取"""
    
    def __init__(self, timeout: int = 30):
        """
        初始化 AnySearch 情绪数据源
        
        Args:
            timeout: 请求超时时间（秒）
        """
        self.timeout = timeout
        self._cache = {}
        self._cache_ttl = 300  # 5 分钟缓存
        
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
    
    def _parse_emotion_from_text(self, text: str) -> Dict:
        """
        从搜索结果中解析情绪数据
        
        Args:
            text: 搜索结果文本
            
        Returns:
            解析出的情绪数据字典
        """
        result = {}
        
        if not text:
            return result
        
        # 涨停家数 - 多种格式
        patterns = [
            r'涨停[：:]\s*(\d+)\s*只',
            r'(\d+)\s*只[个股]*涨停',
            r'涨停[个股家数]*[：:]*\s*(\d+)',
            r'今日[共]*\s*(\d+)\s*[只股]*涨停',
            r'涨停个股[数量]*[：:]*\s*(\d+)',
        ]
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                result['limit_up_count'] = int(match.group(1))
                break
        
        # 跌停家数
        patterns = [
            r'跌停[：:]\s*(\d+)\s*只',
            r'(\d+)\s*只[个股]*跌停',
            r'跌停[个股家数]*[：:]*\s*(\d+)',
        ]
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                result['limit_down_count'] = int(match.group(1))
                break
        
        # 上涨家数
        patterns = [
            r'上涨[：:]\s*(\d+)\s*只',
            r'上涨[个股家数]*[：:]*\s*(\d+)',
            r'上涨个股[有家]*\s*(\d+)\s*只',
        ]
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                result['up_count'] = int(match.group(1))
                break
        
        # 下跌家数
        patterns = [
            r'下跌[：:]\s*(\d+)\s*只',
            r'下跌[个股家数]*[：:]*\s*(\d+)',
            r'下跌个股[有家]*\s*(\d+)\s*只',
        ]
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                result['down_count'] = int(match.group(1))
                break
        
        # 连板高度
        patterns = [
            r'(\d+)\s*[连板]*[涨停板晋级]',
            r'连[收板]*[了的]*\s*(\d+)\s*个?[涨停板]',
            r'(\d+)\s*连板',
            r'晋级\s*(\d+)\s*连板',
            r'连板[高度]*[：:]*\s*(\d+)',
        ]
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                height = int(match.group(1))
                if height >= 2:  # 至少2连板才算
                    result['max_continuous_height'] = height
                    break
        
        # 连板股数量
        patterns = [
            r'连板股[总数]*[：:]*\s*(\d+)\s*只',
            r'(\d+)\s*只[个股]*连板',
            r'连板[个股家数]*[：:]*\s*(\d+)',
        ]
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                result['continuous_count'] = int(match.group(1))
                break
        
        # 炸板数量
        patterns = [
            r'炸板[：:]\s*(\d+)\s*只',
            r'(\d+)\s*只[个股]*炸板',
            r'封板[未遂率]*[：:]*\s*(\d+)',
        ]
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                result['broken_count'] = int(match.group(1))
                break
        
        # 封板率
        patterns = [
            r'封板率[：:]*\s*(\d+\.?\d*)%',
            r'封板率[超达]*\s*(\d+\.?\d*)%',
        ]
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                result['seal_rate'] = float(match.group(1))
                break
        
        return result
    
    def get_market_emotion(self) -> Optional[Dict]:
        """
        获取市场情绪数据
        
        Returns:
            市场情绪数据字典
        """
        cache_key = "market_emotion"
        
        # 检查缓存
        if cache_key in self._cache:
            cached_data, timestamp = self._cache[cache_key]
            if (datetime.now() - timestamp).seconds < self._cache_ttl:
                logger.debug(f"Cache hit for {cache_key}")
                return cached_data
        
        try:
            # 搜索市场情绪数据
            output = self._run_anysearch(
                'search', '今日A股涨停跌停数量 连板 市场情绪',
                '--domain', 'finance', '--sub_domain', 'finance.news',
                '--zone', 'cn', '--max_results', '5'
            )
            
            if not output:
                logger.warning("AnySearch returned empty for market emotion")
                return None
            
            # 解析结果
            emotion_data = self._parse_emotion_from_text(output)
            
            if emotion_data and emotion_data.get('limit_up_count', 0) > 0:
                # 计算市场温度
                up_count = emotion_data.get('up_count', 0)
                down_count = emotion_data.get('down_count', 0)
                total = up_count + down_count
                if total > 0:
                    emotion_data['market_temperature'] = round(up_count / total * 100, 2)
                else:
                    emotion_data['market_temperature'] = 50.0
                
                # 添加兼容字段名（pre_market.py 使用的字段名）
                emotion_data['max_board_height'] = emotion_data.get('max_continuous_height', 0)
                emotion_data['broken_board_count'] = emotion_data.get('broken_count', 0)
                
                # 缓存结果
                self._cache[cache_key] = (emotion_data, datetime.now())
                
                logger.info(f"AnySearch: Got market emotion data: {emotion_data}")
                return emotion_data
            else:
                logger.warning("AnySearch: No valid emotion data parsed")
                return None
                
        except Exception as e:
            logger.error(f"AnySearch market emotion error: {e}")
            return None
    
    def get_emotion_score(self) -> Optional[Dict]:
        """
        获取情绪评分（按凤凰归巢 phoenix-rules.md 口径）
        
        Returns:
            情绪评分字典
        """
        emotion_data = self.get_market_emotion()
        
        if not emotion_data:
            return None
        
        limit_up_count = emotion_data.get('limit_up_count', 0)
        limit_down_count = emotion_data.get('limit_down_count', 0)
        max_height = emotion_data.get('max_continuous_height', 0)
        broken_count = emotion_data.get('broken_count', 0)
        market_temperature = emotion_data.get('market_temperature', 50.0)
        
        # ---- 评分计算 ----
        score = 0
        detail = []
        
        # 涨停数量
        if limit_up_count > 50:
            score += 30
            detail.append(f"涨停{limit_up_count}>50: +30")
        elif limit_up_count >= 30:
            score += 20
            detail.append(f"涨停{limit_up_count}在30~50: +20")
        elif limit_up_count < 15:
            score -= 20
            detail.append(f"涨停{limit_up_count}<15: -20")
        else:
            detail.append(f"涨停{limit_up_count}在15~30: +0")
        
        # 跌停数量
        if limit_down_count > 20:
            score -= 30
            detail.append(f"跌停{limit_down_count}>20: -30")
        elif limit_down_count >= 10:
            score -= 10
            detail.append(f"跌停{limit_down_count}在10~20: -10")
        else:
            detail.append(f"跌停{limit_down_count}<10: +0")
        
        # 连板高度
        if max_height >= 5:
            score += 30
            detail.append(f"连板高度{max_height}>=5: +30")
        elif max_height >= 3:
            score += 15
            detail.append(f"连板高度{max_height}在3~4: +15")
        elif max_height > 0:
            score -= 20
            detail.append(f"连板高度{max_height}<3: -20")
        
        # ---- 情绪状态判断 ----
        emotion_state = "正常期"
        risk_level = "中"
        allowed_patterns = ["腰部银凤凰", "低位火凤凰"]
        position_limit = "50%"
        
        # 高位炸板 + 跌停多 → 退潮期
        if limit_down_count > 20 and broken_count > 10:
            emotion_state = "退潮期"
            risk_level = "高"
            allowed_patterns = ["低位火凤凰"]
            position_limit = "30%"
        
        # 涨停少 + 跌停多 → 弱势周期
        if score < 20:
            risk_level = "中高"
            position_limit = "30%"
        
        # 构建兼容的 market_data
        market_data = {
            'limit_up_count': limit_up_count,
            'limit_down_count': limit_down_count,
            'up_count': emotion_data.get('up_count', 0),
            'down_count': emotion_data.get('down_count', 0),
            'max_board_height': max_height,
            'broken_board_count': broken_count,
            'market_temperature': market_temperature,
        }
        
        return {
            'emotion_score': score,
            'emotion_state': emotion_state,
            'score_detail': detail,
            'market_data': market_data,
            'board_distribution': {},  # AnySearch 暂不支持连板分布
            'risk_level': risk_level,
            'allowed_patterns': allowed_patterns,
            'position_limit': position_limit,
            'source': 'anysearch'
        }
    
    def clear_cache(self):
        """清除缓存"""
        self._cache.clear()
        logger.info("AnySearch emotion cache cleared")


if __name__ == '__main__':
    # 测试
    logging.basicConfig(level=logging.INFO)
    
    emotion = AnySearchEmotion()
    
    print("=== AnySearch 情绪数据模块测试 ===\n")
    
    # 测试1: 获取市场情绪
    print("1. 获取市场情绪数据...")
    market_data = emotion.get_market_emotion()
    if market_data:
        print(f"   ✅ 成功")
        print(f"   涨停: {market_data.get('limit_up_count', 'N/A')}")
        print(f"   跌停: {market_data.get('limit_down_count', 'N/A')}")
        print(f"   上涨: {market_data.get('up_count', 'N/A')}")
        print(f"   下跌: {market_data.get('down_count', 'N/A')}")
        print(f"   连板高度: {market_data.get('max_continuous_height', 'N/A')}")
        print(f"   连板数量: {market_data.get('continuous_count', 'N/A')}")
        print(f"   市场温度: {market_data.get('market_temperature', 'N/A')}")
    else:
        print("   ❌ 失败")
    
    # 测试2: 获取情绪评分
    print("\n2. 获取情绪评分...")
    score_data = emotion.get_emotion_score()
    if score_data:
        print(f"   ✅ 成功")
        print(f"   情绪评分: {score_data.get('emotion_score', 'N/A')}")
        print(f"   情绪状态: {score_data.get('emotion_state', 'N/A')}")
        print(f"   风险等级: {score_data.get('risk_level', 'N/A')}")
        print(f"   允许模型: {score_data.get('allowed_patterns', 'N/A')}")
        print(f"   仓位上限: {score_data.get('position_limit', 'N/A')}")
        print(f"   评分明细:")
        for detail in score_data.get('score_detail', []):
            print(f"     - {detail}")
    else:
        print("   ❌ 失败")
