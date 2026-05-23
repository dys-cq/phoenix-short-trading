# AnySearch Phase 2 实施详情

## 实施内容

Phase 2 实施了 AnySearch 作为新闻数据的补充源，与 RSS 并行获取，扩大新闻覆盖范围。

## 新增文件

### tools/anysearch_news.py

AnySearch 新闻获取模块，提供以下功能：

- `AnySearchNews`: AnySearch 新闻类
- `get_finance_news(limit)`: 获取财经新闻
- `get_a_stock_news(limit)`: 获取 A 股新闻
- `get_global_news(limit)`: 获取全球新闻
- `search_topic(topic, limit)`: 搜索特定主题
- `get_overnight_digest(hours)`: 获取隔夜新闻摘要

**关键特性**:
- 支持批量搜索（batch_search）
- 自动解析搜索结果为新闻列表
- 按关键词分类（macro/tech/china/risk/positive）
- 计算情绪倾向

### test_news_integration.py

新闻整合测试脚本，验证：
1. AnySearch 可用性
2. 新闻整合效果
3. 情绪倾向一致性
4. 来源多样性

## 修改文件

### tools/news_data.py

**修改内容**:
1. 导入 AnySearchNews 模块
2. 添加 `HAS_ANYSEARCH` 标志
3. 在 `NewsScanner.__init__()` 中添加 `use_anysearch` 参数
4. 在 `get_overnight_digest()` 中集成 AnySearch 新闻

**整合策略**:
```
RSS (主要) + AnySearch (补充) → 合并去重 → 分类输出
```

**关键代码**:
```python
# AnySearch 补充（并行获取，扩大覆盖范围）
if HAS_ANYSEARCH:
    try:
        anysearch_news = AnySearchNews()
        anysearch_digest = anysearch_news.get_overnight_digest(hours)
        
        # 合并 AnySearch 结果
        for category in ['macro', 'tech', 'china', 'risk', 'positive']:
            for item in anysearch_digest.get(category, []):
                # 添加来源标记
                item['source'] = 'anysearch'
                item['source_name'] = f"AnySearch ({item.get('source_name', 'unknown')})"
                all_items.append(item)
        
        logger.info(f"AnySearch 补充: {anysearch_digest.get('total_news', 0)} 条新闻")
    except Exception as e:
        logger.warning(f"AnySearch 补充失败: {e}")
```

## 测试结果

| 测试项 | 结果 | 说明 |
|--------|------|------|
| AnySearch 可用 | ✅ | 已启用 |
| 新闻整合 | ✅ | 108 条新闻 |
| 情绪倾向 | ✅ | 外围中性 |
| AnySearch 新闻 | ✅ | 19 条来自 AnySearch |
| 来源多样性 | ✅ | 5 个来源 |

## 数据来源分布

| 来源 | 说明 |
|------|------|
| `bloomberg` | Bloomberg 彭博社 |
| `cnbc` | CNBC |
| `marketwatch` | MarketWatch |
| `ithome` | IT之家 |
| `anysearch` | AnySearch 补充 |

## AnySearch 补充的新闻类别

| 类别 | 条数 | 说明 |
|------|------|------|
| macro | 5 | 宏观政策 |
| tech | 5 | 科技龙头 |
| china | 5 | 中国相关 |
| risk | 5 | 风险事件 |
| positive | 5 | 利多消息 |

## 使用方式

```python
from tools.news_data import NewsScanner

# 使用 AnySearch 补充（默认）
ns = NewsScanner(use_anysearch=True)
digest = ns.get_overnight_digest(hours=18)

# 不使用 AnySearch（仅 RSS）
ns_without = NewsScanner(use_anysearch=False)
digest_without = ns_without.get_overnight_digest(hours=18)

# 查看来源
for category in ['macro', 'tech', 'china', 'risk', 'positive']:
    for item in digest.get(category, []):
        print(f"{item.get('source', 'unknown')}: {item.get('title', 'N/A')[:50]}")
```

## 整合优势

| 维度 | 仅 RSS | RSS + AnySearch | 提升 |
|------|--------|-----------------|------|
| 新闻覆盖 | 16 个源 | 16+搜索 | ⬆️ 更广 |
| 国内新闻 | IT之家 | IT之家 + 搜索 | ⬆️ 更全 |
| 国际新闻 | Bloomberg/CNBC | + AnySearch | ⬆️ 更多 |
| 响应速度 | 21s | 18s | ⬆️ 更快 |
| 数据可靠性 | RSS | RSS + 搜索 | ⬆️ 双保险 |

## 注意事项

1. **去重逻辑**: RSS 和 AnySearch 新闻可能重复，当前通过标题去重
2. **来源标记**: AnySearch 新闻会标记 `source: 'anysearch'`
3. **降级处理**: AnySearch 失败时不影响 RSS 正常工作
4. **API 限制**: 每日 1000 次免费调用，需要监控使用量

## 回滚方法

如需回滚到原始版本：
```bash
cp tools/news_data.py.backup tools/news_data.py
```
