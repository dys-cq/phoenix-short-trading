---
name: phoenix-short-trading
description: 基于"凤凰归巢"量价博弈体系与情绪周期过滤的A股短线交易分析技能。用于识别近期涨停尤其是二连板后的回调机会，按高位金凤凰、腰部银凤凰、低位火凤凰分类，并结合量比、开盘涨幅、情绪退潮、冰点反转、情绪评分、两日跌幅、振幅和失效条件给出结构化结论、参考价位、风险等级与观察建议。适合用户要求筛选潜力股、分析二连板洗盘、判断凤凰归巢、评估量比与开盘强弱、结合市场情绪做最终决策时使用。
version: 0.4.0
homepage: https://github.com/phoenix-short-trading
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
> 版本：v0.4.0
> 更新：2026-05-17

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

- `tools/data_gateway.py`：**统一行情数据网关**（akshare 优先 + SinaData 降级 + 5 分钟缓存）
- `tools/sina_data.py`：A 股 K 线 / 实时行情 / 量比（基于新浪移动端 API，覆盖沪深主板、创业板、科创板）
- `tools/xgt_data.py`：市场情绪（涨停池、跌停池、连板统计、炸板池、情绪评分）
- `tools/news_data.py`：外围消息面（16 个 RSS 源，覆盖财经/宏观/科技/中港/综合五大类，含中文 IT之家与 AI 专项媒体）
- `tools/theme_mapping.py`：题材映射（外围关键词 → A 股标的，词典见 `references/theme-mapping.md`，支持中英文混合匹配）
- `tools/phoenix_scanner.py`：凤凰候选股自动筛选器（识别二连板结构、计算回调落点、检查失效条件、按金/银/火三档分类）

本技能默认按以下优先级取数：

1. **A 股行情**：通过 `tools/data_gateway.py` 统一访问，内部按 `references/data-contract.md` 实现降级：
   - 首选 `akshare`（与 `akshare-one-mcp` 同源）：返回字段全（含真实成交额、换手率）
   - 失败/超时（默认 8 秒）→ 自动降级 `tools/sina_data.py`：稳定但成交额为估算值
   - 同会话连续失败 5 次后停用 akshare，剩余请求直接走 SinaData
2. **市场情绪**：调用 `tools/xgt_data.py`（基于选股通公开 API），获取涨停/跌停/连板等数据
3. **外围消息面**：调用 `tools/news_data.py` 获取隔夜外围摘要（可选），自动联动 `tools/theme_mapping.py` 给出 A 股题材映射
4. 所有数据均不可用时，向用户索要数据并在输出中明确标注「以下分析基于用户提供数据」
5. 字段口径、复权方式、涨跌停阈值统一遵循 [references/data-contract.md](references/data-contract.md)，禁止凭直觉假设数据格式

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
| 新浪行情 | `python tools/sina_data.py full 002181` | `from tools import SinaData` |
| 选股通情绪 | `python tools/xgt_data.py emotion` | `from tools import XgtData` |
| 外围消息 | `python tools/news_data.py digest 18` | `from tools import NewsScanner` |
| 题材映射 | `python tools/theme_mapping.py list` | `from tools import ThemeMapping` |
| 凤凰扫描器 | `python tools/phoenix_scanner.py limitup` | `from tools import PhoenixScanner` |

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
│   ├── data_gateway.py                 # 数据网关（akshare→SinaData）
│   ├── sina_data.py                    # 新浪行情
│   ├── xgt_data.py                     # 选股通情绪
│   ├── news_data.py                    # 外围消息扫描
│   ├── theme_mapping.py                # 题材映射解析器
│   └── phoenix_scanner.py              # 凤凰候选筛选器
│
├── references/                         # 规则与契约
│   ├── phoenix-rules.md                # 凤凰归巢核心规则
│   ├── data-contract.md                # 数据字段口径与降级
│   ├── theme-mapping.md                # 题材映射词典
│   └── schedule-setup.md               # 定时任务部署
│
├── docs/                               # 设计文档
│   └── DESIGN.md                       # 整体设计与演进
│
├── tests/                              # 测试
│   └── test_smoke.py                   # 烟雾测试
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

## 📋 响应原则

- 不承诺上涨概率，不说"必涨""稳吃"之类的词
- 不在缺失核心数据时给买卖指令
- 用户若要求"直接告诉我能不能买"，改为给出"支持条件 / 反证条件 / 失效位"；若引用策略原文中的"可上车"，要标成"策略口径"
- 涉及市场情绪统计时，先声明样本池口径；如果用户给的数据口径不同，要先指出不可直接横向比较
- `emotion_state` 与 `emotion_score` 冲突时，以 `emotion_state` 为准
- 如果出现放量长阴、反包跌停、历史天量涨停等高风险特征，优先讲风险
- 如需完整规则、术语、量比区间和案例特征，读取 [references/phoenix-rules.md](references/phoenix-rules.md)

---

## ⚠️ 常见问题与陷阱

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

## 📞 相关文档

- [README.md](README.md) - 快速开始
- [CHANGELOG.md](CHANGELOG.md) - 更新日志
- [REFERENCES.md](REFERENCES.md) - 参考文档索引
- [docs/DESIGN.md](docs/DESIGN.md) - 整体设计与演进
- [references/phoenix-rules.md](references/phoenix-rules.md) - 凤凰归巢核心规则
- [references/data-contract.md](references/data-contract.md) - 数据契约
- [references/theme-mapping.md](references/theme-mapping.md) - 题材词典
- [references/schedule-setup.md](references/schedule-setup.md) - 定时任务部署
