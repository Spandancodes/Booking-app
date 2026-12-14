from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from app.modules.events.policy import allowed_actions, matches_approval, missing_fields


def test_completeness_and_end_boundary():
    now = datetime.now(UTC)
    row = SimpleNamespace(
        description=" ",
        short_description=None,
        event_format="hybrid",
        venue_id=None,
        start_at=now,
    )
    assert set(missing_fields(row, [], now)) == {
        "description",
        "short description",
        "category",
        "venue",
        "future start",
    }
    row.description = row.short_description = "Fest"
    row.event_format = "online"
    row.start_at += timedelta(hours=1)
    assert not missing_fields(row, [1], now)


def test_review_bound_to_content_and_version():
    request = SimpleNamespace(status="approved", event_version=4, content_hash="a")
    assert matches_approval(request, 5, "a")
    assert not matches_approval(request, 6, "a")
    assert not matches_approval(request, 5, "b")
    request.status = "rejected"
    assert not matches_approval(request, 5, "a")


@pytest.mark.parametrize(
    "status,permission,independent,ended,expected",
    [
        ("pending_approval", "events.approve", True, False, {"approve", "reject"}),
        ("pending_approval", "events.approve", False, False, set()),
        ("approved", "events.publish", False, False, {"publish"}),
        ("approved", "events.cancel", False, False, {"cancel"}),
        ("draft", "events.cancel", False, False, set()),
        ("published", "institution.manage", True, False, set()),
        ("published", "institution.manage", True, True, {"complete"}),
        ("completed", "events.edit", True, True, set()),
    ],
)
def test_scoped_actions(status, permission, independent, ended, expected):
    assert set(allowed_actions(status, {permission}, independent, ended)) == expected
