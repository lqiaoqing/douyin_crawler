"""登录助手：打开有头浏览器，用户手动登录抖音，保存登录态。

生成的 data/storage_state.json 同时包含 cookies 与 localStorage，
比单独保存 cookies 更稳定。后续爬取会自动加载该登录态。
"""
import os

from playwright.sync_api import sync_playwright

from config_loader import load_config
from logger import init_logger


def main():
    config = load_config()
    logger = init_logger(config)
    os.makedirs("data", exist_ok=True)
    storage = "data/storage_state.json"

    logger.info("启动浏览器用于登录（请勿关闭弹出的浏览器窗口）")
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
        )
        ctx = browser.new_context(viewport={"width": 1280, "height": 900})
        page = ctx.new_page()
        page.goto("https://www.douyin.com/", wait_until="domcontentloaded")
        logger.info("请在浏览器中登录抖音（扫码 / 手机号），登录完成后回到这里按回车。")
        input("登录完成后按回车保存登录态：")
        ctx.storage_state(path=storage)
        logger.info("已保存登录态到 %s", storage)
        browser.close()
    logger.info("登录完成。接下来可运行 python scheduler.py 启动每日任务。")


if __name__ == "__main__":
    main()
