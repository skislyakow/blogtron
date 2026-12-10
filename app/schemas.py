from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class PostBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=255, description="Заголовок поста")
    text: str = Field(..., min_length=1, description="Текст поста")


class PostCreate(PostBase):
    pass


class PostUpdate(BaseModel):
    title: Optional[str] = Field(
        None, min_length=1, max_length=255, description="Новый заголовок поста"
    )
    text: Optional[str] = Field(None, min_length=1, description="Новый текст поста")


class PostResponse(PostBase):
    id: int = Field(..., description="Уникальный идентификатор поста")
    created_at: datetime = Field(..., description="Дата и время создания поста (UTC)")

    model_config = ConfigDict(from_attributes=True)
