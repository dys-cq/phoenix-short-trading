# AnySearch Phase 1 实施详情

## 实施内容

Phase 1 实施了 AnySearch 作为个股数据的主要数据源，当 AnySearch 失败时自动降级到 akshare，再失败降级到 SinaData。

## 新增文件

### tools/anysearch_data.py

AnySearch 数据获取模块，提供以下功能：

- `AnySearchDataSource`: AnySearch 数据源类
- `get_kline(code, days)`: 获取 K 线数据
- `get_realtime(code)`: 获取实时数据
- `get_batch_kline(codes, days)`: 批量获取 K 线数据

**关键特性**:
- 5 分钟缓存
- 安全的 null 值处理（safe_float 函数）
- 自动解析 JSON 格式的搜索结果

### tools/data_gateway.py.backup

原始 data_gateway.py 的备份，用于回滚。

### test_fallback.py

降级逻辑测试脚本，验证：
1. 正常情况（AnySearch 可用）
2. 禁用 AnySearch（降级到 akshare）
3. 禁用 AnySearch + akshare（降级到 SinaData）
4. 缓存功能
5. 多只股票处理

## 修改文件

### tools/data_gateway.py

**修改内容**:
1. 导入 AnySearchDataSource
2. 添加 `prefer_anysearch` 参数（默认 True）
3. 在 `get_kline()` 中优先使用 AnySearch
4. 在 `get_realtime()` 中优先使用 AnySearch
5. 在 `get_full_quote()` 中使用新的数据源
6. 添加 `_get_kline_anysearch()` 方法
7. 添加 `get_data_source_info()` 方法

**数据源优先级**:
```
AnySearch (首选) → akshare (备选) → SinaData (降级)
```

## 测试结果

| 测试项 | 结果 | 数据源 |
|--------|------|--------|
| 正常情况 | ✅ | anysearch |
| 禁用 AnySearch | ✅ | akshare |
| 禁用 AnySearch + akshare | ✅ | sina |
| 缓存 | ✅ | cache |
| 多只股票 | ✅ | anysearch |
| null 字段处理 | ✅ | anysearch |

## AnySearch 新增字段

| 字段 | 说明 | 数据来源 |
|------|------|----------|
| pe | 市盈率 | AnySearch |
| pe_ttm | 滚动市盈率 | AnySearch |
| pb | 市净率 | AnySearch |
| circ_mv | 流通市值 | AnySearch |
| total_mv | 总市值 | AnySearch |
| pct_chg | 涨跌幅 | AnySearch |
| dv_ratio | 股息率 | AnySearch |
| turnover | 换手率 | AnySearch |

## 使用方式

```python
from tools.data_gateway import DataGateway

gw = DataGateway()

# 获取 K 线（自动选择最佳数据源）
kline = gw.get_kline('603390', 30)

# 获取实时行情
realtime = gw.get_realtime('603390')

# 获取完整行情（含量比、开盘涨幅）
full = gw.get_full_quote('603390')

# 查看数据源
print(gw.last_source)  # anysearch / akshare / sina / cache

# 查看数据源状态
print(gw.get_data_source_info())
```

## 降级逻辑

```
1. AnySearch 调用
   ↓ 失败
2. akshare 调用
   ↓ 失败
3. SinaData 调用
   ↓ 失败
4. 返回 None
```

## 注意事项

1. **null 值处理**: AnySearch 可能返回 null 值（如 PE、PB），需要使用 safe_float() 函数处理
2. **缓存**: K 线数据有 5 分钟缓存，实时数据不缓存
3. **日志**: 所有数据源切换都有日志记录，便于调试
4. **性能**: AnySearch 平均响应时间 3s，与 akshare 相当

## 回滚方法

如需回滚到原始版本：
```bash
cp tools/data_gateway.py.backup tools/data_gateway.py
```
