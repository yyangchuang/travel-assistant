import pytest
from langgraph.checkpoint.memory import MemorySaver

from app.agent.harness import TravelAgent

CONV = "test-conversation"


@pytest.fixture()
def agent() -> TravelAgent:
    return TravelAgent(MemorySaver())


async def test_itinerary_turn_produces_card(agent: TravelAgent):
    result = await agent.run(
        message="帮我规划 10 月去成都 4 天，人文为主，两个人",
        conversation_id=CONV,
    )
    assert result.intent == "itinerary"
    assert result.reply
    assert result.chips
    card = result.card
    assert card is not None
    assert len(card["days"]) == 4
    assert card["budget"]["total"].startswith("¥")
    assert card["points"]
    assert not result.issues


async def test_second_turn_adjusts_only_target_day(agent: TravelAgent):
    first = await agent.run(message="帮我规划 10 月去成都 4 天，人文为主，两个人", conversation_id=CONV)
    before = first.card
    assert before is not None

    adjusted = await agent.run(message="第 2 天想少走一点", conversation_id=CONV)
    assert adjusted.intent == "adjust"
    after = adjusted.card
    assert after is not None
    assert after["days"][0] == before["days"][0]
    assert after["days"][2] == before["days"][2]
    assert len(after["days"][1]["items"]) < len(before["days"][1]["items"])


async def test_theme_adjust_keeps_card(agent: TravelAgent):
    first = await agent.run(message="帮我规划 4 天成都，人文为主", conversation_id="conv-theme")
    assert first.card is not None

    adjusted = await agent.run(message="把 D2 换成自然", conversation_id="conv-theme")
    assert adjusted.intent == "adjust"
    assert adjusted.card is not None
    assert len(adjusted.card["days"]) == len(first.card["days"])


async def test_multi_turn_weather_and_map(agent: TravelAgent):
    await agent.run(message="帮我规划 3 天成都，自然为主", conversation_id="conv-weather")
    weather = await agent.run(message="成都明天天气怎么样", conversation_id="conv-weather")
    assert weather.intent == "weather"
    assert "成都" in weather.reply

    map_result = await agent.run(message="看地图", conversation_id="conv-weather")
    assert map_result.intent == "map"
    assert "地点" in map_result.reply


async def test_budget_turn(agent: TravelAgent):
    result = await agent.run(message="两个人去成都 4 天预算大概多少", conversation_id="conv-budget")
    assert result.intent == "budget"
    assert "¥" in result.reply


async def test_faq_turn_has_citation(agent: TravelAgent):
    result = await agent.run(message="成都火锅怎么点", conversation_id="conv-faq")
    assert result.intent == "faq"
    assert result.citations
    assert "来源" in result.reply


async def test_translate_turn(agent: TravelAgent):
    result = await agent.run(message="翻译一下 谢谢 用英文怎么说", conversation_id="conv-translate")
    assert result.intent == "translate"
    assert "Thank you" in result.reply


async def test_chitchat_turn(agent: TravelAgent):
    result = await agent.run(message="在吗", conversation_id="conv-chat")
    assert result.intent == "chitchat"
    assert result.reply
    assert result.card is None


async def test_missing_city_returns_guidance(agent: TravelAgent):
    result = await agent.run(message="帮我规划 4 天行程", conversation_id="conv-no-city")
    assert result.reply
    assert "成都" in " ".join(result.chips)