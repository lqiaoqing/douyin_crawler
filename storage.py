"""SQLite 存储：四表结构，解决多关键词命中覆盖问题。

表设计：
  videos       视频基础信息（按 aweme_id 去重，first/last_seen）
  crawl_runs   每次运行记录
  video_hits   某次运行中某关键词命中的视频（多对多，可重复命中）
  video_metrics 动态指标快照（按 aweme_id + crawled_at 去重）

这样同一视频被多个关键词命中不会丢来源，也能追踪点赞增长、低粉高互动。
"""
import json
import os
import sqlite3
from datetime import datetime
from typing import List, Optional

from models import VideoRecord


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class VideoStore:
    def __init__(self, db_path: str = "data/douyin.db"):
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.conn = sqlite3.connect(db_path)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self._init_tables()

    def _init_tables(self):
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS videos (
                aweme_id TEXT PRIMARY KEY,
                video_url TEXT NOT NULL,
                title TEXT,
                author_name TEXT,
                author_id TEXT,
                publish_time TEXT,
                publish_time_text TEXT,
                first_seen_at TEXT,
                last_seen_at TEXT
            );
            CREATE TABLE IF NOT EXISTS crawl_runs (
                run_id TEXT PRIMARY KEY,
                started_at TEXT,
                finished_at TEXT,
                status TEXT,
                config_snapshot TEXT,
                total_keywords INTEGER,
                total_found INTEGER,
                total_saved INTEGER,
                error_message TEXT
            );
            CREATE TABLE IF NOT EXISTS video_hits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL,
                aweme_id TEXT NOT NULL,
                keyword TEXT NOT NULL,
                rank INTEGER,
                matched_reason TEXT,
                created_at TEXT,
                UNIQUE(run_id, aweme_id, keyword)
            );
            CREATE TABLE IF NOT EXISTS video_metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                aweme_id TEXT NOT NULL,
                crawled_at TEXT NOT NULL,
                likes INTEGER,
                likes_text TEXT,
                comments INTEGER,
                comments_text TEXT,
                shares INTEGER,
                shares_text TEXT,
                collects INTEGER,
                collects_text TEXT,
                author_followers INTEGER,
                author_followers_text TEXT,
                parse_status TEXT,
                UNIQUE(aweme_id, crawled_at)
            );
            """
        )
        self.conn.commit()

    def start_run(self, run_id: str, config: dict):
        snapshot = json.dumps(config, ensure_ascii=False)
        self.conn.execute(
            "INSERT INTO crawl_runs (run_id, started_at, status, config_snapshot) VALUES (?,?,?,?)",
            (run_id, now(), "running", snapshot),
        )
        self.conn.commit()

    def finish_run(self, run_id: str, status: str, totals: dict, error: Optional[str] = None):
        self.conn.execute(
            """UPDATE crawl_runs
               SET finished_at=?, status=?, total_keywords=?, total_found=?, total_saved=?, error_message=?
               WHERE run_id=?""",
            (now(), status, totals.get("keywords"), totals.get("found"),
             totals.get("saved"), error, run_id),
        )
        self.conn.commit()

    def save_records(self, run_id: str, records: List[VideoRecord]):
        """写入一批已筛选记录，返回导出行（含是否新发现标记）。"""
        rows = []
        for rec in records:
            is_new = self._upsert_video(rec)
            self._add_hit(run_id, rec)
            self._add_metrics(rec)
            rows.append(self._build_row(rec, is_new))
        self.conn.commit()
        return rows

    def _upsert_video(self, rec: VideoRecord) -> bool:
        exists = self.conn.execute(
            "SELECT 1 FROM videos WHERE aweme_id=?", (rec.aweme_id,)
        ).fetchone()
        if exists:
            self.conn.execute(
                """UPDATE videos
                   SET last_seen_at=?, title=COALESCE(?,title),
                       author_name=COALESCE(?,author_name), author_id=COALESCE(?,author_id),
                       publish_time=COALESCE(?,publish_time), publish_time_text=COALESCE(?,publish_time_text)
                   WHERE aweme_id=?""",
                (now(), rec.title, rec.author_name, rec.author_id,
                 rec.publish_time, rec.publish_time_text, rec.aweme_id),
            )
            return False
        self.conn.execute(
            """INSERT INTO videos
               (aweme_id, video_url, title, author_name, author_id,
                publish_time, publish_time_text, first_seen_at, last_seen_at)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (rec.aweme_id, rec.video_url, rec.title, rec.author_name, rec.author_id,
             rec.publish_time, rec.publish_time_text, now(), now()),
        )
        return True

    def _add_hit(self, run_id: str, rec: VideoRecord):
        self.conn.execute(
            """INSERT OR IGNORE INTO video_hits
               (run_id, aweme_id, keyword, rank, matched_reason, created_at)
               VALUES (?,?,?,?,?,?)""",
            (run_id, rec.aweme_id, rec.keyword, rec.rank, rec.matched_reason, now()),
        )

    def _add_metrics(self, rec: VideoRecord):
        self.conn.execute(
            """INSERT OR IGNORE INTO video_metrics
               (aweme_id, crawled_at, likes, likes_text, comments, comments_text,
                shares, shares_text, collects, collects_text,
                author_followers, author_followers_text, parse_status)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (rec.aweme_id, rec.crawled_at, rec.likes, rec.likes_text,
             rec.comments, rec.comments_text, rec.shares, rec.shares_text,
             rec.collects, rec.collects_text, rec.author_followers,
             rec.author_followers_text, rec.time_parse_status),
        )

    @staticmethod
    def _build_row(rec: VideoRecord, is_new: bool) -> dict:
        return {
            "采集日期": (rec.crawled_at or "")[:10],
            "关键词": rec.keyword,
            "搜索排名": rec.rank,
            "视频标题": rec.title,
            "视频链接": rec.video_url,
            "作者昵称": rec.author_name,
            "作者ID": rec.author_id,
            "发布时间文本": rec.publish_time_text,
            "解析发布时间": rec.publish_time,
            "点赞数": rec.likes,
            "点赞数原文": rec.likes_text,
            "粉丝数": rec.author_followers,
            "粉丝数原文": rec.author_followers_text,
            "是否新发现": "是" if is_new else "否",
            "命中原因": rec.matched_reason,
            "抓取时间": rec.crawled_at,
        }

    def close(self):
        self.conn.close()
