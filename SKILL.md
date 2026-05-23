---
name: phoenix-short-trading
description: 基于"凤凰归巢"量价博弈体系与情绪周期过滤的A股短线交易分析技能。用于识别近期涨停尤其是二连板后的回调机会，按高位金凤凰、腰部银凤凰、低位火凤凰分类，并结合量比、开盘涨幅、情绪退潮、冰点反转、情绪评分、两日跌幅、振幅和失效条件给出结构化结论、参考价位、风险等级与观察建议。适合用户要求筛选潜力股、分析二连板洗盘、判断凤凰归巢、评估量比与开盘强弱、结合市场情绪做最终决策时使用。
version: 0.8.0
homepage: https://github.com/dys-cq/phoenix-short-trading
metadata:
  openclaw:
    emoji: "📈"
    requires:
      bins: ["python3"]
      pylibs: ["requests", "feedparser", "akshare"]
    tags: ["finance", "trading", "stock", "a-share", "short-term", "phoenix", "screening"]
---

# 📈 凤凰归巢短线交易

> A股短线形态识别 · 情绪周期过滤 · 风控提示
>
> 版本：v0.8.0
> 更新：2026-05-23

---

## 🎯 系统能力

把用户提供的或自动获取的 K 线、成交量、量比、开盘强弱和近期涨停结构整理成一份按"凤凰归巢"体系输出的短线观察报告。

**这是一个形态分析和风控提示技能，不是自动交易或收益承诺技能。**

✅ **个股形态识别** - 二连板后回调结构 + 高位金凤凰 / 腰部银凤凰 / 低位火凤凰
✅ **市场情绪判断** - 涨停池/跌停池/连板高度/炸板情况自动汇总
✅ **外围消息扫描** - 16 个 RSS 源 + 五维分类（macro/tech/china/risk/positive）
✅ **题材联动映射** - 外围关键词 → A 股具体标的（10 主题 × 199 只）
✅ **凤凰候选筛选** - 自动从涨停池挖掘具备凤凰结构的标的
✅ **盘前一键简报** - 整合所有模块，输出结构化研究报告

---

## 🚀 快速开始

### 安装依赖

```bash
pip install requests feedparser akshare
```

### 基础用法

```bash
# 完整盘前简报（推荐）
python pre_market.py --watchlist watchlist.txt

# 单只股票分析
python tools/phoenix_scanner.py single 002181

# 看市场情绪
python tools/xgt_data.py emotion

# 看隔夜外围消息
python tools/news_data.py digest 18
```

### 在 LLM 会话中使用

```
帮我看 002181 是不是凤凰归巢
帮我筛一下过去 10 天有涨停、又像凤凰归巢的票
现在是退潮期还是冰点反转
结合隔夜美股和这张图判断今天能不能上车
```

---

## 📊 行情数据来源

工作区已配置 `akshare-one-mcp` 作为 A 股行情数据源（见 `.kiro/settings/mcp.json`）。同时本仓库 `tools/` 目录提供本地数据工具作为补充与降级方案：

- `tools/anysearch_data.py`：**AnySearch 数据源**（首选，响应快、字段丰富）
- `tools/data_gateway.py`：**统一行情数据网关**（AnySearch 优先 → akshare → SinaData 降级）
- `tools/sina_data.py`：A 股 K 线 / 实时行情 / 量比（基于新浪移动端 API，覆盖沪深主板、创业板、科创板）
- `tools/xgt_data.py`：市场情绪（涨停池、跌停池、连板统计、炸板池、情绪评分）
- `tools/news_data.py`：外围消息面（16 个 RSS 源，覆盖财经/宏观/科技/中港/综合五大类，含中文 IT之家与 AI 专项媒体）
- `tools/theme_mapping.py`：题材映射（外围关键词 → A 股标的，词典见 `references/theme-mapping.md`，支持中英文混合匹配）
- `tools/phoenix_scanner.py`：凤凰候选股自动筛选器（识别二连板结构、计算回调落点、检查失效条件、按金/银/火三档分类）

本技能默认按以下优先级取数：

1. **A 股行情**：通过 `tools/data_gateway.py` 统一访问，内部按 `references/data-contract.md` 实现降级：
   - 首选 `AnySearch`（响应快、字段丰富，含 PE/PB/换手率/市值）
   - 失败 → 次选 `akshare`（与 `akshare-one-mcp` 同源）：返回字段全（含真实成交额、换手率）
   - 再失败 → 降级 `tools/sina_data.py`：稳定但成交额为估算值
   - 同会话连续失败 5 次后停用 akshare，剩余请求直接走 SinaData
2. **市场情绪**：调用 `tools/xgt_data.py`（基于选股通公开 API），获取涨停/跌停/连板等数据
3. **外围消息面**：调用 `tools/news_data.py` 获取隔夜外围摘要（可选），自动联动 `tools/theme_mapping.py` 给出 A 股题材映射
4. 所有数据均不可用时，向用户索要数据并在输出中明确标注「以下分析基于用户提供数据」
5. 字段口径、复权方式、涨跌停阈值统一遵循 [references/data-contract.md](references/data-contract.md)，禁止凭直觉假设数据格式

**AnySearch 集成说明**：AnySearch 是一个实时搜索引擎，支持 A 股行情数据（finance.cn_stock）和财经新闻（finance.news）。匿名访问每日 1000 次免费调用，响应时间平均 3s。详见 [references/anysearch-integration.md](references/anysearch-integration.md)。

**AnySearch 速率限制**：
- 匿名访问：每日 1000 次免费调用
- 响应时间：平均 3s（无严格每秒/每分钟限制）
- 无速率限制头：API 不返回 X-RateLimit-* 头
- 超出限制：返回新 API Key（需确认保存）
- 盘前简报预估消耗：50-100 次/天（足够使用）

**已实施**：
- Phase 1：个股数据（AnySearch 为主，data_gateway 为备）✅
- Phase 2：新闻整合（RSS + AnySearch 并行）✅

详见 [references/anysearch-integration.md](references/anysearch-integration.md)、[references/anysearch-phase1-implementation.md](references/anysearch-phase1-implementation.md)、[references/anysearch-phase2-implementation.md](references/anysearch-phase2-implementation.md)

**已知问题**：情绪评分系统存在逻辑缺陷（炸板条件失效、缺少涨跌比权重等），详见 [references/emotion-logic-issues.md](references/emotion-logic-issues.md)。

### 6.5 盘前简报工作流（重要）

**不要直接运行 `pre_market.py` 然后输出原始结果。** 正确的工作流是：

1. 分别运行各工具获取原始数据：
   - `python pre_market.py --skip-phoenix-scan --skip-theme-intersect` 获取外围消息 + 情绪数据
   - `python tools/phoenix_scanner.py limitup` 单独运行凤凰扫描（容易超时，设 120s）
   - `python tools/data_gateway.py kline <代码> 5` 获取关注列表个股 K 线
2. 用 LLM 对数据进行二次分析，按「增强版输出格式」整理报告
3. 今日 vs 昨日对比表必须手动构造（从昨日报告中提取数据）
4. 关注列表需要实时 K 线数据验证形态是否仍然有效
5. 凤凰扫描结果需要按情绪状态过滤（退潮期只允许低位火凤凰）

**数据时效注意事项**：
- 盘前（<9:30）：情绪数据为空（涨停=0），需用昨日数据做对比
- 盘中（9:30-15:00）：数据实时变化，需标注「盘中数据，结论可能随收盘价改变」
- 盘后（>15:00）：数据为收盘最终值，最准确
- `xgt_data.py` API 在非交易时段返回空数据或超时，属正常现象

**增强版输出格式**见 [references/enhanced-output-format.md](references/enhanced-output-format.md)。

### 6.6 凤凰扫描器降级方案

`phoenix_scanner.py` 容易超时（涨停池数据源响应慢）。降级方案：

1. 设置 120s 超时：`timeout 120 python tools/phoenix_scanner.py limitup`
2. 如果仍然超时，从昨日报告中提取扫描结果
3. 手动检查关注列表中的股票是否触发失效条件

---

## 🌅 盘前简报模式

本仓库提供 `pre_market.py` 作为整合入口，可以一键生成完整的盘前研究报告。

```bash
# 完整简报（默认输出到 data/reports/YYYY-MM-DD.md + 终端打印）
python pre_market.py

# 加载关注列表
python pre_market.py --watchlist watchlist.txt

# 快速模式（跳过最重的两个扫描）
python pre_market.py --skip-phoenix-scan --skip-theme-intersect
```

简报包含 5 个模块：

1. **隔夜外围消息面**：`tools/news_data.py` 抓取的新闻 + `tools/theme_mapping.py` 的题材联动
2. **本地市场情绪**：`tools/xgt_data.py` 计算的 emotion_state、emotion_score、连板分布
3. **凤凰候选股扫描**：`tools/phoenix_scanner.py` 自动从今日涨停池筛选具备「二连板后回调」结构的标的
4. **关注列表快照**：用户自定义的 watchlist 中每只股票的凤凰形态判定
5. **题材∩凤凰初筛**：外围命中的题材股 + 凤凰形态过滤

部署为定时任务（Windows 任务计划程序 / Linux cron）的方法见 [references/schedule-setup.md](references/schedule-setup.md)。

---

## 📋 工作流

### 1. 收集最低必要输入

- 股票名称和代码
- 分析日期或区间
- 最近 15 到 30 个交易日的日线 OHLCV
- 首板、二板的日期和高低收
- 当前回调位置、最新量比、竞价或开盘涨幅
- 最好附一张日 K 图；若有分时图或盘口描述，可作为补充

### 2. 核心选股过滤

- 用户要求筛选潜力股时，优先保留过去 5 到 10 个交易日内出现过涨停的标的
- 二连板后的整理结构优先级最高
- 优先上升趋势和"红肥绿瘦"结构
- 下跌趋势中不做"抄底型"判断，只提示风险，不给低吸结论
- 若二连板后出现长阴反包、跌停、或长阴完全包住第二个涨停板，直接剔除
- 若二连板后单日振幅超过 15%，或连续两天长阴下跌且两天累计跌幅超过 15%，直接判定高风险或失效

### 3. 分类"凤凰归巢"

先识别二连板后的回调落点，再分类：

- **高位金凤凰**：回调到第二板高位附近，代表强洗盘
- **腰部银凤凰**：回调到第一板高位附近，代表中强洗盘
- **低位火凤凰**：回调到第一板实体 1/2 或首板半分位附近，代表常规洗盘
- 如果落点、振幅、阴线结构与三类都不匹配，明确写"非标准凤凰归巢"

需要详细定义、术语和表格时，读取 [references/phoenix-rules.md](references/phoenix-rules.md)。

### 4. 量化风控与阈值

- 量比小于 0.5，按该策略口径可视为极度缩量，可作为"择机上车"的观察条件，但必须同步写出失效位
- 量比 0.5 到 0.8，视为缩量背景
- 量比 0.8 到 1.5，视为常态
- 量比 1.5 到 2.5，视为温和放量
- 量比 2.5 到 5，视为明显博弈
- 量比 5 到 10，视为巨量异动，主力动作明显，重点关注
- 量比大于 10，视为情绪拐点或天量风险，优先提示"激流勇退"
- 9:25 前若竞价高开超过 3%，视为偏强承接
- 高开超过 5%，必须提醒"谨防高开低走"
- 低开或平开接近 0，默认强度不足，除非随后量价修复
- 两日累计跌幅超过 15%，属于硬性放弃条件

### 5. 情绪周期融合

- 先判断市场所处情绪环境，再决定是否放宽个股策略
- `emotion_state` 优先级高于 `emotion_score`
- 退潮期优先防守，只允许低位火凤凰观察
- 冰点反转可放宽到腰部银凤凰和低位火凤凰
- 只有在强势周期且高分环境下，才允许高位金凤凰

情绪状态、评分规则和最终决策矩阵见 [references/phoenix-rules.md](references/phoenix-rules.md)。

### 5.5 外围消息辅助（可选）

当 `tools/news_data.py` 可用时，把境外财经新闻作为情绪分的「修正因子」，不替代技术形态分类。

- 默认调用 `NewsScanner.get_overnight_digest(hours=18)` 获取隔夜外围摘要
- 输出按 macro / tech / china / risk / positive 五维分类
- 修正规则：
  - 外围偏空（risk ≥3 条且明显多于 positive）：建议降低仓位上限，情绪分 -5 ~ -10
  - 外围偏多（positive ≥3 条且明显多于 risk）：可适度积极，情绪分 +5 ~ +10
  - 中性：按本地情绪面执行
- 修正幅度上限 ±10 分，不改变 `phoenix_pattern`，不强行翻转 `emotion_state`
- 与本地情绪面冲突时，以本地 `emotion_state` 为准
- 调用失败或核心源（Bloomberg/CNBC/Federal Reserve）返回数据少于 2 个时，标注「外围消息面缺失，本次仅按技术面与本地情绪面判断」

**题材映射（自动联动）**：

`get_overnight_digest()` 会自动调用 `tools/theme_mapping.py`，按 `references/theme-mapping.md` 的细粒度词典查表，输出 `themes` 字段：

- 当外围新闻命中题材词典中的关键词时，自动列出对应的 A 股候选标的清单（含子板块归属）
- 题材股**仅作为研究线索**，是否进入凤凰候选仍需走完整的二连板、回调、量比等技术面验证
- 词典维护原则、添加/删除规则见 [references/theme-mapping.md](references/theme-mapping.md)
- 题材映射结果应在输出的"外围消息面"栏目中体现，并在依据中说明哪些个股因题材联动加分

字段口径、调用约定、关键词分类见 [references/data-contract.md](references/data-contract.md) 第 7 节。

## 已知问题与改进计划

### 情绪系统缺陷

当前情绪判定逻辑存在已知缺陷（详见 [references/emotion-system-issues.md](references/emotion-system-issues.md)）：
- 退潮期炸板条件在极端行情下失效
- 评分缺少涨跌比权重
- 连板高度权重过大

**使用建议**：当 emotion_state 显示"正常期"但市场明显很弱时（跌停>50、涨跌比<0.2），以实际数据为准。

### AnySearch 整合计划

计划将 AnySearch 作为增强/降级数据源（详见 [references/anysearch-integration.md](references/anysearch-integration.md)）：
- Phase 1：个股数据（AnySearch 为主，data_gateway 为备）✅
- Phase 2：新闻整合（RSS + AnySearch 并行）✅
- Phase 3：情绪数据（AnySearch 为主，xgt_data 为备）✅

详见：
- [references/anysearch-phase1-implementation.md](references/anysearch-phase1-implementation.md)
- [references/anysearch-phase2-implementation.md](references/anysearch-phase2-implementation.md)
- [references/anysearch-phase3-implementation.md](references/anysearch-phase3-implementation.md)

### 6. 执行逻辑

按以下顺序执行：

1. 若有股票行情工具（默认 `akshare-one-mcp` 或本地 `tools/data_gateway.py`），按 `references/data-contract.md` 调取近 30 日 K 线、实时量比、今日开盘价
2. 调用 `tools/xgt_data.py` 获取本地市场情绪：涨停数、跌停数、连板高度、炸板情况，计算 `emotion_state` 与 `emotion_score`
3. 若 `tools/news_data.py` 可用，调用 `get_overnight_digest()` 获取外围消息面，作为情绪分的修正因子
4. 判断是否符合二连板后的三种「凤凰」位置
5. 结合量比口诀与开盘涨幅评估强弱和风险
6. 输出分类、参考位、失效位、情绪状态、外围消息面摘要和风险等级

若当前环境没有实时行情工具，必须明确说明「以下分析基于用户提供数据」，并先向用户索要：

- 近期日 K 数据或截图
- 量比
- 今日开盘价或开盘涨幅
- 首板、二板关键价位
- 市场涨停数、跌停数、连板高度和高位炸板情况

### 7. 输出必须结构化

**关键：不要直接输出脚本原始结果！** 运行 `pre_market.py` 后，必须用 LLM 对数据进行二次分析和结构化输出。参考 `references/enhanced-output-format.md` 中的完整示例。

输出必须包含以下增强层：
1. **今日 vs 昨日对比表** - 从历史报告中提取昨日数据做对比
2. **情绪变化趋势分析** - 点评跌停变化、市场温度变化、连板高度变化
3. **凤凰候选股详细分析** - 带关键价位、量能、优先级评级
4. **关注列表快照** - 整合 watchlist 中的股票形态
5. **综合结论** - 带观察池、题材方向推荐、操作建议

固定按下面结构输出：

```markdown
结论：符合 / 勉强符合 / 不符合 凤凰归巢

分类：高位金凤凰 / 腰部银凤凰 / 低位火凤凰 / 非标准形态

情绪环境：
- emotion_state
- emotion_score（含外围修正后的最终分）
- 当前适合进攻 / 均衡 / 防守

外围消息面（若数据可用）：
- macro 关键事件
- tech 关键事件
- china 关键事件
- risk 关键事件 / positive 关键事件
- sentiment_hint：外围偏空 / 中性 / 偏多
- 对情绪分的修正：±N 分（上限 ±10）
- 题材联动（若命中）：命中的主题、相关 A 股候选标的（仅研究线索）
- 若外围数据缺失，写「本次未集成外围消息面」

依据：
1. 二连板结构是否完整
2. 回调落点在哪里
3. 振幅和阴线是否越界
4. 量比处于哪个区间
5. 开盘强弱是否支持
6. 趋势是否仍然向上
7. 市场情绪是否支持该模型
8. 外围消息面是否构成额外加减分

关键价位:
- 二板高位
- 首板高位
- 首板实体 1/2 回调位
- 失效位

交易观察点：
- 更适合竞价观察 / 分时回踩观察 / 缩量止跌观察 / 二次放量起跳观察
- 若缺数据，只给"待确认条件"，不要硬下结论

风险等级：
- 低 / 中 / 高
- 说明风险来自量比异常、振幅过大、跌幅越界、放量长阴或外围利空

策略动作：
- 允许 / 观察 / 放弃
- 建议仓位上限（已纳入外围修正）

风险提示：
- 本分析仅为形态研究，不构成投资建议
- 明确写出该图形失败的触发条件
```

---

## 🔌 工具与 API

详见各工具文件 docstring 与命令行 `--help`，简要总览：

| 工具 | 命令行 | Python API |
|------|-------|-----------|
| 数据网关 | `python tools/data_gateway.py kline 002181 30` | `from tools import DataGateway` |
| AnySearch 数据 | `python tools/anysearch_data.py` | `from tools.anysearch_data import AnySearchDataSource` |
| AnySearch 新闻 | `python tools/anysearch_news.py` | `from tools.anysearch_news import AnySearchNews` |
| AnySearch 情绪 | `python tools/anysearch_emotion.py` | `from tools.anysearch_emotion import AnySearchEmotion` |
| 新浪行情 | `python tools/sina_data.py full 002181` | `from tools import SinaData` |
| 选股通情绪 | `python tools/xgt_data.py emotion` | `from tools import XgtData` |
| 外围消息 | `python tools/news_data.py digest 18` | `from tools import NewsScanner` |
| 题材映射 | `python tools/theme_mapping.py list` | `from tools import ThemeMapping` |
| 凤凰扫描器 | `python tools/phoenix_scanner.py limitup` | `from tools import PhoenixScanner` |
| 降级逻辑测试 | `python scripts/test_fallback.py` | - |
| 情绪整合测试 | `python scripts/test_emotion_integration.py` | - |

**测试脚本说明**：
- `scripts/test_fallback.py`：测试 AnySearch → akshare → SinaData 降级逻辑
- `scripts/test_emotion_integration.py`：测试 AnySearch vs 选股通情绪数据对比
- 测试目录 `phoenix-short-trading-test/` 包含完整的集成测试副本

---

## 📂 项目结构

```
phoenix-short-trading/
├── SKILL.md                            # 技能入口（本文件）
├── README.md                           # 快速开始
├── CHANGELOG.md                        # 更新日志
├── REFERENCES.md                       # 参考文档索引
├── requirements.txt                    # Python 依赖
├── pre_market.py                       # 盘前简报主入口
├── watchlist.example.txt               # 关注列表示例
│
├── tools/                              # 工具层
│   ├── __init__.py
│   ├── anysearch_data.py               # AnySearch 数据源（Phase 1）
│   ├── anysearch_emotion.py            # AnySearch 情绪数据源（Phase 3，新增）
│   ├── anysearch_news.py               # AnySearch 新闻源（Phase 2）
│   ├── data_gateway.py                 # 数据网关（AnySearch→akshare→SinaData）
│   ├── sina_data.py                    # 新浪行情
│   ├── xgt_data.py                     # 选股通情绪（AnySearch 优先）
│   ├── news_data.py                    # 外围消息扫描（RSS + AnySearch）
│   ├── theme_mapping.py                # 题材映射解析器
│   └── phoenix_scanner.py              # 凤凰候选筛选器
│
├── references/                         # 规则与契约
│   ├── phoenix-rules.md                # 凤凰归巢核心规则
│   ├── data-contract.md                # 数据字段口径与降级
│   ├── theme-mapping.md                # 题材映射词典
│   ├── schedule-setup.md               # 定时任务部署
│   ├── emotion-logic-issues.md         # 情绪系统逻辑缺陷分析
│   ├── anysearch-integration.md        # AnySearch 整合分析
│   ├── anysearch-phase1-implementation.md  # Phase 1 实施详情
│   ├── anysearch-phase2-implementation.md  # Phase 2 实施详情
│   └── anysearch-phase3-implementation.md  # Phase 3 实施详情（新增）
│
├── docs/                               # 设计文档
│   └── DESIGN.md                       # 整体设计与演进
│
├── tests/                              # 测试
│   └── test_smoke.py                   # 烟雾测试
│
├── scripts/                            # 脚本
│   └── test_fallback.py                # 降级逻辑测试（新增）
│
├── agents/
│   └── openai.yaml                     # 智能体配置
│
├── data/                               # 自动生成
│   └── reports/                        # 简报存档
│
└── .kiro/
    └── settings/
        └── mcp.json                    # MCP 配置
```

---

## ⚠️ 关键 Pitfalls

### 1. 情绪状态 vs 情绪分数是独立系统

`emotion_state`（状态）和 `emotion_score`（分数）是**两套独立判定**，不要混淆：

- **emotion_score** 越高越好：≥50 强势周期，20-50 正常周期，<20 弱势周期
- **emotion_state** 基于趋势条件判定，不是分数的直接映射

退潮期需要**触发条件 + 确认条件全部满足**：
- 触发：涨停下降 + 跌停增加
- 确认：连板高度下降 + **高位股炸板**

**已知缺陷**：当市场直接跌停（没机会炸板）时，炸板数=0，退潮期确认条件不满足，状态会回到「正常期」，即使市场实际极弱（如 66 跌停、4490 下跌）。此时应在报告中注明「状态为机械判定，非实质改善」。

### 2. 必须 LLM 二次加工，不能只输出脚本原始结果

脚本 `pre_market.py` 输出的是**原始数据**，不是最终报告。LLM 必须：
- 加入今日 vs 昨日对比表
- 分析情绪变化趋势和原因
- 对凤凰扫描结果做 K 线结构分析
- 整合关注列表快照
- 输出综合结论、观察池、题材方向

参考 [references/report-format.md](references/report-format.md) 中的完整模板。

### 3. 盘前运行数据可能为空

9:30 开盘前运行时：
- `emotion_data` 会返回全 0（涨停/跌停/涨家/跌家都是 0）
- `phoenix_scanner` 涨停池为空
- 但 `news_data` 正常可用（隔夜新闻）

建议：
- 盘前简报使用**昨日收盘数据**做情绪对比
- 凤凰扫描注明「盘前无法获取今日涨停池」
- 开盘后（9:30+）重新运行可获取完整数据

### 4. 扫描器超时处理

`pre_market.py` 完整运行经常在凤凰扫描阶段超时（>300s）。解决方案：
1. 先用 `--skip-phoenix-scan --skip-theme-intersect` 快速获取情绪和新闻
2. 再单独运行 `python tools/phoenix_scanner.py limitup`（通常 120s 内完成）
3. 手动整合两部分数据输出完整报告

## ⚠️ 已知问题与改进方向

### 情绪评分系统缺陷

当前情绪评分系统存在以下已知问题，详见 [references/emotion-logic-issues.md](references/emotion-logic-issues.md)：

1. **退潮期炸板条件失效**：市场暴跌时股票直接封死跌停，没有机会"炸板"，导致系统误判为"正常期"
2. **缺少涨跌比权重**：评分只看涨停/跌停数量，不考虑涨跌比（如 667 涨 vs 4490 跌）
3. **连板高度权重过大**：一个高连板股票就能拉高整个市场情绪分
4. **跌停评分没有梯度**：跌停 30 和跌停 60 的含义完全不同
5. **冰点反转条件过严**：需要"连续 2 天涨停 < 15"，实际中很少出现

**建议改进方向**：
- 增加替代确认条件（如"跌停数 > 涨停数"或"跌停数 > 50"）
- 增加涨跌比评分
- 降低连板权重
- 增加跌停评分梯度
- 放宽冰点反转条件

### 数据可靠性问题

- `xgt_data.py`（选股通 API）频繁超时（平均 103s）
- `phoenix_scanner.py` 扫描器超时后直接失败，没有降级方案
- watchlist 缺少自动失效标记机制

### AnySearch 集成进展

已实施 Phase 1（AnySearch 作为个股数据主要数据源）、Phase 2（AnySearch 作为新闻补充源）和 Phase 3（AnySearch 作为情绪数据主要数据源），详见：
- [references/anysearch-phase1-implementation.md](references/anysearch-phase1-implementation.md)
- [references/anysearch-phase2-implementation.md](references/anysearch-phase2-implementation.md)
- [references/anysearch-phase3-implementation.md](references/anysearch-phase3-implementation.md)

**整体效果**：
- 性能提升：总耗时从 127.57s 降低到 26.24s（提升 4.9 倍）
- 情绪数据：从 103.60s 降低到 5.38s（提升 19 倍）
- 数据丰富度：个股数据从 7 字段增加到 15 字段
- 可靠性：所有数据源都有降级方案

详见 [references/anysearch-phase3-implementation.md](references/anysearch-phase3-implementation.md)

---

## 📋 响应原则

- 不承诺上涨概率，不说"必涨""稳吃"之类的词
- 不在缺失核心数据时给买卖指令
- 用户若要求"直接告诉我能不能买"，改为给出"支持条件 / 反证条件 / 失效位"；若引用策略原文中的"可上车"，要标成"策略口径"
- 涉及市场情绪统计时，先声明样本池口径；如果用户给的数据口径不同，要先指出不可直接横向比较
- `emotion_state` 与 `emotion_score` 冲突时，以 `emotion_state` 为准
- 如果出现放量长阴、反包跌停、历史天量涨停等高风险特征，优先讲风险
- 如需完整规则、术语、量比区间和案例特征，读取 [references/phoenix-rules.md](references/phoenix-rules.md)

## ⚠️ 已知缺陷与注意事项

**重要**：情绪判定系统存在已知缺陷，详见 [references/emotion-system-issues.md](references/emotion-system-issues.md)。使用时需注意：

1. **退潮期炸板条件失效**：市场暴跌时股票直接封死跌停，不会"炸板"，导致系统可能误判为"正常期"
2. **评分缺少涨跌比权重**：emotion_score 不考虑涨跌家数比例，可能高估市场情绪
3. **连板高度权重过大**：单只高连板股票可拉高整体评分，不代表市场真实情绪

**处理建议**：当 emotion_state 显示"正常期"但市场实际极弱（跌停>50、涨跌比<0.2）时，应以实际数据为准，不要机械执行规则。

## 📊 输出格式规范

盘前简报必须包含以下模块（参考 [references/report-format.md](references/report-format.md)）：

1. **隔夜外围消息面**：提炼核心信号 + 情绪判断，不是简单列表
2. **本地市场情绪**：今日 vs 昨日对比表 + 变化趋势分析
3. **凤凰候选股扫描**：带关键价位、量能、优先级评级
4. **关注列表快照**：整合 watchlist 中的股票形态
5. **今日综合结论**：带观察池、题材方向、操作建议

**禁止**：直接输出脚本原始结果。必须用 LLM 对数据进行二次分析、对比、结构化输出。

---

## ⚠️ 常见问题与陷阱

### 数据格式兼容性问题

**问题**：集成新数据源时，返回的字段名与现有代码期望的字段名不匹配。

**实例**：AnySearch 返回 `max_continuous_height` 和 `broken_count`，但 `pre_market.py` 期望 `max_board_height` 和 `broken_board_count`。

**解决**：在新数据源模块中添加兼容字段映射：
```python
# 构建兼容的 market_data
market_data = {
    'limit_up_count': limit_up_count,
    'limit_down_count': limit_down_count,
    'up_count': emotion_data.get('up_count', 0),
    'down_count': emotion_data.get('down_count', 0),
    'max_board_height': max_height,  # 兼容字段
    'broken_board_count': broken_count,  # 兼容字段
    'market_temperature': market_temperature,
}
```

**教训**：集成新数据源前，先检查现有代码期望的字段名，在新模块中做好映射。

### 输出格式问题

**问题**：直接输出 `pre_market.py` 的原始结果，格式与 Kiro/Claude 的输出不一致。

**原因**：Kiro 下的 Claude 做了两层工作：
1. 运行脚本获取原始数据
2. 用 LLM 对数据进行二次分析、对比、结构化输出

**解决**：运行脚本后，必须用 LLM 对数据进行增强处理：
- 从 `data/reports/` 目录读取昨日报告，提取对比数据
- 对情绪指标做趋势分析（涨跌变化、温度变化）
- 对凤凰候选股做详细分析（关键价位、量能、优先级）
- 整合 watchlist 快照
- 输出综合结论和观察池

**参考**：`references/enhanced-output-format.md` 包含完整输出示例。

### 扫描器超时

**问题**：`python tools/phoenix_scanner.py limitup` 命令超时（120秒）。

**原因**：数据源（akshare/SinaData）响应慢，或网络不稳定。

**解决**：
1. 先运行 `pre_market.py --skip-phoenix-scan --skip-theme-intersect` 获取基础数据
2. 单独运行 `python tools/xgt_data.py emotion` 获取情绪数据
3. 单独运行 `python tools/news_data.py digest 18` 获取外围消息
4. 用 LLM 整合所有数据，生成完整报告

### GitHub 推送代理问题

**问题**：Windows 环境下 git 配置了代理（如 127.0.0.1:10808）但代理未运行，导致 `git push` 失败。

**错误**：`Failed to connect to 127.0.0.1 port 10808 after 2113 ms: Couldn't connect to server`

**解决**：在仓库级别禁用代理：
```bash
git config --local http.proxy ""
git config --local https.proxy ""
git push origin main
```

**注意**：这只影响当前仓库，不会修改全局配置。

### 时间敏感性

**注意**：数据会因运行时间不同而变化：
- **盘前（08:55）**：开盘前实时数据，包含昨日收盘对比
- **盘后（21:50）**：收盘后最终数据，可能与盘前数据差异较大

建议在盘前运行以获取最佳数据质量。

---

## 🎯 可直接触发本技能的用户表达

- "帮我筛一下过去 10 天有涨停、又像凤凰归巢的票"
- "帮我看这只票是不是凤凰归巢"
- "结合今天情绪周期判断这只票能不能做"
- "现在是退潮期还是冰点反转"
- "二连板后回调到哪里算高位金凤凰"
- "这只股量比很低能不能低吸"
- "帮我分析涨停后的洗盘结构"
- "根据这张日 K 图判断是不是腰部银凤凰"
- "结合隔夜美股和这张图判断今天能不能上车"
- "看看外围有没有利空，影响今天 A 股短线吗"

---

## ⚠️ 免责声明

1. **数据来源**：本技能仅使用公开可访问的行情数据
2. **形态研究**：本技能仅做技术形态识别和风控提示
3. **不构成投资建议**：A 股短线波动剧烈，凤凰归巢只是形态识别工具，不保证胜率
4. **任何标的进入实际交易前，请独立验证**：量比、开盘强弱、失效位、当前情绪环境
5. **数据可能因接口波动而不完整**，重要决策请二次核实

---

## 🐛 已知问题与局限

### 情绪状态判定缺陷

1. **退潮期炸板条件失效**：退潮期需要「高位股出现炸板」作为确认条件，但市场暴跌时股票直接封死跌停，没有机会「炸板」。结果：市场极弱（如 66 跌停、4490 下跌）但系统判定为「正常期」。
2. **评分缺少涨跌比权重**：评分只看涨停/跌停数量，不考虑涨跌比。667 涨 vs 4490 跌（涨跌比 0.15）的极弱市场，评分系统感知不到。
3. **连板高度权重过大**：连板≥5 给 +30 分，一只高连板股票就能拉高整个市场情绪分，不代表整体情绪。
4. **冰点反转条件过严**：需要「连续 2 天涨停 < 15」，实际市场中很少触发。
5. **跌停评分无梯度**：跌停 30 和跌停 60 都是 -30，没有区分。
6. **缺少强势期状态**：emotion_state 只有退潮期/冰点反转/正常期，没有「强势期」。

### 使用建议

- `emotion_state` 是机械判定，不代表市场实质改善或恶化，输出时需结合实际数据说明
- 当 `emotion_state` 与实际市场数据明显矛盾时，以实际数据为准，不要机械引用状态
- 报告中描述状态变化时，避免使用「转好」「转差」等价值判断词，应写「机械转换（非实质改善）」
- `xgt_data.py` API 不稳定，盘前/盘后可能超时，属已知问题

---

## 📞 相关文档

- [README.md](README.md) - 快速开始
- [CHANGELOG.md](CHANGELOG.md) - 更新日志
- [references/changelog.md](references/changelog.md) - 版本更新记录
- [REFERENCES.md](REFERENCES.md) - 参考文档索引
- [docs/DESIGN.md](docs/DESIGN.md) - 整体设计与演进
- [references/phoenix-rules.md](references/phoenix-rules.md) - 凤凰归巢核心规则
- [references/data-contract.md](references/data-contract.md) - 数据契约
- [references/theme-mapping.md](references/theme-mapping.md) - 题材词典
- [references/schedule-setup.md](references/schedule-setup.md) - 定时任务部署
- [references/emotion-logic-issues.md](references/emotion-logic-issues.md) - 情绪系统逻辑缺陷分析
- [references/anysearch-integration.md](references/anysearch-integration.md) - AnySearch 整合分析
- [references/anysearch-phase1-implementation.md](references/anysearch-phase1-implementation.md) - Phase 1 实施详情
- [references/anysearch-phase2-implementation.md](references/anysearch-phase2-implementation.md) - Phase 2 实施详情
- [references/anysearch-phase3-implementation.md](references/anysearch-phase3-implementation.md) - Phase 3 实施详情
- [references/enhanced-output-format.md](references/enhanced-output-format.md) - 增强版输出格式示例
- [references/report-format.md](references/report-format.md) - 报告格式模板
