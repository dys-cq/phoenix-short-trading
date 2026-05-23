# -*- coding: utf-8 -*-
"""
AnySearch 优化版凤凰扫描器
==========================
基于 AnySearch API 优化凤凰候选股扫描，提升扫描速度。

优化策略：
1. 使用 AnySearch 批量获取股票数据
2. 并发处理多只股票
3. 缓存机制减少重复请求
4. 智能过滤减少无效扫描

用法：
    from tools.phoenix_scanner_optimized import OptimizedPhoenixScanner

    scanner = OptimizedPhoenixScanner()
    
    # 从涨停池扫描
    candidates = scanner.scan_from_limit_up()
    
    # 批量扫描指定股票
    candidates = scanner.scan_codes(['603390', '002181', '603278'])
"""

import os
import sys
import time
import logging
from typing import Dict, List, Optional, Set
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

# 添加技能目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.data_gateway import DataGateway
from tools.xgt_data import XgtData
from tools.phoenix_scanner import PhoenixCandidate, PhoenixScanner, get_threshold

logger = logging.getLogger(__name__)


class OptimizedPhoenixScanner:
    """优化版凤凰扫描器"""
    
    def __init__(
        self,
        gateway: Optional[DataGateway] = None,
        xgt: Optional[XgtData] = None,
        max_workers: int = 5,
        use_cache: bool = True,
    ):
        """
        初始化优化版扫描器
        
        Args:
            gateway: 数据网关
            xgt: 选股通数据
            max_workers: 最大并发数
            use_cache: 是否使用缓存
        """
        self.gateway = gateway or DataGateway()
        self.xgt = xgt or XgtData()
        self.max_workers = max_workers
        self.use_cache = use_cache
        
        # 缓存
        self._kline_cache: Dict[str, List[Dict]] = {}
        self._cache_ttl = 300  # 5 分钟
        self._cache_timestamps: Dict[str, float] = {}
        
        # 已扫描股票（避免重复）
        self._scanned_codes: Set[str] = set()
    
    def _get_kline_cached(self, code: str, days: int = 20) -> Optional[List[Dict]]:
        """获取 K 线数据（带缓存）"""
        cache_key = f"{code}_{days}"
        
        # 检查缓存
        if self.use_cache and cache_key in self._kline_cache:
            timestamp = self._cache_timestamps.get(cache_key, 0)
            if time.time() - timestamp < self._cache_ttl:
                logger.debug(f"Cache hit for {code}")
                return self._kline_cache[cache_key]
        
        # 获取数据
        kline = self.gateway.get_kline(code, days=days)
        
        # 缓存结果
        if kline and self.use_cache:
            self._kline_cache[cache_key] = kline
            self._cache_timestamps[cache_key] = time.time()
        
        return kline
    
    def _analyze_single_optimized(
        self,
        code: str,
        name: Optional[str] = None,
        days: int = 20,
        is_st: bool = False,
    ) -> Optional[PhoenixCandidate]:
        """分析单只股票（优化版）"""
        # 跳过已扫描
        if code in self._scanned_codes:
            return None
        
        bars = self._get_kline_cached(code, days=days)
        if not bars or len(bars) < 5:
            return None
        
        threshold = get_threshold(code, is_st)
        
        # 识别涨停日
        limit_up_days = []
        for i in range(1, len(bars)):
            prev_close = bars[i - 1]['close']
            curr_close = bars[i]['close']
            if prev_close > 0:
                pct = (curr_close - prev_close) / prev_close * 100
                if pct >= threshold:
                    limit_up_days.append({
                        'idx': i,
                        'date': bars[i]['day'],
                        'pct': pct,
                        'open': bars[i]['open'],
                        'high': bars[i]['high'],
                        'low': bars[i]['low'],
                        'close': bars[i]['close'],
                        'volume': bars[i]['volume'],
                    })
        
        if not limit_up_days:
            return None
        
        # 找最近的二连板
        two_board = None
        for j in range(1, len(limit_up_days)):
            if limit_up_days[j]['idx'] - limit_up_days[j - 1]['idx'] == 1:
                two_board = (limit_up_days[j - 1], limit_up_days[j])
        
        candidate = PhoenixCandidate(
            code=code,
            name=name or code,
            classification="非标准",
            valid=True,
            is_two_board=two_board is not None,
        )
        
        candidate.latest_close = bars[-1]['close']
        
        if not two_board:
            candidate.notes = f"近期涨停 {len(limit_up_days)} 次，但无标准二连板"
            self._scanned_codes.add(code)
            return candidate
        
        first, second = two_board
        candidate.first_board_date = first['date']
        candidate.second_board_date = second['date']
        candidate.first_board_high = first['high']
        candidate.first_board_open = first['open']
        candidate.first_board_close = first['close']
        candidate.first_board_mid = (first['open'] + first['close']) / 2
        candidate.second_board_high = second['high']
        candidate.second_board_open = second['open']
        candidate.second_board_close = second['close']
        
        # 计算回调
        after_second = bars[second['idx'] + 1:]
        if after_second:
            lowest = min(bar['low'] for bar in after_second)
            candidate.retrace_low = lowest
            
            # 计算振幅
            max_amplitude = 0
            for bar in after_second:
                if bar['open'] > 0:
                    amplitude = (bar['high'] - bar['low']) / bar['open'] * 100
                    max_amplitude = max(max_amplitude, amplitude)
            candidate.max_amplitude = max_amplitude
            
            # 计算平均量能
            if second['volume'] > 0:
                avg_volume = sum(bar['volume'] for bar in after_second) / len(after_second)
                candidate.avg_volume_ratio = avg_volume / second['volume']
            
            # 分类
            if lowest >= second['high'] * 0.98:
                candidate.classification = "高位金凤凰"
            elif lowest >= first['high'] * 0.98:
                candidate.classification = "腰部银凤凰"
            elif lowest >= candidate.first_board_mid * 0.98:
                candidate.classification = "低位火凤凰"
            
            # 失效判断
            if max_amplitude > 15:
                candidate.valid = False
                candidate.notes = f"振幅 {max_amplitude:.1f}% > 15%"
            elif any(bar['close'] < first['low'] for bar in after_second):
                candidate.valid = False
                candidate.notes = "跌破首板低点"
        
        self._scanned_codes.add(code)
        return candidate
    
    def scan_codes(
        self,
        codes: List[str],
        names: Optional[Dict[str, str]] = None,
        days: int = 20,
        progress: bool = True,
    ) -> List[PhoenixCandidate]:
        """
        批量扫描股票列表（并发版）
        
        Args:
            codes: 股票代码列表
            names: 股票名称字典
            days: K 线天数
            progress: 是否显示进度
            
        Returns:
            候选列表
        """
        results = []
        total = len(codes)
        completed = 0
        
        # 过滤已扫描
        codes_to_scan = [c for c in codes if c not in self._scanned_codes]
        
        if not codes_to_scan:
            if progress:
                print(f"  所有 {total} 只股票已扫描过")
            return results
        
        if progress:
            print(f"  开始扫描 {len(codes_to_scan)} 只股票（并发数: {self.max_workers}）...")
        
        # 并发扫描
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # 提交任务
            future_to_code = {}
            for code in codes_to_scan:
                name = (names or {}).get(code)
                is_st = bool(name and 'ST' in name.upper())
                future = executor.submit(
                    self._analyze_single_optimized,
                    code, name, days, is_st
                )
                future_to_code[future] = code
            
            # 收集结果
            for future in as_completed(future_to_code):
                code = future_to_code[future]
                completed += 1
                
                try:
                    candidate = future.result()
                    if candidate:
                        results.append(candidate)
                except Exception as e:
                    logger.warning(f"分析 {code} 失败: {e}")
                
                # 进度显示
                if progress and completed % 10 == 0:
                    print(f"  扫描进度: {completed}/{len(codes_to_scan)}")
        
        if progress:
            print(f"  扫描完成: {len(results)} 只候选")
        
        return results
    
    def scan_from_limit_up(
        self,
        days: int = 20,
        exclude_st: bool = True,
        exclude_high_board: int = 4,
    ) -> List[PhoenixCandidate]:
        """
        从今日涨停池中筛选凤凰候选（优化版）
        
        Args:
            days: 每只股票拉取的 K 线天数
            exclude_st: 是否剔除 ST 股
            exclude_high_board: 剔除连板天数 >= 该值的股票
            
        Returns:
            候选列表
        """
        pool = self.xgt.get_limit_up()
        if not pool:
            print("⚠️ 涨停池为空")
            return []
        
        print(f"📊 涨停池共 {len(pool)} 只股票")
        
        # 过滤
        filtered = []
        for s in pool:
            if exclude_st and ('ST' in s['name'].upper() or '*' in s['name']):
                continue
            if s.get('limit_up_days', 1) >= exclude_high_board:
                continue
            if s['code'].startswith(('8', '4')):
                continue
            filtered.append(s)
        
        print(f"📋 过滤后剩余 {len(filtered)} 只待分析")
        
        # 扫描
        names = {s['code']: s['name'] for s in filtered}
        codes = [s['code'] for s in filtered]
        return self.scan_codes(codes, names=names, days=days)
    
    def clear_cache(self):
        """清除缓存"""
        self._kline_cache.clear()
        self._cache_timestamps.clear()
        self._scanned_codes.clear()
        logger.info("Phoenix scanner cache cleared")


if __name__ == '__main__':
    # 测试
    logging.basicConfig(level=logging.INFO)
    
    scanner = OptimizedPhoenixScanner(max_workers=3)
    
    print("=== 优化版凤凰扫描器测试 ===\n")
    
    # 测试1: 扫描指定股票
    print("1. 扫描指定股票...")
    codes = ['603390', '002181', '603278', '002782', '300308']
    start = time.time()
    candidates = scanner.scan_codes(codes, progress=True)
    elapsed = time.time() - start
    print(f"   耗时: {elapsed:.2f}s")
    print(f"   候选: {len(candidates)} 只")
    
    # 测试2: 从涨停池扫描
    print("\n2. 从涨停池扫描...")
    start = time.time()
    candidates = scanner.scan_from_limit_up()
    elapsed = time.time() - start
    print(f"   耗时: {elapsed:.2f}s")
    print(f"   候选: {len(candidates)} 只")
