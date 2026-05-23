# -*- coding: utf-8 -*-
"""
AnySearch 数据获取模块
=====================
基于 AnySearch API 获取 A 股行情数据，作为 data_gateway 的主要数据源。

优势：
- 响应速度快（平均 3s）
- 数据字段丰富（OHLCV + PE/PB/换手率/市值）
- 稳定可靠

返回字段：
- open, high, low, close: K 线数据
- volume, amount: 成交量/成交额
- pe, pe_ttm: 市盈率
- pb: 市净率
- turnover_rate: 换手率
- circ_mv, total_mv: 流通市值/总市值
- pct_chg: 涨跌幅
- pre_close: 昨收
- dv_ratio, dv_ttm: 股息率
"""

import os
import sys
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


class AnySearchDataSource:
    """AnySearch 数据源"""
    
    def __init__(self, timeout: int = 30):
        """
        初始化 AnySearch 数据源
        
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
    
    def _parse_kline_json(self, text: str) -> Optional[Dict]:
        """从搜索结果中解析 K 线 JSON 数据"""
        try:
            # 查找 JSON 格式的数据
            # 格式: {"amount":341509.99,"change":0.08,...}
            import re
            
            # 匹配 JSON 对象
            json_pattern = r'\{[^{}]*\}'
            matches = re.findall(json_pattern, text)
            
            for match in matches:
                try:
                    data = json.loads(match)
                    # 检查是否包含必要的 K 线字段
                    required_fields = ['open', 'high', 'low', 'close']
                    if all(field in data for field in required_fields):
                        return data
                except json.JSONDecodeError:
                    continue
            
            return None
        except Exception as e:
            logger.error(f"Parse kline JSON error: {e}")
            return None
    
    def get_kline(self, code: str, days: int = 30) -> Optional[List[Dict]]:
        """
        获取个股 K 线数据
        
        Args:
            code: 股票代码（如 603390）
            days: 获取天数
            
        Returns:
            K 线数据列表，每个元素包含 OHLCV 等字段
        """
        cache_key = f"kline_{code}_{days}"
        
        # 检查缓存
        if cache_key in self._cache:
            cached_data, timestamp = self._cache[cache_key]
            if (datetime.now() - timestamp).seconds < self._cache_ttl:
                logger.debug(f"Cache hit for {cache_key}")
                return cached_data
        
        try:
            # 调用 AnySearch 获取数据
            output = self._run_anysearch(
                'search', 
                code,
                '--domain', 'finance',
                '--sub_domain', 'finance.cn_stock',
                '--zone', 'cn',
                '--max_results', str(days)
            )
            
            if not output:
                logger.warning(f"AnySearch returned empty for {code}")
                return None
            
            # 解析结果
            kline_data = []
            
            # 按行分割，查找包含 JSON 的行
            lines = output.split('\n')
            for line in lines:
                if '{' in line and '}' in line:
                    data = self._parse_kline_json(line)
                    if data:
                        # 转换为标准格式
                        def safe_float(val, default=0):
                            """安全转换为浮点数"""
                            if val is None or val == 'null':
                                return default
                            try:
                                return float(val)
                            except (ValueError, TypeError):
                                return default
                        
                        kline_item = {
                            'day': data.get('trade_date', ''),
                            'open': safe_float(data.get('open')),
                            'high': safe_float(data.get('high')),
                            'low': safe_float(data.get('low')),
                            'close': safe_float(data.get('close')),
                            'volume': safe_float(data.get('vol')),
                            'amount': safe_float(data.get('amount')) * 10000,  # 转换为元
                            'turnover': safe_float(data.get('turnover_rate')),
                            'pe': safe_float(data.get('pe')),
                            'pe_ttm': safe_float(data.get('pe_ttm')),
                            'pb': safe_float(data.get('pb')),
                            'circ_mv': safe_float(data.get('circ_mv')),
                            'total_mv': safe_float(data.get('total_mv')),
                            'pct_chg': safe_float(data.get('pct_chg')),
                            'pre_close': safe_float(data.get('pre_close')),
                            'dv_ratio': safe_float(data.get('dv_ratio')),
                            'source': 'anysearch'
                        }
                        kline_data.append(kline_item)
            
            if kline_data:
                # 按日期排序
                kline_data.sort(key=lambda x: x.get('day', ''))
                
                # 缓存结果
                self._cache[cache_key] = (kline_data, datetime.now())
                
                logger.info(f"AnySearch: Got {len(kline_data)} kline records for {code}")
                return kline_data
            else:
                logger.warning(f"AnySearch: No valid kline data parsed for {code}")
                return None
                
        except Exception as e:
            logger.error(f"AnySearch get_kline error for {code}: {e}")
            return None
    
    def get_realtime(self, code: str) -> Optional[Dict]:
        """
        获取个股实时数据
        
        Args:
            code: 股票代码
            
        Returns:
            实时数据字典
        """
        try:
            kline = self.get_kline(code, 1)
            if kline and len(kline) > 0:
                return kline[-1]
            return None
        except Exception as e:
            logger.error(f"AnySearch get_realtime error for {code}: {e}")
            return None
    
    def get_batch_kline(self, codes: List[str], days: int = 30) -> Dict[str, List[Dict]]:
        """
        批量获取多只股票的 K 线数据
        
        Args:
            codes: 股票代码列表
            days: 获取天数
            
        Returns:
            {code: kline_data} 字典
        """
        results = {}
        
        for code in codes:
            kline = self.get_kline(code, days)
            if kline:
                results[code] = kline
            else:
                logger.warning(f"AnySearch: Failed to get kline for {code}")
        
        return results
    
    def clear_cache(self):
        """清除缓存"""
        self._cache.clear()
        logger.info("AnySearch cache cleared")


# 全局实例
_anysearch_source = None


def get_anysearch_source() -> AnySearchDataSource:
    """获取 AnySearch 数据源单例"""
    global _anysearch_source
    if _anysearch_source is None:
        _anysearch_source = AnySearchDataSource()
    return _anysearch_source


if __name__ == '__main__':
    # 测试
    logging.basicConfig(level=logging.INFO)
    
    source = AnySearchDataSource()
    
    # 测试单只股票
    print("Testing single stock (603390)...")
    kline = source.get_kline('603390', 5)
    if kline:
        print(f"Got {len(kline)} records")
        print(f"Latest: {kline[-1]}")
    else:
        print("Failed")
    
    # 测试实时数据
    print("\nTesting realtime (603390)...")
    realtime = source.get_realtime('603390')
    if realtime:
        print(f"Realtime: {realtime}")
    else:
        print("Failed")
