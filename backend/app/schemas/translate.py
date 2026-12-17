from typing import Literal

from pydantic import BaseModel, Field

LangCode = Literal["zh", "en", "ja", "ko", "th", "fr", "es"]


class TranslateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    target: LangCode = "en"
    source: LangCode | None = None
    city: str | None = None


class TranslateOut(BaseModel):
    source_text: str
    translated: str
    source_lang: str
    target_lang: str
    engine: str  # deepseek / phrasebook / echo
    notes: list[str] = Field(default_factory=list)