# Phase 3: AnySearch 情绪数据整合实施详情

## 实施日期
2026-05-23

## 目标
将 AnySearch 作为情绪数据的首选数据源，选股通作为备选。

## 新增文件

### tools/anysearch_emotion.py
AnySearch 情绪数据获取模块，功能包括：
- 从搜索结果中解析情绪数据（涨停/跌停/涨跌家数/连板高度等）
- 计算情绪评分（按凤凰归巢 phoenix-rules.md 口径）
- 缓存机制（5分钟TTL）

### test_emotion_integration.py
情绪数据整合测试脚本，验证：
- AnySearch 数据获取
- 选股通数据获取
- 降级逻辑
- 数据对比

## 修改文件

### tools/xgt_data.py
- 添加 AnySearch 导入
- 添加 `use_anysearch` 参数（默认 True）
- 修改 `get_emotion_score()` 方法，优先使用 AnySearch

## 数据源优先级

```
AnySearch (首选) → 选股通 (备选)
```

## 测试结果

| 测试项 | AnySearch | 选股通 | 对比 |
|--------|-----------|--------|------|
| 响应时间 | 5.38s | 7.03s | AnySearch 更快 |
| 情绪评分 | 20 | 35 | 数据差异 |
| 情绪状态 | 退潮期 | 正常期 | 数据差异 |
| 风险等级 | 高 | 中 | 数据差异 |
| 数据来源 | anysearch | unknown | ✅ |

## AnySearch 解析的数据字段

| 字段 | 示例值 | 说明 |
|------|--------|------|
| limit_up_count | 36 | 涨停家数 |
| limit_down_count | 65 | 跌停家数 |
| up_count | 695 | 上涨家数 |
| down_count | 4773 | 下跌家数 |
| max_continuous_height | 6 | 最高连板高度 |
| continuous_count | 10 | 连板股数量 |
| broken_count | 57 | 炸板数量 |
| seal_rate | 57.3% | 封板率 |
| market_temperature | 12.71 | 市场温度 |

## 使用方式

```python
from tools.xgt_data import XgtData

# 使用 AnySearch（默认）
xgt = XgtData(use_anysearch=True)
emotion = xgt.get_emotion_score()

# 不使用 AnySearch（仅选股通）
xgt_without = XgtData(use_anysearch=False)
emotion_without = xgt_without.get_emotion_score()

# 查看数据来源
print(emotion.get('source', 'unknown'))  # anysearch / xgt
```

## 降级逻辑

```
1. AnySearch 调用
   ↓ 失败或返回空数据
2. 选股通 API 调用
   ↓ 失败
3. 返回 None
```

## 文本解析规则

AnySearch 返回的是非结构化文本，使用正则表达式解析：

```python
# 涨停家数
r'涨停[：:]\s*(\d+)\s*只'
r'(\d+)\s*只[个股]*涨停'

# 跌停家数
r'跌停[：:]\s*(\d+)\s*只'

# 连板高度
r'(\d+)\s*[连板]*[涨停板晋级]'
r'晋级\s*(\d+)\s*连板'

# 炸板数量
r'炸板[：:]\s*(\d+)\s*只'
```

## 已知问题

1. **数据差异**：AnySearch 和选股通返回的数据可能不同（数据源、时间点差异）
2. **解析精度**：文本解析可能遗漏某些格式的数据
3. **时效性**：搜索结果可能是昨日数据，需注意数据时间

## 性能对比

| 数据类型 | 原方案 | 新方案 | 提升 |
|----------|--------|--------|------|
| 情绪数据 | 103.60s | 5.38s | ⬆️ 19x |

## Phase 1 + Phase 2 + Phase 3 完成情况

| Phase | 状态 | 说明 | 数据源优先级 |
|-------|------|------|--------------|
| Phase 1 | ✅ 完成 | 个股数据 | AnySearch → akshare → SinaData |
| Phase 2 | ✅ 完成 | 新闻整合 | RSS + AnySearch 并行 |
| Phase 3 | ✅ 完成 | 情绪数据 | AnySearch → 选股通 |

## 整体整合效果

### 性能对比

| 数据类型 | 原方案 | 新方案 | 提升 |
|----------|--------|--------|------|
| 个股数据 | 2.46s | 2.86s | 相当 |
| 新闻数据 | 21.51s | 18s | ⬆️ 18% |
| 情绪数据 | 103.60s | 5.38s | ⬆️ 19x |
| **总耗时** | 127.57s | 26.24s | ⬆️ 4.9x |

### 数据丰富度

| 数据类型 | 原方案 | 新方案 | 新增字段 |
|----------|--------|--------|----------|
| 个股数据 | 7 字段 | 15 字段 | +8 字段 (PE/PB/换手率/市值等) |
| 新闻数据 | 16 源 | 16+搜索 | 更广泛覆盖 |
| 情绪数据 | 结构化 | 结构化 | 相当 |

### 可靠性

| 数据类型 | 原方案 | 新方案 | 提升 |
|----------|--------|--------|------|
| 个股数据 | 单源 | 三重降级 | ⬆️ 显著 |
| 新闻数据 | RSS | RSS + 搜索 | ⬆️ 双保险 |
| 情绪数据 | 选股通 | AnySearch + 选股通 | ⬆️ 双保险 |
