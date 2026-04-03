import datetime as dt
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, conint


class AppBaseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class UserOut(AppBaseModel):
    id: int
    email: str
    name: str


class RegisterIn(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=6, max_length=255)
    name: str | None = Field(default=None, max_length=100)


class LoginIn(BaseModel):
    email: str
    password: str


class MoodIn(AppBaseModel):
    checkin_date: dt.date
    mood: conint(ge=1, le=10)
    anxiety: conint(ge=1, le=10)
    energy: conint(ge=1, le=10)
    note: str | None = Field(default=None, max_length=2000)


class MoodOut(AppBaseModel):
    id: int
    user_id: int
    checkin_date: dt.date
    mood: int
    anxiety: int
    energy: int
    note: str | None
    created_at: dt.datetime


class MoodSeriesOut(AppBaseModel):
    labels: list[str]
    mood: list[int]
    anxiety: list[int]
    energy: list[int]


class ChatMessageOut(AppBaseModel):
    id: int
    role: Literal["user", "assistant"]
    content: str
    created_at: dt.datetime


class ChatHistoryOut(AppBaseModel):
    session_id: int
    messages: list[ChatMessageOut]


class ChatSendIn(BaseModel):
    message: str = Field(..., min_length=1, max_length=6000)
    session_id: int | None = None


class ChatReplyOut(AppBaseModel):
    session_id: int
    assistant_message: str


class InsightsOut(AppBaseModel):
    avg_mood_last_7_days: float | None
    avg_anxiety_last_7_days: float | None
    avg_energy_last_7_days: float | None
    recent_mood_entries: list[MoodOut]
    ai_summary: str | None = None

