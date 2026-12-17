from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.agent.tools.registry import ToolContext, ToolResult, register_tool
from app.services.geo import normalize_city, search_pois

Kind = Literal["全部", "人文", "自然", "美食", "购物", "夜生活"]


class RecommendArgs(BaseModel):
    city: str | None = None
    kind: Kind = "全部"
    limit: int = Field(default=5, ge=1, le=20)


@register_tool(
    name="recommend.pick",
    description="按主题推荐目的地的景点与美食，返回可直接排进行程的 POI",
    args_model=RecommendArgs,
)
async def recommend_pick(args: RecommendArgs, ctx: ToolContext) -> ToolResult:
    city = normalize_city(args.city) or ctx.city
    if not city:
        return ToolResult(ok=False, error="缺少城市，无法推荐")

    kind = None if args.kind == "全部" else args.kind
    items = search_pois(city, category=kind)
    if kind and len(items) < args.limit:
        # 主题 POI 不够时用同城其他类别补足，避免某些天只剩一个点
        chosen = {poi.name for poi in items}
        extras = [poi for poi in search_pois(city) if poi.name not in chosen]
        items = items + extras
    items = items[: args.limit]
    return ToolResult(
        ok=True,
        data={"city": city, "kind": args.kind, "items": [poi.as_dict() for poi in items]},
    )