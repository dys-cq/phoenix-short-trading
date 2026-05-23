# -*- coding: utf-8 -*-
"""
数据网关层
============
统一行情数据访问入口，按 references/data-contract.md 实现降级策略：

A 股行情数据源优先级（从高到低）：
1. **AnySearch**（首选）：基于搜索引擎的行情数据
   - 优势：响应快（3s）、字段丰富（OHLCV + PE/PB/换手率/市值）、稳定
   - 劣势：需要解析搜索结果
2. **akshare**（备选）：等价于 `akshare-one-mcp` MCP 工具的底层实现
   - 优势：返回字段全（含真实成交额、换手率）、社区维护
   - 劣势：东方财富接口在某些代理环境下不稳定
3. **SinaData**（降级）：本地 `tools/sina_data.py`，新浪移动端 API
   - 优势：稳定、覆盖全 A 股
   - 劣势：成交额是估算值

调用约定：
- AnySearch 优先，失败时降级到 akshare，再失败降级到 SinaData
- 同会话 5 分钟内同标的的 K 线缓存可复用（按 data-contract.md §6）
- 字段口径与 SinaData 保持一致：返回 List[Dict]，每条 {day, open, high, low, close, volume, amount, ...}
- 当所有数据源都失败时，返回 None；调用方负责处理"用户提供数据"模式

用法：
    from tools.data_gateway import DataGateway

    gw = DataGateway()
    bars = gw.get_kline("002181", days=30)         # 优先 AnySearch → akshare → sina
    quote = gw.get_full_quote("002181")            # 实时行情
    print(gw.last_source)                          # 看本次实际用的数据源
"""

import logging
import time
import warnings
from typing import Dict, List, Optional
from datetime import datetime, timedelta

try:
    from .sina_data import SinaData
    from .anysearch_data import AnySearchDataSource, get_anysearch_source
except ImportError:
    from sina_data import SinaData
    from anysearch_data import AnySearchDataSource, get_anysearch_source

logger = logging.getLogger(__name__)

# 可选依赖：akshare（如果用户没装就跳过这一层）
try:
    import akshare as ak
    HAS_AKSHARE = True
except ImportError:
    HAS_AKSHARE = False

# 抑制 akshare 偶尔的 warning
warnings.filterwarnings("ignore", category=FutureWarning, module="akshare")


# ============================================
# 缓存（简单内存缓存）
# ============================================

class _Cache:
    """同会话 5 分钟内的简单缓存"""
    def __init__(self, ttl_seconds: int = 300):
        self.ttl = ttl_seconds
        self._store: Dict[str, tuple] = {}  # key -> (timestamp, value)

    def get(self, key: str):
        item = self._store.get(key)
        if not item:
            return None
        ts, value = item
        if time.time() - ts > self.ttl:
            del self._store[key]
            return None
        return value

    def set(self, key: str, value):
        self._store[key] = (time.time(), value)

    def clear(self):
        self._store.clear()


# ============================================
# 数据网关
# ============================================

class DataGateway:
    """
    统一行情数据网关

    Args:
        prefer_anysearch: 是否优先使用 AnySearch（默认 True）
        prefer_akshare: 是否优先使用 akshare（默认 True）。设为 False 则直接用 SinaData。
        akshare_timeout: akshare 调用超时（秒），默认 5
        cache_ttl: 缓存有效期（秒），默认 300（5分钟）
        retry_akshare_in_session: akshare 在同会话失败 N 次后停用（默认 3 次）
    """

    def __init__(
        self,
        prefer_anysearch: bool = True,
        prefer_akshare: bool = True,
        akshare_timeout: int = 8,
        cache_ttl: int = 300,
        retry_akshare_in_session: int = 5,
    ):
        self.prefer_anysearch = prefer_anysearch
        self.prefer_akshare = prefer_akshare and HAS_AKSHARE
        self.akshare_timeout = akshare_timeout
        self.cache = _Cache(ttl_seconds=cache_ttl)
        self.sina = SinaData()
        self.anysearch = get_anysearch_source()
        self._akshare_failures = 0
        self._akshare_disabled = not HAS_AKSHARE
        self._max_failures = retry_akshare_in_session

        # 记录最近一次调用使用的源（anysearch/akshare/sina/cache）
        self.last_source: str = "unknown"

        if not HAS_AKSHARE:
            logger.info("akshare 未安装，仅使用 AnySearch 和 SinaData")
        elif not prefer_akshare:
            logger.info("已禁用 akshare 优先，仅使用 AnySearch 和 SinaData")

    # ----------------------------------------
    # 核心入口
    # ----------------------------------------

    def get_kline(
        self,
        code: str,
        days: int = 30,
        period: str = "day",
    ) -> Optional[List[Dict]]:
        """
        获取历史 K 线（OHLCV + 成交额）

        Returns:
            List[Dict]: 每条 {day, open, high, low, close, volume, amount, ...}
            失败返回 None
        """
        cache_key = f"kline:{code}:{days}:{period}"
        cached = self.cache.get(cache_key)
        if cached is not None:
            self.last_source = "cache"
            return cached

        # 1. 优先 AnySearch
        if self.prefer_anysearch:
            data = self._get_kline_anysearch(code, days)
            if data:
                self.last_source = "anysearch"
                self.cache.set(cache_key, data)
                return data
            logger.debug(f"AnySearch failed for {code}, falling back to akshare/sina")

        # 2. 次选 akshare
        if self.prefer_akshare and not self._akshare_disabled and period == "day":
            data = self._get_kline_akshare(code, days)
            if data:
                self.last_source = "akshare"
                self.cache.set(cache_key, data)
                return data
            # akshare 失败计数
            self._akshare_failures += 1
            if self._akshare_failures >= self._max_failures:
                self._akshare_disabled = True
                logger.warning(
                    f"akshare 在本会话内连续失败 {self._max_failures} 次，"
                    "已禁用 akshare，本会话剩余请求仅用 SinaData"
                )

        # 3. 降级到 SinaData
        data = self.sina.get_kline(code, days=days, period=period)
        if data:
            self.last_source = "sina"
            self.cache.set(cache_key, data)
        else:
            self.last_source = "failed"
        return data

    def get_realtime(self, code: str) -> Optional[Dict]:
        """实时行情（含 price/open/high/low/pre_close/change_pct）"""
        # 实时数据不缓存
        
        # 1. 优先 AnySearch
        if self.prefer_anysearch:
            data = self.anysearch.get_realtime(code)
            if data:
                self.last_source = "anysearch"
                return data
            logger.debug(f"AnySearch realtime failed for {code}, falling back to akshare/sina")

        # 2. 次选 akshare
        if self.prefer_akshare and not self._akshare_disabled:
            data = self._get_realtime_akshare(code)
            if data:
                self.last_source = "akshare"
                return data
            self._akshare_failures += 1
            if self._akshare_failures >= self._max_failures:
                self._akshare_disabled = True

        # 3. 降级到 SinaData
        data = self.sina.get_realtime(code)
        if data:
            self.last_source = "sina"
        else:
            self.last_source = "failed"
        return data

    def get_full_quote(self, code: str) -> Optional[Dict]:
        """完整行情（实时 + 量比 + 开盘涨幅）"""
        quote = self.get_realtime(code)
        if not quote:
            return None

        # 开盘涨幅
        pre_close = quote.get("pre_close", 0)
        open_price = quote.get("open", 0)
        if pre_close > 0 and open_price > 0:
            quote["open_pct"] = round((open_price - pre_close) / pre_close * 100, 2)
        else:
            quote["open_pct"] = 0

        # 量比（按策略口径：今日累计成交量 / 过去5日同期均量）
        # 这里用最近6日K线计算
        bars = self.get_kline(code, days=6)
        if bars and len(bars) >= 6:
            today_vol = bars[-1]["volume"]
            avg5_vol = sum(b["volume"] for b in bars[-6:-1]) / 5
            if avg5_vol > 0:
                quote["volume_ratio"] = round(today_vol / avg5_vol, 2)
            else:
                quote["volume_ratio"] = None
        else:
            quote["volume_ratio"] = None

        return quote

    # ----------------------------------------
    # AnySearch 实现
    # ----------------------------------------

    def _get_kline_anysearch(self, code: str, days: int) -> Optional[List[Dict]]:
        """通过 AnySearch 获取 K 线"""
        try:
            data = self.anysearch.get_kline(code, days)
            if data and len(data) > 0:
                # 转换为标准格式（移除 AnySearch 特有字段）
                standard_data = []
                for item in data:
                    standard_item = {
                        'day': item.get('day', ''),
                        'open': item.get('open', 0),
                        'high': item.get('high', 0),
                        'low': item.get('low', 0),
                        'close': item.get('close', 0),
                        'volume': item.get('volume', 0),
                        'amount': item.get('amount', 0),
                        'turnover': item.get('turnover', 0),
                    }
                    # 保留 AnySearch 特有字段（PE/PB/市值等）
                    if 'pe' in item:
                        standard_item['pe'] = item['pe']
                    if 'pe_ttm' in item:
                        standard_item['pe_ttm'] = item['pe_ttm']
                    if 'pb' in item:
                        standard_item['pb'] = item['pb']
                    if 'circ_mv' in item:
                        standard_item['circ_mv'] = item['circ_mv']
                    if 'total_mv' in item:
                        standard_item['total_mv'] = item['total_mv']
                    if 'pct_chg' in item:
                        standard_item['pct_chg'] = item['pct_chg']
                    if 'dv_ratio' in item:
                        standard_item['dv_ratio'] = item['dv_ratio']
                    
                    standard_data.append(standard_item)
                
                logger.info(f"AnySearch: Got {len(standard_data)} kline records for {code}")
                return standard_data
            return None
        except Exception as e:
            logger.error(f"AnySearch kline error for {code}: {e}")
            return None

    # ----------------------------------------
    # akshare 实现
    # ----------------------------------------

    def _convert_code_for_sina_via_ak(self, code: str) -> str:
        """转换为 akshare 新浪接口的格式 (sz002181 / sh600000)"""
        code = code.strip()
        if code.startswith(("sh", "sz", "bj")):
            return code
        if code.startswith("6") or code.startswith("68"):
            return f"sh{code}"
        elif code.startswith(("00", "30")):
            return f"sz{code}"
        elif code.startswith(("8", "4")):
            return f"bj{code}"
        return f"sz{code}"

    def _get_kline_akshare(self, code: str, days: int) -> Optional[List[Dict]]:
        """
        通过 akshare 获取 K 线

        实测：
        - stock_zh_a_hist (东方财富)：返回字段全，但代理环境下经常超时
        - stock_zh_a_daily (新浪)：稳定，含成交额、换手率
        优先用新浪源以保证稳定性。
        """
        if not HAS_AKSHARE:
            return None

        # 计算起止日期
        end_dt = datetime.now()
        start_dt = end_dt - timedelta(days=int(days * 1.6) + 10)  # 倍数缓冲非交易日
        start_str = start_dt.strftime("%Y%m%d")
        end_str = end_dt.strftime("%Y%m%d")

        try:
            # 方案1：stock_zh_a_daily（新浪源，稳定）
            sina_code = self._convert_code_for_sina_via_ak(code)
            df = ak.stock_zh_a_daily(
                symbol=sina_code,
                start_date=start_str,
                end_date=end_str,
                adjust="qfq",
            )
            if df is not None and not df.empty:
                bars = []
                for _, row in df.iterrows():
                    bar = {
                        "day": str(row.get("date", "")),
                        "open": float(row.get("open", 0)),
                        "high": float(row.get("high", 0)),
                        "low": float(row.get("low", 0)),
                        "close": float(row.get("close", 0)),
                        "volume": float(row.get("volume", 0)),
                        "amount": float(row.get("amount", 0)),
                        "turnover": float(row.get("turnover", 0)) if "turnover" in row else 0,
                    }
                    bars.append(bar)
                # 取最后 days 条
                bars = bars[-days:]
                if bars:
                    logger.info(f"akshare (sina): Got {len(bars)} bars for {code}")
                    return bars
        except Exception as e:
            logger.debug(f"akshare stock_zh_a_daily failed for {code}: {e}")

        try:
            # 方案2：stock_zh_a_hist（东方财富源）
            df = ak.stock_zh_a_hist(
                symbol=code,
                period="daily",
                start_date=start_str,
                end_date=end_str,
                adjust="qfq",
            )
            if df is not None and not df.empty:
                bars = []
                for _, row in df.iterrows():
                    bar = {
                        "day": str(row.get("日期", "")),
                        "open": float(row.get("开盘", 0)),
                        "high": float(row.get("最高", 0)),
                        "low": float(row.get("最低", 0)),
                        "close": float(row.get("收盘", 0)),
                        "volume": float(row.get("成交量", 0)),
                        "amount": float(row.get("成交额", 0)),
                        "turnover": float(row.get("换手率", 0)) if "换手率" in row else 0,
                    }
                    bars.append(bar)
                bars = bars[-days:]
                if bars:
                    logger.info(f"akshare (eastmoney): Got {len(bars)} bars for {code}")
                    return bars
        except Exception as e:
            logger.debug(f"akshare stock_zh_a_hist failed for {code}: {e}")

        return None

    def _get_realtime_akshare(self, code: str) -> Optional[Dict]:
        """通过 akshare 获取实时行情"""
        if not HAS_AKSHARE:
            return None

        try:
            sina_code = self._convert_code_for_sina_via_ak(code)
            df = ak.stock_zh_a_spot_em()
            if df is not None and not df.empty:
                row = df[df["代码"] == code]
                if not row.empty:
                    row = row.iloc[0]
                    return {
                        "code": code,
                        "name": str(row.get("名称", "")),
                        "price": float(row.get("最新价", 0)),
                        "open": float(row.get("今开", 0)),
                        "high": float(row.get("最高", 0)),
                        "low": float(row.get("最低", 0)),
                        "pre_close": float(row.get("昨收", 0)),
                        "change_pct": float(row.get("涨跌幅", 0)),
                        "volume": float(row.get("成交量", 0)),
                        "amount": float(row.get("成交额", 0)),
                    }
        except Exception as e:
            logger.debug(f"akshare realtime failed for {code}: {e}")

        return None

    # ----------------------------------------
    # 工具方法
    # ----------------------------------------

    def clear_cache(self):
        """清除缓存"""
        self.cache.clear()
        logger.info("DataGateway cache cleared")

    def get_data_source_info(self) -> Dict:
        """获取数据源状态信息"""
        return {
            "anysearch": {
                "enabled": self.prefer_anysearch,
                "status": "available"
            },
            "akshare": {
                "enabled": self.prefer_akshare,
                "installed": HAS_AKSHARE,
                "failures": self._akshare_failures,
                "disabled": self._akshare_disabled
            },
            "sina": {
                "enabled": True,
                "status": "available"
            }
        }


if __name__ == '__main__':
    # 测试
    logging.basicConfig(level=logging.INFO)
    
    gw = DataGateway()
    
    print("=== DataGateway 测试 ===")
    print(f"数据源状态: {gw.get_data_source_info()}")
    
    # 测试 K 线获取
    print("\n1. 测试 K 线获取 (603390)...")
    kline = gw.get_kline('603390', 5)
    if kline:
        print(f"   ✅ 成功，数据源: {gw.last_source}")
        print(f"   记录数: {len(kline)}")
        print(f"   最新: {kline[-1]}")
    else:
        print("   ❌ 失败")
    
    # 测试实时行情
    print("\n2. 测试实时行情 (603390)...")
    realtime = gw.get_realtime('603390')
    if realtime:
        print(f"   ✅ 成功，数据源: {gw.last_source}")
        print(f"   数据: {realtime}")
    else:
        print("   ❌ 失败")
    
    # 测试完整行情
    print("\n3. 测试完整行情 (603390)...")
    full = gw.get_full_quote('603390')
    if full:
        print(f"   ✅ 成功，数据源: {gw.last_source}")
        print(f"   量比: {full.get('volume_ratio')}")
        print(f"   开盘涨幅: {full.get('open_pct')}%")
    else:
        print("   ❌ 失败")
