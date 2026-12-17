from __future__ import annotations

from dataclasses import dataclass, field

from pydantic import BaseModel, Field

from app.agent.tools.registry import ToolContext, ToolResult, register_tool
from app.services.geo import normalize_city


@dataclass(frozen=True)
class Entry:
    question: str
    answer: str
    source: str
    keywords: tuple[str, ...] = field(default_factory=tuple)
    cities: tuple[str, ...] = field(default_factory=tuple)


_ENTRIES: tuple[Entry, ...] = (
    Entry(
        question="热门景点需要提前预约吗？",
        answer="需要。故宫、大熊猫基地、陕西历史博物馆等热门馆都实行实名预约，通常提前 1–7 天放票，建议定好行程就先约，并把预约凭证截图存到手机相册。",
        source="各景区官方预约公告（一期内置知识库）",
        keywords=("预约", "门票", "抢票", "实名", "放票"),
    ),
    Entry(
        question="城际交通怎么选？",
        answer="3 小时以内优先高铁（进出站快、准点）；更远的路程看机票折扣。高铁票提前 15 天开售，节假日的早班与晚班最紧张，先锁定这两段。",
        source="12306 购票规则（一期内置知识库）",
        keywords=("高铁", "火车", "机票", "怎么去", "城际", "动车"),
    ),
    Entry(
        question="市内交通与交通卡",
        answer="大多数城市地铁支持微信/支付宝乘车码，短期旅行不必买实体卡。打车高峰时段容易加价，地铁 + 步行通常更快。",
        source="通用出行经验（一期内置知识库）",
        keywords=("地铁", "公交", "交通卡", "打车", "乘车码", "市内"),
    ),
    Entry(
        question="什么时候去最合适？",
        answer="偏好舒适体感选春秋（4–5 月、9–10 月）；避开人流选淡季工作日。雨季与台风季要留出机动日，别把每天的行程排满。",
        source="通用出行经验（一期内置知识库）",
        keywords=("几月", "季节", "什么时候去", "最佳时间", "淡季", "旺季"),
    ),
    Entry(
        question="出行安全要注意什么？",
        answer="人流密集的景区与车站注意随身包；不要相信「低价一日游」和街头拉客；夜间尽量走主路，打车用平台叫车并核对车牌。",
        source="通用出行经验（一期内置知识库）",
        keywords=("安全", "骗", "小偷", "拉客", "晚上"),
    ),
    Entry(
        question="需要给小费吗？",
        answer="中国内地不需要小费，服务费通常已含在账单里；港澳与部分高档餐厅会收 10% 服务费，账单上会注明。",
        source="通用出行经验（一期内置知识库）",
        keywords=("小费", "服务费", "给多少"),
    ),
    Entry(
        question="怎么穿、要带什么？",
        answer="按「洋葱式」穿：内层排汗 + 中层保暖 + 外层防风防雨。另外常备充电宝、纸巾、常用药与一双走很久也不磨脚的鞋。",
        source="通用行前清单（一期内置知识库）",
        keywords=("穿什么", "衣服", "带什么", "行李", "冷不冷", "下雨"),
    ),
    Entry(
        question="带孩子出行有什么建议？",
        answer="每天只安排 1–2 个主景点，午后留回酒店休息的窗口；优先选有母婴室与推车通道的场馆，餐食避开重辣。",
        source="通用出行经验（一期内置知识库）",
        keywords=("亲子", "孩子", "小孩", "婴儿车", "母婴"),
    ),
    Entry(
        question="行李可以寄存吗？",
        answer="可以。高铁站、机场与大部分景区都有寄存点，酒店通常也支持提前寄存；按件按天计费，贵重的证件与电子设备随身带。",
        source="通用出行经验（一期内置知识库）",
        keywords=("行李", "寄存", "存包", "背包"),
    ),
    Entry(
        question="支付与上网怎么解决？",
        answer="内地基本是微信/支付宝扫码，备少量现金应急；境外手机号可买本地流量卡或开通漫游，落地再买通常更便宜。",
        source="通用出行经验（一期内置知识库）",
        keywords=("支付", "现金", "支付宝", "微信", "上网", "电话卡", "流量"),
    ),
    Entry(
        question="高原地区要注意什么？",
        answer="抵达当天不要洗澡、不要剧烈运动，多喝水、少饮酒；出现持续头痛与呕吐要立即下撤并就医，别硬扛。",
        source="高原旅行健康提示（一期内置知识库）",
        keywords=("高原", "高反", "海拔", "拉萨"),
        cities=("拉萨", "西宁", "丽江", "大理"),
    ),
    Entry(
        question="成都火锅怎么点？",
        answer="两人点微辣牛油锅底 + 3–4 个荤菜（鲜毛肚、鸭肠、黄喉）+ 2 个素菜足够；怕辣可用香油碟加蒜泥解辣，餐后配一碗冰粉。",
        source="本地饮食经验（一期内置知识库）",
        keywords=("火锅", "吃什么", "美食", "串串", "辣"),
        cities=("成都",),
    ),
    Entry(
        question="大熊猫基地几点去最好？",
        answer="开园即到（7:30–8:00）最活跃，10 点后熊猫多半在睡觉。从市区打车约 30 分钟，建议提前在官方渠道买票。",
        source="成都大熊猫基地参观提示（一期内置知识库）",
        keywords=("熊猫", "基地", "几点"),
        cities=("成都",),
    ),
    Entry(
        question="故宫怎么约票？",
        answer="故宫只能线上实名预约，提前 7 天放票、周一闭馆；上午场人相对少，从午门进、神武门出，全程至少留 3 小时。",
        source="故宫博物院参观须知（一期内置知识库）",
        keywords=("故宫", "约票", "闭馆"),
        cities=("北京",),
    ),
)

_FALLBACK = (
    "这个问题我暂时没有权威答案，不想编给你。可以换个更具体的问法（比如「成都 10 月要不要带外套」），"
    "或者直接说目的地 + 天数，我先排一版行程，再逐条确认细节。"
)


def answer_question(question: str, city: str | None = None) -> dict:
    normalized_city = normalize_city(city)
    best: Entry | None = None
    best_score = 0
    for entry in _ENTRIES:
        if entry.cities and normalized_city not in entry.cities:
            continue
        score = sum(1 for word in entry.keywords if word in question)
        if score > best_score:
            best, best_score = entry, score

    if best is None:
        return {"answer": _FALLBACK, "citations": [], "matched": [], "engine": "fallback"}

    citations = [{"title": best.question, "source": best.source, "snippet": best.answer[:60]}]
    return {
        "answer": best.answer,
        "citations": citations,
        "matched": [word for word in best.keywords if word in question],
        "engine": "knowledge_base",
    }


class FaqArgs(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    city: str | None = None


@register_tool(
    name="faq.ask",
    description="回答攻略类问题（预约、交通、安全、穿着、当地玩法），带来源引用",
    args_model=FaqArgs,
)
async def faq_ask(args: FaqArgs, ctx: ToolContext) -> ToolResult:
    data = answer_question(args.question, args.city or ctx.city)
    return ToolResult(ok=True, data=data, citations=data["citations"])