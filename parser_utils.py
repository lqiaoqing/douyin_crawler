"""文本解析工具：抖音中的数字（赞/粉丝）与时间文本 -> 结构化值。

设计原则：解析失败返回 None / 标记 failed，绝不抛出异常导致程序中断。
"""
import re
from datetime import datetime, timedelta
from typing import Optional, Tuple


def parse_count(text) -> Optional[int]:
    """把「999」「1.2万」「10万+」「2.3w」「3.5亿」等转成整数。

    返回 None 表示无法解析（如「暂无」、空值）。
    """
    if text is None:
        return None
    s = str(text).strip().lower()
    if s in ("", "暂无", "null", "none", "nan", "-", "—"):
        return None
    # 提取「数字 + 可选单位(万/w/亿/e)」
    m = re.search(r"(\d+(?:\.\d+)?)\s*([万w亿e])?", s)
    if not m:
        return None
    try:
        num = float(m.group(1))
    except ValueError:
        return None
    unit = m.group(2)
    if unit in ("万", "w"):
        num *= 10_000
    elif unit in ("亿", "e"):
        num *= 100_000_000
    return int(round(num))


def parse_publish_time(text, ref: Optional[datetime] = None) -> Tuple[Optional[str], str]:
    """把发布时间文本解析为绝对时间字符串（ISO）。

    支持：2026-07-01 / 2026年7月1日 / 刚刚 / 5秒前 / 5分钟前 / 3小时前 /
          昨天 / 前天 / 3天前 / 2周前。
    返回 (parsed_str_or_None, status)，status 为 "ok" 或 "failed"。
    """
    if text is None:
        return None, "failed"
    s = str(text).strip()
    if not s:
        return None, "failed"
    if ref is None:
        ref = datetime.now()

    # 绝对日期：2026-07-01 / 2026/07/01 / 2026年07月01日
    m = re.search(r"(\d{4})[-/年.](\d{1,2})[-/月.](\d{1,2})", s)
    if m:
        try:
            dt = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            return dt.strftime("%Y-%m-%d"), "ok"
        except ValueError:
            pass

    if "刚刚" in s or "刚才" in s:
        return ref.strftime("%Y-%m-%d %H:%M:%S"), "ok"
    m = re.search(r"(\d+)\s*秒", s)
    if m:
        dt = ref - timedelta(seconds=int(m.group(1)))
        return dt.strftime("%Y-%m-%d %H:%M:%S"), "ok"
    m = re.search(r"(\d+)\s*分钟", s)
    if m:
        dt = ref - timedelta(minutes=int(m.group(1)))
        return dt.strftime("%Y-%m-%d %H:%M:%S"), "ok"
    m = re.search(r"(\d+)\s*小时", s)
    if m:
        dt = ref - timedelta(hours=int(m.group(1)))
        return dt.strftime("%Y-%m-%d %H:%M:%S"), "ok"
    if "前天" in s:
        dt = ref - timedelta(days=2)
        return dt.strftime("%Y-%m-%d"), "ok"
    if "昨天" in s or "昨日" in s:
        dt = ref - timedelta(days=1)
        return dt.strftime("%Y-%m-%d"), "ok"
    m = re.search(r"(\d+)\s*天", s)
    if m:
        dt = ref - timedelta(days=int(m.group(1)))
        return dt.strftime("%Y-%m-%d"), "ok"
    m = re.search(r"(\d+)\s*周", s)
    if m:
        dt = ref - timedelta(weeks=int(m.group(1)))
        return dt.strftime("%Y-%m-%d"), "ok"

    return None, "failed"
