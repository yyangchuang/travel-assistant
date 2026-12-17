"""意图识别与实体抽取（规则优先：稳定、可测；LLM 只负责最终措辞）。"""

from __future__ import annotations

import re
from datetime import date, timedelta

from app.services.geo import CITY_ALIASES, CITY_CENTERS, normalize_city

ITINERARY = "itinerary"
ADJUST = "adjust"
RECOMMEND = "recommend"
WEATHER = "weather"
BUDGET = "budget"
TRANSLATE = "translate"
FAQ = "faq"
MAP = "map"
CHITCHAT = "chitchat"

_CN_NUM = {"零": 0, "一": 1, "两": 2, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}

_TRANSLATE_WORDS = ("翻译", "怎么说", "念法", "英文怎么", "日文怎么", "韩文怎么", "translate", "什么意思用英语")
_WEATHER_WORDS = ("天气", "气温", "温度", "下雨", "下雪", "穿什么", "冷不冷", "热不热", "台风")
_BUDGET_WORDS = ("预算", "花多少", "多少钱", "费用", "人均", "开销", "贵不贵", "省钱")
_MAP_WORDS = ("地图", "怎么走", "导航", "路线图", "位置在哪", "附近有什么", "距离多远")
_RECOMMEND_WORDS = ("推荐", "好吃的", "美食", "必去", "玩什么", "哪里好玩", "打卡", "小吃", "景点有哪些")
_ITINERARY_WORDS = ("规划", "安排", "行程", "计划", "帮我排", "怎么玩", "玩几天", "路线", "攻略")
_ADJUST_WORDS = ("换成", "改一下", "改成", "调整", "少走", "太赶", "太累", "删掉", "加上", "换成", "撤回", "换一个", "多安排")
_FAQ_WORDS = ("怎么", "为什么", "需要", "要不要", "可以吗", "注意什么", "安全吗", "签证", "交通卡", "退税", "小费")

_THEME_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("人文", ("人文", "历史", "文化", "古迹", "博物馆", "寺庙", "古镇", "建筑")),
    ("自然", ("自然", "山水", "户外", "风景", "徒步", "海边", "公园", "爬山")),
    ("美食", ("美食", "吃", "小吃", "餐厅", "火锅", "夜市")),
    ("购物", ("购物", "逛街", "商场", "买")),
    ("亲子", ("亲子", "带孩子", "小孩")),
    ("摄影", ("拍照", "摄影", "出片")),
)

_TIER_WORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("economy", ("穷游", "便宜", "省钱", "经济", "低预算", "学生党")),
    ("premium", ("品质", "豪华", "高端", "奢侈", "不差钱")),
    ("comfort", ("舒适", "中等", "适中")),
)


def classify(text: str, has_draft: bool = False) -> str:
    content = (text or "").strip()
    if not content:
        return CHITCHAT

    if any(word in content for word in _TRANSLATE_WORDS):
        return TRANSLATE
    if any(word in content for word in _WEATHER_WORDS):
        return WEATHER
    if any(word in content for word in _MAP_WORDS):
        return MAP
    if any(word in content for word in _BUDGET_WORDS):
        return ADJUST if has_draft and _mentions_change(content) else BUDGET
    if any(word in content for word in _RECOMMEND_WORDS):
        return RECOMMEND
    if has_draft and _mentions_change(content):
        return ADJUST
    if any(word in content for word in _ITINERARY_WORDS):
        return ITINERARY
    if any(word in content for word in _FAQ_WORDS):
        return FAQ
    return CHITCHAT if len(content) < 6 else FAQ


def _mentions_change(text: str) -> bool:
    return any(word in text for word in _ADJUST_WORDS) or bool(re.search(r"(第[一二三四五六七八九十\d]+天|D\d)", text))


def _to_int(token: str) -> int | None:
    if token.isdigit():
        return int(token)
    return _CN_NUM.get(token)


def _extract_city(text: str) -> str | None:
    for city in sorted(CITY_CENTERS, key=len, reverse=True):
        if city in text:
            return city
    lowered = text.lower()
    for alias, city in sorted(CITY_ALIASES.items(), key=lambda kv: len(kv[0]), reverse=True):
        if alias in lowered:
            return city
    match = re.search(r"(?:去|到|在|想去|准备去|去趟)\s*([\u4e00-\u9fa5]{2,8})", text)
    if match:
        candidate = match.group(1)
        candidate = re.split(r"(玩|旅游|旅行|出差|待|住|吃|看|逛|，|,|。|\s)", candidate)[0]
        normalized = normalize_city(candidate)
        if normalized and 2 <= len(normalized) <= 6:
            return normalized
    return None


def _extract_days(text: str) -> int | None:
    match = re.search(r"(\d+|[一二两三四五六七八九十])\s*(天|日|晚)", text)
    if not match:
        return None
    value = _to_int(match.group(1))
    if value is None:
        return None
    return max(1, min(value, 15))


def _extract_people(text: str) -> int | None:
    match = re.search(r"(\d+|[一二两三四五六七八九十])\s*(人|个人|位|口人|大)", text)
    if not match:
        return None
    return _to_int(match.group(1))


def _extract_start_date(text: str) -> str | None:
    today = date.today()
    if "后天" in text:
        return (today + timedelta(days=2)).isoformat()
    if "明天" in text:
        return (today + timedelta(days=1)).isoformat()
    if "今天" in text:
        return today.isoformat()

    match = re.search(r"(\d{1,2})\s*月\s*(\d{1,2})\s*[日号]?", text)
    if match:
        month, day = int(match.group(1)), int(match.group(2))
        return _safe_date(today, month, day)

    match = re.search(r"(\d{1,2})\s*/\s*(\d{1,2})", text)
    if match:
        month, day = int(match.group(1)), int(match.group(2))
        return _safe_date(today, month, day)

    match = re.search(r"(\d{1,2})\s*月(份)?", text)
    if match:
        month = int(match.group(1))
        if 1 <= month <= 12:
            year = today.year if month >= today.month else today.year + 1
            return date(year, month, 1).isoformat()
    return None


def _safe_date(today: date, month: int, day: int) -> str | None:
    if not (1 <= month <= 12 and 1 <= day <= 31):
        return None
    year = today.year
    try:
        candidate = date(year, month, day)
    except ValueError:
        return None
    if candidate < today - timedelta(days=1):
        try:
            candidate = date(year + 1, month, day)
        except ValueError:
            return None
    return candidate.isoformat()


def _extract_themes(text: str) -> list[str]:
    return [name for name, words in _THEME_RULES if any(word in text for word in words)]


def _extract_tier(text: str) -> str | None:
    for tier, words in _TIER_WORDS:
        if any(word in text for word in words):
            return tier
    cap = re.search(r"预算[^\d]{0,4}(\d{2,6})", text)
    if cap:
        amount = int(cap.group(1))
        if amount <= 6000:
            return "economy"
        if amount >= 20000:
            return "premium"
    return None


def extract_entities(text: str) -> dict:
    return {
        "city": _extract_city(text),
        "days": _extract_days(text),
        "people": _extract_people(text),
        "start_date": _extract_start_date(text),
        "budget_tier": _extract_tier(text),
        "themes": _extract_themes(text),
    }


def detect_language(text: str) -> str:
    return "zh"


def extract_day_index(text: str) -> int | None:
    match = re.search(r"第\s*(\d+|[一二两三四五六七八九十])\s*天", text) or re.search(
        r"D\s*(\d+)", text, re.IGNORECASE
    )
    if not match:
        return None
    value = _to_int(match.group(1))
    return value if value and 1 <= value <= 15 else None


def extract_change_theme(text: str) -> str | None:
    themes = _extract_themes(text)
    return themes[0] if themes else None


def wants_less_walk(text: str) -> bool:
    return any(word in text for word in ("少走", "轻松点", "不累", "太赶", "太累", "别那么满", "慢一点"))


def extract_target_lang(text: str) -> str:
    lowered = text.lower()
    if any(word in text for word in ("英文", "英语", "english")) or "en" in lowered:
        return "en"
    if any(word in text for word in ("日文", "日语", "japanese")):
        return "ja"
    if any(word in text for word in ("韩文", "韩语", "korean")):
        return "ko"
    if any(word in text for word in ("泰文", "泰语", "thai")):
        return "th"
    if any(word in text for word in ("法文", "法语", "french")):
        return "fr"
    if any(word in text for word in ("西语", "西班牙语", "spanish")):
        return "es"
    return "en"