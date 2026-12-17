from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field

from app.agent.tools.registry import ToolContext, ToolResult, register_tool
from app.services.llm import complete_text

TargetLang = Literal["zh", "en", "ja", "ko", "th", "fr", "es"]

_LANG_NAME = {"zh": "中文", "en": "英文", "ja": "日文", "ko": "韩文", "th": "泰文", "fr": "法文", "es": "西班牙文"}

_PHRASEBOOK: dict[str, dict[str, str]] = {
    "你好": {"en": "Hello.", "ja": "こんにちは。", "ko": "안녕하세요.", "th": "สวัสดี", "fr": "Bonjour.", "es": "Hola."},
    "谢谢": {"en": "Thank you.", "ja": "ありがとうございます。", "ko": "감사합니다.", "th": "ขอบคุณ", "fr": "Merci.", "es": "Gracias."},
    "多少钱": {"en": "How much is it?", "ja": "いくらですか？", "ko": "얼마예요?", "th": "เท่าไหร่", "fr": "Combien ça coûte ?", "es": "¿Cuánto cuesta?"},
    "洗手间在哪里": {"en": "Where is the restroom?", "ja": "トイレはどこですか？", "ko": "화장실이 어디예요?", "th": "ห้องน้ำอยู่ที่ไหน", "fr": "Où sont les toilettes ?", "es": "¿Dónde está el baño?"},
    "买单": {"en": "Check, please.", "ja": "お会計をお願いします。", "ko": "계산해 주세요.", "th": "เก็บเงินด้วย", "fr": "L'addition, s'il vous plaît.", "es": "La cuenta, por favor."},
    "不要辣": {"en": "No spicy, please.", "ja": "辛くしないでください。", "ko": "맵지 않게 해주세요.", "th": "ไม่เผ็ด", "fr": "Pas épicé, s'il vous plaît.", "es": "Sin picante, por favor."},
    "帮我叫出租车": {"en": "Could you call a taxi for me?", "ja": "タクシーを呼んでください。", "ko": "택시를 불러 주세요.", "th": "ช่วยเรียกแท็กซี่ให้หน่อย", "fr": "Pouvez-vous appeler un taxi ?", "es": "¿Puede llamar un taxi?"},
    "医院在哪里": {"en": "Where is the hospital?", "ja": "病院はどこですか？", "ko": "병원이 어디예요?", "th": "โรงพยาบาลอยู่ที่ไหน", "fr": "Où est l'hôpital ?", "es": "¿Dónde está el hospital?"},
    "可以刷卡吗": {"en": "Can I pay by card?", "ja": "カードで払えますか？", "ko": "카드로 결제할 수 있나요?", "th": "จ่ายบัตรได้ไหม", "fr": "Puis-je payer par carte ?", "es": "¿Puedo pagar con tarjeta?"},
    "这个多少钱": {"en": "How much is this?", "ja": "これはいくらですか？", "ko": "이거 얼마예요?", "th": "อันนี้เท่าไหร่", "fr": "Combien coûte ceci ?", "es": "¿Cuánto cuesta esto?"},
}

_STRIP_PREFIX = ("帮我翻译一下", "帮我翻译", "翻译一下", "翻译", "请问", "怎么用英语说", "英文怎么说", "怎么说")

_STRIP_SUFFIX = (
    "用英文怎么说",
    "用英语怎么说",
    "用日文怎么说",
    "用韩文怎么说",
    "英文怎么说",
    "英语怎么说",
    "日语怎么说",
    "韩语怎么说",
    "怎么说",
    "怎么讲",
)


def _clean_text(text: str) -> str:
    cleaned = text.strip()
    for prefix in _STRIP_PREFIX:
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix):].strip(" ：:，,。")
    changed = True
    while changed:
        changed = False
        for suffix in _STRIP_SUFFIX:
            if cleaned.endswith(suffix):
                cleaned = cleaned[: -len(suffix)].strip(" ：:，,。")
                changed = True
    cleaned = re.sub(r"(成|为)(英文|英语|日文|日语|韩文|韩语|泰文|泰语|法文|法语|西语|西班牙语)$", "", cleaned)
    return cleaned.strip(" ：:，,。？！!?")


class TranslateArgs(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    target: TargetLang = "en"
    source: TargetLang | None = None
    city: str | None = None


@register_tool(
    name="translate.text",
    description="把旅行中的中文短句翻译成目标语言，用于点餐、问路、打车等场景",
    args_model=TranslateArgs,
)
async def translate_text(args: TranslateArgs, ctx: ToolContext) -> ToolResult:
    source_text = _clean_text(args.text)
    if not source_text:
        return ToolResult(ok=False, error="没有识别到需要翻译的内容")

    llm_text = await complete_text(
        system=(
            "你是旅行翻译助手。只输出译文，不要解释、不要引号。"
            f"目标语言：{_LANG_NAME[args.target]}。保持口语、简短、适合当地使用。"
        ),
        user=source_text,
    )
    if llm_text:
        return ToolResult(
            ok=True,
            data={
                "source_text": source_text,
                "translated": llm_text,
                "source_lang": args.source or "zh",
                "target_lang": args.target,
                "engine": "deepseek",
                "notes": [],
            },
        )

    hit = _PHRASEBOOK.get(source_text)
    if hit and args.target in hit:
        return ToolResult(
            ok=True,
            data={
                "source_text": source_text,
                "translated": hit[args.target],
                "source_lang": "zh",
                "target_lang": args.target,
                "engine": "phrasebook",
                "notes": ["当前使用内置常用短语库，配置 DEEPSEEK_API_KEY 后可翻译任意句子"],
            },
        )

    return ToolResult(
        ok=True,
        data={
            "source_text": source_text,
            "translated": source_text,
            "source_lang": "zh",
            "target_lang": args.target,
            "engine": "echo",
            "notes": ["未配置 DeepSeek Key，且该句不在常用短语库中，暂时原样返回"],
        },
    )


def translate_sync(text: str, target: str = "en") -> dict:
    """给 /api/translate 的非流式路由复用短语库兜底（不依赖图）。"""
    source_text = _clean_text(text)
    hit = _PHRASEBOOK.get(source_text)
    if hit and target in hit:
        return {
            "source_text": source_text,
            "translated": hit[target],
            "source_lang": "zh",
            "target_lang": target,
            "engine": "phrasebook",
            "notes": [],
        }
    return {
        "source_text": source_text,
        "translated": source_text,
        "source_lang": "zh",
        "target_lang": target,
        "engine": "echo",
        "notes": ["未命中常用短语库，配置 DEEPSEEK_API_KEY 后可翻译任意句子"],
    }