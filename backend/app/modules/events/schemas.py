from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, ConfigDict, Field, model_validator

from app.modules.auth.schemas import Input

Slug = Annotated[str, Field(max_length=180, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")]
Count = Annotated[int, Field(strict=True, ge=1, le=2147483647)]
Age = Annotated[int, Field(strict=True, ge=0, le=120)]
Visibility = Literal["private", "public", "institution_only", "invitation_only"]
Status = Literal[
    "draft",
    "pending_approval",
    "approved",
    "rejected",
    "published",
    "completed",
    "cancelled",
]


class Fields(Input):
    model_config = ConfigDict(
        str_strip_whitespace=True, from_attributes=True, allow_inf_nan=False
    )


class CategoryInput(Fields):
    name: str = Field(min_length=1, max_length=120)
    slug: Slug | None = None
    parent_id: UUID | None = None


class CategoryView(CategoryInput):
    id: UUID
    slug: Slug


class VenueInput(Fields):
    name: str = Field(min_length=1, max_length=160)
    address: str | None = Field(default=None, max_length=500)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    capacity: Count | None = None

    @model_validator(mode="after")
    def coordinates(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Provide both coordinates or neither")
        return self


class VenueView(VenueInput):
    id: UUID
    institution_id: UUID


class EventInput(Fields):
    title: str = Field(min_length=1, max_length=180)
    slug: Slug | None = None
    description: str | None = Field(default=None, max_length=20000)
    short_description: str | None = Field(default=None, max_length=300)
    rules: str | None = Field(default=None, max_length=10000)
    event_format: Literal["physical", "online", "hybrid"] = "physical"
    visibility: Visibility = "private"
    start_at: AwareDatetime
    end_at: AwareDatetime
    registration_opens_at: AwareDatetime | None = None
    registration_closes_at: AwareDatetime | None = None
    capacity: Count | None = None
    minimum_age: Age | None = None
    maximum_age: Age | None = None
    registration_mode: Literal["individual", "team"] = "individual"
    minimum_team_size: Count | None = None
    maximum_team_size: Count | None = None
    guardian_consent_required: bool = Field(default=False, strict=True)
    venue_id: UUID | None = None
    category_ids: list[UUID] = Field(default_factory=list, max_length=50)

    @model_validator(mode="after")
    def check_configuration(self):
        if self.end_at <= self.start_at:
            raise ValueError("Event must end after it starts")
        opens, closes = self.registration_opens_at, self.registration_closes_at
        if (opens is not None and (closes is None or opens >= closes)) or (
            closes is not None and closes > self.start_at
        ):
            raise ValueError("Invalid registration window")
        if (
            self.minimum_age is not None
            and self.maximum_age is not None
            and self.minimum_age > self.maximum_age
        ):
            raise ValueError("Age limits reversed")
        low, high = self.minimum_team_size, self.maximum_team_size
        if self.registration_mode == "team":
            if (
                low is None
                or high is None
                or not 2 <= low <= high
                or (self.capacity and high > self.capacity)
            ):
                raise ValueError("Invalid team range")
        elif low is not None or high is not None:
            raise ValueError("Team sizes require team mode")
        if self.venue_id and self.event_format == "online":
            raise ValueError("Online events do not use physical venues")
        if len(self.category_ids) != len(set(self.category_ids)):
            raise ValueError("Duplicate category")
        return self


class EventReplace(EventInput):
    version: Count


class EventView(EventInput):
    cancellation_reason: str | None = None
    published_at: datetime | None = None
    cancelled_at: datetime | None = None
    id: UUID
    institution_id: UUID
    created_by: UUID
    slug: Slug
    parent_event_id: UUID | None
    version: int
    status: Status
    created_at: datetime
    updated_at: datetime


class Page(Input):
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=20, ge=1, le=100)


class PublicFilters(Page):
    institution_id: UUID | None = None
    category_id: UUID | None = None
    starts_from: AwareDatetime | None = None
    starts_before: AwareDatetime | None = None

    @model_validator(mode="after")
    def ordered(self):
        if (
            self.starts_from
            and self.starts_before
            and self.starts_before <= self.starts_from
        ):
            raise ValueError("Empty date interval")
        return self


class EventFilters(PublicFilters):
    status: Status | None = None
    visibility: Visibility | None = None


class Command(Fields):
    version: Count


class Decision(Command):
    remarks: str | None = Field(default=None, max_length=2000)


class Reject(Decision):
    rejection_reason: str = Field(min_length=1, max_length=2000)


class Cancel(Command):
    cancellation_reason: str = Field(min_length=1, max_length=2000)


class ReviewView(Fields):
    id: UUID
    event_version: int
    status: Literal["pending", "approved", "rejected"]
    submitted_at: datetime
    reviewed_at: datetime | None
    remarks: str | None
    rejection_reason: str | None


class PublicEvent(Fields):
    key: str
    title: str
    institution: str
    categories: list[str]
    event_format: str
    venue: str | None
    short_description: str
    description: str
    start_at: datetime
    end_at: datetime
    rules: str | None


class WorkspaceView(Fields):
    event: EventView
    actions: list[
        Literal[
            "submit", "approve", "reject", "revise", "publish", "cancel", "complete"
        ]
    ]
    institution: str
    categories: list[str]
    venue: VenueView | None


class HostView(Fields):
    id: UUID
    name: str
