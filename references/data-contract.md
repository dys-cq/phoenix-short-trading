# 行情数据契约（akshare-one-mcp + 本地工具）

凤凰归巢技能默认通过 `tools/data_gateway.py` 网关访问行情数据，网关内部按降级链路实现：**akshare（首选）→ SinaData（降级）**。本文件统一字段、口径、时区与调用约定，避免规则在不同数据源下输出不一致结论。

> 关于 `akshare-one-mcp`：MCP 服务器底层就是 `akshare` 库的封装。当 LLM 在会话中需要数据时，应优先调用 MCP 工具（`get_hist_data` 等）；当通过 Python 脚本（如 `pre_market.py`）批量处理时，直接调用 `DataGateway`，等价于 MCP 内部行为。

## 1. 工具映射

### 1.1 数据网关（首选，统一入口）

| 凤凰归巢需要的数据 | 网关方法 | 内部路径 |
| --- | --- | --- |
| 近 15-30 个交易日日线 OHLCV | `DataGateway.get_kline(code, days)` | akshare → SinaData |
| 当日实时价、量、开盘涨幅 | `DataGateway.get_realtime(code)` | SinaData（akshare 实时接口需拉全市场，性能差） |
| 完整行情（含量比+开盘涨幅） | `DataGateway.get_full_quote(code)` | get_realtime + 量比计算 |

网关参数（`tools/data_gateway.py`）：
- `prefer_akshare=True`（默认）：优先 akshare
- `akshare_timeout=8`（秒）：超过即降级
- `cache_ttl=300`（秒）：5 分钟内同标的同参数复用结果
- `retry_akshare_in_session=5`：同会话连续失败 N 次后整体停用 akshare

### 1.2 MCP 工具（LLM 会话场景）

LLM 在 Kiro 会话中分析股票时，应优先调用 MCP 工具。MCP 失败时降级到 LLM 直接通过 `DataGateway` 取数（实现路径与 MCP 一致）。

| 凤凰归巢需要的数据 | MCP 工具 | 等价网关方法 |
| --- | --- | --- |
| 历史 K 线 | `get_hist_data` | `DataGateway.get_kline()` |
| 实时盘口 | `get_realtime_data` | `DataGateway.get_realtime()` |
| 最近一个有效交易日 | `get_time_info` | (脚本中直接用 `datetime.now`) |
| 个股相关公告或异动新闻 | `get_news_data` | (无等价；仅作辅助) |
| 关键财务指标 | `get_financial_metrics` | (无等价；仅在用户主动询问时使用) |

未列出的 MCP 工具（如 `get_balance_sheet` `get_inner_trade_data` 等）默认不调用。

### 1.3 直接工具（不经网关）

| 凤凰归巢需要的数据 | 调用工具 | 说明 |
| --- | --- | --- |
| 涨停池 / 跌停池 / 连板统计 / 炸板池 | `tools/xgt_data.py` `XgtData` | 选股通公开 API，本地情绪面核心数据 |
| 外围消息面（境外 RSS） | `tools/news_data.py` `NewsScanner` | Bloomberg/CNBC/Federal Reserve 等，详见第 7 节 |
| 题材映射（外围关键词 → A股标的） | `tools/theme_mapping.py` `ThemeMapping` | 基于 `references/theme-mapping.md` 词典，详见第 7.6 节 |
| 凤凰候选自动筛选 | `tools/phoenix_scanner.py` `PhoenixScanner` | 内部走 `DataGateway`，用于批量扫描涨停池 |

## 2. 字段口径

### 2.1 历史 K 线（`get_hist_data`）

调用约定：

- `period`：默认 `daily`
- `adjust`：默认 `qfq`（前复权），统一全策略口径
- `start_date` / `end_date`：`YYYYMMDD`，时区 `Asia/Shanghai`
- 取数长度：默认 30 个交易日，至少不少于 20

返回字段统一映射：

| 字段 | 含义 | 在策略中的用途 |
| --- | --- | --- |
| `date`（或 `day`） | 交易日 | 二连板、回调日定位 |
| `open` | 开盘价 | 跳空缺口、开盘强弱 |
| `high` | 最高价 | 二板高位、首板高位、振幅 |
| `low` | 最低价 | 振幅、回踩落点、失效位 |
| `close` | 收盘价 | 涨跌停判定、实体 1/2 计算 |
| `volume` | 成交量（手） | 量比、缩量/放量判断 |
| `amount` | 成交额（元） | 大单博弈观察、估算的换手率 |
| `amount_note` | 成交额来源标记 | `real`（akshare 真实值）/ `estimated`（SinaData 估算值，约等于 volume × 均价）|
| `turnover` | 换手率（%）| 仅 akshare 路径返回，SinaData 路径为 None |

### 2.2 实时数据（`get_realtime_data`）

策略只取以下字段，其它忽略：

- `open`：今日开盘价
- `last` / `current`：最新价
- `pre_close`：昨收
- `volume`：今日累计成交量
- `volume_ratio` / `量比`：直接使用
- 若返回的量比字段缺失，按 `今日同期成交量 / 过去 5 日同期均量` 自行计算并标注「策略口径量比」

### 2.3 时间口径（`get_time_info`）

- 用于判断 `t-0`：若当前北京时间 < 9:30，`t` 取 `last_trading_day`
- 用于判断 `t-0`：若当前北京时间 ≥ 15:00，`t` 取今日（如今日是交易日）
- 9:30 - 15:00 之间为盘中，`t` = 今日，但需提示「盘中数据，结论可能随收盘价改变」

## 3. 涨跌停判定

由于 `get_hist_data` 不直接返回涨停标记，按以下口径自行判定：

| 板块 | 涨停阈值 | 跌停阈值 |
| --- | --- | --- |
| 沪深主板 | `close / pre_close - 1 >= 9.8%` | `<= -9.8%` |
| 创业板 / 科创板 | `>= 19.8%` | `<= -19.8%` |
| ST 类 | `>= 4.9%` | `<= -4.9%` |

> 使用 9.8% / 19.8% / 4.9% 阈值是为了规避四舍五入误差。判定后再校验是否触及涨停价（`close == high` 且无跌破）来区分自然板与 T 字板。

## 4. 样本池过滤（与 phoenix-rules.md 第 2 节一致）

调用 `get_hist_data` 后，按以下顺序过滤后再进入策略：

1. 剔除股票名称含 `ST` 或 `*ST`
2. 剔除代码以 `8`、`4` 开头的北交所股票
3. 剔除上市日距今不足 20 个交易日的新股
4. 剔除今日停牌（`volume == 0` 且非节假日）
5. 主情绪统计还需剔除创业板（`30` 开头）、科创板（`68` 开头）

创业板和科创板若需单独分析，必须显式声明，不并入主情绪分。

## 5. 调用失败与降级

数据网关 `DataGateway` 内置降级链路，调用方一般无需关心降级细节。

| 情况 | 处理 |
| --- | --- |
| 网关首选 akshare 不可用或超时（>8秒） | 自动降级到 SinaData，记录失败次数 |
| akshare 同会话连续失败 ≥5 次 | 整个会话禁用 akshare，剩余请求直接走 SinaData |
| SinaData 也失败 | `DataGateway.get_kline()` 返回 `None`，调用方需切换到「用户提供数据」模式 |
| 缓存命中（同标的 5 分钟内） | 直接返回，`gw.last_source = 'cache'` |
| 返回为空或字段缺失 | 标注缺失字段，仅在剩余数据足够支撑结论时输出，否则只给「待确认」 |
| akshare 与 SinaData 复权方式与本契约不一致 | 网关默认两者均用 `qfq`（前复权）；调用方需校验 |
| 实时数据在非交易时段调用 | 改用最新交易日的 K 线末日替代 |
| 选股通 `tools/xgt_data.py` 不可用 | 标注「本次未集成本地情绪数据」，向用户索要市场涨跌停数 |
| 外围消息 `tools/news_data.py` 不可用 | 标注「本次未集成外围消息面」，按本地情绪面执行 |

调用方可通过 `gateway.last_source` 查看本次调用实际使用的数据源（`akshare` / `sina` / `cache` / `failed`）。

## 6. 缓存与调用频率建议

- 同一标的 5 分钟内的 `get_hist_data` 结果可直接复用
- `get_realtime_data` 不缓存，每次现取
- 批量筛选时单次会话调用 `get_hist_data` 不超过 50 次，避免触发限流

## 7. 外围消息面契约（可选模块）

凤凰归巢以技术面为主、消息面为辅。当 `tools/news_data.py` 可用时，将外围（境外）财经新闻作为情绪分的"修正因子"，**不替代** 技术形态分类。

### 7.1 工具映射

| 凤凰归巢需要 | 工具方法 | 说明 |
| --- | --- | --- |
| 隔夜外围摘要 | `NewsScanner.get_overnight_digest(hours)` | 默认 18 小时窗口，按 macro/tech/china/risk/positive 五维分类 |
| 单源新闻 | `NewsScanner.scan_source(source, limit)` | 临时查阅某家媒体 |
| 关键词搜索 | `NewsScanner.search_keywords([...])` | 查找特定题材 |
| 多源汇总 | `NewsScanner.scan_all(category, max_priority)` | 完整盘前扫描 |

数据源（实测可用）：
- **核心**（priority=1）：Bloomberg、CNBC、Federal Reserve
- **次要**（priority=2）：MarketWatch、Yahoo Finance、Financial Times、SCMP（中港相关）
- **补充**（priority=3）：Investing.com、Seeking Alpha、BBC、NPR

### 7.2 字段口径

`get_overnight_digest()` 返回结构：

| 字段 | 含义 | 在策略中的用途 |
| --- | --- | --- |
| `window_hours` | 时间窗口 | 默认 18 小时，覆盖隔夜美股开闭盘周期 |
| `cutoff` | 截止时间（UTC ISO） | 过滤窗口前的旧新闻 |
| `macro` | 宏观政策类新闻列表 | Fed/CPI/GDP 等利率宏观信号 |
| `tech` | 科技龙头新闻 | NVIDIA/Tesla/AI 等映射 A 股科技题材 |
| `china` | 中国相关新闻 | 关税、政策、PBOC 动作 |
| `risk` | 风险事件 | war/sanction/crash/plunge → 偏空 |
| `positive` | 利多消息 | rally/surge/breakthrough → 偏多 |
| `sentiment_hint` | 情绪倾向提示 | "外围偏空 / 外围中性 / 外围偏多" |
| `total_news` | 全部抓取条数 | 数据完整性指标 |

每条新闻条目包含 `title`、`summary`、`source_name`、`published`、`matched`（命中的关键词）、`link`。

### 7.3 关键词分类（已写在代码 PHOENIX_KEYWORDS）

- `macro`：Fed、Federal Reserve、inflation、CPI、rate cut、rate hike、jobs report、GDP、recession、Powell、美联储、鲍威尔、通胀、降息、加息、非农
- `tech`：NVIDIA、AI、chip、semiconductor、OpenAI、Tesla、Apple、Microsoft、Google、Amazon、Meta、英伟达、苹果、特斯拉、华为、小米、比亚迪、大模型、算力、DeepSeek、通义、Qwen、Kimi、机器人、自动驾驶、智驾
- `china`：China、PBOC、Xi、Beijing、yuan、Hong Kong、tariff、trade war、A-share、央行、港股、A股、关税、贸易战
- `risk`：war、sanction、crash、plunge、tumble、crisis、default、bankruptcy、战争、制裁、危机、违约、破产、暴跌
- `positive`：surge、rally、soar、breakthrough、record high、beat estimates、upgrade、突破、创新高、超预期、上调

注：长度 ≤4 的英文缩写（如 AI/CPI/GDP/Fed）使用单词边界匹配，避免误命中；中文关键词走 substring 匹配。

**噪声过滤**（已写在代码 `NOISE_PATTERNS` + `is_noise_news`）：

为避免 IT之家、BBC、NPR 等综合源的产品促销 / 游戏 / 评测内容污染情绪分类，新闻在进入五维分类前会先过一道噪声过滤：

- 标题以 `《` 开头（通常是游戏/影视）
- 标题或摘要前 80 字命中以下子串：电商促销（京东/淘宝/618/双11/红包/秒杀/促销/优惠券/满减）、游戏娱乐（Steam/PlayStation/Switch/Xbox/手游/影视/综艺）、产品评测（开箱/评测/上手体验）、数码促销（预售/到手价/历史新低）

被识别为噪声的新闻**仍可参与题材联动**（题材词典关键词更精准，不会误杀），只是不计入情绪五分类，避免污染 sentiment_hint。

**数据源分类**（与 `tools/news_data.py` 中 `NEWS_SOURCES` 对齐）：

| category | 用途 | 源 |
| --- | --- | --- |
| `finance` | 综合财经 | Bloomberg、CNBC、MarketWatch、Yahoo Finance、FT、Investing.com、Seeking Alpha |
| `macro` | 宏观政策 | Federal Reserve |
| `tech` | AI/科技专项 | TechCrunch AI、VentureBeat AI、Hugging Face Blog、Google AI Blog |
| `china` | 中港 + 中文科技媒体 | SCMP Business、IT之家 |
| `general` | 综合 | BBC Business、NPR Business |

### 7.4 调用约定

- 默认时间窗口：盘前/早盘 18 小时；午后/盘后可缩短到 6 小时
- 失败降级：RSS 拉取失败时跳过该源，至少有 2 个核心源返回数据才算有效，否则在输出中标注「外围消息面缺失，本次仅按技术面与本地情绪面判断」
- 不调用场景：用户明确说「只看技术面」或「不需要外围消息」时跳过

### 7.5 用途约束（重要）

- 外围消息面**只作为情绪分的修正因子**，修正幅度上限 ±10 分
- 不直接改变 `phoenix_pattern`（凤凰分类）
- 不直接改变 `emotion_state`，只能在边界情况上推动状态偏移（如：评分 48~52 区间，外围偏空则归"正常期"，偏多则归"强势周期"）
- `risk` 类新闻 ≥3 条且明显多于 `positive` 时，提示降低仓位上限
- `positive` 类新闻 ≥3 条且明显多于 `risk` 时，可适度积极
- 与本地情绪面冲突时，**以本地 `emotion_state` 为准**

### 7.6 题材映射（自动联动）

`get_overnight_digest()` 默认 `with_themes=True`，自动调用 `tools/theme_mapping.py` 解析 `references/theme-mapping.md`，输出 `themes` 字段：

```python
themes = [
  {
    "theme": "NVIDIA / AI 算力链",
    "matched_keywords": ["nvidia", "ai chip", ...],
    "stocks": [{"code": "300308", "name": "中际旭创", "sub_boards": ["光模块"]}, ...],
    "source_news": [{"title": ..., "source_name": ..., "link": ...}, ...]
  },
  ...
]
```

主题按命中新闻数量倒序，每个主题最多保留 5 条相关新闻。

**词典维护规范**（细节见 `references/theme-mapping.md`）：

- 8 个起步主题：NVIDIA/AI、Tesla/机器人、Apple、特朗普关税、美联储、OPEC、黄金/避险、中美会谈/农业
- 每个主题包含若干子板块（如 NVIDIA 主题下有「光模块/PCB/液冷/服务器/芯片国产替代」）
- 每个子板块用标准 markdown 表格列 `代码 | 名称`
- 关键词优先英文，避免过宽（如不要单独的 `"AI"` 或 `"tech"`）
- 个股退市/转板/失效时主动删除

### 7.7 不调用的工具

`crayfish-finance-scanner` 中的以下模块**不集成**到本技能：
- 社交媒体监控（Twitter/LinkedIn/Truth Social）— 反爬不稳定
- 投行研报抓取 — 多数需要付费订阅
- 翻译服务 — 由 LLM 自行处理英文新闻
- 截图功能 — 凤凰归巢以文本结论为主
