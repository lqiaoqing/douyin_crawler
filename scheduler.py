"""内置定时循环入口。

- 支持每日固定时刻（schedule.run_time）或固定间隔（schedule.interval_hours）。
- 单次运行封装为 run_once()，便于调试、冒烟测试与手动立即执行。
- 单个关键词失败不影响其他关键词；异常均写入日志，不静默退出。
- 每轮独立创建/关闭浏览器上下文，循环只负责调度。
"""
import argparse
import os
import sys
import time
import uuid
from datetime import datetime, timedelta

from config_loader import load_config
from logger import init_logger
from anti_bot import launch_browser, create_context
from crawler import search_keyword
from filters import filter_records
from exporter import export
from storage import VideoStore


def run_once(config: dict, logger, store: VideoStore):
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S_") + uuid.uuid4().hex[:6]
    store.start_run(run_id, config)
    logger.info("===== 开始运行 %s =====", run_id)

    keywords = config.get("keywords", []) or []
    retry = int(config.get("browser", {}).get("retry_times", 2))
    all_rows = []
    found = 0

    p, browser = None, None
    try:
        p, browser = launch_browser(config)
        for kw in keywords:
            for attempt in range(retry + 1):
                try:
                    ctx = create_context(browser, config, logger)
                    try:
                        recs = search_keyword(ctx, kw, config, logger)
                        filtered = filter_records(recs, config)
                        found += len(filtered)
                        rows = store.save_records(run_id, filtered)
                        all_rows.extend(rows)
                        logger.info("关键词「%s」采集 %d 条，筛选后 %d 条", kw, len(recs), len(filtered))
                    finally:
                        ctx.close()
                    break
                except Exception as e:
                    logger.exception("关键词「%s」第 %d 次尝试失败：%s", kw, attempt + 1, e)
                    if attempt == retry:
                        logger.error("关键词「%s」重试后仍失败，跳过", kw)
    finally:
        if browser:
            browser.close()
        if p:
            p.stop()

    files = []
    if all_rows:
        files = export(all_rows, config)
    totals = {"keywords": len(keywords), "found": found, "saved": len(all_rows)}
    store.finish_run(run_id, "success" if all_rows else "empty", totals)
    logger.info("===== 运行 %s 结束，命中 %d 条，导出文件：%s =====", run_id, found, files)
    return files


def next_run_time(config: dict) -> datetime:
    sched = config.get("schedule", {}) or {}
    interval = sched.get("interval_hours")
    if interval:
        return datetime.now() + timedelta(hours=float(interval))
    rt = str(sched.get("run_time", "07:30"))
    hh, mm = rt.split(":")
    now = datetime.now()
    target = now.replace(hour=int(hh), minute=int(mm), second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return target


def main():
    parser = argparse.ArgumentParser(description="抖音关键词热门视频发现工具")
    parser.add_argument("--once", action="store_true", help="只运行一次后退出（调试/冒烟/手动）")
    args = parser.parse_args()

    config = load_config()
    logger = init_logger(config)

    if not os.path.exists("data/storage_state.json"):
        logger.error("未找到 data/storage_state.json，请先运行 `python login.py` 登录抖音后再启动。")
        sys.exit(1)

    store = VideoStore()
    try:
        if args.once:
            run_once(config, logger, store)
            return
        # 持续循环
        while True:
            nxt = next_run_time(config)
            wait = (nxt - datetime.now()).total_seconds()
            logger.info("下次运行时间：%s（约 %.2f 小时后）", nxt.strftime("%Y-%m-%d %H:%M:%S"), wait / 3600)
            time.sleep(max(wait, 1))
            run_once(config, logger, store)
    except KeyboardInterrupt:
        logger.info("收到中断信号，程序退出。")
    finally:
        store.close()


if __name__ == "__main__":
    main()
