"""日志初始化与轮转。

集中配置：文件（按大小轮转）+ 控制台，统一格式。
其他模块统一使用 logging.getLogger("douyin")。
"""
import logging
import logging.handlers
import os


def init_logger(config: dict, name: str = "douyin") -> logging.Logger:
    """根据 config.logging 初始化日志，返回 logger。"""
    cfg = config.get("logging", {}) if isinstance(config, dict) else {}
    log_file = cfg.get("file", "data/crawler.log")
    level_name = str(cfg.get("level", "INFO")).upper()
    level = getattr(logging, level_name, logging.INFO)
    max_bytes = int(cfg.get("max_bytes", 5 * 1024 * 1024))
    backup_count = int(cfg.get("backup_count", 5))

    os.makedirs(os.path.dirname(log_file), exist_ok=True)

    logger = logging.getLogger(name)
    logger.setLevel(level)
    logger.handlers.clear()
    logger.propagate = False

    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S"
    )

    fh = logging.handlers.RotatingFileHandler(
        log_file, maxBytes=max_bytes, backupCount=backup_count, encoding="utf-8"
    )
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    ch = logging.StreamHandler()
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    return logger
