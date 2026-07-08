"""数据结构定义。

VideoRecord 承载从搜索卡片解析出的单条视频信息。
字段分三类：
  - 基础字段（优先，尽量稳定）
  - 增强字段（best-effort，拿不到为 None）
  - 解析状态标记（解析失败时不崩溃，仅标记）
"""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class VideoRecord:
    aweme_id: str
    video_url: str
    keyword: Optional[str] = None
    rank: Optional[int] = None
    title: Optional[str] = None
    author_name: Optional[str] = None
    author_id: Optional[str] = None
    publish_time_text: Optional[str] = None   # 原始文本，如「3天前」
    publish_time: Optional[str] = None        # 尽力解析的绝对时间（ISO），失败为 None
    crawled_at: Optional[str] = None          # 采集时间（ISO）

    # 增强字段（best-effort）
    likes_text: Optional[str] = None
    comments_text: Optional[str] = None
    shares_text: Optional[str] = None
    collects_text: Optional[str] = None
    author_followers_text: Optional[str] = None

    likes: Optional[int] = None
    comments: Optional[int] = None
    shares: Optional[int] = None
    collects: Optional[int] = None
    author_followers: Optional[int] = None

    # 解析状态标记
    time_parse_status: str = "ok"        # ok / failed
    follower_parse_status: str = "ok"    # ok / unavailable
    likes_parse_status: str = "ok"       # ok / failed

    # 筛选命中原因（筛选模块填充）
    matched_reason: str = ""
