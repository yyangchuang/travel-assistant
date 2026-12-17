from datetime import date

from app.agent.tools.budget import estimate_budget
from app.agent.tools.faq import answer_question
from app.agent.tools.itinerary import adjust_card, build_card
from app.agent.tools.registry import ToolContext, run_tool
from app.agent.tools.translate import TranslateArgs, translate_text
from app.services.geo import normalize_city, pois_for_city, search_pois
from app.services.weather import get_forecast


def test_budget_parts_sum_to_100():
    for tier in ("economy", "comfort", "premium"):
        data = estimate_budget(4, 2, tier, "成都")
        assert sum(part["v"] for part in data["parts"]) == 100
        assert data["total_low"] < data["total_high"]
        assert data["budget"]["parts"] == data["parts"]


def test_budget_city_factor():
    cheap = estimate_budget(3, 2, "comfort", "重庆")["total_low"]
    expensive = estimate_budget(3, 2, "comfort", "上海")["total_low"]
    assert expensive > cheap


def test_normalize_city():
    assert normalize_city("成都市") == "成都"
    assert normalize_city("Chengdu") == "成都"
    assert normalize_city("  ") is None


def test_poi_search():
    items = search_pois("成都", category="人文")
    assert items and all(item.category == "人文" for item in items)
    assert search_pois("不存在的城市")  # 兜底生成，不会为空


def test_build_card_contract():
    card = build_card(
        city="成都",
        start=date(2026, 10, 12),
        days=4,
        people=2,
        tier="comfort",
        themes=["人文"],
        weather=None,
        candidates=pois_for_city("成都"),
    )
    assert card["title"].startswith("成都")
    assert len(card["days"]) == 4
    assert card["days"][0]["label"] == "D1"
    for day in card["days"]:
        assert day["cond"] and day["temp"] and day["tip"]
        assert len(day["items"]) >= 2
        for idx, item in enumerate(day["items"], start=1):
            assert item["no"] == idx
            assert item["tone"] in {"blue", "green", "amber"}
            assert item["time"] and item["name"]
    assert sum(part["v"] for part in card["budget"]["parts"]) == 100
    assert card["points"] and all("lat" in point and "lng" in point for point in card["points"])


def test_build_card_small_city_pool():
    card = build_card(
        city="嘉峪关",
        start=date(2026, 5, 1),
        days=3,
        people=1,
        tier="economy",
        themes=["自然"],
        weather=None,
        candidates=None,
    )
    assert len(card["days"]) == 3
    assert all(day["items"] for day in card["days"])


def test_adjust_card_only_touches_target_day():
    card = build_card(
        city="成都",
        start=date(2026, 10, 12),
        days=3,
        people=2,
        tier="comfort",
        themes=["人文"],
        weather=None,
        candidates=pois_for_city("成都"),
    )
    custom = [
        {"name": "测试公园A", "category": "自然", "desc": "测试用", "lat": 30.66, "lng": 104.07, "area": "测试"},
        {"name": "测试公园B", "category": "自然", "desc": "测试用", "lat": 30.67, "lng": 104.08, "area": "测试"},
    ]
    adjusted, changed = adjust_card(card, "成都", day=2, theme="自然", candidates=custom)
    assert changed == ["D2"]
    assert adjusted["days"][0] == card["days"][0]
    assert adjusted["days"][2] == card["days"][2]
    assert adjusted["days"][1]["items"][0]["name"] == "测试公园A"
    assert adjusted["days"][1]["items"][0]["no"] == 1


def test_weather_is_deterministic():
    import asyncio

    first = asyncio.run(get_forecast("成都", date(2026, 10, 12), 3))
    second = asyncio.run(get_forecast("成都", date(2026, 10, 12), 3))
    assert first == second
    assert len(first) == 3
    assert all(row["source"] == "mock" for row in first)


async def test_translate_phrasebook_fallback():
    result = await translate_text(TranslateArgs(text="翻译一下：谢谢", target="en"), ToolContext())
    assert result.ok
    assert result.data["translated"] == "Thank you."
    assert result.data["engine"] == "phrasebook"


async def test_translate_unknown_phrase_echoes():
    result = await translate_text(TranslateArgs(text="我想去看熊猫", target="ja"), ToolContext())
    assert result.ok
    assert result.data["engine"] == "echo"
    assert result.data["notes"]


async def test_tool_registry_rejects_bad_args():
    result = await run_tool("budget.estimate", {"days": 0}, ToolContext())
    assert not result.ok
    assert result.error


def test_faq_city_specific_hit():
    data = answer_question("成都火锅怎么点", city="成都")
    assert data["engine"] == "knowledge_base"
    assert data["citations"]


def test_faq_fallback():
    data = answer_question("火星上有几个环形山", city="成都")
    assert data["engine"] == "fallback"