from pydantic import BaseModel, Field

from app.schemas.chat import Citation


class FaqRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    city: str | None = None


class FaqOut(BaseModel):
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    matched: list[str] = Field(default_factory=list)
    engine: str = "knowledge_base"