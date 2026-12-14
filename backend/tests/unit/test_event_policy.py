from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from app.modules.events.policy import can_edit, can_transition, slugify
from app.modules.events.schemas import EventInput, VenueInput

START = datetime(2030, 5, 1, tzinfo=UTC)
BASE = {"title": "Arts & Music", "start_at": START, "end_at": START + timedelta(days=1)}


@pytest.mark.parametrize(
    "patch",
    [
        {"end_at": START},
        {"start_at": START.replace(tzinfo=None)},
        {"registration_opens_at": START},
        {"registration_closes_at": START + timedelta(seconds=1)},
        {"registration_opens_at": START, "registration_closes_at": START},
        {"minimum_age": 18, "maximum_age": 17},
        {"minimum_age": -1},
        {"capacity": 0},
        {"minimum_team_size": 2},
        {"registration_mode": "team"},
        {"registration_mode": "team", "minimum_team_size": 4, "maximum_team_size": 3},
        {
            "registration_mode": "team",
            "minimum_team_size": 2,
            "maximum_team_size": 3,
            "capacity": 2,
        },
        {"title": "   "},
        {"status": "published"},
        {"created_by": "me"},
    ],
)
def test_invalid_event(patch):
    with pytest.raises(ValidationError):
        EventInput(**(BASE | patch))


def test_valid_team_and_deadline_boundaries():
    event = EventInput(
        **BASE,
        registration_mode="team",
        minimum_team_size=2,
        maximum_team_size=2,
        capacity=2,
        minimum_age=16,
        maximum_age=16,
        registration_opens_at=START - timedelta(days=1),
        registration_closes_at=START,
    )
    assert event.visibility == "private"
    assert slugify(event.title) == "arts-music"
    assert slugify("  Débat 2027! ") == "debat-2027"
    assert slugify("संगीत") == "event"


@pytest.mark.parametrize(
    "extra",
    [
        {"latitude": 1},
        {"longitude": 1},
        {"latitude": 91, "longitude": 0},
        {"longitude": -181, "latitude": 0},
        {"capacity": -1},
    ],
)
def test_venue_bounds(extra):
    with pytest.raises(ValidationError):
        VenueInput(name="Hall", **extra)


def test_transition_matrix():
    allowed = {
        "draft": {"pending_approval"},
        "pending_approval": {"approved", "rejected"},
        "rejected": {"draft"},
        "approved": {"published", "draft", "cancelled"},
        "published": {"cancelled", "completed", "draft"},
        "completed": set(),
        "cancelled": set(),
    }
    for source, destinations in allowed.items():
        for target in allowed:
            assert can_transition(source, target) == (target in destinations)
    assert not can_transition("unknown", "draft")


def test_permission_and_ownership_are_both_required():
    assert can_edit("draft", owner=True, manager=False)
    assert can_edit("draft", owner=False, manager=True)
    assert not can_edit("draft", owner=False, manager=False)
    assert not can_edit("published", owner=True, manager=True)
