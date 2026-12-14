"""Pure policy. The transition graph does not grant permission to execute an edge."""

import re
import unicodedata

TRANSITIONS = {
    "draft": {"pending_approval"},
    "pending_approval": {"approved", "rejected"},
    "rejected": {"draft"},
    "approved": {"published", "cancelled", "draft"},
    "published": {"completed", "cancelled", "draft"},
    "cancelled": set(),
    "completed": set(),
}


def can_transition(source: str, target: str) -> bool:
    return target in TRANSITIONS.get(source, ())


def can_edit(status: str, *, owner: bool, manager: bool) -> bool:
    """Apply after verifying the actor's scoped events.edit permission."""
    return status == "draft" and (owner or manager)


def slugify(title: str) -> str:
    ascii_title = (
        unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    )
    return (
        re.sub("[^a-z0-9]+", "-", ascii_title.lower()).strip("-")[:180].rstrip("-")
        or "event"
    )


# One graph governs the API and the management UI. A role alone never grants a transition.
COMMANDS = {
    "submit": ("pending_approval", "events.edit"),
    "approve": ("approved", "events.approve"),
    "reject": ("rejected", "events.approve"),
    "revise": ("draft", "events.edit"),
    "publish": ("published", "events.publish"),
    "cancel": ("cancelled", "events.cancel"),
    "complete": ("completed", "institution.manage"),
}


def allowed_actions(status, permissions, independent, ended):
    return [
        action
        for action, (target, permission) in COMMANDS.items()
        if permission in permissions
        and can_transition(status, target)
        and (action not in {"approve", "reject"} or independent)
        and (action != "complete" or ended)
    ]


def missing_fields(row, categories, at):
    missing = [
        label
        for label, value in (
            ("description", row.description),
            ("short description", row.short_description),
        )
        if not value or not value.strip()
    ]
    if not categories:
        missing.append("category")
    if row.event_format != "online" and not row.venue_id:
        missing.append("venue")
    if row.start_at <= at:
        missing.append("future start")
    return missing


def matches_approval(request, version, fingerprint):
    return (
        request is not None
        and request.status == "approved"
        and request.event_version + 1 == version
        and request.content_hash == fingerprint
    )
