from datetime import timedelta, timezone
from email.message import EmailMessage
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import EmailStr, Field
from sqlalchemy import delete, select

from app.core.config import settings
from app.core.security import digest, now, opaque
from app.db.models import (
    ApprovalRequest,
    Event,
    Institution,
    Membership,
    StudentEnrollment,
    User,
)

from .agenda import DB, Actor, Paging, access, change, nested
from .configuration import Allowed, Eligibility, Invitation
from .schemas import Count, Fields

router = APIRouter(tags=["Participation"])
Values = Annotated[
    list[Annotated[str, Field(min_length=1, max_length=120)]], Field(max_length=50)
]


class Criteria(Fields):
    levels: list[Literal["school", "college", "university"]] = Field(
        default_factory=list, max_length=3
    )
    grades: Values = []
    departments: Values = []
    courses: Values = []
    years: Values = []
    active: bool = False
    verified: bool = False


class Rules(Criteria):
    version: Count


class Institutions(Fields):
    version: Count
    restricted: bool
    institutions: list[UUID] = Field(max_length=100)


async def policy(db, id):
    row = await db.get(Eligibility, id)
    if not row:
        return {}
    return dict(
        **Criteria.model_validate(row.criteria).model_dump(),
        restricted=row.restricted,
        institutions=[
            str(x)
            for x in await db.scalars(
                select(Allowed.institution_id)
                .where(Allowed.event_id == id)
                .order_by(Allowed.institution_id)
            )
        ],
    )


@router.get("/events/{event_id}/eligibility")
@router.get("/events/{event_id}/allowed-institutions")
async def read(event_id: UUID, user: Actor, db: DB):
    row = await access(db, user, event_id, "eligibility")
    return (
        await policy(db, event_id)
        or dict(**Criteria().model_dump(), restricted=False, institutions=[])
    ) | dict(
        minimum_age=row.minimum_age,
        maximum_age=row.maximum_age,
        guardian=row.guardian_consent_required,
    )


async def editable(db, user, id, v):
    e = await access(db, user, id, "eligibility", True, v)
    rule = await db.get(Eligibility, id) or Eligibility(event_id=id)
    db.add(rule)
    return e, rule


@router.put("/events/{event_id}/eligibility")
async def set_rules(event_id: UUID, body: Rules, user: Actor, db: DB):
    e, r = await editable(db, user, event_id, body.version)
    # Each list is a set of alternatives. Input order has no meaning.
    values = body.model_dump(exclude={"version"})
    r.criteria = {
        k: sorted(set(v)) if isinstance(v, list) else v for k, v in values.items()
    }
    await change(db, user, e, "criteria")
    return await policy(db, event_id)


@router.put("/events/{event_id}/allowed-institutions")
async def restrict(event_id: UUID, body: Institutions, user: Actor, db: DB):
    e, r = await editable(db, user, event_id, body.version)
    ids = body.institutions
    if (not body.restricted and ids) or len(
        list(
            await db.scalars(
                select(Institution.id).where(
                    Institution.id.in_(ids),
                    Institution.verification_status == "approved",
                )
            )
        )
    ) != len(ids):
        raise HTTPException(422, "Invalid or duplicate institutions")
    r.restricted = body.restricted
    await db.execute(delete(Allowed).where(Allowed.event_id == event_id))
    db.add_all(Allowed(event_id=event_id, institution_id=i) for i in ids)
    await change(db, user, e, "institutions")
    return await policy(db, event_id)


def age_on(born, on):
    # A leap-day birthday advances on March 1 in non-leap years.
    return on.year - born.year - ((on.month, on.day) < (born.month, born.day))


def evaluate(born, layers, members):
    # A single enrollment must satisfy every academic restriction across ancestors.
    denied = set()
    missing = set()
    options = []
    for rule in layers:
        low, high = rule["minimum_age"], rule["maximum_age"]
        if low is not None or high is not None:
            if not born:
                missing.add("age_unknown")
            else:
                age = age_on(born, rule["date"])
                if (low is not None and age < low) or (high is not None and age > high):
                    denied.add("age")
        if rule["guardian"]:
            missing.add("guardian_consent_required")
        if rule.get("restricted") and not rule["institutions"]:
            denied.add("institution")
    for m in members or [None]:
        bad, unknown = set(), set()
        for r in layers:
            if r.get("restricted") and (not m or m["id"] not in r["institutions"]):
                bad.add("institution")
            if r.get("active") and not m:
                bad.add("membership")
            if r.get("verified") and (not m or not m["verified"]):
                bad.add("verification")
            for key in ("levels", "grades", "departments", "courses", "years"):
                if not r.get(key):
                    continue
                if not m:
                    bad.add("membership")
                elif not m.get(key):
                    unknown.add(key + "_unknown")
                elif m[key].casefold() not in {v.casefold() for v in r[key]}:
                    bad.add(key)
        options.append((bad, unknown))
    bad, unknown = min(options, key=lambda pair: (len(pair[0]), len(pair[1])))
    denied.update(bad)
    missing.update(unknown)
    return dict(
        outcome="ineligible"
        if denied
        else "insufficient_information"
        if missing
        else "eligible",
        reasons=sorted(denied | missing),
    )


def unavailable():
    return HTTPException(404, "Unavailable")


async def lineage(db, id, user=None, accepting=False):
    if settings().app_env == "production":
        raise unavailable()
    chain = []
    while id:
        row = await db.scalar(
            select(Event)
            .join(Institution)
            .join(ApprovalRequest, ApprovalRequest.event_id == Event.id)
            .where(
                Event.id == id,
                Event.status == "published",
                Event.published_at.is_not(None),
                Institution.verification_status == "approved",
                ApprovalRequest.status == "approved",
                ApprovalRequest.event_version == Event.version - 2,
            )
            .with_for_update(read=True, of=Event)
        )
        if not row:
            raise unavailable()
        if row.program_config.get("audience") == "adult_only" and (
            not user
            or not user.date_of_birth
            or age_on(user.date_of_birth, now().date()) < 18
        ):
            raise unavailable()
        if row.visibility != "public":
            if not user:
                raise unavailable()
            if row.visibility == "institution_only":
                if not await db.scalar(
                    select(Membership.id).where(
                        Membership.user_id == user.id,
                        Membership.institution_id == row.institution_id,
                        Membership.status == "active",
                    )
                ):
                    raise unavailable()
            elif row.visibility == "invitation_only":
                if not (accepting and not chain) and not await db.scalar(
                    select(Invitation.id).where(
                        Invitation.event_id == id,
                        Invitation.invited_user_id == user.id,
                        Invitation.revoked_at.is_(None),
                        Invitation.expires_at > now(),
                        Invitation.accepted_at.is_not(None),
                    )
                ):
                    raise unavailable()
            else:
                raise unavailable()
        chain.append(row)
        id = row.parent_event_id
    return chain


async def layers(db, chain):
    return [
        dict(
            **await policy(db, e.id),
            minimum_age=max(18, e.minimum_age or 0)
            if e.program_config.get("audience") == "adult_only"
            else e.minimum_age,
            maximum_age=e.maximum_age,
            guardian=e.guardian_consent_required,
            date=e.start_at.astimezone(timezone.utc).date(),
        )
        for e in chain
    ]


@router.get("/events/{event_id}/eligibility/me")
async def mine(event_id: UUID, user: Actor, db: DB):
    rules = await layers(db, await lineage(db, event_id, user))
    q = (
        select(Institution, StudentEnrollment)
        .select_from(Membership)
        .join(Institution)
        .outerjoin(StudentEnrollment)
        .where(Membership.user_id == user.id, Membership.status == "active")
        .order_by(Institution.id)
    )
    members = [
        dict(
            id=str(i.id),
            verified=i.verification_status == "approved",
            levels=i.institution_type,
            grades=s and s.grade,
            departments=s and s.department,
            courses=s and s.course,
            years=s and s.academic_year,
        )
        for i, s in await db.execute(q)
    ]
    return evaluate(user.date_of_birth, rules, members)


class Issue(Fields):
    email: EmailStr
    hours: int = Field(48, ge=1, le=168)


class Accept(Fields):
    token: str = Field(max_length=200)


def summary(x):
    return dict(
        id=x.id,
        recipient=x.invited_user_id,
        expires_at=x.expires_at,
        status="revoked"
        if x.revoked_at
        else "expired"
        if x.expires_at <= now()
        else "accepted"
        if x.accepted_at
        else "pending",
    )


@router.get("/events/{event_id}/invitations")
async def invitations(event_id: UUID, user: Actor, db: DB, page: Paging):
    await access(db, user, event_id, "invitations")
    return [
        summary(i)
        for i in await db.scalars(
            select(Invitation)
            .where(Invitation.event_id == event_id)
            .order_by(Invitation.created_at.desc())
            .offset(page.offset)
            .limit(page.limit)
        )
    ]


@router.post("/events/{event_id}/invitations", status_code=201)
async def issue(event_id: UUID, body: Issue, user: Actor, db: DB):
    e = await access(db, user, event_id, "invitations", True)
    if (
        settings().app_env == "production"
        or e.visibility != "invitation_only"
        or e.status != "published"
    ):
        raise unavailable()
    recipient = await db.scalar(
        select(User).where(
            User.email == body.email.lower(),
            User.status == "active",
            User.email_verified_at.is_not(None),
        )
    )
    if not recipient:
        raise unavailable()
    await lineage(db, e.id, recipient, True)
    old = await db.scalar(
        select(Invitation)
        .where(
            Invitation.event_id == event_id,
            Invitation.invited_user_id == recipient.id,
            Invitation.revoked_at.is_(None),
        )
        .with_for_update()
    )
    if old:
        if old.expires_at > now():
            raise HTTPException(409, "Invitation already active")
        old.revoked_at = now()
        await db.flush()
    raw = opaque()
    i = Invitation(
        event_id=e.id,
        invited_by=user.id,
        invited_user_id=recipient.id,
        token_hash=digest(raw),
        expires_at=now() + timedelta(hours=body.hours),
    )
    db.add(i)
    await change(db, user, e, "invited", False)
    cfg = settings()
    msg = EmailMessage()
    msg["From"] = cfg.email_from
    msg["To"] = recipient.email
    msg["Subject"] = "Campus event invitation"
    msg.set_content(
        f"Sign in first, then open {cfg.frontend_url}/invitation#token={raw} and confirm.",
        cte="base64",
    )
    import aiosmtplib

    try:
        await aiosmtplib.send(
            msg,
            hostname=cfg.smtp_host,
            port=cfg.smtp_port,
            username=cfg.smtp_username or None,
            password=cfg.smtp_password or None,
            timeout=10,
        )
    except (aiosmtplib.SMTPException, OSError):
        raise HTTPException(503, "Delivery unavailable") from None
    return summary(i)


@router.post("/events/{event_id}/invitations/{item}/revoke")
async def withdraw(event_id: UUID, item: UUID, user: Actor, db: DB):
    e = await access(db, user, event_id, "invitations", True)
    i = await nested(db, Invitation, event_id, item)
    if not i.revoked_at:
        i.revoked_at = now()
        await change(db, user, e, "invitation_revoked", False)
    return summary(i)


@router.post("/invitations/accept")
async def accept(body: Accept, user: Actor, db: DB):
    q = select(Invitation).where(
        Invitation.token_hash == digest(body.token),
        Invitation.invited_user_id == user.id,
    )
    id = await db.scalar(q.with_only_columns(Invitation.event_id))
    if not id:
        raise unavailable()
    e = (await lineage(db, id, user, True))[0]
    i = await db.scalar(q.with_for_update())
    if not i or i.accepted_at or i.revoked_at or i.expires_at <= now():
        raise unavailable()
    i.accepted_at = now()
    await change(db, user, e, "invitation_accepted", False)
    return dict(event_id=e.id)


async def program(db, chain):
    from app.db.models import Venue

    from .configuration import Schedule

    from app.modules.artists.program import audience, Performance

    e = chain[0]
    q = (
        select(Schedule, Venue.name)
        .outerjoin(Venue)
        .where(
            Schedule.event_id == e.id,
            Schedule.status == "active",
            Schedule.id.not_in(
                select(Performance.schedule_id).where(Performance.event_id == e.id)
            ),
        )
        .order_by(Schedule.start_at, Schedule.display_order, Schedule.id)
    )
    agenda = [
        dict(
            title=s.title,
            description=s.description,
            start_at=s.start_at,
            end_at=s.end_at,
            venue=name,
            format=s.schedule_type,
        )
        for s, name in await db.execute(q)
    ]
    from .media import catalog
    from .public import discovery
    from .schemas import PublicFilters

    return dict(
        entertainment=await audience(db, e),
        media=await catalog(db, e.id),
        children=await discovery(db, PublicFilters(limit=100), parent=e.id),
        title=e.title,
        description=e.description,
        start_at=e.start_at,
        end_at=e.end_at,
        rules=e.rules,
        sessions=agenda,
        eligibility=await layers(db, chain),
    )


@router.get("/events/{event_id}/audience")
async def audience(event_id: UUID, user: Actor, db: DB):
    return await program(db, await lineage(db, event_id, user))


@router.get("/public/events/{event_id}/program")
async def public_program(event_id: UUID, db: DB):
    return await program(db, await lineage(db, event_id))
