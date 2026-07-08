# 抖音关键词热门视频发现工具

基于 **Playwright 浏览器自动化** 的轻量级工具：每日按配置关键词搜索抖音，采集搜索结果中的视频，并按「关键词 / 发布时间 / 作者粉丝量 / 点赞阈值」筛选，结果存入 **SQLite**（去重）并导出 **CSV / Excel**。

> 定位：不是万能爬虫，而是「关键词爆款发现工具」。围绕少量关键词做低频采集，用于选题挖掘、竞品/低粉爆款观察。

---

## 一、环境准备

要求 Python 3.11–3.13，Windows 10/11。

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 安装 Playwright 的 Chromium 浏览器（只需一次）
playwright install chromium
```

> 若使用本机自带 Python，请确保 `python` 命令指向 3.11+。虚拟环境用户先激活 venv 再执行上述命令。

### 💡 不想下载 Playwright 的 Chromium？（更快）

`playwright install chromium` 体积大、国内常很慢。如果你本机**已经装了 Chrome 或 Edge**，可以直接复用，完全跳过这一步：

1. 编辑 `config.yaml`，在 `browser:` 下二选一取消注释：
   ```yaml
   browser:
     channel: msedge        # 用系统 Edge（Win10/11 多数已预装）
     # channel: chrome      # 或改用系统 Chrome
     # executable_path: "C:/Program Files/Google/Chrome/Application/chrome.exe"  # 也可直接指定路径
   ```
2. 直接运行 `python login.py` / `python scheduler.py` 即可，程序会启动你系统里的浏览器。

> 原理：指定 `channel` 或 `executable_path` 后，Playwright 使用已安装的浏览器，不再要求下载自带 Chromium。

### 💡 仍想下载但嫌慢（换国内镜像）

```bash
# Windows (PowerShell)
$env:PLAYWRIGHT_DOWNLOAD_HOST="https://cdn.npmmirror.com/binaries/playwright"
playwright install chromium

# 或 cmd
set PLAYWRIGHT_DOWNLOAD_HOST=https://cdn.npmmirror.com/binaries/playwright
playwright install chromium
```

---

## 二、登录（重要）

抖音搜索需要登录态才能拿到完整结果。首次使用必须登录一次：

```bash
python login.py
```

会弹出浏览器窗口，请用**手机抖音扫码**或手机号登录，登录完成后回到终端按回车。
程序会把登录态保存到 `data/storage_state.json`（含 cookies + localStorage）。
**登录态失效时（结果变少/提示未登录），重新运行 `python login.py` 即可。**

---

## 三、修改配置

只需编辑 `config.yaml`，无需改动代码。常用项：

| 配置 | 说明 |
|---|---|
| `keywords` | 搜索关键词列表，如 `[头疗, 养发, 加盟]` |
| `match_mode` | `any`=标题命中任一关键词即保留；`all`=需全部命中 |
| `time_filter.mode` | `24h` / `7d` / `30d` / `custom`（自定义用 `since_days` 或 `since`/`until`） |
| `follower_filter` | 粉丝量筛选，`enabled:true` 开启，`min`/`max` 为范围（万粉以内=`max:10000`） |
| `min_likes` | 点赞数下限，`0`=不限制 |
| `sort` | `hot`=最热 / `new`=最新 / `general`=综合 |
| `max_videos_per_keyword` | 每个关键词最大采集数（控制频率，避免风控） |
| `browser.headless` | `false`=可见浏览器（便于观察/登录）；无人值守改 `true` |
| `browser.channel` | 填 `msedge` 或 `chrome`，**直接用系统已装浏览器，无需下载 Playwright Chromium** |
| `browser.executable_path` | 直接指定 Chrome/Edge 可执行文件路径，效果同上 |
| `schedule.run_time` | 每日运行时刻，如 `"07:30"` |
| `schedule.interval_hours` | 填数字则按间隔循环（如 `6`），会覆盖 `run_time` |

> 字段解析失败（如时间/粉丝量拿不到）**不会崩溃**，会在导出中标记为「解析失败 / 未获取」，便于你判断。

---

## 四、运行

```bash
# 常驻运行（每日定时自动执行）
python scheduler.py

# 或只运行一次后立即退出（调试/冒烟/手动）
python scheduler.py --once

# Windows 一键启动（双击 run.bat）
```

程序启动后会在终端与 `data/crawler.log` 同时记录日志。导出的文件在：

```
data/exports/daily_hits_YYYY-MM-DD.csv|xlsx   # 本次命中全部视频
data/exports/new_videos_YYYY-MM-DD.csv|xlsx   # 当日首次发现的新视频
```

---

## 五、数据存储

SQLite 位于 `data/douyin.db`，含四张表：

- `videos`：视频基础信息（按 `aweme_id` 去重）
- `crawl_runs`：每次运行记录
- `video_hits`：某次运行中某关键词命中的视频（同一视频可被多关键词命中，不丢来源）
- `video_metrics`：点赞/评论/粉丝等动态指标快照（可追踪增长）

可用任意 SQLite 客户端直接查看。

---

## 六、排错

| 现象 | 处理 |
|---|---|
| 启动报「未找到 data/storage_state.json」 | 先运行 `python login.py` 登录 |
| 结果很少 / 提示未登录 | 登录态失效，重跑 `python login.py` |
| 触发验证码 | 程序会跳过该关键词并保存截图到 `data/screenshots/`；可改 `browser.headless:false` 手动观察 |
| 抓不到视频 / 字段为空 | 抖音可能改版，检查 `data/html_snapshots/` 中的页面，调整 `selectors.py` 中的选择器 |
| 频繁被限流 | 调大 `browser.delay_min/max`、`max_videos_per_keyword` 调小 |

---

## 七、合规与节制

本工具仅供个人或竞品趋势研究，**请勿**用于商业转售、批量侵权或骚扰式抓取。
请遵守抖音 robots 与平台服务条款，保持低频、克制，控制单关键词采集量。

---

## 八、第二阶段（后续可增强）

- 作者粉丝量补齐（仅候选视频访问主页，默认关闭）
- 低粉爆款标记（`is_low_follower_hot`）
- 爆款评分 `hot_score`
- 标题选题分类（痛点/教程/避坑/加盟招商/案例/价格对比/测评）
- 可选微信/邮件推送
