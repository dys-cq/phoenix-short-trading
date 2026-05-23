# Changelog

## v0.7.0 (2026-05-23)

### 新增
- AnySearch 情绪数据模块 (`tools/anysearch_emotion.py`)
- 情绪数据整合测试脚本 (`test_emotion_integration.py`)
- Phase 3 实施详情文档 (`references/anysearch-phase3-implementation.md`)

### 修改
- `tools/xgt_data.py`: 集成 AnySearch 作为首选情绪数据源
  - 添加 `use_anysearch` 参数（默认 True）
  - 修改 `get_emotion_score()` 方法，优先使用 AnySearch
- 更新 SKILL.md 版本号和文档

### 性能提升
- 情绪数据获取时间从 103.60s 降低到 5.38s（提升 19 倍）
- 整体盘前简报生成时间从 127.57s 降低到 26.24s（提升 4.9 倍）

### 数据源优先级
- 情绪数据：AnySearch → 选股通
- 个股数据：AnySearch → akshare → SinaData
- 新闻数据：RSS + AnySearch 并行

## v0.6.0 (2026-05-23)

### 新增
- AnySearch 数据模块 (`tools/anysearch_data.py`)
- AnySearch 新闻模块 (`tools/anysearch_news.py`)
- 降级逻辑测试脚本 (`scripts/test_fallback.py`)
- Phase 1 实施详情文档 (`references/anysearch-phase1-implementation.md`)
- Phase 2 实施详情文档 (`references/anysearch-phase2-implementation.md`)

### 修改
- `tools/data_gateway.py`: 集成 AnySearch 作为首选数据源
- `tools/news_data.py`: 集成 AnySearch 作为新闻补充源

### 性能提升
- 个股数据新增 PE/PB/换手率/市值等字段
- 新闻覆盖范围扩大

## v0.5.0 (2026-05-22)

### 新增
- 情绪系统逻辑缺陷分析文档 (`references/emotion-logic-issues.md`)
- 增强版输出格式文档 (`references/enhanced-output-format.md`)
- 报告格式文档 (`references/report-format.md`)

### 修复
- 修复情绪状态判定中的「转好」表述问题
- 更新报告输出格式规范

### 已知问题
- 记录情绪评分系统缺陷（炸板条件失效、缺少涨跌比权重等）
