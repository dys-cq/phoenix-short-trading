# -*- coding: utf-8 -*-
"""
数据网关层
============
统一行情数据访问入口，按 references/data-contract.md 实现降级策略：

A 股行情数据源优先级（从高到低）：
1. **akshare**（首选）：等价于 `akshare-one-mcp` MCP 工具的底层实现
   - 优势：返回字段全（含真实成交额、换手率）、社区维护
   - 劣势：东方财富接口在某些代理环境下不稳定
2. **SinaData**（降级）：本地 `tools/sina_data.py`，新浪移动端 API
   - 优势：稳定、覆盖全 A 股
   - 劣势：成交额是估算值

调用约定：
- 默认 5 秒超时，超时即降级
- 同会话 5 分钟内同标的的 K 线缓存可复用（按 data-contract.md §6）
- 字段口径与 SinaData 保持一致：返回 List[Dict]，每条 {day, open, high, low, close, volume, amount, ...}
- 当上游 akshare 与 SinaData 都失败时，返回 None；调用方负责处理"用户提供数据"模式

用法：
    from tools.data_gateway import DataGateway

    gw = DataGateway()
    bars = gw.get_kline("002181", days=30)         # 优先 akshare → 失败用 sina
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
except ImportError:
    from sina_data import SinaData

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
        prefer_akshare: 是否优先使用 akshare（默认 True）。设为 False 则直接用 SinaData。
        akshare_timeout: akshare 调用超时（秒），默认 5
        cache_ttl: 缓存有效期（秒），默认 300（5分钟）
        retry_akshare_in_session: akshare 在同会话失败 N 次后停用（默认 3 次）
    """

    def __init__(
        self,
        prefer_akshare: bool = True,
        akshare_timeout: int = 8,
        cache_ttl: int = 300,
        retry_akshare_in_session: int = 5,
    ):
        self.prefer_akshare = prefer_akshare and HAS_AKSHARE
        self.akshare_timeout = akshare_timeout
        self.cache = _Cache(ttl_seconds=cache_ttl)
        self.sina = SinaData()
        self._akshare_failures = 0
        self._akshare_disabled = not HAS_AKSHARE
        self._max_failures = retry_akshare_in_session

        # 记录最近一次调用使用的源（akshare/sina/cache）
        self.last_source: str = "unknown"

        if not HAS_AKSHARE:
            logger.info("akshare 未安装，仅使用 SinaData")
        elif not prefer_akshare:
            logger.info("已禁用 akshare 优先，仅使用 SinaData")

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

        # 1. 优先 akshare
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

        # 2. 降级到 SinaData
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
        if self.prefer_akshare and not self._akshare_disabled:
            data = self._get_realtime_akshare(code)
            if data:
                self.last_source = "akshare"
                return data
            self._akshare_failures += 1
            if self._akshare_failures >= self._max_failures:
                self._akshare_disabled = True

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
            sina_symbol = self._convert_code_for_sina_via_ak(code)
            df = _call_with_timeout(
                ak.stock_zh_a_daily,
                self.akshare_timeout,
                symbol=sina_symbol,
                adjust="qfq",
                start_date=start_str,
                end_date=end_str,
            )
            if df is None or len(df) == 0:
                return None

            # 取最近 days 条
            df = df.tail(days)

            # 标准化字段
            bars = []
            for _, row in df.iterrows():
                day_val = row["date"]
                # 处理 date 字段（可能是 datetime 或 str）
                if hasattr(day_val, "strftime"):
                    day_str = day_val.strftime("%Y-%m-%d")
                else:
                    day_str = str(day_val)[:10]

                bars.append({
                    "day": day_str,
                    "open": float(row["open"]),
                    "high": float(row["high"]),
                    "low": float(row["low"]),
                    "close": float(row["close"]),
                    "volume": int(row["volume"]),
                    "amount": float(row["amount"]) if "amount" in row else 0,
                    "amount_note": "real" if "amount" in row else "missing",
                    "turnover": float(row["turnover"]) if "turnover" in row else None,
                })
            return bars

        except TimeoutError:
            logger.warning(f"akshare K 线超时（{code}），降级到 SinaData")
            return None
        except Exception as e:
            logger.warning(f"akshare 获取 K 线失败（{code}）: {e}")
            return None

    def _get_realtime_akshare(self, code: str) -> Optional[Dict]:
        """通过 akshare 获取实时行情。当前仍用 SinaData 的方式（akshare 实时接口需要拉全市场）。"""
        # 经测试，akshare 的 stock_zh_a_spot_em 需要拉全市场（4000+ 只），
        # 性能差且不稳定。直接用 SinaData 的方式更高效。
        # 这里返回 None 让降级到 SinaData。
        return None

    # ----------------------------------------
    # 状态查询
    # ----------------------------------------

    def status(self) -> Dict:
        """查看网关当前状态"""
        return {
            "prefer_akshare": self.prefer_akshare,
            "akshare_installed": HAS_AKSHARE,
            "akshare_disabled": self._akshare_disabled,
            "akshare_failures": self._akshare_failures,
            "last_source": self.last_source,
            "cache_size": len(self.cache._store),
        }


# ============================================
# 工具函数：超时调用
# ============================================

def _call_with_timeout(func, timeout: int, *args, **kwargs):
    """
    用线程池实现简单的超时调用（Windows 没有 SIGALRM）

    Note:
        akshare 内部用 requests 库，requests 自身的 timeout 参数对底层
        connect/read 阶段生效，但代理超时有时会绕过。这里加一层外层
        超时是双保险。
    """
    from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(func, *args, **kwargs)
        try:
            return future.result(timeout=timeout)
        except FuturesTimeoutError:
            raise TimeoutError(f"调用超时 ({timeout}s)")


# ============================================
# 命令行入口
# ============================================

if __name__ == "__main__":
    import sys
    import json

    gw = DataGateway()

    if len(sys.argv) < 2:
        print("用法:")
        print("  python data_gateway.py kline <code> [days]   # 获取K线")
        print("  python data_gateway.py quote <code>          # 实时行情")
        print("  python data_gateway.py full <code>           # 完整行情(含量比)")
        print("  python data_gateway.py status                # 网关状态")
        sys.exit(0)

    cmd = sys.argv[1]

    if cmd == "kline":
        code = sys.argv[2]
        days = int(sys.argv[3]) if len(sys.argv) > 3 else 10
        bars = gw.get_kline(code, days=days)
        if bars:
            print(f"{code} 最近 {len(bars)} 根日K线（来源: {gw.last_source}）")
            print(f"{'日期':<12} {'开盘':>8} {'最高':>8} {'最低':>8} {'收盘':>8} "
                  f"{'成交量':>14} {'成交额(万)':>12}")
            print("-" * 80)
            for bar in bars:
                amt = bar.get("amount", 0)
                amt_note = bar.get("amount_note", "")
                amt_str = f"{amt/10000:.0f}" if amt else "--"
                print(f"{bar['day']:<12} {bar['open']:>8.2f} {bar['high']:>8.2f} "
                      f"{bar['low']:>8.2f} {bar['close']:>8.2f} "
                      f"{bar['volume']:>14,} {amt_str:>12}")
            note = bars[0].get("amount_note", "")
            if note == "estimated":
                print("(注：成交额为估算值)")
            elif note == "real":
                print("(注：成交额为真实值，来自 akshare)")
        else:
            print(f"获取 {code} K线失败")

    elif cmd == "quote":
        code = sys.argv[2]
        q = gw.get_realtime(code)
        if q:
            print(f"{q.get('name', code)}({q.get('code', code)}) 来源: {gw.last_source}")
            print(f"  价格: {q['price']}  涨跌幅: {q.get('change_pct')}%")
            print(f"  开盘: {q['open']}  最高: {q['high']}  最低: {q['low']}")
            print(f"  昨收: {q['pre_close']}  成交量: {q['volume']:,.0f}")
        else:
            print(f"获取 {code} 行情失败")

    elif cmd == "full":
        code = sys.argv[2]
        q = gw.get_full_quote(code)
        if q:
            print(f"{q.get('name', code)}({q.get('code', code)}) 来源: {gw.last_source}")
            print(f"  价格: {q['price']}  涨跌幅: {q.get('change_pct')}%")
            print(f"  开盘: {q['open']}  最高: {q['high']}  最低: {q['low']}")
            print(f"  昨收: {q['pre_close']}  开盘涨幅: {q.get('open_pct')}%")
            vr = q.get('volume_ratio')
            print(f"  量比: {vr if vr else 'N/A'}（策略口径：今日量/前5日均量）")
        else:
            print(f"获取 {code} 完整行情失败")

    elif cmd == "status":
        print(json.dumps(gw.status(), indent=2, ensure_ascii=False))

    else:
        print(f"未知命令: {cmd}")
