"""页面选择器集中管理。

抖音页面结构可能变化，所有 CSS / 文本特征集中放在此处，便于改版后快速适配。
抽取逻辑在 crawler.py 中结合「选择器 + 文本正则」做容错，单一选择器失效不会崩溃。
"""

# 搜索页 URL 模板（type=video 直接进入视频结果）
SEARCH_URL_TEMPLATE = "https://www.douyin.com/search/{keyword}?type=video"

# 视频卡片中的视频链接（最稳定锚点：每条视频都有 /video/ 链接）
VIDEO_LINK_SELECTOR = 'a[href*="/video/"]'

# 作者主页链接（用于抽取 author_id，best-effort）
AUTHOR_LINK_SELECTOR = 'a[href*="/user/"]'

# 排序切换：尝试点击文本匹配的标签（best-effort，失败则用默认）
SORT_TAB_TEXTS = {
    "hot": ["最热", "热门"],
    "new": ["最新"],
    "general": ["综合"],
}

# 验证码 / 安全拦截特征文本（命中即判定为验证页）
CAPTCHA_KEYWORDS = [
    "验证码",
    "安全验证",
    "拖动滑块",
    "请拖动",
    "环境异常",
    "访问过于频繁",
    "验证",
    "真人验证",
]

# 视频卡片候选容器（仅作参考/兜底，主逻辑以 VIDEO_LINK 为准）
VIDEO_CARD_CONTAINER = '[class*="card"], [class*="video-item"], [class*="search-result"]'
