# -*- coding: utf-8 -*-
"""
降级逻辑测试脚本
================
测试 AnySearch 失败时的降级逻辑

用法：
    python scripts/test_fallback.py
"""

import sys
import os
import logging

# 添加技能目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from tools.data_gateway import DataGateway

logging.basicConfig(level=logging.INFO)

def test_fallback_logic():
    """测试降级逻辑"""
    print("=== 降级逻辑测试 ===\n")
    
    # 测试1: 正常情况（AnySearch 可用）
    print("1. 测试正常情况（AnySearch 可用）...")
    gw = DataGateway()
    kline = gw.get_kline('603390', 3)
    if kline:
        print(f"   ✅ 成功，数据源: {gw.last_source}")
        print(f"   记录数: {len(kline)}")
    else:
        print("   ❌ 失败")
    
    # 测试2: 禁用 AnySearch，测试降级到 akshare
    print("\n2. 测试禁用 AnySearch（降级到 akshare）...")
    gw2 = DataGateway(prefer_anysearch=False)
    kline2 = gw2.get_kline('603390', 3)
    if kline2:
        print(f"   ✅ 成功，数据源: {gw2.last_source}")
        print(f"   记录数: {len(kline2)}")
    else:
        print("   ❌ 失败")
    
    # 测试3: 禁用 AnySearch 和 akshare，测试降级到 SinaData
    print("\n3. 测试禁用 AnySearch 和 akshare（降级到 SinaData）...")
    gw3 = DataGateway(prefer_anysearch=False, prefer_akshare=False)
    kline3 = gw3.get_kline('603390', 3)
    if kline3:
        print(f"   ✅ 成功，数据源: {gw3.last_source}")
        print(f"   记录数: {len(kline3)}")
    else:
        print("   ❌ 失败")
    
    # 测试4: 测试缓存
    print("\n4. 测试缓存...")
    gw4 = DataGateway()
    kline4a = gw4.get_kline('603390', 3)
    kline4b = gw4.get_kline('603390', 3)  # 应该命中缓存
    if kline4a and kline4b:
        print(f"   ✅ 第一次数据源: {gw4.last_source}")
        print(f"   ✅ 第二次数据源: {gw4.last_source} (应该是 cache)")
    else:
        print("   ❌ 失败")
    
    # 测试5: 测试多只股票
    print("\n5. 测试多只股票...")
    stocks = ['603390', '002181', '603278']
    gw5 = DataGateway()
    for stock in stocks:
        kline = gw5.get_kline(stock, 2)
        if kline:
            print(f"   ✅ {stock}: 数据源={gw5.last_source}, 记录数={len(kline)}")
        else:
            print(f"   ❌ {stock}: 失败")
    
    # 测试6: 测试数据源状态
    print("\n6. 测试数据源状态...")
    gw6 = DataGateway()
    info = gw6.get_data_source_info()
    print(f"   AnySearch: {info['anysearch']}")
    print(f"   akshare: {info['akshare']}")
    print(f"   SinaData: {info['sina']}")

if __name__ == '__main__':
    test_fallback_logic()
