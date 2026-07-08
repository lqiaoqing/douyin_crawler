"""筛选模块：关键词 / 时间 / 粉丝量 / 点赞阈值。

设计原则：解析失败（时间/点赞/粉丝拿不到）不阻断，仅标记并在导出中可见，
避免误杀数据。所有开关均在 config.yaml 中配置。
"""
from datetime import datetime, timedelta
from typing import List

from models import VideoRecord


def filter_records(records: List[VideoRecord], config: dict) -> List[VideoRecord]:
    keywords = config.get("keywords", []) or []
    match_mode = config.get("match_mode", "any")
    time_cfg = config.get("time_filter", {}) or {}
    follower_cfg = config.get("follower_filter", {}) or {}
    min_likes = int(config.get("min_likes", 0) or 0)

    out = []
    for rec in records:
        reasons = []

        if not _pass_keyword(rec, keywords, match_mode):
            continue
        reasons.append("关键词命中")

        if not _pass_time(rec, time_cfg):
            continue
        if rec.time_parse_status == "failed":
            reasons.append("时间未解析(保留)")

        ok, fmsg = _pass_follower(rec, follower_cfg)
        if not ok:
            continue
        if fmsg:
            reasons.append(fmsg)

        if not _pass_likes(rec, min_likes):
            continue
        if rec.likes_parse_status == "failed":
            reasons.append("点赞未解析(保留)")

        rec.matched_reason = "; ".join(reasons)
        out.append(rec)
    return out


def _pass_keyword(rec: VideoRecord, keywords, match_mode: str) -> bool:
    if not keywords:
        return True
    text = rec.title or ""
    if not text:
        return True  # 标题缺失时不误杀
    if match_mode == "all":
        return all(k in text for k in keywords)
    return any(k in text for k in keywords)


def _pass_time(rec: VideoRecord, time_cfg: dict) -> bool:
    mode = (time_cfg.get("mode") or "7d")
    if mode == "custom":
        since_days = time_cfg.get("since_days")
        since = time_cfg.get("since")
        until = time_cfg.get("until")
    else:
        since_days = {"24h": 1, "7d": 7, "30d": 30}.get(mode)
        since = until = None

    pt = rec.publish_time
    if not pt:
        return True  # 未解析：保留并标记，不误杀
    try:
        dt = datetime.fromisoformat(pt)
    except ValueError:
        return True

    now = datetime.now()
    if since_days:
        cutoff = now - timedelta(days=int(since_days))
        return dt >= cutoff
    if since:
        return dt >= datetime.fromisoformat(str(since))
    if until:
        return dt <= datetime.fromisoformat(str(until)) + timedelta(days=1)
    return True


def _pass_follower(rec: VideoRecord, cfg: dict):
    if not cfg.get("enabled", False):
        return True, ""
    if rec.author_followers is None:
        rec.follower_parse_status = "unavailable"
        return True, "粉丝量未获取(保留)"
    minf = int(cfg.get("min", 0) or 0)
    maxf = cfg.get("max", None)
    f = rec.author_followers
    if f < minf:
        return False, ""
    if maxf is not None and f > int(maxf):
        return False, ""
    return True, f"粉丝量[{minf}-{maxf}]命中"


def _pass_likes(rec: VideoRecord, min_likes: int) -> bool:
    if not min_likes or min_likes <= 0:
        return True
    if rec.likes is None:
        rec.likes_parse_status = "failed"
        return True  # 未解析：保留并标记
    return rec.likes >= min_likes
