# 更新日志

## v0.5.0 (2026-05-23)

### 新增功能

- **AnySearch 集成**: 新增 `tools/anysearch_data.py` 模块，支持通过 AnySearch API 获取 A 股行情数据
- **数据源优先级**: `tools/data_gateway.py` 现在优先使用 AnySearch，失败时降级到 akshare，再失败降级到 SinaData
- **新增字段**: AnySearch 提供 PE/PB/换手率/市值等额外字段，丰富了行情数据
- **降级逻辑测试**: 新增 `scripts/test_fallback.py` 脚本，用于验证数据源降级逻辑

### 文档更新

- 新增 `references/emotion-logic-issues.md`: 情绪系统逻辑缺陷分析（13 个问题）
- 新增 `references/anysearch-integration.md`: AnySearch 整合分析
- 新增 `references/anysearch-phase1-implementation.md`: Phase 1 实施详情
- 更新 `SKILL.md`: 
  - 更新行情数据来源说明（AnySearch 优先）
  - 新增"已知问题与改进方向"章节
  - 更新项目结构（新增 anysearch_data.py 和 scripts 目录）
  - 更新工具与 API 表格

### 已知问题

- 情绪评分系统存在逻辑缺陷（详见 `references/emotion-logic-issues.md`）
- xgt_data.py（选股通 API）频繁超时（平均 103s）
- phoenix_scanner.py 扫描器超时后直接失败，没有降级方案

### 待实施

- Phase 2: 新闻整合（RSS + AnySearch 并行）
- Phase 3: 情绪数据（AnySearch 为主，xgt_data 为备）

## v0.4.0 (2026-05-17)

### 初始版本

- A股短线形态识别（高位金凤凰/腰部银凤凰/低位火凤凰）
- 市场情绪评分系统（涨停/跌停/连板/炸板）
- 外围消息面扫描（16个RSS源，五维分类）
- 题材联动映射（10个主题，199只标的）
- 凤凰候选股自动筛选器
- 盘前一键简报生成
