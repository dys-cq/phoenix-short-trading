# 凤凰归巢 - 参考文档

## 1. 核心规则

### `references/phoenix-rules.md`
凤凰归巢核心规则手册：
- 三分类定义（高位金凤凰 / 腰部银凤凰 / 低位火凤凰）
- 量比 7 档区间口诀
- 情绪状态 4 类（强势 / 正常 / 退潮 / 冰点反转）
- 情绪评分规则
- 失效条件与硬性放弃条件
- 凤凰相关术语（黑暗星君、峰峦叠翠、烂板成妖、金坑腾龙、激流勇退）
- 案例特征

## 2. 数据契约

### `references/data-contract.md`
统一数据字段口径与降级策略：
- 工具映射（数据网关 / MCP / 直接工具）
- K 线字段（OHLCV + amount + turnover）
- 实时数据字段
- 时间口径（盘前 / 盘中 / 盘后判定）
- 涨跌停阈值（主板 9.8% / 创业板科创板 19.8% / ST 4.9%）
- 样本池过滤规则（剔除 ST / 北交所 / 新股）
- 调用失败与降级链路
- 缓存与调用频率建议
- 外围消息面契约（RSS 源、字段口径、关键词分类、噪声过滤）

## 3. 题材词典

### `references/theme-mapping.md`
外围消息 → A股标的映射词典：

| 主题 | 子板块数 | 标的数 |
|------|---------|--------|
| NVIDIA / AI 算力链 | 5 | 35 |
| Tesla / 机器人 | 5 | 24 |
| Apple / 苹果链 | 5 | 14 |
| 特朗普关税 / 出海 | 4 | 22 |
| 美联储 / 利率 | 4 | 21 |
| OPEC / 油价 | 3 | 16 |
| 黄金 / 避险 | 3 | 16 |
| 中美会谈 / 农业贸易 | 3 | 16 |
| 国产大模型 / AI 应用 | 3 | 16 |
| 国内新能源车 / 智驾 | 3 | 19 |

包含：
- 各主题的英文 + 中文关键词
- 子板块归类
- 词典维护规范

## 4. 部署文档

### `references/schedule-setup.md`
定时任务部署：
- Windows 任务计划程序（图形界面 + `schtasks` 命令行）
- Linux / macOS cron
- 节假日跳过策略
- 命令行选项汇总
- 性能参考

## 5. 设计文档

### `docs/DESIGN.md`
完整设计与演进文档：
- 项目背景与定位
- 4 步演进历程（v0.1 → v0.4）
- 整体架构图
- 6 条核心设计理念
- 7 个核心模块详解
- 实测对比与优化记录
- 关键设计决策记录

## 6. 数据源说明

### A 股行情数据
- **akshare（首选）**: https://akshare.akfamily.xyz - 与 `akshare-one-mcp` 同源
- **新浪财经移动端 API**: `https://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData`
- **新浪实时行情**: `http://hq.sinajs.cn/list=`

### 选股通情绪数据
- **涨停池/跌停池**: `https://flash-api.xuangubao.com.cn/api/pool/detail`
- **市场指标**: `https://flash-api.xuangubao.com.cn/api/market_indicator/`

### 外围消息面（16 个 RSS）

| 分类 | 优先级 | 数据源 | RSS URL |
|------|-------|--------|---------|
| finance | 1 | Bloomberg | `https://feeds.bloomberg.com/markets/news.rss` |
| finance | 1 | CNBC | `https://www.cnbc.com/id/100003114/device/rss/rss.html` |
| finance | 2 | MarketWatch | `https://feeds.marketwatch.com/marketwatch/topstories` |
| finance | 2 | Yahoo Finance | `https://finance.yahoo.com/news/rssindex` |
| finance | 2 | Financial Times | `https://www.ft.com/rss/home` |
| finance | 3 | Investing.com | `https://www.investing.com/rss/news.rss` |
| finance | 3 | Seeking Alpha | `https://seekingalpha.com/market_currents.xml` |
| macro | 1 | Federal Reserve | `https://www.federalreserve.gov/feeds/press_all.xml` |
| tech | 1 | TechCrunch AI | `https://techcrunch.com/category/artificial-intelligence/feed/` |
| tech | 1 | VentureBeat AI | `https://venturebeat.com/category/ai/feed/` |
| tech | 2 | Hugging Face Blog | `https://huggingface.co/blog/feed.xml` |
| tech | 2 | Google AI Blog | `https://blog.google/technology/ai/rss/` |
| china | 2 | SCMP Business | `https://www.scmp.com/rss/2/feed` |
| china | 2 | IT之家 | `https://www.ithome.com/rss/` |
| general | 3 | BBC Business | `https://feeds.bbci.co.uk/news/business/rss.xml` |
| general | 3 | NPR Business | `https://feeds.npr.org/1006/rss.xml` |

## 7. 不集成的模块

来自 `crayfish-finance-scanner` 项目，明确不集成到本技能：
- 社交媒体监控（Twitter / LinkedIn / Truth Social）— 反爬不稳定
- 投行研报抓取 — 多数需要付费订阅
- 翻译服务 — 由 LLM 自行处理英文新闻
- 截图功能 — 凤凰归巢以文本结论为主

## 8. 外部参考项目

- `多智能体量化交易（合买接口）v3.0`：参考其 `sina_crawler.py` 设计本地数据降级方案
- `crayfish-finance-scanner`：参考其 RSS 抓取与外围消息分类方法
- `ai-cast`：补充 5 个 AI / 中文科技 RSS 源
