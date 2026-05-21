# 盘前简报定时任务部署

`pre_market.py` 既可手动运行，也可设为定时任务每个交易日自动跑。

## 推荐时间

- **盘前模式**：每个交易日 08:30 - 09:00（拿到全市场情绪和外围消息）
- **盘后复盘**：每个交易日 15:30 - 16:00（涨停池数据已完整，方便挑次日候选）

## Windows 任务计划程序

### 方式 1：图形界面

1. `Win+R` → 输入 `taskschd.msc` → 回车
2. 点右侧「**创建基本任务**」
3. 名称：`凤凰归巢盘前简报`，描述：每个交易日 8:30 自动生成
4. 触发器：选「**每周**」，星期一到星期五，时间填 `08:30:00`
5. 操作：选「**启动程序**」
6. 程序或脚本：填你的 Python 路径，如 `C:\Python311\python.exe` 或 `python`
7. 添加参数：`pre_market.py --watchlist watchlist.txt`
8. 起始位置：`E:\Quant-Investment\phoenix-short-trading`
9. 完成后右键任务 → 属性 → 勾选「**只要用户登录就运行**」、「**使用最高权限运行**」

### 方式 2：命令行（推荐）

打开**管理员**权限的 PowerShell 或 CMD：

```powershell
schtasks /Create /TN "凤凰归巢盘前简报" /TR "python E:\Quant-Investment\phoenix-short-trading\pre_market.py --watchlist E:\Quant-Investment\phoenix-short-trading\watchlist.txt" /SC WEEKLY /D MON,TUE,WED,THU,FRI /ST 08:30 /F
```

参数说明：
- `/TN`：任务名（可改）
- `/TR`：要执行的命令（注意路径要写绝对路径）
- `/SC WEEKLY`：每周触发
- `/D MON,...,FRI`：周一到周五
- `/ST 08:30`：启动时间
- `/F`：覆盖同名任务

查看 / 删除任务：

```powershell
# 查看
schtasks /Query /TN "凤凰归巢盘前简报"

# 立即手动触发一次（验证用）
schtasks /Run /TN "凤凰归巢盘前简报"

# 删除
schtasks /Delete /TN "凤凰归巢盘前简报" /F
```

### 日志查看

任务执行情况在「事件查看器」→「应用程序和服务日志」→「Microsoft」→「Windows」→「TaskScheduler」→「Operational」。

简报文件每次写入 `data/reports/YYYY-MM-DD.md`，可以直接看那里。

## Linux / macOS cron

编辑 crontab：

```bash
crontab -e
```

加入：

```cron
# 凤凰归巢盘前简报 - 每个交易日 8:30 执行
30 8 * * 1-5 cd /path/to/phoenix-short-trading && /usr/bin/python3 pre_market.py --watchlist watchlist.txt >> data/reports/cron.log 2>&1
```

字段说明：
- `30 8`：每天 8 点 30 分
- `* *`：每月每日
- `1-5`：周一到周五

> `cron` 不会自动判断 A 股节假日。如果要严格只在交易日跑，需要用 `tools/sina_data.py` 配合 akshare 的交易日历来判断。本简报"非交易日跑也无害"（数据可能为空，但脚本不会报错）。

查看 cron 任务：

```bash
crontab -l        # 列出
crontab -e        # 编辑
```

## 跳过节假日（可选）

如果你想严格只在交易日运行，可以在 `pre_market.py` 顶部加一段：

```python
# 调用 MCP 工具或本地 sina 数据判断今天是否交易日
from tools.sina_data import SinaData
import datetime

sd = SinaData()
today = datetime.datetime.now().strftime("%Y-%m-%d")
# 拿一个流动性好的标的的最近 K 线
bars = sd.get_kline("600519", days=2)
if bars and bars[-1]["day"] != today and datetime.datetime.now().hour < 15:
    print(f"今天 {today} 非交易日，跳过简报生成。")
    sys.exit(0)
```

不过对 cron 而言，最简单的做法是节假日时简报为空，作为非数据日报留档即可。

## 命令行选项汇总

```
python pre_market.py                             # 默认：18 小时窗口，保存到 data/reports/
python pre_market.py --hours 12                  # 缩短到 12 小时（盘后用）
python pre_market.py --watchlist my.txt          # 加载关注列表
python pre_market.py --skip-phoenix-scan         # 跳过涨停池扫描（速度快）
python pre_market.py --skip-theme-intersect      # 跳过题材∩凤凰初筛
python pre_market.py --no-save                   # 不保存文件
python pre_market.py --quiet                     # 不打印到终端
python pre_market.py --output-dir my_reports     # 自定义输出目录
```

## 性能参考

- 跳过两大扫描：约 10-15 秒
- 完整简报（含涨停池扫描 + 题材∩凤凰初筛）：约 1-3 分钟，取决于：
  - 涨停池股票数量（默认上限 52 只待分析）
  - 命中的题材数量（每题材限 15 只标的初筛）
  - 网络情况

## 数据缓存

简报每次都重新拉数据，没有缓存层。如果需要在同一会话里多次调用，可以在 `tools/` 下加一层缓存（参考 `多智能体量化交易（合买接口）v3.0/data_sources/smart_cache.py`），暂未集成。
