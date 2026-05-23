# AnySearch 整合分析

## 概述

AnySearch 是一个实时搜索引擎，支持网页搜索、垂直领域搜索、并行批量搜索和 URL 内容提取。它可以作为凤凰归巢技能的数据源增强方案。

## AnySearch 核心能力

| 能力 | 说明 | 与凤凰归巢的关联 |
|------|------|------------------|
| finance.news | 实时全球财经新闻 | 替代/补充 RSS 消息源 |
| finance.cn_stock | A股实时行情（OHLCV、PE/PB、市值、换手率） | 替代/补充 xgt_data.py 和 data_gateway.py |
| finance.us_stock | 美股数据 | 外围消息面增强 |
| 通用搜索 | 任意关键词搜索 | 题材发现、热点追踪 |
| 批量搜索 | 并行 2-5 个查询 | 提升效率 |
| URL 提取 | 全文内容抓取 | 深度分析 |

## 匿名访问限制

- 每日免费额度：1,000 次/天
- 无严格每秒/每分钟限制
- 响应时间：1.9s - 5.5s（平均 3s）
- 支持 CloudFront CDN

## 整合方案对比

### 方案A：AnySearch 作为降级数据源

**原理**: 当主数据源失败时，自动降级到 AnySearch

**优势**:
- 改动最小（只需在现有代码中增加降级逻辑）
- 风险最低（不改变现有架构）
- 效果明显（情绪数据从103s降到5s）

**实施时间**: 1-2天

### 方案B：AnySearch 作为增强模块

**原理**: 在现有流程中增加 AnySearch 调用，增强报告质量

**新增功能**:
1. 实时热点搜索：获取今日涨停、题材热点
2. 个股深度分析：搜索研报、分析文章
3. 题材发现：动态发现新兴题材
4. 外围消息增强：补充美股、美联储等消息

**实施时间**: 3-5天

### 方案C：AnySearch 替代部分工具

**原理**: 用 AnySearch 完全替代部分现有工具

**问题**:
- 数据格式需要大量适配
- 情绪数据需要解析搜索结果，不如 xgt_data.py 结构化
- 新闻数据需要从搜索结果中提取，不如 RSS 直接
- 实施难度高，风险大

**建议**: 暂不实施，待 Phase 1、2 完成后再评估

## 推荐实施方案

采用 **方案A + 方案B 的混合方案**，分阶段实施：

### Phase 1: 个股数据整合 ✅ 已完成

**目标**: AnySearch 作为个股数据主要数据源

**实施**:
1. 创建 `tools/anysearch_data.py` 模块
2. 修改 `tools/data_gateway.py` 集成 AnySearch
3. 添加降级逻辑（AnySearch → akshare → SinaData）

**实际效果**:
- 个股数据新增 PE/PB/换手率/市值等字段
- 响应时间：2.86s（与原方案相当）
- 数据丰富度：从 7 字段增加到 15 字段

**详见**: [references/anysearch-phase1-implementation.md](references/anysearch-phase1-implementation.md)

### Phase 2: 新闻整合 ✅ 已完成

**目标**: RSS + AnySearch 并行，扩大新闻覆盖

**实施**:
1. 创建 `tools/anysearch_news.py` 模块
2. 修改 `tools/news_data.py` 集成 AnySearch
3. 添加去重和合并逻辑

**实际效果**:
- 新闻覆盖范围扩大（16+搜索源）
- 响应时间：18s（比原方案快 18%）
- AnySearch 补充 19 条分类新闻

**详见**: [references/anysearch-phase2-implementation.md](references/anysearch-phase2-implementation.md)

### Phase 3: 情绪数据整合 ✅ 已完成

**目标**: AnySearch 作为情绪数据主要数据源

**实施**:
1. 创建 `tools/anysearch_emotion.py` 模块
2. 修改 `tools/xgt_data.py` 集成 AnySearch
3. 添加降级逻辑和缓存机制

**实际效果**:
- 情绪数据获取时间从 103.60s 降低到 5.38s（提升 19 倍）
- 系统整体可靠性提升（AnySearch + 选股通双保险）

**详见**: [references/anysearch-phase3-implementation.md](references/anysearch-phase3-implementation.md)

## AnySearch 数据格式

### 个股数据（finance.cn_stock）

```json
{
  "amount": 341509.99,
  "change": 0.08,
  "circ_mv": 503338.0365,
  "close": 14.36,
  "dv_ratio": 0.6268,
  "dv_ttm": 0.6268,
  "high": 14.8,
  "low": 13.99,
  "open": 14.28,
  "pb": 2.9513,
  "pct_chg": 0.5602,
  "pe": 59.2561,
  "pe_ttm": 38.7434,
  "pre_close": 14.28,
  "ps": 4.9828,
  "ps_ttm": 4.8649,
  "total_mv": 504972.249,
  "trade_date": "20260522",
  "turnover_rate": 6.8325,
  "vol": 239490.2
}
```

### 新闻数据（finance.news）

非结构化文本，需要解析：
```
"上涨个股有1107只，下跌个股有4204只。其中，收盘股价涨停的有52只，跌停股有21只。"
```

### 情绪数据

非结构化文本，需要正则解析：
```python
import re

def parse_emotion_from_text(text):
    result = {}
    match = re.search(r'涨停[的有]*(\d+)只', text)
    if match:
        result['limit_up'] = int(match.group(1))
    match = re.search(r'跌停[的有]*(\d+)只', text)
    if match:
        result['limit_down'] = int(match.group(1))
    return result
```

## 整体效果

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

## 风险提示

1. **解析失败风险**: 搜索结果格式变化可能导致解析失败
2. **数据不完整风险**: 炸板数据可能无法从搜索结果中获取
3. **时效性风险**: 搜索结果可能是昨日数据
4. **API 限制风险**: 每日 1000 次免费调用，需要监控使用量
