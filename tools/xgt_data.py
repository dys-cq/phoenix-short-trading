# -*- coding: utf-8 -*-
"""
选股通情绪数据获取工具
=======================
基于选股通(xuangutong.com.cn)的公开API，获取市场情绪相关数据。

数据源优先级（从高到低）：
1. **AnySearch**（首选）：基于搜索引擎的情绪数据
   - 优势：响应快（3-5s）、稳定可靠
   - 劣势：需要解析搜索结果
2. **选股通**（备选）：基于选股通公开 API
   - 优势：结构化数据、完整
   - 劣势：API 不稳定，经常超时

主要用途（凤凰归巢技能）：
- 涨停池：涨停股列表、连板天数、封板时间、炸板次数
- 跌停池：跌停股列表
- 市场概览：涨跌家数、涨停/跌停数量、市场温度
- 强弱股池：强势股/弱势股排行

用法：
    from tools.xgt_data import XgtData

    xgt = XgtData()

    # 获取市场情绪概览
    overview = xgt.get_market_overview()

    # 获取涨停股列表
    limit_up = xgt.get_limit_up()

    # 获取跌停股列表
    limit_down = xgt.get_limit_down()

    # 获取情绪评分（凤凰归巢口径）
    emotion = xgt.get_emotion_score()
"""

import time
import logging
import requests
from typing import Optional, List, Dict, Any
from datetime import datetime

logger = logging.getLogger(__name__)

# 可选依赖：AnySearch（如果用户没装就跳过这一层）
try:
    from .anysearch_emotion import AnySearchEmotion
    HAS_ANYSEARCH = True
except ImportError:
    try:
        from anysearch_emotion import AnySearchEmotion
        HAS_ANYSEARCH = True
    except ImportError:
        HAS_ANYSEARCH = False


class XgtData:
    """选股通情绪数据获取类"""

    def __init__(self, timeout: int = 15, retry: int = 3, use_anysearch: bool = True):
        self.timeout = timeout
        self.retry = retry
        self.use_anysearch = use_anysearch and HAS_ANYSEARCH
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                          'Chrome/124 Safari/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Referer': 'https://xuangutong.com.cn/dingpan',
            'Origin': 'https://xuangutong.com.cn',
        })
        self.flash_api = "https://flash-api.xuangubao.com.cn"
        self.ddc_api = "https://api-ddc-wscn.xuangubao.com.cn"
        
        # AnySearch 数据源
        self.anysearch_emotion = AnySearchEmotion() if self.use_anysearch else None
        
        if self.use_anysearch:
            logger.info("AnySearch 情绪数据已启用")

    def _request(self, url: str, params: Dict = None) -> Optional[Any]:
        """发送请求并解析响应"""
        for attempt in range(self.retry):
            try:
                resp = self.session.get(url, params=params, timeout=self.timeout)
                resp.raise_for_status()
                data = resp.json()

                code = data.get('code')
                if code in (0, 200, 20000) or data.get('success') is True:
                    return data.get('data', data)

                # 部分旧接口没有 code 字段
                if code is None and 'message' not in data:
                    return data

                logger.warning(f"API错误: {data.get('message', 'unknown')}")
                return None

            except Exception as e:
                if attempt < self.retry - 1:
                    time.sleep(1.0 * (attempt + 1))
                else:
                    logger.error(f"[XgtData] 请求失败: {e}")
        return None

    # ========================================
    # 市场概览
    # ========================================

    def get_market_overview(self) -> Optional[Dict]:
        """
        获取市场情绪概览

        Returns:
            Dict: {
                date: 日期,
                up_count: 上涨家数,
                down_count: 下跌家数,
                flat_count: 平盘家数,
                limit_up_count: 涨停家数,
                limit_down_count: 跌停家数,
                market_temperature: 市场温度(0-100),
                total_count: 总家数,
            }
        """
        # 获取涨跌分布
        distribution = self._request(
            f'{self.flash_api}/api/market_indicator/pcp_distribution'
        )

        # 获取涨跌停数量和市场温度
        line = self._request(
            f'{self.flash_api}/api/market_indicator/line',
            {'fields': 'rise_count,fall_count,limit_up_count,limit_down_count,market_temperature'}
        )

        if not distribution and not line:
            return None

        try:
            latest_line = line[-1] if isinstance(line, list) and line else {}

            # 从 distribution 或 line 中提取数据
            up_count = int(latest_line.get('rise_count') or 0)
            down_count = int(latest_line.get('fall_count') or 0)
            limit_up = int(latest_line.get('limit_up_count') or 0)
            limit_down = int(latest_line.get('limit_down_count') or 0)
            temperature = float(latest_line.get('market_temperature') or 0)

            # 如果 line 没数据，从 distribution 推算
            if up_count == 0 and distribution:
                up_count = sum(v for k, v in distribution.items()
                              if str(k).lstrip('-').isdigit() and int(k) > 0)
                down_count = sum(v for k, v in distribution.items()
                                if str(k).lstrip('-').isdigit() and int(k) < 0)

            total_count = int((distribution or {}).get('total_count', 0)) or (up_count + down_count)
            flat_count = max(total_count - up_count - down_count, 0)

            # 从涨停池补充涨停数
            if limit_up == 0:
                pool = self.get_limit_up()
                if pool:
                    limit_up = len(pool)

            return {
                'date': datetime.now().strftime('%Y-%m-%d'),
                'up_count': up_count,
                'down_count': down_count,
                'flat_count': flat_count,
                'limit_up_count': limit_up,
                'limit_down_count': limit_down,
                'market_temperature': temperature,
                'total_count': total_count,
            }
        except Exception as e:
            logger.error(f"解析市场概览失败: {e}")
            return None

    # ========================================
    # 涨停池
    # ========================================

    def get_limit_up(self) -> Optional[List[Dict]]:
        """
        获取涨停股列表

        Returns:
            List[Dict]: 每只涨停股包含:
                - code: 股票代码
                - name: 股票名称
                - price: 涨停价
                - change_pct: 涨跌幅%
                - limit_up_days: 连板天数
                - first_limit_up: 首次封板时间戳
                - last_limit_up: 最后封板时间戳
                - break_times: 炸板次数
                - turnover_rate: 换手率%
                - volume_ratio: 量比
                - reason: 涨停原因
                - total_mv: 总市值
                - circ_mv: 流通市值
        """
        data = self._request(
            f'{self.flash_api}/api/pool/detail',
            {'pool_name': 'limit_up'}
        )

        if not data:
            return None

        try:
            items = []
            for item in data:
                symbol = item.get('symbol', '')
                code = symbol.split('.')[0] if '.' in symbol else symbol
                reason = item.get('surge_reason') or {}

                # 封板时间转换
                first_ts = item.get('first_limit_up')
                last_ts = item.get('last_limit_up')
                first_time = datetime.fromtimestamp(first_ts).strftime('%H:%M:%S') if first_ts else ''
                last_time = datetime.fromtimestamp(last_ts).strftime('%H:%M:%S') if last_ts else ''

                items.append({
                    'code': code,
                    'name': item.get('stock_chi_name', ''),
                    'price': float(item.get('price') or 0),
                    'change_pct': float(item.get('change_percent') or 0) * 100,
                    'limit_up_days': int(item.get('limit_up_days') or 1),
                    'first_limit_time': first_time,
                    'last_limit_time': last_time,
                    'break_times': int(item.get('break_limit_up_times') or 0),
                    'turnover_rate': float(item.get('turnover_ratio') or 0) * 100,
                    'volume_ratio': float(item.get('volume_bias_ratio') or 1),
                    'reason': reason.get('stock_reason', '') if isinstance(reason, dict) else '',
                    'sectors': ','.join([p.get('plate_name', '') for p in reason.get('related_plates', [])])
                              if isinstance(reason, dict) else '',
                    'total_mv': float(item.get('total_capital') or 0),
                    'circ_mv': float(item.get('non_restricted_capital') or 0),
                })

            return items
        except Exception as e:
            logger.error(f"解析涨停池失败: {e}")
            return None

    # ========================================
    # 跌停池
    # ========================================

    def get_limit_down(self) -> Optional[List[Dict]]:
        """
        获取跌停股列表

        Returns:
            List[Dict]: 每只跌停股包含:
                - code, name, price, change_pct
                - limit_down_days: 连续跌停天数
                - break_times: 开板次数
                - reason: 跌停原因
        """
        data = self._request(
            f'{self.flash_api}/api/pool/detail',
            {'pool_name': 'limit_down'}
        )

        if not data:
            return None

        try:
            items = []
            for item in data:
                symbol = item.get('symbol', '')
                code = symbol.split('.')[0] if '.' in symbol else symbol
                reason = item.get('surge_reason') or {}

                items.append({
                    'code': code,
                    'name': item.get('stock_chi_name', ''),
                    'price': float(item.get('price') or 0),
                    'change_pct': float(item.get('change_percent') or 0) * 100,
                    'limit_down_days': int(item.get('limit_down_days') or 1),
                    'break_times': int(item.get('break_limit_down_times') or 0),
                    'turnover_rate': float(item.get('turnover_ratio') or 0) * 100,
                    'reason': reason.get('stock_reason', '') if isinstance(reason, dict) else '',
                })

            return items
        except Exception as e:
            logger.error(f"解析跌停池失败: {e}")
            return None

    # ========================================
    # 连板统计
    # ========================================

    def get_continuous_limit_up(self) -> Optional[Dict]:
        """
        从涨停池中统计连板数据

        Returns:
            Dict: {
                max_height: 最高连板数,
                board_counts: {连板数: 股票数量},
                top_boards: [最高连板的股票列表],
                total_limit_up: 涨停总数,
            }
        """
        pool = self.get_limit_up()
        if not pool:
            return None

        # 统计连板分布
        board_counts = {}
        for item in pool:
            days = item['limit_up_days']
            board_counts[days] = board_counts.get(days, 0) + 1

        max_height = max(board_counts.keys()) if board_counts else 0
        top_boards = [item for item in pool if item['limit_up_days'] == max_height]

        return {
            'max_height': max_height,
            'board_counts': dict(sorted(board_counts.items(), reverse=True)),
            'top_boards': top_boards,
            'total_limit_up': len(pool),
        }

    # ========================================
    # 炸板统计
    # ========================================

    def get_broken_boards(self) -> Optional[List[Dict]]:
        """
        获取炸板股（曾触及涨停但未封住的股票）

        Returns:
            List[Dict]: 炸板股列表
        """
        data = self._request(
            f'{self.flash_api}/api/pool/detail',
            {'pool_name': 'broken_plate'}
        )

        if not data:
            return None

        try:
            items = []
            for item in data:
                symbol = item.get('symbol', '')
                code = symbol.split('.')[0] if '.' in symbol else symbol

                items.append({
                    'code': code,
                    'name': item.get('stock_chi_name', ''),
                    'price': float(item.get('price') or 0),
                    'change_pct': float(item.get('change_percent') or 0) * 100,
                    'break_times': int(item.get('break_limit_up_times') or 0),
                    'turnover_rate': float(item.get('turnover_ratio') or 0) * 100,
                })

            return items
        except Exception as e:
            logger.error(f"解析炸板池失败: {e}")
            return None

    # ========================================
    # 情绪评分（凤凰归巢口径）
    # ========================================

    def get_emotion_score(self) -> Optional[Dict]:
        """
        计算情绪评分（按凤凰归巢 phoenix-rules.md 口径）

        评分规则：
        - 涨停数量 > 50: +30
        - 涨停数量 30~50: +20
        - 涨停数量 < 15: -20
        - 跌停数量 > 20: -30
        - 跌停数量 10~20: -10
        - 连板高度 >= 5: +30
        - 连板高度 3~4: +15
        - 连板高度 < 3: -20

        情绪状态判断：
        - 退潮期：涨停减少 + 跌停增加 + 连板高度下降 + 高位炸板
        - 冰点反转：连续2天涨停<15后回升到30以上

        Returns:
            Dict: {
                emotion_score: 情绪评分,
                emotion_state: 情绪状态,
                score_detail: 评分明细,
                market_data: 原始市场数据,
                risk_level: 风险等级,
                allowed_patterns: 允许的凤凰模型,
                position_limit: 建议仓位上限,
            }
        """
        # 1. 优先使用 AnySearch
        if self.use_anysearch and self.anysearch_emotion:
            try:
                anysearch_result = self.anysearch_emotion.get_emotion_score()
                if anysearch_result and anysearch_result.get('emotion_score') is not None:
                    logger.info("AnySearch: 获取情绪数据成功")
                    return anysearch_result
                else:
                    logger.debug("AnySearch: 情绪数据为空，降级到选股通")
            except Exception as e:
                logger.warning(f"AnySearch 情绪数据失败: {e}，降级到选股通")
        
        # 2. 降级到选股通
        overview = self.get_market_overview()
        board_info = self.get_continuous_limit_up()
        broken = self.get_broken_boards()

        if not overview and not board_info:
            return None

        limit_up_count = (overview or {}).get('limit_up_count', 0)
        limit_down_count = (overview or {}).get('limit_down_count', 0)
        max_height = (board_info or {}).get('max_height', 0)
        total_limit_up = (board_info or {}).get('total_limit_up', 0)
        broken_count = len(broken) if broken else 0

        # 如果 overview 的涨停数为0但涨停池有数据，用涨停池数据
        if limit_up_count == 0 and total_limit_up > 0:
            limit_up_count = total_limit_up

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
        # 注意：完整的退潮/冰点判断需要昨日数据对比，这里基于当日快照做初步判断
        emotion_state = "正常期"
        risk_level = "中"
        allowed_patterns = ["腰部银凤凰", "低位火凤凰"]
        position_limit = "50%"

        # 高位炸板 + 跌停多 → 退潮期
        high_board_broken = any(
            item.get('change_pct', 0) > 5 for item in (broken or [])
        )
        if limit_down_count > 20 and high_board_broken:
            emotion_state = "退潮期"
            risk_level = "高"
            allowed_patterns = ["低位火凤凰"]
            position_limit = "30%"
        elif limit_up_count < 15:
            emotion_state = "冰点"
            risk_level = "中高"
            allowed_patterns = ["低位火凤凰"]
            position_limit = "30%"
        elif limit_up_count >= 30 and limit_down_count < 10 and max_height >= 3:
            if score >= 50:
                emotion_state = "强势周期"
                risk_level = "低"
                allowed_patterns = ["高位金凤凰", "腰部银凤凰", "低位火凤凰"]
                position_limit = "80%"
            else:
                emotion_state = "正常期"
                risk_level = "中"
                allowed_patterns = ["腰部银凤凰", "低位火凤凰"]
                position_limit = "50%"

        return {
            'emotion_score': score,
            'emotion_state': emotion_state,
            'score_detail': detail,
            'market_data': {
                'limit_up_count': limit_up_count,
                'limit_down_count': limit_down_count,
                'max_board_height': max_height,
                'broken_board_count': broken_count,
                'up_count': (overview or {}).get('up_count', 0),
                'down_count': (overview or {}).get('down_count', 0),
                'market_temperature': (overview or {}).get('market_temperature', 0),
            },
            'board_distribution': (board_info or {}).get('board_counts', {}),
            'risk_level': risk_level,
            'allowed_patterns': allowed_patterns,
            'position_limit': position_limit,
        }


# ============================================
# 命令行入口
# ============================================

if __name__ == "__main__":
    import sys

    xgt = XgtData()

    if len(sys.argv) < 2:
        print("用法:")
        print("  python xgt_data.py overview     # 市场概览")
        print("  python xgt_data.py limitup      # 涨停池")
        print("  python xgt_data.py limitdown    # 跌停池")
        print("  python xgt_data.py boards       # 连板统计")
        print("  python xgt_data.py broken       # 炸板池")
        print("  python xgt_data.py emotion      # 情绪评分（凤凰归巢口径）")
        sys.exit(0)

    cmd = sys.argv[1]

    if cmd == "overview":
        data = xgt.get_market_overview()
        if data:
            print("市场概览:")
            print(f"  日期: {data['date']}")
            print(f"  涨/跌/平: {data['up_count']}/{data['down_count']}/{data['flat_count']}")
            print(f"  涨停/跌停: {data['limit_up_count']}/{data['limit_down_count']}")
            print(f"  市场温度: {data['market_temperature']}")
        else:
            print("获取市场概览失败")

    elif cmd == "limitup":
        pool = xgt.get_limit_up()
        if pool:
            print(f"涨停股: {len(pool)}只")
            print(f"{'代码':<8} {'名称':<8} {'连板':>4} {'封板时间':>10} {'炸板':>4} {'换手%':>6} {'原因'}")
            print("-" * 70)
            # 按连板天数排序
            pool.sort(key=lambda x: x['limit_up_days'], reverse=True)
            for item in pool[:30]:  # 只显示前30
                print(f"{item['code']:<8} {item['name']:<8} {item['limit_up_days']:>4} "
                      f"{item['first_limit_time']:>10} {item['break_times']:>4} "
                      f"{item['turnover_rate']:>6.1f} {item['reason'][:20]}")
        else:
            print("获取涨停池失败")

    elif cmd == "limitdown":
        pool = xgt.get_limit_down()
        if pool:
            print(f"跌停股: {len(pool)}只")
            print(f"{'代码':<8} {'名称':<8} {'连跌停':>6} {'换手%':>6} {'原因'}")
            print("-" * 60)
            for item in pool[:20]:
                print(f"{item['code']:<8} {item['name']:<8} {item['limit_down_days']:>6} "
                      f"{item['turnover_rate']:>6.1f} {item['reason'][:20]}")
        else:
            print("获取跌停池失败")

    elif cmd == "boards":
        data = xgt.get_continuous_limit_up()
        if data:
            print(f"连板统计:")
            print(f"  最高连板: {data['max_height']}板")
            print(f"  涨停总数: {data['total_limit_up']}只")
            print(f"  连板分布:")
            for days, count in data['board_counts'].items():
                print(f"    {days}连板: {count}只")
            if data['top_boards']:
                print(f"  最高板:")
                for s in data['top_boards']:
                    print(f"    {s['name']}({s['code']}) {s['limit_up_days']}板 "
                          f"封板{s['first_limit_time']}")
        else:
            print("获取连板统计失败")

    elif cmd == "broken":
        pool = xgt.get_broken_boards()
        if pool:
            print(f"炸板股: {len(pool)}只")
            print(f"{'代码':<8} {'名称':<8} {'涨幅%':>6} {'炸板次数':>8} {'换手%':>6}")
            print("-" * 50)
            for item in pool:
                print(f"{item['code']:<8} {item['name']:<8} {item['change_pct']:>6.1f} "
                      f"{item['break_times']:>8} {item['turnover_rate']:>6.1f}")
        else:
            print("获取炸板池失败（可能非交易时段无数据）")

    elif cmd == "emotion":
        data = xgt.get_emotion_score()
        if data:
            print("=" * 50)
            print("凤凰归巢情绪评分")
            print("=" * 50)
            print(f"  emotion_state: {data['emotion_state']}")
            print(f"  emotion_score: {data['emotion_score']}")
            print(f"  风险等级: {data['risk_level']}")
            print(f"  允许模型: {', '.join(data['allowed_patterns'])}")
            print(f"  仓位上限: {data['position_limit']}")
            print()
            print("  评分明细:")
            for d in data['score_detail']:
                print(f"    {d}")
            print()
            print("  市场数据:")
            md = data['market_data']
            print(f"    涨停: {md['limit_up_count']}  跌停: {md['limit_down_count']}")
            print(f"    涨家: {md['up_count']}  跌家: {md['down_count']}")
            print(f"    最高连板: {md['max_board_height']}")
            print(f"    炸板: {md['broken_board_count']}")
            print(f"    市场温度: {md['market_temperature']}")
            if data['board_distribution']:
                print(f"    连板分布: {data['board_distribution']}")
        else:
            print("获取情绪评分失败")

    else:
        print(f"未知命令: {cmd}")
