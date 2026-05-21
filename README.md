# 📈 凤凰归巢短线交易

> A股短线形态识别 · 情绪周期过滤 · 风控提示

基于"凤凰归巢"量价博弈体系，自动识别二连板后回调结构，结合本地市场情绪与外围消息面，给出结构化的短线观察报告。

**这是一个形态分析和风控提示技能，不是自动交易或收益承诺技能。**

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 基础使用

```bash
# 完整盘前简报
python pre_market.py --watchlist watchlist.example.txt

# 单只股票分析
python tools/phoenix_scanner.py single 002181

# 看市场情绪
python tools/xgt_data.py emotion

# 看隔夜外围消息
python tools/news_data.py digest 18
```

### 3. 在 LLM 会话中使用

```
帮我看 002181 是不是凤凰归巢
帮我筛一下过去 10 天有涨停、又像凤凰归巢的票
现在是退潮期还是冰点反转
结合隔夜美股和这张图判断今天能不能上车
```

## 功能模块

| 模块 | 文件 | 用途 |
|------|------|------|
| 数据网关 | `tools/data_gateway.py` | akshare 优先 + SinaData 降级 |
| 新浪行情 | `tools/sina_data.py` | A股 K线/实时/量比 |
| 选股通情绪 | `tools/xgt_data.py` | 涨停池/连板/情绪评分 |
| 外围消息 | `tools/news_data.py` | 16 个 RSS 源 + 五维分类 |
| 题材映射 | `tools/theme_mapping.py` | 外围关键词 → A 股标的 |
| 凤凰扫描器 | `tools/phoenix_scanner.py` | 自动识别凤凰候选 |
| 盘前简报 | `pre_market.py` | 一键整合所有模块 |

## 配置

### MCP 配置（已就绪）

`.kiro/settings/mcp.json` 已配置 `akshare-one-mcp`。

### 关注列表

复制 `watchlist.example.txt` 为 `watchlist.txt`，填入你想跟踪的标的。

```
代码,名称
603390,通达电气
002181,粤传媒
```

### 定时任务

详见 [references/schedule-setup.md](references/schedule-setup.md)，支持 Windows 任务计划程序与 Linux cron。

## 项目结构

详见 [SKILL.md](SKILL.md) 中的项目结构章节。

## 文档

- [SKILL.md](SKILL.md) - 主文档（含完整工作流）
- [REFERENCES.md](REFERENCES.md) - 参考文档索引
- [CHANGELOG.md](CHANGELOG.md) - 更新日志
- [docs/DESIGN.md](docs/DESIGN.md) - 整体设计与演进

## 测试

```bash
python -m tests.test_smoke
```

## 风险提示

- 本技能仅做技术形态识别和风控提示，**不构成投资建议**
- A 股短线波动剧烈，凤凰归巢只是形态识别工具，**不保证胜率**
- 任何标的进入实际交易前，请独立验证：量比、开盘强弱、失效位、当前情绪环境
- 数据可能因接口波动而不完整，重要决策请二次核实
