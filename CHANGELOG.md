# 更新日志

## [0.4.0] - 2026-05-17

### 新增
- ✅ `tools/data_gateway.py`：统一行情数据网关（akshare 优先 + SinaData 降级 + 5 分钟缓存）
- ✅ `docs/DESIGN.md`：完整设计文档与演进记录
- ✅ 标准 Skill 包格式：README.md / CHANGELOG.md / REFERENCES.md / requirements.txt / tests/

### 改进
- 🔧 `phoenix_scanner.py` 与 `pre_market.py` 改用网关
- 🔧 K 线返回字段新增 `amount_note`（real / estimated）和 `turnover`
- 🔧 `data-contract.md` 重写工具映射、降级表，新增网关相关条款
- 🔧 SKILL.md 加上标准 frontmatter（version / homepage / metadata.openclaw）

### 修复
- 📌 文档与代码不一致问题：原 SKILL.md 写"MCP 优先"但 `pre_market.py` 直接用 SinaData，现已通过网关层统一

---

## [0.3.3] - 2026-05-17

### 新增
- ✅ 噪声新闻过滤（电商促销 / 游戏 / 产品评测）
- ✅ `NOISE_PATTERNS` 在 `news_data.py` 中可配置

### 修复
- 📌 去掉 `china` 分类的"人民币"关键词（避免汇率换算备注误触）

---

## [0.3.2] - 2026-05-17

### 新增
- ✅ 集成 ai-cast 项目的 5 个 RSS 源：TechCrunch AI、VentureBeat AI、Hugging Face Blog、Google AI Blog、IT之家
- ✅ 新增 2 个题材：国产大模型 / AI 应用、国内新能源车 / 智驾
- ✅ 题材词典加入中文关键词（华为、问界、特斯拉、英伟达、算力等）

### 修复
- 📌 `_kw_match` 中文边界匹配 bug（`\b` 不识别中文边界，导致中文关键词漏匹配）

### 数据
- 总主题数：8 → **10**
- 总标的数：164 → **199**
- RSS 源数：11 → **16**

---

## [0.3.1] - 2026-05-17

### 新增
- ✅ `tools/phoenix_scanner.py`：凤凰候选股自动筛选器
- ✅ `pre_market.py`：盘前简报主入口（5 模块结构化报告）
- ✅ `references/schedule-setup.md`：Windows 任务计划程序 + Linux cron 部署文档
- ✅ `watchlist.example.txt`：关注列表示例

### 简报模块
1. 隔夜外围消息面 + 题材联动
2. 本地市场情绪
3. 凤凰候选股扫描（自动从涨停池挖掘）
4. 关注列表快照
5. 题材∩凤凰初筛

---

## [0.3.0] - 2026-05-17

### 新增
- ✅ `tools/news_data.py`：外围消息扫描（11 个 RSS 源）
- ✅ `tools/theme_mapping.py`：题材映射解析器
- ✅ `references/theme-mapping.md`：8 主题 × 164 只标的的细粒度词典
- ✅ SKILL.md §5.5 外围消息辅助章节

### 数据源
- Bloomberg、CNBC、MarketWatch、Yahoo Finance、FT
- Federal Reserve（宏观）
- SCMP Business（中港）
- Investing.com、Seeking Alpha、BBC、NPR

---

## [0.2.0] - 2026-05-17

### 新增
- ✅ `tools/sina_data.py`：本地 A 股行情工具（基于新浪移动端 K 线 API）
- ✅ `tools/xgt_data.py`：选股通情绪数据工具
- ✅ `tools/__init__.py`：模块导出

### 解决
- 📌 `akshare-one-mcp` 的 sina 源对深市股票（00/30/68/001 开头）有 `'date'` 字段解析 bug
- 📌 之前 MCP 失败的 29 只股票全部能拿到数据

---

## [0.1.0] - 2026-05-17

### 初始版本
- ✅ `SKILL.md` + `references/phoenix-rules.md` + `references/data-contract.md`
- ✅ 基于 `akshare-one-mcp` MCP 工具

### 凤凰归巢三分类
- 高位金凤凰：回调到第二板高位附近
- 腰部银凤凰：回调到第一板高位附近
- 低位火凤凰：回调到第一板实体 1/2 附近

### 已知问题
- MCP 工具在测试环境下失败率高（约 50%），后续版本通过本地工具兜底

---

## 计划

- [ ] 节假日自动判断（pre_market.py 启动时检查交易日）
- [ ] 缓存持久化（SQLite，重启可复用 K 线）
- [ ] `post_market.py` 复盘模式
- [ ] 个股深度分析模式（含 K 线图绘制）
- [ ] Kiro Hook 集成
- [ ] tushare 接入（作为第三降级路径）
