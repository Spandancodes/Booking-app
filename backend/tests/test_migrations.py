import uuid

from conftest import migration

from app.db.models import User
from app.db.session import Session, engine


async def test_repeated_migration_preserves_existing_data(client):
    id = uuid.uuid4()
    async with Session.begin() as db:
        db.add(
            User(
                id=id,
                first_name="Migration",
                last_name="Sentinel",
                email="migration@example.org",
            )
        )
    await engine.dispose()
    await migration(("upgrade", "head"))
    await migration(("upgrade", "head"))
    await migration(("check",))
    async with Session() as db:
        row = await db.get(User, id)
        assert (row.id, row.first_name, row.email) == (
            id,
            "Migration",
            "migration@example.org",
        )


async def test_event_migration_preserves_phase_one(client):
    import runpy
    from pathlib import Path

    from sqlalchemy import inspect, select

    from app.db.models import Category, Institution, Permission, Role, RolePermission

    await engine.dispose()
    await migration(("downgrade", "0001"))
    async with Session.begin() as db:
        assert set(await db.scalars(select(Permission.name))) == {
            "members.manage",
            "institution.manage",
        }
        user = User(first_name="Prior", last_name="User", email="prior@example.org")
        host = Institution(name="Prior school", slug="prior", institution_type="school")
        db.add_all([user, host])
    await engine.dispose()
    await migration(("upgrade", "head"))
    revision = runpy.run_path(
        str(Path(__file__).parents[1] / "alembic/versions/0002_event_foundation.py")
    )
    async with engine.begin() as conn:
        await conn.run_sync(revision["seed"])
    async with Session() as db:
        assert (await db.get(User, user.id)).email == "prior@example.org"
        assert (await db.get(Institution, host.id)).slug == "prior"
        entertainment = runpy.run_path(
            str(Path(__file__).parents[1] / "alembic/versions/0007_artists.py")
        )
        await db.run_sync(lambda s: entertainment["seed"](s.connection()))
        assert set(await db.scalars(select(Category.name))) == set(
            entertainment["music"] + entertainment["culture"]
        ) | {
            "Model United Nations",
            "Debates",
            "Technology festivals",
            "Cultural festivals",
            "Music and DJ events",
            "Field trips and excursions",
            "Hackathons",
            "Workshops",
            "Seminars",
            "Marathons",
            "Sports tournaments",
            "Athletics",
            "Esports",
            "Academic competitions",
            "Arts and creativity",
            "Career events",
            "Community initiatives",
        }
        grants = set(
            (
                await db.execute(
                    select(Role.name, Permission.name)
                    .select_from(RolePermission)
                    .join(Role)
                    .join(Permission)
                )
            ).all()
        )
        assert ("organizer", "events.create") in grants
        assert ("organizer", "events.approve") not in grants
        assert ("institution_admin", "categories.manage") not in grants
        assert ("platform_admin", "categories.manage") in grants
    await engine.dispose()
    await migration(("downgrade", "0001"))
    async with engine.connect() as conn:
        assert len(await conn.run_sync(lambda c: inspect(c).get_table_names())) == 17
        assert (
            await conn.scalar(select(User.email).where(User.id == user.id))
            == "prior@example.org"
        )
        assert (
            await conn.scalar(select(Institution.slug).where(Institution.id == host.id))
            == "prior"
        )
    await engine.dispose()
    await migration(("upgrade", "head"))


async def test_approval_migration_retains_draft(client, tenants):
    from datetime import timedelta

    from sqlalchemy import select

    from app.core.security import now
    from app.db.models import Category, Event, EventCategory, User

    await engine.dispose()
    await migration(("downgrade", "0002"))
    async with Session.begin() as db:
        draft = Event(
            title="Preserve",
            slug="preserve",
            start_at=now(),
            end_at=now() + timedelta(days=1),
            created_by=await db.scalar(select(User.id)),
            institution_id=tenants["schools"][0],
        )
        # Revision 0002 predates program_config. ORM implicit RETURNING would
        # read a server-default column which does not exist at this revision.
        draft.id = await db.scalar(
            Event.__table__.insert()
            .values(
                title=draft.title,
                slug=draft.slug,
                start_at=draft.start_at,
                end_at=draft.end_at,
                created_by=draft.created_by,
                institution_id=draft.institution_id,
            )
            .returning(Event.id)
        )
        key = await db.scalar(select(Category.id))
        db.add(EventCategory(event_id=draft.id, category_id=key))
    await engine.dispose()
    await migration(("upgrade", "head"))
    async with Session() as db:
        assert (await db.get(Event, draft.id)).title == "Preserve"
        assert await db.get(EventCategory, (draft.id, key))


async def test_configuration_migration_retains_review(client, tenants):
    from sqlalchemy import inspect, select
    from app.db.models import ApprovalRequest, Event
    from test_lifecycle import make, approve

    key, _ = await make(client, tenants)
    await approve(client, key)

    async def snapshot(count):
        async with engine.connect() as conn:
            assert (
                len(await conn.run_sync(lambda c: inspect(c).get_table_names()))
                == count
            )
            return (
                await conn.execute(
                    select(
                        Event.id,
                        Event.institution_id,
                        Event.created_by,
                        ApprovalRequest.id,
                        ApprovalRequest.content_hash,
                    )
                    .join(ApprovalRequest)
                    .where(Event.id == uuid.UUID(key))
                )
            ).one()

    await engine.dispose()
    await migration(("downgrade", "0003"))
    before = await snapshot(22)
    await engine.dispose()
    await migration(("upgrade", "head"))
    assert await snapshot(34) == before
    from test_lifecycle import transition

    assert (await transition(client, key, "publish", 3))["status"] == "published"
