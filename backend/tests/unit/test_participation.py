from datetime import date

import pytest

from app.core.security import digest, opaque
from app.modules.events.participation import age_on, evaluate


@pytest.mark.parametrize(
    "day,expected", [("2025-02-28", 16), ("2025-03-01", 17), ("2024-02-29", 16)]
)
def test_age(day, expected):
    assert age_on(date(2008, 2, 29), date.fromisoformat(day)) == expected


def test_enrollment_cannot_mix():
    base = dict(minimum_age=None, maximum_age=None, guardian=False)
    rules = [base | dict(grades=["1", "2"]), base | dict(courses=["A"])]
    members = [dict(grades="1", courses="B"), dict(grades="3", courses="A")]
    assert evaluate(None, rules, members)["outcome"] == "ineligible"
    assert (
        evaluate(None, rules, [dict(grades="1")])["outcome"]
        == "insufficient_information"
    )
    assert (
        evaluate(None, rules, [dict(grades="2", courses="a")])["outcome"] == "eligible"
    )


def test_opaque_invitation():
    token = opaque()
    assert (
        len(token) == 64
        and digest(token) != token
        and digest(token) != digest(opaque())
    )


def test_canonical_hash_and_permissions():
    from app.modules.events.agenda import delegated_rights
    from app.modules.events.lifecycle import canonical_hash

    first = dict(title="Debate", eligibility={"grades": ["8"], "verified": True})
    reordered = dict(eligibility={"verified": True, "grades": ["8"]}, title="Debate")
    assert canonical_hash(first) == canonical_hash(reordered)
    assert canonical_hash(first) != canonical_hash(first | dict(title="Final"))
    assert delegated_rights("schedule") == {"schedules"}
    assert delegated_rights("media") == {"media"}
    for role in ("lead", "coordinator", "unknown"):
        assert not delegated_rights(role).intersection(
            {"assign", "approve", "publish", "invitations"}
        )


def test_session_range_and_reservation_policy():
    from pydantic import ValidationError

    from app.modules.events.agenda import Slot

    base = dict(
        title="Panel",
        schedule_type="online",
        version=1,
        start_at="2031-04-01T13:00:00+05:30",
        end_at="2031-04-01T08:00:00Z",
    )
    assert Slot(**base).schedule_type == "online"
    for change in [
        dict(end_at="2031-04-01T07:30:00Z"),
        dict(exclusive_venue_use=True),
        dict(schedule_type="hybrid"),
        dict(meeting_url="http://example.org"),
    ]:
        with pytest.raises(ValidationError):
            Slot(**(base | change))
