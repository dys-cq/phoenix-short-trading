# -*- coding: utf-8 -*-
"""
凤凰候选股自动筛选器
========================
基于凤凰归巢规则，从涨停股池或自定义池中扫描"二连板后回调"的候选标的。

核心逻辑（与 references/phoenix-rules.md 对齐）：
1. 识别二连板结构（连续两日满足涨停阈值）
2. 计算二连板后的回调落点
3. 按落点分类：高位金凤凰 / 腰部银凤凰 / 低位火凤凰 / 非标准
4. 检查失效条件：单日振幅>15%、累计两日跌幅>15%、长阴反包等
5. 输出候选清单（含分类、关键价位、风险提示）

用法：
    from tools.phoenix_scanner import PhoenixScanner

    ps = PhoenixScanner()

    # 从代码列表中筛选
    candidates = ps.scan_codes(["002181", "603390", "001333", ...])

    # 从昨日涨停池中筛选
    candidates = ps.scan_from_limit_up()

    # 单只股票形态判定
    result = ps.analyze_single("002181")
"""

import logging
from typing import Dict, List, Optional, Iterable
from dataclasses import dataclass, asdict, field
from datetime import datetime

try:
    from .sina_data import SinaData
    from .xgt_data import XgtData
    from .data_gateway import DataGateway
except ImportError:
    from sina_data import SinaData
    from xgt_data import XgtData
    from data_gateway import DataGateway

logger = logging.getLogger(__name__)


# ============================================
# 涨跌停阈值（与 data-contract.md §3 对齐）
# ============================================

def get_threshold(code: str, is_st: bool = False) -> float:
    """根据股票代码返回涨停阈值（百分比）"""
    if is_st:
        return 4.9
    if code.startswith(('30', '68')):
        return 19.8
    return 9.8


# ============================================
# 数据结构
# ============================================

@dataclass
class PhoenixCandidate:
    """凤凰候选股"""
    code: str
    name: str
    classification: str  # 高位金凤凰 / 腰部银凤凰 / 低位火凤凰 / 非标准 / 失效
    valid: bool          # 是否未触发失效条件
    is_two_board: bool   # 是否有完整二连板结构

    # 涨停日
    first_board_date: str = ""
    second_board_date: str = ""

    # 关键价位
    second_board_high: float = 0
    first_board_high: float = 0
    first_board_open: float = 0
    first_board_close: float = 0
    first_board_mid: float = 0  # 首板实体 1/2
    pullback_low: float = 0     # 二连板后最低价
    latest_close: float = 0     # 最新收盘价
    invalid_level: float = 0    # 失效位

    # 状态
    pullback_days: int = 0      # 已回调天数
    max_amplitude_pct: float = 0  # 回调期间最大单日振幅
    cum_drop_pct: float = 0     # 二连板后累计涨跌幅
    avg_volume_ratio: float = 0  # 回调期间平均量能（相对二板）

    # 风险标记
    risk_flags: List[str] = field(default_factory=list)
    notes: str = ""

    def to_dict(self) -> Dict:
        return asdict(self)


# ============================================
# 主类
# ============================================

class PhoenixScanner:
    """凤凰候选股扫描器"""

    def __init__(
        self,
        gateway: Optional[DataGateway] = None,
        sina: Optional[SinaData] = None,
        xgt: Optional[XgtData] = None,
    ):
        # 优先用 gateway（含 akshare 优先 + sina 降级）；
        # 兼容老代码传 sina（仅作为降级兜底）。
        if gateway is not None:
            self.gateway = gateway
        else:
            self.gateway = DataGateway()
        # 保留 sina 引用以维持旧接口的兼容性，但实际取数走 gateway
        self.sina = sina or self.gateway.sina
        self.xgt = xgt or XgtData()

    # ----------------------------------------
    # 单只股票分析
    # ----------------------------------------

    def analyze_single(
        self,
        code: str,
        name: Optional[str] = None,
        days: int = 20,
        is_st: bool = False,
    ) -> Optional[PhoenixCandidate]:
        """
        分析单只股票是否符合凤凰归巢

        Args:
            code: 股票代码
            name: 股票名称（可选，仅用于展示）
            days: 拉取的K线天数
            is_st: 是否ST股（影响涨停阈值）

        Returns:
            PhoenixCandidate 或 None（数据不足时）
        """
        bars = self.gateway.get_kline(code, days=days)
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

        # 找最近的二连板（idx 连续）
        two_board = None
        for j in range(1, len(limit_up_days)):
            if limit_up_days[j]['idx'] - limit_up_days[j - 1]['idx'] == 1:
                two_board = (limit_up_days[j - 1], limit_up_days[j])
                # 不要 break —— 取最近的一组二连板（继续覆盖）

        candidate = PhoenixCandidate(
            code=code,
            name=name or code,
            classification="非标准",
            valid=True,
            is_two_board=two_board is not None,
        )

        # 无论是否二连板，都填最新收盘
        candidate.latest_close = bars[-1]['close']

        if not two_board:
            # 单板或多板但不连续
            candidate.notes = f"近期涨停 {len(limit_up_days)} 次，但无标准二连板"
            return candidate

        first, second = two_board
        candidate.first_board_date = first['date']
        candidate.second_board_date = second['date']
        candidate.first_board_high = first['high']
        candidate.first_board_open = first['open']
        candidate.first_board_close = first['close']
        candidate.first_board_mid = (first['open'] + first['close']) / 2
        candidate.second_board_high = second['high']
        candidate.invalid_level = first['high']  # 默认失效位 = 首板高位

        # 二连板之后的数据
        after_bars = bars[second['idx'] + 1:]
        candidate.pullback_days = len(after_bars)
        candidate.latest_close = bars[-1]['close']

        if not after_bars:
            candidate.classification = "二连板后无回调数据"
            candidate.notes = "二连板刚完成，等待后续走势"
            return candidate

        # 回调最低价
        pullback_low = min(b['low'] for b in after_bars)
        candidate.pullback_low = pullback_low

        # ---- 失效检查 ----
        second_close = second['close']

        # 1) 单日振幅 > 15%
        max_amp = 0
        for b in after_bars:
            ref = max(second_close, b['close'])
            amp = (b['high'] - b['low']) / ref * 100
            if amp > max_amp:
                max_amp = amp
        candidate.max_amplitude_pct = max_amp
        if max_amp > 15:
            candidate.risk_flags.append(f"单日振幅 {max_amp:.1f}% > 15%")
            candidate.valid = False

        # 2) 累计跌幅 > 15%（最低点相对二板收盘）
        cum_drop = (pullback_low - second_close) / second_close * 100
        candidate.cum_drop_pct = cum_drop
        if cum_drop < -15:
            candidate.risk_flags.append(f"二板后累计跌幅 {cum_drop:.1f}% < -15%")
            candidate.valid = False

        # 3) 跌停或长阴反包（任一回调日跌幅<-9.8%且收盘<二板开盘价）
        for b in after_bars:
            prev_c = bars[bars.index(b) - 1]['close']
            if prev_c > 0:
                day_pct = (b['close'] - prev_c) / prev_c * 100
                if day_pct < -9.7:
                    candidate.risk_flags.append(f"{b['day']} 出现跌停/长阴 ({day_pct:.1f}%)")
                    candidate.valid = False
                    break

        # 4) 长阴完全包住二板（任一回调日的最低价 < 二板开盘 且 最高价 > 二板收盘）
        for b in after_bars:
            if b['low'] < second['open'] and b['high'] >= second['close'] * 0.99:
                # 进一步确认是阴线
                if b['close'] < b['open']:
                    candidate.risk_flags.append(f"{b['day']} 长阴反包二板")
                    candidate.valid = False
                    break

        # ---- 量比统计 ----
        if second['volume'] > 0:
            avg_vol = sum(b['volume'] for b in after_bars) / len(after_bars)
            candidate.avg_volume_ratio = round(avg_vol / second['volume'], 2)

        # ---- 凤凰分类（按回调最低价定位）----
        if not candidate.valid:
            candidate.classification = "失效"
            return candidate

        if pullback_low >= candidate.second_board_high * 0.97:
            candidate.classification = "高位金凤凰"
            candidate.notes = "回调未跌破二板高位，强洗盘"
        elif pullback_low >= candidate.first_board_high * 0.97:
            candidate.classification = "腰部银凤凰"
            candidate.notes = "回调至首板高位附近，中强洗盘"
        elif pullback_low >= candidate.first_board_mid * 0.97:
            candidate.classification = "低位火凤凰"
            candidate.notes = "回调至首板实体 1/2 附近，常规洗盘"
        else:
            # 跌破首板实体 1/2，但未触发硬性失效（跌幅<15%）
            candidate.classification = "非标准"
            candidate.notes = f"回调跌破首板实体 1/2（{candidate.first_board_mid:.2f}），落点 {pullback_low:.2f}"

        return candidate

    # ----------------------------------------
    # 批量扫描
    # ----------------------------------------

    def scan_codes(
        self,
        codes: Iterable[str],
        names: Optional[Dict[str, str]] = None,
        days: int = 20,
        sleep: float = 0.3,
        progress: bool = True,
    ) -> List[PhoenixCandidate]:
        """批量分析股票列表"""
        import time
        results = []
        codes = list(codes)
        for i, code in enumerate(codes):
            try:
                # 跳过北交所
                if code.startswith(('8', '4')):
                    continue
                name = (names or {}).get(code)
                # ST 判断（按名称含 ST 字样）
                is_st = bool(name and 'ST' in name.upper())
                cand = self.analyze_single(code, name, days=days, is_st=is_st)
                if cand:
                    results.append(cand)
            except Exception as e:
                logger.warning(f"分析 {code} 失败: {e}")

            if progress and (i + 1) % 10 == 0:
                print(f"  扫描进度: {i + 1}/{len(codes)}")

            if i < len(codes) - 1:
                time.sleep(sleep)

        return results

    # ----------------------------------------
    # 从涨停池中筛选
    # ----------------------------------------

    def scan_from_limit_up(
        self,
        days: int = 20,
        exclude_st: bool = True,
        exclude_high_board: int = 4,
    ) -> List[PhoenixCandidate]:
        """
        从今日涨停池中筛选凤凰候选

        Args:
            days: 每只股票拉取的K线天数
            exclude_st: 是否剔除 ST 股
            exclude_high_board: 剔除连板天数 ≥ 该值的股票（已是高度连板，不适合凤凰归巢）

        Returns:
            List[PhoenixCandidate]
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
            # 北交所剔除
            if s['code'].startswith(('8', '4')):
                continue
            filtered.append(s)

        print(f"📋 过滤后剩余 {len(filtered)} 只待分析")

        # 分析
        names = {s['code']: s['name'] for s in filtered}
        codes = [s['code'] for s in filtered]
        return self.scan_codes(codes, names=names, days=days)

    # ----------------------------------------
    # 报告生成
    # ----------------------------------------

    @staticmethod
    def filter_valid(candidates: List[PhoenixCandidate]) -> Dict[str, List[PhoenixCandidate]]:
        """按分类整理候选"""
        result = {
            "高位金凤凰": [],
            "腰部银凤凰": [],
            "低位火凤凰": [],
            "非标准": [],
            "失效": [],
            "无二连板": [],
        }
        for c in candidates:
            if not c.is_two_board:
                result["无二连板"].append(c)
            elif not c.valid:
                result["失效"].append(c)
            elif c.classification in result:
                result[c.classification].append(c)
        return result


# ============================================
# 命令行入口
# ============================================

if __name__ == "__main__":
    import sys

    ps = PhoenixScanner()

    if len(sys.argv) < 2:
        print("用法:")
        print("  python phoenix_scanner.py single <code>           # 单只分析")
        print("  python phoenix_scanner.py batch <code1,code2,...> # 批量分析")
        print("  python phoenix_scanner.py limitup                 # 从涨停池筛选")
        sys.exit(0)

    cmd = sys.argv[1]

    def print_candidate(c: PhoenixCandidate):
        status = "✅" if c.valid else "❌"
        print(f"\n{status} {c.name}({c.code}) - {c.classification}")
        if c.is_two_board:
            print(f"  二连板: {c.first_board_date} → {c.second_board_date}")
            print(f"  二板高位: {c.second_board_high:.2f}  首板高位: {c.first_board_high:.2f}")
            print(f"  首板实体1/2: {c.first_board_mid:.2f}  失效位: {c.invalid_level:.2f}")
            print(f"  回调最低: {c.pullback_low:.2f}  最新收盘: {c.latest_close:.2f}")
            print(f"  回调天数: {c.pullback_days}  累计涨跌: {c.cum_drop_pct:+.1f}%")
            print(f"  最大单日振幅: {c.max_amplitude_pct:.1f}%  平均量能: {c.avg_volume_ratio}")
        if c.risk_flags:
            print(f"  ⚠️  风险: {'; '.join(c.risk_flags)}")
        if c.notes:
            print(f"  备注: {c.notes}")

    if cmd == "single":
        if len(sys.argv) < 3:
            print("请提供股票代码")
            sys.exit(1)
        code = sys.argv[2]
        c = ps.analyze_single(code)
        if c:
            print_candidate(c)
        else:
            print(f"分析 {code} 失败（数据不足）")

    elif cmd == "batch":
        codes = sys.argv[2].split(",")
        print(f"分析 {len(codes)} 只股票...")
        results = ps.scan_codes(codes)
        groups = ps.filter_valid(results)
        for cat in ["高位金凤凰", "腰部银凤凰", "低位火凤凰", "非标准", "失效", "无二连板"]:
            items = groups[cat]
            if items:
                print(f"\n=== {cat} ({len(items)}) ===")
                for c in items:
                    print_candidate(c)

    elif cmd == "limitup":
        results = ps.scan_from_limit_up()
        groups = ps.filter_valid(results)
        print("\n" + "=" * 60)
        print(f"📊 凤凰候选股扫描结果（来自今日涨停池）")
        print("=" * 60)
        for cat in ["高位金凤凰", "腰部银凤凰", "低位火凤凰", "非标准"]:
            items = groups[cat]
            if items:
                print(f"\n=== {cat} ({len(items)}只) ===")
                for c in items:
                    print_candidate(c)
        if groups["失效"]:
            print(f"\n=== ❌ 失效 ({len(groups['失效'])}只) ===")
            for c in groups["失效"]:
                print(f"  {c.name}({c.code}): {'; '.join(c.risk_flags)}")

    else:
        print(f"未知命令: {cmd}")
