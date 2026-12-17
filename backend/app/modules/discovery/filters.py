import re
import unicodedata
from datetime import date, datetime, time, timedelta
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, model_validator


def normalize(value):
    return " ".join(
        re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", value).lower())
    )


class Filters(BaseModel):
    model_config = ConfigDict(
        extra="forbid", allow_inf_nan=False, str_strip_whitespace=True
    )
    q: str = Field("", max_length=100)
    city: str = Field("", max_length=100)
    category_id: UUID | None = None
    category_ids: list[UUID] = Field(default_factory=list, max_length=10)
    institution_id: UUID | None = None
    artist_id: UUID | None = None
    genre_id: UUID | None = None
    event_format: Literal["online", "physical", "hybrid"] | None = None
    level: Literal["school", "college", "university"] | None = None
    participation: Literal["team", "individual"] | None = None
    audience: Literal["standard", "all_ages", "supervised", "age_restricted"] | None = (
        None
    )
    consent: bool | None = None
    period: Literal["today", "weekend", "week", "month"] | None = None
    zone: str = Field("Asia/Kolkata", max_length=64)
    start: date | None = None
    end: date | None = None
    lat: float | None = Field(None, ge=-90, le=90)
    lon: float | None = Field(None, ge=-180, le=180)
    km: float | None = Field(None, gt=0, le=500)
    sort: Literal[
        "relevance",
        "soon",
        "recent",
        "distance",
        "recommended",
        "trending",
        "saved",
        "featured",
    ] = "relevance"
    limit: int = Field(12, ge=1, le=40)
    offset: int = Field(0, ge=0, le=5000)

    @model_validator(mode="after")
    def valid(self):
        try:
            ZoneInfo(self.zone)
        except (ValueError, ZoneInfoNotFoundError):
            raise ValueError("Unknown timezone") from None
        if (
            (self.lat is None) != (self.lon is None)
            or (self.km or self.sort == "distance")
            and self.lat is None
        ):
            raise ValueError("Location required")
        if any(
            day and day.year not in range(1900, 9999) for day in (self.start, self.end)
        ):
            raise ValueError("Date outside supported range")
        if self.start and self.end and self.start > self.end:
            raise ValueError("Invalid range")
        if (
            self.q
            and not normalize(self.q)
            or len(normalize(self.q).split()) > 12
            or "\0" in self.city
        ):
            raise ValueError("Invalid search")
        return self


def contextual(f):
    """Only consume unambiguous modifiers. Explicit filters take priority."""
    q = normalize(f.q)
    changes = {}
    if q.endswith(" this weekend"):
        q = q.removesuffix(" this weekend")
        changes["period"] = f.period or "weekend"
    if q.startswith("events in "):
        changes["city"] = f.city or q.removeprefix("events in ")
        q = ""
    if q == "unsc":
        q = "united nations security council"
    return f.model_copy(update={**changes, "q": q})


def bounds(f, clock):
    tz = ZoneInfo(f.zone)
    day = clock.astimezone(tz).date()
    monday = day - timedelta(days=day.weekday())
    first = day.replace(day=1)
    lo, hi = {
        "today": (day, day + timedelta(days=1)),
        "week": (monday, monday + timedelta(days=7)),
        "weekend": (monday + timedelta(days=5), monday + timedelta(days=7)),
        "month": (first, (first + timedelta(days=32)).replace(day=1)),
        None: (date.min, date.max),
    }[f.period]
    lo = max(lo, f.start or date.min)
    hi = min(hi, f.end + timedelta(days=1) if f.end else date.max)
    return (
        datetime.combine(lo, time.min, tz) if lo != date.min else None,
        datetime.combine(hi, time.min, tz) if hi != date.max else None,
    )
