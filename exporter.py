"""导出模块：每次任务后导出 daily_hits 与 new_videos 两份文件（CSV / Excel）。

- daily_hits：本次运行命中的全部视频
- new_videos：当日首次发现的新视频（是否新发现 == 是）
CSV 使用 utf-8-sig，保证 Excel 正确显示中文。
"""
import csv
import os
from datetime import datetime
from typing import List


def export(rows: List[dict], config: dict) -> List[str]:
    export_cfg = config.get("export", {}) or {}
    fmts = export_cfg.get("formats", ["csv"]) or ["csv"]
    d = export_cfg.get("dir", "data/exports")
    os.makedirs(d, exist_ok=True)

    date_str = datetime.now().strftime("%Y-%m-%d")
    files = []

    for kind in ("daily_hits", "new_videos"):
        sub = [r for r in rows if r.get("是否新发现") == "是"] if kind == "new_videos" else rows
        if not sub:
            continue
        base = os.path.join(d, f"{kind}_{date_str}")
        if "csv" in fmts:
            f = base + ".csv"
            _write_csv(f, sub)
            files.append(f)
        if "xlsx" in fmts:
            f = base + ".xlsx"
            _write_xlsx(f, sub)
            files.append(f)
    return files


def _write_csv(path: str, rows: List[dict]):
    cols = list(rows[0].keys())
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def _write_xlsx(path: str, rows: List[dict]):
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "videos"
    cols = list(rows[0].keys())
    ws.append(cols)
    for r in rows:
        ws.append([r.get(c, "") for c in cols])
    wb.save(path)
