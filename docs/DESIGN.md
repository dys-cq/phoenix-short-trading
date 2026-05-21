# 凤凰归巢短线交易技能 · 设计文档

> 本文档记录 `phoenix-short-trading` 技能从初始版本到当前版本（v0.4.1）的完整演进过程、设计逻辑、功能说明与使用方法。
>
> **更新时间**：2026-05-18
> **当前能力概览**：A股短线形态识别 + 本地市场情绪 + 外围消息映射 + 凤凰候选自动筛选 + 盘前简报一键生成 + 标准 Skill 包格式 + 完整测试套件

---

## 目录

1. [项目背景与定位](#1-项目背景与定位)
2. [演进历程](#2-演进历程)
3. [整体架构](#3-整体架构)
4. [核心设计理念](#4-核心设计理念)
5. [模块详解](#5-模块详解)
6. [使用说明](#6-使用说明)
7. [触发提示词指南](#7-触发提示词指南)
8. [部署与自动化](#8-部署与自动化)
9. [数据契约与降级策略](#9-数据契约与降级策略)
10. [测试套件](#10-测试套件)
11. [实测对比与优化记录](#11-实测对比与优化记录)
12. [当前局限与未来方向](#12-当前局限与未来方向)
13. [文件清单](#13-文件清单)

---

## 1. 项目背景与定位

### 1.1 技能定位

`phoenix-short-trading` 是一个**A股短线形态分析与风控提示**技能，核心是「凤凰归巢」量价博弈体系：

- **不是**自动交易系统
- **不是**收益承诺技能
- **是**形态识别 + 情绪过滤 + 结构化风控提示

### 1.2 凤凰归巢的核心逻辑

观察对象：**近期出现过涨停（尤其是二连板）的标的**，重点研究二连板后的整理回调结构。

按回调落点分三类：

| 分类 | 回调位置 | 含义 |
|------|---------|------|
| 高位金凤凰 | 第二板高位附近 | 强洗盘，主力不愿给筹码 |
| 腰部银凤凰 | 第一板高位附近 | 中强洗盘，筹码反复换手 |
| 低位火凤凰 | 第一板实体 1/2 附近 | 常规洗盘，回踩后看二次启动 |

叠加：量比口诀 / 开盘强弱 / 情绪周期 / 失效条件

最终输出结构化结论：分类、关键价位、失效位、风险等级、策略动作、仓位上限。

### 1.3 初始版本的三大痛点

1. **数据获取不稳定**：仅依赖 `akshare-one-mcp`，eastmoney_direct 源因代理问题完全连不上，sina 源对深市股票有 `'date'` 字段解析 bug，实测 50+ 只股票约 25 只完全拉不到数据
2. **缺乏情绪面、消息面输入**：技能依赖用户手动提供市场涨跌停数、连板高度、外围新闻等
3. **没有自动筛选能力**：用户必须手工逐只股票分析

---

## 2. 演进历程

五步迭代，从"被动分析"演进到"主动扫描 + 一键简报 + 标准 Skill 包"：

### 第 0 步：初始版本（v0.1）

仅有 SKILL.md + references/，依赖 MCP 工具，调用失败率高。

### 第 1 步：本地数据兜底（v0.2）

参考用户已有项目 `多智能体量化交易（合买接口）v3.0` 的设计：
- 新增 `tools/sina_data.py`：直接调用新浪移动端 K 线 API，覆盖全 A 股
- 新增 `tools/xgt_data.py`：选股通公开 API，获取本地市场情绪（涨停池/跌停池/连板/炸板/情绪评分）

之前 MCP 失败的 29 只股票全部能拿到数据。

### 第 2 步：外围消息面 + 题材映射（v0.3）

- 新增 `tools/news_data.py`：16 个 RSS 源，五维分类（macro/tech/china/risk/positive）
- 新增 `tools/theme_mapping.py` + `references/theme-mapping.md`：外围关键词 → A股标的细粒度映射，10 主题 × 199 只标的
- 集成 ai-cast 项目中的 5 个新源（TechCrunch AI、VentureBeat AI、Hugging Face Blog、Google AI Blog、IT之家）
- 噪声过滤：电商促销、游戏发布、产品评测自动剔除

### 第 3 步：凤凰自动筛选 + 盘前简报（v0.3.1）

- 新增 `tools/phoenix_scanner.py`：从涨停池自动筛选具备「二连板后回调」结构的标的
- 新增 `pre_market.py`：整合所有工具的盘前简报主入口，输出 5 模块结构化报告
- 新增 `references/schedule-setup.md`：Windows 任务计划程序 + Linux cron 部署文档

### 第 4 步：数据网关 + 文档对齐（v0.4）

- 新增 `tools/data_gateway.py`：统一行情数据访问入口，akshare（首选）→ SinaData（降级）
- `phoenix_scanner.py` 与 `pre_market.py` 改用网关
- `data-contract.md` / `SKILL.md` 同步更新，文档与代码完全对齐
- 修复成交额估算问题：akshare 路径返回真实成交额

### 第 5 步：标准 Skill 包格式 + 测试套件（v0.4.1，当前版本）

- SKILL.md 重构为标准格式（frontmatter 含 version / homepage / metadata.openclaw）
- 新增 `README.md` / `CHANGELOG.md` / `REFERENCES.md` / `requirements.txt`
- 新增 `tests/` 目录：烟雾测试（14 项）+ 集成测试（10 项）+ 健康检查（11 项）
- 新增 `agents/openai.yaml` 补全（capabilities + example_prompts）
- 新增 `docs/DESIGN.md` 整合所有设计文档

---

## 3. 整体架构

```
┌──────────────────────────────────────────────────────────────────┐
│                  LLM 会话层（Kiro / Claude Code / OpenClaw）       │
│  - 优先调用 MCP 工具：get_hist_data / get_realtime_data / ...     │
│  - MCP 失败 → 改用 DataGateway（同源）                             │
└──────────────────────────────────────────────────────────────────┘
                              ↓
┌──────────────────────────────────────────────────────────────────┐
│                    pre_market.py（盘前简报入口）                    │
│  - 整合所有工具，输出 5 模块结构化报告                              │
└──────────────────────────────────────────────────────────────────┘
                              ↓
┌──────────────────────────────────────────────────────────────────┐
│                          tools/ 工具层                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │ DataGateway  │  │   XgtData    │  │ NewsScanner  │          │
│  │   (网关)     │  │  (情绪面)    │  │  (消息面)    │          │
│  └──────┬───────┘  └──────────────┘  └──────────────┘          │
│         │                                                       │
│  ┌──────┴────────────┐   ┌──────────────┐  ┌──────────────┐    │
│  │  akshare（首选）  │   │ ThemeMapping │  │PhoenixScanner│    │
│  │  SinaData（降级） │   │  (题材映射)  │  │ (凤凰筛选器) │    │
│  └───────────────────┘   └──────────────┘  └──────────────┘    │
└──────────────────────────────────────────────────────────────────┘
                              ↓
┌──────────────────────────────────────────────────────────────────┐
│                   references/ 规则与契约                          │
│  phoenix-rules.md / data-contract.md / theme-mapping.md         │
│  schedule-setup.md                                               │
└──────────────────────────────────────────────────────────────────┘
```

### 盘前简报数据流

```
1. NewsScanner.get_overnight_digest()
   → 16 个 RSS 源拉取 → 噪声过滤 → 五维情绪分类
   → ThemeMapping 自动联动 A股题材

2. XgtData.get_emotion_score()
   → 选股通公开 API（涨停池/跌停池/连板/炸板）
   → 按 phoenix-rules.md 计算 emotion_state + emotion_score

3. PhoenixScanner.scan_from_limit_up()
   → 从涨停池过滤（剔除ST、北交所、高板）
   → DataGateway.get_kline() 逐只拉 K 线
   → 识别二连板结构、计算回调落点、检查失效条件
   → 按金/银/火三档分类

4. 题材∩凤凰交集
   → 对命中的题材股做形态初筛
   → 输出同时具备题材热点 + 凤凰结构的标的

5. 整合输出 → markdown 简报（data/reports/YYYY-MM-DD.md）
```

### 两类股票池的区别

| 池子 | 来源 | 是否实时拉取 | 用在哪里 |
|------|------|-------------|---------|
| **涨停股池** | 选股通公开 API | ✅ 每次实时拉 | 模块 2 情绪评分、模块 3 凤凰扫描 |
| **关注列表** | 用户本地 `watchlist.txt` | ❌ 读本地文件 | 仅模块 4 关注列表快照 |

`watchlist.example.txt` 只是关注列表的示例文件，不是涨停池。没有 watchlist 文件时，模块 1/2/3/5 照常工作，模块 4 自动跳过。

---

## 4. 核心设计理念

### 4.1 多源降级，优先权威源

行情数据按优先级链路：
1. **MCP 工具**（LLM 会话场景）
2. **akshare 库**（脚本场景，与 MCP 同源，字段更全：含真实成交额、换手率）
3. **SinaData 本地工具**（降级，覆盖全 A 股）
4. **用户提供数据**（最终兜底）

每一层都有明确的失败信号和降级条件，不会因为单点故障导致全链路失败。

### 4.2 规则优先级硬编码，避免主观博弈

凤凰归巢有明确的优先级链：
```
emotion_state > emotion_score > phoenix_pattern
```

退潮期 + 高分 → **不允许**操作高位金凤凰（emotion_state 一票否决）。

### 4.3 噪声过滤，保护情绪信号

外围消息天然有大量噪声（电商促销、游戏发布、产品评测）。设计了双层防护：

1. **NOISE_PATTERNS**：硬规则过滤（标题以《开头、含"京东/618/红包/秒杀"等关键词）
2. **题材联动豁免**：噪声新闻仍可参与题材映射（题材词典关键词更精准，不会误杀）

### 4.4 中英文混合关键词匹配

- 长度 ≤4 的英文缩写（AI/CPI/GDP/Fed）走 `\b` 单词边界匹配
- 中文关键词走 substring 匹配（`\b` 不识别中文字符边界）
- 这样既能精准识别 "Maisy Ho" 不命中 "AI"，又能让中文文本正常匹配

### 4.5 题材∩凤凰交集，把信息面与形态面打通

只看形态：可能错过题材发酵；只看消息：可能追到没形态支撑的伪龙头。
**两者交集**：同时满足"题材热度"+"凤凰结构"，胜率显著高于任一单一维度。

### 4.6 文档与代码强一致

`data-contract.md` 是契约，所有代码必须遵守。本次迭代发现的不一致问题（pre_market.py 直接用 SinaData 但文档说"MCP 优先"），最终通过新增 `data_gateway.py` 让代码反过来对齐文档。

### 4.7 标准 Skill 包格式，便于跨平台部署

参考 `crayfish-finance-scanner` 的标准格式，技能包含：
- `SKILL.md`：标准 frontmatter（name / description / version / metadata.openclaw）
- `README.md`：快速上手
- `CHANGELOG.md`：版本记录
- `REFERENCES.md`：参考文档索引
- `requirements.txt`：依赖声明
- `tests/`：测试套件（烟雾 + 集成 + 健康检查）

这使得技能可以在 Claude Code / OpenClaw / Codex 等平台上标准化部署和触发。

---

## 5. 模块详解

### 5.1 `tools/data_gateway.py` — 数据网关层

**用途**：统一行情数据访问入口，封装降级链路。

**核心方法**：

| 方法 | 作用 |
|------|------|
| `get_kline(code, days)` | 获取历史 K 线，akshare → SinaData → None |
| `get_realtime(code)` | 实时行情 |
| `get_full_quote(code)` | 完整行情（含量比、开盘涨幅） |
| `status()` | 查看网关状态（last_source / akshare_failures 等）|

**关键参数**：
- `prefer_akshare=True`：是否优先 akshare
- `akshare_timeout=8`：akshare 调用超时（秒）
- `cache_ttl=300`：缓存有效期（5分钟）
- `retry_akshare_in_session=5`：连续失败 N 次后整体停用

**返回字段**（与 SinaData 兼容）：
```python
{
    "day": "2026-05-15",
    "open": 17.70, "high": 19.69, "low": 17.48, "close": 19.69,
    "volume": 100911693,
    "amount": 1945482000,     # akshare 路径为真实值
    "amount_note": "real",    # "real" 或 "estimated"
    "turnover": 8.89          # 仅 akshare 路径有值
}
```

---

### 5.2 `tools/sina_data.py` — 新浪行情数据

**用途**：本地 A 股行情获取，作为网关的降级路径。

**核心方法**：
- `get_kline(code, days)`：日 K 线（历史成交额为估算值）
- `get_realtime(code)`：单只实时（含真实成交额 fields[9]）
- `get_full_quote(code)`：完整行情（含量比 + 开盘涨幅）
- `calc_volume_ratio(code)`：策略口径量比（今日成交量 / 前5日均量）

---

### 5.3 `tools/xgt_data.py` — 选股通情绪数据

**用途**：本地市场情绪获取，是情绪周期模块的核心数据来源。

**数据来源**：选股通公开 API（`flash-api.xuangubao.com.cn`），无需 token，实时更新。

**核心方法**：

| 方法 | 用途 |
|------|------|
| `get_market_overview()` | 涨/跌家数、涨停/跌停数、市场温度 |
| `get_limit_up()` | 涨停池（含连板天数、封板时间、炸板次数、量比、涨停原因）|
| `get_limit_down()` | 跌停池 |
| `get_continuous_limit_up()` | 连板分布统计 |
| `get_broken_boards()` | 炸板池 |
| `get_emotion_score()` | **凤凰归巢口径情绪评分**（核心）|

**`get_emotion_score()` 输出**：
```python
{
    "emotion_state": "退潮期",   # 退潮期 / 冰点 / 正常期 / 强势周期
    "emotion_score": 30,
    "score_detail": ["涨停72>50: +30", "跌停43>20: -30", "连板高度11>=5: +30"],
    "risk_level": "高",
    "allowed_patterns": ["低位火凤凰"],
    "position_limit": "30%",
    "market_data": { ... },
    "board_distribution": {11: 1, 9: 1, ...}
}
```

**选择选股通的原因**：

| 数据源 | 涨停池 | 连板天数 | 炸板次数 | 量比 | 需要 token | 稳定性 |
|--------|--------|---------|---------|------|-----------|--------|
| **选股通** | ✅ | ✅ | ✅ | ✅ | ❌ | 高 |
| tushare | ✅ | ❌ | ❌ | ❌ | ✅ | 高 |
| akshare | ✅ | ❌ | ❌ | ❌ | ❌ | 中 |
| 东方财富 | ✅ | ❌ | ❌ | ❌ | ❌ | 低（代理问题）|

连板天数和炸板次数是凤凰归巢情绪周期判断的核心输入，选股通是唯一免费且稳定提供这两个字段的数据源。

---

### 5.4 `tools/news_data.py` — 外围消息扫描

**用途**：抓取国际财经/AI/中文媒体 RSS，五维情绪分类，自动联动题材映射。

**16 个数据源**：

| 分类 | 优先级 | 源 |
|------|-------|-----|
| finance | 1 | Bloomberg, CNBC |
| finance | 2 | MarketWatch, Yahoo Finance, FT |
| finance | 3 | Investing.com, Seeking Alpha |
| macro | 1 | Federal Reserve |
| tech | 1 | TechCrunch AI, VentureBeat AI |
| tech | 2 | Hugging Face Blog, Google AI Blog |
| china | 2 | SCMP Business, IT之家 |
| general | 3 | BBC Business, NPR Business |

**核心方法**：

| 方法 | 作用 |
|------|------|
| `scan_source(source, limit)` | 单源扫描 |
| `scan_all(category, max_priority)` | 多源汇总 |
| `search_keywords(keywords)` | 关键词搜索 |
| `get_overnight_digest(hours, with_themes)` | **隔夜摘要 + 题材联动**（核心）|

**噪声过滤**（NOISE_PATTERNS）：
- 标题以《开头（游戏/影视）
- 含"京东/淘宝/618/红包/秒杀/促销/优惠券/Steam/PlayStation/手游/影视/开箱/评测/预售/到手价"等
- 命中即跳过五维情绪分类，但仍可参与题材联动

---

### 5.5 `tools/theme_mapping.py` — 题材映射

**用途**：解析 `references/theme-mapping.md` 词典，把外围关键词映射到 A 股具体标的。

**当前词典：10 主题 × 199 只标的**：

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

**核心方法**：
- `match_news(text)`：根据新闻文本匹配命中的题材
- `lookup_by_keyword(keyword)`：按关键词查表
- `themes()`：列出所有主题

---

### 5.6 `tools/phoenix_scanner.py` — 凤凰候选自动筛选

**用途**：批量扫描股票池，自动识别二连板结构、计算回调落点、按金/银/火分类。

**核心方法**：
- `analyze_single(code, name, days)`：单只分析
- `scan_codes(codes)`：批量分析自定义清单
- `scan_from_limit_up()`：**从今日涨停池自动筛选**（核心）
- `filter_valid(candidates)`：按分类整理

**失效判定（来自 phoenix-rules.md）**：
1. 单日振幅 > 15%
2. 二板后累计跌幅 < -15%
3. 出现跌停/长阴（单日跌幅 < -9.7%）
4. 长阴反包二板

---

### 5.7 `pre_market.py` — 盘前简报主入口

**5 个模块**：
1. **隔夜外围消息面** + 📌 题材联动
2. **本地市场情绪**（emotion_state + emotion_score + 连板分布）
3. **凤凰候选股扫描**（自动从涨停池挖掘）
4. **关注列表快照**（用户自定义 watchlist，可选）
5. **题材∩凤凰初筛**（重点：题材热点 + 凤凰结构交集）

**命令行**：
```bash
python pre_market.py                                    # 默认完整简报
python pre_market.py --watchlist watchlist.txt         # 加关注列表
python pre_market.py --skip-phoenix-scan               # 跳过涨停池扫描（快）
python pre_market.py --skip-theme-intersect            # 跳过题材∩凤凰初筛
python pre_market.py --no-save                         # 不保存文件
python pre_market.py --quiet                           # 不打印到终端
python pre_market.py --hours 12                        # 缩短时间窗口
```

---

## 6. 使用说明

### 6.1 快速开始

```bash
# 1. 安装依赖
pip install requests feedparser akshare

# 2. 跑一次完整简报
python pre_market.py

# 报告自动保存到 data/reports/YYYY-MM-DD.md
```

### 6.2 三种使用场景

**场景 A：盘前完整简报（推荐）**
```bash
python pre_market.py --watchlist watchlist.txt
```
输出：5 模块完整报告，约 3-8 分钟。适合每个交易日 8:30 自动跑。

**场景 B：单只股票快速分析（LLM 会话中）**
```
帮我看 002181 是不是凤凰归巢
```
LLM 会自动调 MCP 工具或 DataGateway 获取数据，按 7 步规则输出结构化结论。

**场景 C：题材联动快速查询**
```bash
python tools/theme_mapping.py lookup NVIDIA
python tools/theme_mapping.py match "NVIDIA Q3 earnings beat estimates"
```

### 6.3 关注列表配置

`watchlist.txt` 格式（复制 `watchlist.example.txt` 修改）：
```
# 注释行
代码,名称
603390,通达电气
002181,粤传媒
```

**注意**：watchlist 是可选的，只用于模块 4（关注列表快照）。没有 watchlist 时，模块 1/2/3/5 照常工作。

### 6.4 各工具命令行入口

| 工具 | 命令 |
|------|------|
| 数据网关 | `python tools/data_gateway.py kline 002181 30` |
| 新浪行情 | `python tools/sina_data.py full 002181` |
| 选股通情绪 | `python tools/xgt_data.py emotion` |
| 外围消息 | `python tools/news_data.py digest 18` |
| 题材映射 | `python tools/theme_mapping.py list` |
| 凤凰扫描器 | `python tools/phoenix_scanner.py limitup` |

### 6.5 Python API 示例

```python
from tools import DataGateway, XgtData, NewsScanner, ThemeMapping
from tools.phoenix_scanner import PhoenixScanner

gw = DataGateway()
bars = gw.get_kline("002181", days=30)
print(gw.last_source)  # 'akshare' / 'sina' / 'cache' / 'failed'

xgt = XgtData()
emotion = xgt.get_emotion_score()
print(emotion["emotion_state"])  # "退潮期" / "强势周期" / ...

ns = NewsScanner()
digest = ns.get_overnight_digest(hours=18)
for theme in digest["themes"]:
    print(f"{theme['theme']}: {len(theme['stocks'])}只标的")

tm = ThemeMapping()
hits = tm.match_news("NVIDIA earnings beat")

ps = PhoenixScanner(gateway=gw, xgt=xgt)
candidates = ps.scan_from_limit_up()
groups = ps.filter_valid(candidates)
print(f"金凤凰: {len(groups['高位金凤凰'])}只")
```

---

## 7. 触发提示词指南

### 7.1 各平台触发机制

**Claude Code（Anthropic Agent Skills）**

把 `phoenix-short-trading/` 目录放到 `.claude/skills/` 下，Claude Code 启动时自动读取 `SKILL.md` 的 frontmatter。

```
# 隐式触发（推荐）
帮我看 002181 是不是凤凰归巢

# 显式触发
使用 phoenix-short-trading 技能分析 002181
```

**OpenClaw**

```
# $skill-name 显式调用
$phoenix-short-trading 帮我看 002181 这只票

# /skill-name 命令式调用
/phoenix-short-trading 分析 002181 是不是凤凰归巢
```

**Codex CLI**

```bash
# 把 SKILL.md 当 system prompt
codex --instructions SKILL.md "帮我看 002181 是不是凤凰归巢"

# 或直接跑 Python 脚本
python tools/phoenix_scanner.py single 002181
python pre_market.py
```

### 7.2 按场景分类的提示词模板

**单只股票分析**
```
帮我看 [代码] 是不是凤凰归巢
分析 002181，按"凤凰归巢"体系输出：分类、关键价位、失效位、风险等级
```

**批量筛选**
```
帮我筛一下过去 10 天涨停过、又像凤凰归巢的票
从今天涨停池里挖凤凰候选，按金/银/火三档输出
```

**盘前简报**
```
帮我跑一次完整的盘前简报
跑 pre_market.py，输出今天的盘前研究报告
```

**情绪环境判断**
```
现在 A 股是退潮期还是冰点反转？
当前的 emotion_state 和 emotion_score 是多少？仓位上限是多少？
```

**题材联动查询**
```
看看外围隔夜有没有利空，影响今天 A 股短线吗？
NVIDIA 财报临近，A 股算力链有哪些标的可以盯？
特朗普关税最新动态，对应 A 股哪些题材？
```

### 7.3 最稳妥的万能模板

```
请用 phoenix-short-trading 技能（凤凰归巢短线交易），帮我分析 [对象]，
按 SKILL.md §7 的结构化输出格式给结论：分类、情绪环境、关键价位、失效位、风险等级、策略动作。
```

### 7.4 验证触发是否成功

✅ **触发成功**：输出包含「结论：符合 / 勉强符合 / 不符合 凤凰归巢」、emotion_state 字段、三分类（金凤/银凤/火凤）、失效位、仓位上限

❌ **未触发**：输出泛泛的"建议谨慎"，没有用三分类，不引用 references

如果触发失败，加一句 `请使用 phoenix-short-trading 技能` 一般就能强制激活。

### 7.5 关键触发词

| 关键词 | 作用 |
|--------|------|
| **"凤凰归巢"** | 最强信号，技能名称的中文核心 |
| **"二连板回调"** | 技能核心场景 |
| **"高位金凤凰 / 腰部银凤凰 / 低位火凤凰"** | 三个分类名 |
| **"emotion_state / emotion_score"** | 情绪模块字段名 |
| **"退潮期 / 冰点反转 / 强势周期"** | 情绪状态名 |
| **"盘前简报"** | 触发完整流程 |
| **"涨停池筛选"** | 触发 phoenix_scanner |
| **"题材联动"** | 触发 theme_mapping |

---

## 8. 部署与自动化

### 8.1 Windows 任务计划程序

```powershell
schtasks /Create /TN "凤凰归巢盘前简报" `
  /TR "python E:\Quant-Investment\phoenix-short-trading\pre_market.py --watchlist watchlist.txt" `
  /SC WEEKLY /D MON,TUE,WED,THU,FRI /ST 08:30 /F
```

### 8.2 Linux/macOS cron

```cron
30 8 * * 1-5 cd /path/to/phoenix && python pre_market.py --watchlist watchlist.txt >> data/reports/cron.log 2>&1
```

### 8.3 详细部署说明

见 `references/schedule-setup.md`，包含：图形界面方式、命令行方式、节假日跳过策略、性能参考、命令行选项汇总。

---

## 9. 数据契约与降级策略

### 9.1 行情数据降级链路

```
LLM 会话                Python 脚本
    ↓                       ↓
MCP 工具                DataGateway
(get_hist_data)         (统一入口)
    ↓ 失败                  ↓
DataGateway     ←——————————┤
    ↓                       ↓
akshare（首选）        akshare（首选）
    ↓ 失败/超时(8s)         ↓
SinaData（降级）       SinaData（降级）
    ↓ 失败                  ↓
None                   None
    ↓                       ↓
    └─── 用户提供数据 ─────┘
```

### 9.2 网关降级阈值

- 单次调用超时：8 秒
- 同会话连续失败：5 次后整体停用 akshare
- 缓存 TTL：5 分钟

### 9.3 K 线字段口径

| 字段 | 含义 | 用途 |
|------|------|------|
| `day` | 交易日 | 二连板、回调日定位 |
| `open` | 开盘价 | 跳空缺口、开盘强弱 |
| `high` | 最高价 | 二板高位、首板高位、振幅 |
| `low` | 最低价 | 振幅、回踩落点、失效位 |
| `close` | 收盘价 | 涨跌停判定、实体 1/2 |
| `volume` | 成交量（手） | 量比、缩量/放量 |
| `amount` | 成交额（元） | 大单博弈观察 |
| `amount_note` | 成交额来源 | "real"（真实）/ "estimated"（估算）|
| `turnover` | 换手率（%） | 仅 akshare 路径有值 |

### 9.4 涨跌停阈值

| 板块 | 涨停阈值 | 跌停阈值 |
|------|---------|---------|
| 沪深主板 | ≥ 9.8% | ≤ -9.8% |
| 创业板 / 科创板 | ≥ 19.8% | ≤ -19.8% |
| ST 类 | ≥ 4.9% | ≤ -4.9% |

---

## 10. 测试套件

### 10.1 测试文件结构

```
tests/
├── __init__.py
├── test_smoke.py        # 烟雾测试（不需要网络，14 项）
├── test_integration.py  # 集成测试（需要网络，10 项）
├── health_check.py      # 综合健康检查（11 项）
└── run_all.py           # 统一测试入口
```

### 10.2 运行方式

```bash
python tests/run_all.py            # 完整测试（烟雾 + 集成）
python tests/test_smoke.py         # 仅烟雾测试（无需网络，~5 秒）
python tests/test_integration.py   # 仅集成测试（需要网络，~30 秒）
python tests/health_check.py       # 综合健康检查（~10 秒）
```

### 10.3 测试覆盖范围

**烟雾测试（test_smoke.py）**：

| 分组 | 测试项 |
|------|--------|
| Skill 包结构 | SKILL.md frontmatter 合法、必备文件存在、references 含 H1、CHANGELOG 格式 |
| 工具模块可导入 | tools 包导出完整、DataGateway 初始化、SinaData 代码转换、NewsScanner 源配置、PhoenixScanner 初始化 |
| 业务逻辑 | 题材词典加载、中英文关键词匹配、噪声过滤识别、凤凰五维关键词完整 |
| 主入口脚本 | pre_market.py 可加载 |

**集成测试（test_integration.py）**：

| 分组 | 测试项 |
|------|--------|
| 行情数据 | SinaData 拉 K 线、DataGateway 拉 K 线（含 amount_note 验证）、缓存有效 |
| 市场情绪 | 选股通情绪评分、选股通涨停池 |
| 外围消息 | NewsScanner 单源、NewsScanner 隔夜摘要（含五维分类验证）|
| 凤凰扫描 | PhoenixScanner 单只、PhoenixScanner 批量 |
| 主入口脚本 | pre_market.py 轻量运行（120 秒内完成）|

### 10.4 最新测试结果（2026-05-18）

```
烟雾测试：  14/14 ✅
集成测试：  10/10 ✅
健康检查：  11/11 ✅
完整简报：  ✅（7 分 8 秒，5 模块全部正常）
总计：      35/35 ✅
```

---

## 11. 实测对比与优化记录

### 11.1 数据获取成功率

| 版本 | 测试样本 | 成功 | 失败 |
|------|---------|------|------|
| v0.1（仅 MCP） | 50 只 | 25 (50%) | 25 (50%) |
| v0.2（+SinaData） | 50 只 | 50 (100%) | 0 |
| v0.4（+网关 akshare 优先） | 52 只 | 52 (100%) | 0（含 3 只 akshare 超时自动降级）|

### 11.2 成交额精度

| 路径 | 5/15 粤传媒成交额 | 误差 |
|------|-----------------|------|
| SinaData 估算 | 18.81 亿 | -3.4% |
| akshare 真实 | **19.45 亿** | 0%（基准）|

### 11.3 外围消息覆盖

| 版本 | RSS 源数 | 24h 新闻数 | 噪声过滤 |
|------|---------|-----------|---------| 
| v0.3 初始 | 11 | 54 条 | 0 |
| v0.3 + ai-cast 5 源 | 16 | 77 条 (+43%) | 0 |
| v0.3 + 噪声过滤 | 16 | 77 条 | 6 条（电商/游戏）|
| v0.4.1 当前 | 16 | 81 条 | 8 条 |

### 11.4 题材映射覆盖

| 版本 | 主题数 | 标的数 | 中文关键词 |
|------|-------|--------|-----------|
| v0.3 初始 | 8 | 164 只 | 否 |
| v0.4 当前 | **10** | **199 只** | 是（IT之家中文新闻可触发）|

### 11.5 完整盘前简报实测（2026-05-18）

- 时间：7 分 8 秒
- 外围新闻：81 条，噪声过滤 8 条
- 题材联动：8 个主题命中（NVIDIA / 黄金 / 美联储 / Apple / 关税 / 新能源车 / OPEC / Tesla）
- 凤凰候选扫描：52 只 → 5 只有效（2 金凤+3 银凤）+ 1 失效
- 题材∩凤凰交集：1 只（跨境通，特朗普关税题材）
- 本地情绪：退潮期（emotion_score 30，仓位上限 30%）

**最终决策建议**：环境是退潮期，规则只允许低位火凤凰，本次扫描 0 只低位火凤凰 → **空仓观察**。

---

## 12. 当前局限与未来方向

### 12.1 已知局限

1. **akshare 实时行情接口未启用**：`stock_zh_a_spot_em` 需要拉全市场 4000+ 只股票，性能差，目前实时行情仍走 SinaData
2. **MCP 工具实测可用性低**：网络环境对 eastmoney 系列接口连接不稳定，目前主要靠 akshare 的新浪源
3. **题材词典需手动维护**：新主题、新个股需要手工添加到 `theme-mapping.md`
4. **不判断节假日**：`pre_market.py` 在节假日跑会拿不到当日数据，需要人工跳过
5. **没有缓存持久化**：每次重启脚本都要重新拉数据
6. **关注列表中部分股票"数据不足"**：个别股票（如 300308 中际旭创、600547 山东黄金）偶尔返回空数据，原因待排查

### 12.2 待做优化（按优先级）

| 优先级 | 项目 | 描述 |
|-------|------|------|
| 高 | 节假日判断 | `pre_market.py` 启动时自动判断是否交易日 |
| 中 | 缓存持久化 | 用 SQLite 或 JSON 缓存 K 线，重启可复用 |
| 中 | 复盘模式 | `post_market.py`：收盘后生成次日观察池更新 |
| 中 | 个股深度分析 | 单只股票走完整 7 步规则 + 关键 K 线图（matplotlib）|
| 低 | Kiro Hook 集成 | 打开项目时自动跑简报 |
| 低 | tushare 接入 | 作为第三降级路径（需 token）|
| 低 | 关注列表数据不足 bug 排查 | 个别 30/60 开头股票偶尔失败 |

### 12.3 未集成（明确不做）

来自 `crayfish-finance-scanner` 项目的以下模块**不集成**：
- 社交媒体监控（Twitter/LinkedIn/Truth Social）— 反爬不稳定
- 投行研报抓取 — 多数需要付费订阅
- 翻译服务 — 由 LLM 自行处理英文新闻
- 截图功能 — 凤凰归巢以文本结论为主

---

## 13. 文件清单

### 13.1 项目结构

```
phoenix-short-trading/
├── SKILL.md                            # 技能入口（标准 frontmatter）
├── README.md                           # 快速开始
├── CHANGELOG.md                        # 更新日志（v0.1 → v0.4.1）
├── REFERENCES.md                       # 参考文档索引
├── requirements.txt                    # Python 依赖
├── pre_market.py                       # 盘前简报主入口
├── watchlist.example.txt               # 关注列表示例
│
├── tools/                              # 工具层
│   ├── __init__.py                     # 导出 7 个核心模块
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
│   ├── theme-mapping.md                # 题材映射词典（10主题×199只）
│   └── schedule-setup.md               # 定时任务部署
│
├── tests/                              # 测试套件
│   ├── __init__.py
│   ├── test_smoke.py                   # 烟雾测试（14 项，无需网络）
│   ├── test_integration.py             # 集成测试（10 项，需要网络）
│   ├── health_check.py                 # 综合健康检查（11 项）
│   └── run_all.py                      # 统一测试入口
│
├── docs/
│   └── DESIGN.md                       # 本文档
│
├── agents/
│   └── openai.yaml                     # 智能体配置（含 capabilities + example_prompts）
│
├── data/                               # 自动生成
│   └── reports/                        # 简报存档（YYYY-MM-DD.md）
│
└── .kiro/
    └── settings/
        └── mcp.json                    # MCP 配置（akshare-one-mcp）
```

### 13.2 引用关系

- `SKILL.md` → 引用 `references/phoenix-rules.md`、`references/data-contract.md`
- `pre_market.py` → 引用 `tools/*`
- `tools/phoenix_scanner.py` → 依赖 `tools/data_gateway.py`、`tools/xgt_data.py`
- `tools/news_data.py` → 依赖 `tools/theme_mapping.py`
- `tools/data_gateway.py` → 依赖 `tools/sina_data.py`、`akshare`（可选）
- `tools/theme_mapping.py` → 解析 `references/theme-mapping.md`
- `tests/*` → 依赖 `tools/*`、`SKILL.md`、`references/*`

### 13.3 依赖

```bash
# 必装
pip install requests feedparser

# 强烈推荐（解锁真实成交额 + 换手率）
pip install akshare
```

---

## 附录 A：版本演进时间线

```
2026-05-18
├── v0.4.1  标准 Skill 包格式 + 测试套件
│         ├── SKILL.md 重构为标准格式（frontmatter 含 version/homepage/metadata.openclaw）
│         ├── 新增 README.md / CHANGELOG.md / REFERENCES.md / requirements.txt
│         ├── 新增 tests/（烟雾 14 项 + 集成 10 项 + 健康检查 11 项）
│         ├── 新增 agents/openai.yaml 补全（capabilities + example_prompts）
│         └── 整合 docs/DESIGN.md（含触发提示词指南、涨停数据来源说明）
│
2026-05-17
├── v0.4    数据网关 + 文档对齐
│         ├── 新增 tools/data_gateway.py（akshare→SinaData 降级）
│         ├── phoenix_scanner.py、pre_market.py 改用网关
│         ├── data-contract.md 重写工具映射、降级表
│         └── 修复成交额估算问题（akshare 路径返回真实值）
│
├── v0.3.3  噪声过滤
│         ├── 新增 NOISE_PATTERNS（电商/游戏/评测过滤）
│         └── 去掉 china 分类的 "人民币" 关键词（避免汇率换算误触）
│
├── v0.3.2  ai-cast 集成
│         ├── 新增 5 个 RSS 源（TechCrunch AI、VentureBeat AI、
│         │   Hugging Face Blog、Google AI Blog、IT之家）
│         ├── 题材词典增加中文关键词（华为、问界、特斯拉、英伟达等）
│         ├── 新增 2 个主题（国产大模型、国内新能源车）
│         ├── 修复 _kw_match 中文边界匹配 bug
│         └── 总计 10 主题 × 199 只标的
│
├── v0.3.1  凤凰扫描 + 盘前简报
│         ├── 新增 tools/phoenix_scanner.py
│         ├── 新增 pre_market.py（5 模块结构化报告）
│         └── 新增 references/schedule-setup.md
│
├── v0.3    外围消息 + 题材映射
│         ├── 新增 tools/news_data.py（11 个 RSS 源）
│         ├── 新增 tools/theme_mapping.py + theme-mapping.md
│         └── 新增 SKILL.md §5.5 外围消息辅助
│
├── v0.2    本地数据兜底
│         ├── 新增 tools/sina_data.py（解决 MCP sina 源对深市股票 bug）
│         └── 新增 tools/xgt_data.py（选股通情绪数据）
│
└── v0.1    初始版本
          ├── SKILL.md + references/phoenix-rules.md
          └── 仅依赖 akshare-one-mcp（实测失败率 50%）
```

---

## 附录 B：关键设计决策记录

| 决策 | 版本 | 理由 |
|------|------|------|
| 用新浪移动端 API 兜底 | v0.2 | MCP 的 sina 源对深市股票有 bug，移动端 API 稳定 |
| 选股通作为情绪数据源 | v0.2 | 唯一免费且稳定提供连板天数+炸板次数的数据源 |
| 题材词典放 `references/theme-mapping.md` | v0.3 | 人类可读，便于手动维护；同时设计了解析器读取 |
| 题材采用细粒度（具体股票） | v0.3 | 直接给出标的，省去 LLM 转换 |
| 噪声新闻仍可参与题材联动 | v0.3.3 | 题材词典关键词够精准，不需要二次过滤 |
| 长度 ≤4 英文缩写走 `\b` 单词边界 | v0.3 | 避免 "Maisy Ho" 误命中 "AI" |
| 中文关键词不走 `\b` 边界 | v0.3.2 | Python `\b` 不识别中文字符边界，会漏匹配 |
| 失败 5 次后停用 akshare | v0.4 | 避免对每只股票都试一次 akshare（每次至少 1-2 秒）|
| 实时行情不走 akshare | v0.4 | `stock_zh_a_spot_em` 拉全市场，性能差且不稳定 |
| pre_market 超时改 5→8 秒 | v0.4 | 5 秒太严格，3 只股票超时；8 秒平衡稳定性与速度 |
| 标准 Skill 包格式 | v0.4.1 | 参考 crayfish-finance-scanner，便于跨平台部署和触发 |
| 测试套件分三层 | v0.4.1 | 烟雾（无网络）+ 集成（有网络）+ 健康检查（快速验证）|

---

**文档结束**

如需更详细的某个模块说明，请查看对应文件的 docstring 与命令行 `--help`。
