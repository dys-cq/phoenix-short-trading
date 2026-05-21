# -*- coding: utf-8 -*-
"""
新浪财经数据获取工具
====================
基于新浪移动端API，支持所有A股（沪深主板、创业板、科创板）的K线和实时行情获取。

用法：
    from tools.sina_data import SinaData

    sd = SinaData()

    # 获取日K线（最近30根）
    bars = sd.get_kline("600386", days=30)

    # 获取实时行情
    quote = sd.get_realtime("600386")

    # 批量获取实时行情
    quotes = sd.get_realtime_batch(["600386", "002181", "300263"])
"""

import json
import time
import re
import requests
from typing import Optional, List, Dict, Any
from datetime import datetime


class SinaData:
    """新浪财经数据获取类"""

    def __init__(self, timeout: int = 15, retry: int = 3, delay: float = 0.3):
        self.timeout = timeout
        self.retry = retry
        self.delay = delay
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                          '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': '*/*',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Referer': 'https://finance.sina.com.cn/'
        })

    # ========================================
    # 代码转换
    # ========================================

    @staticmethod
    def convert_code(code: str) -> str:
        """将纯数字代码转换为新浪格式（sh/sz前缀）"""
        code = code.strip()
        if code.startswith(('sh', 'sz', 'bj')):
            return code
        if code.startswith('6') or code.startswith('68'):
            return f"sh{code}"
        elif code.startswith(('00', '30')):
            return f"sz{code}"
        elif code.startswith(('8', '4')):
            return f"bj{code}"
        else:
            return f"sz{code}"

    # ========================================
    # K线数据
    # ========================================

    def get_kline(
        self,
        code: str,
        days: int = 30,
        period: str = 'day'
    ) -> Optional[List[Dict]]:
        """
        获取历史K线数据

        Args:
            code: 股票代码（纯数字，如 "600386"）
            days: 获取条数（默认30）
            period: 周期 - day/5m/15m/30m/60m

        Returns:
            List[Dict]: K线数据列表，每条包含:
                - day: 日期 "YYYY-MM-DD"
                - open/high/low/close: 价格
                - volume: 成交量
            失败返回 None
        """
        symbol = self.convert_code(code)

        # 周期映射
        scale_map = {
            'day': '240', '1d': '240', 'd': '240',
            '5m': '5', '15m': '15', '30m': '30', '60m': '60', '120m': '120'
        }
        scale = scale_map.get(period, '240')

        url = "https://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData"
        params = {
            'symbol': symbol,
            'scale': scale,
            'ma': 'no',
            'datalen': str(days)
        }

        for attempt in range(self.retry):
            try:
                resp = self.session.get(url, params=params, timeout=self.timeout)
                resp.raise_for_status()
                data = json.loads(resp.text)
                if data and isinstance(data, list):
                    # 标准化字段类型
                    for bar in data:
                        bar['open'] = float(bar['open'])
                        bar['high'] = float(bar['high'])
                        bar['low'] = float(bar['low'])
                        bar['close'] = float(bar['close'])
                        bar['volume'] = int(bar['volume'])
                        # 成交额：新浪K线接口不返回，用均价×成交量近似
                        avg_price = (bar['open'] + bar['high'] + bar['low'] + bar['close']) / 4
                        bar['amount'] = round(bar['volume'] * avg_price, 2)
                        bar['amount_note'] = 'estimated'  # 标记为估算值
                    return data
                return None
            except Exception as e:
                if attempt < self.retry - 1:
                    time.sleep(self.delay * (attempt + 1))
                else:
                    print(f"[SinaData] get_kline({code}) 失败: {e}")
        return None

    # ========================================
    # 实时行情
    # ========================================

    def get_realtime(self, code: str) -> Optional[Dict]:
        """
        获取单只股票实时行情

        Args:
            code: 股票代码

        Returns:
            Dict: 包含 code/name/price/open/high/low/pre_close/volume/amount/change_pct 等
        """
        symbol = self.convert_code(code)
        url = f"http://hq.sinajs.cn/list={symbol}"

        for attempt in range(self.retry):
            try:
                resp = self.session.get(url, timeout=self.timeout)
                resp.raise_for_status()
                text = resp.content.decode('gbk')

                pattern = rf'hq_str_{symbol}="(.*)"'
                match = re.search(pattern, text)
                if not match:
                    return None

                data_str = match.group(1)
                if not data_str:
                    return None

                fields = data_str.split(',')
                if len(fields) < 32:
                    return None

                name = fields[0]
                open_price = float(fields[1]) if fields[1] else 0
                pre_close = float(fields[2]) if fields[2] else 0
                price = float(fields[3]) if fields[3] else 0
                high = float(fields[4]) if fields[4] else 0
                low = float(fields[5]) if fields[5] else 0
                volume = float(fields[8]) if fields[8] else 0
                amount = float(fields[9]) if fields[9] else 0

                change_pct = round((price - pre_close) / pre_close * 100, 2) if pre_close > 0 else 0

                return {
                    'code': code,
                    'name': name,
                    'price': price,
                    'open': open_price,
                    'high': high,
                    'low': low,
                    'pre_close': pre_close,
                    'change_pct': change_pct,
                    'volume': volume,
                    'amount': amount,
                    'date': fields[30] if len(fields) > 30 else '',
                    'time': fields[31] if len(fields) > 31 else '',
                }
            except Exception as e:
                if attempt < self.retry - 1:
                    time.sleep(self.delay * (attempt + 1))
                else:
                    print(f"[SinaData] get_realtime({code}) 失败: {e}")
        return None

    def get_realtime_batch(self, codes: List[str]) -> Dict[str, Dict]:
        """
        批量获取实时行情

        Args:
            codes: 股票代码列表

        Returns:
            Dict[str, Dict]: {代码: 行情数据}
        """
        symbols = [self.convert_code(c) for c in codes]
        url = f"http://hq.sinajs.cn/list={','.join(symbols)}"

        try:
            resp = self.session.get(url, timeout=self.timeout)
            resp.raise_for_status()
            text = resp.content.decode('gbk')

            results = {}
            pattern = r'var hq_str_(\w+)="(.+?)";'
            matches = re.findall(pattern, text)

            for symbol, data_str in matches:
                if not data_str:
                    continue
                fields = data_str.split(',')
                if len(fields) < 32:
                    continue

                orig_code = symbol[2:]  # 去掉 sh/sz 前缀
                name = fields[0]
                price = float(fields[3]) if fields[3] else 0
                pre_close = float(fields[2]) if fields[2] else 0
                change_pct = round((price - pre_close) / pre_close * 100, 2) if pre_close > 0 else 0

                results[orig_code] = {
                    'code': orig_code,
                    'name': name,
                    'price': price,
                    'open': float(fields[1]) if fields[1] else 0,
                    'high': float(fields[4]) if fields[4] else 0,
                    'low': float(fields[5]) if fields[5] else 0,
                    'pre_close': pre_close,
                    'change_pct': change_pct,
                    'volume': float(fields[8]) if fields[8] else 0,
                    'amount': float(fields[9]) if fields[9] else 0,
                }

            return results
        except Exception as e:
            print(f"[SinaData] get_realtime_batch 失败: {e}")
            return {}

    # ========================================
    # 量比计算
    # ========================================

    def calc_volume_ratio(self, code: str) -> Optional[Dict]:
        """
        计算量比（策略口径）

        量比 = 今日累计成交量 / 过去5日同期均量
        非交易时段使用: 最后一日成交量 / 前5日均量

        Args:
            code: 股票代码

        Returns:
            Dict: {volume_ratio, today_volume, avg5_volume, note}
        """
        # 获取最近6日K线（最后1日 + 前5日）
        bars = self.get_kline(code, days=6)
        if not bars or len(bars) < 6:
            return None

        today_vol = bars[-1]['volume']
        avg5_vol = sum(b['volume'] for b in bars[-6:-1]) / 5

        if avg5_vol == 0:
            return None

        ratio = round(today_vol / avg5_vol, 2)

        return {
            'volume_ratio': ratio,
            'today_volume': today_vol,
            'avg5_volume': int(avg5_vol),
            'note': '策略口径量比（今日成交量/前5日均量）'
        }

    def get_full_quote(self, code: str) -> Optional[Dict]:
        """
        获取完整行情数据（实时行情 + 量比 + 开盘涨幅）

        满足凤凰归巢技能所需的全部实时字段：
        - price/open/high/low/pre_close/volume/amount
        - volume_ratio（量比）
        - open_pct（开盘涨幅%）

        Args:
            code: 股票代码

        Returns:
            Dict: 完整行情数据
        """
        quote = self.get_realtime(code)
        if not quote:
            return None

        # 计算开盘涨幅
        pre_close = quote.get('pre_close', 0)
        open_price = quote.get('open', 0)
        if pre_close > 0 and open_price > 0:
            quote['open_pct'] = round((open_price - pre_close) / pre_close * 100, 2)
        else:
            quote['open_pct'] = 0

        # 计算量比
        vr = self.calc_volume_ratio(code)
        if vr:
            quote['volume_ratio'] = vr['volume_ratio']
            quote['volume_ratio_note'] = vr['note']
        else:
            quote['volume_ratio'] = None
            quote['volume_ratio_note'] = '量比计算失败（历史数据不足）'

        return quote

    # ========================================
    # 便捷方法
    # ========================================

    def get_kline_batch(
        self,
        codes: List[str],
        days: int = 30,
        period: str = 'day',
        sleep: float = 0.3
    ) -> Dict[str, List[Dict]]:
        """
        批量获取K线数据

        Args:
            codes: 股票代码列表
            days: 获取条数
            period: 周期
            sleep: 每次请求间隔（秒）

        Returns:
            Dict[str, List[Dict]]: {代码: K线数据}
        """
        results = {}
        for i, code in enumerate(codes):
            data = self.get_kline(code, days=days, period=period)
            if data:
                results[code] = data
            if i < len(codes) - 1:
                time.sleep(sleep)
        return results


# ============================================
# 命令行入口
# ============================================

if __name__ == "__main__":
    import sys

    sd = SinaData()

    if len(sys.argv) < 2:
        print("用法:")
        print("  python sina_data.py kline 600386 [天数]    # 获取K线")
        print("  python sina_data.py quote 600386           # 实时行情")
        print("  python sina_data.py full 600386            # 完整行情(含量比)")
        print("  python sina_data.py batch 600386,002181,300263 [天数]  # 批量K线")
        sys.exit(0)

    cmd = sys.argv[1]

    if cmd == "kline":
        code = sys.argv[2]
        days = int(sys.argv[3]) if len(sys.argv) > 3 else 30
        bars = sd.get_kline(code, days=days)
        if bars:
            print(f"{code} 最近{len(bars)}根日K线:")
            print(f"{'日期':<12} {'开盘':>8} {'最高':>8} {'最低':>8} {'收盘':>8} {'成交量':>12} {'成交额(万)':>12}")
            print("-" * 76)
            for bar in bars:
                amt_wan = bar.get('amount', 0) / 10000
                print(f"{bar['day']:<12} {bar['open']:>8.2f} {bar['high']:>8.2f} "
                      f"{bar['low']:>8.2f} {bar['close']:>8.2f} {bar['volume']:>12,} {amt_wan:>12,.0f}")
            if bars[0].get('amount_note') == 'estimated':
                print("  (注: 成交额为估算值 ≈ 成交量×均价)")
        else:
            print(f"获取 {code} K线失败")

    elif cmd == "quote":
        code = sys.argv[2]
        q = sd.get_realtime(code)
        if q:
            print(f"{q['name']}({q['code']})")
            print(f"  最新价: {q['price']}  涨跌幅: {q['change_pct']}%")
            print(f"  开盘: {q['open']}  最高: {q['high']}  最低: {q['low']}")
            print(f"  昨收: {q['pre_close']}  成交量: {q['volume']:,.0f}")
        else:
            print(f"获取 {code} 行情失败")

    elif cmd == "full":
        code = sys.argv[2]
        q = sd.get_full_quote(code)
        if q:
            print(f"{q['name']}({q['code']})")
            print(f"  最新价: {q['price']}  涨跌幅: {q['change_pct']}%")
            print(f"  开盘: {q['open']}  最高: {q['high']}  最低: {q['low']}")
            print(f"  昨收: {q['pre_close']}  成交量: {q['volume']:,.0f}")
            print(f"  开盘涨幅: {q.get('open_pct', 'N/A')}%")
            vr = q.get('volume_ratio')
            print(f"  量比: {vr if vr else 'N/A'}  ({q.get('volume_ratio_note', '')})")
        else:
            print(f"获取 {code} 完整行情失败")

    elif cmd == "batch":
        codes = sys.argv[2].split(",")
        days = int(sys.argv[3]) if len(sys.argv) > 3 else 30
        print(f"批量获取 {len(codes)} 只股票K线...")
        results = sd.get_kline_batch(codes, days=days)
        print(f"成功: {len(results)}/{len(codes)}")
        for code, bars in results.items():
            last = bars[-1]
            prev = bars[-2] if len(bars) > 1 else bars[-1]
            pct = (last['close'] - prev['close']) / prev['close'] * 100
            print(f"  {code}: 最新 {last['day']} 收{last['close']:.2f} ({pct:+.1f}%)")

    else:
        print(f"未知命令: {cmd}")
