"""轻量反检测与运行节制（首版）。

保留能力：
  - 加载 login.py 保存的 storage_state 登录态
  - 最小 stealth：移除 navigator.webdriver
  - 随机延迟（避免固定节奏）
  - 验证码文本检测 -> 停当前关键词 + 截图 + HTML 快照
  - 失败截图 / HTML 快照留存（便于改版后修复选择器）
暂缓（二阶段）：大规模 UA 池 / 复杂 stealth / 代理池 / 自动滑块。

注意：这只是降低被识别的概率，并不代表可以无限制高频抓取，请遵守平台规则。
"""
import os
import random
import time
from datetime import datetime
from typing import Optional, Tuple

from playwright.sync_api import sync_playwright

from selectors import CAPTCHA_KEYWORDS

# 轻量 UA 池（少量真实桌面 Chrome，非大规模轮换）
UA_POOL = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
]

# 最小 stealth：隐藏自动化特征
STEALTH_JS = (
    "Object.defineProperty(navigator, 'webdriver', { get: () => undefined });"
)

STORAGE_STATE = "data/storage_state.json"


def build_launch_kwargs(config: dict, headless: bool) -> dict:
    """构造浏览器启动参数。

    优先级：executable_path > channel > 默认(Playwright 自带 Chromium)。
    指定 executable_path 或 channel 后，无需 `playwright install chromium`，
    直接用系统已安装的 Chrome / Edge，避免漫长的浏览器下载。
    """
    b = config.get("browser", {}) or {}
    kwargs = {
        "headless": headless,
        "args": ["--disable-blink-features=AutomationControlled", "--no-sandbox"],
    }
    exe = b.get("executable_path")
    channel = b.get("channel")
    if exe:
        kwargs["executable_path"] = exe
    elif channel:
        kwargs["channel"] = channel
    return kwargs


def launch_browser(config: dict):
    """启动 Chromium，返回 (playwright, browser)。"""
    headless = bool(config.get("browser", {}).get("headless", False))
    p = sync_playwright().start()
    browser = p.chromium.launch(**build_launch_kwargs(config, headless))
    return p, browser


def create_context(browser, config: dict, logger=None):
    """创建带登录态与 stealth 的浏览器上下文。"""
    ctx_opts = {
        "viewport": {"width": 1280, "height": 900},
        "user_agent": random.choice(UA_POOL),
        "locale": "zh-CN",
    }
    if os.path.exists(STORAGE_STATE):
        ctx_opts["storage_state"] = STORAGE_STATE
    else:
        if logger:
            logger.warning("未找到 %s，将以未登录态访问（结果可能受限），请先运行 login.py", STORAGE_STATE)
    ctx = browser.new_context(**ctx_opts)
    ctx.add_init_script(STEALTH_JS)
    return ctx


def random_delay(config: dict, logger=None, extra: float = 0.0):
    b = config.get("browser", {}) or {}
    lo = float(b.get("delay_min", 3))
    hi = float(b.get("delay_max", 8))
    secs = random.uniform(lo, hi) + extra
    if logger:
        logger.debug("随机延迟 %.1f 秒", secs)
    time.sleep(secs)


def is_captcha(page, logger=None) -> bool:
    """判定当前页面是否为验证码/安全拦截页。"""
    try:
        text = page.inner_text("body") or ""
    except Exception:
        return False
    for kw in CAPTCHA_KEYWORDS:
        if kw in text:
            if logger:
                logger.warning("检测到验证特征词：%s", kw)
            return True
    return False


def save_failure(page, keyword: str, reason: str, logger=None) -> Tuple[Optional[str], Optional[str]]:
    """保存失败截图与 HTML 快照，返回 (截图路径, HTML路径)。"""
    ts = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    safe_kw = (keyword or "unknown").replace("/", "_")
    os.makedirs("data/screenshots", exist_ok=True)
    os.makedirs("data/html_snapshots", exist_ok=True)
    shot = f"data/screenshots/{ts}_{safe_kw}_{reason}.png"
    html = f"data/html_snapshots/{ts}_{safe_kw}_{reason}.html"
    try:
        page.screenshot(path=shot, full_page=False)
    except Exception as e:
        shot = None
        if logger:
            logger.warning("截图失败：%s", e)
    try:
        with open(html, "w", encoding="utf-8") as f:
            f.write(page.content())
    except Exception as e:
        html = None
        if logger:
            logger.warning("保存 HTML 失败：%s", e)
    return shot, html
