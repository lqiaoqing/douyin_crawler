"""爬取模块：打开抖音搜索页、滚动加载、解析视频卡片。

抽取策略：以「视频链接 a[href*=/video/]」为锚点（最稳定），向上爬取卡片容器，
对其 inner_text 用正则做容错解析。单一字段解析失败不影响其他字段与整体流程。
"""
import re
from datetime import datetime
from urllib.parse import quote

from models import VideoRecord
from selectors import SEARCH_URL_TEMPLATE, VIDEO_LINK_SELECTOR, SORT_TAB_TEXTS
from anti_bot import is_captcha, save_failure, random_delay
import parser_utils


def search_keyword(context, keyword: str, config: dict, logger) -> list:
    """对单个关键词执行搜索，返回 VideoRecord 列表（可能为空的 list）。"""
    page = context.new_page()
    records = []
    try:
        url = SEARCH_URL_TEMPLATE.format(keyword=quote(keyword))
        logger.info("打开搜索页：%s", url)
        page.goto(url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_selector(VIDEO_LINK_SELECTOR, timeout=15000)

        if is_captcha(page, logger):
            save_failure(page, keyword, "captcha", logger)
            logger.warning("关键词「%s」触发验证，已跳过并保存截图", keyword)
            return records

        _try_sort(page, config, logger)

        seen = set()
        no_new = 0
        b = config.get("browser", {}) or {}
        scroll_times = int(b.get("scroll_times", 20))
        no_new_limit = int(b.get("no_new_limit", 3))
        max_v = int(config.get("max_videos_per_keyword", 100))

        for i in range(scroll_times):
            links = page.query_selector_all(VIDEO_LINK_SELECTOR)
            added = 0
            for link in links:
                rec = _extract_from_card(link, keyword, logger)
                if rec is None:
                    continue
                if rec.aweme_id in seen:
                    continue
                seen.add(rec.aweme_id)
                records.append(rec)
                added += 1
            logger.info("关键词「%s」第 %d 轮：累计 %d 条（本轮新增 %d）", keyword, i + 1, len(records), added)

            if len(records) >= max_v:
                logger.info("达到 max_videos_per_keyword=%d，停止滚动", max_v)
                break
            if added == 0:
                no_new += 1
                if no_new >= no_new_limit:
                    logger.info("连续 %d 轮无新增，停止滚动", no_new_limit)
                    break
            else:
                no_new = 0
            page.mouse.wheel(0, 1200)
            random_delay(config, logger)

        records = records[:max_v]
    except Exception as e:
        logger.exception("关键词「%s」爬取出错：%s", keyword, e)
        try:
            save_failure(page, keyword, "parse_failed", logger)
        except Exception:
            pass
    finally:
        try:
            page.close()
        except Exception:
            pass
    return records


def _try_sort(page, config: dict, logger):
    sort = config.get("sort", "hot")
    texts = SORT_TAB_TEXTS.get(sort, [])
    for t in texts:
        try:
            el = page.locator(f"text={t}").first
            if el.count() and el.is_visible():
                el.click()
                logger.info("已切换到排序：%s", t)
                random_delay(config, logger, extra=1.0)
                return
        except Exception:
            continue
    logger.debug("未找到排序标签 %s，使用默认排序", sort)


def _extract_from_card(link, keyword: str, logger) -> VideoRecord:
    try:
        href = link.get_attribute("href") or ""
        m = re.search(r"/video/(\d+)", href)
        if not m:
            return None
        aweme_id = m.group(1)
        video_url = f"https://www.douyin.com/video/{aweme_id}"

        card = link
        for _ in range(5):
            parent = card.parent_element()
            if parent is None:
                break
            card = parent
        text = (card.inner_text() or "").strip()

        rec = VideoRecord(
            aweme_id=aweme_id,
            video_url=video_url,
            keyword=keyword,
            crawled_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        )

        link_text = (link.inner_text() or "").strip()
        rec.title = link_text or _longest_line(text)

        author_link = card.query_selector('a[href*="/user/"]')
        if author_link:
            ah = author_link.get_attribute("href") or ""
            am = re.search(r"/user/([^?/#]+)", ah)
            if am:
                rec.author_id = am.group(1)
            rec.author_name = (author_link.inner_text() or "").strip() or None

        # 点赞数
        lm = re.search(r"([\d.]+[万w]?\+?)\s*赞", text)
        if lm:
            rec.likes_text = lm.group(0)
            rec.likes = parser_utils.parse_count(lm.group(0))
            if rec.likes is None:
                rec.likes_parse_status = "failed"
        else:
            nums = re.findall(r"[\d.]+[万w]?\+?", text)
            if nums:
                rec.likes_text = nums[-1]
                rec.likes = parser_utils.parse_count(nums[-1])
                if rec.likes is None:
                    rec.likes_parse_status = "failed"
            else:
                rec.likes_parse_status = "failed"

        # 粉丝量（best-effort）
        fm = re.search(r"([\d.]+[万w]?\+?)\s*粉丝", text)
        if fm:
            rec.author_followers_text = fm.group(0)
            rec.author_followers = parser_utils.parse_count(fm.group(0))
            if rec.author_followers is None:
                rec.follower_parse_status = "unavailable"
        else:
            rec.follower_parse_status = "unavailable"

        # 发布时间
        pt_text = _find_publish_time(text)
        rec.publish_time_text = pt_text
        if pt_text:
            parsed, status = parser_utils.parse_publish_time(pt_text)
            rec.publish_time = parsed
            rec.time_parse_status = status
        else:
            rec.time_parse_status = "failed"

        return rec
    except Exception as e:
        logger.debug("解析单张卡片失败（跳过）：%s", e)
        return None


def _find_publish_time(text: str):
    m = re.search(
        r"(刚刚|刚才|\d+\s*秒前|\d+\s*分钟前|\d+\s*小时前|昨天|昨日|前天|"
        r"\d+\s*天前|\d+\s*周前|\d{4}[-/年]\d{1,2}[-/月]\d{1,2})",
        text,
    )
    return m.group(1) if m else None


def _longest_line(text: str) -> str:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return max(lines, key=len) if lines else None
