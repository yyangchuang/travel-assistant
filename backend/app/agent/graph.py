"""Agent harness：状态图 ingest → route → plan → tools → compose → critique → finalize。"""

from __future__ import annotations

import copy
from collections.abc import Callable
from datetime import date
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from app.agent import router
from app.agent.prompts import SYSTEM_PROMPT, build_user_prompt
from app.agent.state import TravelState
from app.agent.tools.budget import TIER_LABEL, estimate_budget
from app.agent.tools.mapdata import points_from_card
from app.agent.tools.registry import ToolContext, run_stage
from app.core.config import get_settings
from app.core.logging import get_logger
from app.services.geo import normalize_city
from app.services.llm import complete_text, stream_text

logger = get_logger(__name__)


def _emitter(config: RunnableConfig | None) -> Callable[[str], None] | None:
    return ((config or {}).get("configurable") or {}).get("emitter")


def _ctx(state: TravelState) -> ToolContext:
    entities = state.get("entities") or {}
    prefs = state.get("prefs") or {}
    settings = get_settings()
    start = entities.get("start_date")
    return ToolContext(
        city=normalize_city(entities.get("city")) or normalize_city(prefs.get("city")) or "",
        start_date=date.fromisoformat(start) if start else None,
        days=int(entities.get("days") or prefs.get("days") or 2),
        people=int(entities.get("people") or prefs.get("people") or settings.agent_default_people),
        budget_tier=str(entities.get("budget_tier") or prefs.get("budget_tier") or "comfort"),
        prefs=prefs,
        draft=state.get("draft"),
        history=list(state.get("messages") or []),
    )


# ---------------------------------------------------------------- nodes


def ingest_node(state: TravelState, config: RunnableConfig) -> dict:
    text = (state.get("user_input") or "").strip()
    entities = router.extract_entities(text)
    prefs = dict(state.get("prefs") or {})

    for key in ("city", "people", "budget_tier", "days"):
        if not entities.get(key) and prefs.get(key):
            entities[key] = prefs[key]
    if not entities.get("themes") and prefs.get("themes"):
        entities["themes"] = list(prefs["themes"])

    return {
        "messages": [HumanMessage(content=text)],
        "entities": entities,
        "issues": [],
        "revision": 0,
        "chips": [],
        "citations": [],
        "reply": "",
        "retry": False,
    }


def route_node(state: TravelState, config: RunnableConfig) -> dict:
    text = state.get("user_input") or ""
    intent = router.classify(text, has_draft=bool(state.get("draft")))
    entities = dict(state.get("entities") or {})

    if intent == router.ADJUST:
        entities["day"] = router.extract_day_index(text)
        entities["change_theme"] = router.extract_change_theme(text)
        entities["less_walk"] = router.wants_less_walk(text)
    if intent == router.TRANSLATE:
        entities["target_lang"] = router.extract_target_lang(text)

    return {"intent": intent, "entities": entities}


def plan_node(state: TravelState, config: RunnableConfig) -> dict:
    intent = state.get("intent")
    plans: dict[str, list[list[str]]] = {
        router.ITINERARY: [["weather.lookup", "recommend.pick"], ["itinerary.build"]],
        router.ADJUST: [["recommend.pick"], ["itinerary.adjust"]],
        router.WEATHER: [["weather.lookup"]],
        router.BUDGET: [["budget.estimate"]],
        router.RECOMMEND: [["recommend.pick"]],
        router.TRANSLATE: [["translate.text"]],
        router.FAQ: [["faq.ask"]],
        router.MAP: [["mapdata.points"]],
    }
    return {"plan": plans.get(intent or "", [])}


async def tools_node(state: TravelState, config: RunnableConfig) -> dict:
    ctx = _ctx(state)
    results = dict(state.get("tool_results") or {})
    view: TravelState = {**state, "tool_results": results}

    for stage in state.get("plan") or []:
        calls: list[tuple[str, dict[str, Any]]] = []
        for name in stage:
            args = _args_for(name, view)
            if args is not None:
                calls.append((name, args))
        if not calls:
            continue
        stage_results = await run_stage(calls, ctx)
        for name, result in stage_results.items():
            results[name] = result.as_dict()
        view["tool_results"] = results
    return {"tool_results": results}


def _args_for(name: str, state: TravelState) -> dict[str, Any] | None:
    entities = state.get("entities") or {}
    results = state.get("tool_results") or {}
    user_input = state.get("user_input") or ""
    days = int(entities.get("days") or 2)
    people = int(entities.get("people") or get_settings().agent_default_people)
    themes = [t for t in (entities.get("themes") or []) if t]
    tier = entities.get("budget_tier") or "comfort"

    if name == "weather.lookup":
        return {"city": entities.get("city"), "start": entities.get("start_date"), "days": max(days, 3)}
    if name == "recommend.pick":
        kind = themes[0] if len(themes) == 1 else "全部"
        return {"city": entities.get("city"), "kind": kind, "limit": max(6, days * 4)}
    if name == "itinerary.build":
        weather = ((results.get("weather.lookup") or {}).get("data") or {}).get("days")
        candidates = ((results.get("recommend.pick") or {}).get("data") or {}).get("items")
        return {
            "city": entities.get("city"),
            "days": days,
            "people": people,
            "start": entities.get("start_date"),
            "tier": tier,
            "themes": themes or ["人文"],
            "weather": weather,
            "candidates": candidates,
        }
    if name == "itinerary.adjust":
        candidates = ((results.get("recommend.pick") or {}).get("data") or {}).get("items")
        return {
            "city": entities.get("city"),
            "card": state.get("draft"),
            "day": entities.get("day"),
            "theme": entities.get("change_theme"),
            "less_walk": bool(entities.get("less_walk")),
            "candidates": candidates,
        }
    if name == "budget.estimate":
        return {"days": days, "people": people, "tier": tier, "city": entities.get("city")}
    if name == "translate.text":
        return {"text": user_input, "target": entities.get("target_lang") or "en", "city": entities.get("city")}
    if name == "faq.ask":
        return {"question": user_input, "city": entities.get("city")}
    if name == "mapdata.points":
        return {"city": entities.get("city"), "card": state.get("draft")}
    return None


async def compose_node(state: TravelState, config: RunnableConfig) -> dict:
    intent = state.get("intent") or router.CHITCHAT
    entities = state.get("entities") or {}
    results = state.get("tool_results") or {}
    emitter = _emitter(config)
    user_input = state.get("user_input") or ""

    card: dict[str, Any] | None = None
    citations: list[dict[str, Any]] = []
    reply = ""
    chips: list[str] = []

    if intent in (router.ITINERARY, router.ADJUST):
        key = "itinerary.build" if intent == router.ITINERARY else "itinerary.adjust"
        payload = results.get(key) or {}
        if not payload.get("ok"):
            error = payload.get("error") or "生成失败"
            return {
                "reply": f"这次没能排出来：{error}。补充一下目的地和天数，我再试一次？",
                "chips": ["成都 4 天 人文", "预算 3000 以内"],
                "citations": [],
            }
        data = payload.get("data") or {}
        card = data.get("card")
        city = data.get("city") or entities.get("city") or ""
        day_count = len((card or {}).get("days") or [])
        tier_label = TIER_LABEL.get(str(entities.get("budget_tier") or "comfort"), "舒适")
        budget_total = ((card or {}).get("budget") or {}).get("total", "")

        weather_rows = [
            f"{d.get('date')} {d.get('cond')} {d.get('temp')}"
            for d in ((results.get("weather.lookup") or {}).get("data") or {}).get("days") or []
        ][:day_count]
        facts = (
            f"城市={city}；天数={day_count}；人数={entities.get('people') or 2}；"
            f"主题={'/'.join(entities.get('themes') or ['人文'])}；预算档={tier_label}；"
            f"预算区间={budget_total}；逐日天气={'；'.join(weather_rows) or '暂缺'}"
        )
        if intent == router.ITINERARY:
            fallback = (
                f"好嘞～按「{'/'.join(entities.get('themes') or ['人文'])} + {tier_label}预算 + "
                f"{entities.get('people') or 2} 人」排了 {day_count} 天，每天附天气与预算。先看整体："
            )
            chips = ["预算再低一点", "把 D2 换成自然", "看地图"]
        else:
            changed = "、".join(data.get("changed_days") or []) or "相关安排"
            fallback = f"收到，已调整 {changed}，其余天保持不变，改动处略高亮，可随时撤回。"
            chips = ["看地图", "撤回这次调整", "再轻松一点"]

    elif intent == router.WEATHER:
        payload = results.get("weather.lookup") or {}
        data = payload.get("data") or {}
        rows = data.get("days") or []
        if not payload.get("ok") or not rows:
            return {"reply": f"没查到天气：{payload.get('error') or '请补充城市'}。", "chips": ["成都天气"]}
        city = data.get("city") or entities.get("city") or ""
        summary = "；".join(
            f"{row['date'][5:].replace('-', '/')} {row['cond']} {row['temp']}" for row in rows
        )
        facts = f"城市={city}；逐日天气={summary}；提示={rows[0]['tip']}"
        fallback = f"{city}接下来 {len(rows)} 天：{summary}。{rows[0]['tip']}。"
        chips = ["按这个天气排行程", "要带伞吗", "看地图"]

    elif intent == router.BUDGET:
        payload = results.get("budget.estimate") or {}
        data = payload.get("data") or {}
        if not payload.get("ok"):
            return {"reply": f"没算出来：{payload.get('error') or '参数不完整'}。", "chips": ["2 人 4 天预算"]}
        breakdown = "；".join(f"{k} ¥{v:,}" for k, v in (data.get("breakdown") or {}).items())
        facts = (
            f"天数={entities.get('days') or 2}；人数={entities.get('people') or 2}；"
            f"档位={data.get('tier_label')}；总区间={data.get('total_label')}；分项={breakdown}"
        )
        fallback = f"按{data.get('tier_label')}档估算：{data.get('total_label')}。{data.get('note')}"
        chips = ["再省一点", "按这个预算排行程"]

    elif intent == router.RECOMMEND:
        payload = results.get("recommend.pick") or {}
        data = payload.get("data") or {}
        items = data.get("items") or []
        if not payload.get("ok") or not items:
            return {"reply": f"没找到合适的推荐：{payload.get('error') or '换个城市试试'}。", "chips": ["成都必去"]}
        city = data.get("city") or entities.get("city") or ""
        listing = "；".join(f"{idx + 1}. {item['name']}（{item['category']}）" for idx, item in enumerate(items))
        facts = f"城市={city}；候选项={listing}"
        fallback = f"{city}这几个地方值得排进去：{listing}。要我按天数串成一份行程吗？"
        chips = ["按这些排 3 天", "换一批", "看地图"]

    elif intent == router.TRANSLATE:
        payload = results.get("translate.text") or {}
        data = payload.get("data") or {}
        if not payload.get("ok"):
            return {"reply": f"这句没翻出来：{payload.get('error') or '换个说法试试'}。", "chips": ["翻译：谢谢"]}
        note = (data.get("notes") or [""])[0]
        reply = data.get("translated") or ""
        if note:
            reply = f"{reply}\n（{note}）"
        chips = ["再翻译一句", "问路常用语"]
        return {"reply": reply, "chips": chips, "citations": []}

    elif intent == router.FAQ:
        payload = results.get("faq.ask") or {}
        data = payload.get("data") or {}
        if not payload.get("ok"):
            return {"reply": f"这个我没查到：{payload.get('error') or '换个问法试试'}。", "chips": ["再问一个"]}
        citations = list(payload.get("citations") or [])
        reply = data.get("answer") or ""
        if citations and citations[0].get("source"):
            reply = f"{reply}\n来源：{citations[0]['source']}"
        chips = ["再问一个", "帮我排 3 天行程"]
        return {"reply": reply, "chips": chips, "citations": citations}

    elif intent == router.MAP:
        payload = results.get("mapdata.points") or {}
        data = payload.get("data") or {}
        points = data.get("points") or []
        if not payload.get("ok") or not points:
            return {"reply": f"暂时没有可标注的地点：{payload.get('error') or '先生成一份行程'}。", "chips": ["成都 4 天 人文"]}
        reply = f"已整理 {len(points)} 个地点，按天串起来就是动线；打开地图能看到分布与顺序。"
        return {"reply": reply, "chips": ["看地图", "调整某一天"], "citations": []}

    else:
        fallback = "我在～告诉我目的地、天数、同行人数和偏好（人文/自然/美食），我直接给你排一版。"
        chips = ["成都 4 天 人文", "预算 3000 以内", "看地图"]
        facts = f"已知信息={entities}"

    reply = await _llm_reply(intent, user_input, facts, fallback, emitter)
    return {"reply": reply, "chips": chips, "citations": citations, "draft": card or state.get("draft")}


async def _llm_reply(
    intent: str,
    user_input: str,
    facts: str,
    fallback: str,
    emitter: Callable[[str], None] | None,
) -> str:
    prompt = build_user_prompt(intent, user_input, facts)
    if emitter is None:
        text = await complete_text(SYSTEM_PROMPT, prompt)
        return text or fallback

    captured: list[str] = []

    def proxy(piece: str) -> None:
        captured.append(piece)
        emitter(piece)

    text = await stream_text(SYSTEM_PROMPT, prompt, proxy)
    if text:
        return text
    if captured:
        return "".join(captured).strip()
    return fallback


def critique_node(state: TravelState, config: RunnableConfig) -> dict:
    intent = state.get("intent")
    draft = state.get("draft")
    issues: list[str] = []

    if intent in (router.ITINERARY, router.ADJUST):
        if not draft:
            issues.append("缺少行程卡片")
        else:
            draft, issues = _repair_card(draft, state)

    revision = int(state.get("revision") or 0) + 1
    retry = bool(issues) and revision <= get_settings().agent_max_revisions
    return {"draft": draft, "issues": issues, "revision": revision, "retry": retry}


def _repair_card(card: dict[str, Any], state: TravelState) -> tuple[dict[str, Any], list[str]]:
    """自检 + 就地修复：补齐过少的每日安排、把预算占比修回 100%、补地图坐标。"""
    issues: list[str] = []
    repaired = copy.deepcopy(card)
    entities = state.get("entities") or {}
    pool = (((state.get("tool_results") or {}).get("recommend.pick") or {}).get("data") or {}).get("items") or []

    days = repaired.get("days") or []
    if not days:
        issues.append("没有生成每日安排")
    used = {item.get("name") for day in days for item in (day.get("items") or [])}

    for day in days:
        items = day.get("items") or []
        for poi in pool:
            if len(items) >= 2:
                break
            if poi.get("name") in used:
                continue
            used.add(poi.get("name"))
            items.append(
                {
                    "no": len(items) + 1,
                    "time": "18:30",
                    "name": poi.get("name", ""),
                    "desc": poi.get("desc", ""),
                    "tone": "amber",
                }
            )
        for idx, item in enumerate(items):
            item["no"] = idx + 1
        day["items"] = items
        if len(items) < 2:
            issues.append(f"{day.get('label', '某天')} 安排过少")

    budget = repaired.get("budget")
    if not budget:
        fallback_budget = estimate_budget(
            days=max(len(days), 1),
            people=int(entities.get("people") or 2),
            tier=str(entities.get("budget_tier") or "comfort"),
            city=normalize_city(entities.get("city")),
        )
        repaired["budget"] = fallback_budget["budget"]
    else:
        parts = budget.get("parts") or []
        total = sum(int(part.get("v") or 0) for part in parts)
        if parts and total != 100:
            parts[-1]["v"] = int(parts[-1].get("v") or 0) + (100 - total)
            if parts[-1]["v"] <= 0:
                issues.append("预算占比异常")

    if not repaired.get("points"):
        derived = points_from_card(repaired)
        if derived:
            repaired["points"] = derived

    return repaired, issues


def finalize_node(state: TravelState, config: RunnableConfig) -> dict:
    reply = (state.get("reply") or "").strip()
    if state.get("issues") and "再确认" not in reply:
        reply = f"{reply} 有几处细节还需要再确认。".strip()
    messages = [AIMessage(content=reply)] if reply else []
    return {"messages": messages, "reply": reply, "retry": False, "chips": state.get("chips") or []}


def _after_critique(state: TravelState) -> str:
    return "tools" if state.get("retry") else "finalize"


def build_graph(checkpointer: Any = None):
    graph = StateGraph(TravelState)
    graph.add_node("ingest", ingest_node)
    graph.add_node("route", route_node)
    graph.add_node("plan", plan_node)
    graph.add_node("tools", tools_node)
    graph.add_node("compose", compose_node)
    graph.add_node("critique", critique_node)
    graph.add_node("finalize", finalize_node)

    graph.add_edge(START, "ingest")
    graph.add_edge("ingest", "route")
    graph.add_edge("route", "plan")
    graph.add_edge("plan", "tools")
    graph.add_edge("tools", "compose")
    graph.add_edge("compose", "critique")
    graph.add_conditional_edges("critique", _after_critique, {"tools": "tools", "finalize": "finalize"})
    graph.add_edge("finalize", END)

    return graph.compile(checkpointer=checkpointer)